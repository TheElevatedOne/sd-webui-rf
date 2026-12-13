import builtins
import importlib.util
import inspect
import json
import os
import re
import struct
import subprocess
import sys
import tempfile
import types
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read_text(rel_path):
    with open(os.path.join(ROOT, rel_path), encoding="utf-8") as f:
        return f.read()


def load_module(name, rel_path):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, rel_path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run_checks():
    checks = {}

    # 1. comfy_sync.py nofam-regex
    nofam = subprocess.run(
        [sys.executable, "-B", os.path.join(ROOT, "tools", "comfy_sync.py"), "nofam-regex"],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    pattern = nofam.stdout.strip()
    compiled = re.compile(pattern) if nofam.returncode == 0 and pattern else None
    checks["tools/comfy_sync.py nofam-regex emits valid regex with Flux2 and QwenImage"] = (
        nofam.returncode == 0
        and compiled is not None
        and bool(compiled.search("Flux2"))
        and bool(compiled.search("QwenImage"))
    )

    # 2. role_oracle.ram_guard fallback via psutil when /proc/meminfo is missing
    role_oracle = load_module("role_oracle_tested", "tools/role_oracle.py")
    with tempfile.TemporaryDirectory() as tmp:
        st_path = os.path.join(tmp, "tiny.safetensors")
        hdr = json.dumps({"w": {"dtype": "F32", "shape": [4, 4], "data_offsets": [0, 64]}}).encode("utf-8")
        with open(st_path, "wb") as f:
            f.write(struct.pack("<Q", len(hdr)))
            f.write(hdr)
            f.write(b"\x00" * 64)

        real_open = builtins.open

        def fake_open(path, *args, **kwargs):
            if path == "/proc/meminfo":
                raise FileNotFoundError(path)
            return real_open(path, *args, **kwargs)

        fake_psutil = types.SimpleNamespace(
            virtual_memory=lambda: types.SimpleNamespace(available=16 * (2**30))
        )
        with mock.patch.object(builtins, "open", side_effect=fake_open), mock.patch.dict(sys.modules, {"psutil": fake_psutil}):
            res = role_oracle.ram_guard([st_path], margin_gb=4)
            too_high = False
            try:
                role_oracle.ram_guard([st_path], margin_gb=32)
            except SystemExit:
                too_high = True
    checks["role_oracle.ram_guard falls back to psutil when /proc/meminfo is absent"] = (
        res == {"estimado_gb": 0.0, "disponible_gb": 16.0} and too_high
    )

    # 3. Shell launchers syntax & content
    sh_scripts = ("webui-user.sh", "setup.sh", "launch.sh")
    syntax_ok = all(
        subprocess.run(["bash", "-n", os.path.join(ROOT, s)], cwd=ROOT).returncode == 0
        for s in sh_scripts
    )
    launch_sh = read_text("launch.sh")
    setup_sh = read_text("setup.sh")
    accel_false = subprocess.run(
        ["bash", "-c", 'ACCELERATE="False"; if [[ "${ACCELERATE}" == "True" ]]; then echo YES; else echo NO; fi'],
        capture_output=True,
        text=True,
    )
    checks["shell launchers pass bash -n, setup.sh installs with uv"] = (
        syntax_ok
        and not os.path.exists(os.path.join(ROOT, "webui.sh"))
        and "AUTOMATIC1111/stable-diffusion-webui.git" not in launch_sh
        and "pip install" not in launch_sh
        and "uv sync --inexact" in setup_sh
        and "/sys/class/kfd/kfd/topology/nodes" in launch_sh
        and '[[ "${ACCELERATE:-}" == True' in launch_sh
        and "tmp/restart" in launch_sh
        and accel_false.stdout.strip() == "NO"
    )

    # 4. macOS defaults (in launch.sh) & webui-user.sh
    user_sh = read_text("webui-user.sh")
    checks["launch.sh carries the macOS defaults and webui-user.sh drops obsolete pins and flags"] = (
        not os.path.exists(os.path.join(ROOT, "webui-macos-env.sh"))
        and "PYTORCH_ENABLE_MPS_FALLBACK" in launch_sh
        and "--use-cpu interrogate" not in launch_sh
        and "TORCH_COMMAND" not in user_sh
        and "K_DIFFUSION_PACKAGE" not in user_sh
        and "GFPGAN_PACKAGE" not in user_sh
    )

    # 5. Windows launchers
    launch_bat = read_text("launch.bat")
    checks["webui-user.bat calls launch.bat, which keeps ACCELERATE and the restart loop"] = (
        'launch.bat" %*' in read_text("webui-user.bat")
        and 'if /i "%ACCELERATE%"=="True"' in launch_bat
        and "accelerate.exe launch --num_cpu_threads_per_process=6 launch.py" in launch_bat
        and "if exist tmp\\restart (" in launch_bat
        and "uv sync --inexact" in read_text("setup.bat")
    )

    # 6. modules/launch_utils.py
    sys.path.insert(0, ROOT)
    launch_utils = load_module("launch_utils_tested", "modules/launch_utils.py")
    vc_src = inspect.getsource(launch_utils.version_check)
    pyv_src = inspect.getsource(launch_utils.check_python_version)
    prep_src = inspect.getsource(launch_utils.prepare_environment)
    checks["launch_utils.py updates version_check repo, drops v1.0.0-pre link, keeps xpu index-url, widens CFLAGS to 3.13"] = (
        "Panchovix/stable-diffusion-webui-reForge/branches/main" in vc_src
        and "AUTOMATIC1111/stable-diffusion-webui/branches/master" not in vc_src
        and "v1.0.0-pre" not in pyv_src
        and "--index-url {torch_index_url}" in prep_src
        and "sys.version_info >= (3, 13)" in prep_src
    )

    # 7. modules/errors.py version floor
    errors = load_module("errors_tested", "modules/errors.py")
    warned_versions = []
    with mock.patch.object(errors, "print_error_explanation", side_effect=warned_versions.append):
        for ver in ("2.6.0", "2.7.0", "2.15.0"):
            with mock.patch.dict(
                sys.modules,
                {
                    "modules": types.SimpleNamespace(shared=types.SimpleNamespace(xformers_available=False)),
                    "modules.shared": types.SimpleNamespace(xformers_available=False),
                    "torch": types.SimpleNamespace(__version__=ver),
                    "gradio": types.SimpleNamespace(__version__="6.33.0"),
                },
                clear=False,
            ):
                errors.check_versions()
    checks["errors.check_versions enforces torch >= 2.7.0 without false positives"] = (
        len(warned_versions) == 1 and "2.7.0" in warned_versions[0]
    )

    # 8. test/test_extras.py endpoints
    extras = load_module("test_extras_tested", "test/test_extras.py")
    posted_urls = []
    with mock.patch.object(
        extras.requests,
        "post",
        side_effect=lambda url, **kw: (posted_urls.append(url), types.SimpleNamespace(status_code=200))[1],
    ):
        extras.test_png_info_performed("http://localhost:7860", "abc")
        extras.test_interrogate_performed("http://localhost:7860", "abc")
    checks["test/test_extras.py calls /sdapi/v1/png-info and /sdapi/v1/interrogate"] = (
        posted_urls == ["http://localhost:7860/sdapi/v1/png-info", "http://localhost:7860/sdapi/v1/interrogate"]
    )

    # 9. pyproject.toml (uv) carries the core backend packages and the pins of requirements_versions.txt
    import re as _re
    import tomllib
    deps = tomllib.loads(read_text("pyproject.toml"))["project"]["dependencies"]
    dep_names = {_re.split(r"[=<>!~;\[ @]", d, maxsplit=1)[0].lower().replace("_", "-") for d in deps}
    expected_reqs = {"setuptools", "pillow", "numpy", "gradio", "comfy-aimdo", "comfy-kitchen", "spandrel", "gguf", "av"}
    pinned = [line.split("#")[0].strip() for line in read_text("requirements_versions.txt").splitlines()]
    pinned = [p for p in pinned if "==" in p and ";" not in p]
    checks["pyproject.toml includes core backend packages and the requirements_versions.txt pins"] = (
        expected_reqs.issubset(dep_names)
        and all(p in deps or p.split("==")[0].lower() in ("dynamicprompts", "zipunicode") or any(d.lower().startswith(p.split("==")[0].lower() + "[") for d in deps) for p in pinned)
    )

    # 9b. requirements_versions.txt constraint compatibility
    import importlib.metadata
    from packaging.requirements import Requirement
    from packaging.specifiers import SpecifierSet
    from packaging.utils import canonicalize_name
    from packaging.version import parse as parse_version

    pinned_reqs = {}
    exact_pins = {}
    for raw_line in read_text("requirements_versions.txt").splitlines():
        line = raw_line.partition("#")[0].strip()
        if not line:
            continue
        req = Requirement(line)
        if req.marker is not None and not req.marker.evaluate():
            continue
        cname = canonicalize_name(req.name)
        pinned_reqs[cname] = req
        exact = [s.version for s in req.specifier if s.operator == "=="]
        if exact:
            exact_pins[cname] = exact[0]

    pin_conflicts = []
    for cname in pinned_reqs:
        try:
            dist = importlib.metadata.distribution(cname)
        except importlib.metadata.PackageNotFoundError:
            continue
        if cname in exact_pins and parse_version(dist.version) != parse_version(exact_pins[cname]):
            continue
        for dep_str in dist.requires or []:
            dep = Requirement(dep_str)
            if dep.marker is not None and not (
                dep.marker.evaluate({"extra": ""}) or dep.marker.evaluate({"extra": "torch"})
            ):
                continue
            dep_name = canonicalize_name(dep.name)
            if dep_name in exact_pins and not dep.specifier.contains(exact_pins[dep_name], prereleases=True):
                pin_conflicts.append(
                    f"{cname}=={dist.version} requires {dep} vs pinned {dep_name}=={exact_pins[dep_name]}"
                )

    checks["requirements_versions.txt pins have no internal or extra=='torch' conflicts (including accelerate for transformers/diffusers)"] = (
        "accelerate" in exact_pins
        and SpecifierSet(">=0.31.0").contains(exact_pins["accelerate"], prereleases=True)
        and pin_conflicts == []
    )

    def _pins_for_py(py_ver):
        out = {}
        for raw_line in read_text("requirements_versions.txt").splitlines():
            line = raw_line.partition("#")[0].strip()
            if not line:
                continue
            req = Requirement(line)
            if req.marker is not None and not req.marker.evaluate({"python_version": py_ver}):
                continue
            exact = [s.version for s in req.specifier if s.operator == "=="]
            if exact:
                out[canonicalize_name(req.name)] = exact[0]
        return out

    pins_312 = _pins_for_py("3.12")
    pins_313 = _pins_for_py("3.13")
    pins_314 = _pins_for_py("3.14")
    checks["requirements_versions.txt selects numpy 1.26.4/blendmodes 2024.1.1/pillow 10.4.0 on <3.13 and numpy 2.3.5/blendmodes 2025/pillow 11.3.0 on >=3.13"] = (
        pins_312.get("numpy") == "1.26.4"
        and pins_312.get("blendmodes") == "2024.1.1"
        and pins_312.get("pillow") == "10.4.0"
        and pins_313.get("numpy") == "2.3.5"
        and pins_313.get("blendmodes") == "2025"
        and pins_313.get("pillow") == "11.3.0"
        and pins_314.get("numpy") == "2.3.5"
        and pins_314.get("blendmodes") == "2025"
        and pins_314.get("pillow") == "11.3.0"
    )

    # 9c. launch_utils Python >=3.13 numpy self-heal & gpu_check stderr surfacing
    ok_check, err_check = launch_utils.run_python_check("import sys; sys.stderr.write('OverflowError: longdouble\\n'); sys.exit(1)")
    pip_calls = []

    def _fake_meta_ver(pkg):
        if pkg == "numpy":
            return "1.26.4"
        if pkg == "blendmodes":
            return "2024.1.1"
        if pkg == "Pillow":
            return "10.4.0"
        raise importlib.metadata.PackageNotFoundError(pkg)

    with (
        mock.patch.object(launch_utils, "sys", types.SimpleNamespace(version_info=(3, 13, 16), stderr=sys.stderr, version=sys.version)),
        mock.patch.object(launch_utils, "args", types.SimpleNamespace(**{**vars(launch_utils.args), "skip_install": False})),
        mock.patch.object(launch_utils.importlib.metadata, "version", side_effect=_fake_meta_ver),
        mock.patch.object(launch_utils, "run_pip", side_effect=lambda cmd, desc=None, **kw: pip_calls.append(cmd)),
    ):
        launch_utils._heal_python313_numpy()

    pip_calls_312 = []
    with (
        mock.patch.object(launch_utils, "sys", types.SimpleNamespace(version_info=(3, 12, 8), stderr=sys.stderr, version=sys.version)),
        mock.patch.object(launch_utils, "args", types.SimpleNamespace(**{**vars(launch_utils.args), "skip_install": False})),
        mock.patch.object(launch_utils.importlib.metadata, "version", side_effect=_fake_meta_ver),
        mock.patch.object(launch_utils, "run_pip", side_effect=lambda cmd, desc=None, **kw: pip_calls_312.append(cmd)),
    ):
        launch_utils._heal_python313_numpy()

    gpu_exc_msg = ""
    with (
        mock.patch.object(launch_utils, "_heal_python313_numpy"),
        mock.patch.object(launch_utils, "is_installed", return_value=True),
        mock.patch.object(launch_utils, "args", types.SimpleNamespace(**{**vars(launch_utils.args), "reinstall_torch": False, "skip_torch_cuda_test": False, "skip_python_version_check": True, "use_ipex": False})),
        mock.patch.object(launch_utils, "run_python_check", return_value=(False, "OverflowError: cannot convert longdouble infinity to integer")),
    ):
        try:
            launch_utils.prepare_environment()
        except RuntimeError as exc:
            gpu_exc_msg = str(exc)

    checks["launch_utils self-heals broken numpy<2 on Python >=3.13 and surfaces subprocess stderr in GPU check"] = (
        not ok_check
        and "OverflowError: longdouble" in err_check
        and pip_calls == ["install numpy==2.3.5 blendmodes==2025 pillow==11.3.0"]
        and pip_calls_312 == []
        and "Torch is not able to use GPU" in gpu_exc_msg
        and "OverflowError: cannot convert longdouble infinity to integer" in gpu_exc_msg
    )

    # 10. CI workflows & pyproject.toml
    warn_wf = read_text(".github/workflows/warns_merge_master.yml")
    test_wf = read_text(".github/workflows/run_tests.yaml")
    pyproject = read_text("pyproject.toml")
    checks["CI workflows target main/Python 3.12 CPU suite and pyproject targets py311"] = (
        "- main" in warn_wf
        and "master" not in warn_wf
        and '"3.12"' in test_wf
        and "comfy_sync.py check" in test_wf
        and 'target-version = "py311"' in pyproject
    )

    return checks


def main():
    checks = run_checks()
    for name, ok in checks.items():
        print("ok  " if ok else "FAIL", name)
    print("OK" if all(checks.values()) else "FAIL")
    return 0 if all(checks.values()) else 1


def test_launchers_and_tools():
    result = subprocess.run([sys.executable, "-I", "-B", __file__], cwd=ROOT, env=dict(os.environ, CUDA_VISIBLE_DEVICES=""), capture_output=True, text=True)
    assert result.returncode == 0 and result.stdout.strip().splitlines()[-1:] == ["OK"], result.stdout + result.stderr


if __name__ == "__main__":
    sys.exit(main())
