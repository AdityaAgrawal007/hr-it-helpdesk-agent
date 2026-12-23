"""Tests for the chat page (streamlit_app.py). Streamlit runs it without a browser;
the agent, index and tools are replaced, so no keys, network or Docker are needed."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

import app.agent.graph
import app.agent.tools
import app.rag.ingest

PAGE = str(Path(__file__).resolve().parents[1] / "streamlit_app.py")


class Index:
    def count(self):
        return 24


@pytest.fixture
def calls(monkeypatch):
    """A working setup. Returns the list of messages the page sends to the agent."""
    sent = []

    def fake_run_turn(text, session_user):
        sent.append((text, session_user))
        return {"status": "answered", "answer": "You can carry 8 days.", "sources": ["leave.md > Carry forward"]}

    monkeypatch.setenv("GOOGLE_API_KEY", "dummy")
    monkeypatch.setattr(app.agent.graph, "run_turn", fake_run_turn)
    monkeypatch.setattr(app.rag.ingest, "open_collection", lambda _: Index())
    monkeypatch.setattr(app.agent.tools.McpTools, "get_leave_balance", lambda *_: {})
    return sent


def page():
    return AppTest.from_file(PAGE, default_timeout=30).run()


def shown(at):
    return " ".join(str(e.value) for e in [*at.text, *at.caption, *at.error, *at.warning])


def test_starts_signed_in_as_the_hr_admin(calls):
    at = page()

    assert not at.exception
    assert at.sidebar.selectbox[0].value == "HR001"
    assert not at.error and not at.warning


def test_a_question_goes_to_the_agent_and_shows_status_and_sources(calls):
    at = page()
    at.sidebar.selectbox[0].set_value("E102").run()

    at.chat_input[0].set_value("Can I carry leave forward?").run()

    assert calls == [("Can I carry leave forward?", {"id": "E102", "role": "employee"})]
    for part in ("You can carry 8 days.", "answered", "leave.md > Carry forward"):
        assert part in shown(at)


def test_changing_user_clears_the_chat(calls):
    at = page()
    at.chat_input[0].set_value("Can I carry leave forward?").run()

    at.sidebar.selectbox[0].set_value("E103").run()

    assert "carry" not in shown(at).lower()


def test_missing_keys_give_a_message_and_no_chat(calls, monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "")
    monkeypatch.setenv("GROQ_API_KEY", "")

    at = page()

    assert not at.exception
    assert "GOOGLE_API_KEY" in shown(at)
    assert at.chat_input[0].disabled


def test_missing_index_and_tools_give_messages(calls, monkeypatch):
    def broken(*_):
        raise OSError("down")

    monkeypatch.setattr(app.rag.ingest, "open_collection", broken)
    monkeypatch.setattr(app.agent.tools.McpTools, "get_leave_balance", broken)

    at = page()

    assert not at.exception
    assert "app.rag.ingest" in shown(at) and "mcp_server.server" in shown(at)


def test_without_a_groq_key_voice_says_what_is_missing(calls, monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "")

    at = page()

    assert not at.exception
    assert "Voice needs GROQ_API_KEY" in " ".join(str(e.value) for e in at.info)
    assert not at.chat_input[0].disabled
