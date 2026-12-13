#!/usr/bin/env bash
# Kept for old shortcuts and scripts: the launcher is launch.sh (uv, .venv, Python 3.12).
# Settings go in webui-user.sh, which launch.sh reads.
exec "$(dirname -- "${BASH_SOURCE[0]}")/launch.sh" "$@"
