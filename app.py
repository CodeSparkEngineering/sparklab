"""
SparkLab — modern web UI for chopping 3D models (powered by pychop3d + Gemini AI).
"""
import os
import sys
import json
import datetime
import zipfile
import traceback
import warnings

import gradio as gr
import numpy as np
import trimesh
import yaml

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)

from pychop3d.configuration import Configuration
from pychop3d.search import beam_search
from pychop3d import connector, utils

warnings.filterwarnings("ignore")

OUTPUT_ROOT = os.path.join(ROOT, "output")
EXAMPLES_DIR = os.path.join(ROOT, "examples")
os.makedirs(OUTPUT_ROOT, exist_ok=True)

# ─────────────────────────── Gemini AI ───────────────────────────
GEMINI_KEY = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
GEMINI_AVAILABLE = bool(GEMINI_KEY)
GEMINI_MODEL = "gemini-2.5-flash"

if GEMINI_AVAILABLE:
    try:
        from google import genai
        from google.genai import types as gtypes
        gemini_client = genai.Client(api_key=GEMINI_KEY)
    except Exception as e:
        GEMINI_AVAILABLE = False
        print(f"[SparkLab] Gemini unavailable: {e}")

PRINTER_PRESETS = {
    "Bambu Lab P1S / X1C  (256³)": (256.0, 256.0, 256.0),
    "Bambu Lab A1  (256³)": (256.0, 256.0, 256.0),
    "Bambu Lab A1 mini  (180³)": (180.0, 180.0, 180.0),
    "Prusa MK4  (250 × 210 × 220)": (250.0, 210.0, 220.0),
    "Ender 3  (220 × 220 × 250)": (220.0, 220.0, 250.0),
    "Voron 2.4 350  (350³)": (350.0, 350.0, 350.0),
    "Personalizado": (200.0, 200.0, 200.0),
}

EXAMPLE_FILES = [
    os.path.join(EXAMPLES_DIR, f) for f in
    ["Bunny-LowPoly.stl", "shoe rack v13.stl", "wing.stl", "picture_frame_back.stl"]
]
EXAMPLE_FILES = [f for f in EXAMPLE_FILES if os.path.isfile(f)]


# ═══════════════════════════════════════════════════════════════════
# HELPERS
# ═══════════════════════════════════════════════════════════════════

def get_mesh_stats(stl_path):
    """Extract mesh statistics for the dashboard panel."""
    if not stl_path or not os.path.isfile(stl_path):
        return None
    try:
        m = trimesh.load(stl_path)
        if isinstance(m, trimesh.Scene):
            m = m.dump(concatenate=True)
        ext = m.bounds[1] - m.bounds[0]
        return {
            "vertices": len(m.vertices),
            "faces": len(m.faces),
            "x": float(ext[0]), "y": float(ext[1]), "z": float(ext[2]),
            "volume_cm3": float(m.volume) / 1000 if m.is_volume else None,
            "area_cm2": float(m.area) / 100,
            "watertight": bool(m.is_watertight),
            "body_count": int(m.body_count) if hasattr(m, 'body_count') else 1,
            "filename": os.path.basename(stl_path),
        }
    except Exception as e:
        return {"error": str(e)}


