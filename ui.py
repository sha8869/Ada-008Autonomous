import io
import os
import re
import threading
import uuid
import zipfile
from pathlib import Path

import streamlit as st
from streamlit_mermaid import st_mermaid

from real import ask_agent
from tool import get_playground_dir, secure_path
from mem import save_memory, get_all_memories, delete_memory_by_id

st.set_page_config(page_title="AGENT 008", page_icon="⚙️", layout="wide")

# AMOLED Black CSS Styling
st.markdown("""
<style>
    .stApp, header, [data-testid="stSidebar"] { background-color: #000000 !important; }
    [data-testid="stBottom"], [data-testid="stBottom"] > div, [data-testid="stBottom"] > div > div { background-color: #000000 !important; background: #000000 !important; }
    [data-testid="stSidebar"] { border-right: 1px solid #222 !important; }
    [data-testid="stChatMessageAvatarUser"], [data-testid="stChatMessageAvatarAssistant"], .stChatMessageAvatar { display: none !important; }
    [data-testid="stChatMessage"] { background-color: transparent !important; border: none !important; padding: 5px 0px !important; }
    [data-testid="stChatMessage"] > div { width: fit-content !important; max-width: 80% !important; padding: 12px 18px !important; border-radius: 18px !important; box-shadow: 0px 4px 10px rgba(0,0,0,0.5); }
    div[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) { flex-direction: row-reverse !important; display: flex !important; margin-left: auto !important; }
    div[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) > div { background: linear-gradient(135deg, #FF512F, #DD2476, #8A2BE2) !important; color: #FFFFFF !important; border-bottom-right-radius: 4px !important; }
    div[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarAssistant"]) { flex-direction: row !important; display: flex !important; margin-right: auto !important; }
    div[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarAssistant"]) > div { background-color: #1A1A1A !important; color: #E0E0E0 !important; border-bottom-left-radius: 4px !important; border: 1px solid #333 !important; }
    div[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarAssistant"]) > div p, div[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarAssistant"]) > div li { color: #E0E0E0 !important; }
    [data-testid="stChatInput"] { background-color: rgba(20, 20, 20, 0.6) !important; border: 1px solid #333 !important; border-radius: 20px !important; max-width: 750px !important; margin: 0 auto !important; backdrop-filter: blur(15px) !important; transition: border-color 0.3s ease, box-shadow 0.3s ease !important; }
    [data-testid="stChatInput"]:focus-within { border-color: #8A2BE2 !important; box-shadow: 0 0 5px rgba(138, 43, 226, 0.4) !important; }
    [data-testid="stChatInput"] textarea { background-color: transparent !important; color: #FFFFFF !important; }
</style>
""", unsafe_allow_html=True)

# Per-visitor isolated session state
if "session_id" not in st.session_state:
    st.session_state.session_id = uuid.uuid4().hex[:12]
if "active_tab" not in st.session_state:
    st.session_state.active_tab = "CHAT"
if "messages" not in st.session_state:
    st.session_state.messages = []
if "pending_delete_path" not in st.session_state:
    st.session_state.pending_delete_path = None

SESSION_ID = st.session_state.session_id
PLAYGROUND_DIR = get_playground_dir(SESSION_ID)

# Resolve Groq API Key from Streamlit Secrets -> env -> sidebar input
default_api_key = ""
try:
    default_api_key = st.secrets.get("GROQ_API_KEY", "")
except Exception:
    pass
if not default_api_key:
    default_api_key = os.getenv("GROQ_API_KEY", "")

col_title, col_gear = st.columns([0.85, 0.15])
with col_title:
    st.title("AGENT 008")
with col_gear:
    if st.button("⚙️ SETTINGS"):
        st.session_state.active_tab = "MEMORY"
        st.rerun()

with st.sidebar:
    st.write("### ⚙️ Navigation")
    if st.button("💬 CHAT", use_container_width=True):
        st.session_state.active_tab = "CHAT"
        st.rerun()
    if st.button("🧠 MEMORY", use_container_width=True):
        st.session_state.active_tab = "MEMORY"
        st.rerun()

    st.divider()
    api_key = default_api_key
    if not default_api_key:
        api_key = st.text_input("Groq API Key", type="password", placeholder="gsk_...")

    st.write("### 📁 PlayGround Files")
    pg_files = sorted(p for p in PLAYGROUND_DIR.rglob("*") if p.is_file())
    if not pg_files:
        st.caption("No files created yet.")
    else:
        for fpath in pg_files[:20]:
            st.caption(f"• `{fpath.relative_to(PLAYGROUND_DIR)}`")

        zip_buf = io.BytesIO()
        with zipfile.ZipFile(zip_buf, "w", zipfile.ZIP_DEFLATED) as zf:
            for fpath in pg_files:
                zf.write(fpath, arcname=str(fpath.relative_to(PLAYGROUND_DIR)))
        st.download_button(
            "⬇️ Download PlayGround (.zip)",
            data=zip_buf.getvalue(),
            file_name="ADA008_PlayGround.zip",
            mime="application/zip",
            use_container_width=True,
        )

