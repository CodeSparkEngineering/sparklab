"""
SparkLab FastAPI backend — wraps pychop3d for the Next.js frontend.
"""
import asyncio
import datetime
import json
import os
import sys
import uuid
import warnings
import zipfile
from typing import Optional

from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))

import numpy as np
import trimesh
import yaml
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from pychop3d.configuration import Configuration
from pychop3d.search import beam_search
from pychop3d import connector, utils

warnings.filterwarnings("ignore")

OUTPUT_ROOT = os.path.join(ROOT, "output")
UPLOAD_ROOT = os.path.join(ROOT, "uploads")
os.makedirs(OUTPUT_ROOT, exist_ok=True)
os.makedirs(UPLOAD_ROOT, exist_ok=True)

PRINTER_PRESETS = [
    {"id": "p1s", "name": "Bambu Lab P1S / X1C", "x": 256, "y": 256, "z": 256},
    {"id": "a1", "name": "Bambu Lab A1", "x": 256, "y": 256, "z": 256},
    {"id": "a1mini", "name": "Bambu Lab A1 mini", "x": 180, "y": 180, "z": 180},
    {"id": "mk4", "name": "Prusa MK4", "x": 250, "y": 210, "z": 220},
    {"id": "ender3", "name": "Ender 3", "x": 220, "y": 220, "z": 250},
    {"id": "voron24", "name": "Voron 2.4 350", "x": 350, "y": 350, "z": 350},
    {"id": "custom", "name": "Personalizado", "x": 200, "y": 200, "z": 200},
]

# ─────────────────────────── Gemini ───────────────────────────
GEMINI_KEY = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
GEMINI_AVAILABLE = bool(GEMINI_KEY)
GEMINI_MODEL = "gemini-2.5-flash"
gemini_client = None

if GEMINI_AVAILABLE:
    try:
        from google import genai
        from google.genai import types as gtypes
        gemini_client = genai.Client(api_key=GEMINI_KEY)
    except Exception as e:
        GEMINI_AVAILABLE = False
        print(f"[SparkLab API] Gemini unavailable: {e}")

