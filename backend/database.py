# backend/database.py
import os
from pathlib import Path
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

# ---- Resolve a single canonical DB URL ----
try:
    # If you already define DATABASE_URL in backend.config, use it
    from backend.config import DATABASE_URL as CFG_DATABASE_URL
except Exception:
    CFG_DATABASE_URL = os.getenv("DATABASE_URL", "")

DB_URL = (CFG_DATABASE_URL or "").strip()

if not DB_URL:
    # Default to backend/data/app.db — always absolute and stable
    BASE_DIR = Path(__file__).resolve().parent
    DATA_DIR = BASE_DIR / "data"
    DATA_DIR.mkdir(exist_ok=True)
    SQLITE_PATH = (DATA_DIR / "app.db").resolve()
    DB_URL = f"sqlite:///{SQLITE_PATH.as_posix()}"

# If it's sqlite and looks relative (sqlite:///relative/path.db), make it absolute
if DB_URL.startswith("sqlite:///") and not DB_URL.startswith("sqlite:////"):
    rel = DB_URL.replace("sqlite:///", "", 1)
    p = Path(rel)
    if not p.is_absolute():
        BASE_DIR = Path(__file__).resolve().parent
        abs_path = (BASE_DIR / p).resolve()
        DB_URL = f"sqlite:///{abs_path.as_posix()}"

# ---- SQLAlchemy engine/session/base ----
connect_args = {"check_same_thread": False} if DB_URL.startswith("sqlite") else {}
engine = create_engine(
    DB_URL,
    connect_args=connect_args,
    pool_pre_ping=True,
    echo=os.getenv("SQL_ECHO", "0") == "1",  # set SQL_ECHO=1 to debug SQL
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

print(f"[DB] Using {DB_URL}")  # visible on startup

# FastAPI dependency
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
