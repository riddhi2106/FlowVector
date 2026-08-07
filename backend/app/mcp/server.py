"""FlowVector MCP server — expose cash-flow and document tools to AI agents."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any
from uuid import UUID

from mcp.server.mcpserver import MCPServer

from app.core.auth import DEV_TENANT_ID, tenant_id_ctx
from app.core.config import settings
from app.services.cash_flow_service import run_cash_flow_analysis
from app.services.extraction_pipeline import (
    get_dashboard_summary as fetch_dashboard_summary,
    get_run_detail,
    list_run_history,
)
from app.services.llm_service import active_llm_provider, is_google_llm_configured
from app.services.plaid_cash_flow_service import get_plaid_status, sync_project_plaid
from app.services.project_service import list_user_projects

mcp = MCPServer(
    name="flowvector",
    title="FlowVector",
    description=(
        "Document intelligence and cash-flow analysis for small businesses. "
        "Extract data from invoices/receipts/bank statements, sync Plaid transactions, "
        "and run predictions with deduplication."
    ),
    version="0.1.0",
    instructions=(
        "Start with list_projects to get a project_id. "
        "Use get_cashflow_analysis for runway, forecasts, and insights. "
        "Use list_extractions and get_extraction_detail for document runs."
    ),
)


def _mcp_tenant_id() -> UUID:
    if settings.mcp_tenant_id:
        return UUID(settings.mcp_tenant_id)
    return DEV_TENANT_ID


def _set_mcp_tenant() -> None:
    tenant_id_ctx.set(_mcp_tenant_id())


def _dump(value: Any) -> Any:
    if hasattr(value, "model_dump"):
        return value.model_dump(mode="json")
    if isinstance(value, list):
        return [_dump(v) for v in value]
    return value


def _parse_uuid(value: str, label: str) -> UUID:
    try:
        return UUID(value)
    except ValueError as exc:
        raise ValueError(f"Invalid {label}: {value}") from exc


@mcp.tool(
    title="List projects",
    description="List business projects available for document extraction and cash-flow analysis.",
)
async def list_projects() -> dict[str, Any]:
    _set_mcp_tenant()
    result = list_user_projects()
    return _dump(result)


@mcp.tool(
    title="Cash-flow analysis",
    description=(
        "Full cash-flow analysis for a project: metrics, runway, monthly forecast, "
        "deduplication summary, insights, and AI narrative."
    ),
)
async def get_cashflow_analysis(project_id: str) -> dict[str, Any]:
    _set_mcp_tenant()
    result = await run_cash_flow_analysis(_parse_uuid(project_id, "project_id"))
    return _dump(result)


@mcp.tool(
    title="Dashboard summary",
    description="High-level extraction stats and recent runs for a project.",
)
async def get_dashboard_summary(project_id: str) -> dict[str, Any]:
    _set_mcp_tenant()
    result = fetch_dashboard_summary(_parse_uuid(project_id, "project_id"))
    return _dump(result)


@mcp.tool(
    title="List extractions",
    description="List recent document extraction runs for a project.",
)
async def list_extractions(project_id: str, limit: int = 20) -> dict[str, Any]:
    _set_mcp_tenant()
    if limit < 1 or limit > 100:
        raise ValueError("limit must be between 1 and 100")
    runs = list_run_history(limit=limit, project_id=_parse_uuid(project_id, "project_id"))
    return {"runs": _dump(runs.runs)}


@mcp.tool(
    title="Extraction detail",
    description="Get structured extraction output for a single run (invoice, receipt, bank statement, etc.).",
)
async def get_extraction_detail(run_id: str) -> dict[str, Any]:
    _set_mcp_tenant()
    detail = get_run_detail(_parse_uuid(run_id, "run_id"))
    if not detail:
        raise ValueError(f"Extraction run not found: {run_id}")
    return _dump(detail)


@mcp.tool(
    title="Plaid connection status",
    description="Check whether a project has a linked Plaid bank account and last sync info.",
)
async def get_plaid_connection_status(project_id: str) -> dict[str, Any]:
    _set_mcp_tenant()
    result = get_plaid_status(_parse_uuid(project_id, "project_id"))
    return _dump(result)


@mcp.tool(
    title="Sync Plaid transactions",
    description="Pull latest transactions from a linked Plaid account into cash-flow analysis.",
)
async def sync_plaid_transactions(project_id: str) -> dict[str, Any]:
    _set_mcp_tenant()
    result = sync_project_plaid(_parse_uuid(project_id, "project_id"))
    return _dump(result)


@mcp.tool(
    title="LLM status",
    description="Report which LLM provider is active (Google Gemma vs Ollama fallback).",
)
async def get_llm_status() -> dict[str, Any]:
    return {
        "provider": active_llm_provider(),
        "google_configured": is_google_llm_configured(),
        "gemma_model": settings.gemma_model,
        "ollama_model": settings.ollama_model,
    }


# Streamable HTTP ASGI app (mounted at /mcp on the FastAPI app)
mcp_http_app = mcp.streamable_http_app(
    streamable_http_path="/",
    stateless_http=True,
)


@asynccontextmanager
async def mcp_lifespan():
    """Optional lifespan hook if the host app manages MCP session state."""
    async with mcp.session_manager.run():
        yield
