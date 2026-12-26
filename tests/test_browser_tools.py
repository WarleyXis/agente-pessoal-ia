from unittest.mock import Mock

import pytest

from backend.core.agent import Agent
from backend.memory import store
from backend.tools.base import RiskLevel
from backend.tools.browser_tools import OpenUrlTool, SearchWebTool


def test_open_url_tool_metadata():
    tool = OpenUrlTool()
    assert tool.name == "open_url"
    assert tool.risk_level == RiskLevel.MEDIUM


def test_search_web_tool_metadata():
    tool = SearchWebTool()
    assert tool.name == "search_web"
    assert tool.risk_level == RiskLevel.MEDIUM


def test_search_sends_nothing_when_declined(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "DB_PATH", tmp_path / "atlas.db")
    execute = Mock()
    monkeypatch.setattr(SearchWebTool, "execute", execute)
    provider = Mock()
    provider.chat.side_effect = [
        {"tool_calls": [{"function": {"name": "search_web", "arguments": {"query": "python"}}}]},
        {"content": "A pesquisa foi recusada."},
    ]
    execution = Agent(llm_provider=provider).run("pesquise sobre python na web")
    assert next(execution).arguments == {"query": "python"}
    with pytest.raises(StopIteration):
        execution.send(False)
    execute.assert_not_called()
