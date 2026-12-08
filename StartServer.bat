@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion
title NVIDIA Kimodo Launcher

set "ROOT=%~dp0"
if "%ROOT:~-1%"=="\" set "ROOT=%ROOT:~0,-1%"
set "ENV_DIR=%ROOT%\env"
set "TOOLS_DIR=%ROOT%\.tools"
set "PY="

call :FIND_ENV_PY
if defined PY goto :RUN_LAUNCHER

echo [Step 1/4] Creating isolated Python 3.11 virtual environment...

:: 1) Try Conda first
set "CONDA_EXE="
where conda >nul 2>&1 && set "CONDA_EXE=conda"
if not defined CONDA_EXE if exist "D:\DSoftwares\anaconda3\condabin\conda.bat" set "CONDA_EXE=D:\DSoftwares\anaconda3\condabin\conda.bat"
if not defined CONDA_EXE if exist "%USERPROFILE%\anaconda3\condabin\conda.bat" set "CONDA_EXE=%USERPROFILE%\anaconda3\condabin\conda.bat"
if not defined CONDA_EXE if exist "%USERPROFILE%\miniconda3\condabin\conda.bat" set "CONDA_EXE=%USERPROFILE%\miniconda3\condabin\conda.bat"
if not defined CONDA_EXE if exist "C:\ProgramData\anaconda3\condabin\conda.bat" set "CONDA_EXE=C:\ProgramData\anaconda3\condabin\conda.bat"
if not defined CONDA_EXE if exist "C:\ProgramData\miniconda3\condabin\conda.bat" set "CONDA_EXE=C:\ProgramData\miniconda3\condabin\conda.bat"

if defined CONDA_EXE (
    echo [Env] Using Conda: !CONDA_EXE!
    call "!CONDA_EXE!" create --prefix "%ENV_DIR%" python=3.11 -y
)
call :FIND_ENV_PY
if defined PY goto :INSTALL_DEPS

:: 2) Try local Python 3.11 / 3.10 / 3.12 via py launcher
for %%V in (3.11 3.10 3.12) do call :TRY_PY_VER %%V
call :FIND_ENV_PY
if defined PY goto :INSTALL_DEPS

:: 3) Try system python if version is 3.10 - 3.12
call :TRY_SYS_PYTHON
call :FIND_ENV_PY
if defined PY goto :INSTALL_DEPS

:: 4) Zero-Python / incompatible-Python fallback: portable uv + Python 3.11 inside .tools\
call :BOOTSTRAP_UV
call :FIND_ENV_PY
if defined PY goto :INSTALL_DEPS

echo [Error] Failed to create Python 3.11 virtual environment.
echo Please check your network connection, or install Python 3.11 / Miniconda manually.
pause
exit /b 1

:INSTALL_DEPS
echo [Step 1/4] Installing PyTorch CUDA 12.4 via China mirror...
"%PY%" -m pip install --upgrade pip -i https://pypi.tuna.tsinghua.edu.cn/simple
"%PY%" -m pip install torch==2.6.0+cu124 torchvision==0.21.0+cu124 --index-url https://mirrors.nju.edu.cn/pytorch/whl/cu124 --extra-index-url https://pypi.tuna.tsinghua.edu.cn/simple
if errorlevel 1 (
    "%PY%" -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cu124
)

echo [Step 1/4] Installing Kimodo, Viser, SOMA-X, and ModelScope...
set "HAS_CPP=0"
for %%V in (
    "D:\DSoftwares\VS2026\Community\VC\Auxiliary\Build\vcvars64.bat"
    "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat"
    "C:\Program Files\Microsoft Visual Studio\2022\Professional\VC\Auxiliary\Build\vcvars64.bat"
    "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars64.bat"
) do (
    if exist %%~V (
        call %%~V >nul
        set "HAS_CPP=1"
        goto :VS_DONE
    )
)
where g++ >nul 2>&1 && set "HAS_CPP=1"
:VS_DONE

