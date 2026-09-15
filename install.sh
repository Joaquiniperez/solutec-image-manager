#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"

echo "Solutec Image Manager - Setup"
python3 -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 'Python 3.11+ requerido')"
echo "Creando entorno virtual..."
python3 -m venv venv
echo "Instalando dependencias..."
venv/bin/python -m pip install -r requirements-lock.txt
venv/bin/python -m pip check
echo "Instalacion completada. Para iniciar ejecuta bash run.sh."
