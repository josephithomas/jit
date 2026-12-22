/**
 * Titus Library Chatbot — lightweight embeddable widget
 *
 * Usage on Weebly (or any site):
 *   <div id="titus-chat-root"></div>
 *   <script>
 *     window.TITUS_CHAT_API = "https://your-api-host";  // optional override
 *   </script>
 *   <script src="https://your-api-host/static/titus-chat.js"></script>
 */
(function () {
  "use strict";

  const API_BASE =
    (typeof window !== "undefined" && window.TITUS_CHAT_API) ||
    (document.currentScript && document.currentScript.src
      ? new URL(document.currentScript.src).origin
      : "http://localhost:8000");

  const TITLE = "Titus Library Assistant";
  const PLACEHOLDER =
    "Ask about library rules, staff, OPAC, syllabi, question papers…";
  const PRIMARY = "#1a365d";

  function createStyles() {
    const css = `
      #titus-chat-fab {
        position: fixed; bottom: 24px; right: 24px; z-index: 99999;
        width: 56px; height: 56px; border-radius: 50%;
        background: ${PRIMARY}; color: #fff; border: none; cursor: pointer;
        box-shadow: 0 4px 14px rgba(0,0,0,.25); font-size: 24px;
        display: flex; align-items: center; justify-content: center;
      }
      #titus-chat-panel {
        position: fixed; bottom: 90px; right: 24px; z-index: 99999;
        width: 360px; max-width: calc(100vw - 32px); height: 480px;
        background: #fff; border-radius: 12px;
        box-shadow: 0 8px 32px rgba(0,0,0,.18);
        display: none; flex-direction: column; overflow: hidden;
        font-family: system-ui, -apple-system, sans-serif;
      }
      #titus-chat-panel.open { display: flex; }
      #titus-chat-header {
        background: ${PRIMARY}; color: #fff; padding: 12px 16px;
        font-weight: 600; font-size: 15px; display: flex;
        justify-content: space-between; align-items: center;
      }
      #titus-chat-header button {
        background: transparent; border: none; color: #fff;
        font-size: 20px; cursor: pointer; line-height: 1;
      }
      #titus-chat-messages {
        flex: 1; overflow-y: auto; padding: 12px; background: #f7fafc;
      }
      .titus-msg {
        margin-bottom: 10px; max-width: 90%; padding: 8px 12px;
        border-radius: 10px; font-size: 14px; line-height: 1.45;
        white-space: pre-wrap;
      }
      .titus-msg.user {
        background: ${PRIMARY}; color: #fff; margin-left: auto;
      }
      .titus-msg.bot {
        background: #fff; border: 1px solid #e2e8f0; color: #1a202c;
      }
      .titus-msg .sources {
        margin-top: 6px; font-size: 12px; color: #4a5568;
      }
      .titus-msg .sources a { color: #2b6cb0; }
      #titus-chat-form {
        display: flex; border-top: 1px solid #e2e8f0; padding: 8px;
        background: #fff;
      }
      #titus-chat-input {
        flex: 1; border: 1px solid #cbd5e0; border-radius: 8px;
        padding: 8px 10px; font-size: 14px; outline: none;
      }
      #titus-chat-input:focus { border-color: ${PRIMARY}; }
      #titus-chat-send {
        margin-left: 8px; background: ${PRIMARY}; color: #fff;
        border: none; border-radius: 8px; padding: 0 14px;
        cursor: pointer; font-weight: 600;
      }
      #titus-chat-send:disabled { opacity: .6; cursor: not-allowed; }
    `;
    const style = document.createElement("style");
    style.textContent = css;
    document.head.appendChild(style);
  }

  function createUI() {
    const fab = document.createElement("button");
    fab.id = "titus-chat-fab";
    fab.title = TITLE;
    fab.innerHTML = "💬";
    fab.setAttribute("aria-label", "Open library chat");

    const panel = document.createElement("div");
    panel.id = "titus-chat-panel";
    panel.innerHTML = `
      <div id="titus-chat-header">
        <span>${TITLE}</span>
        <button type="button" aria-label="Close">×</button>
      </div>
      <div id="titus-chat-messages"></div>
      <form id="titus-chat-form">
        <input id="titus-chat-input" type="text" placeholder="${PLACEHOLDER}" autocomplete="off" />
        <button id="titus-chat-send" type="submit">Send</button>
      </form>
    `;

    document.body.appendChild(fab);
    document.body.appendChild(panel);

    const messages = panel.querySelector("#titus-chat-messages");
    const form = panel.querySelector("#titus-chat-form");
    const input = panel.querySelector("#titus-chat-input");
    const sendBtn = panel.querySelector("#titus-chat-send");
    const closeBtn = panel.querySelector("#titus-chat-header button");

    function addMessage(text, role, sources) {
      const div = document.createElement("div");
      div.className = "titus-msg " + role;
      div.textContent = text;
      if (sources && sources.length) {
        const src = document.createElement("div");
        src.className = "sources";
        src.innerHTML =
          "Sources: " +
          sources
            .map(
              (s) =>
                `<a href="${s.url}" target="_blank" rel="noopener">${s.title || s.url}</a>`
            )
            .join(" · ");
        div.appendChild(src);
      }
      messages.appendChild(div);
      messages.scrollTop = messages.scrollHeight;
    }

    addMessage(
      "Hello! I can help with library rules, staff, OPAC, syllabi, question papers, open-access resources and more. How may I assist you?",
      "bot"
    );

    fab.addEventListener("click", () => {
      panel.classList.toggle("open");
      if (panel.classList.contains("open")) input.focus();
    });
    closeBtn.addEventListener("click", () => panel.classList.remove("open"));

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const text = input.value.trim();
      if (!text) return;
      input.value = "";
      addMessage(text, "user");
      sendBtn.disabled = true;

      try {
        const res = await fetch(API_BASE + "/chat", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ message: text }),
        });
        if (!res.ok) throw new Error("HTTP " + res.status);
        const data = await res.json();
        addMessage(data.answer || "No answer returned.", "bot", data.sources);
      } catch (err) {
        addMessage(
          "Sorry, I could not reach the assistant right now. Please try again later.",
          "bot"
        );
        console.error("Titus chat error:", err);
      } finally {
        sendBtn.disabled = false;
        input.focus();
      }
    });
  }

  function init() {
    if (document.getElementById("titus-chat-fab")) return;
    createStyles();
    createUI();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
