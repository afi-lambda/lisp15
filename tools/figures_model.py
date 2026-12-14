"""The facts the two new figures draw, derived from the machine, not typed.

Everything here is read from the module, the boot image or the mapped netlist,
and every claim is asserted before a figure is allowed to use it. If a number
in a figure is not produced by this module, it is not in the figure.

Bit order everywhere: the most significant bit is on the left. The only
exception is the name entry, whose characters run low byte first because the
packer does; that entry says so on the drawing.
"""

import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))

from lisp15 import boot, objects as O          # noqa: E402
from lisp15.m1 import M1                        # noqa: E402

NETLIST = os.path.join(HERE, "..", "build", "m1_netlist.v")

# Verdict codes used by the word plane.
MALFORMED, IMMEDIATE, DEAD, LIVE = 0, 1, 2, 3


def machine():
    return M1(boot.build_boot())


def regions():
    """Region name -> (bits per row, rows, occupied rows at reset)."""
    dut = machine()
    img = dut.image
    out = {
        "heap": (dut.heap.width, dut.heap.depth, img.hp),
        "stack": (dut.stack.width, dut.stack.depth, 0),
        "syms": (dut.syms.width, dut.syms.depth,
                 sum(1 for r in img.records if r)),
        "names": (dut.names.width, dut.names.depth,
                  sum(1 for n in img.names if n)),
        "ucode": (dut.ucode.width, dut.ucode.depth,
                  sum(1 for w in dut.ucode.init if w)),
        "rbuf": (dut.rbuf.width, dut.rbuf.depth, 0),
        "pbuf": (dut.pbuf.width, dut.pbuf.depth, 0),
    }
    # the shapes M0-R2 fixed; a change here is a design change, not a redraw
    assert out["heap"] == (36, 4096, 207), out["heap"]
    assert out["stack"][:2] == (90, 512), out["stack"]
    assert out["syms"] == (36, 512, 26), out["syms"]
    assert out["names"] == (144, 512, 26), out["names"]
    assert out["ucode"][:2] == (36, 256), out["ucode"]
    assert out["rbuf"][:2] == (8, 256) and out["pbuf"][:2] == (8, 256)
    return out


def measured_blocks(path=NETLIST):
    """Region -> number of mapped ECP5 block RAMs, from the netlist itself."""
    if not os.path.exists(path):
        return None
    inst = re.compile(r"\s+(DP16KD|PDPW16KD) #\(")
    name = re.compile(r"dut\.(\w+)\.mem\.")
    counts = {}
    lines = open(path).read().split("\n")
    for i, line in enumerate(lines):
        if inst.match(line):
            for j in range(i + 1, min(i + 80, len(lines))):
                s = lines[j].strip()
                if s.endswith("(") and not s.startswith("."):
                    hit = name.search(s)
                    assert hit, s
                    counts[hit.group(1)] = counts.get(hit.group(1), 0) + 1
                    break
    assert sum(counts.values()) in (13, 14), counts   # 14 DP16KD, 1 PDPW16KD pair
    return counts


def fields():
    """Region -> list of (label, msb, lsb, kind), MSB on the left.

    `kind` is "obj" where the field holds an 18-bit object and "raw" where it
    holds plain bits: the drawing shows a chip only for the first kind.
    """
    heap = [("cdr", 35, 18, "obj"), ("car", 17, 0, "obj")]
    syms = [("spare", 35, 27, "raw"), ("plist", 26, 9, "obj"),
            ("idx", 8, 0, "raw")]
    names = [("reserved", 143, 133, "raw"), ("len", 132, 128, "raw")]
    names += [(f"c{n}", 8 * n + 7, 8 * n, "raw") for n in range(15, -1, -1)]
    stack = [("kind", 89, 72, "raw"), ("tmp", 71, 54, "obj"),
             ("args", 53, 36, "obj"), ("env", 35, 18, "obj"),
             ("exp", 17, 0, "obj")]

    # car is the low half: verified against the packer, not against a comment
    assert O.make_cell(0x3FFFF, 0) == 0x3FFFF
    assert O.make_cell(0, 0x3FFFF) == 0x3FFFF << 18
    assert O.cell_car(0x12345 | (0x3ABCD << 18)) == 0x12345

    # symbol record: index low, plist high, both verified on every boot record
    img = boot.build_boot()
    for i, rec in enumerate(img.records):
        assert (rec & 0x1FF) == i, (i, rec)                  # index in 8:0
        assert (rec >> 9) == O.cons(img.plist[img.symbols[i]]), (i, rec)
        assert rec >> 27 == 0, (i, rec)                      # spare reads zero

    # name entry: character n in 8n+7:8n, length in 132:128, decoded and compared
    for name, entry in zip(img.symbols, img.names):
        chars = "".join(chr((entry >> (8 * n)) & 0x7F) for n in range(16))
        assert chars.startswith(name) and not chars[len(name):].strip("\x00"), name
        assert (entry >> 128) & 0x1F == len(name), name
        assert entry >> 133 == 0, name

    return {"heap": heap, "syms": syms, "names": names, "stack": stack}


