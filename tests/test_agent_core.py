"""Unit tests for agent_core providers, daemon harness, and packager."""

import json
import os
import shutil
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from agent_core.harness.agent_daemon import BackgroundAgent
from agent_core.packaging.build_agent_exe import package_agent
from agent_core.providers.free_providers import FreeAIProviderRouter


class TestFreeAIProviderRouter(unittest.TestCase):
    def test_freellmapi_is_first_provider_with_optional_key(self):
        router = FreeAIProviderRouter()
        self.assertEqual(router.providers[0]["name"], "FreeLLMAPI")
        self.assertTrue(router.providers[0].get("optional_key", False))

    def test_returns_failure_when_all_providers_unavailable(self):
        router = FreeAIProviderRouter()
        env_patch = {
            "FREELLMAPI_API_KEY": "",
            "GROQ_API_KEY": "",
            "OPENROUTER_API_KEY": "",
            "GITHUB_TOKEN": "",
            "GEMINI_API_KEY": "",
        }
        with patch.dict(os.environ, env_patch, clear=False), patch.object(
            router, "_query_openai_compatible", side_effect=ConnectionError("Local gateway down")
        ):
            res = router.chat_complete([{"role": "user", "content": "hi"}])
        self.assertFalse(res["success"])
        self.assertEqual(res["content"], "")
        self.assertTrue(len(res["errors"]) >= 1)

    def test_failover_to_gemini_when_openai_compatible_fails(self):
        router = FreeAIProviderRouter()
        env_patch = {
            "GROQ_API_KEY": "fake-groq-key",
            "GEMINI_API_KEY": "fake-gemini-key",
            "OPENROUTER_API_KEY": "",
            "GITHUB_TOKEN": "",
        }
        with patch.dict(os.environ, env_patch, clear=False), patch.object(
            router, "_query_openai_compatible", side_effect=RuntimeError("429 rate limit")
        ), patch.object(
            router, "_query_gemini_native", return_value="Gemini fallback answer"
        ) as mock_gemini:
            res = router.chat_complete([{"role": "user", "content": "hello"}])

        self.assertTrue(res["success"])
        self.assertEqual(res["provider"], "Gemini_Free")
        self.assertEqual(res["content"], "Gemini fallback answer")
        mock_gemini.assert_called_once()

    def test_preferred_provider_tried_first(self):
        router = FreeAIProviderRouter()
        env_patch = {
            "GROQ_API_KEY": "fake-groq-key",
            "GEMINI_API_KEY": "fake-gemini-key",
        }
        with patch.dict(os.environ, env_patch, clear=False), patch.object(
            router, "_query_gemini_native", return_value="Preferred Gemini"
        ) as mock_gemini, patch.object(
            router, "_query_openai_compatible"
        ) as mock_openai:
            res = router.chat_complete(
                [{"role": "user", "content": "hello"}],
                preferred_provider="Gemini_Free",
            )

        self.assertTrue(res["success"])
        self.assertEqual(res["provider"], "Gemini_Free")
        mock_gemini.assert_called_once()
        mock_openai.assert_not_called()

    def test_query_gemini_native_formats_payload_and_parses_response(self):
        router = FreeAIProviderRouter()
        fake_response_body = json.dumps(
            {"candidates": [{"content": {"parts": [{"text": "OK from Gemini"}]}}]}
        ).encode("utf-8")
        mock_resp = MagicMock()
        mock_resp.read.return_value = fake_response_body
        mock_resp.__enter__.return_value = mock_resp

        with patch("urllib.request.urlopen", return_value=mock_resp) as mock_urlopen:
            out = router._query_gemini_native(
                url_template="https://example.test/{model}?key={key}",
                api_key="test-key",
                model="gemini-2.0-flash",
                messages=[
                    {"role": "system", "content": "sys"},
                    {"role": "assistant", "content": "prev"},
                    {"role": "user", "content": "q"},
                ],
                temperature=0.2,
            )

        self.assertEqual(out, "OK from Gemini")
        req_arg = mock_urlopen.call_args[0][0]
        sent = json.loads(req_arg.data.decode("utf-8"))
        self.assertEqual([c["role"] for c in sent["contents"]], ["user", "model", "user"])


class TestBackgroundAgent(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp(prefix="jit_agent_test_")
        self.state_file = os.path.join(self.test_dir, "state.json")

    def tearDown(self):
        shutil.rmtree(self.test_dir, ignore_errors=True)

    def test_default_tools_and_custom_tool_registration(self):
        agent = BackgroundAgent(name="TestWorker", state_file=self.state_file)
        target = os.path.join(self.test_dir, "notes.txt")

        write_res = agent.tools["write_file"](f"{target}:::hello world")
        self.assertIn("Successfully wrote 11 characters", write_res)
        self.assertEqual(agent.tools["read_file"](target), "hello world")

        bad_write = agent.tools["write_file"]("missing_separator")
        self.assertIn("Error:", bad_write)

        agent.register_tool("upper", lambda s: s.upper())
        self.assertEqual(agent.tools["upper"]("jit"), "JIT")

    def test_run_goal_tool_loop_and_state_persistence(self):
        agent = BackgroundAgent(name="LoopWorker", state_file=self.state_file, max_iterations=5)
        out_file = os.path.join(self.test_dir, "result.txt")

        replies = [
            {"success": True, "content": json.dumps({"action": "write_file", "input": f"{out_file}:::done"})},
            {"success": True, "content": json.dumps({"action": "finish", "output": "File created"})},
        ]
        with patch.object(agent.router, "chat_complete", side_effect=replies):
            result = agent.run_goal("Create result.txt")

        self.assertEqual(result, "File created")
        self.assertTrue(os.path.exists(out_file))
        self.assertEqual(agent.state["tasks_completed"], 1)

        reloaded = BackgroundAgent(name="LoopWorker", state_file=self.state_file)
        self.assertEqual(reloaded.state["tasks_completed"], 1)
        self.assertEqual(len(reloaded.state["history"]), 1)

    def test_run_goal_max_iterations_guard(self):
        agent = BackgroundAgent(name="BoundedWorker", state_file=self.state_file, max_iterations=2)
        with patch.object(
            agent.router,
            "chat_complete",
            return_value={"success": True, "content": '{"action": "unknown_tool", "input": "x"}'},
        ):
            result = agent.run_goal("Loop forever")
        self.assertIn("Max iterations reached", result)


class TestPackager(unittest.TestCase):
    def test_package_agent_missing_entry_returns_false(self):
        self.assertFalse(package_agent(entry_script="__does_not_exist__.py"))

    def test_package_agent_invokes_pyinstaller(self):
        with tempfile.NamedTemporaryFile(suffix=".py", delete=False) as tf:
            entry_path = tf.name
        try:
            mock_proc = MagicMock(returncode=0)
            with patch("subprocess.run", return_value=mock_proc) as mock_run:
                ok = package_agent(
                    entry_script=entry_path,
                    app_name="TestAgent",
                    headless=True,
                    icon_path="__no_icon__.ico",
                )
            self.assertTrue(ok)
            cmd = mock_run.call_args[0][0]
            self.assertIn("PyInstaller", cmd)
            self.assertIn("--onefile", cmd)
            self.assertIn("--noconsole", cmd)
            self.assertIn("TestAgent", cmd)
        finally:
            os.remove(entry_path)


if __name__ == "__main__":
    unittest.main()
