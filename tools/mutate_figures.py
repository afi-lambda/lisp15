"""Adversarial sweep over the drawn panels.

Each entry names one claim, the figure that makes it, the test that is supposed to defend
it, and a function that breaks the drawing in exactly that one respect. The tool applies
the mutation to the committed SVG (keeping its bytes), runs that single test, restores the
file, and requires the test to fail with a FAILED result rather than an error.

A mutation the suite does not notice is printed as NOT CAUGHT and the tool exits 1. That is
the point: the review's last two rounds found nothing wrong with the machine and everything
wrong with checks that read a field next to the one the claim is about, so the checks are
now asked to fail against a list of exactly those mistakes instead of waiting for a reader
to think of them.

Run: python tools/mutate_figures.py [-k substr] [-v]
"""

import argparse
import os
import subprocess
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
ARCH = os.path.join(ROOT, "docs", "arch")

# the colours and geometry the renderers use, so a mutation can name the element it breaks
SHADE, ERR_RED, CAPTURE, GREEN, INK = "#fff7ed", "#b91c1c", "#0f172a", "#15803d", "#1f2933"
LANE_TOPS = (130, 480)
ROW_TOP = 72           # rows begin this far below a lane's title
ROW_PITCH = 34


# ---------------------------------------------------------------- element helpers

def elements(root, tag=None):
    for el in root.iter():
        if tag is None or el.tag.endswith(tag):
            yield el


def by_fill(root, fill, tag="rect"):
    return [el for el in elements(root, tag) if el.get("fill") == fill]


def by_stroke(root, colour, tag="line"):
    return [el for el in elements(root, tag) if el.get("stroke") == colour]


def shift(el, dx=0.0, dy=0.0):
    """Move an element by its own geometry, whatever kind it is."""
    for xa, ya in (("x", "y"), ("x1", "y1"), ("x2", "y2"), ("cx", "cy")):
        if el.get(xa) is not None:
            el.set(xa, f"{float(el.get(xa)) + dx:.1f}")
        if el.get(ya) is not None:
            el.set(ya, f"{float(el.get(ya)) + dy:.1f}")


def replace_text(root, needle, new):
    n = 0
    for el in elements(root, "text"):
        if el.text and needle in el.text:
            el.text = el.text.replace(needle, new)
            n += 1
    return n


def drop(el):
    raise _Dropped(el)


class _Dropped(Exception):
    """Raised to ask the sweep to remove this element from its parent."""


# ---------------------------------------------------------------- the mutations

def shade_into_the_refused_lane(root):
    hits = by_fill(root, SHADE)
    for el in hits:
        shift(el, 0, 350)
    return len(hits)


def shade_one_period_late(root):
    hits = by_fill(root, SHADE)
    for el in hits:
        shift(el, float(el.get("width")), 0)
    return len(hits)


def shade_only_a_sliver(root):
    hits = by_fill(root, SHADE)
    for el in hits:
        el.set("height", "20")
    return len(hits)


def error_marker_removed(root):
    hits = by_stroke(root, ERR_RED)
    for el in hits:
        parent = _parent_of(root, el)
        parent.remove(el)
    return len(hits)


def error_marker_one_period_off(root):
    hits = [el for el in by_stroke(root, ERR_RED) if el.get("x1") == el.get("x2")]
    for el in hits:
        shift(el, 60, 0)
    return len(hits)


def capture_marker_diagonal(root):
    hits = [el for el in by_stroke(root, CAPTURE) if el.get("x1") == el.get("x2")]
    for el in hits:
        shift(el, 0, 12)
    return len(hits)


def capture_marker_truncated(root):
    hits = [el for el in by_stroke(root, CAPTURE) if el.get("x1") == el.get("x2")]
    for el in hits:
        el.set("y2", f"{float(el.get('y1')) + 4:.1f}")
    return len(hits)


def start_high_segment_skewed(root):
    """The start row's high segment, drawn as a horizontal line at row level."""
    rows = {top + ROW_TOP - 10 for top in LANE_TOPS}
    hits = [el for el in elements(root, "line")
            if el.get("y1") == el.get("y2") and float(el.get("y1")) in rows]
    for el in hits:
        el.set("y2", f"{float(el.get('y1')) + 7:.1f}")
    return len(hits)


def start_high_segment_cut_short(root):
    rows = {top + ROW_TOP - 10 for top in LANE_TOPS}
    hits = [el for el in elements(root, "line")
            if el.get("y1") == el.get("y2") and float(el.get("y1")) in rows]
    for el in hits:
        el.set("x2", f"{float(el.get('x2')) - 15:.1f}")
    return len(hits)


