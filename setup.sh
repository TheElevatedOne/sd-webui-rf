#!/usr/bin/env bash
# Install reForge into .venv with uv: Python 3.12, PyTorch for your GPU and every dependency.
#
#   ./setup.sh                 detect the GPU (NVIDIA, AMD, Intel, Apple) and install
#   ./setup.sh --rocm          or pick the PyTorch build: --cuda, --cuda-legacy, --rocm, --xpu, --cpu
#   ./setup.sh --dev           also the test tools (pytest)
#   ./setup.sh --yes           never ask (install uv without asking)
#
# Run it again after `git pull`; launch.sh does that for you when uv.lock changed.
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
MARKER=.venv/.reforge-setup

backend=""
dev=0
assume_yes=0
quiet=()
for arg in "$@"; do
  case "$arg" in
    --cuda) backend=cuda ;;
    --cuda-legacy) backend=cuda-legacy ;;
    --cpu) backend=cpu ;;
    --rocm | --use-rocm) backend=rocm ;;
    --xpu | --ipex | --use-ipex) backend=xpu ;;
    --dev) dev=1 ;;
    -y | --yes) assume_yes=1 ;;
    -q | --quiet) quiet=(--quiet) ;;
    -h | --help)
      sed -n '2,9p' "$0" | sed 's/^# \{0,1\}//'
      exit 0
      ;;
    *)
      echo "setup.sh: unknown option '$arg' (see ./setup.sh --help)" >&2
      exit 2
      ;;
  esac
done

# Same tags as the webui console ([SETUP], [ERROR]); colours only on a terminal, never with NO_COLOR
if [[ -t 1 && -z "${NO_COLOR:-}" ]] || [[ -n "${FORCE_COLOR:-}" ]]; then c_setup=$'\033[34m' c_error=$'\033[1;31m' c_off=$'\033[0m'; else c_setup='' c_error='' c_off=''; fi
say() { printf '%s[SETUP]%s   %s\n' "$c_setup" "$c_off" "$*"; }
die() {
  printf '%s[ERROR]%s   %s\n' "$c_error" "$c_off" "$*" >&2
  exit 1
}

detect_backend() {
  if [[ "$(uname -s)" == Darwin ]]; then
    [[ "$(uname -m)" == arm64 ]] || die "Intel Macs are not supported (no recent PyTorch for them)."
    echo macos
  elif command -v nvidia-smi >/dev/null 2>&1 && nvidia-smi -L >/dev/null 2>&1; then
    # CUDA 13 has no kernels for GPUs older than Turing (compute capability 7.5)
    if nvidia-smi --query-gpu=compute_cap --format=csv,noheader 2>/dev/null | awk '$1 >= 7.5 { found = 1 } END { exit !found }'; then
      echo cuda
    else
      echo cuda-legacy
    fi
  elif [[ -e /dev/kfd ]] || command -v rocminfo >/dev/null 2>&1; then
    echo rocm
  elif command -v xpu-smi >/dev/null 2>&1 || compgen -G "/sys/class/drm/card*/device/driver/module/drivers/pci:xe" >/dev/null ||
    { command -v lspci >/dev/null 2>&1 && lspci | grep -Eiq 'VGA.*Intel.*(Arc|Battlemage|Alchemist)'; }; then
    echo xpu
  else
    echo cuda
  fi
}

if [[ -z "$backend" ]]; then
  backend="$(detect_backend)"
  say "Detected PyTorch build: $backend (override with --cuda, --cuda-legacy, --rocm, --xpu or --cpu)"
elif [[ "$(uname -s)" == Darwin ]]; then
  backend=macos
fi
[[ "$backend" == macos || "$(uname -m)" == x86_64 ]] || die "PyTorch builds for this project exist for x86_64 Linux/Windows and Apple Silicon only."
if [[ "$backend" == cuda* ]] && ! command -v nvidia-smi >/dev/null 2>&1; then
  say "No NVIDIA driver found: installing the CUDA build anyway (--cpu installs the smaller CPU-only one)."
fi

# uv manages Python 3.12 (.python-version) and the packages.
if ! command -v uv >/dev/null 2>&1 && [[ -x "$HOME/.local/bin/uv" ]]; then
  export PATH="$HOME/.local/bin:$PATH"
fi
if ! command -v uv >/dev/null 2>&1; then
  if ((assume_yes == 0)); then
    read -r -p "uv (https://astral.sh/uv) is needed and not installed. Install it now? [Y/n] " answer
    [[ -z "$answer" || "$answer" =~ ^[Yy] ]] || die "Install uv yourself (https://astral.sh/uv), then run ./setup.sh again."
  fi
  command -v curl >/dev/null 2>&1 || die "curl is needed to install uv."
  curl -LsSf https://astral.sh/uv/install.sh | sh
  export PATH="$HOME/.local/bin:$PATH"
  command -v uv >/dev/null 2>&1 || die "uv was installed but is not on PATH; open a new terminal and run ./setup.sh again."
fi

say "Installing Python 3.12, PyTorch ($backend) and the dependencies into .venv (the first time takes a while)"
groups=(--no-default-groups --group "$backend")
((dev)) && groups+=(--group dev)
# --inexact keeps the packages extensions installed into the venv
uv sync --inexact "${quiet[@]}" "${groups[@]}"

say "Checking PyTorch"
.venv/bin/python - <<'EOF' || die "PyTorch does not import; see the error above."
from modules import rocm_libdrm

rocm_libdrm.preload()
import torch

if torch.cuda.is_available():
    kind = "ROCm" if torch.version.hip else "CUDA"
    names = ", ".join(torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count()))
    print(f"  torch {torch.__version__}, {kind}: {names}")
elif hasattr(torch, "xpu") and torch.xpu.is_available():
    print(f"  torch {torch.__version__}, Intel XPU: {torch.xpu.get_device_name(0)}")
elif torch.backends.mps.is_available():
    print(f"  torch {torch.__version__}, Apple MPS")
else:
    print(f"  torch {torch.__version__}: no GPU found, start with --skip-torch-cuda-test --always-cpu to run on the CPU")
EOF

lock_hash() {
  if command -v sha256sum >/dev/null 2>&1; then sha256sum uv.lock; else shasum -a 256 uv.lock; fi | cut -d' ' -f1
}
printf 'backend=%s\ndev=%s\nlock=%s\n' "$backend" "$dev" "$(lock_hash)" >"$MARKER"

say "Done. Start reForge with ./launch.sh (./launch.sh --help lists its options)."
