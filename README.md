# ADA008 — Autonomous Developer Assistant

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/UI-Streamlit-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)
![LangChain](https://img.shields.io/badge/Agent-LangChain-1C3C3C?style=for-the-badge)
![ChromaDB](https://img.shields.io/badge/Memory-ChromaDB-FF6F00?style=for-the-badge)
![Ollama](https://img.shields.io/badge/Local%20LLM-Ollama-000000?style=for-the-badge)
![FastAPI](https://img.shields.io/badge/WebSocket-FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)

**ADA008 (AGENT 008)** is an autonomous developer assistant designed to execute filesystem tasks, generate technical documentation and Mermaid diagrams, and retain long-term semantic memory across conversations—all inside a strictly enforced `PlayGround` sandbox with Human-in-the-Loop (HITL) deletion protection.

It supports **100% local private execution** via Ollama (`qwen3:8b`, `qwen2.5-coder:7b`, `llama3.2`) as well as a **fast cloud deployment** mode on Streamlit Community Cloud using Groq (`qwen/qwen3.8-27b`).

---

## Key Capabilities

- **Autonomous Tool Calling:** Plans and invokes sandboxed filesystem tools (`list_directory`, `read_file`, `write_file`, `create_directory`, `delete_file`) automatically through LangChain's `AgentExecutor`.
- **Strict PlayGround Sandbox:** Every file path is resolved and validated with `secure_path()` (`Path.is_relative_to(PLAYGROUND_DIR)`). Local mode enforces an immediate `os._exit(1)` kill-switch on escape attempts; cloud mode isolates every browser session into its own directory and raises a `ValueError`.
- **Human-in-the-Loop (HITL) Deletion Gate:** The agent can never directly delete files. Calling `delete_file` emits `[SYSTEM_FLAG_DELETE_REQUESTED: <path>]`, which locks chat input in `ui.py` until the user explicitly clicks **Approve Deletion** or **Reject**.
- **Deterministic Semantic Vector Memory (`mem.py`):** Filters out routine tool chatter using JSON-mode LLM extraction and stores only durable user preferences, interests, and architectural goals in a persistent ChromaDB store (`./chroma_memory_db`).
- **AMOLED Dark UI & Built-in File Viewer (`ui.py`):** Pure-black (`#000000`) Streamlit interface with live `streamlit-mermaid` diagram rendering, tool-usage attribution, an in-app **FILES** viewer with browser-side downloads, and a **MEMORY** management tab.
- **Dual Backend Support:** Run interactively via Streamlit (`ui.py` + `real.py`) or connect external clients over WebSockets using FastAPI (`main.py` at `/ws/agent`).

---

## System Architecture

The core architecture separates the user interface (`ui.py` / WebSocket), LangChain agent orchestration (`real.py` / `main.py`), LLM inference, persistent vector memory (`mem.py`), and the sandboxed `PlayGround` filesystem (`tool.py`).

![ADA008 System Architecture](assets/01_system_architecture.png)

---

## End-to-End Execution Workflow

Each prompt flows from `ui.py` into `real.py`, retrieves the top-3 relevant facts from ChromaDB (`mem.py`), enters the autonomous tool-calling loop with `tool.py`, renders Markdown/Mermaid output, and persists newly extracted facts back into memory.

![ADA008 Execution Workflow](assets/02_execution_workflow.png)

---

## Sandbox Security & HITL Deletion Workflow

ADA008 protects the host machine with two independent security layers: boundary validation inside `secure_path()` and a mandatory human confirmation step in `ui.py` before `os.remove()` can execute.

![ADA008 Sandbox Security and HITL Deletion](assets/03_sandbox_security_hitl_workflow.png)

---

## Persistent Memory Pipeline (`mem.py`)

Rather than storing raw chat transcripts, `mem.py` runs a deterministic JSON extractor to discard routine tool confirmations and embed only durable facts into per-session ChromaDB collections.

![ADA008 Persistent Memory Pipeline](assets/04_memory_pipeline_workflow.png)

---

## Repository Structure

| File | Role | Key Details |
| --- | --- | --- |
| `ui.py` | Streamlit frontend | AMOLED black theme, Chat / Files / Memory tabs, `st_mermaid` rendering, HITL deletion intercept (`os.remove`), browser-side file download |
| `real.py` | Primary agent orchestrator | `ask_agent()`, LangChain `create_tool_calling_agent` + `AgentExecutor`, memory injection (`load_context`), model binding |
| `main.py` | FastAPI WebSocket backend | `/ws/agent` endpoint on `127.0.0.1:8000`, `qwen2.5-coder:7b`, session chat history |
| `tool.py` | Sandboxed filesystem tools | `PLAYGROUND_DIR`, `secure_path()` boundary guard, 5 LangChain `@tool` functions |
| `mem.py` | Vector memory engine | ChromaDB (`./chroma_memory_db`), `all-MiniLM-L6-v2` embeddings, JSON fact extraction (`save_memory`, `load_context`, `get_all_memories`, `delete_memory_by_id`) |
| `requirements.txt` | Python dependencies | Environment package specification |
| `assets/` | Architecture diagrams | High-resolution PNG architecture and workflow diagrams |

---

## Built-in PlayGround Tools (`tool.py`)

| Tool | Parameters | Description |
| --- | --- | --- |
| `list_directory` | `directory_path: str = ""` | Lists files and folders inside the target PlayGround directory. |
| `read_file` | `file_path: str` | Reads and returns UTF-8 contents of a file inside the PlayGround. |
| `write_file` | `file_path: str, content: str` | Automatically creates parent directories and writes UTF-8 content to disk. |
| `create_directory` | `directory_path: str` | Creates a new directory path inside the PlayGround. |
| `delete_file` | `file_path: str` | Validates file existence and returns `[SYSTEM_FLAG_DELETE_REQUESTED: <path>]` to trigger HITL approval in `ui.py`. |

---

## Quick Start

### Option 1: 100% Local Setup (Ollama)

1. **Install Prerequisites:** Python 3.11+ and [Ollama](https://ollama.com/) running locally (`ollama serve`).
2. **Pull Local Models:**
   ```bash
   ollama pull qwen3:8b
   ollama pull llama3.2
   # Optional for FastAPI WebSocket backend (main.py):
   ollama pull qwen2.5-coder:7b
   ```
3. **Install Dependencies:**
   ```bash
   python -m venv .venv
   # Windows: .venv\Scripts\activate
   # macOS / Linux: source .venv/bin/activate
   pip install -r requirements.txt
   ```
4. **Launch ADA008:**
   ```bash
   # Streamlit UI
   streamlit run ui.py

   # Or FastAPI WebSocket server (ws://127.0.0.1:8000/ws/agent)
   python main.py
   ```

### Option 2: Cloud Deployment (Streamlit Community Cloud + Groq)

1. Create a free API key at [console.groq.com](https://console.groq.com/).
2. Push the cloud-ready files (`ui.py`, `real.py`, `tool.py`, `mem.py`, `requirements.txt`) to GitHub.
3. Open [share.streamlit.io](https://share.streamlit.io/), select your repository, and set **Main file path** to `ui.py`.
4. Under **Advanced settings -> Secrets**, add:
   ```toml
   GROQ_API_KEY = "gsk_your_key_here"
   ```
5. Click **Deploy** to launch a permanent public URL powered by `qwen/qwen3.8-27b`.

---

## Hardware Notes (Local Mode)

- **Recommended:** 8 GB+ VRAM GPU (or 16 GB+ system RAM for CPU fallback) to run `qwen3:8b` alongside `llama3.2` and `all-MiniLM-L6-v2` smoothly.
- **Cloud Mode:** Runs on free CPU-only containers with zero local GPU requirements.
