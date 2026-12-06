# Nayan AI Animation Studio — Phase 1 (Foundation)

## Windows setup (one time)
1. Install Python 3.11+ (python.org, tick "Add to PATH") and Node.js 20+ (nodejs.org).
2. Open a terminal in this folder:
   ```
   cd backend
   pip install -r requirements.txt
   uvicorn app.main:app --port 8000
   ```
   On first start a private token is saved to `storage/.api_token`.
3. In a second terminal:
   ```
   cd frontend
   npm install
   npm run dev
   ```
4. Open http://localhost:5173 → Providers & Hardware → paste the token → Save token.

## Optional local tools (needed in later phases)
- Ollama (ollama.com) then `ollama pull llama3.1:8b` — scripts (Phase 2)
- ComfyUI — images and video (Phases 4-5)
- FFmpeg (`winget install Gyan.FFmpeg`) — final MP4 (Phase 7)

## Tests
`cd backend && python -m pytest`

## Database
SQLite file at `storage/nayan.db` (schema in `backend/app/db.py`). Set `NAYAN_DB` to a PostgreSQL URL to switch; no code changes.
