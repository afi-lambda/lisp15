"""M2 panel: the operand decides, not the command. Generated from m2-spec.json.

Nothing here is typed from prose. The class list, the counts, the predicates and the
actions all come out of the spec's classifier and action tables, and the spec's own
validator runs first: if `tools/m2_spec.py --check` would fail, this renderer aborts
rather than draw a claim the machine does not support.

Three things the review round decided and this file obeys:

  - the axis is the operand space, not time. M2 changes no timing; the M1 command
    panel already owns that, and v0.1's timing claim was false;
  - NIL is not a lane. It is symbol 0, drawn as an indented instance under the
    symbol row with the identical action, which is how "no branch" is shown rather
    than asserted;
  - the banner is read from the spec's own `status`, not typed here: while M2 was only
    specified it said so, and now that the RTL exists it says what has not been done
    (nothing has been on a board) rather than claiming a measurement.
"""

import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "src"))

import render_diagrams as d          # noqa: E402
import m2_spec as S                  # noqa: E402

OUT = os.environ.get("LISP15_FIGURE_OUT") or os.path.join(HERE, "..", "docs", "arch")
# the panel gate points this at a temporary directory so it can compare a render with the
# committed bytes without writing into the working tree

W, H = 1240, 986
INK = d.INK
HEAP_C = "#0f766e"                   # a read of the heap
SYMS_C = "#6d28d9"                   # a read of the symbol region
REFUSE_C = "#b91c1c"
GHOST = "#94a3b8"

ROWS = [("fixnum", "00"), ("live_cons", "01"), ("dead_cons", "01"),
        ("live_symbol", "10"), ("nil", "10"), ("dead_symbol", "10"),
        ("function", "10"), ("character", "11"), ("invalid", "11")]
TAG_GROUPS = [("00", 1), ("01", 2), ("10", 4), ("11", 2)]

ROW_Y0, ROW_H, ROW_GAP = 120, 46, 6
COL_TAG, COL_NAME, COL_BAR, COL_CDR, COL_CAR = 26, 92, 330, 512, 844


# How the spec's state variables are spelled on the page. The values are not
# typed here: m2_spec.state_of resolves them, and the validator asserts them.
STATE_WORDS = {"$hp": "hp", "$interned": "interned count", "$symbol_slots": 512,
               "$function_limit": 64, "$char_limit": 128}


def tests_of(spec, rule):
    """One rule's tests, in the spec's own notation."""
    bits = []
    for t in rule:
        f, op, val = t["field"], t["op"], t["value"]
        if f == "tag":
            bits.append(f"tag {val}")
        elif op == "eq":
            bits.append(f"{f} = {val}")
        elif op == "lt":
            shown = STATE_WORDS.get(val, val) if isinstance(val, str) and \
                val.startswith("$") else val
            bits.append(f"{f} < {shown}")
        elif op == "gte":
            shown = STATE_WORDS.get(val, val) if isinstance(val, str) and \
                val.startswith("$") else val
            bits.append(f"{f} \u2265 {shown}")
        elif op == "bits_nonzero":
            bits.append(f"bits {val[0]}:{val[1]} \u2260 0")
        elif op == "bits_zero":
            bits.append(f"bits {val[0]}:{val[1]} = 0")
    return bits


def rule_number(spec, cls):
    """The rule or rules that decide a class, as printed on the panel."""
    rules = spec["classifier"]["rules"]
    hits = [i + 1 for i, r in enumerate(rules) if r["class"] == cls]
    if not hits:
        return None
    return f"rule {hits[0]}" if len(hits) == 1 else \
        "rules " + ", ".join(str(h) for h in hits)


