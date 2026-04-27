<div align="center">

<img src="frontend/public/logo1.jpg" alt="SparkLab" width="120" height="120" style="border-radius:24px;" />

# ✨ SparkLab

**Particione modelos 3D em peças imprimíveis — com auto-encaixes e assistente Gemini AI.**

[![License: MIT](https://img.shields.io/badge/License-MIT-orange.svg)](LICENSE)
[![Next.js](https://img.shields.io/badge/Next.js-16-black?logo=next.js)](https://nextjs.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.136-009688?logo=fastapi)](https://fastapi.tiangolo.com/)
[![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)](https://python.org)
[![Gemini](https://img.shields.io/badge/AI-Gemini%202.5%20Flash-4285F4?logo=google)](https://ai.google.dev/)
[![Three.js](https://img.shields.io/badge/3D-Three.js-000?logo=three.js)](https://threejs.org/)

[Demo local](#-quick-start) · [Funcionalidades](#-funcionalidades) · [Stack](#-stack) · [Como funciona](#-como-funciona) · [Créditos](#-créditos)

</div>

---

<img src="docs/screenshots/home.png" alt="SparkLab home" />

## 🎯 O problema

Sua impressora 3D tem **256 × 256 × 256 mm** mas o modelo que você quer imprimir não cabe? **SparkLab** corta o STL automaticamente em peças que cabem, adiciona pinos de encaixe nas faces de corte, e te entrega tudo pronto pra fatiar.

## ✨ Funcionalidades

- 🪓 **Particionamento automático** — algoritmo *beam search* sobre planos de corte (paper Matusik Chopper, MIT)
- 🔗 **Auto-conectores** — *simulated annealing* posiciona pinos cúbicos com tolerância configurável
- 🧠 **Assistente Gemini AI** — descreve seu objetivo em PT-BR e a IA ajusta os parâmetros via *function calling*
- 🎭 **Visualizador 3D nativo** — Three.js com OrbitControls, ambient occlusion, grid infinito
- 📊 **Análise de malha** — vértices, faces, dimensões, watertight check, body count
- 🚦 **Progresso ao vivo** — Server-Sent Events do backend pro frontend, stepper visual com 6 etapas
- 📜 **Histórico** — todos os jobs anteriores com download em ZIP
- 🖨️ **Presets prontos** — Bambu Lab P1S/X1C, A1, A1 mini, Prusa MK4, Ender 3, Voron 2.4
- 🌗 **Dark mode automático** + design totalmente responsivo

## 📸 Galeria

| Análise + parâmetros | Documentação | Histórico |
|---|---|---|
| <img src="docs/screenshots/home.png" width="280"/> | <img src="docs/screenshots/about.png" width="280"/> | <img src="docs/screenshots/history.png" width="280"/> |

## 🚀 Quick Start

### Pré-requisitos

- **Python 3.13+** (recomendado, suportado também 3.10+)
- **Node.js 20+** (testado com 22)
- **Blender** (opcional — só pra `test_preprocessing_decimate`)
- **Chave da API Gemini** (opcional — pra ativar o chat IA): pegue grátis em [aistudio.google.com/apikey](https://aistudio.google.com/apikey)

### Instalação

```bash
# 1. Clone
git clone https://github.com/CodeSparkEngineering/sparklab.git
cd sparklab

# 2. Backend (Python)
python3 -m venv venv
./venv/bin/pip install -r requirements.txt
./venv/bin/pip install fastapi 'uvicorn[standard]' python-multipart sse-starlette \
                       python-dotenv google-genai manifold3d

# 3. Frontend (Node)
cd frontend
npm install
cd ..

# 4. (Opcional) Gemini AI
echo "GEMINI_API_KEY=sua-chave-aqui" > .env

# 5. Subir os dois servers de uma vez
./start.sh
```

Pronto:
- 🎨 **Interface:** http://localhost:3000
- 📚 **API docs:** http://localhost:8000/docs
- 💚 **Health:** http://localhost:8000/api/health

### Modo manual (terminais separados)

```bash
# Terminal 1 — backend
PYTHONPATH=$PWD ./venv/bin/python -m uvicorn api.main:app --reload

# Terminal 2 — frontend
cd frontend && npm run dev
```

## 🏗️ Stack

| Camada | Tecnologias |
|---|---|
| **Frontend** | Next.js 16 · React 19 · TypeScript · Tailwind v4 · shadcn-style components · Radix UI |
| **3D** | Three.js · `@react-three/fiber` · `@react-three/drei` · STLLoader |
| **State** | Zustand · Sonner (toasts) · `react-dropzone` |
| **Backend** | FastAPI 0.136 · Uvicorn · `sse-starlette` · `python-dotenv` |
| **Algoritmo** | pychop3d · NumPy · trimesh 4 · manifold3d · scipy · networkx |
| **AI** | google-genai SDK · Gemini 2.5 Flash · Function Calling |

## 🏛️ Arquitetura

```mermaid
graph LR
    A[Usuário] -->|Drag & drop STL| B[Next.js<br/>localhost:3000]
    B -->|POST /api/analyze| C[FastAPI<br/>localhost:8000]
    B -->|POST /api/chop| C
    C -->|Background| D[pychop3d<br/>beam search]
    D -->|Boolean ops| E[manifold3d]
    C -.->|SSE progress| B
    B -->|Three.js render| A
    B -.->|Chat| F[Gemini 2.5 Flash<br/>function calling]
    F -.->|update_params| B
```

## 🔬 Como funciona

1. **Análise da malha** — `trimesh` extrai vértices, faces, dimensões e checa se é watertight
2. **Beam search** — explora árvores BSP candidatas (planos de corte), avalia em função do volume da impressora, fragilidade, simetria e número de peças
3. **Posicionamento de conectores** — *simulated annealing* (100 mil iterações) escolhe a melhor combinação de pinos minimizando colisões
4. **Boolean operations** — `manifold3d` adiciona pinos numa peça e subtrai slots na peça vizinha
5. **Exportação** — STLs prontos pra importar em Bambu Studio / Cura / PrusaSlicer

### Parâmetros principais

| Parâmetro | Faixa típica | O que muda |
|---|---|---|
| `connector_diameter` | 5–12 mm | Robustez do encaixe |
| `connector_spacing` | 8–15 mm | Distância mínima entre pinos |
| `connector_tolerance` | 0.3–1.0 mm | Folga (0.3 = apertado, 0.8+ = folgado) |
| `beam_width` | 1–10 | Qualidade × tempo (3 é bom default) |
| `scale_factor` | 0.1–5 | Multiplicador antes do corte |

## 📁 Estrutura

```
sparklab/
├── api/                     ← Backend FastAPI
│   └── main.py              ← Endpoints + SSE + Gemini chat
├── pychop3d/                ← Biblioteca de corte (algoritmo)
│   ├── search.py
│   ├── connector.py
│   ├── bsp_tree.py
│   └── ...
├── frontend/                ← UI Next.js
│   └── src/
│       ├── app/             ← Rotas (/, /history, /about)
│       ├── components/      ← StlViewer, ParamsPanel, AIChat, etc.
│       ├── components/ui/   ← shadcn-style primitives
│       └── lib/             ← API client, Zustand store
├── examples/                ← STLs e configs prontos
├── output/                  ← Jobs gerados (gitignored)
├── app.py                   ← Gradio fallback (lightweight)
├── start.sh                 ← Sobe os dois servers
└── requirements.txt
```

## 🧪 Testes

```bash
PYTHONPATH=$PWD ./venv/bin/pytest test/
```

22 passam, 1 falha por dependência externa (Blender) — esperado.

## 🤖 Configurando a IA

1. Pegue uma chave em https://aistudio.google.com/apikey
2. `echo "GEMINI_API_KEY=sua-chave" > .env`
3. Reinicie o backend

Exemplos de uso no chat:
- *"Quero esta peça bem resistente"* → ajusta `connector_diameter` pra cima
- *"Configure pra qualidade máxima"* → aumenta `beam_width` pra 7-10
- *"Tenho uma A1 mini"* → muda volume pra 180×180×180
- *"Encaixe muito apertado"* → aumenta `connector_tolerance`

## 🎨 Design

Tema **orange/amber** com gradientes, sombras coloridas e dark mode automático. Componentes Radix UI estilizados manualmente seguindo o padrão shadcn — sem dependência de UI library terceira.

## 📜 Créditos

Baseado no paper **[Chopper: Partitioning Models into 3D-Printable Parts](https://groups.csail.mit.edu/manip/pubs/Chopper_SIGGRAPH_2012.pdf)** de Luo, Baran, Rusinkiewicz e Matusik (MIT, SIGGRAPH 2012).

Algoritmo Python implementado por **[Greg Starr](https://github.com/gregstarr)** em [`pychop3d`](https://github.com/gregstarr/pychop3d) — todo o crédito da implementação core é dele.

**SparkLab** adiciona:
- Backend FastAPI com SSE
- Frontend moderno em Next.js 16
- Visualizador 3D com Three.js
- Integração Gemini AI com function calling
- Dropzone, animações, dark mode

## 📄 Licença

MIT — veja [LICENSE](LICENSE).

---

<div align="center">

Construído com ☀️ para a comunidade maker.

</div>
