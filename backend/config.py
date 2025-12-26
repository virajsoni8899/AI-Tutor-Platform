# backend/config.py
import os
from pathlib import Path
try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parent / ".env", override=False)
except Exception:
    pass

SECRET_KEY = os.getenv("SECRET_KEY", "CHANGE_ME")
ALGORITHM  = os.getenv("JWT_ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60"))

HERE = Path(__file__).resolve().parent
DATABASE_URL = f"sqlite:///{(HERE / 'app.db').as_posix()}"

GOOGLE_API_KEY  = os.getenv("GOOGLE_API_KEY")
GEMINI_MODEL    = os.getenv("GEMINI_MODEL", "gemini-1.5-flash")
LLM_TEMPERATURE = float(os.getenv("LLM_TEMPERATURE", "0.2"))

TAVILY_API_KEY = os.getenv("TAVILY_API_KEY", "")
DEFAULT_TZ     = os.getenv("DEFAULT_TZ", "Asia/Kolkata")
