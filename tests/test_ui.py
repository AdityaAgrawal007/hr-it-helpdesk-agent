"""Tests for the chat page (streamlit_app.py). Streamlit runs it without a browser;
the agent, index and tools are replaced, so no keys, network or Docker are needed."""

import io
from functools import partial
from pathlib import Path

import pytest
import streamlit
from streamlit.elements.widgets.chat import ChatInputValue
from streamlit.testing.v1 import AppTest

import app.agent.graph
import app.agent.tools
import app.rag.ingest
import app.voice.speech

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

    at = page()

    assert not at.exception
    assert "GOOGLE_API_KEY" in shown(at)
    assert at.chat_input[0].disabled
    assert at.chat_input[0].proto.accept_audio  # the mic is in the same, disabled box


def test_missing_index_and_tools_give_messages(calls, monkeypatch):
    def broken(*_):
        raise OSError("down")

    monkeypatch.setattr(app.rag.ingest, "open_collection", broken)
    monkeypatch.setattr(app.agent.tools.McpTools, "get_leave_balance", broken)

    at = page()

    assert not at.exception
    assert "app.rag.ingest" in shown(at) and "mcp_server.server" in shown(at)


def test_the_mic_is_inside_the_chat_box(calls):
    at = page()

    assert at.chat_input[0].proto.accept_audio
    assert at.chat_input[0].proto.audio_sample_rate == 16000
    assert not at.get("audio_input")  # no separate recorder, which showed a false error


def test_each_user_has_their_own_chat_box(calls):
    at = page()
    first = at.chat_input[0].proto.id

    at.sidebar.selectbox[0].set_value("E102").run()

    assert at.chat_input[0].proto.id != first  # a recording cannot follow a user switch


def recorded(file_id):
    """What the chat box returns for a recording: every upload gets a new ID."""
    audio = io.BytesIO(b"wav")
    audio.file_id = file_id
    return ChatInputValue(text="", audio=audio, _include_audio=True)


def speak(monkeypatch, heard):
    """Make the chat box hand the page one recording, heard as `heard`.
    Returns the queue, to send more."""
    recordings = [recorded("first")]
    real_chat_input, real_voice_turn = streamlit.chat_input, app.voice.speech.voice_turn

    def chat_input(*args, **kwargs):
        real_chat_input(*args, **kwargs)
        return recordings.pop() if recordings else None

    def transcribe(_):
        if isinstance(heard, Exception):
            raise heard
        return heard

    monkeypatch.setattr(streamlit, "chat_input", chat_input)
    monkeypatch.setattr(app.voice.speech, "voice_turn",
                        partial(real_voice_turn, transcribe=transcribe, synthesize=lambda _: b"mp3"))
    return recordings


def test_a_spoken_question_is_answered_in_text_and_aloud(calls, monkeypatch):
    speak(monkeypatch, "Email me at someone@gmail.com")

    at = page()

    assert not at.exception and not at.error
    assert calls == [("Email me at someone@gmail.com", {"id": "HR001", "role": "hr_admin"})]
    assert "[EMAIL]" in shown(at) and "gmail" not in shown(at)
    assert "You can carry 8 days." in shown(at)
    assert at.get("audio")


def test_two_recordings_with_the_same_sound_are_both_answered(calls, monkeypatch):
    recordings = speak(monkeypatch, "Can I carry leave forward?")
    at = page()

    recordings.append(recorded("second"))  # same bytes, as from a muted microphone
    at.run()

    assert len(calls) == 2


def test_a_recording_with_no_speech_says_so(calls, monkeypatch):
    speak(monkeypatch, "")

    at = page()

    assert not calls
    assert "didn't hear anything" in shown(at)


def test_a_recording_that_fails_gives_a_message_and_is_logged(calls, monkeypatch, caplog):
    speak(monkeypatch, OSError("no network"))

    at = page()

    assert not at.exception
    assert "couldn't process that recording" in shown(at)
    assert "voice: turn failed (OSError)" in caplog.text
