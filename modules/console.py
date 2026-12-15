"""Tagged, colour-coded console output.

Every line written to stdout/stderr gets a category tag such as ``[INFO]`` or ``[MODEL]``,
picked from what the line says and from the module that printed it. The tag is coloured
with the terminal's own 16-colour palette, so it follows the terminal theme.

Progress bars (lines that use carriage returns) pass through untouched.

Environment:
  NO_COLOR=1                 no colours (tags stay)
  FORCE_COLOR=1              colours even when output is not a terminal
  SD_WEBUI_PLAIN_CONSOLE=1   leave the console exactly as the programs print it
"""

import contextlib
import logging
import os
import re
import sys
import sysconfig
import threading

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

RESET = "\033[0m"
# ANSI SGR codes, from the terminal palette
COLORS = {
    "ERROR": "1;31",
    "WARN": "33",
    "SETUP": "34",
    "MODEL": "35",
    "BACKEND": "36",
    "EXT": "32",
    "READY": "1;32",
    "INFO": "1",
    "DEBUG": "90",
}
WIDTH = max(len(t) for t in COLORS) + 3  # "[BACKEND] "

LEVEL_TAGS = {
    logging.DEBUG: "DEBUG",
    logging.INFO: "INFO",
    logging.WARNING: "WARN",
    logging.ERROR: "ERROR",
    logging.CRITICAL: "ERROR",
}

ALREADY_TAGGED = re.compile(r"^\[(" + "|".join(COLORS) + r")\]\s")

# What the line says, checked in order; the first match wins.
CONTENT_RULES = [
    ("ERROR", re.compile(r"^(\*\*\*|Traceback \(most recent call last\))|\b(error|exception|fatal)\b(?!s? *[:=] *0\b)", re.IGNORECASE)),
    ("WARN", re.compile(r"\b(warn(ing)?|deprecat\w*|could not|couldn't|cannot|can't|unable|failed|not found|missing)\b", re.IGNORECASE)),
    ("READY", re.compile(r"^(Running on (local|public) URL|Startup time:)")),
    ("SETUP", re.compile(r"^(Python \d|Version:|Commit hash:|Launching |Installing |Environment unchanged|No installation yet|Dependencies changed|Reloading|Restarting)")),
    ("MODEL", re.compile(r"\b(loading weights|loading model|loaded text encoder|checkpoint|safetensors|lora|vae|embedding|textual inversion|unet|text encoder|clip)\b", re.IGNORECASE)),
    ("BACKEND", re.compile(r"\b(vram|device|cuda|rocm|hip|xformers|attention|offload|memory|gpu|cpu)\b", re.IGNORECASE)),
]

# Lines that are left out: Gradio prints one for every custom-component file the browser loads
DROP = re.compile(r"^id=\w+, environment=(client|server), type=\w+, file_name=")

# Who printed it: path prefix (relative to the repo) -> tag
SOURCE_RULES = [
    ("extensions-builtin/", "EXT"),
    ("extensions/", "EXT"),
    ("launch.py", "SETUP"),
    ("modules/launch_utils.py", "SETUP"),
    ("modules/sd_models", "MODEL"),
    ("modules/sd_vae", "MODEL"),
    ("modules/lora_merge.py", "MODEL"),
    ("modules/textual_inversion", "MODEL"),
    ("modules/extras.py", "MODEL"),
    ("comfy/", "BACKEND"),
    ("ldm_patched/", "BACKEND"),
    ("modules_forge/", "BACKEND"),
    ("backend/", "BACKEND"),
]

_STDLIB = tuple(p for p in {sysconfig.get_paths().get("stdlib"), sysconfig.get_paths().get("purelib"), sysconfig.get_paths().get("platlib")} if p)
_HERE = os.path.abspath(__file__)
_forced = threading.local()


def color_enabled(stream) -> bool:
    if os.environ.get("NO_COLOR"):
        return False
    if os.environ.get("FORCE_COLOR"):
        return True
    try:
        return stream.isatty()
    except Exception:
        return False


def paint(tag: str, color: bool) -> str:
    text = f"[{tag}]".ljust(WIDTH)
    return f"\033[{COLORS[tag]}m{text}{RESET}" if color else text


def caller_source() -> str | None:
    """Path (relative to the repo) of the first repo file on the stack that is not this module."""
    frame = sys._getframe(2)
    for _ in range(12):
        if frame is None:
            return None
        path = os.path.abspath(frame.f_code.co_filename)
        if path != _HERE and path.startswith(REPO) and not path.startswith(_STDLIB):
            rel = os.path.relpath(path, REPO).replace(os.sep, "/")
            if not rel.startswith((".venv/", "venv/")):
                return rel
        frame = frame.f_back
    return None


