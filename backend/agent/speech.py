from packaging import version
import transformers
from transformers import AutoModel
from dotenv import load_dotenv, find_dotenv
load_dotenv(find_dotenv())
import numpy as np
import soundfile as sf
from transformers import AutoModel
# backend/agents/speech.py
import os
# Ensure ffmpeg/ffprobe are visible before pydub import (Winget shims)
os.environ.setdefault("FFMPEG_BINARY",  r"C:\Users\ADMIN\AppData\Local\Microsoft\WinGet\Links\ffmpeg.exe")
os.environ.setdefault("FFPROBE_BINARY", r"C:\Users\ADMIN\AppData\Local\Microsoft\WinGet\Links\ffprobe.exe")
from gradio_client import Client, handle_file
from pathlib import Path
import shutil
import uuid
# Ensure we prefer Google TTS and don't silently fallback unless explicitly allowed
os.environ.setdefault("GOOGLE_TTS_REQUIRED", "1")
from typing import Optional
from fastapi import UploadFile
import re
import pyttsx3

from pydub import AudioSegment
from pydub.utils import which

# Make pydub use those binaries or fall back to PATH
AudioSegment.converter = os.environ.get("FFMPEG_BINARY")  or which("ffmpeg")
# Fix: Use the correct attribute name for ffprobe
AudioSegment.ffmpeg = os.environ.get("FFPROBE_BINARY") or which("ffprobe")

# Cache the HF client globally
_HF_SPACE_CLIENT = None

# audio files saves under backend/static/audio
AUDIO_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "static", "audio"))
os.makedirs(AUDIO_DIR, exist_ok=True)

# Global pyttsx3 engine instance
_PYTTSX3_ENGINE = None

def _get_pyttsx3_engine():
    global _PYTTSX3_ENGINE
    if _PYTTSX3_ENGINE is None:
        try:
            _PYTTSX3_ENGINE = pyttsx3.init()
            
            # Configure default voice properties
            _PYTTSX3_ENGINE.setProperty('rate', 200)  # Speed percent (can go from 50 to 400)
            _PYTTSX3_ENGINE.setProperty('volume', 0.9)  # Volume level (0.0 to 1.0)
        except Exception as e:
            print(f"[TTS] Failed to initialize pyttsx3 engine: {e}")
            raise
    return _PYTTSX3_ENGINE


def text_to_speech_wav(text: str, out_dir: str = AUDIO_DIR) -> str:
    """
    Convert text to speech using offline TTS engine (pyttsx3) and save as WAV file.
    
    Args:
        text: The text to convert to speech
        out_dir: Directory to save the audio file
        
    Returns:
        URL path to the generated audio file
    """
    try:
        os.makedirs(out_dir, exist_ok=True)
        
        # Get pyttsx3 engine
        engine = _get_pyttsx3_engine()
        
        # Generate unique filename
        file_id = uuid.uuid4().hex
        out_path = Path(out_dir) / f"{file_id}.wav"
        
        # Save speech to file
        engine.save_to_file(text, str(out_path))
        engine.runAndWait()
        
        print(f"[TTS] Offline TTS saved → {out_path.name}")
        return f"/static/audio/{out_path.name}"
    except Exception as e:
        print(f"[TTS] Offline TTS failed: {type(e).__name__}: {e}")
        # Create a silent WAV file as ultimate fallback
        return _create_silent_wav(out_dir)


def _create_silent_wav(out_dir: str, duration: float = 0.1) -> str:
    """
    Create a silent WAV file as ultimate fallback.
    
    Args:
        out_dir: Directory to save the audio file
        duration: Duration of silence in seconds
        
    Returns:
        URL path to the generated silent audio file
    """
    try:
        os.makedirs(out_dir, exist_ok=True)
        
        # Generate unique filename
        file_id = uuid.uuid4().hex
        out_path = Path(out_dir) / f"{file_id}.wav"
        
        # Create silent WAV file
        sample_rate = 22050  # Hz
        samples = int(duration * sample_rate)
        audio_data = np.zeros(samples, dtype=np.int16)
        
        sf.write(str(out_path), audio_data, sample_rate, subtype='PCM_16')
        
        print(f"[TTS] Silent WAV created → {out_path.name}")
        return f"/static/audio/{out_path.name}"
    except Exception as e:
        print(f"[TTS] Silent WAV creation failed: {e}")
        # Return a placeholder
        return "/static/audio/placeholder.wav"


