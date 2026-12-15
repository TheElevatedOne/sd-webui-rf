"""Merge LoRAs into a checkpoint (the Merger tab's "LoRA into checkpoint"), like kohya-ss' merge_lora.

The checkpoint is loaded on its own (the model the webui has loaded is not touched), each LoRA is applied with
the backend's own key mapping, so every format the Lora extension can load works here too, and the patched
weights are written out as a normal checkpoint.
"""

from __future__ import annotations

import html
import json
import os

import torch

from modules import model_dirs, sd_models, shared

LORA_ROWS = 4
PRECISIONS = ["fp16", "bf16", "fp32", "Same as checkpoint"]
_DTYPES = {"fp16": torch.float16, "bf16": torch.bfloat16, "fp32": torch.float32}
_LORA_EXTENSIONS = (".safetensors", ".pt", ".ckpt")


def lora_files() -> dict[str, str]:
    """name -> path for every LoRA the webui can see, names as the Lora tab shows them"""
    files = {}
    for root in model_dirs.lora_dirs():
        if not os.path.isdir(root):
            continue
        for path in shared.walk_files(root, allowed_extensions=list(_LORA_EXTENSIONS)):
            name = os.path.splitext(os.path.relpath(path, root))[0].replace("\\", "/")
            files.setdefault(name, path)
    return dict(sorted(files.items(), key=lambda kv: kv[0].lower()))


def lora_choices() -> list[str]:
    return ["None", *lora_files()]


def _output_path(name: str, checkpoint_info) -> str:
    ckpt_dir = shared.cmd_opts.ckpt_dir or sd_models.model_path
    name = name.strip()
    if not name:
        name = f"{checkpoint_info.model_name}-lora"
    if not name.lower().endswith(".safetensors"):
        name += ".safetensors"
    path = os.path.join(ckpt_dir, name)
    stem, ext = os.path.splitext(path)
    n = 1
    while os.path.exists(path):
        n += 1
        path = f"{stem}-{n}{ext}"
    return path


def _bake(patcher, device) -> int:
    """write the patcher's LoRA patches into its model's weights (kept on the CPU); returns how many weights changed"""
    import comfy.utils

    keys = list(patcher.patches)
    for i, key in enumerate(keys):
        if shared.state.interrupted:
            raise RuntimeError("Interrupted")
        weight = patcher.patch_weight_to_device(key, device_to=device, return_weight=True)
        comfy.utils.set_attr_param(patcher.model, key, weight.to("cpu"))
        shared.state.sampling_step = i + 1
    patcher.patches.clear()
    return len(keys)


_SAFETENSORS_DTYPES = {"F16": torch.float16, "BF16": torch.bfloat16, "F32": torch.float32, "F64": torch.float64}


def _source_dtypes_and_extras(filename: str, saved_keys) -> tuple[dict, dict]:
    """the source's dtype per key, and its tensors the backend doesn't keep (schedule buffers and the like)"""
    import comfy.utils

    def wanted(key):
        return key not in saved_keys and not key.startswith("model_ema.")

    try:
        if filename.lower().endswith(".safetensors"):
            from safetensors import safe_open

            with safe_open(filename, framework="pt", device="cpu") as f:
                keys = list(f.keys())
                dtypes = {key: _SAFETENSORS_DTYPES.get(f.get_slice(key).get_dtype()) for key in keys}
                return dtypes, {key: f.get_tensor(key) for key in keys if wanted(key)}
        sd = comfy.utils.load_torch_file(filename, safe_load=True)
        return {key: t.dtype for key, t in sd.items()}, {key: t for key, t in sd.items() if wanted(key)}
    except Exception as e:  # noqa: BLE001 - the merge still works without them
        print(f"LoRA merge: could not read {filename} again ({e}); saving in the chosen precision only")
        return {}, {}


