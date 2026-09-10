@echo off
REM Script de instalación rápida para Windows

echo =========================================
echo   Solutec Image Manager - Setup
echo =========================================
echo.

REM Crear entorno virtual
echo [1/3] Creando entorno virtual...
python -m venv venv
if errorlevel 1 (
    echo Error: No se pudo crear el entorno virtual
    pause
    exit /b 1
)

REM Activar entorno
echo [2/3] Activando entorno virtual...
call venv\Scripts\activate.bat

REM Instalar dependencias
echo [3/3] Instalando dependencias...
pip install --upgrade pip
pip install -r requirements-lock.txt
if errorlevel 1 (
    echo Error: No se pudieron instalar las dependencias
    pause
    exit /b 1
)

echo.
echo =========================================
echo   ✅ Instalación completada
echo =========================================
echo.
echo Para iniciar la aplicación, ejecuta:
echo   streamlit run app.py
echo.
pause
