#!/bin/bash
#########################################################
# Uncomment and change the variables below to your need:#
# launch.sh reads this file on every start.             #
#########################################################

# Commandline arguments for webui.py, for example: export COMMANDLINE_ARGS="--xformers"
#export COMMANDLINE_ARGS=""

# Where generated images go (defaults to outputs/ in the webui folder)
#export SD_WEBUI_OUTPUT_DIR="$HOME/Pictures/reforge"

# git executable
#export GIT="git"

# script to launch to start the app
#export LAUNCH_SCRIPT="launch.py"

# Requirements file to use for stable-diffusion-webui
#export REQS_FILE="requirements_versions.txt"

# Run the full install check (extension installers, GPU test) on every start, not only when something changed
#export SD_WEBUI_FULL_PREPARE=1

# Use pip instead of uv for extension installs
#export SD_WEBUI_NO_UV=1

# Uncomment to enable accelerated launch
#export ACCELERATE="True"

# Uncomment to disable TCMalloc
#export NO_TCMALLOC="True"

# AMD: the GPU target ROCm should use (launch.sh sets it for RDNA2/RDNA1/Renoir cards ROCm does not list)
#export HSA_OVERRIDE_GFX_VERSION=10.3.0

###########################################