def merge(checkpoint_title, *values):
    """values: LORA_ROWS x (lora name, UNet weight, text encoder weight), then output name, precision"""
    import gradio as gr
    import comfy.model_management as mm
    import comfy.sd
    import comfy.utils

    rows = [values[i * 3:i * 3 + 3] for i in range(LORA_ROWS)]
    output_name, precision = values[LORA_ROWS * 3:LORA_ROWS * 3 + 2]

    def done(message):
        return [gr.update(choices=sd_models.checkpoint_tiles()), message]

    checkpoint_info = sd_models.get_closet_checkpoint_match(checkpoint_title) if checkpoint_title else None
    if checkpoint_info is None:
        return done("Pick the checkpoint to merge into.")
    files = lora_files()
    loras = [(name, files.get(name), float(unet), float(te)) for name, unet, te in rows if name and name != "None"]
    missing = [name for name, path, _, _ in loras if not path]
    if missing:
        return done("LoRA not found: " + html.escape(", ".join(missing)))
    if not loras:
        return done("Pick at least one LoRA.")

    shared.state.textinfo = f"Loading {checkpoint_info.model_name}"
    print(f"LoRA merge: loading {checkpoint_info.filename}")
    model, clip, vae = comfy.sd.load_checkpoint_guess_config(checkpoint_info.filename, output_vae=True, output_clip=True)[:3]

    for name, path, unet, te in loras:
        shared.state.textinfo = f"Applying {name}"
        lora_sd, lora_metadata = comfy.utils.load_torch_file(path, safe_load=True, return_metadata=True)
        model, clip = comfy.sd.load_lora_for_models(model, clip, lora_sd, unet, te, lora_metadata)
        print(f"LoRA merge: {name} (UNet {unet:g}, text encoder {te:g})")
        del lora_sd

    device = mm.get_torch_device()
    shared.state.textinfo = "Merging weights"
    shared.state.sampling_steps = len(model.patches) + (len(clip.patcher.patches) if clip is not None else 0)
    changed = _bake(model, device)
    clip_sd = None
    if clip is not None:
        changed += _bake(clip.patcher, device)
        clip_sd = clip.cond_stage_model.state_dict()
        clip_sd.update(clip.tokenizer.state_dict())
    mm.soft_empty_cache()

    unet_sd = model.model.diffusion_model.state_dict()
    sd = model.model.state_dict_for_saving(unet_sd, clip_sd, vae.get_sd() if vae is not None else None)
    # the source's own dtypes: "Same as checkpoint" keeps them, and the VAE always does (an fp16 SDXL VAE gives NaNs)
    source_dtypes, extras = _source_dtypes_and_extras(checkpoint_info.filename, set(sd))
    dtype = _DTYPES.get(precision)
    for key, tensor in sd.items():
        if tensor.is_floating_point():
            if key.startswith("first_stage_model.") or dtype is None:
                tensor = tensor.to(source_dtypes.get(key) or tensor.dtype)
            else:
                tensor = tensor.to(dtype)
        sd[key] = tensor.contiguous()
    sd.update({key: tensor.contiguous() for key, tensor in extras.items()})

    metadata = dict(sd_models.read_metadata_from_safetensors(checkpoint_info.filename) or {}) if checkpoint_info.filename.endswith(".safetensors") else {}
    metadata = {k: v if isinstance(v, str) else json.dumps(v) for k, v in metadata.items()}
    metadata["sd_merged_loras"] = json.dumps([{"name": name, "unet": unet, "text_encoder": te} for name, _, unet, te in loras])
    metadata["sd_merged_into"] = checkpoint_info.name_for_extra

    path = _output_path(output_name or "", checkpoint_info)
    shared.state.textinfo = "Saving"
    print(f"LoRA merge: saving {path}")
    comfy.utils.save_torch_file(sd, path, metadata=metadata)
    del sd, model, clip, vae
    sd_models.list_models()
    print(f"LoRA merge: {changed} weights changed, saved {path}")
    return done(f"Saved <b>{html.escape(os.path.basename(path))}</b> ({changed} weights changed) to {html.escape(os.path.dirname(path))}")
