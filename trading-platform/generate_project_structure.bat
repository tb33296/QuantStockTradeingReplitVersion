@echo off
REM ============================================================
REM Paper Trading Platform - Project Structure Generator
REM Run this on Windows 10/11 to scaffold the project folders
REM ============================================================

setlocal enabledelayedexpansion

echo Creating project structure...

REM ---- Directories ----
for %%d in (
  core indicators strategies execution analytics
  database ui logs reports config data utils tests
  ui\templates ui\static ui\static\css ui\static\js
  data\screenshots
) do (
  if not exist %%d (
    mkdir %%d
    echo Created: %%d
  ) else (
    echo Exists:  %%d
  )
)

REM ---- __init__.py placeholders ----
for %%p in (
  core\__init__.py indicators\__init__.py strategies\__init__.py
  execution\__init__.py analytics\__init__.py database\__init__.py
  utils\__init__.py tests\__init__.py config\__init__.py
) do (
  if not exist %%p (
    type nul > %%p
    echo Created: %%p
  )
)

REM ---- Starter .env.example ----
if not exist .env.example (
  (
    echo API_KEY=your_api_key_here
    echo SECRET_KEY=your_secret_key_here
    echo CLIENT_ID=your_client_id_here
    echo PIN=your_4digit_pin_here
    echo TOTP_SECRET=your_totp_secret_here
    echo APP_PASS=your_app_password_here
    echo PORT=5000
  ) > .env.example
  echo Created: .env.example
)

REM ---- Starter .env (copy from example if missing) ----
if not exist .env (
  copy .env.example .env >nul
  echo Created: .env (copy from .env.example - fill in your credentials)
)

REM ---- SQLite DB placeholder ----
if not exist data\trading.db (
  type nul > data\trading.db
  echo Created: data\trading.db (placeholder)
)

echo.
echo ============================================================
echo Project structure created successfully.
echo Next steps:
echo   1. Copy all source files into their folders
echo   2. Fill in .env with your Angel One credentials
echo   3. pip install -r requirements.txt
echo   4. python main.py
echo ============================================================
endlocal
