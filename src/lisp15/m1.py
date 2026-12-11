"""M1 machine: objects, heap, control stack, symbol table, name store.

This is the M1 scope only. There is no evaluator: the harness drives a small
command port and reads memory and registers back. A command takes three clocks
(latch, execute, capture).

Read ports are enabled only for the command that needs them, so an invalid or
unrelated command issues no memory strobe and no read/write same-address
collision can occur.

Encoding validity (check) and liveness are separate rules, as M0-R2 section 2
requires: CHECK answers the first and never touches memory; DEREF answers the
second and refuses a canonical pointer to an unallocated row.
"""

from amaranth import Cat, Elaboratable, Module, Mux, Signal

from . import boot, objects as O
from .mem import Region

CMD_NOP = 0
CMD_CONS = 1
CMD_READ_HEAP = 2
CMD_READ_SYM = 3
CMD_READ_NAME = 4
CMD_PUSH = 5
CMD_POP = 6
CMD_READ_STACK = 7
CMD_READ_UCODE = 8
CMD_READ_RBUF = 9
CMD_READ_PBUF = 10
CMD_CHECK = 11
CMD_ATOM = 12
CMD_NULL = 13
CMD_EQ = 14
CMD_DEREF = 15

ERR_OK = 0
ERR_HEAP_FULL = 1
ERR_STACK_FULL = 2
ERR_STACK_EMPTY = 3
ERR_INVALID = 4

TAG_SHIFT = 16


