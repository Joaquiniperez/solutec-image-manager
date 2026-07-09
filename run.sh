#!/bin/bash
# Script para iniciar la aplicación

echo "========================================="
echo "   Solutec Image Manager"
echo "========================================="
echo ""

# Verificar si venv existe
if [ ! -d "venv" ]; then
    echo "Error: Entorno virtual no encontrado"
    echo "Ejecuta primero: bash install.sh"
    exit 1
fi

# Activar entorno
source venv/bin/activate

# Iniciar Streamlit
echo "Iniciando aplicación..."
echo "Abre http://localhost:8501 en tu navegador"
echo ""
streamlit run app.py
