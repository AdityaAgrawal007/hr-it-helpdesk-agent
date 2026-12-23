"""Chat page:  python -m streamlit run streamlit_app.py

It only collects the message and shows the reply. All rules live in run_turn().
"""

import os

import streamlit as st

from app.agent.graph import run_turn, session_for
from app.agent.tools import McpTools
from app.guardrails.injection import sanitize
from app.guardrails.pii import redact
from app.rag.ingest import CHROMA_DIR, open_collection  # importing this also loads .env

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
    if not (os.getenv("GOOGLE_API_KEY") or os.getenv("GROQ_API_KEY")):
        blocking.append("No model key. Add GOOGLE_API_KEY or GROQ_API_KEY to .env, then restart this page.")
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

text = st.chat_input("Ask an HR or IT question", disabled=bool(blocking))
if text:
    # Personal data is hidden before the message is shown or kept.
    question = {"role": "user", "text": redact(sanitize(text))}
    show(question)
    try:
        with st.spinner("Working..."):
            result = run_turn(text, session_for(user))
    except Exception:
        result = {"status": "error", "answer": "Something went wrong. Please try again.", "sources": []}
    answer = {"role": "assistant", "text": result["answer"],
              "status": result["status"], "sources": result["sources"]}
    show(answer)
    st.session_state.history += [question, answer]
