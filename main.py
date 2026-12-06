import hashlib, shutil, pathlib
from fastapi import FastAPI, Depends, HTTPException, Header, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from . import db as D, system, jobs as J
from .config import API_TOKEN, STORAGE, MAX_RETRIES

def auth(authorization: str = Header(default="")):
    if authorization != f"Bearer {API_TOKEN}": raise HTTPException(401, "Missing or invalid API token")

app = FastAPI(title="Nayan AI Animation Studio", dependencies=[Depends(auth)])
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
                   allow_methods=["*"], allow_headers=["*"])
D.init_db()
DB = Depends(D.get_db)

class ProjectIn(BaseModel):
    title: str; description: str = ""; mode: str = "local"
class CharacterIn(BaseModel):
    name: str; personality: str = ""; backstory: str = ""; appearance: dict = {}; speaking_style: str = ""

def ser(o, skip=()):
    return {c.name: getattr(o, c.name) for c in o.__table__.columns if c.name not in skip}

@app.get("/api/health")
def health(): return {"ok": True}

@app.get("/api/providers")
def providers(): return system.providers()

@app.get("/api/hardware")
def hardware(): return system.hardware()

@app.get("/api/dashboard")
def dashboard(db: Session = DB):
    n = lambda q: db.scalar(q) or 0
    return {
        "projects": n(select(func.count(D.Project.id))),
        "completed": n(select(func.count(D.Project.id)).where(D.Project.status == "complete")),
        "active_jobs": n(select(func.count(D.Job.id)).where(D.Job.status.in_(["pending", "running"]))),
        "characters": n(select(func.count(D.Character.id))),
        "failed_attempts": n(select(func.coalesce(func.sum(D.Job.attempts), 0))),
        "cost_actual": n(select(func.coalesce(func.sum(D.Job.actual_cost), 0.0))),
        "storage_bytes": system.storage_used_bytes(),
        "recent_projects": [ser(p) for p in db.scalars(select(D.Project).order_by(D.Project.updated_at.desc()).limit(5))],
        "recent_errors": [ser(e) for e in db.scalars(select(D.AgentEvent).where(D.AgentEvent.level == "error").order_by(D.AgentEvent.created_at.desc()).limit(5))],
    }

# ---- projects
@app.post("/api/projects", status_code=201)
def create_project(p: ProjectIn, db: Session = DB):
    if p.mode not in ("local", "cloud_assisted"): raise HTTPException(422, "mode must be local or cloud_assisted")
    row = D.Project(**p.model_dump()); db.add(row); db.commit()
    (STORAGE / "projects" / row.id).mkdir(parents=True, exist_ok=True)
    return ser(row)

@app.get("/api/projects")
def list_projects(db: Session = DB):
    return [ser(p) for p in db.scalars(select(D.Project).order_by(D.Project.updated_at.desc()))]

@app.get("/api/projects/{pid}")
def get_project(pid: str, db: Session = DB):
    p = db.get(D.Project, pid)
    if not p: raise HTTPException(404, "Project not found")
    return ser(p)

@app.delete("/api/projects/{pid}", status_code=204)
def delete_project(pid: str, db: Session = DB):
    p = db.get(D.Project, pid)
    if not p: raise HTTPException(404, "Project not found")
    db.delete(p); db.commit(); shutil.rmtree(STORAGE / "projects" / pid, ignore_errors=True)

# ---- characters (identity protection)
def _js(d): return {k: (str(v) if hasattr(v, "isoformat") else v) for k, v in d.items()}
def snapshot(c): return {**_js(ser(c)), "references": [_js(ser(r)) for r in c.references]}

@app.post("/api/characters", status_code=201)
def create_character(c: CharacterIn, db: Session = DB):
    if db.scalar(select(D.Character).where(D.Character.name == c.name)): raise HTTPException(409, "A character with this name already exists")
    row = D.Character(**c.model_dump()); db.add(row); db.commit(); return ser(row)

@app.get("/api/characters")
def list_characters(db: Session = DB):
    return [{**ser(c), "reference_count": len(c.references), "has_voice": c.voice is not None} for c in db.scalars(select(D.Character))]