def text_into_the_other_lane(root, needle):
    n = 0
    for el in elements(root, "text"):
        if el.text and needle in el.text:
            shift(el, 0, 350)
            n += 1
    return n


def label_into_the_other_lane(root):
    return text_into_the_other_lane(root, "no strobe")


def verdict_digits_inverted(root):
    n = 0
    for el in elements(root, "text"):
        if el.get("x") in ("490", "600", "730") and el.text in ("0", "1"):
            el.text = "1" if el.text == "0" else "0"
            n += 1
    return n


def check_dot_colour_flipped(root):
    hits = [el for el in elements(root, "circle") if el.get("cx") == "490"]
    for el in hits:
        el.set("fill", "#b91c1c" if el.get("fill") == GREEN else GREEN)
    return len(hits)


def deref_dot_colour_flipped(root):
    hits = [el for el in elements(root, "circle") if el.get("cx") == "730"]
    for el in hits:
        el.set("fill", "#b91c1c" if el.get("fill") == GREEN else GREEN)
    return len(hits)


def decoding_blanked(root):
    n = 0
    for el in elements(root, "text"):
        if el.get("x") == "150":
            el.text = "?"
            n += 1
    return n


def row_dropped(root):
    """Remove one word's row entirely: its word and its decoding."""
    target = None
    for el in elements(root, "text"):
        if el.get("x") == "40" and el.text == "0x100CF":
            target = round(float(el.get("y")))
    if target is None:
        return 0
    n = 0
    for el in list(elements(root, "text")):
        if round(float(el.get("y"))) == target and el.get("x") in ("40", "150"):
            _parent_of(root, el).remove(el)
            n += 1
    return n


def heap_top_not_moved(root):
    return replace_text(root, "hp 207 \u2192 208", "hp 207 \u2192 207")


def refused_object_given_a_value(root):
    return replace_text(root, "obj unchanged", "obj 0x1F0CF")


def read_address_changed(root):
    return replace_text(root, "address 206", "address 205")


def boot_total_changed(root):
    return replace_text(root, "207 rows in all", "208 rows in all")


def boot_block_count_changed(root):
    return replace_text(root, "26 blocks", "25 blocks")


def boot_cell_count_changed(root):
    return replace_text(root, "119 x", "120 x")


def floorplan_shape_changed(root):
    """The heap tower prints 36x4096: 36 bits wide, 4096 rows, both from the module."""
    return replace_text(root, "36x4096", "36x4097")


def floorplan_frontier_moved(root):
    return replace_text(root, "between 206 and 207", "between 205 and 206")


def wordplane_total_changed(root):
    # the live total at the boot heap top is 262144 - 0 - the dead and malformed ones
    return replace_text(root, "262144", "262145")


def atlas_read_count_changed(root):
    for n in range(0, 17):
        if replace_text(root, f"{n} read", f"{n + 1} read"):
            return 1
    return 0


def _parent_of(root, child):
    for el in root.iter():
        for c in el:
            if c is child:
                return el
    raise AssertionError("element has no parent")