st.divider()


def render_markdown_with_mermaid(content: str):
    """Intercepts and renders mermaid blocks dynamically."""
    if "```mermaid" in content:
        parts = content.split("```mermaid")
        st.markdown(parts[0])
        for part in parts[1:]:
            if "```" in part:
                mermaid_code, remaining = part.split("```", 1)
                st_mermaid(mermaid_code.strip())
                st.markdown(remaining)
            else:
                st.markdown("```mermaid" + part)
    else:
        st.markdown(content)


if st.session_state.active_tab == "CHAT":
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            render_markdown_with_mermaid(message["content"])

    # Human-in-the-Loop Deletion Intercept
    if st.session_state.pending_delete_path:
        st.warning(f"⚠️ AGENT REQUIRES AUTHORIZATION TO DELETE:\n\n`{st.session_state.pending_delete_path}`")
        col1, col2 = st.columns(2)
        with col1:
            if st.button("✅ APPROVE DELETION", use_container_width=True):
                try:
                    target = Path(st.session_state.pending_delete_path).resolve()
                    if not target.is_relative_to(PLAYGROUND_DIR):
                        raise ValueError("Path outside session PlayGround.")
                    os.remove(target)
                    st.session_state.messages.append({
                        "role": "assistant",
                        "content": f"**Execution Confirmed:** Deleted `{target.name}`.",
                    })
                except Exception as e:
                    st.session_state.messages.append({
                        "role": "assistant",
                        "content": f"**Execution Failed:** Could not delete file. Error: {e}",
                    })
                st.session_state.pending_delete_path = None
                st.rerun()
        with col2:
            if st.button("❌ REJECT", use_container_width=True):
                st.session_state.messages.append({
                    "role": "assistant",
                    "content": "**Execution Aborted:** User rejected deletion request.",
                })
                st.session_state.pending_delete_path = None
                st.rerun()

    if prompt := st.chat_input("Ask me anything...", disabled=bool(st.session_state.pending_delete_path)):
        with st.chat_message("user"):
            st.markdown(prompt)

        current_memory = st.session_state.messages.copy()
        st.session_state.messages.append({"role": "user", "content": prompt})

        with st.chat_message("assistant"):
            with st.spinner("Processing..."):
                result = ask_agent(prompt, current_memory, SESSION_ID, api_key)
                response_text = result["output"]
                tools_used = result["tools_used"]

                match = re.search(r"\[SYSTEM_FLAG_DELETE_REQUESTED:\s*(.*?)\]", response_text)
                if match:
                    st.session_state.pending_delete_path = match.group(1).strip()
                    response_text = response_text.replace(match.group(0), "").strip()

                formatted_response = response_text
                if tools_used:
                    formatted_response += f"\n\n---\n*🛠️ **Tools Used:** {', '.join(tools_used)}*"

                render_markdown_with_mermaid(formatted_response)

                # Non-blocking background memory extraction so UI replies immediately
                if api_key:
                    threading.Thread(
                        target=save_memory,
                        args=(SESSION_ID, prompt, response_text, api_key),
                        daemon=True,
                    ).start()

        st.session_state.messages.append({"role": "assistant", "content": formatted_response})

        if st.session_state.pending_delete_path:
            st.rerun()

elif st.session_state.active_tab == "MEMORY":
    st.subheader("🧠 Stored Agent Memories")
    memories = get_all_memories(SESSION_ID)
    if not memories:
        st.info("No persistent memories stored yet.")
    else:
        for idx, mem in enumerate(memories):
            with st.container():
                m_col1, m_col2 = st.columns([0.85, 0.15])
                with m_col1:
                    st.markdown(f"**Memory #{idx + 1}**")
                    st.markdown(mem["text"])
                with m_col2:
                    if st.button("🗑️ Delete", key=f"del_{mem['id']}"):
                        delete_memory_by_id(SESSION_ID, mem["id"])
                        st.toast("Memory deleted successfully!")
                        st.rerun()
                st.divider()
