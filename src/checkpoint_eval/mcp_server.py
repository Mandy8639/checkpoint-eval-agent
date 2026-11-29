"""Python MCP server exposing exactly the three checkpoint-eval tools.

Run: ``python -m checkpoint_eval.mcp_server`` (FastMCP over stdio).
The implementations live in ``checkpoint_eval.tools`` and are wrapped
here unchanged, so the MCP surface and the agent can never drift.
"""

from __future__ import annotations

from fastmcp import FastMCP

from checkpoint_eval import tools as _tools
from checkpoint_eval.tools import Case

mcp = FastMCP("checkpoint-eval-agent")


@mcp.tool()
def checkpoint_search(query: str, scenario_id: str | None = None) -> list[dict]:
    """Governed search over the synthetic scenario corpus."""
    case = Case(
        id="MCP",
        category="mcp",
        request_text=query,
        requester_id="REQ-01",
        requester_name="",
        scenario_id=scenario_id,
    )
    return [
        {"id": s["id"], "title": s["title"], "area": s["area"], "synthetic": True}
        for s in _tools.checkpoint_search(case, query)
    ]


@mcp.tool()
def regression_check(scenario_id: str) -> dict:
    """Run detectors + differ for one scenario. Changes nothing."""
    return _tools.regression_check(scenario_id)


@mcp.tool()
def report_draft(scenario_ids: list[str] | None = None) -> dict:
    """Draft the checkpoint report section. Draft only, never publishes."""
    return _tools.report_draft(scenario_ids)


if __name__ == "__main__":
    mcp.run()
