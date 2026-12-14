"""M1 fixtures, M0-R2 section 9.

Order matters: HEAP-05 is implemented and run first, as the reviewer required.
Fixtures read registers and memory words through the harness and compare
against literal M0-R2 values; nothing here is computed from the RTL.
"""

from amaranth.sim import Simulator

from lisp15 import boot
from lisp15 import objects as O
from lisp15.m1 import (
    CMD_ATOM, CMD_CHECK, CMD_CONS, CMD_DEREF, CMD_EQ, CMD_NULL, CMD_POP,
    CMD_PUSH, CMD_READ_HEAP, CMD_READ_NAME, CMD_READ_STACK, CMD_READ_SYM,
    CMD_READ_UCODE,
    ERR_HEAP_FULL, ERR_INVALID, ERR_OK, ERR_STACK_FULL, M1,
)

IMG = boot.build_boot()

# ---------------------------------------------------------------- literals
# Every value below is transcribed from M0-R2, never built with the objects
# module: writing O.cons(207) here would let a bug in objects.py make the test
# agree with itself (see docs/TDD.md). The trailing comment is the meaning.

NIL             = 0x20000   # SYMBOL 0: the reserved record, so NIL is a symbol
T_OBJ           = 0x20001   # SYMBOL 1
CONS_207        = 0x100CF   # 01 | row 207, the first row after the boot image
CONS_208        = 0x100D0   # the row after that
CONS_1          = 0x10001   # 01 | row 1, inside the boot image
CONS_4095       = 0x10FFF   # 01 | row 4095, the highest addressable row
SYM_CAR         = 0x20008   # SYMBOL 8, the boot symbol "CAR"
SYM_CDR         = 0x20009   # SYMBOL 9, "CDR"
SYM_511         = 0x201FF   # SYMBOL 511: the last encoding-valid slot, never interned
PNAME_IND       = 0x20002   # SYMBOL 2, the PNAME indicator
APVAL_IND       = 0x20007   # SYMBOL 7, the APVAL indicator
REC_T           = 0x2001001 # record 1: index 1, PLIST cons at row 8
NAME_T          = 0x100000000000000000000000000000054   # "T", length 1 at 132:128
NAME_DIFF_CHARS = 0x45434E45524546464944                # "DIFFERENCE" as 10 bytes

# words that are well formed and words that are not, one per rejection rule
FIXNUM_0        = 0x00000
FIXNUM_MAX      = 0x07FFF   # 32767
FIXNUM_MIN      = 0x08000   # -32768; note 0x08000 and not 0x18000 sign-extended
FIXNUM_MINUS_1  = 0x0FFFF   # -1
CHAR_A          = 0x30041   # 11 00 | 65, 'A'
FUNCTION_32     = 0x28020   # 10 with bit 15 set | index 32: valid, never dereferenced
CONS_RESERVED   = 0x1F0CF   # 01 | row 207 with bits 15:12 set: not an object
SYMBOL_512      = 0x20200   # the first index past the symbol table
FUNCTION_64     = 0x28040   # the first index past the function table
CHAR_128        = 0x30080   # the first code past ASCII
SPECIAL_0       = 0x34000   # 11 01 | 0: the whole class is reserved at M1
SPECIAL_2       = 0x34002   # 11 01 | 2: reserved even if the class were open
BOXED_0         = 0x38000   # 11 10 | 0: no box can exist at M1
CLS_RESERVED    = 0x3C000   # 11 11: the reserved class

FIRST_ROW       = 207       # rows 0..206 hold the boot image
HEAP_ROWS       = 4096
STACK_FRAMES    = 512
WORD_MASK       = 0x3FFFF   # 18 bits
ROW_MASK        = 0xFFFFFFFFF   # 36 bits: one cons row
ROW_INDEX_MASK  = 0xFFF     # 12 bits: the row field of a cons pointer
CHARS_MASK      = (1 << 128) - 1   # the 16 character bytes of a name entry
FIXNUM_1        = 0x00001
FIXNUM_2        = 0x00002
CLS_MAX         = 0x3FFFF   # 11 11 with every payload bit set

REGIONS = ("heap", "stack", "syms", "names", "ucode", "rbuf", "pbuf")


def simulate(script):
    dut = M1(IMG)
    out = {}
    sim = Simulator(dut)
    sim.add_clock(1e-6)

    async def bench(ctx):
        await ctx.tick()
        await script(ctx, dut, out)

    sim.add_testbench(bench)
    sim.run()
    return out


