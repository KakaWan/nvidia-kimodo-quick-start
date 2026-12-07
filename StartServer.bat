@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion
title NVIDIA Kimodo Launcher

set "ROOT=%~dp0"
if "%ROOT:~-1%"=="\" set "ROOT=%ROOT:~0,-1%"
set "ENV_DIR=%ROOT%\env"
set "PY=%ENV_DIR%\python.exe"

if not exist "%PY%" (
    echo [Step 1/4] Creating isolated Python 3.11 virtual environment...
    set "CONDA_EXE="
    where conda >nul 2>&1 && set "CONDA_EXE=conda"
    if not defined CONDA_EXE if exist "D:\DSoftwares\anaconda3\condabin\conda.bat" set "CONDA_EXE=D:\DSoftwares\anaconda3\condabin\conda.bat"
    if not defined CONDA_EXE if exist "%USERPROFILE%\anaconda3\condabin\conda.bat" set "CONDA_EXE=%USERPROFILE%\anaconda3\condabin\conda.bat"
    if not defined CONDA_EXE if exist "%USERPROFILE%\miniconda3\condabin\conda.bat" set "CONDA_EXE=%USERPROFILE%\miniconda3\condabin\conda.bat"
    if not defined CONDA_EXE if exist "C:\ProgramData\anaconda3\condabin\conda.bat" set "CONDA_EXE=C:\ProgramData\anaconda3\condabin\conda.bat"
    if not defined CONDA_EXE if exist "C:\ProgramData\miniconda3\condabin\conda.bat" set "CONDA_EXE=C:\ProgramData\miniconda3\condabin\conda.bat"

    if defined CONDA_EXE (
        call "!CONDA_EXE!" create --prefix "%ENV_DIR%" python=3.11 -y
    ) else (
        python -m venv "%ENV_DIR%"
    )
    if not exist "%PY%" (
        echo [Error] Failed to create virtual environment. Please install Python 3.10+ or Anaconda/Miniconda.
        pause
        exit /b 1
    )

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
            goto :vs_done
        )
    )
    where g++ >nul 2>&1 && set "HAS_CPP=1"
    :vs_done

    if "!HAS_CPP!"=="0" (
        echo [Note] No C++ compiler detected; installing Kimodo without optional C++ post-processing extension.
        set "SKIP_MOTION_CORRECTION_IN_SETUP=1"
    )

    set "SOMA_PKG=py-soma-x @ git+https://github.com/NVlabs/SOMA-X.git"
    if exist "%ROOT%\SOMA-X\pyproject.toml" set "SOMA_PKG=-e %ROOT%\SOMA-X"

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
)

set "PYTHONUTF8=1"
"%PY%" "%ROOT%\scripts\launcher.py"
exit /b %errorlevel%
