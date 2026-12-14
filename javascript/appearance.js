// Appearance settings (modules/appearance.py): colour scheme, accent and base colours, corners, text size and the
// line icons of the emoji tool buttons. The Gradio theme is built from CSS variables (--primary-*, --neutral-*,
// --radius-*), so one <style> that overrides them recolours and reshapes the page; Apply settings updates it live.
(function() {
    const data = window.REFORGE_APPEARANCE || {settings: {}, palettes: {}, corners: {}, textSizes: {}};
    let settings = Object.assign({}, data.settings);
    const SHADES = ["50", "100", "200", "300", "400", "500", "600", "700", "800", "900", "950"];
    const RADII = ["xxs", "xs", "sm", "md", "lg", "xl", "xxl"];
    // how far each shade is from the light end towards the dark end, in percent
    const DEPTH = [3, 6, 12, 22, 40, 55, 65, 75, 84, 90, 96];
    const darkQuery = window.matchMedia ? window.matchMedia("(prefers-color-scheme: dark)") : null;
    // --theme on the command line reloads the page with ?__theme=; it wins over the setting
    const urlTheme = new URLSearchParams(window.location.search).get("__theme");
    const hasAccentColor = window.CSS && CSS.supports && CSS.supports("color", "AccentColor");

    function wantsDark() {
        if (urlTheme === "dark" || urlTheme === "light") return urlTheme === "dark";
        if (settings.color_scheme === "Dark") return true;
        if (settings.color_scheme === "Light") return false;
        return !!(darkQuery && darkQuery.matches);
    }

    function applyScheme() {
        const dark = wantsDark();
        for (const el of [document.documentElement, document.body]) {
            if (el && el.classList.contains("dark") !== dark) el.classList.toggle("dark", dark);
        }
    }

    function paletteVars(prefix, name) {
        const palette = data.palettes[name];
        return palette ? SHADES.map(shade => `--${prefix}-${shade}: ${palette[shade]} !important;`) : [];
    }

    function systemAccentVars() {
        // AccentColor is the 600 shade (the Generate button), lighter shades mix in white, darker ones black
        const mix = (pct, other) => `color-mix(in srgb, AccentColor ${pct}%, ${other})`;
        const values = [mix(8, "white"), mix(16, "white"), mix(30, "white"), mix(50, "white"), mix(70, "white"),
            mix(85, "white"), "AccentColor", mix(82, "black"), mix(64, "black"), mix(48, "black"), mix(32, "black")];
        return SHADES.map((shade, i) => `--primary-${shade}: ${values[i]} !important;`);
    }

    function css() {
        const root = [];
        const accent = settings.accent || "System";
        if (accent === "System" && hasAccentColor) {
            root.push(...systemAccentVars(), "--reforge-on-accent: AccentColorText;");
        } else {
            root.push(...paletteVars("primary", accent === "System" ? data.systemAccentFallback : accent), "--reforge-on-accent: white;");
        }
        const base = settings.base || "System";
        let out = "";
        if (base === "System") {
            // greys mixed from the browser's own background and text colours; the ends swap in dark mode
            const greys = SHADES.map((shade, i) => `--neutral-${shade}: color-mix(in srgb, var(--reforge-dark-end) ${DEPTH[i]}%, var(--reforge-light-end)) !important;`);
            root.push(...greys);
            out += ":root, body { --reforge-light-end: Canvas; --reforge-dark-end: CanvasText; color-scheme: light; } ";
            out += ":root.dark, body.dark, .dark { --reforge-light-end: CanvasText; --reforge-dark-end: Canvas; color-scheme: dark; } ";
        } else {
            root.push(...paletteVars("neutral", base));
            out += ":root, body { color-scheme: light; } :root.dark, body.dark, .dark { color-scheme: dark; } ";
        }
        const radii = data.corners[settings.corners];
        if (radii) RADII.forEach((name, i) => root.push(`--radius-${name}: ${radii[i]}px !important;`));
        out += `:root, :root.dark, body, body.dark, .dark, .gradio-container { ${root.join(" ")} }`;
        const scale = data.textSizes[settings.text_size] || 1;
        if (scale !== 1) out += ` .gradio-container { zoom: ${scale}; }`;
        return out;
    }

    function apply() {
        let style = document.getElementById("reforge-appearance");
        if (!style) {
            style = document.createElement("style");
            style.id = "reforge-appearance";
        }
        // last in <head>, after the theme's stylesheet
        const head = document.head || document.documentElement;
        if (style.parentNode !== head || style !== head.lastElementChild) head.appendChild(style);
        style.textContent = css();
        if (document.body) {
            applyScheme();
            document.body.classList.toggle("reforge-modern", !!settings.modern);
            document.body.classList.toggle("reforge-icons", settings.icons !== "Emoji");
            scheduleIcons();
        }
    }

    // ---- line icons for the emoji tool buttons ----
    // drawn with a CSS mask in the text colour; the button keeps its emoji text (hidden), so Gradio's own updates of
    // the button value keep working and Emoji shows it again
    const ICONS = {
        refresh: '<path d="M21 12a9 9 0 1 1-2.64-6.36L21 8"/><path d="M21 3v5h-5"/>',
        folder: '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
        save: '<path d="M5 3h11l5 5v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2z"/><path d="M7 3v5h8V3"/><path d="M7 21v-7h10v7"/>',
        archive: '<rect x="2" y="3" width="20" height="5" rx="1"/><path d="M4 8v11a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8"/><path d="M10 12h4"/>',
        image: '<rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="9" cy="9" r="2"/><path d="m21 15-5-5L5 21"/>',
        brush: '<path d="M20 4 11 13"/><path d="m9.5 11.5 3 3"/><path d="M8 14c-2 0-3.5 1.5-3.5 3.5 0 1.2-.8 2-2 2.5 2.8.8 7 .3 7.5-3 .3-1.6-.6-3-2-3z"/>',
        ruler: '<path d="M21.3 15.3a2.4 2.4 0 0 1 0 3.4l-2.6 2.6a2.4 2.4 0 0 1-3.4 0L2.7 8.7a2.4 2.4 0 0 1 0-3.4l2.6-2.6a2.4 2.4 0 0 1 3.4 0z"/><path d="m14.5 12.5 2-2M11.5 9.5l2-2M8.5 6.5l2-2M17.5 15.5l2-2"/>',
        upscale: '<path d="M15 3h6v6M9 21H3v-6M21 3l-7 7M3 21l7-7"/>',
        film: '<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M7 3v18M17 3v18M3 7.5h4M3 12h18M3 16.5h4M17 7.5h4M17 16.5h4"/>',
        paste: '<path d="M17 7 7 17M17 17H7V7"/>',
        sparkles: '<path d="M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9z"/><path d="M19 15v4M17 17h4"/>',
        box: '<path d="M21 8 12 3 3 8v8l9 5 9-5z"/><path d="m3 8 9 5 9-5M12 13v8"/>',
        tag: '<path d="M12.6 2.6A2 2 0 0 0 11.2 2H4a2 2 0 0 0-2 2v7.2a2 2 0 0 0 .6 1.4l8.7 8.7a2.4 2.4 0 0 0 3.4 0l6.6-6.6a2.4 2.4 0 0 0 0-3.4z"/><circle cx="7.5" cy="7.5" r="1.5"/>',
        dice: '<rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="8" cy="8" r="1.2"/><circle cx="12" cy="12" r="1.2"/><circle cx="16" cy="16" r="1.2"/>',
        reuse: '<path d="M3 12a9 9 0 1 0 2.64-6.36L3 8"/><path d="M3 3v5h5"/>',
        clipboard: '<rect x="8" y="2" width="8" height="4" rx="1"/><path d="M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2"/>',
        trash: '<path d="M3 6h18M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/>',
        grid: '<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/>',
        swap: '<path d="m21 16-4 4-4-4M17 20V4M3 8l4-4 4 4M7 4v16"/>',
        swaph: '<path d="m16 3 4 4-4 4M20 7H4M8 21l-4-4 4-4M4 17h16"/>',
        history: '<path d="M3 12a9 9 0 1 0 2.64-6.36L3 8"/><path d="M3 3v5h5M12 7v5l4 2"/>',
        pencil: '<path d="M21.2 6.8a2.8 2.8 0 0 0-4-4L3.8 16.2a2 2 0 0 0-.5.8L2 22l5-1.3a2 2 0 0 0 .8-.5z"/><path d="m15 5 4 4"/>',
        scan: '<path d="M3 7V5a2 2 0 0 1 2-2h2M17 3h2a2 2 0 0 1 2 2v2M21 17v2a2 2 0 0 1-2 2h-2M7 21H5a2 2 0 0 1-2-2v-2M7 8h6M7 12h10M7 16h8"/>',
        play: '<path d="M6 4v16l14-8z"/>',
        x: '<path d="M18 6 6 18M6 6l12 12"/>',
        search: '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/>',
        settings: '<path d="M4 21v-7M4 10V3M12 21v-9M12 8V3M20 21v-5M20 12V3M1 14h6M9 8h6M17 16h6"/>',
        zap: '<path d="M13 2 3 14h9l-1 8 10-12h-9z"/>',
        camera: '<path d="M14.5 4h-5L7 7H4a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V9a2 2 0 0 0-2-2h-3z"/><circle cx="12" cy="13" r="3"/>',
        plus: '<path d="M12 5v14M5 12h14"/>',
        stop: '<rect x="5" y="5" width="14" height="14" rx="1"/>',
        lock: '<rect x="3" y="11" width="18" height="11" rx="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/>',
        unlock: '<rect x="3" y="11" width="18" height="11" rx="2"/><path d="M7 11V7a5 5 0 0 1 9.9-1"/>',
        download: '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4M7 10l5 5 5-5M12 15V3"/>',
        upload: '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4M17 8l-5-5-5 5M12 3v12"/>',
        copy: '<rect x="8" y="8" width="14" height="14" rx="2"/><path d="M4 16a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2"/>',
        link: '<path d="M10 13a5 5 0 0 0 7.5.5l3-3a5 5 0 0 0-7-7l-1.7 1.7"/><path d="M14 11a5 5 0 0 0-7.5-.5l-3 3a5 5 0 0 0 7 7l1.7-1.7"/>',
        info: '<circle cx="12" cy="12" r="10"/><path d="M12 16v-4M12 8h.01"/>',
    };
    const EMOJI = {
        "\u{1F504}": "refresh", "\u{1F503}": "refresh", "\u{1F501}": "refresh", "\u{1F4C2}": "folder", "\u{1F4C1}": "folder",
        "\u{1F4BE}": "save", "\u{1F5C3}": "archive", "\u{1F5BC}": "image", "\u{1F3A8}": "brush", "\u{1F4D0}": "ruler",
        "\u{1F3AC}": "film", "↙": "paste", "✨": "sparkles", "\u{1F4E6}": "box", "\u{1F3B2}": "dice",
        "♻": "reuse", "\u{1F4CB}": "clipboard", "\u{1F5D1}": "trash", "\u{1F3B4}": "grid", "⇅": "swap",
        "⇄": "swaph", "⇆": "swaph", "\u{1F500}": "swaph", "\u{1F300}": "history", "\u{1F58C}": "pencil",
        "\u{1F4DD}": "pencil", "✏": "pencil", "\u{1F4CE}": "scan", "▶": "play", "✖": "x", "❌": "x",
        "✕": "x", "\u{1F50D}": "search", "\u{1F50E}": "search", "⚙": "settings", "\u{1F4A5}": "zap",
        "⚡": "zap", "\u{1F4F7}": "camera", "\u{1F4F8}": "camera", "➕": "plus", "⏹": "stop",
        "\u{1F512}": "lock", "\u{1F513}": "unlock", "⬇": "download", "\u{1F4E5}": "download", "⬆": "upload",
        "\u{1F4E4}": "upload", "\u{1F4C4}": "copy", "\u{1F517}": "link", "ℹ": "info",
    };
    // the same emoji means different things in a few places
    const BY_ID = [
        [/_send_to_extras$/, "upscale"],
        [/^deepbooru$/, "tag"],
    ];

    let iconStyle = null;
    function iconCss() {
        const rules = [];
        for (const [name, body] of Object.entries(ICONS)) {
            const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="black" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${body}</svg>`;
            const url = `url("data:image/svg+xml,${encodeURIComponent(svg)}")`;
            rules.push(`body.reforge-icons [data-reforge-icon="${name}"]::before { -webkit-mask-image: ${url}; mask-image: ${url}; }`);
        }
        return rules.join("\n");
    }

    function iconFor(button) {
        const text = button.textContent.replace(/️/g, "").trim();
        if (!text || text.length > 2) return null;
        const name = EMOJI[text];
        if (!name) return null;
        for (const [pattern, other] of BY_ID) {
            if (button.id && pattern.test(button.id)) return other;
        }
        return name;
    }

    function updateIcons() {
        iconTimer = null;
        if (!iconStyle) {
            iconStyle = document.createElement("style");
            iconStyle.id = "reforge-icons";
            iconStyle.textContent = iconCss();
            document.head.appendChild(iconStyle);
        }
        for (const button of document.querySelectorAll("button")) {
            const name = iconFor(button);
            if (name) {
                if (button.dataset.reforgeIcon !== name) button.dataset.reforgeIcon = name;
                if (!button.getAttribute("aria-label")) button.setAttribute("aria-label", button.title || name);
            } else if (button.dataset.reforgeIcon) {
                delete button.dataset.reforgeIcon;
            }
        }
    }

    let iconTimer = null;
    function scheduleIcons() {
        if (iconTimer === null) iconTimer = setTimeout(updateIcons, 150);
    }

    window.reforgeSetAppearance = function(values) {
        settings = Object.assign(settings, values);
        apply();
    };

    // Gradio sets the scheme itself while it starts: put ours back whenever the class changes, and when the
    // desktop switches between light and dark
    function start() {
        apply();
        new MutationObserver(function() {
            if (document.body.classList.contains("dark") !== wantsDark()) applyScheme();
        }).observe(document.body, {attributes: true, attributeFilter: ["class"]});
        new MutationObserver(scheduleIcons).observe(document.body, {childList: true, subtree: true, characterData: true});
    }
    if (darkQuery && darkQuery.addEventListener) darkQuery.addEventListener("change", applyScheme);
    apply();
    if (document.body) start();
    else document.addEventListener("DOMContentLoaded", start);

    if (typeof onOptionsChanged === "function") {
        onOptionsChanged(function() {
            if (typeof opts === "undefined" || !("appearance_accent" in opts)) return;
            window.reforgeSetAppearance({
                color_scheme: opts.appearance_color_scheme,
                accent: opts.appearance_accent,
                base: opts.appearance_base,
                corners: opts.appearance_corners,
                text_size: opts.appearance_text_size,
                icons: opts.appearance_icons,
                modern: opts.gradio_theme === "Modern",
            });
        });
    }
})();
