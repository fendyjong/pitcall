"""The prototype skill's templates take their look only from theme.css and stay small (#115)."""

import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEMPLATES = ROOT / "skills" / "prototype" / "templates"
PAGES = ("page.html", "app-shell.html", "components.html")
TAILWIND = '<script src="https://cdn.jsdelivr.net/npm/@tailwindcss/browser@4"></script>'
PALETTE = (
    "slate|gray|zinc|neutral|stone|red|orange|amber|yellow|lime|green|emerald|teal|"
    "cyan|sky|blue|indigo|violet|purple|fuchsia|pink|rose"
)
PALETTE_CLASS = re.compile(
    r"\b(?:bg|text|border|ring|outline|fill|stroke|from|via|to|divide|accent|caret|"
    r"decoration|placeholder|shadow)-(?:(?:%s)-\d{2,3}|white|black)\b" % PALETTE
)
HEX = re.compile(r"#[0-9a-fA-F]{3,8}\b")
REMOVED = (
    "visual-companion.md",
    "server.cjs",
    "start-server.sh",
    "stop-server.sh",
    "helper.js",
    "frame-template.html",
)


def page(name):
    return (TEMPLATES / name).read_text()


def theme():
    return (TEMPLATES / "theme.css").read_text()


def test_each_page_loads_tailwind_once_and_links_the_theme():
    for name in PAGES:
        text = page(name)
        assert text.count("<script src=") == 1, name
        assert TAILWIND in text, name
        assert '<link rel="stylesheet" href="theme.css">' in text, name


def test_the_heads_match_up_to_the_title():
    heads = {
        re.sub(r"<title>.*?</title>", "", re.search(r"<head>(.*?)</head>", page(n), re.S).group(1))
        for n in PAGES
    }
    assert len(heads) == 1


def test_the_colour_check_catches_what_it_should():
    for bad in ("bg-blue-600", "text-gray-500", "bg-white", "border-black"):
        assert PALETTE_CLASS.search(f'class="{bad}"'), bad
    for ok in ("bg-brand", "text-muted", "border-line", "bg-surface", "text-2xl", "border-r"):
        assert not PALETTE_CLASS.search(f'class="{ok}"'), ok
    assert HEX.search("color: #fff;")
    assert not HEX.search('<a href="#">')


def test_no_page_hardcodes_a_colour():
    for name in PAGES:
        text = page(name)
        assert not HEX.findall(text), name
        assert not PALETTE_CLASS.findall(text), name


def test_every_variable_a_page_uses_is_defined_in_the_theme():
    root = re.search(r":root\s*\{(.*?)\}", theme(), re.S).group(1)
    defined = set(re.findall(r"(--[\w-]+)\s*:", root))
    for name in PAGES:
        used = set(re.findall(r"var\((--[\w-]+)\)", page(name)))
        assert used, name
        assert used <= defined, (name, used - defined)


def test_the_layer_order_comes_before_root():
    text = theme()
    assert 0 <= text.index("@layer theme, base, components, utilities;") < text.index(":root")


def test_the_skill_stays_small():
    templates = sum((TEMPLATES / n).stat().st_size for n in ("theme.css",) + PAGES)
    assert templates <= 12_000
    assert (ROOT / "skills" / "prototype" / "SKILL.md").stat().st_size <= 6_000


def test_the_visual_companion_is_gone():
    assert not (ROOT / "skills" / "brainstorming" / "scripts").exists()
    listed = subprocess.run(
        ["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True
    ).stdout.decode()
    me = Path(__file__).resolve().relative_to(ROOT).as_posix()
    for rel in listed.split("\0"):
        path = ROOT / rel
        if not rel or rel == me or not path.is_file():
            continue
        text = path.read_text(errors="ignore")
        for name in REMOVED:
            assert name not in text, (rel, name)
