from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from backend.database import Base, engine
from backend.auth.routes import router as auth_router
from backend.routes.chat_ws import router as chat_ws_router
from fastapi.staticfiles import StaticFiles
from pathlib import Path
from dotenv import load_dotenv
from backend.routes.stt import router as stt_router
import os
os.environ.setdefault("FFMPEG_BINARY",  r"C:\Users\ADMIN\AppData\Local\Microsoft\WinGet\Links\ffmpeg.exe")
os.environ.setdefault("FFPROBE_BINARY", r"C:\Users\ADMIN\AppData\Local\Microsoft\WinGet\Links\ffprobe.exe")
load_dotenv()

# Ensure Google TTS credentials are available if a key file is present
GOOGLE_KEY_PATH = os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
KEYS_DIR = Path(__file__).resolve().parent / "keys"
if not GOOGLE_KEY_PATH:
    # try to auto-pick a json in backend/keys/
    try:
        key_files = list(KEYS_DIR.glob("*.json"))
        if key_files:
            os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = str(key_files[0])
    except Exception:
        pass

# Prefer Google TTS; set a flag so we don't silently fall back
os.environ.setdefault("GOOGLE_TTS_REQUIRED", "1")

app = FastAPI(title="Auth with Class Selection")

# saving the audio file
STATIC_DIR = Path(__file__).resolve().parent / "static"
(STATIC_DIR / "audio").mkdir(parents=True, exist_ok=True)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR), html=False), name="static")

# 👇 Add CORS BEFORE mounting routers
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",   # add this too (many setups use 127.0.0.1)
        "http://localhost:5174",
        "http://127.0.0.1:5174",
        "http://localhost:3000",   # Common React dev server port
        "http://127.0.0.1:3000",   # Common React dev server port
        "http://localhost:8080",   # Common alternative port
        "http://127.0.0.1:8080",   # Common alternative port
    ],
    allow_credentials=True,
    allow_methods=["*"],           # OPTIONS included
    allow_headers=["*"],           # allow Content-Type: application/json, etc.
)

Base.metadata.create_all(bind=engine)

app.include_router(auth_router, prefix="/auth", tags=["auth"])
app.include_router(chat_ws_router, prefix="/agent", tags=["agent"])
app.include_router(stt_router, prefix="/agent", tags=["agent"])

@app.get("/health")
def health():
    return {"ok": True}