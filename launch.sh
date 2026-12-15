#!/usr/bin/env bash
# Start reForge. Runs ./setup.sh first when .venv is missing or uv.lock changed
# (after a `git pull`), with the PyTorch build chosen last time.
#
#   ./launch.sh                       open the web UI on http://127.0.0.1:7860
#   ./launch.sh --window              in its own window (GTK 3 + WebKit2GTK 4.1)
#   ./launch.sh --listen --api        any webui option (see ./launch.sh --help)
#
# Setup options (--cuda, --cuda-legacy, --rocm, --xpu, --cpu, --dev) are passed on to ./setup.sh
# and reinstall PyTorch when they differ from the installed build. Options and environment
# variables you always want go in webui-user.sh (COMMANDLINE_ARGS).
set -euo pipefail

# Same tags as the webui console; colours only on a terminal, never with NO_COLOR
if [[ -t 1 && -z "${NO_COLOR:-}" ]] || [[ -n "${FORCE_COLOR:-}" ]]; then c_setup=$'\033[34m' c_off=$'\033[0m'; else c_setup='' c_off=''; fi
say() { printf '%s[SETUP]%s   %s\n' "$c_setup" "$c_off" "$*"; }

cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
MARKER=.venv/.reforge-setup

if [[ -f webui-user.sh ]]; then
  set +u
  # shellcheck source=webui-user.sh
  source webui-user.sh
  set -u
fi

setup_args=()
webui_args=()
for arg in "$@"; do
  case "$arg" in
    --cuda | --cuda-legacy | --cpu | --rocm | --use-rocm | --xpu | --ipex | --dev | -y | --yes | --quiet) setup_args+=("$arg") ;;
    --use-ipex) setup_args+=("$arg") && webui_args+=("$arg") ;;
    *) webui_args+=("$arg") ;;
  esac
done

if ! command -v uv >/dev/null 2>&1 && [[ -x "$HOME/.local/bin/uv" ]]; then
  export PATH="$HOME/.local/bin:$PATH"
fi

marker_value() { [[ -f "$MARKER" ]] && sed -n "s/^$1=//p" "$MARKER"; }
lock_hash() {
  if command -v sha256sum >/dev/null 2>&1; then sha256sum uv.lock; else shasum -a 256 uv.lock; fi | cut -d' ' -f1
}

wanted_backend=""
for arg in "${setup_args[@]}"; do
  case "$arg" in
    --cuda) wanted_backend=cuda ;;
    --cuda-legacy) wanted_backend=cuda-legacy ;;
    --cpu) wanted_backend=cpu ;;
    --rocm | --use-rocm) wanted_backend=rocm ;;
    --xpu | --ipex | --use-ipex) wanted_backend=xpu ;;
  esac
done
installed_backend="$(marker_value backend || true)"

if [[ ! -x .venv/bin/python || ! -f "$MARKER" ]]; then
  say "No installation yet: running ./setup.sh"
  ./setup.sh "${setup_args[@]}"
elif [[ -n "$wanted_backend" && "$wanted_backend" != "$installed_backend" ]] ||
  [[ " ${setup_args[*]} " == *" --dev "* && "$(marker_value dev)" != 1 ]]; then
  ./setup.sh "${setup_args[@]}"
elif [[ "$(marker_value lock)" != "$(lock_hash)" ]]; then
  say "Dependencies changed since the last setup: updating"
  extra=(--yes)
  [[ "$(marker_value dev)" == 1 ]] && extra+=(--dev)
  [[ -n "$installed_backend" && "$installed_backend" != macos ]] && extra+=("--$installed_backend")
  ./setup.sh "${extra[@]}" "${setup_args[@]}"
fi
backend="$(marker_value backend)"

# WSL: the NVIDIA driver's libraries
if [[ -d /usr/lib/wsl/lib && -z "${LD_LIBRARY_PATH:-}" ]]; then
  export LD_LIBRARY_PATH=/usr/lib/wsl/lib
fi

