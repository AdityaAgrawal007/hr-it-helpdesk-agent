"""Voice: speech to text, the same run_turn() as typed messages, then text to speech."""

import asyncio
import hashlib
import logging
import os
import re

from app.guardrails.injection import sanitize
from app.guardrails.pii import redact
from app.voice.spoken_ids import normalize_ids

# A bracketed reference to a policy file, such as [leave.md > Carry forward].
CITATION = re.compile(r"\s*[\[(][^\[\]()]*\.md\b[^\[\]()]*[\])]")


def speakable(answer):
    """The answer without citations; the page shows the sources as text."""
    return CITATION.sub("", answer).strip()


def transcribe(audio):
    """Speech to text with Groq. The recording leaves this machine."""
    from groq import Groq

    model = os.getenv("STT_MODEL") or "whisper-large-v3-turbo"
    reply = Groq(timeout=30, max_retries=1).audio.transcriptions.create(
        file=("question.wav", audio), model=model)
    return reply.text


def synthesize(text):
    """Text to MP3 bytes with edge-tts. The text is sent to Microsoft's service."""
    import edge_tts

    voice = os.getenv("TTS_VOICE") or ""
    if not voice or voice.startswith("your-"):  # unset, or the .env.example placeholder
        voice = "en-US-AriaNeural"

    async def collect():
        stream = edge_tts.Communicate(text, voice).stream()
        return b"".join([chunk["data"] async for chunk in stream if chunk["type"] == "audio"])

    return asyncio.run(asyncio.wait_for(collect(), timeout=30))


def voice_turn(audio, session_user, run_turn, *, transcribe=transcribe, synthesize=synthesize):
    """Answer one recording. Returns None if nothing was heard, else
    {"transcript", "result", "audio"}; audio is None if the answer could not be spoken.
    """
    heard = normalize_ids(transcribe(audio).strip())
    if not heard:
        return None
    result = run_turn(heard, session_user)  # every guardrail lives in here
    try:
        spoken = synthesize(speakable(result["answer"])) or None
    except Exception as error:
        logging.warning("helpdesk voice: speech output failed (%s)", type(error).__name__)
        spoken = None
    return {"transcript": redact(sanitize(heard)), "result": result, "audio": spoken}


def new_recording(state, audio):
    """True the first time a recording is seen. Streamlit reruns keep handing it back."""
    mark = hashlib.sha256(audio).hexdigest()
    if state.get("last_recording") == mark:
        return False
    state["last_recording"] = mark
    return True