class M1(Elaboratable):
    def __init__(self, image=None):
        self.image = image or boot.build_boot()
        self.start = Signal()
        self.cmd = Signal(4)
        self.a = Signal(18)
        self.b = Signal(18)
        self.din = Signal(90)
        self.q = Signal(144)
        self.obj = Signal(18)
        self.err = Signal(3)
        self.hp = Signal(13, init=self.image.hp)
        self.sp = Signal(10)
        self.done = Signal()

        img = self.image
        self.heap = Region(36, O.HEAP_CELLS, init=img.heap)
        self.stack = Region(90, 512)
        self.syms = Region(36, O.SYMBOL_SLOTS, init=img.records)
        self.names = Region(144, O.SYMBOL_SLOTS, init=img.names)
        self.ucode = Region(36, 256, init=[0] * 256)
        self.rbuf = Region(8, 256)
        self.pbuf = Region(8, 256)

    def elaborate(self, platform):
        m = Module()
        heap, stack, syms, names = self.heap, self.stack, self.syms, self.names
        ucode, rbuf, pbuf = self.ucode, self.rbuf, self.pbuf
        m.submodules.heap = heap
        m.submodules.stack = stack
        m.submodules.syms = syms
        m.submodules.names = names
        m.submodules.ucode = ucode
        m.submodules.rbuf = rbuf
        m.submodules.pbuf = pbuf

        # 1 -- latched command. Everything below decodes these registers,
        # never self.cmd/self.a, so a command cannot change meaning while it
        # is being executed.
        cmd_r = Signal(4)
        a_r = Signal(18)
        b_r = Signal(18)
        din_r = Signal(90)

        # 2 -- two questions, two signals. valid_of answers "is this word a
        # well-formed object" from its bits alone. live_of answers "may it be
        # dereferenced" and needs hp and the interned-symbol count. CHECK uses
        # the first, DEREF needs both (M0-R2 section 2).
        def valid_of(sig, name):
            v = Signal(name=name)
            with m.Switch(sig[TAG_SHIFT:18]):
                with m.Case(O.TAG_FIXNUM):
                    m.d.comb += v.eq(1)
                with m.Case(O.TAG_CONS):
                    m.d.comb += v.eq(sig[12:16] == 0)
                with m.Case(O.TAG_SYMBOL):
                    with m.If(sig[15]):
                        m.d.comb += v.eq(sig[:15] < O.FUNCTION_LIMIT)
                    with m.Else():
                        m.d.comb += v.eq(sig[:15] < O.SYMBOL_SLOTS)
                with m.Default():
                    with m.If(sig[14:16] == 0):
                        m.d.comb += v.eq(sig[:14] < O.CHAR_LIMIT)
                    with m.Else():
                        m.d.comb += v.eq(0)
            return v

        def live_of(sig, valid, name):
            v = Signal(name=name)
            tag = Signal(2)
            m.d.comb += tag.eq(sig[TAG_SHIFT:18])
            with m.If(~valid):
                m.d.comb += v.eq(0)
            with m.Elif(tag == O.TAG_CONS):
                m.d.comb += v.eq(sig[:12] < self.hp)
            with m.Elif(tag == O.TAG_SYMBOL):
                with m.If(sig[15]):
                    m.d.comb += v.eq(0)          # no function table at M1
                with m.Else():
                    m.d.comb += v.eq(sig[:15] < O.SYMBOL_LIMIT)
            with m.Else():
                m.d.comb += v.eq(1)              # fixnums and characters
            return v

        a_valid = valid_of(a_r, "a_valid")
        b_valid = valid_of(b_r, "b_valid")
        a_live = live_of(a_r, a_valid, "a_live")
        a_is_cons = Signal()
        a_is_sym = Signal()
        m.d.comb += [
            a_is_cons.eq(a_r[TAG_SHIFT:18] == O.TAG_CONS),
            a_is_sym.eq((a_r[TAG_SHIFT:18] == O.TAG_SYMBOL) & ~a_r[15]),
        ]

        deref_ok = a_live & (a_is_cons | a_is_sym)
        deref_heap = (cmd_r == CMD_DEREF) & deref_ok & a_is_cons
        deref_syms = (cmd_r == CMD_DEREF) & deref_ok & a_is_sym

        # 3 -- addresses are driven all the time; only the strobe asserted in
        # EXEC turns an address into a read.
        with m.If(cmd_r == CMD_POP):
            m.d.comb += stack.r_addr.eq((self.sp - 1)[:9])
        with m.Else():
            m.d.comb += stack.r_addr.eq(a_r[:9])
        m.d.comb += [
            heap.r_addr.eq(a_r[:12]),
            syms.r_addr.eq(a_r[:9]),
            names.r_addr.eq(a_r[:9]),
            ucode.r_addr.eq(a_r[:8]),
            rbuf.r_addr.eq(a_r[:8]),
            pbuf.r_addr.eq(a_r[:8]),
        ]

        # 4 -- the three clocks. IDLE latches the command, EXEC decides and
        # asserts strobes, DONE commits q/obj/hp/sp. No memory is written
        # outside EXEC and no result is captured outside DONE.
        with m.FSM():
            with m.State("IDLE"):
                m.d.sync += self.done.eq(0)
                with m.If(self.start):
                    m.d.sync += [
                        cmd_r.eq(self.cmd),
                        a_r.eq(self.a),
                        b_r.eq(self.b),
                        din_r.eq(self.din),
                        self.err.eq(ERR_OK),
                    ]
                    m.next = "EXEC"
            with m.State("EXEC"):
                m.d.comb += [
                    heap.r_en.eq((cmd_r == CMD_READ_HEAP) | deref_heap),
                    syms.r_en.eq((cmd_r == CMD_READ_SYM) | deref_syms),
                    names.r_en.eq(cmd_r == CMD_READ_NAME),
                    ucode.r_en.eq(cmd_r == CMD_READ_UCODE),
                    rbuf.r_en.eq(cmd_r == CMD_READ_RBUF),
                    pbuf.r_en.eq(cmd_r == CMD_READ_PBUF),
                    stack.r_en.eq((cmd_r == CMD_POP) | (cmd_r == CMD_READ_STACK)),
                ]
                with m.Switch(cmd_r):
                    with m.Case(CMD_CONS):
                        with m.If(self.hp == O.HEAP_CELLS):
                            m.d.sync += self.err.eq(ERR_HEAP_FULL)
                        with m.Elif(~a_valid | ~b_valid):
                            m.d.sync += self.err.eq(ERR_INVALID)
                        with m.Else():
                            m.d.comb += [
                                heap.w_en.eq(1),
                                heap.w_addr.eq(self.hp),
                                heap.w_data.eq(Cat(a_r, b_r)),
                            ]
                    with m.Case(CMD_PUSH):
                        with m.If(self.sp == 512):
                            m.d.sync += self.err.eq(ERR_STACK_FULL)
                        with m.Else():
                            m.d.comb += [
                                stack.w_en.eq(1),
                                stack.w_addr.eq(self.sp),
                                stack.w_data.eq(din_r),
                            ]
                    with m.Case(CMD_POP):
                        with m.If(self.sp == 0):
                            m.d.sync += self.err.eq(ERR_STACK_EMPTY)
                    with m.Case(CMD_CHECK):
                        with m.If(~a_valid):
                            m.d.sync += self.err.eq(ERR_INVALID)
                    with m.Case(CMD_DEREF):
                        with m.If(~deref_ok):
                            m.d.sync += self.err.eq(ERR_INVALID)
                    with m.Case(CMD_ATOM, CMD_NULL):
                        # both read the tag, never memory, so encoding is enough
                        with m.If(~a_valid):
                            m.d.sync += self.err.eq(ERR_INVALID)
                    with m.Case(CMD_EQ):
                        with m.If(~a_valid | ~b_valid):
                            m.d.sync += self.err.eq(ERR_INVALID)
                m.next = "DONE"
            with m.State("DONE"):
                m.d.sync += self.done.eq(1)
                with m.Switch(cmd_r):
                    with m.Case(CMD_CONS):
                        with m.If((self.hp != O.HEAP_CELLS) & a_valid & b_valid):
                            m.d.sync += [
                                self.obj.eq((O.TAG_CONS << TAG_SHIFT) | self.hp),
                                self.hp.eq(self.hp + 1),
                            ]
                    with m.Case(CMD_READ_HEAP):
                        m.d.sync += self.q.eq(heap.r_data)
                    with m.Case(CMD_DEREF):
                        with m.If(deref_heap):
                            m.d.sync += self.q.eq(heap.r_data)
                        with m.Elif(deref_syms):
                            m.d.sync += self.q.eq(syms.r_data)
                    with m.Case(CMD_READ_SYM):
                        m.d.sync += self.q.eq(syms.r_data)
                    with m.Case(CMD_READ_NAME):
                        m.d.sync += self.q.eq(names.r_data)
                    with m.Case(CMD_PUSH):
                        with m.If(self.sp != 512):
                            m.d.sync += self.sp.eq(self.sp + 1)
                    with m.Case(CMD_POP):
                        with m.If(self.sp != 0):
                            m.d.sync += [self.q.eq(stack.r_data), self.sp.eq(self.sp - 1)]
                    with m.Case(CMD_READ_STACK):
                        m.d.sync += self.q.eq(stack.r_data)
                    with m.Case(CMD_READ_UCODE):
                        m.d.sync += self.q.eq(ucode.r_data)
                    with m.Case(CMD_READ_RBUF):
                        m.d.sync += self.q.eq(rbuf.r_data)
                    with m.Case(CMD_READ_PBUF):
                        m.d.sync += self.q.eq(pbuf.r_data)
                    with m.Case(CMD_CHECK):
                        with m.If(a_valid):
                            m.d.sync += self.q.eq(1)
                    with m.Case(CMD_ATOM):
                        with m.If(a_valid):
                            m.d.sync += self.q.eq(Mux(a_is_cons, O.nil(), O.t()))
                    with m.Case(CMD_NULL):
                        with m.If(a_valid):
                            m.d.sync += self.q.eq(Mux(a_r == O.NIL, O.t(), O.nil()))
                    with m.Case(CMD_EQ):
                        with m.If(a_valid & b_valid):
                            m.d.sync += self.q.eq(Mux(a_r == b_r, O.t(), O.nil()))
                m.next = "IDLE"
        return m
