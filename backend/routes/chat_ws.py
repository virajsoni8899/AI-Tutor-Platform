# backend/routes/chat_ws.py  (DIAGNOSTIC VERSION)
import json
import asyncio
import re
from typing import List
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends
from jose import jwt, JWTError
from sqlalchemy.orm import Session
from langchain_core.messages import HumanMessage, AIMessage
from backend.config import SECRET_KEY, ALGORITHM
from backend.database import get_db
from backend.auth.models import User
from backend.models_messages import Message
from backend.agent.class_agent import build_class_agent
from pathlib import Path
from backend.agent.speech import text_to_speech_wav
from backend.agent.speech import ssml_to_speech_url

VOICE_PRESETS = {
    "us_female": {"name": "en-US-Neural2-F", "speed": 0.96, "pitch": 0.0},
    "us_male":   {"name": "en-US-Neural2-I", "speed": 0.96, "pitch": 0.0},
    "uk_female": {"name": "en-GB-Neural2-A", "speed": 0.98, "pitch": 0.0},
    "uk_male":   {"name": "en-GB-Neural2-D", "speed": 0.98, "pitch": 0.0},
    # Prefer Hindi voices for India presets - using the confirmed male voice
    "in_female": {"name": "hi-IN-Neural2-A", "speed": 0.98, "pitch": 0.0},
    "in_male":   {"name": "hi-IN-Chirp3-HD-Algieba", "speed": 0.98, "pitch": 0.0},
    # Chirp3 HD voice removed to avoid confusion
}
DEFAULT_VOICE_KEY = "in_male"  # Changed to use Indian male voice

# Add a function to list all available voices for debugging
def list_available_voices():
    try:
        from google.cloud import texttospeech as tts
        client = tts.TextToSpeechClient()
        response = client.list_voices()
        indian_voices = [voice for voice in response.voices if 'hi-IN' in voice.language_codes]
        print("[TTS] Available Indian voices:")
        for voice in indian_voices:
            print(f"  - Name: {voice.name}, Gender: {voice.ssml_gender}, Language: {voice.language_codes}")
    except Exception as e:
        print(f"[TTS] Failed to list voices: {e}")

# Call this function to list available voices
list_available_voices()

# Greeting detector
GREETING_RE = re.compile(
    r'^\s*(hi|hello|hey|namaste|good\s*(morning|afternoon|evening))\b', re.I
)

router = APIRouter()
MAX_HISTORY_TURNS = 8


async def authenticate_ws(ws: WebSocket, db: Session) -> User:
    await ws.accept()
    token = ws.query_params.get("token")
    if not token:
        await ws.send_text(json.dumps({"type": "error", "message": "Missing ?token in URL"}))
        await ws.close(code=4401)
        raise WebSocketDisconnect
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        email = payload.get("sub") or ""
        if not email:
            raise JWTError("sub missing")
    except JWTError as e:
        await ws.send_text(json.dumps({"type": "error", "message": f"Invalid token: {e}"}))
        await ws.close(code=4401)
        raise WebSocketDisconnect

    user = db.query(User).filter(User.email == email).first()
    if not user:
        await ws.send_text(json.dumps({"type": "error", "message": "User not found"}))
        await ws.close(code=4401)
        raise WebSocketDisconnect
    return user

def _make_welcome_obj(user) -> dict:
    # name
    raw = (getattr(user, "full_name", None) or getattr(user, "name", None)
           or (user.email.split("@")[0] if getattr(user, "email", None) else ""))
    student_name = " ".join(w.capitalize() for w in (raw or "beta").split())

    # class label
    def _normalize_class_label(raw):
        if not raw: return "Class 10"
        digits = "".join(ch for ch in str(raw) if ch.isdigit())
        try:
            n = min(max(int(digits), 6), 12)
        except Exception:
            n = 10
        return f"Class {n}"

    clazz_label = _normalize_class_label(getattr(user, "clazz", None))

    # build payload
    summary = f"Namaste {student_name}! I'm your AI tutor for {clazz_label}."
    ssml = f"<speak><s>{summary}</s><break time='300ms'/></speak>"
    return {
        "mode": "ask",
        "summary": summary,
        "sections": [],
        "steps": [],
        "examples": [],
        "clarifying_questions": [
            f"Hi {student_name}, kaunsa subject aur topic padhna chahoge?",
            "Koi specific exam track (Boards / JEE / NEET / Commerce)?",
        ],
        "ssml": ssml,
    }


