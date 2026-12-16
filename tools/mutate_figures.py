"""Adversarial sweep over the drawn panels.

Each entry names one claim, the figure that makes it, the one test that is supposed to
defend it, and a function that breaks the drawing in exactly that respect.

Two things this tool must establish before a kill counts, because an earlier version did
not and reported four kills that were really "the test noticed the file had been rewritten":

- **a baseline.** Every panel is first copied into a temporary directory and round-tripped
  through the same XML write path with no mutation, and every selected test is run against
  those bytes. If a round-trip alone fails a test, nothing below it means anything.
- **attribution.** Each test runs by node id and has to report exactly one failure, and the
  mutation has to have changed the file's bytes. A test that errors, or a mutation that
  changes nothing, is reported as such and is not a kill.

The panels under test are the bytes in `LISP15_FIGURE_DIR` - the gate passes the render it
has just compared with `HEAD`, so the semantic checks read exactly what the byte comparison
read, and a dirty checkout cannot stand in for it. Nothing under `docs/arch` is written.

Run: python tools/mutate_figures.py [-k substr] [-v]
"""

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
ARCH = os.path.join(ROOT, "docs", "arch")

# Serialise SVG children without an ns0: prefix. Without this every <rect> comes back as
# <ns0:rect>, the panels' own "<rect" counts collapse to zero and tests fail for a reason
# that has nothing to do with the mutation.
SVG_NS = "http://www.w3.org/2000/svg"
ET.register_namespace("", SVG_NS)

PANELS = ("m1-floorplan.svg", "m1-wordplane.svg", "m1-bootimage.svg", "m1-command.svg",
          "m1-commands.svg", "m1-legality.svg", "m1-traces.svg", "m3-symbols.svg")

SHADE, ERR_RED, CAPTURE, GREEN, INK = "#fff7ed", "#b91c1c", "#0f172a", "#15803d", "#1f2933"
LANE_TOPS = (130, 480)
ROW_TOP, ROW_PITCH = 72, 34


# ---------------------------------------------------------------- element helpers

def elements(root, tag=None):
    for el in root.iter():
        if tag is None or el.tag == f"{{{SVG_NS}}}{tag}":
            yield el


def by_fill(root, fill, tag="rect"):
    return [el for el in elements(root, tag) if el.get("fill") == fill]


def by_stroke(root, colour, tag="line", dashed=None):
    hits = [el for el in elements(root, tag) if el.get("stroke") == colour]
    if dashed is True:
        hits = [el for el in hits if el.get("stroke-dasharray")]
    return hits


def parent_of(root, child):
    for el in root.iter():
        for c in el:
            if c is child:
                return el
    raise AssertionError("element has no parent")


def shift(el, dx=0.0, dy=0.0):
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


def period(root):
    """One clock period in pixels, from the shade the drawing already holds."""
    widths = [float(el.get("width")) for el in by_fill(root, SHADE)]
    return widths[0] if widths else 151.6667


# ---------------------------------------------------------------- the mutations

def shade_into_the_refused_lane(root):
    hits = by_fill(root, SHADE)
    for el in hits:
        shift(el, 0, 350)
    return len(hits)


def shade_one_period_late(root):
    hits = by_fill(root, SHADE)
    for el in hits:
        shift(el, period(root), 0)
    return len(hits)


def shade_only_a_sliver(root):
    hits = by_fill(root, SHADE)
    for el in hits:
        el.set("height", "20")
    return len(hits)


def error_marker_removed(root):
    """The dashed red marker only; the err bus's own transition lines stay."""
    hits = by_stroke(root, ERR_RED, dashed=True)
    for el in hits:
        parent_of(root, el).remove(el)
    return len(hits)


def error_marker_one_period_off(root):
    hits = [el for el in by_stroke(root, ERR_RED) if el.get("x1") == el.get("x2")]
    for el in hits:
        shift(el, period(root), 0)
    return len(hits)


def capture_marker_skewed(root):
    """Change x2 only: the line stops being vertical and stays exactly where it was."""
    hits = [el for el in by_stroke(root, CAPTURE) if el.get("x1") == el.get("x2")]
    for el in hits:
        el.set("x2", f"{float(el.get('x2')) + 6:.1f}")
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


