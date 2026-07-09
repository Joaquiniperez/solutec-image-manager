@echo off
REM Script para iniciar la aplicación

echo =========================================
echo   Solutec Image Manager
echo =========================================
echo.

REM Verificar si venv existe
if not exist "venv\" (
    echo Error: Entorno virtual no encontrado
    echo Ejecuta primero: install.bat
    pause
    exit /b 1
)

REM Activar entorno
call venv\Scripts\activate.bat

REM Iniciar Streamlit
echo Iniciando aplicación...
echo Abre http://localhost:8501 en tu navegador
echo.
streamlit run app.py

pause
