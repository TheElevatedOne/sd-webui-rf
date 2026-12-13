@echo off
:: Commandline arguments for webui.py, for example: set COMMANDLINE_ARGS=--xformers
set COMMANDLINE_ARGS=
:: Where generated images go (defaults to outputs\ in the webui folder)
:: set SD_WEBUI_OUTPUT_DIR=D:\Pictures\reforge
set GIT=

@REM Uncomment following code to reference an existing A1111 checkout.
@REM set A1111_HOME=Your A1111 checkout dir
@REM
@REM set COMMANDLINE_ARGS=%COMMANDLINE_ARGS% ^
@REM  --ckpt-dir %A1111_HOME%\\models\\Stable-diffusion ^
@REM  --embeddings-dir %A1111_HOME%\\embeddings ^
@REM  --lora-dir %A1111_HOME%\\models\\Lora

call "%~dp0launch.bat" %*
