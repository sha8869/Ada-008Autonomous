import json
import os
import chromadb
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI

CHROMA_PATH = os.getenv("CHROMA_PATH", "./chroma_memory_db")
GROQ_BASE_URL = "https://api.groq.com/openai/v1"

# Uses ChromaDB's built-in lightweight ONNX all-MiniLM-L6-v2 embeddings (zero PyTorch needed)
_chroma_client = chromadb.PersistentClient(path=CHROMA_PATH)


def _get_collection(session_id: str):
    safe_sid = "".join(c for c in session_id if c.isalnum() or c in ("-", "_")) or "default"
    return _chroma_client.get_or_create_collection(name=f"session_{safe_sid}")


def _get_extractor_llm(api_key: str):
    return ChatOpenAI(
        model=os.getenv("ADA_MEM_MODEL", "llama-3.1-8b-instant"),
        api_key=api_key,
        base_url=GROQ_BASE_URL,
        temperature=0,
        model_kwargs={"response_format": {"type": "json_object"}},
    )


def extract_important_points(user_input: str, agent_response: str, api_key: str) -> list[str]:
    """Uses Groq Llama 3.1 8B in strict JSON mode to filter and extract durable facts."""
    if not api_key:
        return []

    llm = _get_extractor_llm(api_key)
    prompt = ChatPromptTemplate.from_template("""
    You are a strict data extraction unit.
    Analyze the interaction and extract ONLY persistent, high-level user preferences, project architectures, or core goals.

    CRITICAL INSTRUCTION: IGNORE all routine system actions, tool executions, file paths, file creation confirmations, and conversational filler.

    You MUST respond in this EXACT JSON schema:
    {{
        "has_important_info": true,
        "facts": ["Extracted Fact 1", "Extracted Fact 2"]
    }}

    If there are no high-level architectural goals or user preferences, set "has_important_info" to false and leave the array empty.

    User Input: {user_input}
    Agent Output: {agent_response}
    """)

    chain = prompt | llm
    try:
        result = chain.invoke({"user_input": user_input, "agent_response": agent_response})
        data = json.loads(result.content)
        if data.get("has_important_info") is True and isinstance(data.get("facts"), list):
            return [str(f).strip() for f in data["facts"] if str(f).strip()]
        return []
    except Exception:
        return []


def save_memory(session_id: str, user_input: str, agent_response: str, api_key: str):
    """Saves validated JSON facts into ChromaDB."""
    extracted_facts = extract_important_points(user_input, agent_response, api_key)
    if not extracted_facts:
        return

    col = _get_collection(session_id)
    import uuid
    ids = [uuid.uuid4().hex for _ in extracted_facts]
    col.add(
        ids=ids,
        documents=extracted_facts,
        metadatas=[{"source": "user_interaction"}] * len(extracted_facts),
    )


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