def _strip_markup(x: str) -> str:
    # SSML
    x = re.sub(r"<[^>]+>", " ", x)
    # code blocks / inline code
    x = re.sub(r"```.*?```", " ", x, flags=re.S)
    x = re.sub(r"`[^`]+`", " ", x)
    # markdown links/images -> keep visible text
    x = re.sub(r"!\[([^\]]*)\]\([^)]+\)", r"\1", x)
    x = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", x)
    return re.sub(r"\s+", " ", x).strip()

def _detect_script_lang(text: str) -> str:
    # For Hinglish support, we'll default to Hindi voice
    # This helps maintain consistent voice even with mixed English-Hindi text
    
    # Check for any Devanagari characters (Hindi script)
    if re.search(r"[\u0900-\u097F]", text):
        return "hi"  # Return Hindi for any text containing Devanagari
        
    # For other Indian scripts (keeping these checks for completeness)
    if re.search(r"[\u0A00-\u0A7F]", text): return "pa"  # Gurmukhi
    if re.search(r"[\u0980-\u09FF]", text): return "bn"  # Bengali/Assamese
    if re.search(r"[\u0B80-\u0BFF]", text): return "ta"  # Tamil
    if re.search(r"[\u0C00-\u0C7F]", text): return "te"  # Telugu
    if re.search(r"[\u0D00-\u0D7F]", text): return "ml"  # Malayalam
    if re.search(r"[\u0C80-\u0CFF]", text): return "kn"  # Kannada
    if re.search(r"[\u0A80-\u0AFF]", text): return "gu"  # Gujarati
    if re.search(r"[\u0B00-\u0B7F]", text): return "or"  # Odia
    
    # For Hinglish (English text), we'll return "hi" to use Hindi voice
    return "hi"  # Default to Hindi for better Hinglish support

def _pick_ref_for_lang(lang: str) -> tuple[str | None, str | None]:
    """
    Looks for language-specific env vars first, then falls back to defaults.
    Expect (set what you need):
      INDICF5_REF_AUDIO, INDICF5_REF_TEXT              # default
      INDICF5_REF_AUDIO_en, INDICF5_REF_TEXT_en        # English
      INDICF5_REF_AUDIO_hi, INDICF5_REF_TEXT_hi        # Hindi
      ... pa/ta/te/bn/ml/kn/gu/or
    """
    a = os.getenv(f"INDICF5_REF_AUDIO_{lang}") or os.getenv("INDICF5_REF_AUDIO")
    t = os.getenv(f"INDICF5_REF_TEXT_{lang}")  or os.getenv("INDICF5_REF_TEXT")
    return (a, t)

def _guess_format(upload: UploadFile):
    ct = (upload.content_type or "").lower()
    if "webm" in ct: return "webm"
    if "ogg" in ct or "opus" in ct: return "ogg"
    if "wav" in ct: return "wav"
    if "mpeg" in ct or "mp3" in ct: return "mp3"
    if "m4a" in ct: return "m4a"
    fn = (upload.filename or "").lower()
    for ext, fmt in {
        ".webm":"webm", ".ogg":"ogg", ".oga":"ogg", ".wav":"wav",
        ".mp3":"mp3", ".m4a":"m4a", ".aac":"aac", ".mp4":"mp4"
    }.items():
        if fn.endswith(ext): return fmt
    return None

def _strip_ssml(x: str) -> str:
    return re.sub(r"<[^>]+>", "", x)

def _as_float(val, default=0.0):
    if val is None:
        return float(default)
    if isinstance(val, (int, float)):
        return float(val)
    s = str(val).strip().lower()
    if s.endswith("st"):
        s = s[:-2]
    try:
        return float(s)
    except Exception:
        return float(default)


