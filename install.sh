#!/bin/bash
# Script de instalación rápida para macOS/Linux

echo "========================================="
echo "   Solutec Image Manager - Setup"
echo "========================================="
echo ""

# Crear entorno virtual
echo "[1/3] Creando entorno virtual..."
python3 -m venv venv
if [ $? -ne 0 ]; then
    echo "Error: No se pudo crear el entorno virtual"
    exit 1
fi

# Activar entorno
echo "[2/3] Activando entorno virtual..."
source venv/bin/activate

# Instalar dependencias
echo "[3/3] Instalando dependencias..."
pip install --upgrade pip
pip install -r requirements-lock.txt
if [ $? -ne 0 ]; then
    echo "Error: No se pudieron instalar las dependencias"
    exit 1
fi

echo ""
echo "========================================="
echo "   ✅ Instalación completada"
echo "========================================="
echo ""
echo "Para iniciar la aplicación, ejecuta:"
echo "   streamlit run app.py"
echo ""
