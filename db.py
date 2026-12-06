import uuid, datetime as dt
from sqlalchemy import create_engine, String, Text, Integer, Float, ForeignKey, JSON, DateTime, event
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker, relationship
from .config import DB_URL

def uid(): return uuid.uuid4().hex
def now(): return dt.datetime.now(dt.timezone.utc)

class Base(DeclarativeBase): pass
def col(t=String, **k): return mapped_column(t, **k)

class Project(Base):
    __tablename__ = "projects"
    id: Mapped[str] = col(primary_key=True, default=uid)
    title: Mapped[str] = col(String(200))
    description: Mapped[str] = col(Text, default="")
    status: Mapped[str] = col(String(30), default="draft")  # draft|scripting|storyboard|producing|complete
    mode: Mapped[str] = col(String(20), default="local")    # local|cloud_assisted
    created_at = col(DateTime(timezone=True), default=now)
    updated_at = col(DateTime(timezone=True), default=now, onupdate=now)

class Script(Base):
    __tablename__ = "scripts"
    id: Mapped[str] = col(primary_key=True, default=uid)
    project_id: Mapped[str] = col(ForeignKey("projects.id", ondelete="CASCADE"))
    kind: Mapped[str] = col(String(20))          # original|approved
    body: Mapped[str] = col(Text, default="")
    version: Mapped[int] = col(Integer, default=1)
    created_at = col(DateTime(timezone=True), default=now)

class Character(Base):
    __tablename__ = "characters"
    id: Mapped[str] = col(primary_key=True, default=uid)   # permanent identity
    name: Mapped[str] = col(String(100), unique=True)
    status: Mapped[str] = col(String(20), default="draft")  # draft|approved (approved => identity locked)
    personality: Mapped[str] = col(Text, default="")
    backstory: Mapped[str] = col(Text, default="")
    appearance: Mapped[dict] = col(JSON, default=dict)  # face, hair, body, clothing, accessories, style
    speaking_style: Mapped[str] = col(Text, default="")
    version: Mapped[int] = col(Integer, default=1)
    created_at = col(DateTime(timezone=True), default=now)
    references = relationship("CharacterReference", cascade="all, delete-orphan")
    voice = relationship("VoiceProfile", uselist=False, cascade="all, delete-orphan")

class CharacterVersion(Base):
    __tablename__ = "character_versions"
    id: Mapped[str] = col(primary_key=True, default=uid)
    character_id: Mapped[str] = col(ForeignKey("characters.id", ondelete="CASCADE"))
    version: Mapped[int] = col(Integer)
    snapshot: Mapped[dict] = col(JSON)
    reason: Mapped[str] = col(Text, default="")
    created_at = col(DateTime(timezone=True), default=now)

class CharacterReference(Base):
    __tablename__ = "character_references"
    id: Mapped[str] = col(primary_key=True, default=uid)
    character_id: Mapped[str] = col(ForeignKey("characters.id", ondelete="CASCADE"))
    angle: Mapped[str] = col(String(30), default="front")
    path: Mapped[str] = col(Text)
    sha256: Mapped[str] = col(String(64))
    created_at = col(DateTime(timezone=True), default=now)

class VoiceProfile(Base):
    __tablename__ = "voice_profiles"
    id: Mapped[str] = col(primary_key=True, default=uid)
    character_id: Mapped[str | None] = col(ForeignKey("characters.id", ondelete="CASCADE"), nullable=True, unique=True)  # null => narrator
    label: Mapped[str] = col(String(100), default="")
    provider: Mapped[str] = col(String(50))
    provider_voice_id: Mapped[str] = col(String(200))
    language: Mapped[str] = col(String(20), default="en")
    accent: Mapped[str] = col(String(50), default="")
    speed: Mapped[float] = col(Float, default=1.0)
    pitch: Mapped[float] = col(Float, default=0.0)
    emotion: Mapped[str] = col(String(100), default="")
    pronunciation: Mapped[dict] = col(JSON, default=dict)

class ProjectCharacter(Base):
    __tablename__ = "project_characters"
    project_id: Mapped[str] = col(ForeignKey("projects.id", ondelete="CASCADE"), primary_key=True)
    character_id: Mapped[str] = col(ForeignKey("characters.id"), primary_key=True)
    character_version: Mapped[int] = col(Integer)  # version pinned at project time

class Scene(Base):
    __tablename__ = "scenes"
    id: Mapped[str] = col(primary_key=True, default=uid)
    project_id: Mapped[str] = col(ForeignKey("projects.id", ondelete="CASCADE"))
    idx: Mapped[int] = col(Integer)
    data: Mapped[dict] = col(JSON, default=dict)  # location, camera, action, characters[], dialogue[], duration
    status: Mapped[str] = col(String(20), default="planned")  # planned|approved|done
    approved: Mapped[int] = col(Integer, default=0)

class Asset(Base):
    __tablename__ = "assets"
    id: Mapped[str] = col(primary_key=True, default=uid)
    project_id: Mapped[str] = col(ForeignKey("projects.id", ondelete="CASCADE"))
    scene_id: Mapped[str | None] = col(ForeignKey("scenes.id", ondelete="SET NULL"), nullable=True)
    kind: Mapped[str] = col(String(20))  # image|clip|dialogue|narration|music|sfx|subtitle|final
    path: Mapped[str] = col(Text)
    bytes: Mapped[int] = col(Integer, default=0)
    approved: Mapped[int] = col(Integer, default=0)
    meta: Mapped[dict] = col(JSON, default=dict)
    created_at = col(DateTime(timezone=True), default=now)

class Job(Base):
    __tablename__ = "jobs"
    id: Mapped[str] = col(primary_key=True, default=uid)
    project_id: Mapped[str | None] = col(ForeignKey("projects.id", ondelete="CASCADE"), nullable=True)
    scene_id: Mapped[str | None] = col(String, nullable=True)
    agent: Mapped[str] = col(String(30))
    kind: Mapped[str] = col(String(30))
    provider: Mapped[str] = col(String(50), default="")
    status: Mapped[str] = col(String(20), default="pending")  # pending|running|completed|failed|paused|cancelled|needs_approval
    attempts: Mapped[int] = col(Integer, default=0)
    provider_job_id: Mapped[str] = col(String(200), default="")
    payload: Mapped[dict] = col(JSON, default=dict)
    result: Mapped[dict] = col(JSON, default=dict)
    error: Mapped[str] = col(Text, default="")
    est_cost: Mapped[float] = col(Float, default=0.0)
    actual_cost: Mapped[float | None] = col(Float, nullable=True)
    created_at = col(DateTime(timezone=True), default=now)
    updated_at = col(DateTime(timezone=True), default=now, onupdate=now)

class AgentEvent(Base):
    __tablename__ = "agent_events"
    id: Mapped[str] = col(primary_key=True, default=uid)
    job_id: Mapped[str | None] = col(String, nullable=True)
    agent: Mapped[str] = col(String(30))
    level: Mapped[str] = col(String(10), default="info")  # info|warn|error
    message: Mapped[str] = col(Text)
    created_at = col(DateTime(timezone=True), default=now)

engine = create_engine(DB_URL, connect_args={"check_same_thread": False} if DB_URL.startswith("sqlite") else {})
if DB_URL.startswith("sqlite"):
    @event.listens_for(engine, "connect")
    def _fk(c, _):
        c.execute("PRAGMA foreign_keys=ON")
SessionLocal = sessionmaker(engine, expire_on_commit=False)
def init_db(): Base.metadata.create_all(engine)
def get_db():
    with SessionLocal() as s: yield s