if "%HAS_CPP%"=="0" (
    echo [Note] No C++ compiler detected; installing Kimodo without optional C++ post-processing extension.
    set "SKIP_MOTION_CORRECTION_IN_SETUP=1"
)

"%PY%" -m pip install -e "%ROOT%\kimodo-viser" -e "%ROOT%\kimodo" -i https://pypi.tuna.tsinghua.edu.cn/simple
if errorlevel 1 (
    echo [Note] Retrying without C++ MotionCorrection extension...
    set "SKIP_MOTION_CORRECTION_IN_SETUP=1"
    "%PY%" -m pip install -e "%ROOT%\kimodo-viser" -e "%ROOT%\kimodo" -i https://pypi.tuna.tsinghua.edu.cn/simple
)

if exist "%ROOT%\SOMA-X\pyproject.toml" (
    "%PY%" -m pip install -e "%ROOT%\SOMA-X" -i https://pypi.tuna.tsinghua.edu.cn/simple
) else (
    "%PY%" -m pip install "py-soma-x @ git+https://github.com/NVlabs/SOMA-X.git" -i https://pypi.tuna.tsinghua.edu.cn/simple
)

"%PY%" -m pip install -U modelscope -i https://pypi.tuna.tsinghua.edu.cn/simple
if errorlevel 1 (
    echo [Error] Dependency installation failed.
    pause
    exit /b 1
)

:RUN_LAUNCHER
set "PYTHONUTF8=1"
"%PY%" "%ROOT%\scripts\launcher.py"
if errorlevel 1 pause
exit /b %errorlevel%

:: ================================================================
:: Helper subroutines (kept outside IF blocks to avoid cmd.exe ')' bugs)
:: ================================================================
:FIND_ENV_PY
if exist "%ENV_DIR%\python.exe" set "PY=%ENV_DIR%\python.exe"
if not defined PY if exist "%ENV_DIR%\Scripts\python.exe" set "PY=%ENV_DIR%\Scripts\python.exe"
exit /b 0

:TRY_PY_VER
if defined PY exit /b 0
py -%1 --version >nul 2>&1
if errorlevel 1 exit /b 0
echo [Env] Using local Python %1 to create venv...
py -%1 -m venv "%ENV_DIR%"
call :FIND_ENV_PY
exit /b 0

:TRY_SYS_PYTHON
python -c "import sys; raise SystemExit(0 if (3,10) <= sys.version_info[:2] <= (3,12) else 1)" >nul 2>&1
if errorlevel 1 exit /b 0
echo [Env] Using system Python to create venv...
python -m venv "%ENV_DIR%"
exit /b 0

:BOOTSTRAP_UV
echo [Env] No Conda or Python 3.10-3.12 detected. Auto-downloading portable uv + Python 3.11...
if not exist "%TOOLS_DIR%\uv" mkdir "%TOOLS_DIR%\uv"
set "UV_EXE=%TOOLS_DIR%\uv\uv.exe"
if exist "%UV_EXE%" goto :UV_READY
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ProgressPreference='SilentlyContinue'; $zip='%TOOLS_DIR%\uv\uv.zip'; $urls=@('https://gh-proxy.com/https://github.com/astral-sh/uv/releases/latest/download/uv-x86_64-pc-windows-msvc.zip','https://github.com/astral-sh/uv/releases/latest/download/uv-x86_64-pc-windows-msvc.zip'); $ok=$false; foreach($u in $urls){ try { Write-Host '[Env] Downloading uv from' $u; Invoke-WebRequest -Uri $u -OutFile $zip -TimeoutSec 60; Expand-Archive -Path $zip -DestinationPath '%TOOLS_DIR%\uv' -Force; Remove-Item $zip -Force; $ok=$true; break } catch { Write-Host '[Env] Failed, trying next mirror...' } }; if(-not $ok){ exit 1 }"
:UV_READY
if not exist "%UV_EXE%" exit /b 1
set "UV_PYTHON_INSTALL_DIR=%TOOLS_DIR%\python"
"%UV_EXE%" venv "%ENV_DIR%" --python 3.11 --seed
exit /b 0