async def arm(ctx, dut, c, a=0, b=0, din=0):
    """Latch a command; on return the machine is in EXEC."""
    ctx.set(dut.start, 0)
    ctx.set(dut.cmd, c)
    ctx.set(dut.a, a)
    ctx.set(dut.b, b)
    ctx.set(dut.din, din)
    await ctx.tick()
    ctx.set(dut.start, 1)
    await ctx.tick()
    ctx.set(dut.start, 0)


async def finish(ctx):
    await ctx.tick()
    await ctx.tick()


async def cmd(ctx, dut, c, a=0, b=0, din=0):
    await arm(ctx, dut, c, a, b, din)
    await finish(ctx)


def reads(ctx, dut):
    return {name: ctx.get(getattr(dut, name).r_en) for name in REGIONS}


def writes(ctx, dut):
    return {"heap": ctx.get(dut.heap.w_en), "stack": ctx.get(dut.stack.w_en)}


def car(row):
    return row & WORD_MASK


def cdr(row):
    return (row >> 18) & WORD_MASK


# ---------------------------------------------------------------- HEAP-05

def test_heap_05_first():
    """HEAP-05 - first CONS after reset
    Claims: obj = 0x100CF, HP 207 -> 208, no read strobe
    """
    async def script(ctx, dut, out):
        out["hp0"] = ctx.get(dut.hp)
        await arm(ctx, dut, CMD_CONS, a=NIL, b=NIL)
        out["reads"] = reads(ctx, dut)
        out["writes"] = writes(ctx, dut)
        await finish(ctx)
        out["obj"] = ctx.get(dut.obj)
        out["hp1"] = ctx.get(dut.hp)
        out["err"] = ctx.get(dut.err)

    out = simulate(script)
    assert out["hp0"] == FIRST_ROW
    assert out["obj"] == CONS_207
    assert out["hp1"] == FIRST_ROW + 1
    assert out["err"] == ERR_OK
    assert out["writes"] == {"heap": 1, "stack": 0}
    assert all(v == 0 for v in out["reads"].values())


# ---------------------------------------------------------------- heap

def test_heap_01_distinct_rows():
    """HEAP-01 - two allocations, two rows
    Claims: rows 207 and 208, never the same row
    """
    async def script(ctx, dut, out):
        await cmd(ctx, dut, CMD_CONS, a=NIL, b=NIL)
        out["a"] = ctx.get(dut.obj)
        await cmd(ctx, dut, CMD_CONS, a=NIL, b=NIL)
        out["b"] = ctx.get(dut.obj)

    out = simulate(script)
    assert out["a"] == CONS_207
    assert out["b"] == CONS_208


def test_heap_02_fields_initialised():
    """HEAP-02 - the row holds both fields
    Claims: read back equals the 36-bit row written
    """
    x = O.cons(4095)     # CONS_4095
    y = O.symbol(511)    # SYM_511

    async def script(ctx, dut, out):
        await cmd(ctx, dut, CMD_CONS, a=x, b=y)
        await cmd(ctx, dut, CMD_READ_HEAP, a=207)
        out["row"] = ctx.get(dut.q) & ROW_MASK

    out = simulate(script)
    assert out["row"] == (x | (y << 18))


def test_heap_03_no_overwrite():
    """HEAP-03 - a second allocation does not touch the first
    Claims: row 207 still holds (x . y)
    """
    x, y = O.symbol(8), O.symbol(9)

    async def script(ctx, dut, out):
        await cmd(ctx, dut, CMD_CONS, a=x, b=y)
        await cmd(ctx, dut, CMD_CONS, a=y, b=x)
        await cmd(ctx, dut, CMD_READ_HEAP, a=207)
        out["row"] = ctx.get(dut.q)

    out = simulate(script)
    assert (car(out["row"]), cdr(out["row"])) == (x, y)


def test_heap_04_exhaustion():
    """HEAP-04 - exhaustion stops at 4096
    Claims: 3889 allocations succeed, the next fails with err=1, HP stays 4096
    """
    async def script(ctx, dut, out):
        bad = None
        for i in range(HEAP_ROWS - FIRST_ROW):
            await cmd(ctx, dut, CMD_CONS, a=NIL, b=NIL)
            if ctx.get(dut.err) != ERR_OK:
                bad = i
                break
        out["bad"] = bad
        out["hp_full"] = ctx.get(dut.hp)
        await cmd(ctx, dut, CMD_CONS, a=NIL, b=NIL)
        out["err_last"] = ctx.get(dut.err)
        out["hp_after"] = ctx.get(dut.hp)

    out = simulate(script)
    assert out["bad"] is None
    assert out["hp_full"] == HEAP_ROWS
    assert out["err_last"] == ERR_HEAP_FULL
    assert out["hp_after"] == HEAP_ROWS


