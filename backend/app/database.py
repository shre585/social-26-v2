from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import declarative_base, sessionmaker
from app.config import settings


def normalize_database_url(raw_url: str) -> str:
    """
    Normalize DATABASE_URL for SQLAlchemy + psycopg3 in production,
    or default to local SQLite inside UPLOAD_DIR when unset.
    """
    cleaned = (raw_url or "").strip()
    if not cleaned:
        sqlite_path = (settings.UPLOAD_DIR / "social26.db").resolve()
        sqlite_path.parent.mkdir(parents=True, exist_ok=True)
        return f"sqlite:///{sqlite_path.as_posix()}"

    if cleaned.startswith("postgres://"):
        return "postgresql+psycopg://" + cleaned[len("postgres://"):]
    if cleaned.startswith("postgresql://"):
        return "postgresql+psycopg://" + cleaned[len("postgresql://"):]
    return cleaned


def build_engine(raw_url: str = ""):
    """Construct a configured SQLAlchemy Engine for PostgreSQL or SQLite."""
    url = normalize_database_url(raw_url or settings.DATABASE_URL)
    is_sqlite = url.startswith("sqlite")

    if is_sqlite:
        eng = create_engine(
            url,
            connect_args={"check_same_thread": False, "timeout": 15.0},
            future=True,
        )

        @event.listens_for(eng, "connect")
        def _set_sqlite_pragmas(dbapi_conn, _conn_record):
            cursor = dbapi_conn.cursor()
            cursor.execute("PRAGMA journal_mode=WAL;")
            cursor.execute("PRAGMA foreign_keys=ON;")
            cursor.close()

        return eng

    return create_engine(
        url,
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=10,
        future=True,
    )


engine = build_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False, future=True)
Base = declarative_base()


def get_db_engine_name() -> str:
    return "sqlite" if str(engine.url).startswith("sqlite") else "postgresql"


def init_db() -> None:
    """Create database tables if they do not yet exist."""
    from app.models import db_models  # noqa: F401
    Base.metadata.create_all(bind=engine)


def check_db_connectivity() -> bool:
    """Verify live database connectivity with SELECT 1."""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False