@app.put("/api/characters/{cid}")
def update_character(cid: str, c: CharacterIn, confirm_identity_change: bool = False, db: Session = DB):
    row = db.get(D.Character, cid)
    if not row: raise HTTPException(404, "Character not found")
    if row.status == "approved":
        if not confirm_identity_change:
            raise HTTPException(409, "This character is approved and locked. Resend with confirm_identity_change=true to create a new version.")
        db.add(D.CharacterVersion(character_id=cid, version=row.version, snapshot=snapshot(row), reason="identity change authorised by user"))
        row.version += 1
    for k, v in c.model_dump().items(): setattr(row, k, v)
    db.commit(); return ser(row)

@app.post("/api/characters/{cid}/approve")
def approve_character(cid: str, db: Session = DB):
    row = db.get(D.Character, cid)
    if not row: raise HTTPException(404, "Character not found")
    if len(row.references) == 0: raise HTTPException(422, "Upload at least one reference image before approving")
    row.status = "approved"; db.commit(); return ser(row)

@app.post("/api/characters/{cid}/references", status_code=201)
def add_reference(cid: str, angle: str = "front", file: UploadFile = File(...), db: Session = DB):
    row = db.get(D.Character, cid)
    if not row: raise HTTPException(404, "Character not found")
    if row.status == "approved": raise HTTPException(409, "Approved character: authorise an identity change first")
    ext = pathlib.Path(file.filename or "").suffix.lower()
    if ext not in (".png", ".jpg", ".jpeg", ".webp"): raise HTTPException(422, "Reference must be PNG, JPG or WEBP")
    data = file.file.read()
    if len(data) > 20_000_000: raise HTTPException(413, "File over 20 MB")
    sha = hashlib.sha256(data).hexdigest()
    d = STORAGE / "characters" / cid; d.mkdir(parents=True, exist_ok=True)
    path = d / f"{angle}-{sha[:12]}{ext}"; path.write_bytes(data)
    ref = D.CharacterReference(character_id=cid, angle=angle, path=str(path), sha256=sha); db.add(ref); db.commit()
    return ser(ref)

@app.get("/api/characters/{cid}/versions")
def versions(cid: str, db: Session = DB):
    return [ser(v) for v in db.scalars(select(D.CharacterVersion).where(D.CharacterVersion.character_id == cid).order_by(D.CharacterVersion.version))]

@app.post("/api/projects/{pid}/characters/{cid}", status_code=201)
def attach_character(pid: str, cid: str, db: Session = DB):
    c = db.get(D.Character, cid)
    if not db.get(D.Project, pid) or not c: raise HTTPException(404, "Project or character not found")
    if c.status != "approved": raise HTTPException(422, "Only approved characters can join a project")
    db.merge(D.ProjectCharacter(project_id=pid, character_id=cid, character_version=c.version)); db.commit()
    return {"project_id": pid, "character_id": cid, "pinned_version": c.version}

# ---- jobs / queue
class JobIn(BaseModel):
    project_id: str | None = None; agent: str; kind: str; provider: str = ""; payload: dict = {}; est_cost: float = 0.0

@app.post("/api/jobs", status_code=201)
def create_job(j: JobIn, confirm_cost: bool = False, db: Session = DB):
    if j.est_cost > 0 and not confirm_cost:
        raise HTTPException(402, f"Estimated cost {j.est_cost:.2f}. Resend with confirm_cost=true to approve.")
    row = D.Job(**j.model_dump()); db.add(row); db.commit(); J.log(db, j.agent, f"{j.kind}: queued", job_id=row.id); return ser(row)

@app.get("/api/jobs")
def list_jobs(status: str | None = None, db: Session = DB):
    q = select(D.Job).order_by(D.Job.created_at.desc()).limit(200)
    if status: q = q.where(D.Job.status == status)
    return [ser(j) for j in db.scalars(q)]

@app.post("/api/jobs/{jid}/{action}")
def job_action(jid: str, action: str, db: Session = DB):
    job = db.get(D.Job, jid)
    if not job: raise HTTPException(404, "Job not found")
    target = {"pause": "paused", "resume": "pending", "cancel": "cancelled", "approve": "pending", "retry": "pending"}.get(action)
    if not target: raise HTTPException(422, "Unknown action")
    try:
        if action in ("approve", "retry"): job.attempts = 0
        J.transition(db, job, target)
    except ValueError as e: raise HTTPException(409, str(e))
    return ser(job)

@app.get("/api/agent-events")
def events(limit: int = 50, db: Session = DB):
    return [ser(e) for e in db.scalars(select(D.AgentEvent).order_by(D.AgentEvent.created_at.desc()).limit(limit))]
