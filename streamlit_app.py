"""Chat page:  python -m streamlit run streamlit_app.py

It only collects the message, typed or spoken, and shows the reply. All rules live
in run_turn().
"""

import logging
import os

import streamlit as st

from app.agent.graph import run_turn, session_for
from app.agent.tools import McpTools
from app.guardrails.injection import sanitize
from app.guardrails.pii import redact
from app.rag.ingest import CHROMA_DIR, open_collection  # importing this also loads .env
from app.voice.speech import new_recording, voice_turn

USERS = {
    "HR001": "HR001 (HR admin)",
    "E101": "E101 (manager of E102 and E103)",
    "E102": "E102 (employee)",
    "E103": "E103 (employee)",
    "E104": "E104 (employee, other team)",
}


def setup_problems():
    """Return (problems that stop the chat, problems that only limit it)."""
    blocking, limiting = [], []
    if not os.getenv("GOOGLE_API_KEY"):
        blocking.append("No model key. Add GOOGLE_API_KEY to .env, then restart this page.")
    try:
        indexed = open_collection(CHROMA_DIR).count()
    except Exception:
        indexed = 0
    if not indexed:
        blocking.append("The policy index is missing. Run: python -m app.rag.ingest")
    try:
        McpTools().get_leave_balance("HR001")  # read-only: checks the server and database
    except Exception:
        limiting.append(
            "Employee records and tickets are unavailable. Start the database "
            "(docker compose up -d --wait) and the server (python -m mcp_server.server)."
        )
    return blocking, limiting


def show(message):
    with st.chat_message(message["role"]):
        # Plain text: nothing in a message is treated as markup or a link.
        st.text(message["text"])
        if "status" in message:
            sources = ", ".join(message["sources"]) or "none"
            st.caption(f"Status: {message['status']} | Sources: {sources}")
        if message.get("audio"):
            st.audio(message["audio"], format="audio/mp3", autoplay=message.pop("play", False))


def exchange(question_text, result, **extra):
    """Show one question and its reply, and keep them in the chat."""
    question = {"role": "user", "text": question_text}
    answer = {"role": "assistant", "text": result["answer"],
              "status": result["status"], "sources": result["sources"], **extra}
    show(question)
    show(answer)
    st.session_state.history += [question, answer]


def failure():
    return {"status": "error", "answer": "Something went wrong. Please try again.", "sources": []}


st.title("HR / IT helpdesk")

with st.sidebar:
    user = st.selectbox("Signed in as", list(USERS), format_func=USERS.get)
    st.caption("Mock login for the demo. All data is fictional.")

# A new user starts with an empty chat, so nobody sees another person's answers.
if st.session_state.get("user") != user:
    st.session_state.user = user
    st.session_state.history = []

blocking, limiting = setup_problems()
for problem in blocking:
    st.error(problem)
for problem in limiting:
    st.warning(problem)

for message in st.session_state.history:
    show(message)

# The mic is part of the chat box. Each user has their own box, so a recording
# is never sent under another login.
message = st.chat_input("Ask an HR or IT question", key=f"chat-{user}",
                        accept_audio=True, audio_sample_rate=16000,
                        disabled=bool(blocking))
text = message.text if message else ""
recording = message.audio if message else None

if text:
    try:
        with st.spinner("Working..."):
            result = run_turn(text, session_for(user))
    except Exception:
        result = failure()
    # Personal data is hidden before the message is shown or kept.
    exchange(redact(sanitize(text)), result)

if recording and not blocking:
    # Each upload has its own ID. The bytes can repeat (a muted mic), so don't compare them.
    if new_recording(st.session_state, recording.file_id.encode()):
        audio = recording.getvalue()
        try:
            with st.spinner("Listening and answering..."):
                turn = voice_turn(audio, session_for(user), run_turn)
        except Exception as error:
            logging.warning("helpdesk voice: turn failed (%s)", type(error).__name__)
            st.error("I couldn't process that recording. Please record it again.")
        else:
            if turn is None:
                st.warning("I didn't hear anything. Please record it again.")
            else:
                exchange(turn["transcript"], turn["result"], audio=turn["audio"], play=True)
                if not turn["audio"]:
                    st.caption("The answer could not be spoken, so it is shown as text only.")
