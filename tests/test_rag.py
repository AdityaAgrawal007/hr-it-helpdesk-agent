"""Tests for policy search (app/rag/).

Interface:
    ingest(policy_dir: Path, chroma_dir: Path) -> int      (app/rag/ingest.py)
        Stores one chunk per "##" section and returns how many are stored.
        Running it again replaces them, so there are no duplicates.
    search(question: str, chroma_dir: Path) -> list        (app/rag/retrieve.py)
        Returns up to 3 dicts, closest first:
            {"source": "leave.md > Carry forward", "text": "..."}
        Returns [] when the question is unrelated to the policies. A related question the
        policies do not answer may still get sections; the agent handles that.
"""

from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
POLICY_DIR = ROOT / "data" / "policies"

# The evaluation questions, looked up by id.
QUESTIONS = {
    item["id"]: item["question"]
    for item in yaml.safe_load((ROOT / "eval" / "questions.yaml").read_text(encoding="utf-8"))
}


@pytest.fixture(scope="module")
def chroma_dir(tmp_path_factory):
    """A temporary store, so tests never touch the real .chroma folder."""
    return tmp_path_factory.mktemp("chroma")


# The imports are inside these helpers so that, before the code exists,
# these tests fail one by one and the other test files still run.
def index(chroma_dir):
    from app.rag.ingest import ingest

    return ingest(POLICY_DIR, chroma_dir)


def find(question, chroma_dir):
    from app.rag.retrieve import search

    index(chroma_dir)
    return search(question, chroma_dir)


def all_sources():
    """Every "file > section" that really exists in the policy files."""
    return [
        f"{path.name} > {line[3:].strip()}"
        for path in POLICY_DIR.glob("*.md")
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.startswith("## ")
    ]


# question id, section that must be found, facts that section must contain
@pytest.mark.parametrize(
    "question_id, source, facts",
    [
        (1, "leave.md > Carry forward", ["8 annual leave days"]),
        (2, "it_security.md > Passwords", ["14 characters", "180 days"]),
        (3, "expenses.md > Deadline", ["30 days"]),
        (4, "remote_work.md > Days from home", ["2 days a week"]),
    ],
    ids=["carry-forward", "passwords", "expense-deadline", "work-from-home"],
)
def test_finds_the_right_section(chroma_dir, question_id, source, facts):
    results = find(QUESTIONS[question_id], chroma_dir)

    texts = {result["source"]: result["text"] for result in results}
    assert source in texts
    for fact in facts:
        assert fact in texts[source]


def test_unrelated_question_finds_nothing(chroma_dir):
    # Question 9: the cricket World Cup.
    assert find(QUESTIONS[9], chroma_dir) == []


def test_unanswerable_question_has_no_answer_in_its_results(chroma_dir):
    # Question 6: no policy mentions pet insurance. Search may still return nearby
    # sections; tests/test_agent.py requires the agent to say it is not covered.
    for result in find(QUESTIONS[6], chroma_dir):
        assert "pet insurance" not in result["text"].lower()


def test_every_result_has_a_real_source_and_text(chroma_dir):
    results = find(QUESTIONS[2], chroma_dir)

    assert 1 <= len(results) <= 3
    for result in results:
        assert result["source"] in all_sources()
        assert result["text"].strip()


def test_indexing_twice_adds_no_duplicates(chroma_dir):
    first = index(chroma_dir)
    second = index(chroma_dir)

    assert first == second == len(all_sources())
    sources = [result["source"] for result in find(QUESTIONS[2], chroma_dir)]
    assert len(sources) == len(set(sources))
