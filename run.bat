@echo off
cd /d "%~dp0"
echo Installing dependencies (first run only)...
python -m pip install -r requirements.txt
echo.
if not exist ".env" (
  echo NOTE: no .env found. Copy .env.example to .env and add your API key.
  echo.
)
python app.py
pause
