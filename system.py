import shutil, subprocess, httpx, platform, os
from .config import OLLAMA_URL, COMFY_URL, STORAGE

def gpu():
    exe = shutil.which("nvidia-smi")
    if not exe: return {"found": False, "note": "No NVIDIA GPU detected. Local image/video models will be very slow or unusable; use cloud providers for those stages."}
    try:
        out = subprocess.run([exe, "--query-gpu=name,memory.total,memory.used,utilization.gpu", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, timeout=5).stdout.strip().splitlines()[0].split(",")
        return {"found": True, "name": out[0].strip(), "vram_total_mb": int(out[1]), "vram_used_mb": int(out[2]), "util_pct": int(out[3])}
    except Exception as e:
        return {"found": False, "note": f"nvidia-smi failed: {e}"}

def vram_guidance(g):
    if not g.get("found"): return {"llm": "small models on CPU only", "image": "cloud recommended", "video": "cloud recommended"}
    gb = g["vram_total_mb"] / 1024
    return {
        "llm": "7-8B models OK" if gb >= 8 else "3B models or less",
        "image": "SDXL / Flux-schnell (quantized)" if gb >= 8 else ("SD 1.5 only" if gb >= 4 else "cloud recommended"),
        "video": "Wan 2.x / LTX-Video class models" if gb >= 12 else "cloud recommended (open video models need roughly 12GB+ VRAM)",
    }

def hardware():
    g = gpu(); du = shutil.disk_usage(STORAGE)
    return {"os": platform.platform(), "cpu_count": os.cpu_count(), "gpu": g, "guidance": vram_guidance(g),
            "disk_free_gb": round(du.free / 1e9, 1)}

def storage_used_bytes():
    return sum(f.stat().st_size for f in STORAGE.rglob("*") if f.is_file())

def check_ffmpeg():
    exe = shutil.which("ffmpeg")
    if not exe: return {"id": "ffmpeg", "name": "FFmpeg", "kind": "local", "cost": "free", "status": "not_configured",
                        "help": "Install FFmpeg and add it to PATH (Windows: 'winget install Gyan.FFmpeg')."}
    v = subprocess.run([exe, "-version"], capture_output=True, text=True).stdout.splitlines()[0]
    return {"id": "ffmpeg", "name": "FFmpeg", "kind": "local", "cost": "free", "status": "connected", "detail": v}

def _http(id_, name, url, path, help_, detail_fn):
    base = {"id": id_, "name": name, "kind": "local", "cost": "free"}
    try:
        r = httpx.get(url + path, timeout=2.5); r.raise_for_status()
        return {**base, "status": "connected", "detail": detail_fn(r.json())}
    except Exception:
        return {**base, "status": "not_configured", "help": help_}

def providers():
    return [
        _http("ollama", "Ollama (LLM)", OLLAMA_URL, "/api/tags",
              "Install Ollama from ollama.com, then run 'ollama pull llama3.1:8b'.",
              lambda j: f"{len(j.get('models', []))} model(s) installed"),
        _http("comfyui", "ComfyUI (images / video)", COMFY_URL, "/system_stats",
              "Install ComfyUI and start it (default port 8188).", lambda j: "running"),
        check_ffmpeg(),
        {"id": "tts_local", "name": "Local TTS", "kind": "local", "cost": "free", "status": "not_configured",
         "help": "Adapter arrives in Phase 6 (Piper / Coqui XTTS)."},
        {"id": "cloud_video", "name": "Cloud video provider", "kind": "cloud", "cost": "paid", "status": "not_configured",
         "help": "Adapter arrives in Phase 5. API key goes in backend/.env, never in the browser."},
    ]
