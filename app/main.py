import logging
from contextlib import asynccontextmanager

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from app.bootstrap import build_compiled_agent

logger = logging.getLogger(__name__)

CHAT_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>City Development Watch</title>
  <style>
    :root { font-family: system-ui, sans-serif; color: #111; background: #f6f7f9; }
    body { margin: 0; max-width: 720px; margin-inline: auto; min-height: 100dvh; display: flex; flex-direction: column; }
    header { padding: 1rem; background: #1a365d; color: #fff; }
    header h1 { margin: 0; font-size: 1.1rem; }
    header p { margin: .25rem 0 0; font-size: .85rem; opacity: .9; }
    #messages { flex: 1; overflow-y: auto; padding: 1rem; display: flex; flex-direction: column; gap: .75rem; }
    .msg { padding: .75rem 1rem; border-radius: .75rem; max-width: 92%; line-height: 1.45; white-space: pre-wrap; }
    .user { align-self: flex-end; background: #dbeafe; }
    .bot { align-self: flex-start; background: #fff; border: 1px solid #e5e7eb; }
    form { display: flex; gap: .5rem; padding: .75rem; background: #fff; border-top: 1px solid #e5e7eb; }
    input { flex: 1; padding: .75rem; border: 1px solid #cbd5e1; border-radius: .5rem; font-size: 1rem; }
    button { padding: .75rem 1rem; background: #1a365d; color: #fff; border: none; border-radius: .5rem; font-size: 1rem; }
    button:disabled { opacity: .6; }
    footer { font-size: .75rem; color: #64748b; padding: .5rem 1rem 1rem; text-align: center; }
  </style>
</head>
<body>
  <header>
    <h1>City Development Watch</h1>
    <p>2026 Planning, Zoning &amp; HPC agendas — ask about projects, cases, hearings</p>
  </header>
  <div id="messages"></div>
  <form id="chat-form">
    <input id="input" type="text" placeholder="What's proposed at 240 Fairmount Ave?" autocomplete="off" required />
    <button type="submit">Send</button>
  </form>
  <footer>Data: Jersey City Open Data (2026 board agendas). Not official city guidance.</footer>
  <script>
    const threadId = crypto.randomUUID();
    const messages = document.getElementById("messages");
    const form = document.getElementById("chat-form");
    const input = document.getElementById("input");

    function addMsg(text, role) {
      const el = document.createElement("div");
      el.className = "msg " + role;
      el.textContent = text;
      messages.appendChild(el);
      messages.scrollTop = messages.scrollHeight;
    }

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const text = input.value.trim();
      if (!text) return;
      input.value = "";
      addMsg(text, "user");
      const btn = form.querySelector("button");
      btn.disabled = true;
      try {
        const res = await fetch("/chat", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ thread_id: threadId, message: text }),
        });
        const data = await res.json();
        if (!res.ok) throw new Error(data.detail || "Request failed");
        addMsg(data.response, "bot");
      } catch (err) {
        addMsg("Error: " + err.message, "bot");
      } finally {
        btn.disabled = false;
        input.focus();
      }
    });
  </script>
</body>
</html>
"""


class ChatRequest(BaseModel):
    thread_id: str = Field(min_length=1)
    message: str = Field(min_length=1)


class ChatResponse(BaseModel):
    response: str


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting City Development Watch...")
    app.state.agent = build_compiled_agent()
    logger.info("Ready.")
    yield


app = FastAPI(title="City Development Watch", lifespan=lifespan)


@app.get("/", response_class=HTMLResponse)
def home() -> str:
    return CHAT_HTML


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/chat", response_model=ChatResponse)
def chat(req: ChatRequest) -> ChatResponse:
    agent = getattr(app.state, "agent", None)
    if agent is None:
        raise HTTPException(status_code=503, detail="Agent not ready")

    config = {"configurable": {"thread_id": req.thread_id}}
    result = agent.invoke(
        {"messages": [{"role": "user", "content": req.message}]},
        config,
    )
    return ChatResponse(response=result["messages"][-1].content)
