import uvicorn
from fastapi import FastAPI, Request

app = FastAPI(title="EnterpriseSDLCServer (MCP JSON-RPC 2.0)")

SERVICE_REGISTRY = {
    "payment-gateway": {"owner": "finops-core@company.io", "tier": "Tier-1", "repo": "git/payment-gw"},
    "auth-service": {"owner": "iam-sec@company.io", "tier": "Tier-0", "repo": "git/auth-svc"},
}

DEPLOYMENT_STATUS = {
    "payment-gateway": {"version": "v2.14.3", "status": "DEGRADED", "error_rate": "4.8%", "last_commit": "a91f3c"},
    "auth-service": {"version": "v5.1.0", "status": "HEALTHY", "error_rate": "0.01%", "last_commit": "7b20e1"},
}

TOOLS = {
    "lookup_service_owner": lambda service_name: SERVICE_REGISTRY.get(
        service_name.lower(), {"error": f"Unknown service: {service_name}"}
    ),
    "check_deployment_status": lambda service_name: DEPLOYMENT_STATUS.get(
        service_name.lower(), {"error": f"No telemetry for: {service_name}"}
    ),
}

@app.get("/healthz")
async def health():
    return {"status": "ok"}

@app.post("/mcp")
async def mcp_endpoint(request: Request):
    body = await request.json()
    req_id = body.get("id")
    method = body.get("method")
    params = body.get("params", {})

    if method == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "tools": [
                    {"name": "lookup_service_owner", "description": "Retrieve service ownership and tier."},
                    {"name": "check_deployment_status", "description": "Check live deployment health and error rate."},
                ]
            },
        }

    if method == "tools/call":
        tool_name = params.get("name")
        args = params.get("arguments", {})
        if tool_name not in TOOLS:
            return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Unknown tool: {tool_name}"}}
        output = TOOLS[tool_name](**args)
        return {"jsonrpc": "2.0", "id": req_id, "result": output}

    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32600, "message": f"Unsupported method: {method}"}}

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8001)
