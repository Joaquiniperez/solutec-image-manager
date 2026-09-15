#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"

if [[ ! -x venv/bin/python ]]; then
    echo "Error: Entorno virtual no encontrado. Ejecuta primero bash install.sh." >&2
    exit 1
fi

echo "Solutec Image Manager - http://localhost:8501"
exec venv/bin/python -m streamlit run app.py