def format_stats_html(stats, printer_x, printer_y, printer_z, scale_factor=1.0):
    """Render mesh stats as a styled HTML card with fit-indicator badge."""
    if stats is None:
        return """<div class="empty-state">📦 Faça upload de um STL pra ver as estatísticas</div>"""
    if "error" in stats:
        return f"""<div class="error-state">❌ Erro ao ler malha: {stats["error"]}</div>"""

    sx = stats["x"] * scale_factor
    sy = stats["y"] * scale_factor
    sz = stats["z"] * scale_factor
    fits = sx <= printer_x and sy <= printer_y and sz <= printer_z
    badge = (
        '<span class="badge badge-ok">✓ CABE NA IMPRESSORA</span>' if fits
        else '<span class="badge badge-warn">⚠ PRECISA SER CORTADO</span>'
    )
    vol = f"{stats['volume_cm3']:.1f} cm³" if stats["volume_cm3"] else "—"
    wt = '<span class="pill pill-ok">✓</span>' if stats["watertight"] else '<span class="pill pill-warn">!</span>'

    return f"""
    <div class="stats-card">
        <div class="stats-header">
            <div class="stats-filename">📐 {stats['filename']}</div>
            {badge}
        </div>
        <div class="stats-grid">
            <div class="stat"><div class="stat-label">Dimensões</div>
                <div class="stat-value">{sx:.1f} × {sy:.1f} × {sz:.1f} <span class="unit">mm</span></div></div>
            <div class="stat"><div class="stat-label">Vértices</div>
                <div class="stat-value">{stats['vertices']:,}</div></div>
            <div class="stat"><div class="stat-label">Faces</div>
                <div class="stat-value">{stats['faces']:,}</div></div>
            <div class="stat"><div class="stat-label">Volume</div>
                <div class="stat-value">{vol}</div></div>
            <div class="stat"><div class="stat-label">Área</div>
                <div class="stat-value">{stats['area_cm2']:.1f} <span class="unit">cm²</span></div></div>
            <div class="stat"><div class="stat-label">Watertight</div>
                <div class="stat-value">{wt}</div></div>
            <div class="stat"><div class="stat-label">Corpos</div>
                <div class="stat-value">{stats['body_count']}</div></div>
            <div class="stat"><div class="stat-label">Impressora</div>
                <div class="stat-value">{printer_x:.0f} × {printer_y:.0f} × {printer_z:.0f}</div></div>
        </div>
    </div>
    """


def update_stats_panel(stl_path, px, py, pz, scale):
    return format_stats_html(get_mesh_stats(stl_path), px, py, pz, scale)


def apply_preset(preset_name):
    return PRINTER_PRESETS[preset_name]


# ═══════════════════════════════════════════════════════════════════
# CHOPPING PIPELINE
# ═══════════════════════════════════════════════════════════════════

def chop_mesh(stl_file, printer_x, printer_y, printer_z,
              connector_diameter, connector_spacing, connector_tolerance,
              scale_factor, beam_width, part_separation, progress=gr.Progress()):
    if not stl_file:
        return (None, None,
                "### ⚠️ Faça upload de um STL primeiro",
                gr.update(choices=[], value=None),
                gr.update(visible=False))

    try:
        progress(0.0, desc="🔧 Preparando…")
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        job_dir = os.path.join(OUTPUT_ROOT, f"webui_{timestamp}")
        os.makedirs(job_dir, exist_ok=True)

        config = Configuration()
        config.directory = job_dir
        config.name = "part"
        config.mesh = stl_file
        config.printer_extents = np.array([printer_x, printer_y, printer_z], dtype=float)
        config.connector_diameter = float(connector_diameter)
        config.connector_spacing = float(connector_spacing)
        config.connector_tolerance = float(connector_tolerance)
        config.scale_factor = float(scale_factor)
        config.beam_width = int(beam_width)
        config.part_separation = bool(part_separation)
        config.different_origin_th = float(0.1 * np.sqrt(np.sum(config.printer_extents ** 2)))
        Configuration.config = config

        progress(0.1, desc="📂 Abrindo malha…")
        starter = utils.open_mesh()
        if config.part_separation and starter.body_count > 1:
            starter = utils.separate_starter(starter)

        progress(0.25, desc="🔍 Buscando árvore BSP ótima…")
        tree = beam_search(starter)
        utils.save_tree(tree, "final_tree.json")

        progress(0.7, desc="🔗 Posicionando conectores…")
        connector_placer = connector.ConnectorPlacer(tree)
        n_conn = 0
        if connector_placer.n_connectors > 0:
            state = connector_placer.simulated_annealing_connector_placement()
            utils.save_tree(tree, "final_tree_with_connectors.json", state)
            n_conn = int(state.sum())
            tree = connector_placer.insert_connectors(tree, state)

        progress(0.92, desc="💾 Exportando peças…")
        utils.export_tree_stls(tree)

        # Save config snapshot for history
        with open(os.path.join(job_dir, "sparklab_meta.json"), "w") as f:
            json.dump({
                "timestamp": timestamp,
                "source": os.path.basename(stl_file),
                "printer": [printer_x, printer_y, printer_z],
                "connector_diameter": connector_diameter,
                "connector_spacing": connector_spacing,
                "connector_tolerance": connector_tolerance,
                "scale_factor": scale_factor,
                "beam_width": beam_width,
                "n_connectors": n_conn,
            }, f, indent=2)

        part_files = sorted([
            os.path.join(job_dir, f) for f in os.listdir(job_dir)
            if f.endswith(".stl")
        ])
        if not part_files:
            return (None, None,
                    "### ⚠️ Nenhuma peça gerada\nO modelo já cabe na impressora. "
                    "Aumente o **fator de escala** ou diminua o **volume da impressora** pra forçar o corte.",
                    gr.update(choices=[], value=None),
                    gr.update(visible=False))

        zip_path = os.path.join(job_dir, "all_parts.zip")
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
            for f in part_files:
                zf.write(f, os.path.basename(f))

        progress(1.0, desc="✅ Pronto!")
        total_kb = sum(os.path.getsize(f) for f in part_files) / 1024
        msg = (
            f"### ✅ Sucesso\n\n"
            f"| | |\n|---|---|\n"
            f"| 🧩 Peças | **{len(part_files)}** |\n"
            f"| 🔗 Conectores | **{n_conn}** |\n"
            f"| 💾 Tamanho total | **{total_kb:.1f} KB** |\n"
            f"| 📁 Pasta | `{os.path.basename(job_dir)}` |\n"
        )
        choices = [(os.path.basename(f), f) for f in part_files]
        return (part_files[0], zip_path, msg,
                gr.update(choices=choices, value=part_files[0]),
                gr.update(visible=True))

    except Exception as e:
        return (None, None,
                f"### ❌ Erro\n**{type(e).__name__}:** {e}\n\n```\n{traceback.format_exc()}\n```",
                gr.update(choices=[], value=None),
                gr.update(visible=False))