def strobe_row_flattened(root):
    """The accepted lane's heap.w_en row drawn low in every period, shade and label intact."""
    row_y = LANE_TOPS[0] + ROW_TOP + ROW_PITCH - 10          # second row, high level
    hits = [el for el in elements(root, "line")
            if el.get("y1") == el.get("y2") and abs(float(el.get("y1")) - row_y) < 0.5]
    for el in hits:
        shift(el, 0, 20)                                    # high -> low level
    return len(hits)


def completion_sentence_one_period_late(root):
    n = 0
    for el in elements(root, "text"):
        if el.text and el.text.startswith("done rises;"):
            shift(el, period(root), 0)
            n += 1
    return n


def label_into_the_accepted_lane(root):
    """`no strobe` moved from the refused lane's body into the accepted lane's body."""
    n = 0
    for el in elements(root, "text"):
        if (el.text or "").strip() == "no strobe":
            el.set("y", f"{LANE_TOPS[0] + 300:.1f}")
            n += 1
    return n


def verdict_digit_inverted(root):
    """One cell: the boundary word's verdict at the second heap top."""
    n = 0
    for el in elements(root, "text"):
        if el.get("x") == "730" and el.get("y") == "310" and el.text in ("0", "1"):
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


def refusal_drawn_unfilled(root):
    """A false verdict drawn as nothing at all, which "not green" accepts."""
    hits = [el for el in elements(root, "circle") if el.get("fill") == "#b91c1c"]
    for el in hits:
        el.set("fill", "none")
    return len(hits)


def deref_headings_swapped(root):
    """The columns stay; their headings swap, so the reader gets the boundary backwards."""
    first = second = None
    for el in elements(root, "text"):
        if el.get("x") == "560":
            first = el
        elif el.get("x") == "690":
            second = el
    if first is None or second is None:
        return 0
    first.text, second.text = second.text, first.text
    return 2


def decoding_blanked(root):
    n = 0
    for el in elements(root, "text"):
        if el.get("x") == "150":
            el.text = "?"
            n += 1
    return n


def row_removed(root):
    """One witness removed entirely: its word, its decoding and its three discs."""
    target = None
    for el in elements(root, "text"):
        if el.get("x") == "40" and el.text == "0x10000":
            target = round(float(el.get("y")))
    if target is None:
        return 0
    n = 0
    for el in list(elements(root, "text")):
        if round(float(el.get("y"))) == target and el.get("x") in ("40", "150"):
            parent_of(root, el).remove(el)
            n += 1
    for el in list(elements(root, "circle")):
        if abs(float(el.get("cy")) - (target - 4)) <= 6:
            parent_of(root, el).remove(el)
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
    """The plane is 512 x 512 words: the domain size, not a live total."""
    return replace_text(root, "262144", "262145")


def atlas_count_changed(root):
    """The sentence's own count, "9 read:", not the first substring that looks like one."""
    n = 0
    for el in elements(root, "text"):
        if el.text and re.search(r"\b\d+ read:", el.text):
            el.text = re.sub(r"\b(\d+) read:",
                             lambda m: f"{int(m.group(1)) + 1} read:", el.text)
            n += 1
    return n


def m3_intern_hp_changed(root):
    return replace_text(root, "hp 210, S 27", "hp 211, S 27")


MUTATIONS = [
    ("the intern fixture states hp 210 and S 27", "m3-symbols.svg",
     "test_m3_panel_states_the_fixture_table_claims", m3_intern_hp_changed),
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
     "test_trace_markers_sit_on_the_sampled_events", capture_marker_skewed),
    ("the capture marker spans the rows", "m1-traces.svg",
     "test_trace_markers_sit_on_the_sampled_events", capture_marker_truncated),
    ("the request is drawn as a high segment", "m1-traces.svg",
     "test_trace_markers_sit_on_the_sampled_events", start_high_segment_skewed),
    ("the request is high for the whole EXEC period", "m1-traces.svg",
     "test_trace_markers_sit_on_the_sampled_events", start_high_segment_cut_short),
    ("the strobe row is drawn where w_en read high", "m1-traces.svg",
     "test_trace_markers_sit_on_the_sampled_events", strobe_row_flattened),
    ("the completion sentence sits on the capture edge", "m1-traces.svg",
     "test_trace_markers_sit_on_the_sampled_events", completion_sentence_one_period_late),
    ("a lane's words stay with their lane", "m1-traces.svg",
     "test_trace_markers_sit_on_the_sampled_events", label_into_the_accepted_lane),
    ("the verdict digit reads its own disc", "m1-legality.svg",
     "test_legality_dots_follow_the_verdicts", verdict_digit_inverted),
    ("the CHECK disc is the predicate's answer", "m1-legality.svg",
     "test_legality_dots_follow_the_verdicts", check_dot_colour_flipped),
    ("the DEREF disc at the second top is the predicate's answer", "m1-legality.svg",
     "test_legality_dots_follow_the_verdicts", deref_dot_colour_flipped),
    ("a refusal is drawn, not left blank", "m1-legality.svg",
     "test_legality_dots_follow_the_verdicts", refusal_drawn_unfilled),
    ("each DEREF column is headed by its own heap top", "m1-legality.svg",
     "test_legality_dots_follow_the_verdicts", deref_headings_swapped),
    ("every row carries a decoding", "m1-legality.svg",
     "test_legality_dots_follow_the_verdicts", decoding_blanked),
    ("every witness has a row", "m1-legality.svg",
     "test_legality_dots_follow_the_verdicts", row_removed),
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
    ("the atlas states how many commands read", "m1-commands.svg",
     "test_atlas_prints_the_sweep", atlas_count_changed),
]


