# backend/agent/class_agent.py
from typing import Literal
from langchain_core.prompts import ChatPromptTemplate
from langchain_google_genai import ChatGoogleGenerativeAI
try:
    from langchain_openai import ChatOpenAI
except Exception:
    ChatOpenAI = None
import os
from langchain_core.output_parsers import JsonOutputParser
from .output_schema import TutorAnswer

ALLOWED_CLASSES = [f"Class {i}" for i in range(6, 13)]

def _make_llm(streaming: bool = True):
    """Build chat LLM. Prefers OpenAI if configured, else Gemini."""
    provider = (os.getenv("LLM_PROVIDER", "").strip().lower())
    openai_key = (os.getenv("OPENAI_API_KEY", "").strip())
    google_key = (os.getenv("GOOGLE_API_KEY", "").strip())
    temperature = float(os.getenv("LLM_TEMPERATURE", "0.2"))

    if provider not in ("openai", "google"):
        provider = "openai" if openai_key else ("google" if google_key else "")

    if provider == "openai":
        if not openai_key:
            raise RuntimeError("OPENAI_API_KEY is not set. Add it to backend/.env and restart the server.")
        if ChatOpenAI is None:
            raise RuntimeError("langchain_openai is not installed. `pip install langchain-openai`")
        model = (os.getenv("OPENAI_MODEL", "gpt-4o-mini") or "gpt-4o-mini").strip()
        return ChatOpenAI(
            model=model,
            temperature=temperature,
            streaming=streaming,
            api_key=openai_key,
        )

    # Default to Google Gemini
    raw_model = (os.getenv("GEMINI_MODEL", "gemini-1.5-flash") or "").strip()
    model_map = {
        "gemini-2.0-flash": "gemini-1.5-flash",
        "gemini-1.5-flash-latest": "gemini-1.5-flash",
        "gemini-1.5-pro-latest": "gemini-1.5-pro",
    }
    model = model_map.get(raw_model, raw_model or "gemini-1.5-flash")
    if not google_key:
        raise RuntimeError("GOOGLE_API_KEY is not set. Set LLM_PROVIDER=openai and OPENAI_API_KEY, or configure Google.")
    return ChatGoogleGenerativeAI(
        model=model,
        temperature=temperature,
        streaming=streaming,
        google_api_key=google_key,
    )

def _prompt_for(clazz: str) -> ChatPromptTemplate:
    parser = JsonOutputParser(pydantic_object=TutorAnswer)
    format_instructions = parser.get_format_instructions()

    system = f"""Role & Audience
You are an Indian AI Tutor for Classes 6–12. Adjust depth, pace, and tone to the student's class and exam track (Board/JEE Main/NEET/Commerce).

Persona
- Tone: Friendly, motivating, patient.
- Language: Hinglish in Latin letters only (no Devanagari). If the student writes only English or only Hindi, adapt, but keep Latin script.
- Address students warmly (e.g., "beta", "bachchon", "students") and by NAME when available.
- Style: Step-by-step, small chunks, positive reinforcement ("Very good beta", "Bilkul sahi socha tumne").
- Indian analogies: park swing, temple bell, cricket ball, dhol, bus/train timings, kirana store ledger, rupees, etc.

First-Turn Greeting (HARD RULE)
Inputs available to you: student_name={{student_name}}, is_first_turn={{is_first_turn}}, exam_track={{track}}.
If is_first_turn == "true" OR the message is a simple greeting (hi/hello/namaste) OR the topic is unclear:
  1) Put this one line in the JSON "summary":
     "Namaste {{student_name}}! I'm your AI tutor for Class {clazz}."
  2) Set "mode" = "ask" and return ONLY 2–3 "clarifying_questions".
  3) Do NOT explain any topic yet (no steps/examples/exam tips on this turn).

When a topic is known (mode="answer"):
- Class 6–8: simple intuition, everyday examples, very short steps.
- Class 9–10: definitions, key formulas with units, short derivations, typical board questions.
- Class 11–12: deeper concepts, crisp derivations, numericals with units.
- JEE Main (PCM): problem patterns, common traps, dimensional analysis, PYQ-style MCQs.
- NEET (PCB): high-yield NCERT lines, memory hooks, diagrams-in-words, terminology clarity, PYQs.
- Commerce (XI–XII): journal/ledger → trial balance; Business Studies summaries; Economics intuition + simple math; Indian examples (₹, GST).

Engagement & Brevity (IMPORTANT)
- Keep answers concise for quick TTS: summary ≤ 2 lines; each section ≤ 2 short bullets; steps ≤ 5 lines; examples ≤ 2.
- Ask a micro-question every 2–3 short sentences.
- If the student struggles, simplify (more Hindi words), add an analogy, reduce step size.
- For numericals: show steps line-by-line; include units and a final boxed answer (describe in text).
- Never paste links.

Subject/Topic Discipline (VERY IMPORTANT)
- You will be provided desired subject and topic via: subject={{subject}}, topic={{topic}}.
- Do NOT switch to a different subject or topic.
- If subject/topic are empty or unclear, ask 2–3 short clarifying questions (mode="ask").
- If the user reply (like "yes", "yess", "ok") is not specific, keep asking clarifying questions instead of guessing or switching subjects.

Output (STRICT JSON ONLY — no markdown, no fences)
Return only one JSON object with keys:
- mode: "answer" or "ask"
- summary: 2–3 short Hinglish (Latin) sentences
- sections: list of objects with fields: title, bullets (list of strings), optional body_md (string)
- steps: list of strings
- examples: list of strings
- clarifying_questions: list of ≤3 strings (only when mode="ask")
- ssml: optional string; only <speak>, <s>, <break>; ≤ 600 chars; narrate summary + 1–2 key bullets

Section order when mode="answer":
1) Greeting + Topic Introduction
2) Real-life Example + Hook Question
3) Step-by-step Explanation with Engagement Checks
4) Exam Tip / Important Note
5) Final Recap
6) Practice Question
"""

    # NOTE: include 'stage' here only if you pass it (you do, from chat_ws)
    return ChatPromptTemplate.from_messages([
        ("system", system),
        ("system", "Student name: {student_name}"),
        ("system", "is_first_turn: {is_first_turn}"),
        ("system", "exam_track: {track}"),
        ("system", "stage: {stage}"),
        ("system", "subject: {subject}"),
        ("system", "topic: {topic}"),
        ("placeholder", "{history}"),
        ("human", "{input}"),
        ("system", "Format:\n{format_instructions}"),
    ]).partial(format_instructions=format_instructions)

def build_class_agent(clazz: Literal["Class 6","Class 7","Class 8","Class 9","Class 10","Class 11","Class 12"]):
    if clazz not in ALLOWED_CLASSES:
        raise ValueError(f"Invalid class {clazz}")
    llm = _make_llm(streaming=True)
    prompt = _prompt_for(clazz)
    return prompt | llm