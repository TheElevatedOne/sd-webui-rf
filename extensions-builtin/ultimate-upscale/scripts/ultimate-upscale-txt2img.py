"""Ultimate SD Upscale as a txt2img accordion next to "Hires. fix".

Every generated image (after hires fix, if that is on too) is upscaled and redrawn tile by tile with
the extension's own USDU code, using the image's own prompt, seed and sampler. The result replaces
the image before it is saved, so it shows up in the gallery and output folder like a hires fix result.
"""

import gradio as gr

from modules import scripts, shared
from modules.processing import StableDiffusionProcessingImg2Img
from modules.ui_components import InputAccordion

REDRAW_MODES = ["Linear", "Chess", "None"]
SEAMS_FIX_TYPES = ["None", "Band pass", "Half tile offset pass", "Half tile offset pass + intersections"]


def _usdu_script():
    """The extension's img2img script instance (owns USDUpscaler and the tiling logic)."""
    for data in scripts.scripts_data:
        if data.path.endswith("ultimate-upscale.py"):
            return data.script_class()
    raise RuntimeError("Ultimate SD upscale script (ultimate-upscale.py) is not loaded")


def _upscaler_names():
    return [x.name for x in shared.sd_upscalers]


def _default_upscaler():
    names = _upscaler_names()
    for wanted in ("UltraSharp", "R-ESRGAN 4x+", "ESRGAN_4x", "Lanczos"):
        for name in names:
            if wanted.lower() in name.lower():
                return name
    return names[0] if names else None


