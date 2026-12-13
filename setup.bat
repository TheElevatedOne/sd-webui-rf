@echo off
:: Install reForge into .venv with uv: Python 3.12, PyTorch for your GPU and every dependency.
::   setup.bat                 detect the GPU and install (NVIDIA; otherwise pick a build below)
::   setup.bat --xpu           or pick the PyTorch build: --cuda, --cuda-legacy, --xpu, --cpu
::   setup.bat --dev           also the test tools (pytest)
::   setup.bat --yes           never ask (install uv without asking)
:: Run it again after "git pull"; launch.bat does that for you when uv.lock changed.
setlocal enabledelayedexpansion
cd /d "%~dp0"
set PYTHONUTF8=1

set BACKEND=
set DEV=0
set YES=0
for %%A in (%*) do (
    if /i "%%~A"=="--cuda" set BACKEND=cuda
    if /i "%%~A"=="--cuda-legacy" set BACKEND=cuda-legacy
    if /i "%%~A"=="--xpu" set BACKEND=xpu
    if /i "%%~A"=="--cpu" set BACKEND=cpu
    if /i "%%~A"=="--use-ipex" set BACKEND=xpu
    if /i "%%~A"=="--dev" set DEV=1
    if /i "%%~A"=="--yes" set YES=1
    if /i "%%~A"=="-y" set YES=1
)

if not defined BACKEND (
    set BACKEND=cuda
    where nvidia-smi >nul 2>nul && (
        rem CUDA 13 has no kernels for GPUs older than Turing ^(compute capability 7.5^)
        set LEGACY=1
        for /f "tokens=1,2 delims=." %%M in ('nvidia-smi --query-gpu^=compute_cap --format^=csv^,noheader 2^>nul') do (
            if %%M GTR 7 set LEGACY=0
            if %%M EQU 7 if %%N GEQ 5 set LEGACY=0
        )
        if "!LEGACY!"=="1" set BACKEND=cuda-legacy
    )
    echo ==^> Detected PyTorch build: !BACKEND! ^(override with --cuda, --cuda-legacy, --xpu or --cpu^)
)

where uv >nul 2>nul
if errorlevel 1 if exist "%USERPROFILE%\.local\bin\uv.exe" set "PATH=%USERPROFILE%\.local\bin;%PATH%"
where uv >nul 2>nul
if errorlevel 1 (
    if "!YES!"=="0" (
        set /p ANSWER="uv (https://astral.sh/uv) is needed and not installed. Install it now? [Y/n] "
        if /i "!ANSWER!"=="n" (
            echo Install uv yourself ^(https://astral.sh/uv^), then run setup.bat again.
            exit /b 1
        )
    )
    powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://astral.sh/uv/install.ps1 | iex"
    set "PATH=%USERPROFILE%\.local\bin;%PATH%"
    where uv >nul 2>nul
    if errorlevel 1 (
        echo uv was installed but is not on PATH: open a new terminal and run setup.bat again.
        exit /b 1
    )
)

echo ==^> Installing Python 3.12, PyTorch ^(!BACKEND!^) and the dependencies into .venv ^(the first time takes a while^)
set GROUPS=--no-default-groups --group !BACKEND!
if "!DEV!"=="1" set GROUPS=!GROUPS! --group dev
:: --inexact keeps the packages extensions installed into the venv
uv sync --inexact --link-mode=copy !GROUPS! || exit /b 1

echo ==^> Checking PyTorch
.venv\Scripts\python.exe -c "import torch; xpu = hasattr(torch, 'xpu') and torch.xpu.is_available(); cuda = torch.cuda.is_available(); print('  torch', torch.__version__ + ',', ('CUDA: ' + torch.cuda.get_device_name(0)) if cuda else ('Intel XPU: ' + torch.xpu.get_device_name(0)) if xpu else 'no GPU found, start with --skip-torch-cuda-test --use-cpu all to run on the CPU')" || exit /b 1

set LOCKHASH=
for /f "skip=1 tokens=1" %%H in ('certutil -hashfile uv.lock SHA256 ^| findstr /v ":"') do if not defined LOCKHASH set LOCKHASH=%%H
(
    echo backend=!BACKEND!
    echo dev=!DEV!
    echo lock=!LOCKHASH!
) > .venv\.reforge-setup

echo ==^> Done. Start reForge with launch.bat ^(launch.bat --help lists its options^).
endlocal
