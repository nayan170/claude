import os, tempfile
os.environ["NAYAN_HOME"] = tempfile.mkdtemp(); os.environ["NAYAN_TOKEN"] = "t"
from fastapi.testclient import TestClient
from app.main import app
c = TestClient(app); H = {"Authorization": "Bearer t"}

def test_auth_required():
    assert c.get("/api/projects").status_code == 401
    assert c.get("/api/projects", headers=H).status_code == 200

def test_project_crud():
    r = c.post("/api/projects", json={"title": "Ep1"}, headers=H); assert r.status_code == 201
    pid = r.json()["id"]
    assert c.get(f"/api/projects/{pid}", headers=H).json()["title"] == "Ep1"
    assert c.delete(f"/api/projects/{pid}", headers=H).status_code == 204
    assert c.get(f"/api/projects/{pid}", headers=H).status_code == 404

def test_character_identity_lock():
    cid = c.post("/api/characters", json={"name": "Nayan", "appearance": {"hair": "black"}}, headers=H).json()["id"]
    assert c.post(f"/api/characters/{cid}/approve", headers=H).status_code == 422          # no refs yet
    r = c.post(f"/api/characters/{cid}/references?angle=front", files={"file": ("a.png", b"\x89PNGdata", "image/png")}, headers=H)
    assert r.status_code == 201
    assert c.post(f"/api/characters/{cid}/approve", headers=H).status_code == 200
    body = {"name": "Nayan", "appearance": {"hair": "red"}}
    assert c.put(f"/api/characters/{cid}", json=body, headers=H).status_code == 409        # locked
    assert c.put(f"/api/characters/{cid}?confirm_identity_change=true", json=body, headers=H).json()["version"] == 2
    assert len(c.get(f"/api/characters/{cid}/versions", headers=H).json()) == 1             # v1 preserved
    assert c.post("/api/characters/x/references", files={"file": ("a.exe", b"x")}, headers=H).status_code == 404

def test_project_pins_approved_character_only():
    pid = c.post("/api/projects", json={"title": "P"}, headers=H).json()["id"]
    draft = c.post("/api/characters", json={"name": "Draft"}, headers=H).json()["id"]
    assert c.post(f"/api/projects/{pid}/characters/{draft}", headers=H).status_code == 422

def test_bounded_retries_then_approval():
    from app.db import SessionLocal, Job
    from app import jobs as J
    jid = c.post("/api/jobs", json={"agent": "image", "kind": "scene_image"}, headers=H).json()["id"]
    with SessionLocal() as s:
        job = s.get(Job, jid)
        for _ in range(3):
            J.transition(s, job, "running"); J.record_failure(s, job, "boom")
        assert job.attempts == 3 and job.status == "needs_approval"   # no 4th automatic attempt
    assert c.post(f"/api/jobs/{jid}/approve", headers=H).json()["status"] == "pending"

def test_cost_gate():
    r = c.post("/api/jobs", json={"agent": "video", "kind": "clip", "est_cost": 1.5}, headers=H)
    assert r.status_code == 402
    assert c.post("/api/jobs?confirm_cost=true", json={"agent": "video", "kind": "clip", "est_cost": 1.5}, headers=H).status_code == 201

def test_providers_honest():
    ids = {p["id"]: p["status"] for p in c.get("/api/providers", headers=H).json()}
    assert ids["cloud_video"] == "not_configured" and ids["tts_local"] == "not_configured"
    assert c.get("/api/dashboard", headers=H).json()["characters"] >= 1