def _last_assistant_obj(db, user_id: int):
    row = (
        db.query(Message)
        .filter(Message.user_id == user_id, Message.role == "assistant")
        .order_by(Message.created_at.desc())
        .first()
    )
    if not row:
        return None
    try:
        return json.loads(row.content)
    except Exception:
        return None


def _decide_stage(user_text: str, last_obj: dict, is_first_turn: bool) -> str:
    t = (user_text or "").lower()
    if is_first_turn:
        return "clarify_topic"

    # If last message asked clarifying questions, user probably answered -> explain now
    if last_obj and last_obj.get("mode") == "ask" and last_obj.get("clarifying_questions"):
        if any(k in t for k in ("exam", "tip")):
            return "exam_tip"
        if "recap" in t:
            return "recap"
        if any(k in t for k in ("practice", "mcq", "question")):
            return "practice"
        return "explain_core"

    # After explanation, user chooses next
    if any(k in t for k in ("exam", "tip")):
        return "exam_tip"
    if "recap" in t:
        return "recap"
    if any(k in t for k in ("practice", "mcq", "question")):
        return "practice"

    # Default: offer a choice (ask-mode menu)
    return "offer_choices"


def nice_name(user) -> str:
    raw = (
        getattr(user, "full_name", None)
        or getattr(user, "name", None)
        or (user.email.split("@")[0] if getattr(user, "email", None) else "")
    )
    raw = (raw or "").strip()
    if not raw:
        return "beta"
    return " ".join(w.capitalize() for w in re.split(r"\s+", raw))


def _normalize_class_label(raw) -> str:
    """Return 'Class 6' .. 'Class 12' for inputs like '6', '6th', 'Class 6'."""
    if not raw:
        return "Class 10"
    s = str(raw).strip()
    digits = "".join(ch for ch in s if ch.isdigit())
    try:
        n = int(digits)
        n = min(max(n, 6), 12)
    except Exception:
        n = 10
    return f"Class {n}"


def load_history(db: Session, user_id: int) -> List:
    rows = (
        db.query(Message)
        .filter(Message.user_id == user_id)
        .order_by(Message.created_at.desc())
        .limit(MAX_HISTORY_TURNS * 2)
        .all()
    )
    rows = list(reversed(rows))
    msgs = []
    for r in rows:
        if r.role == "user":
            msgs.append(HumanMessage(content=r.content))
        elif r.role == "assistant":
            msgs.append(AIMessage(content=r.content))
    return msgs


def store_message(db: Session, user_id: int, role: str, content: str):
    db.add(Message(user_id=user_id, role=role, content=content))
    db.commit()


def _extract_json(s: str):
    import re as _re, json as _json
    s = (s or "").strip()
    if s.startswith("```"):
        s = _re.sub(r"^```(?:json)?\s*", "", s, flags=_re.IGNORECASE)
        s = _re.sub(r"\s*```$", "", s)
    start = s.find("{")
    end = s.rfind("}")
    if start != -1 and end != -1:
        s = s[start : end + 1]
    return _json.loads(s)


def _escape_ssml(t: str) -> str:
    t = (t or "").strip()
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _has_voice_content(ssml: str) -> bool:
    core = re.sub(r"<[^>]+>", "", ssml or "").strip()
    return len(core) > 3


