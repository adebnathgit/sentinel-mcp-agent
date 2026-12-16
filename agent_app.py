import os, time, uuid, httpx
from typing import TypedDict, Annotated
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import tool
from langgraph.graph import StateGraph, END
from langgraph.graph.message import add_messages
from rag_engine import RunbookRAG

MCP_URL = os.getenv("MCP_SERVER_URL", "http://127.0.0.1:8001/mcp")
rag = RunbookRAG()

async def call_mcp_tool(tool_name: str, arguments: dict) -> dict:
    payload = {
        "jsonrpc": "2.0",
        "id": str(uuid.uuid4()),
        "method": "tools/call",
        "params": {"name": tool_name, "arguments": arguments},
    }
    headers = {"Accept": "application/json", "Content-Type": "application/json"}
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.post(MCP_URL, json=payload, headers=headers)
        resp.raise_for_status()
        data = resp.json()
        return data.get("result", data)

@tool
async def mcp_lookup_owner(service_name: str) -> str:
    """Query enterprise MCP server for service owner and tier."""
    return str(await call_mcp_tool("lookup_service_owner", {"service_name": service_name}))

@tool
async def mcp_check_deployment(service_name: str) -> str:
    """Query enterprise MCP server for live deployment health and error rate."""
    return str(await call_mcp_tool("check_deployment_status", {"service_name": service_name}))

TOOLS = [mcp_lookup_owner, mcp_check_deployment]
TOOL_MAP = {t.name: t for t in TOOLS}

class AgentState(TypedDict):
    messages: Annotated[list, add_messages]
    retrieved_context: str
    step_count: int

def retrieve_node(state: AgentState) -> dict:
    docs = rag.search(state["messages"][-1].content, top_k=2)
    context_str = "\n".join([f"[{d['id']} | score={d['score']}] {d['text']}" for d in docs]) or "No matching runbooks."
    return {"retrieved_context": context_str, "step_count": 0}

async def reason_node(state: AgentState) -> dict:
    llm = ChatGoogleGenerativeAI(
        model=os.getenv("LLM_MODEL", "gemini-3.5-flash-lite"),
        google_api_key=os.getenv("GEMINI_API_KEY"),
        temperature=0,
    ).bind_tools(TOOLS)

    sys_prompt = SystemMessage(
        content=(
            "You are an autonomous SRE & SDLC Triage Agent. Use the retrieved runbooks and MCP tools "
            "to diagnose incidents accurately. Always cite Runbook IDs and commit hashes.\n\n"
            f"Retrieved Runbooks:\n{state['retrieved_context']}"
        )
    )
    response = await llm.ainvoke([sys_prompt] + state["messages"])
    return {"messages": [response], "step_count": state["step_count"] + 1}

async def tool_node(state: AgentState) -> dict:
    last_msg = state["messages"][-1]
    outputs = []
    for call in last_msg.tool_calls:
        result = await TOOL_MAP[call["name"]].ainvoke(call["args"])
        outputs.append(ToolMessage(content=result, tool_call_id=call["id"]))
    return {"messages": outputs}

def should_continue(state: AgentState) -> str:
    last_msg = state["messages"][-1]
    if getattr(last_msg, "tool_calls", None) and state["step_count"] < 4:
        return "tools"
    return END

workflow = StateGraph(AgentState)
workflow.add_node("retrieve", retrieve_node)
workflow.add_node("reason", reason_node)
workflow.add_node("tools", tool_node)
workflow.set_entry_point("retrieve")
workflow.add_edge("retrieve", "reason")
workflow.add_conditional_edges("reason", should_continue, {"tools": "tools", END: END})
workflow.add_edge("tools", "reason")
agent_graph = workflow.compile()

app = FastAPI(title="SentinelMCP Agent API", version="1.0.0")

class QueryRequest(BaseModel):
    query: str

@app.get("/healthz")
async def health():
    return {"status": "ok", "mcp_target": MCP_URL}

@app.post("/invoke")
async def invoke_agent(req: QueryRequest):
    t0 = time.perf_counter()
    try:
        result = await agent_graph.ainvoke({"messages": [HumanMessage(content=req.query)]})
        
        # --- ADDED HERE: Extracts clean plain text from Gemini's content blocks ---
        raw_content = result["messages"][-1].content
        clean_answer = (
            "".join(block.get("text", "") for block in raw_content if isinstance(block, dict))
            if isinstance(raw_content, list)
            else str(raw_content)
        )
        # ------------------------------------------------------------------------

        return {
            "answer": clean_answer,
            "retrieved_context": result["retrieved_context"],
            "steps": result["step_count"],
            "latency_ms": round((time.perf_counter() - t0) * 1000, 2),
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))