# ─────────────────────────── App ───────────────────────────
app = FastAPI(title="SparkLab API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory job registry (would be a DB in production)
JOBS: dict[str, dict] = {}


# ═══════════════════════════════════════════════════════════════════
# MODELS
# ═══════════════════════════════════════════════════════════════════

class ChatMessage(BaseModel):
    role: str  # "user" or "model"
    content: str


class ChatRequest(BaseModel):
    message: str
    history: list[ChatMessage] = []
    params: dict = {}
    mesh_stats: Optional[dict] = None


class ChatResponse(BaseModel):
    text: str
    updated_params: Optional[dict] = None


# ═══════════════════════════════════════════════════════════════════
# HEALTH / META
# ═══════════════════════════════════════════════════════════════════

@app.get("/api/health")
async def health():
    return {
        "status": "ok",
        "ai_available": GEMINI_AVAILABLE,
        "ai_model": GEMINI_MODEL if GEMINI_AVAILABLE else None,
    }


@app.get("/api/printers")
async def list_printers():
    return PRINTER_PRESETS


# ═══════════════════════════════════════════════════════════════════
# MESH ANALYSIS (synchronous, fast)
# ═══════════════════════════════════════════════════════════════════

@app.post("/api/analyze")
async def analyze_mesh(file: UploadFile = File(...)):
    """Quick mesh analysis without chopping."""
    upload_id = uuid.uuid4().hex[:12]
    path = os.path.join(UPLOAD_ROOT, f"{upload_id}_{file.filename}")
    with open(path, "wb") as f:
        f.write(await file.read())

    try:
        m = trimesh.load(path)
        if isinstance(m, trimesh.Scene):
            m = m.dump(concatenate=True)
        ext = m.bounds[1] - m.bounds[0]
        return {
            "upload_id": upload_id,
            "path": path,
            "filename": file.filename,
            "vertices": len(m.vertices),
            "faces": len(m.faces),
            "x": float(ext[0]),
            "y": float(ext[1]),
            "z": float(ext[2]),
            "volume_cm3": float(m.volume) / 1000 if m.is_volume else None,
            "area_cm2": float(m.area) / 100,
            "watertight": bool(m.is_watertight),
            "body_count": int(m.body_count) if hasattr(m, "body_count") else 1,
        }
    except Exception as e:
        raise HTTPException(400, f"Failed to load mesh: {e}")


@app.get("/api/upload/{upload_id}/{filename}")
async def serve_upload(upload_id: str, filename: str):
    """Serve uploaded STL files for the 3D viewer."""
    path = os.path.join(UPLOAD_ROOT, f"{upload_id}_{filename}")
    if not os.path.isfile(path):
        raise HTTPException(404, "File not found")
    return FileResponse(path, media_type="model/stl")


# ═══════════════════════════════════════════════════════════════════
# CHOP — async background job
# ═══════════════════════════════════════════════════════════════════

def _run_chop(job_id: str, params: dict):
    """Synchronous chop runner — executed in a thread."""
    job = JOBS[job_id]

    def emit(stage: str, progress: float, message: str = ""):
        job["events"].append({
            "stage": stage,
            "progress": progress,
            "message": message,
            "ts": datetime.datetime.utcnow().isoformat(),
        })

    try:
        emit("preparing", 0.05, "Preparando configuração")
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        job_dir = os.path.join(OUTPUT_ROOT, f"job_{timestamp}_{job_id[:6]}")
        os.makedirs(job_dir, exist_ok=True)

        config = Configuration()
        config.directory = job_dir
        config.name = "part"
        config.mesh = params["mesh_path"]
        config.printer_extents = np.array(
            [params["printer_x"], params["printer_y"], params["printer_z"]], dtype=float
        )
        config.connector_diameter = float(params["connector_diameter"])
        config.connector_spacing = float(params["connector_spacing"])
        config.connector_tolerance = float(params["connector_tolerance"])
        config.scale_factor = float(params["scale_factor"])
        config.beam_width = int(params["beam_width"])
        config.part_separation = bool(params["part_separation"])
        config.different_origin_th = float(0.1 * np.sqrt(np.sum(config.printer_extents ** 2)))
        Configuration.config = config

        emit("loading", 0.1, "Abrindo malha")
        starter = utils.open_mesh()
        if config.part_separation and starter.body_count > 1:
            starter = utils.separate_starter(starter)

        emit("searching", 0.25, "Buscando árvore BSP ótima")
        tree = beam_search(starter)
        utils.save_tree(tree, "final_tree.json")

        emit("connectors", 0.7, "Posicionando conectores")
        placer = connector.ConnectorPlacer(tree)
        n_conn = 0
        if placer.n_connectors > 0:
            state = placer.simulated_annealing_connector_placement()
            utils.save_tree(tree, "final_tree_with_connectors.json", state)
            n_conn = int(state.sum())
            tree = placer.insert_connectors(tree, state)

        emit("exporting", 0.92, "Exportando peças")
        utils.export_tree_stls(tree)

        part_files = sorted(
            f for f in os.listdir(job_dir) if f.endswith(".stl")
        )

        meta = {
            "job_id": job_id,
            "timestamp": timestamp,
            "source": params.get("source_filename", "—"),
            "printer": [params["printer_x"], params["printer_y"], params["printer_z"]],
            "connector_diameter": params["connector_diameter"],
            "connector_spacing": params["connector_spacing"],
            "connector_tolerance": params["connector_tolerance"],
            "scale_factor": params["scale_factor"],
            "beam_width": params["beam_width"],
            "n_connectors": n_conn,
            "n_parts": len(part_files),
            "parts": part_files,
            "job_dir": os.path.basename(job_dir),
        }
        with open(os.path.join(job_dir, "sparklab_meta.json"), "w") as f:
            json.dump(meta, f, indent=2)

        if part_files:
            zip_path = os.path.join(job_dir, "all_parts.zip")
            with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
                for f in part_files:
                    zf.write(os.path.join(job_dir, f), f)

        job["result"] = meta
        job["status"] = "completed"
        emit("done", 1.0, f"{len(part_files)} peças, {n_conn} conectores")

    except Exception as e:
        import traceback
        job["status"] = "failed"
        job["error"] = f"{type(e).__name__}: {e}"
        job["traceback"] = traceback.format_exc()
        emit("error", 1.0, job["error"])


@app.post("/api/chop")
async def start_chop(
    file: UploadFile = File(...),
    printer_x: float = Form(...),
    printer_y: float = Form(...),
    printer_z: float = Form(...),
    connector_diameter: float = Form(8.0),
    connector_spacing: float = Form(10.0),
    connector_tolerance: float = Form(0.5),
    scale_factor: float = Form(1.0),
    beam_width: int = Form(3),
    part_separation: bool = Form(True),
):
    job_id = uuid.uuid4().hex
    upload_id = uuid.uuid4().hex[:12]
    mesh_path = os.path.join(UPLOAD_ROOT, f"{upload_id}_{file.filename}")
    with open(mesh_path, "wb") as f:
        f.write(await file.read())

    JOBS[job_id] = {
        "id": job_id,
        "status": "running",
        "events": [],
        "result": None,
        "error": None,
        "started_at": datetime.datetime.utcnow().isoformat(),
    }

    params = {
        "mesh_path": mesh_path,
        "source_filename": file.filename,
        "printer_x": printer_x,
        "printer_y": printer_y,
        "printer_z": printer_z,
        "connector_diameter": connector_diameter,
        "connector_spacing": connector_spacing,
        "connector_tolerance": connector_tolerance,
        "scale_factor": scale_factor,
        "beam_width": beam_width,
        "part_separation": part_separation,
    }

    asyncio.get_event_loop().run_in_executor(None, _run_chop, job_id, params)

    return {"job_id": job_id, "status": "running"}


@app.get("/api/chop/{job_id}")
async def get_chop_status(job_id: str):
    if job_id not in JOBS:
        raise HTTPException(404, "Job not found")
    return JOBS[job_id]


@app.get("/api/chop/{job_id}/stream")
async def stream_chop(job_id: str):
    """SSE endpoint streaming progress events."""
    if job_id not in JOBS:
        raise HTTPException(404, "Job not found")

    async def event_gen():
        last_idx = 0
        while True:
            job = JOBS.get(job_id)
            if not job:
                break
            events = job["events"]
            while last_idx < len(events):
                yield {"event": "progress", "data": json.dumps(events[last_idx])}
                last_idx += 1
            if job["status"] in ("completed", "failed"):
                yield {"event": "end", "data": json.dumps({
                    "status": job["status"],
                    "result": job.get("result"),
                    "error": job.get("error"),
                })}
                break
            await asyncio.sleep(0.5)

    return EventSourceResponse(event_gen())


# ═══════════════════════════════════════════════════════════════════
# JOBS / HISTORY
# ═══════════════════════════════════════════════════════════════════

@app.get("/api/jobs")
async def list_jobs():
    rows = []
    for d in sorted(os.listdir(OUTPUT_ROOT), reverse=True):
        full = os.path.join(OUTPUT_ROOT, d)
        if not os.path.isdir(full):
            continue
        info = {"job_dir": d}
        meta_path = os.path.join(full, "sparklab_meta.json")
        config_path = os.path.join(full, "config.yml")
        if os.path.isfile(meta_path):
            with open(meta_path) as f:
                info.update(json.load(f))
        elif os.path.isfile(config_path):
            try:
                with open(config_path) as f:
                    cfg = yaml.safe_load(f) or {}
                info["source"] = os.path.basename(cfg.get("mesh", "?"))
            except Exception:
                pass
        stls = sorted(f for f in os.listdir(full) if f.endswith(".stl"))
        info.setdefault("n_parts", len(stls))
        info.setdefault("parts", stls)
        info["has_zip"] = os.path.isfile(os.path.join(full, "all_parts.zip"))
        rows.append(info)
    return rows


@app.get("/api/jobs/{job_dir}")
async def get_job(job_dir: str):
    full = os.path.join(OUTPUT_ROOT, job_dir)
    if not os.path.isdir(full):
        raise HTTPException(404, "Job not found")
    info = {"job_dir": job_dir}
    meta_path = os.path.join(full, "sparklab_meta.json")
    if os.path.isfile(meta_path):
        with open(meta_path) as f:
            info.update(json.load(f))
    stls = sorted(f for f in os.listdir(full) if f.endswith(".stl"))
    info.setdefault("parts", stls)
    info["has_zip"] = os.path.isfile(os.path.join(full, "all_parts.zip"))
    return info


@app.get("/api/jobs/{job_dir}/files/{filename}")
async def serve_job_file(job_dir: str, filename: str):
    path = os.path.join(OUTPUT_ROOT, job_dir, filename)
    if not os.path.isfile(path):
        raise HTTPException(404, "File not found")
    media = "application/zip" if filename.endswith(".zip") else "model/stl"
    return FileResponse(path, media_type=media, filename=filename)


# ═══════════════════════════════════════════════════════════════════
# AI CHAT
# ═══════════════════════════════════════════════════════════════════

GEMINI_SYSTEM = """Você é o assistente do SparkLab, ferramenta que corta modelos 3D em peças
imprimíveis (paper Matusik Chopper).

Você ajuda o usuário a:
- Escolher os melhores parâmetros pro objetivo dele
- Entender o que cada parâmetro faz
- Recomendar configurações com base no modelo
- Sugerir orientação de impressão e estratégia de montagem

Parâmetros:
- printer_x/y/z: volume da impressora (mm)
- connector_diameter: pinos de encaixe (mm). Maior = robusto, menos detalhes
- connector_spacing: distância mínima entre conectores (mm)
- connector_tolerance: folga (mm). 0.3-0.5 apertado, 0.8-1.0 folgado
- scale_factor: multiplicador de tamanho
- beam_width: 1-10. Maior = qualidade, mais lento
- part_separation: separa corpos antes do corte

Quando pedirem ajuste, USE a ferramenta `update_params`.
Seja conciso e técnico. Português BR."""


@app.post("/api/ai/chat")
async def ai_chat(req: ChatRequest):
    if not GEMINI_AVAILABLE:
        return ChatResponse(
            text="⚠️ **Gemini API não configurada.** Defina `GEMINI_API_KEY` "
                 "antes de iniciar o backend. Pegue a chave em "
                 "https://aistudio.google.com/apikey",
            updated_params=None,
        )

    update_params_tool = gtypes.FunctionDeclaration(
        name="update_params",
        description="Atualiza parâmetros de corte do SparkLab",
        parameters={
            "type": "OBJECT",
            "properties": {
                "printer_x": {"type": "NUMBER"},
                "printer_y": {"type": "NUMBER"},
                "printer_z": {"type": "NUMBER"},
                "connector_diameter": {"type": "NUMBER"},
                "connector_spacing": {"type": "NUMBER"},
                "connector_tolerance": {"type": "NUMBER"},
                "scale_factor": {"type": "NUMBER"},
                "beam_width": {"type": "INTEGER"},
            },
        },
    )

    p = req.params
    ctx = (f"\n\nESTADO ATUAL:\n"
           f"- impressora: {p.get('printer_x')}×{p.get('printer_y')}×{p.get('printer_z')} mm\n"
           f"- connector_diameter: {p.get('connector_diameter')} mm\n"
           f"- connector_spacing: {p.get('connector_spacing')} mm\n"
           f"- connector_tolerance: {p.get('connector_tolerance')} mm\n"
           f"- scale_factor: {p.get('scale_factor')}\n"
           f"- beam_width: {p.get('beam_width')}\n")
    if req.mesh_stats:
        ctx += f"\nMODELO: {json.dumps(req.mesh_stats, ensure_ascii=False)}\n"

    contents = []
    for m in req.history:
        role = "user" if m.role == "user" else "model"
        contents.append(gtypes.Content(role=role, parts=[gtypes.Part(text=m.content)]))
    contents.append(gtypes.Content(role="user", parts=[gtypes.Part(text=req.message + ctx)]))

    try:
        resp = gemini_client.models.generate_content(
            model=GEMINI_MODEL,
            contents=contents,
            config=gtypes.GenerateContentConfig(
                system_instruction=GEMINI_SYSTEM,
                tools=[gtypes.Tool(function_declarations=[update_params_tool])],
                temperature=0.7,
            ),
        )
    except Exception as e:
        raise HTTPException(500, f"Gemini error: {type(e).__name__}: {e}")

    text_parts = []
    updated_params = None
    for cand in resp.candidates or []:
        for part in cand.content.parts or []:
            if hasattr(part, "function_call") and part.function_call:
                updated_params = dict(part.function_call.args)
            if hasattr(part, "text") and part.text:
                text_parts.append(part.text)

    return ChatResponse(
        text="\n\n".join(text_parts) if text_parts else "(sem resposta)",
        updated_params=updated_params,
    )


@app.get("/")
async def root():
    return {"name": "SparkLab API", "version": "1.0.0", "docs": "/docs"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("api.main:app", host="0.0.0.0", port=8000, reload=True)