def _build_ssml_from_answer(obj: dict, max_chars: int = 2600) -> str:
    """SAFE SSML (<speak>, <s>, <break> only)."""
    def esc(x: str) -> str:
        x = (x or "").strip()
        return x.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    parts = []
    mode = (obj.get("mode") or "answer").lower()

    if mode == "ask":
        if obj.get("summary"):
            parts.append(f"<s>{esc(obj['summary'])}</s>")
            parts.append("<break time='220ms'/>")
        for q in (obj.get("clarifying_questions") or []):
            if q:
                parts.append(f"<s>{esc(q)}</s>")
        body = "".join(parts) or "<s>Hello, how can I help you?</s>"
        if len(body) > max_chars:
            body = body[:max_chars]
        return f"<speak>{body}</speak>"

    if obj.get("summary"):
        parts.append(f"<s>{esc(obj['summary'])}</s>")
        parts.append("<break time='280ms'/>")

    for sec in (obj.get("sections") or []):
        title = sec.get("title")
        if title:
            parts.append(f"<s>{esc(title)}</s>")
        for b in (sec.get("bullets") or []):
            if b:
                parts.append(f"<s>{esc(b)}</s>")
        body_md = sec.get("body_md") or ""
        if body_md:
            parts.append(f"<s>{esc(body_md)}</s>")
        parts.append("<break time='240ms'/>")

    steps = obj.get("steps") or []
    if steps:
        for i, st in enumerate(steps[:7], start=1):
            parts.append(f"<s>{esc(f'Step {i}: {st}')}</s>")
        parts.append("<break time='240ms'/>")

    exs = obj.get("examples") or []
    if exs:
        for ex in exs[:2]:
            parts.append(f"<s>{esc(ex)}</s>")

    body = "".join(parts).strip() or "<s>I have prepared the explanation.</s>"
    if len(body) > max_chars:
        body = body[:max_chars]
    return f"<speak>{body}</speak>"


async def send_early_tts(ws: WebSocket, ssml: str, voice_preset: dict, chunk_index: int):
    """Send early TTS chunk asynchronously without blocking the main stream."""
    try:
        print(f"[TTS Debug] Starting early TTS for chunk {chunk_index}: {ssml[:100]}")
        static_dir = Path(__file__).resolve().parent.parent / "static"
        audio_dir = str(static_dir / "audio")
        (static_dir / "audio").mkdir(parents=True, exist_ok=True)
        
        loop = asyncio.get_event_loop()
        audio_url = await loop.run_in_executor(
            None,
            ssml_to_speech_url,
            ssml,
            audio_dir,
            voice_preset["name"],
            voice_preset["speed"],
            voice_preset["pitch"],
        )
        print(f"[TTS Debug] Generated early TTS audio URL for chunk {chunk_index}: {audio_url}")
        fmt = "mp3" if audio_url.endswith(".mp3") else "wav"
        await ws.send_text(json.dumps({
            "type": "audio_url",
            "url": audio_url,
            "format": fmt,
            "provider": "google" if fmt == "mp3" else "offline",
            "early": True,
            "chunk_index": chunk_index,
            "text": ssml
        }))
    except Exception as e:
        # Silently ignore early TTS failures to not break the stream
        print(f"[TTS] Early chunk {chunk_index} failed: {e}")