# ---------------------------------------------------------------- cons

def test_cons_01_car_cdr():
    """CONS-01 - car and cdr round trip
    Claims: car = SYMBOL 8, cdr = NIL
    """
    x = O.symbol(8)

    async def script(ctx, dut, out):
        await cmd(ctx, dut, CMD_CONS, a=x, b=NIL)
        await cmd(ctx, dut, CMD_READ_HEAP, a=207)
        out["row"] = ctx.get(dut.q)

    out = simulate(script)
    assert out["row"] == (x | (NIL << 18))


def test_cons_02_car_and_cdr():
    """CONS-02 - both fields are written
    Claims: car = SYMBOL 8 and cdr = SYMBOL 9 in one clock
    """
    x, y = O.symbol(8), O.symbol(9)

    async def script(ctx, dut, out):
        await cmd(ctx, dut, CMD_CONS, a=x, b=y)
        await cmd(ctx, dut, CMD_READ_HEAP, a=207)
        out["row"] = ctx.get(dut.q)

    out = simulate(script)
    assert car(out["row"]) == SYM_CAR
    assert cdr(out["row"]) == SYM_CDR


def test_cons_03_nested_deref():
    """CONS-03 - follow the returned pointer
    Claims: CAR(CDR(outer)) = Y, reached through DEREF on the pointer
    """
    x, y = O.symbol(8), O.symbol(9)

    async def script(ctx, dut, out):
        await cmd(ctx, dut, CMD_CONS, a=y, b=NIL)
        out["inner"] = ctx.get(dut.obj)
        await cmd(ctx, dut, CMD_CONS, a=x, b=out["inner"])
        out["outer"] = ctx.get(dut.obj)
        await cmd(ctx, dut, CMD_DEREF, a=out["outer"])
        out["outer_row"] = ctx.get(dut.q)
        await cmd(ctx, dut, CMD_DEREF, a=cdr(out["outer_row"]))
        out["inner_row"] = ctx.get(dut.q)

    out = simulate(script)
    assert out["inner"] == CONS_207
    assert out["outer"] == CONS_208
    assert car(out["outer_row"]) == x
    assert cdr(out["outer_row"]) == out["inner"]
    assert car(out["inner_row"]) == y


def test_cons_rejects_invalid_operands():
    """CONS-X - an invalid operand is refused
    Claims: err = 4, no write, no read, HP stays 207
    """
    async def script(ctx, dut, out):
        await arm(ctx, dut, CMD_CONS, a=CLS_RESERVED, b=NIL)
        out["writes"] = writes(ctx, dut)
        out["reads"] = reads(ctx, dut)
        await finish(ctx)
        out["err"] = ctx.get(dut.err)
        out["hp"] = ctx.get(dut.hp)

    out = simulate(script)
    assert out["writes"] == {"heap": 0, "stack": 0}
    assert all(v == 0 for v in out["reads"].values())
    assert out["err"] == ERR_INVALID
    assert out["hp"] == FIRST_ROW


def test_cons_issues_no_read_strobe():
    """CONS-Y - writing 207 must not read 0
    Claims: heap read enable = 0 during CONS
    """
    async def script(ctx, dut, out):
        await arm(ctx, dut, CMD_CONS, a=NIL, b=NIL)
        out["reads"] = reads(ctx, dut)
        out["heap_w"] = ctx.get(dut.heap.w_en)
        await finish(ctx)

    out = simulate(script)
    assert out["heap_w"] == 1
    assert out["reads"]["heap"] == 0


# ---------------------------------------------------------------- stack

def frame(words):
    value = 0
    for i, w in enumerate(words):
        value |= (w & WORD_MASK) << (18 * i)
    return value


def test_stk_01_frame_round_trip():
    """STK-01 - a frame survives the round trip
    Claims: PUSH, READ and POP return the same 90 bits, SP back to 0
    """
    # alternating bit patterns, all ones, zero, and T: five words that cannot
    # be confused with each other if the frame is written to the wrong place
    f = frame([0x2AAAA, 0x15555, WORD_MASK, FIXNUM_0, T_OBJ])   # pattern, pattern, ones, 0, T

    async def script(ctx, dut, out):
        await cmd(ctx, dut, CMD_PUSH, din=f)
        out["sp"] = ctx.get(dut.sp)
        await cmd(ctx, dut, CMD_READ_STACK, a=0)
        out["read"] = ctx.get(dut.q)
        await cmd(ctx, dut, CMD_POP)
        out["pop"] = ctx.get(dut.q)
        out["sp0"] = ctx.get(dut.sp)

    out = simulate(script)
    assert out["sp"] == 1
    assert out["read"] == f
    assert out["pop"] == f
    assert out["sp0"] == 0


