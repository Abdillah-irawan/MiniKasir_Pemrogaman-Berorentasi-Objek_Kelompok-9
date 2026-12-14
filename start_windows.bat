@echo off
setlocal
cd /d "%~dp0"
echo ============================================
echo              MINIKASIR POS
echo ============================================

set "PYCMD="
where py >nul 2>nul && set "PYCMD=py"
if not defined PYCMD where python >nul 2>nul && set "PYCMD=python"
if not defined PYCMD (
  echo Python tidak ditemukan. Install Python 3.10 atau lebih baru dan aktifkan Add python.exe to PATH.
  pause
  exit /b 1
)
echo Memakai Python: %PYCMD%

if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" --version >nul 2>nul
  if errorlevel 1 (
    echo Lingkungan .venv lama tidak cocok dengan komputer ini, dibuat ulang...
    rmdir /s /q ".venv"
  )
)
if not exist ".venv\Scripts\python.exe" (
  echo Membuat virtual environment...
  %PYCMD% -m venv .venv
  if errorlevel 1 (
    echo Gagal membuat virtual environment.
    pause
    exit /b 1
  )
)

echo Memastikan Flask terpasang...
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (
  echo Instalasi dependensi gagal. Periksa koneksi internet atau jalankan manual sesuai README.md.
  pause
  exit /b 1
)
echo.
echo MiniKasir siap. Buka http://127.0.0.1:5000
start "MiniKasir Browser" http://127.0.0.1:5000
".venv\Scripts\python.exe" run.py
pause