if [[ "$backend" == rocm && -z "${HSA_OVERRIDE_GFX_VERSION:-}" ]]; then
  # GPUs ROCm does not list run as the nearest one it does. The kernel's KFD topology names each
  # GPU's target (gfx1031 -> 100301), so rocminfo is not needed.
  targets="$(sed -n 's/^gfx_target_version //p' /sys/class/kfd/kfd/topology/nodes/*/properties 2>/dev/null || true)"
  if grep -Eq '^10030[1-6]$' <<<"$targets"; then
    # RDNA2: RX 6700/6600/6500 (gfx1031-gfx1036) as gfx1030
    export HSA_OVERRIDE_GFX_VERSION=10.3.0
  elif grep -Eq '^10010[0-2]$' <<<"$targets"; then
    # RDNA1: RX 5000 series (gfx1010-gfx1012), experimental
    export HSA_OVERRIDE_GFX_VERSION=10.3.0
  elif grep -Eq '^90012$' <<<"$targets"; then
    # Renoir APUs (gfx90c), experimental: needs 4 GB of VRAM and 10 GB of RAM, or --always-cpu
    export HSA_OVERRIDE_GFX_VERSION=9.0.0
  fi
  [[ -n "${HSA_OVERRIDE_GFX_VERSION:-}" ]] &&
    say "AMD GPU not listed by ROCm: HSA_OVERRIDE_GFX_VERSION=$HSA_OVERRIDE_GFX_VERSION (set it yourself to override)"
fi
if [[ "$backend" == xpu ]]; then
  export NEOReadDebugKeys="${NEOReadDebugKeys:-1}"
  export ClDeviceGlobalMemSizeAvailablePercent="${ClDeviceGlobalMemSizeAvailablePercent:-100}"
  export SYCL_CACHE_PERSISTENT="${SYCL_CACHE_PERSISTENT:-1}"
  export PYTORCH_ENABLE_XPU_FALLBACK="${PYTORCH_ENABLE_XPU_FALLBACK:-1}"
  [[ " ${webui_args[*]} ${COMMANDLINE_ARGS:-} " == *" --use-ipex "* ]] || webui_args+=(--use-ipex)
fi
if [[ "$backend" == cpu ]]; then
  [[ " ${webui_args[*]} ${COMMANDLINE_ARGS:-} " == *" --skip-torch-cuda-test "* ]] || webui_args+=(--skip-torch-cuda-test)
  [[ " ${webui_args[*]} ${COMMANDLINE_ARGS:-} " == *" --always-cpu "* ]] || webui_args+=(--always-cpu)
fi
if [[ "$backend" == macos ]]; then
  export PYTORCH_ENABLE_MPS_FALLBACK="${PYTORCH_ENABLE_MPS_FALLBACK:-1}"
  export COMMANDLINE_ARGS="${COMMANDLINE_ARGS-"--skip-torch-cuda-test --vae-in-fp32"}"
fi

# TCMalloc lowers CPU memory use; glibc 2.34+ has pthread built in, so any build works
if [[ "$(uname -s)" == Linux && -z "${NO_TCMALLOC:-}" && -z "${LD_PRELOAD:-}" ]]; then
  tcmalloc="$(PATH=/sbin:/usr/sbin:$PATH ldconfig -p 2>/dev/null | grep -Po '=> \K\S*libtcmalloc(_minimal)?\.so\.\d+$' | head -n 1 || true)"
  glibc="$(ldd --version 2>/dev/null | awk 'NR==1 {print $NF}')"
  if [[ -n "$tcmalloc" ]] && { [[ "$(printf '%s\n2.34\n' "$glibc" | sort -V | head -n1)" == 2.34 ]] || ldd "$tcmalloc" | grep -q libpthread; }; then
    export LD_PRELOAD="$tcmalloc"
  fi
fi

export COMMANDLINE_ARGS="${COMMANDLINE_ARGS:-}"
export SD_WEBUI_RESTART=tmp/restart
python=.venv/bin/python
if [[ "${ACCELERATE:-}" == True && -x .venv/bin/accelerate ]]; then
  run=(.venv/bin/accelerate launch --num_cpu_threads_per_process=6 "${LAUNCH_SCRIPT:-launch.py}")
else
  run=("$python" -u "${LAUNCH_SCRIPT:-launch.py}")
fi
# the webui writes tmp/restart when "Restart" is clicked in Settings > Actions or Extensions
rm -f tmp/restart
while true; do
  status=0
  "${run[@]}" "${webui_args[@]}" || status=$?
  [[ -f tmp/restart ]] || exit "$status"
  rm -f tmp/restart
  export SD_WEBUI_RESTARTING=1 # no browser tab on restart
done
