# SentinelMCP: Autonomous Agentic SRE & SDLC Triage System

**SentinelMCP** is a production-ready, containerized Agentic AI proof-of-concept designed for autonomous Site Reliability Engineering (SRE) and Software Development Life Cycle (SDLC) incident triage. It combines **Agentic Retrieval-Augmented Generation (RAG)**, **Model Context Protocol (MCP)** tool execution, and **LangGraph** state-machine orchestration across decoupled Kubernetes microservices.

---

## Architecture Overview

```text
                        ┌─────────────────────────────────────────┐
                        │           Client / API Gateway          │
                        │        POST /invoke  |  GET /healthz    │
                        └────────────────────┬────────────────────┘
                                             │
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────┐
│                       Kubernetes Pod: langgraph-agent-api (Port 8000)              │
│                                                                                    │
│  ┌───────────────────┐     ┌────────────────────────┐     ┌─────────────────────┐  │
│  │   Retrieve Node   │────▶│      Reason Node       │────▶│     Tool Node       │  │
│  │  FAISS + FastEmbed│     │ LangGraph + Gemini 3.5 │◀────│ MCP JSON-RPC Client │  │
│  │ (bge-small-en-v1.5│     │      Flash-Lite        │     └──────────┬──────────┘  │
│  └───────────────────┘     └────────────────────────┘                │             │
└──────────────────────────────────────────────────────────────────────┼─────────────┘
                                                                       │ JSON-RPC 2.0
                                                                       │ over HTTP
                                                                       ▼
┌────────────────────────────────────────────────────────────────────────────────────┐
│                       Kubernetes Pod: sdlc-mcp-server (Port 8001)                  │
│                                                                                    │
│  ┌────────────────────────────────────┐    ┌────────────────────────────────────┐  │
│  │   Tool: lookup_service_owner       │    │   Tool: check_deployment_status    │  │
│  │   (Service Registry & Tiering)     │    │   (Live Telemetry & Commit Hashes) │  │
│  └────────────────────────────────────┘    └────────────────────────────────────┘  │
└────────────────────────────────────────────────────────────────────────────────────┘
