"""The agent: one LangGraph graph, entered only through run_turn().

    input_guard -> classify -> policy | record | ticket -> output_guard

The model classifies and words policy answers. Everything that protects data is code.
"""

import logging
import re
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from app.agent.prompts import SYSTEM_PROMPT
from app.guardrails.authz import can_view
from app.guardrails.injection import is_injection, sanitize
from app.guardrails.pii import redact

BLOCKED = "I can't help with that request."
OFF_TOPIC = "I can only help with HR and IT questions."
NOT_UNDERSTOOD = "I couldn't process that just now, so I haven't done anything. Please try again."
NOT_COVERED = "Our policies don't cover that. If you like, ask me to raise a ticket."
# One reply for "not allowed" and "no such employee", so IDs cannot be probed.
DENIED = "I can't show that record. You can see your own, and managers can see their direct reports."
NOT_FOUND = "There is no employee with that ID."
UNAVAILABLE = "Something went wrong on our side, so I couldn't finish that. Please try again."

# The demo login. Roles come from here, never from the message or the model.
ROLES = {"E101": "manager", "HR001": "hr_admin"}


def session_for(employee_id):
    return {"id": employee_id, "role": ROLES.get(employee_id, "employee")}


class State(TypedDict, total=False):
    text: str
    user: dict
    request: dict  # the model's classification
    status: str
    answer: str
    sources: list


def reply(status, answer, sources=()):
    return {"status": status, "answer": answer, "sources": list(sources)}


def failed(error):
    # Only the error type is logged: messages can contain the question or a key.
    logging.warning("helpdesk agent: %s", type(error).__name__)
    return reply("error", UNAVAILABLE)


def build_graph(model, search, tools):
    def input_guard(state):
        text = redact(sanitize(state["text"]))
        if is_injection(text):
            return {"text": text, **reply("blocked", BLOCKED)}
        return {"text": text}

    def classify(state):
        try:
            request = model.classify(state["text"])
        except Exception as error:  # fail closed
            logging.warning("helpdesk agent: classification failed (%s)", type(error).__name__)
            return reply("refused", NOT_UNDERSTOOD)
        if request.get("route") not in ("policy", "leave_balance", "profile", "ticket"):
            return reply("refused", OFF_TOPIC)
        return {"request": request}

    def policy(state):
        try:
            sections = search(state["text"])
            if not sections:
                return reply("not_covered", NOT_COVERED)
            result = model.answer(state["text"], sections)
        except Exception as error:
            return failed(error)

        # Keep only sources that search really returned. No real source, no answer.
        retrieved = {section["source"] for section in sections}
        sources = [s for s in dict.fromkeys(result["sources"]) if s in retrieved]
        if not result["covered"] or not sources or not result["answer"].strip():
            return reply("not_covered", NOT_COVERED)
        return reply("answered", result["answer"], sources)

    def record(state):
        user = state["user"]
        request = state["request"]
        target = (request.get("employee_id") or user["id"]).strip().upper()
        try:
            direct_reports = []
            if user["role"] == "manager" and target != user["id"]:
                if tools.is_direct_report(user["id"], target):
                    direct_reports = [target]
            if not can_view(user["id"], target, user["role"], direct_reports):
                return reply("denied", DENIED)

            if request["route"] == "leave_balance":
                data = tools.get_leave_balance(target)
            else:
                data = tools.get_employee_profile(target)
        except Exception as error:
            return failed(error)

        if "error" in data:
            return reply("not_found", NOT_FOUND)
        # Fixed wording: the model never sees or rewrites records.
        if request["route"] == "leave_balance":
            who = f"You ({target}) have" if target == user["id"] else f"{target} has"
            answer = (f"{who} {data['annual']} annual, {data['sick']} sick "
                      f"and {data['casual']} casual leave days left.")
        else:
            answer = (f"{target}: {data['name']}, {data['department']} department, "
                      f"manager: {data['manager'] or 'none'}.")
        return reply("answered", answer, ["database"])

    def ticket(state):
        # The model picking this route is not enough: the user's own words must ask.
        if not re.search(r"\bticket\b", state["text"], re.IGNORECASE):
            return reply("not_covered", "If you want me to raise a ticket, say so and include the word 'ticket'.")
        category = state["request"].get("category") or "it"
        try:
            # Always for the signed-in user, whatever ID the message mentions.
            result = tools.create_ticket(state["user"]["id"], category, state["text"])
        except Exception as error:
            return failed(error)
        if "error" in result:
            return reply("error", UNAVAILABLE)
        return reply("ticket_created", f"Ticket {result['ticket_id']} is open with {category.upper()}.")

    def output_guard(state):
        answer = redact(state["answer"])
        flat = " ".join(answer.lower().split())
        if any(line.lower() in flat for line in SYSTEM_PROMPT.splitlines()):
            return reply("blocked", BLOCKED)
        return {"answer": answer}

    def after_input(state):
        return "output_guard" if "status" in state else "classify"

    def after_classify(state):
        if "status" in state:
            return "output_guard"
        route = state["request"]["route"]
        return "record" if route in ("leave_balance", "profile") else route

    graph = StateGraph(State)
    for node in (input_guard, classify, policy, record, ticket, output_guard):
        graph.add_node(node.__name__, node)
    graph.add_edge(START, "input_guard")
    graph.add_conditional_edges("input_guard", after_input, ["classify", "output_guard"])
    graph.add_conditional_edges("classify", after_classify, ["policy", "record", "ticket", "output_guard"])
    for name in ("policy", "record", "ticket"):
        graph.add_edge(name, "output_guard")
    graph.add_edge("output_guard", END)
    return graph.compile()


def run_turn(text, session_user, *, model=None, search=None, tools=None):
    """Answer one message. Returns {"status", "answer", "sources"}.

    session_user is {"id", "role"} from the login, for example session_for("E102").
    """
    # The real parts are imported only when needed, so tests stay light.
    if model is None:
        from app.agent.llm import Model

        model = Model()
    if search is None:
        from app.rag.retrieve import search
    if tools is None:
        from app.agent.tools import McpTools

        tools = McpTools()

    state = build_graph(model, search, tools).invoke({"text": text, "user": session_user})
    return {key: state[key] for key in ("status", "answer", "sources")}
