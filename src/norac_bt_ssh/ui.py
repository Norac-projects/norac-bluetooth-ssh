import itertools
import os
import shutil
import sys
import threading
import time

_stream = sys.stdout

COLOR = _stream.isatty() and os.environ.get("NO_COLOR") is None
UNICODE = COLOR and (_stream.encoding or "").lower().replace("-", "").startswith("utf")
TRUECOLOR = os.environ.get("COLORTERM", "").lower() in ("truecolor", "24bit")

RESET = "\033[0m"
BOLD = "\033[1m"
DIM = "\033[2m"


def width() -> int:
    return shutil.get_terminal_size((80, 24)).columns


def rgb(r: int, g: int, b: int) -> str:
    if not COLOR:
        return ""
    if TRUECOLOR:
        return f"\033[38;2;{r};{g};{b}m"
    return f"\033[38;5;{_to256(r, g, b)}m"


def _to256(r: int, g: int, b: int) -> int:
    return 16 + 36 * (r * 5 // 255) + 6 * (g * 5 // 255) + (b * 5 // 255)


def style(text: str, *codes: str) -> str:
    if not COLOR:
        return text
    return "".join(codes) + text + RESET


BLUE = rgb(0, 130, 252)
CYAN = rgb(0, 224, 255)
GREY = rgb(130, 140, 155)
GREEN = rgb(70, 220, 140)
RED = rgb(255, 95, 95)
AMBER = rgb(255, 190, 70)
WHITE = rgb(235, 240, 250)

GRADIENT = [(0, 130, 252), (0, 160, 254), (0, 190, 255), (0, 214, 255), (0, 235, 255)]

BANNER = r"""
 ███╗   ██╗ ██████╗ ██████╗  █████╗  ██████╗
 ████╗  ██║██╔═══██╗██╔══██╗██╔══██╗██╔════╝
 ██╔██╗ ██║██║   ██║██████╔╝███████║██║
 ██║╚██╗██║██║   ██║██╔══██╗██╔══██║██║
 ██║ ╚████║╚██████╔╝██║  ██║██║  ██║╚██████╗
 ╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝╚═╝  ╚═╝ ╚═════╝
"""

RUNE = [
    "  ▄█▄  ",
    " ▀▄█▄▀ ",
    "  ▄█▄  ",
    " ▀▄█▄▀ ",
    "   ▀   ",
]


def banner(subtitle: str = "Bluetooth SSH"):
    cols = width()
    if not UNICODE or cols < 52:
        print()
        print(style(" NORAC ", BOLD, CYAN) + style(subtitle, GREY))
        print()
        return

    print()
    lines = BANNER.strip("\n").split("\n")
    for i, line in enumerate(lines):
        r, g, b = GRADIENT[min(i, len(GRADIENT) - 1)]
        print(style(line, BOLD, rgb(r, g, b)))
    pad = " " * 2
    print(pad + style("· " + subtitle + " ·", GREY))
    print()


def pulse(duration: float = 0.9):
    """Bluetooth rune waking up, skipped when output isn't a terminal."""
    if not COLOR or not UNICODE:
        return
    shades = [(0, 60, 120), (0, 100, 190), (0, 150, 240), (0, 200, 255), (0, 235, 255)]
    steps = len(shades)
    delay = duration / (steps * 2)
    for value in list(range(steps)) + list(range(steps - 2, -1, -1)):
        r, g, b = shades[value]
        _stream.write("\033[?25l")
        for line in RUNE:
            _stream.write(style(line, rgb(r, g, b)) + "\n")
        _stream.flush()
        time.sleep(delay)
        _stream.write(f"\033[{len(RUNE)}A")
    _stream.write("\033[J\033[?25h")
    _stream.flush()


class Spinner:
    FRAMES = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏" if UNICODE else "|/-\\"

    def __init__(self, label: str):
        self.label = label
        self._stop = threading.Event()
        self._thread = None

    def __enter__(self):
        if COLOR:
            self._thread = threading.Thread(target=self._spin, daemon=True)
            self._thread.start()
        else:
            print(f"{self.label} ...")
        return self

    def _spin(self):
        _stream.write("\033[?25l")
        for frame in itertools.cycle(self.FRAMES):
            if self._stop.is_set():
                break
            _stream.write(f"\r  {style(frame, CYAN)} {self.label}")
            _stream.flush()
            time.sleep(0.08)

    def __exit__(self, exc_type, exc, tb):
        self._stop.set()
        if self._thread:
            self._thread.join()
            _stream.write("\r\033[K\033[?25h")
            _stream.flush()
        mark = fail("") if exc_type else ok("")
        print(f"  {mark}{self.label}")
        return False


def ok(text: str) -> str:
    return style("✔ " if UNICODE else "[ok] ", GREEN) + text


def fail(text: str) -> str:
    return style("✖ " if UNICODE else "[!!] ", RED) + text


def warn(text: str) -> str:
    return style("▲ " if UNICODE else "[!] ", AMBER) + text


def info(text: str) -> str:
    return style("• " if UNICODE else "- ", BLUE) + text


def dot(state: bool) -> str:
    glyph = "●" if UNICODE else "*"
    return style(glyph, GREEN if state else RED)


def rule(label: str = ""):
    cols = min(width(), 62)
    line = "─" if UNICODE else "-"
    if not label:
        print(style(line * cols, GREY))
        return
    text = f"{line}{line} {label} "
    print(style(text + line * max(0, cols - len(text)), GREY))


def heading(text: str):
    print()
    print(style(f"  {text}", BOLD, WHITE))
    rule()


def box(rows: list[tuple[str, str]], title: str = ""):
    if not UNICODE:
        for key, value in rows:
            print(f"  {key}: {value}")
        return
    inner = min(width(), 62) - 4
    print(style("  ╭" + "─" * inner + "╮", GREY))
    if title:
        print(style("  │ ", GREY) + style(title.ljust(inner - 1), BOLD, WHITE) + style("│", GREY))
        print(style("  ├" + "─" * inner + "┤", GREY))
    for key, value in rows:
        label = style(key.ljust(14), GREY)
        pad = inner - 1 - 14 - _visible(value)
        print(style("  │ ", GREY) + label + value + " " * max(0, pad) + style("│", GREY))
    print(style("  ╰" + "─" * inner + "╯", GREY))


def _visible(text: str) -> int:
    out, skip = 0, False
    for ch in text:
        if ch == "\033":
            skip = True
        elif skip:
            if ch == "m":
                skip = False
        else:
            out += 1
    return out


def item(key: str, label: str, hint: str = ""):
    tag = style(f"  {key}", BOLD, CYAN)
    text = style(f"  {label}", WHITE)
    note = style(f"  {hint}", GREY) if hint else ""
    print(f"{tag}{text}{note}")


def ask(prompt: str, default: str = "") -> str:
    arrow = style("❯" if UNICODE else ">", CYAN)
    suffix = style(f" [{default}]", GREY) if default else ""
    answer = input(f"  {arrow} {prompt}{suffix}: ").strip()
    return answer or default


def confirm(prompt: str, default: bool = True) -> bool:
    suffix = "Y/n" if default else "y/N"
    answer = ask(f"{prompt} ({suffix})").lower()
    if not answer:
        return default
    return answer in ("y", "yes")


def clear():
    if COLOR:
        _stream.write("\033[2J\033[H")
        _stream.flush()
