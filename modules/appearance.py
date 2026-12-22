"""Modern theme and the Appearance settings: colour scheme, accent and base colours, corners, text size and icons.

The theme is built from Gradio's CSS variables (--primary-50 .. --primary-950, --neutral-50 .. --neutral-950,
--radius-xxs .. --radius-xxl). javascript/appearance.js overrides them in one <style>, so a change in Settings shows
after Apply settings without reloading the UI. "System" takes the colours from the browser's system colours (Canvas,
CanvasText, AccentColor), which follow the desktop's light or dark setting and, in Firefox, its GTK theme.
"""

import inspect
import json

import gradio as gr

SCHEMES = ["System", "Light", "Dark"]
ACCENTS = ["System", "Orange", "Amber", "Red", "Rose", "Pink", "Fuchsia", "Purple", "Violet", "Indigo", "Blue", "Sky",
           "Cyan", "Teal", "Emerald", "Green", "Lime"]
BASES = ["System", "Slate", "Gray", "Zinc", "Neutral", "Stone"]
# --radius-xxs .. --radius-xxl for each choice ("Rounded" is Gradio's own scale)
CORNERS = {
    "Square": [0, 0, 0, 0, 0, 0, 0],
    "Slightly rounded": [1, 2, 3, 4, 6, 8, 10],
    "Rounded": [1, 2, 4, 6, 8, 12, 22],
    "Very rounded": [2, 4, 8, 12, 16, 22, 30],
}
TEXT_SIZES = {"Small": 0.92, "Normal": 1.0, "Large": 1.1}
ICONS = ["Icons", "Emoji"]
# where the browser has no AccentColor (Chromium), "System" uses this palette
SYSTEM_ACCENT_FALLBACK = "Orange"
_SHADES = ["50", "100", "200", "300", "400", "500", "600", "700", "800", "900", "950"]

# local fonts only: the page makes no request to a font CDN, and system-ui is the desktop's own UI font
FONT = ["system-ui", "-apple-system", "Segoe UI", "Cantarell", "Noto Sans", "Ubuntu", "Roboto", "Helvetica Neue", "Arial", "sans-serif"]
FONT_MONO = ["ui-monospace", "JetBrains Mono", "Cascadia Mono", "Source Code Pro", "Menlo", "Consolas", "DejaVu Sans Mono", "monospace"]


def palettes():
    """Colour name -> {"50": "#...", ..., "950": "#..."} from Gradio's own palettes."""
    names = [n for n in ACCENTS + BASES if n != "System"]
    return {name: {shade: getattr(getattr(gr.themes.colors, name.lower()), f"c{shade}") for shade in _SHADES} for name in names}


