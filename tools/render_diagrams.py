"""SVG primitives shared by the figure generators.

The two figures this module used to draw (a box inventory of the architecture
and five bit rulers) are gone: they were replaced by the floor plan and the word
plane, which carry the same facts at one scale and over the whole domain. What
is left is the small vocabulary the generators agree on, so that every figure
uses the same ink, the same monospace for anything from the source, and the same
page header.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

OUT = os.path.join(os.path.dirname(__file__), "..", "docs", "arch")
INK = "#1f2933"
MUTED = "#616e7c"
BLUE = "#2563eb"
REG_FILL = "#fff7ed"
REG_STROKE = "#c2410c"
MONO = "font-family='DejaVu Sans Mono, Menlo, monospace'"


def esc(s):
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def rect(x, y, w, h, fill, stroke="none", rx=6, sw=1.2, dash=None):
    d = f" stroke-dasharray='{dash}'" if dash else ""
    return (f"<rect x='{x}' y='{y}' width='{w}' height='{h}' rx='{rx}' "
            f"fill='{fill}' stroke='{stroke}' stroke-width='{sw}'{d}/>")


def text(x, y, s, size=12, fill=INK, anchor="start", weight="normal", mono=False):
    m = MONO if mono else "font-family='DejaVu Sans, Helvetica, sans-serif'"
    return (f"<text x='{x}' y='{y}' font-size='{size}' fill='{fill}' "
            f"text-anchor='{anchor}' font-weight='{weight}' {m}>{esc(s)}</text>")


def line(x1, y1, x2, y2, stroke=INK, sw=1.4, dash=None, marker=True):
    d = f" stroke-dasharray='{dash}'" if dash else ""
    m = " marker-end='url(#arrow)'" if marker else ""
    return (f"<line x1='{x1}' y1='{y1}' x2='{x2}' y2='{y2}' stroke='{stroke}' "
            f"stroke-width='{sw}'{d}{m}/>")


def head(w, h, title, sub):
    return [
        rect(0, 0, w, h, "#ffffff", "none", rx=0),
        text(30, 38, title, 20, INK, weight="bold"),
        text(30, 60, sub, 12, MUTED),
    ]


DEFS = ("<defs><marker id='arrow' viewBox='0 0 10 10' refX='9' refY='5' "
        "markerWidth='7' markerHeight='7' orient='auto'>"
        f"<path d='M 0 0 L 10 5 L 0 10 z' fill='{INK}'/></marker></defs>")


def svg(w, h, body):
    return ("<?xml version='1.0' encoding='UTF-8'?>\n"
            f"<svg xmlns='http://www.w3.org/2000/svg' width='{w}' height='{h}' "
            f"viewBox='0 0 {w} {h}'>" + DEFS + "".join(body) + "</svg>\n")