def word_plane(hp):
    """262144 verdict codes, index = the object word itself."""
    plane = bytearray(1 << 18)
    for w in range(1 << 18):
        try:
            O.check(w)
        except O.InvalidObject:
            plane[w] = MALFORMED
            continue
        t = O.tag(w)
        if t == O.TAG_FIXNUM or (t == O.TAG_EXTENDED and O.subtag(w) == 0b00):
            plane[w] = IMMEDIATE          # the word is the value: nothing to follow
        elif O.is_live(w, hp):
            plane[w] = LIVE
        else:
            plane[w] = DEAD
    return plane


def plane_counts(hp):
    plane = word_plane(hp)
    counts = [0, 0, 0, 0]
    for code in plane:
        counts[code] += 1
    return counts


def plane_claims():
    """The four claims a drawing of the plane must not be allowed to break."""
    a, b = word_plane(207), word_plane(208)
    ca, cb = [0, 0, 0, 0], [0, 0, 0, 0]
    for code in a:
        ca[code] += 1
    for code in b:
        cb[code] += 1
    # malformed, immediate (fixnum or character), well formed but dead, live
    assert ca == [191808, 65664, 4439, 233], ca
    assert cb == [191808, 65664, 4438, 234], cb
    changed = [w for w in range(1 << 18) if a[w] != b[w]]
    assert changed == [0x100CF], [hex(w) for w in changed]
    return {"hp207": ca, "hp208": cb, "changed": changed[0]}


def witnesses():
    """The words the plane points at: (word, what it is, CHECK, DEREF at hp 207).

    The expected verdicts are written down here, so the drawing and the encoding
    are checked against a third statement rather than against each other.
    """
    table = [
        (0x00000, "FIXNUM 0", True, True),
        (0x0FFFF, "FIXNUM -1", True, True),
        (0x08000, "FIXNUM -32768", True, True),
        (0x10000, "CONS row 0", True, True),
        (0x100CE, "CONS row 206, last live row at hp 207", True, True),
        (0x100CF, "CONS row 207, the boundary", True, False),
        (0x1F0CF, "CONS 207 with reserved bits 15:12 set", False, False),
        (0x20000, "SYMBOL 0, NIL", True, True),
        (0x20008, "SYMBOL 8, CAR", True, True),
        (0x201FF, "SYMBOL 511, inside the store, never interned", True, False),
        (0x20200, "SYMBOL 512, past the symbol store", False, False),
        (0x28020, "FUNCTION 32, well formed, no table at M1", True, False),
        (0x28040, "FUNCTION 64, past the function table", False, False),
        (0x30041, "CHARACTER 'A'", True, True),
        (0x30080, "CHARACTER 128, past the character set", False, False),
        (0x34000, "SPECIAL, reserved at M1", False, False),
    ]
    out = []
    for word, what, ok, live in table:
        assert O.tag(word) == (word >> 16), word
        try:
            O.check(word)
            got_ok = True
        except O.InvalidObject:
            got_ok = False
        got_live = O.is_live(word, 207) if got_ok else False
        assert (got_ok, got_live) == (ok, live), (hex(word), what, got_ok, got_live)
        out.append((word, what, got_ok, got_live))
    assert 0x100CF in [w for w, _, _, _ in out]
    assert O.is_live(0x100CF, 208)          # same word, one row higher
    return out