@router.websocket("/ws")
async def chat_stream(ws: WebSocket, db: Session = Depends(get_db)):
    try:
        user = await authenticate_ws(ws, db)
    except WebSocketDisconnect:
        return

    # Log all query parameters for debugging
    print(f"[WS] All query parameters: {dict(ws.query_params)}")
    
    # pick voice preset from query param if provided, else default
    qp_voice = ws.query_params.get("voice") or ""
    print(f"[WS] Received voice parameter: '{qp_voice}'")
    
    # Validate voice parameter
    if qp_voice in VOICE_PRESETS:
        voice_key = qp_voice
        print(f"[WS] Using voice from query parameter: '{voice_key}'")
    else:
        voice_key = DEFAULT_VOICE_KEY
        print(f"[WS] Voice parameter '{qp_voice}' not found in presets, using default: '{voice_key}'")
        
    voice_preset = VOICE_PRESETS[voice_key]
    print(f"[WS] voice preset -> key={voice_key} name={voice_preset['name']} rate={voice_preset['speed']} pitch={voice_preset['pitch']}")
    await ws.send_text(json.dumps({"type": "ready", "user": user.email, "class": user.clazz, "voice": voice_key}))
    
    # Add additional debugging to verify voice selection
    print(f"[WS] DEBUG: Selected voice details - Key: {voice_key}, Name: {voice_preset['name']}")
    
    # Also log the actual voice name that will be passed to TTS
    print(f"[WS] DEBUG: Voice name to be used for TTS: {voice_preset['name']}")

    # ---- Immediate welcome before any user message ----
    # Read optional session context from query params to personalize greeting
    qp_clazz = (ws.query_params.get("clazz") or "").strip()
    qp_subject = (ws.query_params.get("subject") or "").strip()
    qp_topic = (ws.query_params.get("topic") or "").strip()

    student_name = nice_name(user)
    clazz_label = _normalize_class_label(qp_clazz or getattr(user, "clazz", None))

    if qp_subject and qp_topic:
        summary = f"Namaste {student_name}! I'm your AI tutor for {clazz_label} — {qp_subject} ({qp_topic})."
    elif qp_subject:
        summary = f"Namaste {student_name}! I'm your AI tutor for {clazz_label} — {qp_subject}."
    else:
        summary = f"Namaste {student_name}! I'm your AI tutor for {clazz_label}."

    welcome_obj = {
        "mode": "ask",
        "summary": summary,
        "sections": [],
        "steps": [],
        "examples": [],
        "clarifying_questions": [
            "Shall we start now? I can explain or create a short practice set."
        ],
        "ssml": f"<speak><s>{_escape_ssml(summary)}</s><break time='300ms'/></speak>",
    }

    # save to history so the app knows a turn already happened
    store_message(db, user.id, "assistant", json.dumps(welcome_obj))

    # send the structured message
    await ws.send_text(json.dumps({
        "type": "final",
        "json": welcome_obj,
        "routed_class": user.clazz
    }))

    # send audio for the welcome
    try:
        static_dir = Path(__file__).resolve().parent.parent / "static"
        audio_dir = str(static_dir / "audio")
        (static_dir / "audio").mkdir(parents=True, exist_ok=True)

        audio_url = await asyncio.to_thread(
            ssml_to_speech_url,
            welcome_obj["ssml"],
            audio_dir,
            voice_preset["name"],
            voice_preset["speed"],
            voice_preset["pitch"],
        )
        fmt = "mp3" if audio_url.endswith(".mp3") else "wav"
        try:
            # Fix: Ensure proper URL formatting for the frontend
            audio_message = {
                "type": "audio_url",
                "url": audio_url,
                "format": fmt,
                "provider": "google" if fmt == "mp3" else "offline"
            }
            await ws.send_text(json.dumps(audio_message))
            print(f"[WS] Sent welcome audio URL: {audio_url}")
            print(f"[WS] Audio message: {audio_message}")
        except Exception as e:
            print(f"[WS] Failed to send welcome audio: {e}")
            # Client disconnected during send; stop early
            return
    except Exception as e:
        try:
            await ws.send_text(json.dumps({"type": "error", "message": f"TTS failed: {e}"}))
        except Exception:
            return

    chain = None
    busy = False

    try:
        while True:
            raw = await ws.receive_text()
            try:
                msg = json.loads(raw)
            except Exception:
                await ws.send_text(json.dumps({"type": "error", "message": "Invalid JSON"}))
                continue

            if msg.get("type") != "user_message":
                await ws.send_text(json.dumps({"type": "error", "message": "Unsupported message type"}))
                continue
            if busy:
                await ws.send_text(json.dumps({"type": "error", "message": "Wait for current response to finish"}))
                continue

            user_text = (msg.get("text") or "").strip()
            if not user_text:
                await ws.send_text(json.dumps({"type": "error", "message": "Empty text"}))
                continue

            print("[WS] got user_message:", user_text)
            busy = True

            if chain is None:
                try:
                    clazz_label = _normalize_class_label(getattr(user, "clazz", None))
                    chain = build_class_agent(clazz_label)
                except Exception as e:
                    await ws.send_text(json.dumps({"type": "error", "message": f"Agent init failed: {type(e).__name__}: {e}"}))
                    busy = False
                    continue

            # persist user msg
            store_message(db, user.id, "user", user_text)

            # history & turn classification (compute BEFORE using)
            history = load_history(db, user.id)
            is_greeting = bool(GREETING_RE.match(user_text))
            is_first_turn = is_greeting or not any(isinstance(m, AIMessage) for m in history)
            last_obj = _last_assistant_obj(db, user.id)
            stage = _decide_stage(user_text, last_obj, is_first_turn)

            student_name = nice_name(user)
            track = getattr(user, "track", "")

            # ---- stream model
            buf_parts = []
            relay_tokens = True
            first_nonempty_seen = False
            early_tts_sent = False
            try:
                async for event in chain.astream_events(
                    {
                        "input": user_text,
                        "history": history,
                        "student_name": student_name,
                        "is_first_turn": "true" if is_first_turn else "false",
                        "track": track,
                        "stage": stage,  # harmless if prompt ignores it
                        "subject": qp_subject,
                        "topic": qp_topic,
                    },
                    version="v1",
                ):
                    if event["event"] == "on_chat_model_stream":
                        piece = (event["data"]["chunk"].content or "")
                        if piece:
                            if not first_nonempty_seen:
                                first_nonempty_seen = True
                                probe = piece.lstrip().lower()
                                if probe.startswith("{") or probe.startswith("```"):
                                    relay_tokens = False
                            buf_parts.append(piece)
                            if relay_tokens:
                                await ws.send_text(json.dumps({"type": "token", "content": piece}))

                            # Early TTS on first complete sentence for faster voice start
                            if not early_tts_sent and len("".join(buf_parts)) > 60:
                                text_so_far = "".join(buf_parts)
                                # Find first sentence boundary
                                m = re.search(r"[\.\!\?]\s", text_so_far)
                                if m:
                                    sent = text_so_far[: m.end()].strip()
                                    # Build tiny SSML from that sentence
                                    ssml_snippet = f"<speak><s>{_escape_ssml(sent)}</s></speak>"
                                    try:
                                        static_dir = Path(__file__).resolve().parent.parent / "static"
                                        audio_dir = str(static_dir / "audio")
                                        (static_dir / "audio").mkdir(parents=True, exist_ok=True)
                                        audio_url_snippet = await asyncio.to_thread(
                                            ssml_to_speech_url,
                                            ssml_snippet,
                                            audio_dir,
                                            voice_preset["name"],
                                            voice_preset["speed"],
                                            voice_preset["pitch"],
                                        )
                                        fmt_s = "mp3" if audio_url_snippet.endswith(".mp3") else "wav"
                                        await ws.send_text(json.dumps({
                                            "type": "audio_url",
                                            "url": audio_url_snippet,
                                            "format": fmt_s,
                                            "provider": "google" if fmt_s == "mp3" else "offline",
                                            "early": True
                                        }))
                                        early_tts_sent = True
                                    except Exception:
                                        # ignore early TTS failures; continue streaming
                                        pass
            except Exception as e:
                await ws.send_text(json.dumps({"type": "error", "message": f"Stream failed: {e}"}))
                busy = False
                continue

            raw_out = "".join(buf_parts).strip()

            # parse / post-process
            try:
                obj = _extract_json(raw_out)
            except Exception:
                obj = {
                    "mode": "answer",
                    "summary": raw_out or "I couldn't generate a response. Please try again.",
                    "sections": [],
                    "steps": [],
                    "examples": [],
                    "clarifying_questions": [],
                    "ssml": None,
                }

            # One-time greeting (first turn) + anti-repeat on later turns
            clazz_label = _normalize_class_label(getattr(user, "clazz", None))
            if is_first_turn:
                want = f"Namaste {student_name}! I'm your AI tutor for {clazz_label}."
                summ = (obj.get("summary") or "").strip()
                if not summ or "i'm your ai tutor" in summ.lower():
                    obj["summary"] = want
                elif "class" not in summ.lower():
                    obj["summary"] = want
                obj["mode"] = "ask"
                if not obj.get("clarifying_questions"):
                    obj["clarifying_questions"] = [
                        f"Hi {student_name}, kaunsa subject aur topic padhna chahoge?",
                        "Kaunsi class mein ho (Class 6–12)?",
                        "Koi specific exam track (Boards / JEE / NEET / Commerce)?",
                    ][:3]
            else:
                # Remove any accidental greeting from later turns
                summ = (obj.get("summary") or "")
                summ = re.sub(r'^\s*(hi|hello|hey|namaste)[^.?!]*[.?!]\s*', '', summ, flags=re.I)
                obj["summary"] = summ
                if isinstance(obj.get("sections"), list) and obj["sections"]:
                    t0 = (obj["sections"][0].get("title") or "").strip().lower()
                    if t0.startswith(("hi ", "hello", "namaste")) or "greeting" in t0:
                        obj["sections"].pop(0)
                if not obj.get("summary") and not obj.get("sections") and not obj.get("steps"):
                    obj["summary"] = "Thik hai, chaliye aage badhte hain."

            # Persist assistant message
            store_message(db, user.id, "assistant", json.dumps(obj))

            # Send structured final
            await ws.send_text(json.dumps({"type": "final", "json": obj, "routed_class": user.clazz}))

            # --- TTS
            try:
                static_dir = Path(__file__).resolve().parent.parent / "static"
                audio_dir = str(static_dir / "audio")
                (static_dir / "audio").mkdir(parents=True, exist_ok=True)

                ssml = _build_ssml_from_answer(obj)
                # If we already played an early snippet, drop the first sentence from final SSML
                if early_tts_sent:
                    try:
                        # Remove the first <s>...</s> and any immediate <break>
                        ssml = re.sub(r"<s>.*?</s>\s*(<break[^>]*\/>\s*)?", "", ssml, count=1, flags=re.DOTALL)
                    except Exception:
                        pass
                if not _has_voice_content(ssml):
                    fallback_line = obj.get("summary") or "I have a couple of clarifying questions."
                    ssml = f"<speak><s>{_escape_ssml(fallback_line)}</s></speak>"

                audio_url = await asyncio.to_thread(
                    ssml_to_speech_url,
                    ssml,
                    audio_dir,
                    voice_preset["name"],
                    voice_preset["speed"],
                    voice_preset["pitch"],
                )
                fmt = "mp3" if audio_url.endswith(".mp3") else "wav"
                provider = "google" if fmt == "mp3" else "offline"

                try:
                    # Fix: Ensure proper URL formatting for the frontend
                    audio_message = {
                        "type": "audio_url", 
                        "url": audio_url, 
                        "format": fmt, 
                        "provider": provider
                    }
                    await ws.send_text(json.dumps(audio_message))
                    print(f"[WS] Sent final audio URL: {audio_url}")
                    print(f"[WS] Audio message: {audio_message}")
                except Exception as e:
                    print(f"[WS] Failed to send final audio: {e}")
                    return
            except Exception as e:
                try:
                    await ws.send_text(json.dumps({"type": "error", "message": f"TTS save failed: {e}"}))
                except Exception:
                    return

    except WebSocketDisconnect:
        return