class UltimateUpscaleTxt2Img(scripts.Script):
    section = "accordions"
    create_group = False
    sorting_priority = 1  # right after Hires. fix / Refiner

    def title(self):
        return "Ultimate SD upscale (txt2img)"

    def show(self, is_img2img):
        return scripts.AlwaysVisible if not is_img2img else False

    def ui(self, is_img2img):
        with InputAccordion(False, label="Ultimate SD upscale", elem_id=self.elem_id("enable")) as enabled:
            with gr.Row():
                upscaler = gr.Dropdown(label="Upscaler", choices=_upscaler_names(), value=_default_upscaler(), elem_id=self.elem_id("upscaler"))
                scale = gr.Slider(label="Upscale by", minimum=1.0, maximum=4.0, step=0.05, value=2.0, elem_id=self.elem_id("scale"))
            with gr.Row():
                steps = gr.Slider(label="Steps (0 = same as generation)", minimum=0, maximum=150, step=1, value=0, elem_id=self.elem_id("steps"))
                denoise = gr.Slider(label="Denoising strength", minimum=0.0, maximum=1.0, step=0.01, value=0.35, elem_id=self.elem_id("denoise"))
            with gr.Row():
                tile_size = gr.Slider(label="Tile size (0 = 512 for SD 1.x/2.x, 1024 for newer models)", minimum=0, maximum=2048, step=64, value=0, elem_id=self.elem_id("tile_size"))
                padding = gr.Slider(label="Padding", minimum=0, maximum=256, step=1, value=32, elem_id=self.elem_id("padding"))
                mask_blur = gr.Slider(label="Mask blur", minimum=0, maximum=64, step=1, value=8, elem_id=self.elem_id("mask_blur"))
            with gr.Row():
                redraw_mode = gr.Dropdown(label="Redraw type", choices=REDRAW_MODES, value="Chess", elem_id=self.elem_id("redraw_mode"))
                seams_fix_type = gr.Dropdown(label="Seams fix", choices=SEAMS_FIX_TYPES, value="None", elem_id=self.elem_id("seams_fix_type"))
                seams_fix_denoise = gr.Slider(label="Seams fix denoise", minimum=0.0, maximum=1.0, step=0.01, value=0.35, elem_id=self.elem_id("seams_fix_denoise"))

        self.infotext_fields = [
            (enabled, lambda d: "USDU upscaler" in d),
            (upscaler, "USDU upscaler"),
            (scale, "USDU upscale by"),
            (steps, "USDU steps"),
            (denoise, "USDU denoising strength"),
            (tile_size, "USDU tile size"),
            (redraw_mode, "USDU redraw"),
            (seams_fix_type, "USDU seams fix"),
        ]
        self.paste_field_names = [name for _, name in self.infotext_fields if isinstance(name, str)]
        return [enabled, upscaler, scale, steps, denoise, tile_size, padding, mask_blur, redraw_mode, seams_fix_type, seams_fix_denoise]

    def process(self, p, enabled, upscaler, scale, steps, denoise, tile_size, padding, mask_blur, redraw_mode, seams_fix_type, seams_fix_denoise):
        if getattr(p, "_usdu_inner", False) or not enabled:
            return
        p.extra_generation_params.update({
            "USDU upscaler": upscaler,
            "USDU upscale by": scale,
            "USDU steps": steps,
            "USDU denoising strength": denoise,
            "USDU tile size": tile_size,
            "USDU redraw": redraw_mode,
            "USDU seams fix": seams_fix_type,
        })

    def postprocess_image(self, p, pp, enabled, upscaler, scale, steps, denoise, tile_size, padding, mask_blur, redraw_mode, seams_fix_type, seams_fix_denoise):
        if getattr(p, "_usdu_inner", False) or not enabled or shared.state.interrupted or shared.state.skipped:
            return

        names = _upscaler_names()
        upscaler_index = names.index(upscaler) if upscaler in names else names.index(_default_upscaler())
        if tile_size <= 0:
            # SD 1.x / 2.x were trained at 512-768, every newer family (SDXL, SD3, Flux, Anima, ...) at 1024
            sd = shared.sd_model
            tile_size = 512 if (getattr(sd, "is_sd1", False) or getattr(sd, "is_sd2", False)) else 1024

        i = getattr(p, "batch_index", 0)
        image = pp.image
        p2 = StableDiffusionProcessingImg2Img(
            sd_model=p.sd_model,
            outpath_samples=p.outpath_samples,
            outpath_grids=p.outpath_grids,
            prompt=p.prompts[i],
            negative_prompt=p.negative_prompts[i],
            seed=p.seeds[i],
            subseed=p.subseeds[i],
            subseed_strength=p.subseed_strength,
            sampler_name=p.sampler_name,
            scheduler=getattr(p, "scheduler", None),
            batch_size=1,
            n_iter=1,
            steps=int(steps) or p.steps,
            cfg_scale=p.cfg_scale,
            width=image.width,
            height=image.height,
            init_images=[image],
            denoising_strength=denoise,
            override_settings=dict(p.override_settings or {}),
            do_not_save_samples=True,
            do_not_save_grid=True,
        )
        # tiles get no other scripts (ControlNet, this one, ...), just the prompt incl. its LoRAs
        p2.scripts = scripts.ScriptRunner()
        p2.script_args = []
        p2._usdu_inner = True

        # USDU calls state.begin()/end() as if it were the whole job; inside a txt2img run that would
        # reset the outer job's progress/interrupt state, so make them no-ops for the duration
        state = shared.state
        begin, end = state.begin, state.end
        # USDU sets job_count to its tile count; the outer batch's progress comes back afterwards
        job_count, job_no = state.job_count, state.job_no
        state.begin = lambda *a, **k: None
        state.end = lambda *a, **k: None
        try:
            processed = _usdu_script().run(
                p2, None,
                tile_size, tile_size, mask_blur, padding,
                64, seams_fix_denoise, 16,                 # seams fix width / denoise / padding
                upscaler_index, False,                     # upscaler, save each redraw step
                REDRAW_MODES.index(redraw_mode), False,    # redraw mode, save seams fix step
                4, SEAMS_FIX_TYPES.index(seams_fix_type),  # seams fix mask blur, type
                2, 0, 0, scale,                            # target size: scale from image size
            )
        finally:
            state.begin, state.end = begin, end
            state.job_count, state.job_no = job_count, job_no
        if processed.images:
            pp.image = processed.images[-1]  # last pass (after seams fix, if any)
