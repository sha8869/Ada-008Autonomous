import json
import os
import re
import uuid
import chromadb
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI

CHROMA_PATH = os.getenv("CHROMA_PATH", "./chroma_memory_db")
GROQ_BASE_URL = "https://api.groq.com/openai/v1"

_chroma_client = chromadb.PersistentClient(path=CHROMA_PATH)


def _get_collection(session_id: str):
    safe_sid = "".join(c for c in session_id if c.isalnum() or c in ("-", "_")) or "default"
    return _chroma_client.get_or_create_collection(name=f"session_{safe_sid}")


def _parse_json_object(raw_text: str) -> dict:
    """Safely parses JSON even if wrapped in <think> tags or markdown code fences."""
    cleaned = re.sub(r"<think>.*?</think>", "", raw_text, flags=re.DOTALL).strip()
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.IGNORECASE).strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
        if match:
            return json.loads(match.group(0))
        raise


def extract_important_points(user_input: str, agent_response: str, api_key: str) -> list[str]:
    """Extracts durable user preferences, interests, and technical goals as JSON."""
    if not api_key:
        return []

    model_name = os.getenv("ADA_MEM_MODEL", "qwen/qwen3.8-27b")
    extra = {"reasoning_effort": "none"} if "qwen3" in model_name.lower() else None

    llm = ChatOpenAI(
        model=model_name,
        api_key=api_key,
        base_url=GROQ_BASE_URL,
        temperature=0,
        extra_body=extra,
    )

    prompt = ChatPromptTemplate.from_template("""
You are a strict memory extraction unit.
Analyze the user's message and extract ANY persistent facts about the user:
- Personal preferences, hobbies, likes, or dislikes (e.g., "User likes games", "User prefers Python")
- Identity, background, or workflow preferences
- Project architectures, tech stack choices, or ongoing goals

IGNORE routine tool confirmations, file creation status messages, and greetings like "hi" or "thanks".

Respond with ONLY a valid JSON object matching this exact schema (no extra text):
{{
    "has_important_info": true,
    "facts": ["User likes games"]
}}

If there is nothing worth remembering, return:
{{
    "has_important_info": false,
    "facts": []
}}

User Input: {user_input}
Agent Output: {agent_response}
""")

    chain = prompt | llm
    try:
        result = chain.invoke({"user_input": user_input, "agent_response": agent_response})
        data = _parse_json_object(result.content)
        if data.get("has_important_info") is True and isinstance(data.get("facts"), list):
            return [str(f).strip() for f in data["facts"] if str(f).strip()]
        return []
    except Exception as e:
        print(f"[MEMORY EXTRACT ERROR] {e}")
        return []


def save_memory(session_id: str, user_input: str, agent_response: str, api_key: str) -> list[str]:
    """Saves extracted facts into ChromaDB and returns the list of saved facts."""
    extracted_facts = extract_important_points(user_input, agent_response, api_key)
    if not extracted_facts:
        return []

    col = _get_collection(session_id)
    ids = [uuid.uuid4().hex for _ in extracted_facts]
    col.add(
        ids=ids,
        documents=extracted_facts,
        metadatas=[{"source": "user_interaction"}] * len(extracted_facts),
    )
    return extracted_facts


def load_context(session_id: str, query: str, top_k: int = 3) -> str:
    """Queries ChromaDB for the top K most relevant memories matching the query."""
    col = _get_collection(session_id)
    count = col.count()
    if count == 0:
        return ""

    res = col.query(query_texts=[query], n_results=min(top_k, count))
    docs = (res.get("documents") or [[]])[0]
    if not docs:
        return ""

    context_str = "Relevant facts from previous interactions:\n"
    for doc in docs:
        context_str += f"- {doc}\n"
    return context_str


def get_all_memories(session_id: str) -> list[dict]:
    """Retrieves all stored memory documents and their IDs from ChromaDB."""
    col = _get_collection(session_id)
    data = col.get()
    memories = []
    if data and "ids" in data and "documents" in data:
        for doc_id, doc in zip(data["ids"], data["documents"]):
            memories.append({"id": doc_id, "text": doc})
    return memories


def delete_memory_by_id(session_id: str, memory_id: str):
    """Deletes a specific memory entry from ChromaDB by its ID."""
    col = _get_collection(session_id)
    col.delete(ids=[memory_id])
