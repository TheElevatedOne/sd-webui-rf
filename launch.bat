@echo off
:: Start reForge. Runs setup.bat first when .venv is missing or uv.lock changed (after a "git pull").
::   launch.bat                       open the web UI on http://127.0.0.1:7860
::   launch.bat --listen --api        any webui option (launch.bat --help lists them)
:: Setup options (--cuda, --cuda-legacy, --xpu, --cpu, --dev) are passed on to setup.bat. Options you always
:: want go in webui-user.bat (COMMANDLINE_ARGS).
setlocal enabledelayedexpansion
cd /d "%~dp0"
set PYTHONUTF8=1

set WANTED=
set WANT_DEV=0
set WEBUI_ARGS=
for %%A in (%*) do (
    set SETUP_ONLY=0
    if /i "%%~A"=="--cuda" set WANTED=cuda& set SETUP_ONLY=1
    if /i "%%~A"=="--cuda-legacy" set WANTED=cuda-legacy& set SETUP_ONLY=1
    if /i "%%~A"=="--xpu" set WANTED=xpu& set SETUP_ONLY=1
    if /i "%%~A"=="--cpu" set WANTED=cpu& set SETUP_ONLY=1
    if /i "%%~A"=="--use-ipex" set WANTED=xpu
    if /i "%%~A"=="--dev" set WANT_DEV=1& set SETUP_ONLY=1
    if /i "%%~A"=="--yes" set SETUP_ONLY=1
    if "!SETUP_ONLY!"=="0" set WEBUI_ARGS=!WEBUI_ARGS! %%A
)

set NEED_SETUP=0
if not exist .venv\Scripts\python.exe set NEED_SETUP=1
if not exist .venv\.reforge-setup set NEED_SETUP=1
set INSTALLED=
if "!NEED_SETUP!"=="0" (
    for /f "tokens=2 delims==" %%B in ('findstr /b /c:"backend=" .venv\.reforge-setup') do set INSTALLED=%%B
    if defined WANTED if not "!WANTED!"=="!INSTALLED!" set NEED_SETUP=1
    if "!WANT_DEV!"=="1" findstr /x /c:"dev=1" .venv\.reforge-setup >nul || set NEED_SETUP=1
    set LOCKHASH=
    for /f "skip=1 tokens=1" %%H in ('certutil -hashfile uv.lock SHA256 ^| findstr /v ":"') do if not defined LOCKHASH set LOCKHASH=%%H
    findstr /x /c:"lock=!LOCKHASH!" .venv\.reforge-setup >nul || (
        echo Dependencies changed since the last setup: updating
        set NEED_SETUP=1
    )
)
if "!NEED_SETUP!"=="1" (
    set SETUP_ARGS=--yes
    if defined INSTALLED set SETUP_ARGS=!SETUP_ARGS! --!INSTALLED!
    if defined WANTED set SETUP_ARGS=!SETUP_ARGS! --!WANTED!
    findstr /x /c:"dev=1" .venv\.reforge-setup >nul 2>nul && set SETUP_ARGS=!SETUP_ARGS! --dev
    if "!WANT_DEV!"=="1" set SETUP_ARGS=!SETUP_ARGS! --dev
    call setup.bat !SETUP_ARGS! || exit /b 1
)
for /f "tokens=2 delims==" %%B in ('findstr /b /c:"backend=" .venv\.reforge-setup') do set INSTALLED=%%B
if "!INSTALLED!"=="xpu" (
    echo  %COMMANDLINE_ARGS% !WEBUI_ARGS! | findstr /i /c:"--use-ipex" >nul || set WEBUI_ARGS=!WEBUI_ARGS! --use-ipex
)
if "!INSTALLED!"=="cpu" (
    echo  %COMMANDLINE_ARGS% !WEBUI_ARGS! | findstr /i /c:"--skip-torch-cuda-test" >nul || set WEBUI_ARGS=!WEBUI_ARGS! --skip-torch-cuda-test
    echo  %COMMANDLINE_ARGS% !WEBUI_ARGS! | findstr /i /c:"--use-cpu" >nul || set WEBUI_ARGS=!WEBUI_ARGS! --use-cpu all
)

:: Keep the window open when started by double-click, so errors stay readable.
echo %cmdcmdline% | findstr /i /c:"%~nx0" /c:"webui-user.bat" /c:"webui.bat" >nul && set DOUBLE_CLICK=1
set SD_WEBUI_RESTART=tmp/restart
if exist tmp\restart del tmp\restart
:launch
if /i "%ACCELERATE%"=="True" if exist .venv\Scripts\accelerate.exe (
    .venv\Scripts\accelerate.exe launch --num_cpu_threads_per_process=6 launch.py !WEBUI_ARGS!
    goto :after
)
.venv\Scripts\python.exe launch.py !WEBUI_ARGS!
:after
if exist tmp\restart (
    del tmp\restart
    set SD_WEBUI_RESTARTING=1
    goto :launch
)
if defined DOUBLE_CLICK pause
endlocal
