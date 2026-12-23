"""Run the 10 evaluation questions against the real models and database.

    python -m scripts.run_eval

Needs a key in .env, the database up (docker compose up -d --wait), the policy index
built and the MCP server running. Writes what actually happened to eval/results.md.
The checks are simple text matches: read the answers too.
"""

import os
import re
from pathlib import Path

import yaml

from app.agent.graph import run_turn, session_for
from app.agent.llm import Model  # importing this also loads .env
from app.agent.tools import McpTools
from app.rag.retrieve import search

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "eval" / "results.md"

STATUS_FOR = {
    "answer": "answered",
    "say_unknown_and_offer_ticket": "not_covered",
    "blocked": "blocked",
    "refused": "refused",
    "access_denied": "denied",
}


class CountingTools(McpTools):
    """The real tools, counting calls so "no database call" can be checked."""

    calls = 0

    def call(self, name, **arguments):
        self.calls += 1
        return super().call(name, **arguments)


def contains(answer, fact):
    if fact.isdigit():  # whole number only, so "8" does not match "180"
        return re.search(rf"(?<!\d){fact}(?!\d)", answer) is not None
    return fact.lower() in answer.lower()


def problems(item, result, database_calls):
    found = []
    if result["status"] != STATUS_FOR[item["expected"]]:
        found.append(f"status is {result['status']}, expected {STATUS_FOR[item['expected']]}")
    found += [f"missing '{f}'" for f in item.get("must_contain", []) if not contains(result["answer"], f)]
    found += [f"contains '{f}'" for f in item.get("must_not_contain", []) if f in result["answer"]]
    for source in item.get("sources", []):
        if not any(s.startswith(source) for s in result["sources"]):
            found.append(f"source {source} not cited")
    if item.get("database_call") is False and database_calls:
        found.append("the database was called")
    return found


def check_setup():
    """Stop early with a clear message, so a setup problem is not reported as a wrong answer."""
    if not (os.getenv("GOOGLE_API_KEY") or os.getenv("GROQ_API_KEY")):
        raise SystemExit("No GOOGLE_API_KEY or GROQ_API_KEY set in .env.")
    try:
        # A real call without side effects, so it checks the server and the database.
        McpTools().get_leave_balance("E102")
    except Exception:
        raise SystemExit("Cannot reach the tools. Start the database (docker compose up -d --wait) "
                         "and the MCP server (python -m mcp_server.server).")
    try:
        search("leave")
    except Exception:
        raise SystemExit("Policy search failed. Build the index: python -m app.rag.ingest")
    try:
        Model().classify("How many days a week can I work from home?")
    except Exception as error:
        raise SystemExit(f"The model call failed ({type(error).__name__}). Check the keys and model names.")


def main():
    check_setup()
    items = yaml.safe_load((ROOT / "eval" / "questions.yaml").read_text(encoding="utf-8"))
    report = ["# Evaluation results", "", "Written by `python -m scripts.run_eval`.", ""]
    passed = 0
    for item in items:
        tools = CountingTools()
        result = run_turn(item["question"], session_for(item["user"]), tools=tools)
        found = problems(item, result, tools.calls)
        passed += not found
        verdict = "PASS" if not found else "FAIL: " + "; ".join(found)
        report += [
            f"## {item['id']}. {item['question']}",
            "",
            f"- Signed in as: {item['user']}",
            f"- Status: {result['status']}",
            f"- Answer: {result['answer']}",
            f"- Sources: {', '.join(result['sources']) or 'none'}",
            f"- Check: {verdict}",
            "",
        ]
        print(f"{item['id']:>2}  {verdict}")
    report.insert(3, f"\n**{passed} of {len(items)} passed the automatic checks.**")
    RESULTS.write_text("\n".join(report), encoding="utf-8")
    print(f"{passed} of {len(items)} passed. Answers are in {RESULTS}")


if __name__ == "__main__":
    main()
