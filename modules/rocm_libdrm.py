"""Use the system's libdrm_amdgpu with ROCm PyTorch wheels.

The ROCm wheels bundle a libdrm_amdgpu that looks for its GPU name table at /opt/amdgpu/share/libdrm/amdgpu.ids.
On distributions that keep it in /usr/share/libdrm that file is missing, so every process that initialises the
GPU prints "(null): Success" to the console and the card shows up as "AMD Radeon Graphics". Loading the system
library first makes the wheel's libraries reuse it (same soname), which finds the table. Call before importing torch.
"""

import ctypes
import ctypes.util
import importlib.util
import os
import sys


def preload():
    if not sys.platform.startswith("linux") or os.environ.get("REFORGE_BUNDLED_LIBDRM") == "1":
        return
    try:
        spec = importlib.util.find_spec("torch")
    except (ImportError, ValueError):
        return
    try:
        if spec is None or not spec.submodule_search_locations:
            return
        torch_lib = os.path.join(next(iter(spec.submodule_search_locations)), "lib")
        if not os.path.exists(os.path.join(torch_lib, "libdrm_amdgpu.so.1")):
            return  # not a ROCm build
        system = ctypes.util.find_library("drm_amdgpu")
        if system:
            ctypes.CDLL(system, mode=ctypes.RTLD_GLOBAL)
    except OSError:
        pass  # no usable system library: keep the bundled one (only the console line and GPU name differ)
