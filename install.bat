@echo off
setlocal
pushd "%~dp0" || exit /b 1

echo Solutec Image Manager - Setup
python -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 'Python 3.11+ requerido')"
set "ExitCode=%errorlevel%"
if not "%ExitCode%"=="0" goto :finish

echo Creando entorno virtual...
python -m venv venv
set "ExitCode=%errorlevel%"
if not "%ExitCode%"=="0" goto :finish

echo Instalando dependencias...
"venv\Scripts\python.exe" -m pip install -r requirements-lock.txt
set "ExitCode=%errorlevel%"
if not "%ExitCode%"=="0" goto :finish
"venv\Scripts\python.exe" -m pip check
set "ExitCode=%errorlevel%"
if not "%ExitCode%"=="0" goto :finish

echo Instalacion completada. Para iniciar ejecuta run.bat.

:finish
if not "%ExitCode%"=="0" echo Error: La instalacion fallo con codigo %ExitCode%.
popd
pause
endlocal & exit /b %ExitCode%