# ═══════════════════════════════════════════════════════════════════
# GEMINI AI ASSISTANT
# ═══════════════════════════════════════════════════════════════════

GEMINI_SYSTEM = """Você é o assistente do SparkLab, uma ferramenta que corta modelos 3D em peças
imprimíveis usando o algoritmo pychop3d (paper Matusik Chopper).

Você ajuda o usuário a:
- Escolher os melhores parâmetros de corte para o objetivo dele
- Entender o que cada parâmetro faz
- Recomendar configurações com base no modelo (frágil/robusto, rápido/qualidade)
- Sugerir orientação de impressão e estratégia de montagem após o corte

Parâmetros disponíveis:
- printer_x/y/z: volume da impressora em mm
- connector_diameter: diâmetro dos pinos de encaixe (mm). Maior = mais resistente, menos detalhes finos
- connector_spacing: distância mínima entre conectores (mm)
- connector_tolerance: folga do encaixe (mm). 0.3-0.5 = apertado, 0.8-1.0 = folgado
- scale_factor: multiplicador de tamanho do modelo
- beam_width: 1-10. Maior = qualidade do corte melhor mas mais lento
- part_separation: separa corpos antes de cortar

Quando o usuário pedir pra ajustar parâmetros, USE A FERRAMENTA `update_params` para aplicá-los.
Seja conciso, técnico e prático. Responda em português brasileiro."""


