# Advanced install

What the launcher (`modules/launch_utils.py`) installs and how to change it. For the basic install, see the README.

## uv and `.venv`

`setup.sh` / `setup.bat` create `.venv` with uv (`uv sync --inexact`): Python 3.12 from `.python-version`, the packages
pinned in `uv.lock` (generated from `pyproject.toml`, whose dependencies match `requirements_versions.txt`), and one
PyTorch build from the dependency groups `cuda`, `cuda-legacy`, `rocm`, `xpu`, `macos` or `cpu`. The chosen build and
a hash of `uv.lock` are kept in `.venv/.reforge-setup`; `launch.sh` / `launch.bat` run setup again when the hash
differs, and `--inexact` keeps packages that extensions installed.

In that venv torch is already installed, so `TORCH_COMMAND` and `TORCH_INDEX_URL` below only apply after
`--reinstall-torch` or to a venv you made yourself. To change the build, run setup with another option
(`./setup.sh --cuda-legacy`). `run_pip` (used by the launcher and by extension installers) runs `uv pip` with the
installed torch, torchvision and `requirements_versions.txt` as constraints, and the PyTorch index of the installed
build as an extra index; `SD_WEBUI_NO_UV=1` goes back to `python -m pip`.

After the first start that passes it, the install check (requirements, GPU test, every extension's `install.py`) is
skipped while Python, `uv.lock`, the requirement files, the venv's package set, the install options
(`--xformers`, `--use-ipex`, ...) and each extension's revision and installer files stay the same. The fingerprint is
in `tmp/prepare_environment.stamp`; `SD_WEBUI_FULL_PREPARE=1`, `--reinstall-torch` or `--update-all-extensions` run
the full check.

## Python

- `setup.sh` / `setup.bat` always use 3.12. The notes below are for a venv you make yourself.
- 3.12 is recommended, 3.11 also works. Outside 3.11 to 3.14 the launcher prints a warning (it does not stop), `--skip-python-version-check` hides it.
- On Linux, 3.13 and 3.14 also work, but numpy 1.26.4 (and pillow 10.4.0 on 3.14) have no wheels for them and are built from source, so you need gcc and the Python development headers. On 3.13 and 3.14 the launcher sets `CFLAGS=-Wno-error=incompatible-pointer-types` for that build.
- 3.15 is not supported yet: numpy stays at 1.26.4 (scipy for 3.15 needs numpy 2).
- Windows 7 is not supported: Python 3.11 does not run on it.

## Gradio and the venv

- The UI runs on Gradio 6.33.0 with gradio_client 2.7.2, FastAPI 0.168.0, Starlette 1.10.0, pydantic 2.14.4 with pydantic-core 2.50.5, tomlkit 0.14.0, httpx 0.29.0, huggingface_hub 2.7.0, transformers 5.27.1, safetensors 0.8.0, and diffusers 0.43.0, pinned in `requirements_versions.txt` (`gradio_rangeslider` for Gradio 6 is vendored under `modules_forge/packages/gradio_rangeslider`).
- On every start the launcher compares each pinned version of `requirements_versions.txt` with the installed one and runs `pip install -r requirements_versions.txt` when one differs. `--skip-install` skips that install.
- Existing Gradio 4.40.0 venvs (`main` / `dev` since 12-07-26) upgrade in place automatically on startup after `git pull`: `modules/launch_utils.py` removes legacy PyPI `gradio_rangeslider` (0.0.8, which pinned `gradio<5.0`) when installed and upgrades all pinned packages in `requirements_versions.txt` to Gradio 6.33.0 (`PIP_CONSTRAINT` also prevents extension `install.py` scripts from downgrading core versions). Installs coming from `main-pre-newbackend` (Gradio 3.41.2), or users switching back and forth between `main-pre-newbackend` and `main`/`dev`, should use a separate venv (`venv_dir` in `webui-user.sh` or `VENV_DIR` in `webui-user.bat`).
- At startup the version check prints a warning when the installed Gradio is not 6.33.0 (`--skip-version-check` hides it).

## torch

The launcher installs torch only when torch or torchvision are missing, or with `--reinstall-torch`. By default it runs:

    pip install torch==2.15.0 torchvision==0.29.2 --extra-index-url https://download.pytorch.org/whl/cu134

- The reforge_comfy backend needs torch 2.7 or newer (the minimum ComfyUI states at the commit in `comfy_upstream.txt`).
- The optimized CUDA kernels of comfy-kitchen need a CUDA 13.0 (cu130) or newer build. With an older CUDA build they are disabled and a warning is printed on every startup.
- NVIDIA GPUs older than the RTX 20 / GTX 16 series (Maxwell, Pascal, Volta): when every GPU reported by `nvidia-smi` has a compute capability below 7.5, and neither `TORCH_COMMAND` nor `TORCH_INDEX_URL` is set, the launcher installs `torch==2.14.1 torchvision==0.29.1` from the cu126 index instead, the last build that supports them. On that build the default xformers package is skipped (see below) and the comfy-kitchen CUDA kernels are disabled with the warning above.

## xformers

`--xformers` turns xformers on; without it (or `--force-enable-xformers`) the backend runs with xformers disabled. xformers is in `uv.lock` for the `cuda` build (xformers 0.0.36 with mslk 1.4.0 from the cu134 index) and the `rocm` build (mslk 1.3.0 from the rocm7.2 index), so `setup.sh` installs it with the rest. In a venv made another way, `--xformers` installs the build that matches the installed torch, and skips it with a message for other builds (CUDA 12.6, XPU, CPU, macOS) unless `XFORMERS_PACKAGE` names one. `--reinstall-xformers` installs it again.

- xformers is pure Python. Its kernels come from mslk, which is built for one torch version. On ROCm there is no mslk for torch 2.14 and its native kernels are for gfx942 (MI300) only, so reForge sets `MSLK_PYTHON_ONLY=1` and xformers runs its Triton kernel, which works on RDNA GPUs too.
- That Triton kernel takes head sizes 16, 32, 64, 128, 256 and 512. Attention with another head size (SD 1.5 uses 40, 80 and 160) runs the attention reForge would use without xformers, with an info line once per head size.
- Measured on an RX 6700 XT (gfx1031, ROCm 7.2, fp16): pytorch attention is about twice as fast as xformers at SDXL and Flux sizes (19 against 33 ms for SDXL's 4096 tokens), and xformers is faster than sub-quadratic attention, the backend's default on this GPU. SD 1.5 at 512x512 takes 2.95 s with `--xformers` (all its layers fall back) and with the default, and 3.77 s with `--attention-pytorch`.

## Another torch build (CUDA 11, older drivers)

Two environment variables change the torch install. Set them in `webui-user.bat` (`set NAME=value`) or `webui-user.sh` (`export NAME="value"`), and add `--reinstall-torch` if torch is already installed.

- `TORCH_INDEX_URL` replaces only the index of the default command: the version stays torch 2.15.0, so it only helps when that index has a 2.15.0 build.
- `TORCH_COMMAND` replaces the whole command. The launcher runs it as `python -m <TORCH_COMMAND>`, so it starts with `pip install`. For CUDA 11.8, or a driver too old for CUDA 13, use a cu118 or cu126 build of torch 2.7 or newer, for example:

      pip install torch==2.7.1 torchvision==0.22.1 --extra-index-url https://download.pytorch.org/whl/cu118

Setting either variable also turns off the automatic choice for GPUs older than Turing. With such a build:

- xformers is skipped unless `XFORMERS_PACKAGE` names a build that matches that torch.
- The comfy-kitchen CUDA kernels are disabled and the warning is printed on every startup, because the build is older than CUDA 13.0.

## Intel Arc (XPU) and DirectML

`--use-ipex` installs the PyTorch XPU build (`torch 2.15.0+xpu` from https://download.pytorch.org/whl/xpu, set `TORCH_INDEX_URL` or `TORCH_COMMAND` to change it) and the backend runs on the Intel GPU through the native XPU support of PyTorch, without intel-extension-for-pytorch. A venv that already has a CUDA torch needs `--reinstall-torch` once. It has not been tested on Intel hardware yet: if something fails, please open an issue with the console log.

DirectML is not supported by the reforge_comfy backend: use the `main-pre-newbackend` branch (`git checkout main-pre-newbackend`). `--directml` is ignored with a warning.

## Old `repositories/` folders

The launcher no longer clones or reads `repositories/stable-diffusion-stability-ai`, `generative-models`, `k-diffusion`, `BLIP` or `stable-diffusion-webui-assets`: what is still needed ships with the repository, and those five folders left by an older install can be deleted. Other folders under `repositories/` were created by extensions and still belong to them.