_GOOGLE_TTS_CLIENT = None

def _get_google_tts_client():
    global _GOOGLE_TTS_CLIENT
    if _GOOGLE_TTS_CLIENT is None:
        try:
            from google.cloud import texttospeech as tts
            _GOOGLE_TTS_CLIENT = tts.TextToSpeechClient()
        except Exception as e:
            print(f"[TTS] Failed to initialize Google TTS client: {e}")
            raise
    return _GOOGLE_TTS_CLIENT

def _resolve_google_voice(requested_voice: str | None, text: str) -> tuple[str, str]:
    """
    Returns (language_code, voice_name).
    If `requested_voice` is set (env or arg), we use it; else we try to pick a male en-IN voice.
    If the text looks Hindi (Devanagari), we try hi-IN male; otherwise en-IN male.
    """
    import re, os
    from google.cloud import texttospeech as tts

    # If provided explicitly, honor it.
    if requested_voice:
        # Handle voice keys from our presets
        if requested_voice in ["in_male", "in_female", "in_chirp3"]:
            # Map our preset keys to actual voice names
            voice_mapping = {
                "in_male": "hi-IN-Neural2-D",
                "in_female": "hi-IN-Neural2-A",
                "in_chirp3": "hi-IN-Neural2-D"  # Using the same male voice
            }
            actual_voice_name = voice_mapping.get(requested_voice, requested_voice)
            return "hi-IN", actual_voice_name
        else:
            # For direct voice names, parse the language code
            parts = requested_voice.split("-")
            lang_code = "-".join(parts[:2]) if len(parts) >= 2 else "en-IN"
            return lang_code, requested_voice

    # Detect script to pick language
    looks_devanagari = bool(re.search(r"[\u0900-\u097F]", text))
    language_code = os.getenv("GOOGLE_TTS_LANG") or ("hi-IN" if looks_devanagari else "en-IN")

    # Try to find a male voice via API
    try:
        client = _get_google_tts_client()
        voices = client.list_voices(language_code=language_code).voices
        male = [v for v in voices if v.ssml_gender == tts.SsmlVoiceGender.MALE]
        name = male[0].name if male else (voices[0].name if voices else None)
        if name:
            return language_code, name
    except Exception as e:
        print(f"[TTS] Voice resolution failed: {e}")
        pass

    # Last-resort guess (commonly-present voices; override with env if needed)
    guessed = "en-IN-Neural2-D" if language_code == "en-IN" else "hi-IN-Neural2-D"
    return language_code, os.getenv("GOOGLE_TTS_VOICE", guessed)