def gemini_chat(message, history, px, py, pz, cd, cs, ct, sf, bw, mesh_stats_json):
    """Chat with Gemini, supports function calling to update sliders."""
    if not GEMINI_AVAILABLE:
        history = history or []
        history.append({"role": "user", "content": message})
        history.append({"role": "assistant",
                        "content": "⚠️ **Gemini API não configurada.** Defina `GEMINI_API_KEY` no ambiente:\n\n"
                                   "```bash\nexport GEMINI_API_KEY='sua-chave-aqui'\n```\n\n"
                                   "Pegue sua chave em https://aistudio.google.com/apikey"})
        return history, "", px, py, pz, cd, cs, ct, sf, bw

    history = history or []
    history.append({"role": "user", "content": message})

    update_params_tool = gtypes.FunctionDeclaration(
        name="update_params",
        description="Atualiza um ou mais parâmetros de corte do SparkLab",
        parameters={
            "type": "OBJECT",
            "properties": {
                "printer_x": {"type": "NUMBER", "description": "Volume X da impressora em mm"},
                "printer_y": {"type": "NUMBER", "description": "Volume Y em mm"},
                "printer_z": {"type": "NUMBER", "description": "Volume Z em mm"},
                "connector_diameter": {"type": "NUMBER", "description": "2-20 mm"},
                "connector_spacing": {"type": "NUMBER", "description": "5-30 mm"},
                "connector_tolerance": {"type": "NUMBER", "description": "0.1-2.0 mm"},
                "scale_factor": {"type": "NUMBER", "description": "0.1-5.0"},
                "beam_width": {"type": "INTEGER", "description": "1-10"},
            },
        },
    )

    context = (f"\n\nESTADO ATUAL DOS PARÂMETROS:\n"
               f"- printer: {px}×{py}×{pz} mm\n"
               f"- connector_diameter: {cd} mm\n"
               f"- connector_spacing: {cs} mm\n"
               f"- connector_tolerance: {ct} mm\n"
               f"- scale_factor: {sf}\n"
               f"- beam_width: {bw}\n")
    if mesh_stats_json:
        context += f"\nMODELO ATUAL: {mesh_stats_json}\n"

    contents = []
    for m in history[:-1]:
        role = "user" if m["role"] == "user" else "model"
        contents.append(gtypes.Content(role=role, parts=[gtypes.Part(text=m["content"])]))
    contents.append(gtypes.Content(role="user", parts=[gtypes.Part(text=message + context)]))

    try:
        response = gemini_client.models.generate_content(
            model=GEMINI_MODEL,
            contents=contents,
            config=gtypes.GenerateContentConfig(
                system_instruction=GEMINI_SYSTEM,
                tools=[gtypes.Tool(function_declarations=[update_params_tool])],
                temperature=0.7,
            ),
        )

        text_parts = []
        for cand in response.candidates or []:
            for part in cand.content.parts or []:
                if hasattr(part, "function_call") and part.function_call:
                    args = dict(part.function_call.args)
                    px = args.get("printer_x", px)
                    py = args.get("printer_y", py)
                    pz = args.get("printer_z", pz)
                    cd = args.get("connector_diameter", cd)
                    cs = args.get("connector_spacing", cs)
                    ct = args.get("connector_tolerance", ct)
                    sf = args.get("scale_factor", sf)
                    bw = int(args.get("beam_width", bw))
                    changed = ", ".join(f"`{k}`→**{v}**" for k, v in args.items())
                    text_parts.append(f"🔧 *Ajustei: {changed}*")
                if hasattr(part, "text") and part.text:
                    text_parts.append(part.text)

        reply = "\n\n".join(text_parts) if text_parts else "(sem resposta)"
        history.append({"role": "assistant", "content": reply})
        return history, "", px, py, pz, cd, cs, ct, sf, bw

    except Exception as e:
        history.append({"role": "assistant",
                        "content": f"❌ Erro na API: `{type(e).__name__}: {e}`"})
        return history, "", px, py, pz, cd, cs, ct, sf, bw


# ═══════════════════════════════════════════════════════════════════
# HISTORY
# ═══════════════════════════════════════════════════════════════════

def list_history():
    rows = []
    for d in sorted(os.listdir(OUTPUT_ROOT), reverse=True):
        full = os.path.join(OUTPUT_ROOT, d)
        if not os.path.isdir(full):
            continue
        meta_path = os.path.join(full, "sparklab_meta.json")
        config_path = os.path.join(full, "config.yml")
        info = {"job": d}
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
        stls = [f for f in os.listdir(full) if f.endswith(".stl")]
        info["n_parts"] = len(stls)
        info["zip"] = os.path.join(full, "all_parts.zip") if os.path.isfile(os.path.join(full, "all_parts.zip")) else None
        rows.append(info)
    return rows


def render_history_html():
    jobs = list_history()
    if not jobs:
        return """<div class="empty-state">📭 Nenhum job ainda. Vá pra aba <b>Cortar</b> pra começar.</div>"""
    cards = []
    for j in jobs:
        src = j.get("source", "—")
        n = j.get("n_parts", 0)
        nc = j.get("n_connectors", "—")
        cards.append(f"""
        <div class="hist-card">
            <div class="hist-header">
                <div class="hist-job">📁 {j['job']}</div>
                <div class="hist-count">{n} peças</div>
            </div>
            <div class="hist-meta">
                <span>📐 {src}</span>
                <span>🔗 {nc} conectores</span>
            </div>
        </div>
        """)
    return '<div class="hist-grid">' + "\n".join(cards) + "</div>"


# ═══════════════════════════════════════════════════════════════════
# CSS
# ═══════════════════════════════════════════════════════════════════

