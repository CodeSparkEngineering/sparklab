#!/usr/bin/env bash
# SparkLab — start FastAPI backend + Next.js frontend
set -e

cd "$(dirname "$0")"

# Verifica venv Python
if [ ! -d venv ]; then
    echo "❌ venv/ não existe. Crie com: python3 -m venv venv && ./venv/bin/pip install -r requirements.txt"
    exit 1
fi

# Função pra matar processos filhos no exit
cleanup() {
    echo ""
    echo "🛑 Parando servidores…"
    kill 0
    exit 0
}
trap cleanup INT TERM

# Backend
echo "🐍 Iniciando FastAPI em http://localhost:8000 …"
PYTHONPATH="$PWD" ./venv/bin/python -m uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload &

# Frontend
echo "⚡ Iniciando Next.js em http://localhost:3000 …"
cd frontend && npm run dev &

cd ..
echo ""
echo "✨ SparkLab rodando:"
echo "   → http://localhost:3000   (interface)"
echo "   → http://localhost:8000   (API)"
echo "   → http://localhost:8000/docs   (docs OpenAPI)"
echo ""
echo "Pra ativar a IA Gemini, exporte GEMINI_API_KEY antes de rodar."
echo "Ctrl+C pra parar."

wait