def predicate(spec, cls):
    """A class's own tests, labelled with the rank of the rule that decides it.

    The rules are ordered and the first match decides, so a class decided by rule 4 does
    not need the tests of rules 1-3 repeated beside it. The panel prints the whole ordered
    list underneath, which is the only honest way to show what "first match" means.
    """
    if cls == "invalid":
        return "whatever the encoding test rejects"
    rules = spec["classifier"]["rules"]
    index = [i for i, r in enumerate(rules) if r["class"] == cls][0]
    rule = rules[index]["all"]
    earlier = [r for r in rules[:index]]
    bits = []
    for t in rule:
        f, op, val = t["field"], t["op"], t["value"]
        if f == "tag":
            bits.append(f"tag {val}")
        elif op == "eq":
            bits.append(f"{f} = {val}")
        elif op == "lt":
            shown = STATE_WORDS.get(val, val) if isinstance(val, str) and val.startswith("$") else val
            bits.append(f"{f} < {shown}")
        elif op == "gte":
            shown = STATE_WORDS.get(val, val) if isinstance(val, str) and val.startswith("$") else val
            bits.append(f"{f} \u2265 {shown}")
        elif op == "bits_nonzero":
            bits.append(f"bits {val[0]}:{val[1]} \u2260 0")
    return ", ".join(bits)


def refusal_code(act, fallback, names=None):
    """The code a refusal names, so a panel can show two different refusals as two.

    The spec states refusals by name (`invalid`, `no_such_command`), which is what the
    validator checks; the panel has to resolve that name to the machine's number rather
    than print the global default for everything.
    """
    if not isinstance(act, dict):
        return fallback
    code = act.get("refuse")
    if isinstance(code, int):
        return code
    if names and code in names:
        return names[code]
    return fallback


def tag_of(spec, cls):
    """The tag bits a class's own rule names, or None if no single tag decides it.

    `invalid` is the case that matters: the encoding test rejects words under every
    tag, so filing it under one because its last rule happens to name one would say the
    malformed words live in one quarter of the space.
    """
    if cls == "invalid":
        return None
    for rule in spec["classifier"]["rules"]:
        if rule["class"] == cls:
            tags = [t["value"] for t in rule["all"] if t["field"] == "tag"]
            return tags[0] if len(tags) == 1 else None
    return None


def bar_width(count):
    """Log width: the counts run from 1 to 191808, so a linear bar shows one class."""
    return 6 + 118 * math.log10(count) / math.log10(1 << S.WORD_BITS)


def pill(x, y, w, h, label, fill):
    return [d.rect(x, y, w, h, fill, fill, rx=h / 2, sw=0.8),
            d.text(x + w / 2, y + h / 2 + 3.5, label, 8, "#ffffff", anchor="middle",
                   mono=True)]


def cell(x, y, w, h, act, err_code, names=None):
    """One conditional action: a region read with its field, or a barred refusal."""
    b = []
    if "result" in act:
        colour = HEAP_C if act["result"] == "heap" else SYMS_C
        where = "row" if act["result"] == "heap" else "index"
        b.append(d.rect(x, y, w, h, "#ffffff", colour, rx=4, sw=1.4))
        b.append(d.text(x + 10, y + h / 2 + 4,
                        f'{act["result"]}[{where}] \u2192 {act["field"]}', 10.5, INK,
                        mono=True))
        hi, lo = act["bits"]
        b += pill(x + w - 88, y + 8, 78, 15, f"{hi}:{lo}", colour)
        b.append(d.text(x + w - 88, y + h - 7, "the field it returns", 7, colour))
    else:
        b.append(d.rect(x, y, w, h, "#fff6f6", REFUSE_C, rx=4, sw=1.1, dash="3 3"))
        b.append(d.text(x + 10, y + h / 2 + 4,
                        f'no read \u2014 err = {refusal_code(act, err_code, names)}',
                        10.5, REFUSE_C, mono=True))
        cy = y + h / 2
        b.append(d.line(x + w - 62, cy, x + w - 14, cy, GHOST, 1.2, marker=False))
        b.append(d.line(x + w - 62, cy - 5, x + w - 62, cy + 5, GHOST, 1.2, marker=False))
        b.append(d.line(x + w - 14, cy - 5, x + w - 14, cy + 5, GHOST, 1.2, marker=False))
        b.append(d.line(x + w - 68, cy + 8, x + w - 8, cy - 8, REFUSE_C, 1.6,
                        marker=False))
    return b