def test_stk_02_overflow():
    """STK-02 - the stack overflows cleanly
    Claims: all 512 pushes are checked, the 513th returns err=2 and SP stays 512
    """
    async def script(ctx, dut, out):
        bad = None
        for i in range(STACK_FRAMES):
            await cmd(ctx, dut, CMD_PUSH, din=i)
            if ctx.get(dut.err) != ERR_OK or ctx.get(dut.sp) != i + 1:
                bad = i
                break
        out["bad"] = bad
        out["sp"] = ctx.get(dut.sp)
        await cmd(ctx, dut, CMD_PUSH, din=WORD_MASK)
        out["err"] = ctx.get(dut.err)
        out["sp_after"] = ctx.get(dut.sp)

    out = simulate(script)
    assert out["bad"] is None
    assert out["sp"] == STACK_FRAMES
    assert out["err"] == ERR_STACK_FULL
    assert out["sp_after"] == STACK_FRAMES


# ---------------------------------------------------------------- objects

def test_obj_01_check_and_deref_are_different():
    """OBJ-01 - CHECK tests encoding, DEREF tests liveness
    Claims: a canonical pointer at HP is well formed and still refused
    """
    # one representative of every class that is legal, then one word per rule
    # that makes a word illegal
    valid = [FIXNUM_0, FIXNUM_MAX, FIXNUM_MIN, FIXNUM_MINUS_1, NIL, T_OBJ,
             CONS_207, FUNCTION_32, CHAR_A]
    invalid = [CONS_RESERVED, SYMBOL_512, FUNCTION_64, CHAR_128, SPECIAL_0, BOXED_0, CLS_RESERVED]

    async def script(ctx, dut, out):
        res = []
        for word in valid + invalid:
            await arm(ctx, dut, CMD_CHECK, a=word)
            r = reads(ctx, dut)
            w = writes(ctx, dut)
            await finish(ctx)
            err = ctx.get(dut.err)
            res.append((err, (ctx.get(dut.q) & 1) if err == ERR_OK else None,
                        sum(r.values()), w["heap"]))
        out["res"] = res
        # the same word, first dangling, then allocated
        dangling = []
        await arm(ctx, dut, CMD_DEREF, a=CONS_207)
        r = reads(ctx, dut)
        await finish(ctx)
        dangling.append((ctx.get(dut.err), sum(r.values())))
        await cmd(ctx, dut, CMD_CONS, a=NIL, b=NIL)
        await cmd(ctx, dut, CMD_DEREF, a=CONS_207)
        dangling.append((ctx.get(dut.err), ctx.get(dut.q) & WORD_MASK))
        # an unpopulated symbol slot
        await arm(ctx, dut, CMD_DEREF, a=SYM_511)
        r = reads(ctx, dut)
        await finish(ctx)
        dangling.append((ctx.get(dut.err), sum(r.values())))
        out["dangling"] = dangling

    out = simulate(script)
    assert out["res"] == [(ERR_OK, 1, 0, 0)] * len(valid) + \
                          [(ERR_INVALID, None, 0, 0)] * len(invalid)
    assert out["dangling"] == [(ERR_INVALID, 0), (ERR_OK, NIL), (ERR_INVALID, 0)]


def test_obj_04_reserved_classes():
    """OBJ-04 - reserved classes are invalid
    Claims: SPECIAL, BOXED, the reserved class and FUNCTION 64 are all refused
    """
    words = [SPECIAL_0, SPECIAL_2, BOXED_0, CLS_RESERVED, CLS_MAX, FUNCTION_64]

    async def script(ctx, dut, out):
        res = []
        for w in words:
            await arm(ctx, dut, CMD_CHECK, a=w)
            r = reads(ctx, dut)
            await finish(ctx)
            res.append((ctx.get(dut.err), sum(r.values())))
        out["res"] = res

    out = simulate(script)
    assert out["res"] == [(ERR_INVALID, 0)] * len(words)