def classify(line: str, source: str | None) -> str:
    stripped = line.strip()
    for tag, rule in CONTENT_RULES:
        if rule.search(stripped):
            return tag
    if source:
        for prefix, tag in SOURCE_RULES:
            if source.startswith(prefix):
                return tag
    return "INFO"


@contextlib.contextmanager
def tagged(tag: str):
    """Every line this thread prints inside the block gets `tag` (used for error reports)."""
    previous = getattr(_forced, "tag", None), getattr(_forced, "first", True)
    _forced.tag, _forced.first = tag, True
    try:
        yield
    finally:
        _forced.tag, _forced.first = previous


class TaggedStream:
    """Wraps a text stream; buffers each line, tags it, and writes it on the newline."""

    def __init__(self, stream):
        self._stream = stream
        self._lock = threading.RLock()
        self._pending = ""
        self._source = None
        self._raw_line = False  # part of this line was already written untagged (progress bar, prompt)
        self._traceback = False  # inside a Python traceback: lines keep the ERROR colour
        self._last_tag = None  # indented lines continue the previous line's entry
        self._color = color_enabled(stream)

    def __getattr__(self, name):
        return getattr(self._stream, name)

    def isatty(self):
        return self._stream.isatty()

    def write(self, text):
        if not isinstance(text, str):
            return self._stream.write(text)
        length = len(text)
        with self._lock:
            if not self._pending and not self._raw_line and text:
                self._source = caller_source()
            out = []
            while text:
                newline = text.find("\n")
                if newline < 0:
                    self._pending += text
                    break
                line, text = self._pending + text[:newline], text[newline + 1:]
                self._pending = ""
                if self._raw_line or not DROP.match(line):
                    out.append(self._format(line) + "\n")
                self._raw_line = False
                if text:
                    self._source = caller_source()
            if out:
                self._stream.write("".join(out))
            if self._pending and "\r" in self._pending:
                self._flush_pending()
        return length

    def _flush_pending(self):
        self._stream.write(self._pending)
        self._pending = ""
        self._raw_line = True

    def flush(self):
        with self._lock:
            if self._pending:
                self._flush_pending()
        self._stream.flush()

    def _format(self, line: str) -> str:
        if self._raw_line or "\r" in line:
            self._last_tag = None
            return line
        if not line.strip():
            return line

        forced = getattr(_forced, "tag", None)
        if forced:
            first, _forced.first = _forced.first, False
            return self._entry(forced, line) if first else self._continuation(line, forced)

        match = ALREADY_TAGGED.match(line)
        if match:
            return self._entry(match.group(1), line[match.end():])

        if self._traceback:
            # indented frames and chained-exception headers, then the exception message itself
            if not line.startswith((" ", "\t", "Traceback", "During handling", "The above exception")):
                self._traceback = False
            return self._continuation(line, "ERROR")

        if line.startswith("Traceback (most recent call last)"):
            self._traceback = True
            return self._entry("ERROR", line)

        if line[0] in " \t" and self._last_tag:
            return self._continuation(line, self._last_tag)

        return self._entry(classify(line, self._source), line)

    def _text(self, tag: str, line: str) -> str:
        if self._color and tag in ("ERROR", "WARN"):
            return f"\033[{'31' if tag == 'ERROR' else '33'}m{line}{RESET}"
        return line

    def _entry(self, tag: str, line: str) -> str:
        self._last_tag = tag
        return paint(tag, self._color) + self._text(tag, line)

    def _continuation(self, line: str, tag: str) -> str:
        self._last_tag = tag
        return " " * WIDTH + self._text(tag, line)

class TagFormatter(logging.Formatter):
    """`[WARN]    name: message` for log records; TaggedStream colours the tag."""

    def format(self, record):
        message = super().format(record)
        if os.environ.get("SD_WEBUI_PLAIN_CONSOLE"):
            return message
        tag = LEVEL_TAGS.get(record.levelno, "INFO")
        name = record.name if record.name != "root" else ""
        lines = message.splitlines() or [""]
        first = f"[{tag}] " + (f"{name}: " if name else "") + lines[0]
        return "\n".join([first] + lines[1:])


def install():
    """Wrap sys.stdout and sys.stderr (once)."""
    if os.environ.get("SD_WEBUI_PLAIN_CONSOLE"):
        return
    for name in ("stdout", "stderr"):
        stream = getattr(sys, name)
        if stream is None or isinstance(stream, TaggedStream):
            continue
        setattr(sys, name, TaggedStream(stream))
