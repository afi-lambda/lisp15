"""M1 machine: objects, heap, control stack, symbol table, name store.

This is the M1 scope only. There is no evaluator: the harness drives a small
command port and reads memory and registers back. A command takes three clocks
(latch, execute, capture).

The file is a datapath, not an interpreter. Each command is one predicate over
the latched registers; the guards have names; the error is chosen in one place;
the two effects are equations, one for the write in EXEC and one for the
capture in DONE. To see what a command does, read its predicate in section 2
and the three places that predicate is consumed:

    CMD_CONS    cons_ok     heap[hp] = {a,b}; obj = 0x10000|hp; hp+1
    CMD_DEREF   deref_ok    q = the row (cons) or record (symbol) it names
    CMD_CHECK   a_valid     q = 1
    CMD_PUSH    push_ok     stack[sp] = din; sp+1
    ...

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
    # A probe subclass exposes the FSM's state so a figure can name the state it
    # sampled. It is off here: M1's interface is what it was, and its netlist must
    # not gain a wire because a drawing wanted one.
    EXPOSE_STATE = False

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

        # -- 0. the latched command -------------------------------------------
        # Everything below decodes these registers, never self.cmd/self.a, so a
        # command cannot change meaning while it is being executed.
        cmd_r = Signal(4)
        a_r = Signal(18)
        b_r = Signal(18)
        din_r = Signal(90)

        # -- 1. what kind of word is in a? -------------------------------------
        # valid_of: is this a well-formed object, from its bits alone?
        # live_of:  may it be dereferenced, given hp and the symbol count?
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

        # -- 2. one predicate per command --------------------------------------
        cons       = cmd_r == CMD_CONS
        read_heap  = cmd_r == CMD_READ_HEAP
        read_sym   = cmd_r == CMD_READ_SYM
        read_name  = cmd_r == CMD_READ_NAME
        push       = cmd_r == CMD_PUSH
        pop        = cmd_r == CMD_POP
        read_stack = cmd_r == CMD_READ_STACK
        read_ucode = cmd_r == CMD_READ_UCODE
        read_rbuf  = cmd_r == CMD_READ_RBUF
        read_pbuf  = cmd_r == CMD_READ_PBUF
        check      = cmd_r == CMD_CHECK
        atom       = cmd_r == CMD_ATOM
        null       = cmd_r == CMD_NULL
        eq         = cmd_r == CMD_EQ
        deref      = cmd_r == CMD_DEREF

        # -- 3. who may proceed -------------------------------------------------
        # A command either succeeds whole or writes nothing at all: every effect
        # below is gated by one of these four.
        heap_full   = self.hp == O.HEAP_CELLS
        stack_full  = self.sp == 512
        stack_empty = self.sp == 0

        cons_ok  = cons & ~heap_full & a_valid & b_valid
        push_ok  = push & ~stack_full
        pop_ok   = pop & ~stack_empty
        deref_ok = deref & a_live & (a_is_cons | a_is_sym)

        # -- 4. the error, chosen once, in priority order -----------------------
        # A failed command still reaches DONE and still raises done; it just
        # changes no pointer and captures nothing.
        two_operands = cons | eq
        one_operand  = check | atom | null | deref
        bad_operand  = (two_operands & ~(a_valid & b_valid)) \
                     | (one_operand & ~a_valid) \
                     | (deref & ~deref_ok)

        err_code = Signal(3)
        with m.If(cons & heap_full):
            m.d.comb += err_code.eq(ERR_HEAP_FULL)
        with m.Elif(push & stack_full):
            m.d.comb += err_code.eq(ERR_STACK_FULL)
        with m.Elif(pop & stack_empty):
            m.d.comb += err_code.eq(ERR_STACK_EMPTY)
        with m.Elif(bad_operand):
            m.d.comb += err_code.eq(ERR_INVALID)
        with m.Else():
            m.d.comb += err_code.eq(ERR_OK)

        # -- 5. what lands in q -------------------------------------------------
        # q keeps its previous value unless a command captures into it, so a
        # refused command leaves the last good result visible.
        q_next = Signal(144)
        with m.Switch(cmd_r):
            with m.Case(CMD_READ_HEAP):
                m.d.comb += q_next.eq(heap.r_data)
            with m.Case(CMD_READ_SYM):
                m.d.comb += q_next.eq(syms.r_data)
            with m.Case(CMD_READ_NAME):
                m.d.comb += q_next.eq(names.r_data)
            with m.Case(CMD_READ_UCODE):
                m.d.comb += q_next.eq(ucode.r_data)
            with m.Case(CMD_READ_RBUF):
                m.d.comb += q_next.eq(rbuf.r_data)
            with m.Case(CMD_READ_PBUF):
                m.d.comb += q_next.eq(pbuf.r_data)
            with m.Case(CMD_READ_STACK):
                m.d.comb += q_next.eq(stack.r_data)
            with m.Case(CMD_POP):
                m.d.comb += q_next.eq(Mux(pop_ok, stack.r_data, self.q))
            with m.Case(CMD_DEREF):
                m.d.comb += q_next.eq(Mux(a_is_cons & deref_ok, heap.r_data,
                                   Mux(a_is_sym & deref_ok, syms.r_data, self.q)))
            with m.Case(CMD_CHECK):
                m.d.comb += q_next.eq(Mux(a_valid, 1, self.q))
            with m.Case(CMD_ATOM):
                m.d.comb += q_next.eq(Mux(a_valid, Mux(a_is_cons, O.nil(), O.t()),
                                          self.q))
            with m.Case(CMD_NULL):
                m.d.comb += q_next.eq(Mux(a_valid, Mux(a_r == O.NIL, O.t(), O.nil()),
                                          self.q))
            with m.Case(CMD_EQ):
                m.d.comb += q_next.eq(Mux(a_valid & b_valid,
                                          Mux(a_r == b_r, O.t(), O.nil()), self.q))
            with m.Default():
                m.d.comb += q_next.eq(self.q)

        # -- 6. addresses -------------------------------------------------------
        # Every region's read address is driven all the time; only the strobe
        # asserted in EXEC turns an address into a read. The stack is the one
        # exception: POP wants the frame on top, at sp - 1.
        with m.If(pop):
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

        # -- 7. three clocks ----------------------------------------------------
        # IDLE latches the command, EXEC decides and strokes, DONE commits. No
        # memory is written outside EXEC, no result is captured outside DONE.
        with m.FSM() as fsm:
            if self.EXPOSE_STATE:
                # Amaranth's FSM exposes a "currently in this state" signal per state,
                # not the state code; three of those compose the code the figures need.
                self.state = Signal(2)
                m.d.comb += self.state.eq(Mux(fsm.ongoing("DONE"), 2,
                                              Mux(fsm.ongoing("EXEC"), 1, 0)))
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
                    heap.r_en.eq(read_heap | (a_is_cons & deref_ok)),
                    syms.r_en.eq(read_sym | (a_is_sym & deref_ok)),
                    names.r_en.eq(read_name),
                    ucode.r_en.eq(read_ucode),
                    rbuf.r_en.eq(read_rbuf),
                    pbuf.r_en.eq(read_pbuf),
                    stack.r_en.eq(pop | read_stack),
                    heap.w_en.eq(cons_ok),
                    heap.w_addr.eq(self.hp),
                    heap.w_data.eq(Cat(a_r, b_r)),
                    stack.w_en.eq(push_ok),
                    stack.w_addr.eq(self.sp),
                    stack.w_data.eq(din_r),
                ]
                m.d.sync += self.err.eq(err_code)
                m.next = "DONE"

            with m.State("DONE"):
                m.d.sync += [
                    self.done.eq(1),
                    self.q.eq(q_next),
                    self.obj.eq(Mux(cons_ok,
                                    (O.TAG_CONS << TAG_SHIFT) | self.hp, self.obj)),
                    self.hp.eq(Mux(cons_ok, self.hp + 1, self.hp)),
                    self.sp.eq(Mux(push_ok, self.sp + 1,
                                   Mux(pop_ok, self.sp - 1, self.sp))),
                ]
                m.next = "IDLE"
        return m


class M1Probe(M1):
    """M1 with its FSM state on the interface, for the figures that name states."""

    EXPOSE_STATE = True
