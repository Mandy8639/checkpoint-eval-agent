import checkpoint_eval.mcp_server as server
from checkpoint_eval.tools import ALLOWED_TOOLS


def test_mcp_server_exposes_three_tool_functions():
    names = [
        name
        for name in ("checkpoint_search", "regression_check", "report_draft")
        if hasattr(server, name)
    ]
    assert names == ALLOWED_TOOLS


def test_mcp_wrappers_delegate_to_tools():
    result = server.regression_check("SC-01")
    assert result["regression"] is True
    draft = server.report_draft(["SC-19"])
    assert draft["published"] is False
    hits = server.checkpoint_search("billing scenario", "SC-01")
    assert hits[0]["id"] == "SC-01"
