@echo off
setlocal
title Windy Private Cloud Server
cd /d "%~dp0"

echo ==========================================
echo   Windy Private Cloud - One-Click Launcher
echo ==========================================

REM ---------- 1. Virtual environment ----------
if not exist ".venv\Scripts\python.exe" (
    echo [Setup] Creating virtual environment...
    py -3 -m venv .venv 2>nul || python -m venv .venv
    if errorlevel 1 (
        echo [Error] Python 3 not found. Please install from https://python.org
        pause
        exit /b 1
    )
)

REM ---------- 2. Dependencies ----------
echo [Check] Verifying dependencies...
".venv\Scripts\python.exe" -m pip install --quiet --disable-pip-version-check -r requirements.txt
if errorlevel 1 (
    echo [Error] Failed to install dependencies. Check your internet connection.
    pause
    exit /b 1
)
echo [OK] Dependencies ready.

REM ---------- 3. Detect HTTPS mode ----------
set SCHEME=http
findstr /b "USE_HTTPS=1" .env >nul 2>&1
if not errorlevel 1 (
    set SCHEME=https
    if not exist "ssl\cert.pem" (
        echo [SSL] USE_HTTPS=1 detected but no certificate found. Generating...
        ".venv\Scripts\python.exe" generate_cert.py
    )
    if exist "ssl\cert.pem" (
        echo [SSL] HTTPS mode enabled.
    ) else (
        echo [SSL] Warning: certificate unavailable, server will use a temporary adhoc cert.
    )
)

REM ---------- 3.5 Trust certificate ----------
if /i "%~1"=="trust" (
    if exist "ssl\windy-private-cloud-root.crt" (
        echo [Trust] Installing Windy Private Cloud Root CA to Windows trust store ^(current user^)...
        certutil -user -addstore -f Root "%~dp0ssl\windy-private-cloud-root.crt" >nul 2>&1
        if errorlevel 1 (
            echo [Trust] Failed to install certificate.
        ) else (
            echo [Trust] Done! Restart your browser - no more certificate warnings.
        )
    ) else (
        echo [Trust] No root certificate found. Run this script once first to generate it.
    )
    pause
    exit /b 0
)
if exist "ssl\windy-private-cloud-root.crt" (
    echo [Tip] To remove browser certificate warnings, run:  start_server.bat trust
)

REM ---------- 4. Mode selection ----------
REM Default      : web servers     -> start_server.bat
REM Tray mode    : system tray     -> start_server.bat tray
if /i "%~1"=="tray" (
    echo [Mode] Starting System Tray app...
    ".venv\Scripts\pythonw.exe" tray_app.py
    exit /b 0
)

REM ---------- 5. Port guard (5000) ----------
call :guard_port 5000
if errorlevel 1 goto :fail

REM ---------- 6. Start server + open browser ----------
echo.
echo ==========================================
echo   Main site : %SCHEME%://localhost:5000
echo   Admin     : %SCHEME%://localhost:5000/admin
echo   First login : admin@windyprivatecloud.local / admin
echo   Browser opens automatically when server is ready...
echo   Press Ctrl+C to stop
echo ==========================================
echo.

".venv\Scripts\python.exe" run.py

echo.
echo Server stopped.
pause
exit /b 0

:fail
pause
exit /b 1

:guard_port
set GUARD_PORT=%~1
for /f "tokens=5" %%P in ('netstat -ano ^| findstr /r /c:":%GUARD_PORT% .*LISTENING"') do (
    tasklist /fi "PID eq %%P" 2>nul | findstr /i "python.exe" >nul
    if errorlevel 1 (
        echo [Error] Port %GUARD_PORT% is used by another program ^(PID %%P^).
        echo         Close it first, then run this script again.
        exit /b 1
    )
    echo [Warn] Stale Windy Private Cloud server on port %GUARD_PORT% ^(PID %%P^) - stopping it...
    taskkill /PID %%P /F >nul 2>&1
)
exit /b 0