# ---------- TTS (Google Cloud) ----------
def ssml_to_speech_url(
    ssml: str,
    out_dir: str = AUDIO_DIR,
    voice: str | None = None,   # e.g., "en-IN-Neural2-D" for Indian male English, or "hi-IN-..." for Hindi male
    speed: float | None = None, # 0.25–4.0 (1.0 = normal)
    pitch: float | None = None, # -20.0 to +20.0 semitones
) -> str:
    from google.cloud import texttospeech as tts

    os.makedirs(out_dir, exist_ok=True)

    # 1) Clean plain text
    text = _strip_markup(ssml) or " "

    # 2) Pick voice/language
    language_code, voice_name = _resolve_google_voice(voice or os.getenv("GOOGLE_TTS_VOICE"), text)
    speaking_rate = float(os.getenv("GOOGLE_TTS_SPEED", "1.0")) if speed is None else float(speed)
    pitch_val     = float(os.getenv("GOOGLE_TTS_PITCH", "0"))   if pitch is None else float(pitch)

    print(f"[TTS] Google → voice={voice_name} lang={language_code} rate={speaking_rate} pitch={pitch_val}")
    print(f"[TTS] DEBUG: Requested voice parameter was: {voice}")
    print(f"[TTS] DEBUG: Resolved voice name: {voice_name}")
    
    # Add debugging for voice gender
    try:
        client = _get_google_tts_client()
        voices = client.list_voices(language_code=language_code).voices
        target_voice = next((v for v in voices if v.name == voice_name), None)
        if target_voice:
            gender = "MALE" if target_voice.ssml_gender == tts.SsmlVoiceGender.MALE else "FEMALE"
            print(f"[TTS] DEBUG: Voice gender is {gender}")
        else:
            print(f"[TTS] DEBUG: Could not find voice {voice_name} in available voices")
    except Exception as e:
        print(f"[TTS] DEBUG: Failed to check voice gender: {e}")
    
    try:
        client = _get_google_tts_client()

        # Determine if we should use SSML or plain text
        # Some voices (like HD voices) don't support SSML
        use_ssml = not (voice_name.endswith("-HD-Aoede") or voice_name.endswith("-HD-Aoede-Alpha"))
        
        if use_ssml:
            synthesis_input = tts.SynthesisInput(ssml=ssml)  # Use SSML directly
        else:
            # For voices that don't support SSML, use plain text
            synthesis_input = tts.SynthesisInput(text=text)
            
        voice_sel = tts.VoiceSelectionParams(language_code=language_code, name=voice_name)
        audio_cfg = tts.AudioConfig(
            audio_encoding=tts.AudioEncoding.MP3,  # Changed from LINEAR16 to MP3 for better compatibility
            speaking_rate=speaking_rate,
            pitch=pitch_val,
        )

        resp = client.synthesize_speech(input=synthesis_input, voice=voice_sel, audio_config=audio_cfg)

        file_id = uuid.uuid4().hex
        out_path = Path(out_dir) / f"{file_id}.mp3"
        with open(out_path, "wb") as f:
            f.write(resp.audio_content)

        # Optional: write sidecar text to debug what was spoken
        try:
            with open(Path(out_dir) / f"{file_id}.txt", "w", encoding="utf-8") as f:
                f.write(text)
        except Exception: pass

        print(f"[TTS] saved → {out_path.name}")
        return f"/static/audio/{out_path.name}"
    except Exception as e:
        print(f"[TTS] Google failed: {type(e).__name__}: {e}")
        if os.getenv("GOOGLE_TTS_REQUIRED", "1") == "1":
            raise
        # offline fallback (pyttsx3)
        return text_to_speech_wav(text, out_dir=out_dir)


# ---------- STT (faster-whisper) ----------
from faster_whisper import WhisperModel
_WHISPER = None  # cache model so we don't re-load each request

def audiofile_to_text_whisper(file: UploadFile, model_name: str = "small", compute_type: str = "int8") -> str:
    """
    Transcribe an uploaded audio file using faster-whisper.
    Requires: `pip install faster-whisper pydub` and ffmpeg/ffprobe.
    """
    global _WHISPER
    if _WHISPER is None:
        _WHISPER = WhisperModel(model_name, compute_type=compute_type)

    # Save the uploaded file to a temp path
    temp_dir = "temp_audio"
    os.makedirs(temp_dir, exist_ok=True)
    raw_path = os.path.join(temp_dir, f"{uuid.uuid4().hex}_{file.filename or 'input'}")
    with open(raw_path, "wb") as f:
        f.write(file.file.read())

    # Convert to 16k mono WAV (with format hint)
    wav_path = raw_path + ".wav"
    fmt = _guess_format(file)
    try:
        seg = AudioSegment.from_file(raw_path, format=fmt) if fmt else AudioSegment.from_file(raw_path)
        seg.set_frame_rate(16000).set_channels(1).export(wav_path, format="wav")
    except Exception as e:
        # Fix: Use the correct attribute name for ffprobe
        raise RuntimeError(
            f"Audio conversion failed via ffmpeg. "
            f"ffmpeg={AudioSegment.converter!r} ffprobe={AudioSegment.ffmpeg!r} "
            f"content_type={(file.content_type or 'n/a')} guessed_format={fmt!r}; "
            f"original={type(e).__name__}: {e}"
        ) from e

    # Transcribe
    segments, _ = _WHISPER.transcribe(wav_path)
    text = " ".join(seg.text for seg in segments).strip()

    # Cleanup
    for p in (raw_path, wav_path):
        try: os.remove(p)
        except: pass
    return text