@echo off
rem Goal wrapper for Windows CMD — forwards arguments to Python verifier
set SCRIPT_DIR=%~dp0
set PY=%~dp0\venv\Scripts\python.exe
if exist "%PY%" (
  "%PY%" "%SCRIPT_DIR%backend\tools\goal_verifier.py" %*
) else (
  python "%SCRIPT_DIR%backend\tools\goal_verifier.py" %*
)
