"""Repository structure, Python AST, and skill integrity checks."""

import ast
import os
import unittest

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


class TestRepositoryIntegrity(unittest.TestCase):
    def test_all_python_sources_parse_cleanly(self):
        checked = 0
        skip_dirs = {".git", "skills", "__pycache__", ".venv", "venv", ".pytest_cache"}
        for root, dirs, files in os.walk(REPO_ROOT):
            dirs[:] = [d for d in dirs if d not in skip_dirs]
            for fname in files:
                if fname.endswith(".py"):
                    fpath = os.path.join(root, fname)
                    with open(fpath, "r", encoding="utf-8-sig") as fh:
                        source = fh.read()
                    ast.parse(source, filename=fpath)
                    checked += 1
        self.assertGreater(checked, 10)

    def test_all_skill_directories_have_non_empty_skill_md(self):
        skills_dir = os.path.join(REPO_ROOT, "skills")
        self.assertTrue(os.path.isdir(skills_dir))
        skill_dirs = [
            d for d in os.listdir(skills_dir) if os.path.isdir(os.path.join(skills_dir, d))
        ]
        self.assertGreater(len(skill_dirs), 400)

        for d in skill_dirs:
            skill_md = os.path.join(skills_dir, d, "SKILL.md")
            self.assertTrue(os.path.isfile(skill_md), f"Missing SKILL.md in {d}")
            self.assertGreater(os.path.getsize(skill_md), 0, f"Empty SKILL.md in {d}")
            with open(skill_md, "r", encoding="utf-8") as fh:
                content = fh.read(4096)
            self.assertTrue(content.startswith("---"), f"Missing frontmatter in {d}/SKILL.md")
            parts = content.split("---", 2)
            self.assertGreaterEqual(len(parts), 3, f"Unclosed frontmatter in {d}/SKILL.md")
            frontmatter = parts[1]
            self.assertIn("\nname:", "\n" + frontmatter.lstrip("\r\n"), f"Missing name: in {d}/SKILL.md")
            self.assertIn("\ndescription:", "\n" + frontmatter.lstrip("\r\n"), f"Missing description: in {d}/SKILL.md")

    def test_core_repo_docs_and_pdf_spec_assets(self):
        for required in ["README.md", "AGENTS.md", "CLAUDE.md", "RULES.md", ".gitignore", "requirements.txt"]:
            self.assertTrue(
                os.path.isfile(os.path.join(REPO_ROOT, required)),
                f"Missing required repo file: {required}",
            )
        pdf_suite_dir = os.path.join(REPO_ROOT, "apps", "pdf_suite")
        self.assertTrue(os.path.isfile(os.path.join(pdf_suite_dir, "app_icon.ico")))
        with open(os.path.join(pdf_suite_dir, "App.spec"), "r", encoding="utf-8") as fh:
            spec_text = fh.read()
        self.assertNotIn("titus.ico", spec_text)
        self.assertIn("app_icon.ico", spec_text)

    def test_antigravity_skills_manifest_valid(self):
        import json

        manifest_path = os.path.join(REPO_ROOT, ".agents", "skills.json")
        self.assertTrue(os.path.isfile(manifest_path), "Missing .agents/skills.json")
        with open(manifest_path, "r", encoding="utf-8") as fh:
            manifest = json.load(fh)
        entries = manifest.get("entries", [])
        self.assertGreaterEqual(len(entries), 1)
        for entry in entries:
            base = os.path.join(REPO_ROOT, entry["path"])
            self.assertTrue(os.path.isdir(base), f"Missing skills path: {entry['path']}")
            for skill_name in entry.get("include_only", []):
                skill_md = os.path.join(base, skill_name, "SKILL.md")
                self.assertTrue(os.path.isfile(skill_md), f"Manifest references missing skill: {skill_name}")


if __name__ == "__main__":
    unittest.main()