CSS = """
.gradio-container { max-width: 1400px !important; margin: 0 auto !important; }

#hero {
    background: linear-gradient(120deg, #6366f1 0%, #8b5cf6 50%, #ec4899 100%);
    color: white; padding: 1.75rem 2rem; border-radius: 18px;
    margin-bottom: 1rem; box-shadow: 0 8px 32px rgba(99, 102, 241, 0.25);
    position: relative; overflow: hidden;
}
#hero::before {
    content: ""; position: absolute; top: -50%; right: -10%;
    width: 400px; height: 400px;
    background: radial-gradient(circle, rgba(255,255,255,0.15), transparent 70%);
    pointer-events: none;
}
#hero h1 {
    font-size: 2rem !important; font-weight: 800 !important;
    margin: 0 !important; letter-spacing: -0.02em; position: relative;
}
#hero .subtitle { opacity: 0.95; margin-top: 0.35rem; font-size: 0.95rem; position: relative; }
#hero .badges { margin-top: 0.85rem; display: flex; gap: 0.5rem; flex-wrap: wrap; position: relative; }
#hero .badge {
    background: rgba(255,255,255,0.18); padding: 0.25rem 0.7rem;
    border-radius: 999px; font-size: 0.8rem; font-weight: 500;
    border: 1px solid rgba(255,255,255,0.25);
}
#hero .ai-status {
    position: absolute; top: 1rem; right: 1rem;
    padding: 0.35rem 0.7rem; border-radius: 999px;
    font-size: 0.75rem; font-weight: 600;
    background: rgba(255,255,255,0.2); border: 1px solid rgba(255,255,255,0.3);
}
#hero .ai-on { background: rgba(34, 197, 94, 0.3); border-color: rgba(34, 197, 94, 0.5); }
#hero .ai-off { background: rgba(239, 68, 68, 0.3); border-color: rgba(239, 68, 68, 0.5); }

#chop-btn {
    background: linear-gradient(120deg, #6366f1, #8b5cf6) !important;
    border: none !important; color: white !important;
    font-weight: 700 !important; font-size: 1rem !important;
    padding: 0.85rem !important; border-radius: 12px !important;
    box-shadow: 0 4px 16px rgba(99,102,241,0.35) !important;
    transition: transform .15s ease, box-shadow .15s ease !important;
}
#chop-btn:hover {
    transform: translateY(-1px) !important;
    box-shadow: 0 6px 24px rgba(99,102,241,0.5) !important;
}

.section-label {
    font-size: 0.78rem !important; font-weight: 700 !important;
    text-transform: uppercase; letter-spacing: 0.08em;
    color: #6366f1 !important; margin: 0.5rem 0 0.4rem 0 !important;
}
.dark .section-label { color: #a78bfa !important; }

.stats-card {
    background: linear-gradient(135deg, #f5f3ff, #faf5ff);
    border: 1px solid #e9d5ff; border-radius: 14px;
    padding: 1rem 1.2rem; margin: 0.5rem 0;
}
.dark .stats-card {
    background: linear-gradient(135deg, #1e1b4b30, #4c1d9530);
    border-color: #6d28d950;
}
.stats-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 0.8rem; }
.stats-filename { font-weight: 700; font-size: 0.95rem; color: #4c1d95; }
.dark .stats-filename { color: #c4b5fd; }
.stats-grid {
    display: grid; grid-template-columns: repeat(4, 1fr);
    gap: 0.65rem;
}
@media (max-width: 768px) { .stats-grid { grid-template-columns: repeat(2, 1fr); } }
.stat {
    background: white; padding: 0.5rem 0.7rem; border-radius: 10px;
    border: 1px solid #e9d5ff;
}
.dark .stat { background: #1e1b4b40; border-color: #6d28d950; }
.stat-label {
    font-size: 0.7rem; font-weight: 600; color: #6b7280;
    text-transform: uppercase; letter-spacing: 0.05em; margin-bottom: 0.15rem;
}
.dark .stat-label { color: #9ca3af; }
.stat-value { font-size: 0.95rem; font-weight: 700; color: #1f2937; }
.dark .stat-value { color: #e5e7eb; }
.stat-value .unit { font-size: 0.75rem; color: #6b7280; font-weight: 500; }

.badge {
    padding: 0.3rem 0.7rem; border-radius: 999px;
    font-size: 0.75rem; font-weight: 700; letter-spacing: 0.03em;
}
.badge-ok { background: #d1fae5; color: #065f46; border: 1px solid #6ee7b7; }
.badge-warn { background: #fed7aa; color: #9a3412; border: 1px solid #fdba74; }
.dark .badge-ok { background: #064e3b50; color: #6ee7b7; border-color: #047857; }
.dark .badge-warn { background: #7c2d1250; color: #fdba74; border-color: #c2410c; }

.pill { display: inline-block; padding: 0.1rem 0.5rem; border-radius: 999px; font-weight: 700; }
.pill-ok { background: #d1fae5; color: #065f46; }
.pill-warn { background: #fed7aa; color: #9a3412; }

.empty-state {
    text-align: center; padding: 2rem; color: #9ca3af;
    background: #f9fafb; border: 2px dashed #e5e7eb; border-radius: 14px;
}
.dark .empty-state { background: #1f293750; border-color: #374151; color: #6b7280; }

.error-state { padding: 1rem; background: #fef2f2; color: #991b1b; border-radius: 10px; border: 1px solid #fca5a5; }

.hist-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 0.8rem; }
.hist-card {
    background: white; border: 1px solid #e5e7eb; border-radius: 12px;
    padding: 1rem; transition: transform .15s, box-shadow .15s;
}
.hist-card:hover { transform: translateY(-2px); box-shadow: 0 8px 24px rgba(0,0,0,0.08); }
.dark .hist-card { background: #1e293b; border-color: #334155; }
.hist-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 0.5rem; }
.hist-job { font-weight: 700; font-size: 0.9rem; color: #4c1d95; word-break: break-all; }
.dark .hist-job { color: #c4b5fd; }
.hist-count {
    background: linear-gradient(120deg, #6366f1, #8b5cf6);
    color: white; padding: 0.15rem 0.6rem; border-radius: 999px;
    font-size: 0.75rem; font-weight: 700;
}
.hist-meta { display: flex; gap: 0.8rem; font-size: 0.8rem; color: #6b7280; flex-wrap: wrap; }
.dark .hist-meta { color: #94a3b8; }

footer { display: none !important; }
"""


