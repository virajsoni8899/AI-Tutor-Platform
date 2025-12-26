# backend/routes/stt.py
from fastapi import APIRouter, UploadFile, File, Form, HTTPException
from backend.agent.speech import audiofile_to_text_whisper  # note: agents (plural)

router = APIRouter()

@router.post("/stt")
async def stt(audio: UploadFile = File(...), lang: str = Form("auto")):
    """
    Accepts multipart/form-data with fields:
      - audio: UploadFile (webm/opus is fine; pydub+ffmpeg will convert)
      - lang:  optional, currently unused by your function
    Returns: { "text": "<transcript>" }
    """
    if not audio:
        raise HTTPException(status_code=400, detail="No audio file provided")
    try:
        text = audiofile_to_text_whisper(audio)  # your function
        return {"text": text}
    except Exception as e:
        # Keep response shape stable for the UI; surface the error for debugging.
        return {"text": "", "error": f"{type(e).__name__}: {e}"}