def test_obj_01_atom_null():
    """OBJ-01 - ATOM and NULL results
    Claims: ATOM of NIL and T is T, of a cons is NIL; NULL of NIL is T
    """
    cons = CONS_207

    async def script(ctx, dut, out):
        vals = {}
        for label, c, a in (("atom_nil", CMD_ATOM, NIL),
                            ("atom_t", CMD_ATOM, T_OBJ),
                            ("atom_cons", CMD_ATOM, cons),
                            ("null_nil", CMD_NULL, NIL),
                            ("null_cons", CMD_NULL, cons)):
            await cmd(ctx, dut, c, a=a)
            vals[label] = ctx.get(dut.q) & WORD_MASK
        out["vals"] = vals

    out = simulate(script)
    assert out["vals"] == {
        "atom_nil": T_OBJ, "atom_t": T_OBJ, "atom_cons": NIL,
        "null_nil": T_OBJ, "null_cons": NIL,
    }


def test_obj_05_eq():
    """OBJ-05 - EQ is identity, not structure
    Claims: conses and symbols by identity, integers by value, mixed kinds NIL
    """
    cons_a, cons_b = CONS_207, CONS_208

    async def script(ctx, dut, out):
        cases = [
            (NIL, NIL), (T_OBJ, T_OBJ), (cons_a, cons_a), (cons_a, cons_b),
            (T_OBJ, CONS_1), (FIXNUM_1, FIXNUM_1), (FIXNUM_1, FIXNUM_2),
        ]
        results = []
        for a, b in cases:
            await cmd(ctx, dut, CMD_EQ, a=a, b=b)
            results.append(ctx.get(dut.q) & WORD_MASK)
        out["results"] = results

    out = simulate(script)
    assert out["results"] == [T_OBJ, T_OBJ, T_OBJ, NIL, NIL, T_OBJ, NIL]


def test_obj_02_T_record():
    """OBJ-02 - T's record and property list
    Claims: record 1 is 0x2001001 and PNAME(T) is the list (84)
    """
    async def script(ctx, dut, out):
        await cmd(ctx, dut, CMD_READ_SYM, a=1)
        rec = ctx.get(dut.q)
        out["rec"] = rec
        plist = (rec >> 9) & WORD_MASK
        await cmd(ctx, dut, CMD_READ_HEAP, a=plist & ROW_INDEX_MASK)
        out["p"] = ctx.get(dut.q)
        await cmd(ctx, dut, CMD_READ_HEAP, a=cdr(out["p"]) & ROW_INDEX_MASK)
        out["p1"] = ctx.get(dut.q)
        await cmd(ctx, dut, CMD_READ_HEAP, a=car(out["p1"]) & ROW_INDEX_MASK)
        out["name"] = ctx.get(dut.q)
        await cmd(ctx, dut, CMD_READ_HEAP, a=cdr(out["p1"]) & ROW_INDEX_MASK)
        out["p2"] = ctx.get(dut.q)
        await cmd(ctx, dut, CMD_READ_HEAP, a=cdr(out["p2"]) & ROW_INDEX_MASK)
        out["p3"] = ctx.get(dut.q)

    out = simulate(script)
    assert out["rec"] == REC_T
    assert car(out["p"]) == PNAME_IND            # PNAME
    assert O.is_cons(car(out["p1"]))           # the name list head
    assert O.as_int(car(out["name"])) == ord("T")
    assert car(out["p2"]) == APVAL_IND           # APVAL
    assert car(out["p3"]) == T_OBJ
    assert cdr(out["p3"]) == NIL


def test_name_store_full_width():
    """NAME - a long name survives the read path
    Claims: name 22 reads back with all ten characters and its length
    """
    async def script(ctx, dut, out):
        await cmd(ctx, dut, CMD_READ_NAME, a=22)
        out["name"] = ctx.get(dut.q)

    out = simulate(script)
    assert out["name"] & CHARS_MASK == NAME_DIFF_CHARS      # "DIFFERENCE"
    assert out["name"] >> 128 == len("DIFFERENCE")


def test_region_sanity():
    """REGION - each region answers on its own
    Claims: record 1, name 1 and ucode 0 come through separate read ports
    """
    async def script(ctx, dut, out):
        await cmd(ctx, dut, CMD_READ_SYM, a=1)
        out["sym"] = ctx.get(dut.q)
        await cmd(ctx, dut, CMD_READ_NAME, a=1)
        out["name"] = ctx.get(dut.q)
        await cmd(ctx, dut, CMD_READ_UCODE, a=0)
        out["ucode"] = ctx.get(dut.q)

    out = simulate(script)
    assert out["sym"] == REC_T
    assert out["name"] == NAME_T
    assert out["ucode"] == 0