def ruler(x, y, w, fields, title, note):
    """One 36-bit row, MSB on the left: bit numbers inside, named fields below."""
    b = [d.text(x, y - 10, title, 10, INK, weight="bold")]
    px = w / 36.0
    b.append(d.rect(x, y, w, 20, "#f8fafc", "#cbd5e1", rx=2, sw=0.9))
    for bit in range(0, 36, 4):
        bx = x + (35 - bit) * px
        b.append(d.line(bx, y, bx, y + (20 if bit % 8 else 13), "#cbd5e1", 0.7,
                        marker=False))
        b.append(d.text(bx + px / 2, y + 15, str(bit), 6.5, d.MUTED, anchor="middle",
                        mono=True))
    for name, hi, lo, colour, filled in fields:
        fx = x + (35 - hi) * px
        fw = (hi - lo + 1) * px
        b.append(d.rect(fx, y + 22, fw, 15, colour if filled else "#ffffff", colour,
                        rx=2, sw=1.1))
        b.append(d.text(fx + fw / 2, y + 33, f"{name} {hi}:{lo}", 7.5,
                        "#ffffff" if filled else colour, anchor="middle", mono=True))
    b.append(d.text(x, y + 52, note, 8, d.MUTED))
    return b


def banner(spec):
    """The head-line claim, taken from the spec so it cannot go stale on the drawing."""
    status = spec.get("status", "proposed")
    if status == "implemented":
        return "M2 \u2014 built in simulation; board smoke test recorded"
    if status.startswith("implemented"):
        return "M2 \u2014 built in simulation, not on the board"
    return "M2 \u2014 specified, not built"