MUTATIONS = [
    # (claim, figure, test selector, mutation)
    ("the strobe is shaded in the accepted lane", "m1-traces.svg",
     "test_trace_markers_sit_on_the_sampled_events", shade_into_the_refused_lane),
    ("the shade covers the period w_en reads high", "m1-traces.svg",
     "test_trace_markers_sit_on_the_sampled_events", shade_one_period_late),
    ("the shade spans the rows it annotates", "m1-traces.svg",
     "test_trace_markers_sit_on_the_sampled_events", shade_only_a_sliver),
    ("the refused lane is marked at its error", "m1-traces.svg",
     "test_trace_markers_sit_on_the_sampled_events", error_marker_removed),
    ("the error marker is on the period err reads non-zero", "m1-traces.svg",
     "test_trace_markers_sit_on_the_sampled_events", error_marker_one_period_off),
    ("the capture marker is vertical", "m1-traces.svg",
     "test_trace_markers_sit_on_the_sampled_events", capture_marker_diagonal),
    ("the capture marker spans the rows", "m1-traces.svg",
     "test_trace_markers_sit_on_the_sampled_events", capture_marker_truncated),
    ("the request is drawn as a high segment", "m1-traces.svg",
     "test_trace_markers_sit_on_the_sampled_events", start_high_segment_skewed),
    ("the request is high for the whole EXEC period", "m1-traces.svg",
     "test_trace_markers_sit_on_the_sampled_events", start_high_segment_cut_short),
    ("a lane's words stay with their lane", "m1-traces.svg",
     "test_trace_markers_sit_on_the_sampled_events", label_into_the_other_lane),
    ("the verdict digits read their own disc", "m1-legality.svg",
     "test_legality_dots_follow_the_verdicts", verdict_digits_inverted),
    ("the CHECK disc is the predicate's answer", "m1-legality.svg",
     "test_legality_dots_follow_the_verdicts", check_dot_colour_flipped),
    ("the DEREF disc at the second top is the predicate's answer", "m1-legality.svg",
     "test_legality_dots_follow_the_verdicts", deref_dot_colour_flipped),
    ("every row carries a decoding", "m1-legality.svg",
     "test_legality_dots_follow_the_verdicts", decoding_blanked),
    ("every witness has a row", "m1-legality.svg",
     "test_legality_dots_follow_the_verdicts", row_dropped),
    ("the accepted lane shows hp moving", "m1-command.svg",
     "test_command_panel_prints_derived_values", heap_top_not_moved),
    ("the refused lane's object is unchanged, not a value", "m1-command.svg",
     "test_command_panel_prints_derived_values", refused_object_given_a_value),
    ("the read's address is the one it strobed", "m1-command.svg",
     "test_command_panel_prints_derived_values", read_address_changed),
    ("the image is 207 rows", "m1-bootimage.svg",
     "test_bootimage_prints_derived_numbers", boot_total_changed),
    ("the image is 26 blocks", "m1-bootimage.svg",
     "test_bootimage_prints_derived_numbers", boot_block_count_changed),
    ("the CAR kind counts are the image's", "m1-bootimage.svg",
     "test_bootimage_prints_derived_numbers", boot_cell_count_changed),
    ("the region's shape is the module's", "m1-floorplan.svg",
     "test_floorplan_prints_derived_numbers", floorplan_shape_changed),
    ("the frontier sits between rows 206 and 207", "m1-floorplan.svg",
     "test_floorplan_prints_derived_numbers", floorplan_frontier_moved),
    ("the plane holds 262144 words", "m1-wordplane.svg",
     "test_wordplane_prints_derived_numbers", wordplane_total_changed),
    ("the atlas counts what the sweep measured", "m1-commands.svg",
     "test_atlas_prints_the_sweep", atlas_read_count_changed),
]


def apply(root, fn):
    """Run one mutation, allowing it to drop elements."""
    try:
        return fn(root)
    except _Dropped as exc:
        _parent_of(root, exc.args[0]).remove(exc.args[0])
        return 1


def sweep(only=None, verbose=False):
    env = dict(os.environ, PYTHONPATH=os.path.join(ROOT, "src"))
    results = []
    for claim, figure, test, fn in MUTATIONS:
        if only and only not in claim and only not in test:
            continue
        path = os.path.join(ARCH, figure)
        with open(path, "rb") as fh:
            original = fh.read()
        try:
            root = ET.fromstring(original)
            changed = apply(root, fn)
            if not changed:
                results.append((claim, figure, "NO-OP", "the mutation changed nothing"))
                print(f"NO-OP       {claim} [{figure}]")
                continue
            with open(path, "wb") as fh:
                fh.write(ET.tostring(root, encoding="utf-8", xml_declaration=True))
            run = subprocess.run(
                [sys.executable, "-m", "pytest", "tests/test_figures.py", "-q", "-k", test],
                capture_output=True, text=True, cwd=ROOT, env=env)
            failed = "FAILED" in run.stdout + run.stderr
            if failed:
                print(f"caught      {claim} [{figure}]")
                results.append((claim, figure, "caught", ""))
            else:
                print(f"NOT CAUGHT  {claim} [{figure}] -> {test}")
                if verbose:
                    print(run.stdout[-1500:])
                results.append((claim, figure, "NOT CAUGHT", test))
        finally:
            with open(path, "wb") as fh:
                fh.write(original)

    bad = [r for r in results if r[2] != "caught"]
    print(f"\n{len(results) - len(bad)} of {len(results)} named claims fail a test when broken")
    for claim, figure, status, _ in bad:
        print(f"  {status}: {claim} [{figure}]")
    return 0 if not bad else 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("-k", default=None, help="only claims or tests containing this")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args()
    sys.exit(sweep(args.k, args.verbose))
