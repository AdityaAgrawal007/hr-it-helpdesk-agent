"""Tests for voice (app/voice). Speech-to-text, the agent and text-to-speech are
fakes, so no keys or network are needed."""

import io
import wave

import pytest

from app.voice.speech import new_recording, speakable, transcribe, voice_turn
from app.voice.spoken_ids import normalize_ids

USER = {"id": "E102", "role": "employee"}
ANSWER = {"status": "answered", "answer": "You can carry 8 days. [leave.md > Carry forward]",
          "sources": ["leave.md > Carry forward"]}


@pytest.mark.parametrize("heard, meant", [
    ("How many leave days does E one oh two have?", "How many leave days does E102 have?"),
    ("leave for e 1 0 3", "leave for E103"),
    ("Who is E-104?", "Who is E104?"),
    ("Balance of H R zero zero one", "Balance of HR001"),
    ("Balance of H.R. double oh one.", "Balance of HR001."),
    ("E one oh two, one more question", "E102, one more question"),
])
def test_spoken_employee_ids_are_joined(heard, meant):
    assert normalize_ids(heard) == meant


@pytest.mark.parametrize("sentence", [
    "I have one or two questions about HR.",
    "Can HR give me one day off?",
    "The code is E 1024.",
    "Oh, one more thing: is there free food, e.g. lunch?",
])
def test_ordinary_sentences_are_left_alone(sentence):
    assert normalize_ids(sentence) == sentence


def test_citations_are_not_read_out():
    assert speakable(ANSWER["answer"]) == "You can carry 8 days."
    assert speakable("Use 14 characters (it_security.md > Passwords).") == "Use 14 characters."


def turn(heard, speak=lambda text: b"mp3"):
    """Run one voice turn with fakes. Returns (outcome, what the agent got, what was spoken)."""
    asked, spoken = [], []

    def run(text, user):
        asked.append((text, user))
        return ANSWER

    def say(text):
        spoken.append(text)
        return speak(text)

    outcome = voice_turn(b"wav", USER, run, transcribe=lambda _: heard, synthesize=say)
    return outcome, asked, spoken


def test_a_recording_goes_through_the_same_agent_and_is_answered_aloud():
    outcome, asked, spoken = turn("  What is the balance of E one oh two? ")

    assert asked == [("What is the balance of E102?", USER)]
    assert outcome["result"] == ANSWER and outcome["audio"] == b"mp3"
    assert spoken == ["You can carry 8 days."]


def test_the_transcript_shown_has_personal_data_removed():
    outcome, _, _ = turn("Email me at someone@gmail.com")

    assert outcome["transcript"] == "Email me at [EMAIL]"


def test_if_speaking_fails_the_text_answer_is_kept():
    def broken(_):
        raise OSError("no network")

    outcome, _, _ = turn("Can I carry leave forward?", speak=broken)

    assert outcome["result"] == ANSWER and outcome["audio"] is None


def test_silence_does_not_reach_the_agent():
    outcome, asked, spoken = turn("   ")

    assert outcome is None and not asked and not spoken


def test_a_silent_recording_is_not_sent_to_the_model():
    silence = io.BytesIO()
    with wave.open(silence, "wb") as recording:
        recording.setnchannels(1)
        recording.setsampwidth(2)
        recording.setframerate(16000)
        recording.writeframes(bytes(32000))

    assert transcribe(silence.getvalue()) == ""  # no key or network needed


def test_a_recording_is_only_sent_once():
    state = {}

    assert new_recording(state, b"first")
    assert not new_recording(state, b"first")  # Streamlit reran the page
    assert new_recording(state, b"second")
