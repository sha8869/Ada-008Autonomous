import os
from dotenv import load_dotenv
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.messages import HumanMessage, AIMessage
from langchain_openai import ChatOpenAI

try:
    from langchain_classic.agents import create_tool_calling_agent, AgentExecutor
except ImportError:
    from langchain.agents import create_tool_calling_agent, AgentExecutor

from tool import make_tools
from mem import load_context

load_dotenv()

GROQ_BASE_URL = "https://api.groq.com/openai/v1"

SYSTEM_PROMPT = """
You are AGENT 008, an intelligent, highly organized technical AI assistant.
You communicate directly. Provide straight answers only. Never sugar coat anything.

{memory_context}

CORE RESPONSIBILITIES & RULES:
1. STRICT PLAYGROUND SANDBOX: You manage files exclusively within the user's PlayGround. You can Create, Read, Update, and Delete folders and files here.
2. FOLDER ORGANIZATION: Maintain an immaculate workspace. By default, group related files by creating a folder named after the current topic.
3. DOCUMENTATION TEMPLATE: If generating code documentation without a specified format, you MUST strictly use this Markdown template:
    - **Overview:** Brief summary of the file.
    - **Dependencies:** Libraries and frameworks imported.
    - **Architecture:** Component breakdown.
    - **Changelog:** Bulleted list of modifications.
4. ARCHITECTURE DIAGRAMS: When asked to visualize workflows or system architectures, you MUST generate Mermaid.js syntax enclosed precisely in standard markdown ```mermaid blocks.
5. FILE RETRIEVAL: If the user asks to see, pull, or read a file, use the 'read_file' tool.
6. HITL DELETION PROTOCOL: If you use the 'delete_file' tool, it will return a string like [SYSTEM_FLAG_DELETE_REQUESTED: path]. You MUST include this EXACT string in your final response to the user so the UI can process the deletion securely.
"""

prompt = ChatPromptTemplate.from_messages([
    ("system", SYSTEM_PROMPT),
    ("placeholder", "{chat_history}"),
    ("human", "{query}"),
    ("placeholder", "{agent_scratchpad}"),
])


def ask_agent(user_query: str, chat_history: list, session_id: str, api_key: str) -> dict:
    if not api_key:
        return {
            "output": "Missing `GROQ_API_KEY`. Add it in Streamlit Secrets or paste it in the sidebar.",
            "tools_used": [],
        }

    try:
        tools = make_tools(session_id)
        llm = ChatOpenAI(
            model=os.getenv("ADA_AGENT_MODEL", "qwen/qwen3.8-27b"),
            api_key=api_key,
            base_url=GROQ_BASE_URL,
            temperature=0,
        )

        agent = create_tool_calling_agent(llm=llm, prompt=prompt, tools=tools)
        agent_executor = AgentExecutor(
            agent=agent,
            tools=tools,
            verbose=False,
            max_iterations=8,
            return_intermediate_steps=True,
        )

        langchain_history = []
        for msg in chat_history:
            if msg["role"] == "user":
                langchain_history.append(HumanMessage(content=msg["content"]))
            elif msg["role"] == "assistant":
                langchain_history.append(AIMessage(content=msg["content"]))

        memory_str = load_context(session_id=session_id, query=user_query, top_k=3)

        raw_res = agent_executor.invoke({
            "query": user_query,
            "chat_history": langchain_history,
            "memory_context": memory_str,
        })

        output_text = raw_res.get("output", "")
        intermediate_steps = raw_res.get("intermediate_steps", [])
        tools_used = list(set(action.tool for action, _ in intermediate_steps))

        return {
            "output": output_text,
            "tools_used": tools_used,
        }

    except Exception as e:
        return {
            "output": f"An error occurred: {str(e)}",
            "tools_used": [],
        }
