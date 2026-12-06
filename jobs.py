from sqlalchemy.orm import Session
from .db import Job, AgentEvent
from .config import MAX_RETRIES

TRANSITIONS = {
    "pending": {"running", "paused", "cancelled"},
    "running": {"completed", "failed", "paused", "cancelled", "needs_approval"},
    "paused": {"pending", "cancelled"},
    "failed": {"pending", "cancelled"},          # manual retry
    "needs_approval": {"pending", "cancelled"},
    "completed": set(), "cancelled": set(),
}

def log(db: Session, agent, msg, level="info", job_id=None):
    db.add(AgentEvent(agent=agent, message=msg, level=level, job_id=job_id)); db.commit()

def transition(db: Session, job: Job, new: str):
    if new not in TRANSITIONS[job.status]:
        raise ValueError(f"Cannot move job from {job.status} to {new}")
    job.status = new; db.commit()
    log(db, job.agent, f"{job.kind}: {new}", job_id=job.id)

def record_failure(db: Session, job: Job, error: str):
    """Bounded retry: after MAX_RETRIES failed attempts the job asks for human approval."""
    job.attempts += 1; job.error = error
    nxt = "failed" if job.attempts < MAX_RETRIES else "needs_approval"
    transition(db, job, nxt)
    if nxt == "failed":
        transition(db, job, "pending")   # eligible for automatic retry
    log(db, job.agent, f"attempt {job.attempts}/{MAX_RETRIES} failed: {error}", "error", job.id)
    return job