# ═══════════════════════════════════════════════════════════════════
# UI
# ═══════════════════════════════════════════════════════════════════

theme = gr.themes.Soft(
    primary_hue="violet", secondary_hue="indigo", neutral_hue="slate",
    radius_size="lg", spacing_size="md",
    font=[gr.themes.GoogleFont("Inter"), "system-ui", "sans-serif"],
)

ai_status_html = (
    '<span class="ai-status ai-on">🤖 IA ON</span>' if GEMINI_AVAILABLE
    else '<span class="ai-status ai-off">🤖 IA OFF</span>'
)

with gr.Blocks(theme=theme, css=CSS, title="SparkLab") as demo:
    mesh_stats_state = gr.State("")

    gr.HTML(f"""
        <div id="hero">
            {ai_status_html}
            <h1>✨ SparkLab</h1>
            <div class="subtitle">Particione modelos 3D em peças imprimíveis · com IA Gemini integrada</div>
            <div class="badges">
                <span class="badge">⚡ Beam search</span>
                <span class="badge">🔗 Auto-conectores</span>
                <span class="badge">🧠 {GEMINI_MODEL if GEMINI_AVAILABLE else 'IA desabilitada'}</span>
                <span class="badge">🖨️ Bambu Lab pronta</span>
            </div>
        </div>
    """)

    with gr.Tabs() as tabs:
        # ════════════════════════ TAB 1: CORTAR ════════════════════════
        with gr.Tab("🪓 Cortar", id="cortar"):
            with gr.Row(equal_height=False):
                with gr.Column(scale=5):
                    gr.Markdown("ENTRADA", elem_classes="section-label")
                    stl_input = gr.File(label="Arquivo STL", file_types=[".stl"],
                                        type="filepath", height=110)
                    input_preview = gr.Model3D(label="Pré-visualização", height=300,
                                               clear_color=[0.97, 0.97, 0.99, 1.0])
                    if EXAMPLE_FILES:
                        gr.Examples(examples=[[f] for f in EXAMPLE_FILES],
                                    inputs=stl_input, label="📚 Exemplos prontos",
                                    examples_per_page=4)

                    gr.Markdown("IMPRESSORA", elem_classes="section-label")
                    preset = gr.Dropdown(choices=list(PRINTER_PRESETS.keys()),
                                         value="Bambu Lab P1S / X1C  (256³)",
                                         label="Preset", interactive=True)
                    with gr.Row():
                        pr_x = gr.Number(value=256.0, label="X (mm)", precision=1, interactive=True)
                        pr_y = gr.Number(value=256.0, label="Y (mm)", precision=1, interactive=True)
                        pr_z = gr.Number(value=256.0, label="Z (mm)", precision=1, interactive=True)

                    gr.Markdown("CONECTORES", elem_classes="section-label")
                    conn_diameter = gr.Slider(2, 20, value=8, step=0.5,
                                              label="Diâmetro (mm)", interactive=True)
                    conn_spacing = gr.Slider(5, 30, value=10, step=0.5,
                                             label="Espaçamento mínimo (mm)", interactive=True)
                    conn_tolerance = gr.Slider(0.1, 2.0, value=0.5, step=0.1,
                                               label="Tolerância do encaixe (mm)", interactive=True)

                    with gr.Accordion("⚙️ Parâmetros avançados", open=False):
                        scale = gr.Slider(0.1, 5.0, value=1.0, step=0.1,
                                          label="Fator de escala", interactive=True)
                        beam = gr.Slider(1, 10, value=3, step=1,
                                         label="Beam width  (qualidade × tempo)", interactive=True)
                        part_sep = gr.Checkbox(value=True,
                                               label="Separação de partes (experimental)",
                                               interactive=True)

                    chop_btn = gr.Button("🪓  Cortar modelo", elem_id="chop-btn", size="lg")

                with gr.Column(scale=5):
                    gr.Markdown("ANÁLISE DA MALHA", elem_classes="section-label")
                    stats_panel = gr.HTML(format_stats_html(None, 256, 256, 256))

                    gr.Markdown("RESULTADO", elem_classes="section-label")
                    status = gr.Markdown(
                        "Faça upload de um STL e clique em **Cortar modelo**.\n\n"
                        "💡 Dica: se o modelo já couber, aumente **fator de escala** "
                        "ou converse com a **IA** na próxima aba pra ela ajustar."
                    )
                    with gr.Group(visible=False) as output_group:
                        part_picker = gr.Dropdown(label="🧩 Selecione uma peça",
                                                  choices=[], interactive=True)
                        output_preview = gr.Model3D(label="Visualização da peça",
                                                    height=380,
                                                    clear_color=[0.97, 0.97, 0.99, 1.0])
                        zip_download = gr.File(label="📦 Baixar todas as peças (ZIP)",
                                               interactive=False)

            # Wiring (tab 1)
            stl_input.change(fn=lambda f: f, inputs=stl_input, outputs=input_preview)
            for comp in [stl_input, pr_x, pr_y, pr_z, scale]:
                comp.change(fn=update_stats_panel,
                            inputs=[stl_input, pr_x, pr_y, pr_z, scale],
                            outputs=stats_panel)
            preset.change(fn=apply_preset, inputs=preset, outputs=[pr_x, pr_y, pr_z])
            part_picker.change(fn=lambda p: p, inputs=part_picker, outputs=output_preview)
            chop_btn.click(
                fn=chop_mesh,
                inputs=[stl_input, pr_x, pr_y, pr_z, conn_diameter, conn_spacing,
                        conn_tolerance, scale, beam, part_sep],
                outputs=[output_preview, zip_download, status, part_picker, output_group],
            )

        # ════════════════════════ TAB 2: IA ASSISTANT ════════════════════════
        with gr.Tab("💬 IA Assistant", id="ai"):
            with gr.Row():
                with gr.Column(scale=7):
                    gr.Markdown(
                        "### 🧠 Assistente Gemini\n"
                        "Pergunte sobre parâmetros, peça ajustes ou tire dúvidas. A IA pode "
                        "**ajustar os sliders automaticamente** via function calling.\n"
                        + ("" if GEMINI_AVAILABLE else
                           "\n⚠️ **API key não configurada.** Defina `GEMINI_API_KEY` no shell "
                           "antes de iniciar o app. Pegue a key em [aistudio.google.com/apikey](https://aistudio.google.com/apikey).")
                    )
                    chatbot = gr.Chatbot(
                        height=480,
                        avatar_images=(None, "https://www.gstatic.com/lamda/images/gemini_sparkle_v002_d4735304ff6292a690345.svg"),
                        buttons=["copy"],
                        layout="bubble",
                    )
                    chat_input = gr.Textbox(
                        placeholder="Ex: 'Quero esta peça bem resistente, ajuste pra mim'",
                        show_label=False, lines=2,
                    )
                    with gr.Row():
                        chat_send = gr.Button("Enviar", variant="primary", scale=4)
                        chat_clear = gr.Button("🗑️ Limpar", scale=1)

                with gr.Column(scale=3):
                    gr.Markdown("### 💡 Sugestões")
                    examples_md = """
- *"Esta peça precisa ser bem resistente, o que mexer?"*
- *"Configure pra qualidade máxima"*
- *"Reduza o tempo de processamento ao máximo"*
- *"Tenho uma Bambu A1 mini, ajuste o volume"*
- *"O encaixe vai ficar muito apertado?"*
- *"Quero forçar pelo menos 4 peças"*
"""
                    gr.Markdown(examples_md)
                    gr.Markdown("### ⚙️ Sliders sincronizados")
                    gr.Markdown(
                        "Os sliders na aba **Cortar** são atualizados em tempo real "
                        "quando a IA chama a ferramenta `update_params`."
                    )

            chat_send.click(
                fn=gemini_chat,
                inputs=[chat_input, chatbot, pr_x, pr_y, pr_z,
                        conn_diameter, conn_spacing, conn_tolerance,
                        scale, beam, mesh_stats_state],
                outputs=[chatbot, chat_input,
                         pr_x, pr_y, pr_z, conn_diameter, conn_spacing,
                         conn_tolerance, scale, beam],
            )
            chat_input.submit(
                fn=gemini_chat,
                inputs=[chat_input, chatbot, pr_x, pr_y, pr_z,
                        conn_diameter, conn_spacing, conn_tolerance,
                        scale, beam, mesh_stats_state],
                outputs=[chatbot, chat_input,
                         pr_x, pr_y, pr_z, conn_diameter, conn_spacing,
                         conn_tolerance, scale, beam],
            )
            chat_clear.click(fn=lambda: [], outputs=chatbot)

        # ════════════════════════ TAB 3: HISTÓRICO ════════════════════════
        with gr.Tab("📜 Histórico", id="hist"):
            gr.Markdown("### 📜 Jobs anteriores")
            hist_refresh = gr.Button("🔄 Atualizar", size="sm")
            hist_html = gr.HTML(render_history_html())
            hist_refresh.click(fn=render_history_html, outputs=hist_html)

        # ════════════════════════ TAB 4: SOBRE ════════════════════════
        with gr.Tab("ℹ️ Sobre", id="about"):
            gr.Markdown("""
### ✨ SparkLab

Web UI moderna pra **pychop3d** — algoritmo que particiona modelos 3D grandes em peças
que cabem na sua impressora, incluindo encaixes automáticos.

#### 🧠 Algoritmo
Baseado no paper [**Chopper: Partitioning Models into 3D-Printable Parts**](Matusik_Chopper.pdf)
de Luo et al. (Matusik Lab, MIT). Usa **beam search** sobre planos de corte e
**simulated annealing** pra posicionamento ótimo dos conectores.

#### 📊 Parâmetros principais

| Parâmetro | Impacto |
|---|---|
| **beam_width** | Quantas árvores BSP candidatas avaliar a cada passo. Maior = melhor resultado, mais lento |
| **connector_diameter** | Diâmetro dos pinos cúbicos de encaixe (mm) |
| **connector_spacing** | Distância mínima entre conectores adjacentes |
| **connector_tolerance** | Folga extra no slot pra encaixe deslizar (0.3-0.5 = apertado) |
| **scale_factor** | Multiplicador no modelo antes do corte |
| **part_separation** | Pré-separa corpos desconectados antes do corte |

#### 🤖 IA Gemini
SparkLab usa a **Gemini API** (modelo `gemini-2.5-flash`) com **function calling** —
a IA tem uma ferramenta que ajusta os sliders programaticamente quando você descreve
seu objetivo em linguagem natural.

#### 🛠️ Stack
- **Backend:** Python 3.13 + pychop3d + trimesh + manifold3d
- **UI:** Gradio 6 + tema Soft (Inter) + CSS custom
- **IA:** google-genai SDK + Gemini 2.5 Flash

#### 📁 Estrutura
- `app.py` — esta interface
- `pychop3d/` — biblioteca de corte
- `examples/` — STLs de exemplo
- `output/` — jobs gerados
""")

    gr.HTML("""
        <div style="text-align:center; margin-top:1.5rem; padding:0.75rem;
                    opacity:0.55; font-size:0.8rem;">
            SparkLab · powered by pychop3d · baseado no paper Matusik Chopper
        </div>
    """)


if __name__ == "__main__":
    demo.launch(server_name="0.0.0.0", server_port=7860, inbrowser=False)
