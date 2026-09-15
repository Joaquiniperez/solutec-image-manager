@echo off
setlocal
pushd "%~dp0" || exit /b 1

if not exist "venv\Scripts\python.exe" (
    echo Error: Entorno virtual no encontrado. Ejecuta primero install.bat.
    set "ExitCode=1"
    goto :finish
)

echo Solutec Image Manager - http://localhost:8501
"venv\Scripts\python.exe" -m streamlit run app.py
set "ExitCode=%errorlevel%"

:finish
popd
pause
endlocal & exit /b %ExitCode%