def build_modern_theme():
    theme = gr.themes.Base(
        primary_hue=gr.themes.colors.orange,
        secondary_hue=gr.themes.colors.orange,
        neutral_hue=gr.themes.colors.zinc,
        radius_size=gr.themes.sizes.radius_none,
        spacing_size=gr.themes.sizes.spacing_md,
        text_size=gr.themes.sizes.text_md,
        font=FONT,
        font_mono=FONT_MONO,
    )
    values = dict(
        # page, panels and fields: three layers told apart by tone, a 1px border and soft shadows
        body_background_fill="*neutral_100",
        body_background_fill_dark="*neutral_950",
        body_text_color="*neutral_900",
        body_text_color_dark="*neutral_100",
        body_text_color_subdued="*neutral_500",
        body_text_color_subdued_dark="*neutral_400",
        background_fill_primary="*neutral_50",
        background_fill_primary_dark="*neutral_900",
        background_fill_secondary="*neutral_100",
        background_fill_secondary_dark="*neutral_950",
        border_color_primary="*neutral_200",
        border_color_primary_dark="*neutral_800",
        border_color_accent="*primary_500",
        border_color_accent_dark="*primary_500",
        color_accent="*primary_500",
        color_accent_soft="*primary_100",
        color_accent_soft_dark="*neutral_800",
        link_text_color="*primary_600",
        link_text_color_dark="*primary_400",
        link_text_color_hover="*primary_700",
        link_text_color_hover_dark="*primary_300",
        # soft depth: raised buttons and panels, sunken fields
        shadow_drop="0 1px 2px color-mix(in srgb, black 14%, transparent)",
        shadow_drop_lg="0 2px 6px color-mix(in srgb, black 16%, transparent), 0 1px 2px color-mix(in srgb, black 10%, transparent)",
        shadow_inset="inset 0 1px 2px color-mix(in srgb, black 10%, transparent)",
        shadow_spread="2px",
        block_background_fill="*neutral_50",
        block_background_fill_dark="*neutral_900",
        block_border_color="*neutral_200",
        block_border_color_dark="*neutral_800",
        block_border_width="1px",
        block_shadow="0 1px 3px color-mix(in srgb, black 8%, transparent), 0 1px 2px color-mix(in srgb, black 5%, transparent)",
        block_shadow_dark="0 1px 3px color-mix(in srgb, black 40%, transparent), 0 1px 2px color-mix(in srgb, black 25%, transparent)",
        block_radius="*radius_md",
        block_label_background_fill="*neutral_50",
        block_label_background_fill_dark="*neutral_900",
        block_label_text_color="*neutral_500",
        block_label_text_color_dark="*neutral_400",
        block_label_text_weight="500",
        block_label_text_size="*text_sm",
        block_title_text_color="*neutral_600",
        block_title_text_color_dark="*neutral_300",
        block_title_text_weight="500",
        block_title_text_size="*text_sm",
        block_info_text_color="*neutral_500",
        block_info_text_color_dark="*neutral_400",
        panel_background_fill="*neutral_50",
        panel_background_fill_dark="*neutral_900",
        panel_border_color="*neutral_200",
        panel_border_color_dark="*neutral_800",
        input_background_fill="*neutral_100",
        input_background_fill_dark="*neutral_950",
        input_background_fill_focus="*neutral_50",
        input_background_fill_focus_dark="*neutral_950",
        input_background_fill_hover="*neutral_100",
        input_background_fill_hover_dark="*neutral_950",
        input_border_color="*neutral_200",
        input_border_color_dark="*neutral_800",
        input_border_color_hover="*neutral_300",
        input_border_color_hover_dark="*neutral_700",
        input_border_color_focus="*primary_500",
        input_border_color_focus_dark="*primary_500",
        input_border_width="1px",
        input_shadow="*shadow_inset",
        input_shadow_dark="inset 0 1px 2px color-mix(in srgb, black 35%, transparent)",
        input_shadow_focus="0 0 0 3px color-mix(in srgb, *primary_500 25%, transparent)",
        input_shadow_focus_dark="0 0 0 3px color-mix(in srgb, *primary_500 35%, transparent)",
        input_radius="*radius_sm",
        checkbox_background_color="*neutral_100",
        checkbox_background_color_dark="*neutral_950",
        checkbox_background_color_selected="*primary_600",
        checkbox_background_color_selected_dark="*primary_600",
        checkbox_border_color="*neutral_300",
        checkbox_border_color_dark="*neutral_700",
        checkbox_border_color_selected="*primary_600",
        checkbox_border_color_selected_dark="*primary_600",
        checkbox_border_color_focus="*primary_500",
        checkbox_border_color_focus_dark="*primary_500",
        checkbox_label_background_fill="*neutral_100",
        checkbox_label_background_fill_dark="*neutral_800",
        checkbox_label_background_fill_hover="*neutral_200",
        checkbox_label_background_fill_hover_dark="*neutral_700",
        checkbox_label_background_fill_selected="*primary_100",
        checkbox_label_background_fill_selected_dark="*neutral_800",
        checkbox_label_border_color="*neutral_200",
        checkbox_label_border_color_dark="*neutral_700",
        checkbox_label_shadow="*button_shadow",
        checkbox_shadow="*shadow_inset",
        slider_color="*primary_500",
        slider_color_dark="*primary_500",
        loader_color="*primary_500",
        loader_color_dark="*primary_500",
        stat_background_fill="*primary_500",
        stat_background_fill_dark="*primary_500",
        table_border_color="*neutral_200",
        table_border_color_dark="*neutral_800",
        table_even_background_fill="*neutral_50",
        table_even_background_fill_dark="*neutral_900",
        table_odd_background_fill="*neutral_100",
        table_odd_background_fill_dark="*neutral_950",
        table_row_focus="*primary_100",
        table_row_focus_dark="*neutral_800",
        button_border_width="1px",
        # a light top edge and a soft drop: the button stands above the panel
        button_shadow="inset 0 1px 0 color-mix(in srgb, white 14%, transparent), 0 1px 2px color-mix(in srgb, black 18%, transparent)",
        button_shadow_hover="inset 0 1px 0 color-mix(in srgb, white 18%, transparent), 0 2px 5px color-mix(in srgb, black 22%, transparent)",
        button_shadow_active="inset 0 2px 3px color-mix(in srgb, black 22%, transparent)",
        button_transition="background-color 0.12s ease, border-color 0.12s ease, color 0.12s ease",
        button_large_radius="*radius_sm",
        button_small_radius="*radius_sm",
        button_medium_radius="*radius_sm",
        button_large_text_weight="600",
        button_medium_text_weight="500",
        button_small_text_weight="500",
        button_primary_background_fill="linear-gradient(to bottom, *primary_500, *primary_600 55%, *primary_700)",
        button_primary_background_fill_dark="linear-gradient(to bottom, *primary_500, *primary_600 55%, *primary_700)",
        button_primary_background_fill_hover="linear-gradient(to bottom, *primary_400, *primary_500 55%, *primary_600)",
        button_primary_background_fill_hover_dark="linear-gradient(to bottom, *primary_400, *primary_500 55%, *primary_600)",
        button_primary_border_color="*primary_700",
        button_primary_border_color_dark="*primary_700",
        button_primary_border_color_hover="*primary_600",
        button_primary_border_color_hover_dark="*primary_600",
        button_primary_text_color="var(--reforge-on-accent, white)",
        button_primary_text_color_dark="var(--reforge-on-accent, white)",
        button_primary_text_color_hover="var(--reforge-on-accent, white)",
        button_primary_text_color_hover_dark="var(--reforge-on-accent, white)",
        button_secondary_background_fill="linear-gradient(to bottom, *neutral_50, *neutral_100)",
        button_secondary_background_fill_dark="linear-gradient(to bottom, *neutral_700, *neutral_800)",
        button_secondary_background_fill_hover="linear-gradient(to bottom, white, *neutral_100)",
        button_secondary_background_fill_hover_dark="linear-gradient(to bottom, *neutral_600, *neutral_700)",
        button_secondary_border_color="*neutral_300",
        button_secondary_border_color_dark="*neutral_700",
        button_secondary_border_color_hover="*neutral_300",
        button_secondary_border_color_hover_dark="*neutral_600",
        button_secondary_text_color="*neutral_800",
        button_secondary_text_color_dark="*neutral_100",
        button_secondary_text_color_hover="*neutral_900",
        button_secondary_text_color_hover_dark="white",
        button_cancel_background_fill="linear-gradient(to bottom, #ef4444, #dc2626 55%, #b91c1c)",
        button_cancel_background_fill_dark="linear-gradient(to bottom, #ef4444, #dc2626 55%, #b91c1c)",
        button_cancel_background_fill_hover="linear-gradient(to bottom, #f87171, #ef4444 55%, #dc2626)",
        button_cancel_background_fill_hover_dark="linear-gradient(to bottom, #f87171, #ef4444 55%, #dc2626)",
        button_cancel_border_color="#b91c1c",
        button_cancel_border_color_dark="#b91c1c",
        button_cancel_text_color="white",
        button_cancel_text_color_dark="white",
    )
    allowed = inspect.signature(theme.set).parameters
    return theme.set(**{k: v for k, v in values.items() if k in allowed})


def settings_from(opts):
    # getattr: code that builds the page with a cut-down options object (tests, API-only tools) gets the defaults
    return {
        "color_scheme": getattr(opts, "appearance_color_scheme", "System"),
        "accent": getattr(opts, "appearance_accent", "System"),
        "base": getattr(opts, "appearance_base", "System"),
        "corners": getattr(opts, "appearance_corners", "Square"),
        "text_size": getattr(opts, "appearance_text_size", "Normal"),
        "icons": getattr(opts, "appearance_icons", "Icons"),
        "modern": getattr(opts, "gradio_theme", "Modern") == "Modern",
    }


def head_html(opts):
    """The data javascript/appearance.js needs, and the saved settings so the first paint already has them."""
    data = {
        "settings": settings_from(opts),
        "palettes": palettes(),
        "corners": CORNERS,
        "textSizes": TEXT_SIZES,
        "systemAccentFallback": SYSTEM_ACCENT_FALLBACK,
    }
    return f'<script type="text/javascript">window.REFORGE_APPEARANCE = {json.dumps(data)};</script>\n'