def main(argv):
    spec = S.load()
    # the spec must pass its own check before a pixel is drawn
    S.check_claims(spec)
    S.check_actions(spec)
    stats = S.check_classifier(spec)
    S.check_derived(spec)

    # The panel's banner says "built in simulation". That is a claim about a run, so the
    # run happens here: the same model check and the same runner the tests use. A stub
    # with the right widths and command inventory cannot get past the runner, and a slice
    # or refusal code the table would reject cannot get past the check.
    import json

    import m2_fixtures
    import m2_run

    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs",
                           "m2", "m2-fixtures.json")) as f:
        table = json.load(f)
    m2_fixtures.check(spec, table)
    ran = m2_run.run_all(spec, table)
    # every row in the table, not a count typed here: the panel says how many fixtures ran
    assert len(ran) == len(table["fixtures"]), (len(ran), len(table["fixtures"]))

    counts = stats["counts"]
    total = sum(counts.values())
    assert total == 1 << S.WORD_BITS

    err_code = S.err_codes(spec)["invalid"]
    codes = S.err_codes(spec)
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs", "m2",
                           "m2-fixtures.json")) as f:
        n_fixtures = len(json.load(f)["fixtures"])
    # the drawing order is the spec's class order, which is the order the classifier
    # tries; the tag brackets are grouped from this, not from a typed table
    ORDER = list(S.CLASSES)
    cdr_lanes = [c for c in S.CLASSES if "result" in S.action(spec, "cdr", c)]
    car_lanes = [c for c in S.CLASSES if "result" in S.action(spec, "car", c)]

    body = d.head(W, H, "M2: the operand decides, not the command",
                  "every class of 18-bit word, classified by tag, payload and "
                  "liveness, and what each of the two new commands does with it")
    body.append(d.text(40, 78,
                       f"CDR accepts {len(cdr_lanes)} classes through two read paths: a row's "
                       f"cdr and a record's plist, with NIL on the second as symbol 0. CAR "
                       f"accepts {len(car_lanes)} class, one path. All other words are refused "
                       f"before any strobe.",
                       10, INK, weight="bold"))

    body.append(d.rect(1004, 22, 196, 26, "#fef3c7", "#b45309", rx=4, sw=1.1, dash="4 3"))
    body.append(d.text(1102, 40, banner(spec), 10, "#92400e",
                       weight="bold", anchor="middle"))

    for x, label in ((COL_NAME, "operand class"), (COL_BAR, f"words, of {total:,}"),
                     (COL_CDR, "CDR = 17"), (COL_CAR, "CAR = 16")):
        body.append(d.text(x, ROW_Y0 - 14, label, 9.5, INK, weight="bold"))

    for row, (cls, tag) in enumerate(ROWS):
        y = ROW_Y0 + row * (ROW_H + ROW_GAP)
        n = counts[cls]
        indent = 30 if cls == "nil" else 0
        body.append(d.rect(COL_NAME + indent, y, 224 - indent, ROW_H, "#ffffff",
                           "#e2e8f0", rx=3, sw=0.9))
        body.append(d.text(COL_NAME + indent + 8, y + 18, cls, 10.5, INK, mono=True))
        if cls != "nil":
            rank = rule_number(spec, cls)
            label = f"{rank}: " if rank else ""
            body.append(d.text(COL_NAME + indent + 8, y + 33, label + predicate(spec, cls),
                               7.5, d.MUTED, mono=True))
        if cls == "nil":
            rank = rule_number(spec, cls)
            body.append(d.text(COL_NAME + indent + 8, y + 33,
                               f"{rank}: symbol 0, same cell as above", 7, SYMS_C))
            body.append(d.text(COL_NAME + indent + 8, y + 42,
                               "drawn apart: its action is stated", 6.5, d.MUTED))

        bw = bar_width(n)
        body.append(d.rect(COL_BAR, y + 15, 126, 16, "#f8fafc", "#e2e8f0", rx=2, sw=0.6))
        body.append(d.rect(COL_BAR, y + 15, bw, 16,
                           {"live_cons": HEAP_C, "live_symbol": SYMS_C,
                            "nil": SYMS_C}.get(cls, "#cbd5e1"), "#94a3b8", rx=2,
                           sw=0.6))
        body.append(d.text(COL_BAR + 132, y + 27, f"{n:,}", 9, INK, mono=True))

        body += cell(COL_CDR, y, 312, ROW_H, S.action(spec, "cdr", cls), err_code,
                     codes)
        body += cell(COL_CAR, y, 312, ROW_H, S.action(spec, "car", cls), err_code,
                     codes)

    row_pitch = ROW_H + ROW_GAP
    # group the rows by the tag their own rule names; a class no single tag decides
    # (invalid) breaks the group and gets the word "any" instead of an invented bit
    groups, run, tag_here = [], [], None
    for row in ORDER:
        tag = tag_of(spec, row)
        if tag is not None and tag == tag_here:
            run.append(row)
        else:
            if run:
                groups.append((tag_here, run))
            run, tag_here = [row], tag
    if run:
        groups.append((tag_here, run))
    start = 0
    for tag, rows in groups:
        y = ROW_Y0 + start * row_pitch
        height = len(rows) * row_pitch - ROW_GAP
        x = COL_TAG + 8
        if tag is None:
            body.append(d.text(x - 4, y + height / 2 + 4, "01\n10\n11", 8,
                               "#b45309", anchor="end", mono=True))
        else:
            body.append(d.line(x, y, x, y + height, "#94a3b8", 1.2, marker=False))
            body.append(d.line(x, y, x + 6, y, "#94a3b8", 1.2, marker=False))
            body.append(d.line(x, y + height, x + 6, y + height, "#94a3b8", 1.2,
                               marker=False))
            body.append(d.text(x - 4, y + height / 2 + 4, tag, 10, INK, anchor="end",
                               mono=True))
        start += len(rows)

    ry = 610
    body += ruler(40, ry, 540,
                  [("car", 17, 0, HEAP_C, False), ("cdr", 35, 18, HEAP_C, True)],
                  "cons row \u2014 36 bits, car 17:0, cdr 35:18",
                  "CDR of a live cons returns the cdr field, CAR the car field. The row "
                  "is read whole, so neither needs a second port.")
    body += ruler(640, ry, 540,
                  [("index", 8, 0, SYMS_C, False), ("plist", 26, 9, SYMS_C, True),
                   ("unnamed", 35, 27, GHOST, False)],
                  "symbol record \u2014 36 bits, index 8:0, plist 26:9",
                  "CDR of a symbol returns the plist field. Bits 35:27 mean nothing in "
                  "M2, so they are drawn unnamed rather than labelled.")

    ky = 706
    body.append(d.text(40, ky, "key", 9.5, INK, weight="bold"))
    body.append(d.rect(80, ky - 9, 14, 12, "#ffffff", HEAP_C, rx=2, sw=1.4))
    body.append(d.text(100, ky, "reads the heap", 8.5, d.MUTED))
    body.append(d.rect(196, ky - 9, 14, 12, "#ffffff", SYMS_C, rx=2, sw=1.4))
    body.append(d.text(216, ky, "reads the symbol region", 8.5, d.MUTED))
    body.append(d.rect(346, ky - 9, 14, 12, "#fff6f6", REFUSE_C, rx=2, sw=1.1,
                       dash="3 3"))
    body.append(d.text(366, ky, "refused before any strobe", 8.5, d.MUTED))
    body.append(d.text(516, ky,
                       "tag brackets are bits 17:16; bar widths are logarithmic, the "
                       "counts beside them are exact", 8.5, d.MUTED))

    body.append(d.text(40, ky + 28, "what M2 does not change", 10, INK, weight="bold"))
    body.append(d.text(40, ky + 44,
                       "every command takes three edges, CHECK included: operand latched "
                       "entering EXEC, strobes during EXEC, err leaving EXEC,", 8.5,
                       d.MUTED))
    body.append(d.text(40, ky + 58,
                       "done leaving DONE. A read captures a region's output; a predicate "
                       "captures a verdict computed from the latched operands, and that is "
                       "the whole difference.", 8.5, d.MUTED))

    body.append(d.text(660, ky + 28, "what the picture is not", 10, INK, weight="bold"))
    body.append(d.text(660, ky + 44,
                       f"Not a measurement of hardware: the lanes are run in simulation by "
                       f"the {n_fixtures} fixtures, and no bitstream exists, so the", 8.5,
                       d.MUTED))
    body.append(d.text(660, ky + 58,
                       "panel says simulation rather than measurement. The counts are the "
                       "proved part \u2014 an exhaustive Python classification at the boot "
                       "state, 262144 words, with check and is_live agreeing on every one of",
                       8.5, d.MUTED))
    body.append(d.text(660, ky + 72,
                       "them; the lanes above are the finite set of RTL fixture runs.",
                       8.5, d.MUTED))

    gy = 800
    body.append(d.text(40, gy, "not in M2:", 8.5, d.MUTED, weight="bold"))
    ghosts = S.claim(spec, "M2-19")["value"]["not_in_m2"]
    by_milestone = {}
    for name, ms in ghosts.items():
        by_milestone.setdefault(ms, []).append(name.replace("_", " "))
    x = 104
    for ms in sorted(by_milestone):
        text = f"{ms} " + ", ".join(sorted(by_milestone[ms]))
        body.append(d.text(x, gy, text, 8, GHOST))
        x += 10 + 4.9 * len(text)

    rules = spec["classifier"]["rules"]
    body.append(d.text(40, 826, "the classifier's rules, in the order it tries them",
                       10, INK, weight="bold"))
    for i, rule in enumerate(rules):
        col = 40 + (i // 7) * 610
        row = 844 + (i % 7) * 14
        body.append(d.text(col, row, f"{i + 1}. {rule['class']}", 8.5, INK, mono=True))
        body.append(d.text(col + 120, row, ", ".join(tests_of(spec, rule["all"])), 7.5,
                           d.MUTED, mono=True))

    body.append(d.text(40, 946,
                       "generated from docs/m2/m2-spec.json by tools/render_m2.py, which runs "
                       "the validator and then the fixture runner, and refuses to draw if "
                       "either fails.", 8, d.MUTED))
    body.append(d.text(40, 960,
                       "The banner is the spec's own status. The list above is the rule order "
                       "the spec states, invalid rules included; the class column names the "
                       "rank of the rule that decides it.", 8, d.MUTED))

    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, "m2-dispatch.svg")
    with open(path, "w") as f:
        f.write(d.svg(W, H, body))
    print(path, os.path.getsize(path))
    for cls in S.CLASSES:
        cdr = S.action(spec, "cdr", cls)
        car = S.action(spec, "car", cls)
        print(f"  {cls:<12} {counts[cls]:>7}  cdr={cdr.get('result') or 'refuse'}"
              f"  car={car.get('result') or 'refuse'}")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