def run_test(test, panels):
    env = dict(os.environ, PYTHONPATH=os.path.join(ROOT, "src"), LISP15_FIGURE_DIR=panels)
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", f"tests/test_figures.py::{test}", "-q",
         "--tb=line", "-p", "no:cacheprovider"],
        capture_output=True, text=True, cwd=ROOT, env=env)
    text = proc.stdout + proc.stderr
    failed = re.search(r"^(\d+) failed", text, re.M)
    return proc.returncode, text, int(failed.group(1)) if failed else 0


def rewrite(path, fn):
    """Round-trip one panel through the write path, applying fn; return (changed, bytes)."""
    with open(path, "rb") as fh:
        original = fh.read()
    root = ET.fromstring(original)
    hits = fn(root)
    mutated = ET.tostring(root, encoding="utf-8", xml_declaration=True)
    with open(path, "wb") as fh:
        fh.write(mutated)
    return hits, mutated != original


def sweep(only=None, verbose=False):
    source = os.environ.get("LISP15_FIGURE_DIR") or ARCH
    work = tempfile.mkdtemp(prefix="lisp15-mutants-")
    try:
        for name in PANELS:
            src = os.path.join(source, name)
            assert os.path.exists(src), f"{name} is missing from {source}"
            shutil.copy2(src, os.path.join(work, name))

        # Baseline: the same write path, no mutation. Every selected test must still pass.
        for name in PANELS:
            rewrite(os.path.join(work, name), lambda root: 0)
        pristine = {name: open(os.path.join(work, name), "rb").read() for name in PANELS}
        for test in sorted({m[2] for m in MUTATIONS}):
            code, text, failed = run_test(test, work)
            if code != 0 or failed:
                print(f"BASELINE FAILS  {test}: a round-trip alone fails it")
                if verbose:
                    print(text[-2000:])
                return 1
        print(f"baseline: a no-op round-trip through the write path passes all "
              f"{len({m[2] for m in MUTATIONS})} selected tests")

        results = []
        for claim, figure, test, fn in MUTATIONS:
            if only and only not in claim and only not in test:
                continue
            path = os.path.join(work, figure)
            with open(path, "wb") as fh:
                fh.write(pristine[figure])
            hits, changed = rewrite(path, fn)
            if not hits or not changed:
                print(f"NO-OP       {claim} [{figure}]")
                results.append((claim, figure, "NO-OP"))
                continue
            code, text, failed = run_test(test, work)
            attributed = failed == 1 and f"{test} " in text
            if attributed:
                print(f"caught      {claim} [{figure}] -> {test}")
                results.append((claim, figure, "caught"))
            elif failed > 1 or "error" in text.lower():
                print(f"AMBIGUOUS   {claim} [{figure}]: {failed} failures")
                if verbose:
                    print(text[-2000:])
                results.append((claim, figure, "AMBIGUOUS"))
            else:
                print(f"NOT CAUGHT  {claim} [{figure}] -> {test}")
                if verbose:
                    print(text[-2000:])
                results.append((claim, figure, "NOT CAUGHT"))

        bad = [r for r in results if r[2] != "caught"]
        print(f"\n{len(results) - len(bad)} of {len(results)} named claims fail a test when "
              "broken")
        for claim, figure, status in bad:
            print(f"  {status}: {claim} [{figure}]")
        return 0 if not bad else 1
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("-k", default=None, help="only claims or tests containing this")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args()
    sys.exit(sweep(args.k, args.verbose))
