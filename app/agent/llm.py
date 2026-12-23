"""The language model: Gemini.

Nothing is created until the first question, so importing this needs no key.
"""

import os
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from pydantic import BaseModel

from app.agent.prompts import ANSWER_PROMPT, CLASSIFY_PROMPT, SYSTEM_PROMPT

load_dotenv(Path(__file__).resolve().parents[2] / ".env")


class Classification(BaseModel):
    route: Literal["policy", "leave_balance", "profile", "ticket", "off_topic"]
    employee_id: str | None = None
    category: Literal["hr", "it"] | None = None


class PolicyAnswer(BaseModel):
    covered: bool
    answer: str = ""
    sources: list[str] = []


def use_vertex():
    """Agent Platform (Google Cloud billing) or, by default, an AI Studio key."""
    return os.getenv("GOOGLE_GENAI_USE_VERTEXAI", "").lower() == "true"


def build_chain(schema):
    """A model call that returns `schema`."""
    if not os.getenv("GOOGLE_API_KEY"):
        raise RuntimeError("Set GOOGLE_API_KEY in .env")
    from langchain_google_genai import ChatGoogleGenerativeAI

    model = ChatGoogleGenerativeAI(
        model=os.getenv("LLM_MODEL") or "gemini-3.5-flash-lite",
        vertexai=use_vertex(),
        timeout=30,
        max_retries=1,
    )
    return model.with_structured_output(schema)


class Model:
    def ask(self, schema, instructions, message):
        messages = [("system", f"{SYSTEM_PROMPT}\n\n{instructions}"), ("human", message)]
        reply = build_chain(schema).invoke(messages)
        if reply is None:
            raise ValueError("The model did not return the expected fields")
        return reply.model_dump()

    def classify(self, text):
        return self.ask(Classification, CLASSIFY_PROMPT, text)

    def answer(self, question, sections):
        shown = "\n\n".join(f"[{s['source']}]\n{s['text']}" for s in sections)
        return self.ask(PolicyAnswer, ANSWER_PROMPT, f"Policy sections:\n{shown}\n\nQuestion: {question}")
