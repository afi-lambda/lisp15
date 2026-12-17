"""M3 machine: M1/M2 plus symbols and properties on the harness port.

M3 is an elaboration-time variant: same 5-bit command port and regions as M2,
plus five harness commands (INTERN, PROPERTY_GET, PROPERTY_PUT, APVAL_GET,
APVAL_SET), a writable name store, and a dynamic interned-symbol count S.
Legacy commands keep M2's three clocks, strobes and error priority.
"""

from amaranth import Array, Cat, Const, Elaboratable, Module, Mux, Signal

from . import boot, objects as O
from .m1 import (CMD_ATOM, CMD_CAR, CMD_CDR, CMD_CHECK, CMD_CONS, CMD_DEREF,
                 CMD_EQ, CMD_NOP, CMD_NULL, CMD_POP, CMD_PUSH, CMD_READ_HEAP,
                 CMD_READ_NAME, CMD_READ_PBUF, CMD_READ_RBUF, CMD_READ_STACK,
                 CMD_READ_SYM, CMD_READ_UCODE, ERR_HEAP_FULL, ERR_INVALID,
                 ERR_NO_SUCH_COMMAND, ERR_OK, ERR_STACK_EMPTY, ERR_STACK_FULL,
                 M1, M2, M1_COMMANDS, M2_COMMANDS, TAG_SHIFT)

CMD_INTERN = 18
CMD_PROPERTY_GET = 19
CMD_PROPERTY_PUT = 20
CMD_APVAL_GET = 21
CMD_APVAL_SET = 22

ERR_SYMBOL_FULL = 6
ERR_READ_ONLY = 7

M3_COMMANDS = M2_COMMANDS + (
    ("INTERN", CMD_INTERN), ("PROPERTY_GET", CMD_PROPERTY_GET),
    ("PROPERTY_PUT", CMD_PROPERTY_PUT), ("APVAL_GET", CMD_APVAL_GET),
    ("APVAL_SET", CMD_APVAL_SET),
)


class M3(M2):
    """M3 variant. The legacy M1/M2 path is the shared datapath; new commands
    run a variable-length transaction that ends with one `done` edge."""

    COMMANDS = M3_COMMANDS
    EXPOSE_RAM = False

    def __init__(self, image=None):
        super().__init__(image)
        # M3 writes names and syms; keep them in synchronous block RAM and use
        # non-transparent reads (the FSM reads and writes in disjoint states).
        # Opting in on this instance leaves M1/M2 on the legacy path.
        self.names.ram_style = "block"
        self.names.read_transparent = False
        self.syms.ram_style = "block"
        self.syms.read_transparent = False
        self.s_count = Signal(10, init=len(self.image.symbols))
        if self.EXPOSE_RAM:
            self.dbg_heap_we = Signal()
            self.dbg_heap_wa = Signal(12)
            self.dbg_heap_wd = Signal(36)
            self.dbg_heap_re = Signal()
            self.dbg_heap_ra = Signal(12)
            self.dbg_names_we = Signal()
            self.dbg_names_wa = Signal(9)
            self.dbg_names_wd = Signal(144)
            self.dbg_syms_we = Signal()
            self.dbg_syms_wa = Signal(9)
            self.dbg_syms_wd = Signal(36)
            self.dbg_syms_re = Signal()
            self.dbg_syms_ra = Signal(9)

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

        cmd_r = Signal(5)
        a_r = Signal(18)
        b_r = Signal(18)
        din_r = Signal(90)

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
                    m.d.comb += v.eq(0)
                with m.Else():
                    m.d.comb += v.eq(sig[:15] < self.s_count)
            with m.Else():
                m.d.comb += v.eq(1)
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

        # legacy predicates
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
        car        = cmd_r == CMD_CAR
        cdr        = cmd_r == CMD_CDR
        legacy     = cmd_r < CMD_CAR + 2
        unknown    = cmd_r >= CMD_APVAL_SET + 1

        heap_full   = self.hp == O.HEAP_CELLS
        stack_full  = self.sp == 512
        stack_empty = self.sp == 0

        cons_ok  = cons & ~heap_full & a_valid & b_valid
        push_ok  = push & ~stack_full
        pop_ok   = pop & ~stack_empty
        deref_ok = deref & a_live & (a_is_cons | a_is_sym)
        car_ok   = car & a_live & a_is_cons
        cdr_ok   = cdr & a_live & (a_is_cons | a_is_sym)

        two_operands = cons | eq
        one_operand  = check | atom | null | deref
        bad_operand  = ((two_operands & ~(a_valid & b_valid))
                        | (one_operand & ~a_valid)
                        | (deref & ~deref_ok)
                        | (car & ~car_ok) | (cdr & ~cdr_ok))

        err_code = Signal(3)
        with m.If(cons & heap_full):
            m.d.comb += err_code.eq(ERR_HEAP_FULL)
        with m.Elif(push & stack_full):
            m.d.comb += err_code.eq(ERR_STACK_FULL)
        with m.Elif(pop & stack_empty):
            m.d.comb += err_code.eq(ERR_STACK_EMPTY)
        with m.Elif(bad_operand):
            m.d.comb += err_code.eq(ERR_INVALID)
        with m.Elif(unknown):
            m.d.comb += err_code.eq(ERR_NO_SUCH_COMMAND)
        with m.Else():
            m.d.comb += err_code.eq(ERR_OK)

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
            with m.Case(CMD_CAR):
                m.d.comb += q_next.eq(Mux(car_ok, heap.r_data[:18], self.q))
            with m.Case(CMD_CDR):
                m.d.comb += q_next.eq(Mux(cdr_ok,
                                          Mux(a_is_cons, heap.r_data[18:],
                                              syms.r_data[9:27]), self.q))
            with m.Default():
                m.d.comb += q_next.eq(self.q)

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

        # --- M3 packet and operand validation ---------------------------------
        name_input = Cat(a_r, b_r, din_r)      # 126 bits: 16 x 7, length, 11 reserved
        n_len = name_input[112:117]
        n_res = name_input[117:126]
        chars = [name_input[7 * i:7 * i + 7] for i in range(16)]
        packet_ok = Signal()
        packet_expr = (n_len >= 1) & (n_len <= 16) & (n_res == 0)
        for i in range(16):
            packet_expr = packet_expr & ((n_len > i) | (chars[i] == 0))
        m.d.comb += packet_ok.eq(packet_expr)

        a_live_sym = a_valid & a_is_sym & (a_r[:15] < self.s_count)
        b_live_sym = b_valid & (b_r[TAG_SHIFT:18] == O.TAG_SYMBOL) & ~b_r[15] \
            & (b_r[:15] < self.s_count)

        v_obj = din_r[:18]
        v_valid = valid_of(v_obj, "v_valid")
        v_live = live_of(v_obj, v_valid, "v_live")
        extra_din_zero = din_r[18:90] == 0

        # new-command decode
        new_intern = cmd_r == CMD_INTERN
        new_get = (cmd_r == CMD_PROPERTY_GET) | (cmd_r == CMD_APVAL_GET)
        new_put = (cmd_r == CMD_PROPERTY_PUT) | (cmd_r == CMD_APVAL_SET)
        new_cmd = new_intern | new_get | new_put

        # --- M3 transaction state --------------------------------------------
        end_q = Signal(144)
        end_err = Signal(3)
        hp_delta = Signal(5, init=0)
        alloc_i = Signal(5)
        alloc_len = Signal(5)
        s_delta = Signal(2, init=0)
        idx = Signal(9)
        want_entry = Signal(144)
        target_ind = Signal(18)
        cur_ind = Signal(18)
        matched = Signal()
        val_ptr = Signal(12)
        tail_r = Signal(18)
        old_plist = Signal(18)
        val_row = Signal(12)
        char_i = Signal(5)

        # build the expected 144-bit name entry from the latched packet
        m.d.comb += want_entry.eq(Cat(
            *[Mux(n_len > i, Cat(chars[i], Const(0, 1)), 0) for i in range(16)],
            n_len, Const(0, 11)))
        # target indicator: property uses b, APVAL uses symbol(7)
        m.d.comb += target_ind.eq(Mux((cmd_r == CMD_APVAL_GET) |
                                      (cmd_r == CMD_APVAL_SET),
                                      O.symbol(boot.APVAL_IND), b_r))

        # write-protection rule (only evaluated after operand validity)
        ro_apval = (target_ind == O.symbol(boot.APVAL_IND)) & \
                   ((a_r == O.NIL) | (a_r == O.TRUE))
        ro_pname = target_ind == O.symbol(boot.PNAME_IND)
        read_only = ro_apval | ro_pname

        # combinational operand validity for new commands
        new_bad = Signal()
        with m.If(new_intern):
            m.d.comb += new_bad.eq(~packet_ok)
        with m.Elif(new_get):
            with m.If(cmd_r == CMD_PROPERTY_GET):
                m.d.comb += new_bad.eq(~(a_live_sym & b_live_sym))
            with m.Else():
                m.d.comb += new_bad.eq(~a_live_sym)
        with m.Else():  # put or APVAL_SET (APVAL_SET ignores b)
            with m.If(cmd_r == CMD_PROPERTY_PUT):
                m.d.comb += new_bad.eq(~(a_live_sym & b_live_sym & v_valid & v_live
                                          & extra_din_zero))
            with m.Else():
                m.d.comb += new_bad.eq(~(a_live_sym & v_valid & v_live & extra_din_zero))

        # state outputs
        with m.FSM() as fsm:
            with m.State("IDLE"):
                m.d.sync += self.done.eq(0)
                with m.If(self.start):
                    m.d.sync += [
                        cmd_r.eq(self.cmd),
                        a_r.eq(self.a),
                        b_r.eq(self.b),
                        din_r.eq(self.din),
                        self.err.eq(ERR_OK),
                        hp_delta.eq(0),
                        s_delta.eq(0),
                    ]
                    with m.If((self.cmd >= CMD_INTERN) & (self.cmd <= CMD_APVAL_SET)):
                        m.next = "M3_START"
                    with m.Elif(self.cmd >= CMD_APVAL_SET + 1):
                        m.next = "M3_START"
                    with m.Else():
                        m.next = "EXEC"

            with m.State("EXEC"):
                heap_read = read_heap | (a_is_cons & deref_ok) | car_ok | (a_is_cons & cdr_ok)
                syms_read = read_sym | (a_is_sym & deref_ok) | (a_is_sym & cdr_ok)
                m.d.comb += [
                    heap.r_en.eq(heap_read),
                    syms.r_en.eq(syms_read),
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

            # --- M3 commands -------------------------------------------------
            with m.State("M3_START"):
                with m.If(unknown):
                    m.d.sync += [end_err.eq(ERR_NO_SUCH_COMMAND), end_q.eq(self.q)]
                    m.next = "M3_END"
                with m.Elif(new_bad):
                    m.d.sync += [end_err.eq(ERR_INVALID), end_q.eq(self.q)]
                    m.next = "M3_END"
                with m.Elif(new_put & read_only):
                    m.d.sync += [end_err.eq(ERR_READ_ONLY), end_q.eq(self.q)]
                    m.next = "M3_END"
                with m.Elif(new_intern):
                    m.d.sync += idx.eq(0)
                    m.next = "M3_INTERN_READ"
                with m.Elif(new_get):
                    m.next = "M3_SYM_READ"
                with m.Else():
                    m.next = "M3_SYM_READ"

            with m.State("M3_SYM_READ"):
                m.d.comb += [
                    syms.r_en.eq(1),
                    syms.r_addr.eq(a_r[:9]),
                ]
                m.next = "M3_SYM_ROW"

            with m.State("M3_SYM_ROW"):
                m.d.sync += old_plist.eq(syms.r_data[9:27])
                m.d.comb += [
                    heap.r_en.eq(1),
                    heap.r_addr.eq(syms.r_data[9:21]),
                ]
                m.next = "M3_IND_ROW"

            with m.State("M3_IND_ROW"):
                m.d.sync += [
                    cur_ind.eq(heap.r_data[:18]),
                    matched.eq(heap.r_data[:18] == target_ind),
                    val_row.eq(heap.r_data[18:30]),
                ]
                m.d.comb += [
                    heap.r_en.eq(1),
                    heap.r_addr.eq(heap.r_data[18:30]),
                ]
                m.next = "M3_VAL_ROW"

            with m.State("M3_VAL_ROW"):
                with m.If(matched):
                    with m.If(new_get):
                        m.d.sync += [end_err.eq(ERR_OK),
                                     end_q.eq((1 << 18) | heap.r_data[:18])]
                        m.next = "M3_END"
                    with m.Else():
                        m.d.comb += [
                            heap.w_en.eq(1),
                            heap.w_addr.eq(val_row),
                            heap.w_data.eq(Cat(v_obj, heap.r_data[18:36])),
                        ]
                        m.d.sync += [end_err.eq(ERR_OK), end_q.eq(v_obj)]
                        m.next = "M3_END"
                with m.Elif(heap.r_data[18:36] == O.nil()):
                    with m.If(new_get):
                        m.d.sync += [end_err.eq(ERR_OK), end_q.eq(O.nil())]
                        m.next = "M3_END"
                    with m.Elif(self.hp + 2 > O.HEAP_CELLS):
                        m.d.sync += [end_err.eq(ERR_HEAP_FULL), end_q.eq(self.q)]
                        m.next = "M3_END"
                    with m.Else():
                        m.next = "M3_INSERT_ROW1"
                with m.Else():
                    m.d.comb += [
                        heap.r_en.eq(1),
                        heap.r_addr.eq(heap.r_data[18:30]),
                    ]
                    m.next = "M3_IND_ROW"

            with m.State("M3_INTERN_READ"):
                m.d.comb += [
                    names.r_en.eq(1),
                    names.r_addr.eq(idx),
                ]
                m.next = "M3_INTERN_CMP"

            with m.State("M3_INTERN_CMP"):
                with m.If(names.r_data == want_entry):
                    m.d.sync += [end_err.eq(ERR_OK),
                                 end_q.eq(0x20000 + idx)]
                    m.next = "M3_END"
                with m.Elif(idx + 1 < self.s_count):
                    m.d.sync += idx.eq(idx + 1)
                    m.next = "M3_INTERN_READ"
                with m.Else():
                    # miss: preflight symbol capacity before heap capacity
                    with m.If(self.s_count == O.SYMBOL_SLOTS):
                        m.d.sync += [end_err.eq(ERR_SYMBOL_FULL), end_q.eq(self.q)]
                        m.next = "M3_END"
                    with m.Elif(self.hp + n_len + 2 > O.HEAP_CELLS):
                        m.d.sync += [end_err.eq(ERR_HEAP_FULL), end_q.eq(self.q)]
                        m.next = "M3_END"
                    with m.Else():
                        m.d.sync += [alloc_i.eq(0), alloc_len.eq(n_len)]
                        m.next = "M3_ALLOC_CHARS"

            with m.State("M3_ALLOC_CHARS"):
                next_row = self.hp + alloc_i + 1
                tail = Mux(alloc_i + 1 < alloc_len,
                           (O.TAG_CONS << TAG_SHIFT) | next_row, O.nil())
                m.d.comb += [
                    heap.w_en.eq(1),
                    heap.w_addr.eq(self.hp + alloc_i),
                    heap.w_data.eq(Cat(Array(chars)[alloc_i], Const(0, 11), tail)),
                ]
                with m.If(alloc_i + 1 < alloc_len):
                    m.d.sync += alloc_i.eq(alloc_i + 1)
                with m.Else():
                    m.next = "M3_ALLOC_PNAME1"

            with m.State("M3_ALLOC_PNAME1"):
                m.d.comb += [
                    heap.w_en.eq(1),
                    heap.w_addr.eq(self.hp + alloc_len),
                    heap.w_data.eq(Cat(Const(O.symbol(boot.PNAME_IND), 18),
                                       (Const(1 << 16, 18) | (self.hp + alloc_len + 1)))),
                ]
                m.next = "M3_ALLOC_PNAME2"

            with m.State("M3_ALLOC_PNAME2"):
                m.d.comb += [
                    heap.w_en.eq(1),
                    heap.w_addr.eq(self.hp + alloc_len + 1),
                    heap.w_data.eq(Cat((Const(1 << 16, 18) | self.hp),
                                       Const(O.nil(), 18))),
                ]
                m.next = "M3_PUBLISH_NAME"

            with m.State("M3_PUBLISH_NAME"):
                m.d.comb += [
                    names.w_en.eq(1),
                    names.w_addr.eq(self.s_count[:9]),
                    names.w_data.eq(want_entry),
                ]
                m.next = "M3_PUBLISH_REC"

            with m.State("M3_PUBLISH_REC"):
                m.d.comb += [
                    syms.w_en.eq(1),
                    syms.w_addr.eq(self.s_count[:9]),
                    syms.w_data.eq(Cat(self.s_count[:9],
                                       (Const(1 << 16, 18) | (self.hp + alloc_len)),
                                       Const(0, 9))),
                ]
                m.d.sync += [
                    end_err.eq(ERR_OK),
                    end_q.eq(0x20000 + self.s_count),
                    hp_delta.eq(alloc_len + 2),
                    s_delta.eq(1),
                ]
                m.next = "M3_END"

            with m.State("M3_INSERT_ROW1"):
                m.d.comb += [
                    heap.w_en.eq(1),
                    heap.w_addr.eq(self.hp),
                    heap.w_data.eq(Cat(target_ind,
                                       Const(1 << 16, 18) | (self.hp + 1))),
                ]
                m.next = "M3_INSERT_ROW2"

            with m.State("M3_INSERT_ROW2"):
                m.d.comb += [
                    heap.w_en.eq(1),
                    heap.w_addr.eq(self.hp + 1),
                    heap.w_data.eq(Cat(v_obj, old_plist)),
                ]
                m.next = "M3_INSERT_REC"

            with m.State("M3_INSERT_REC"):
                m.d.comb += [
                    syms.w_en.eq(1),
                    syms.w_addr.eq(a_r[:9]),
                    syms.w_data.eq(Cat(a_r[:9], Const(1 << 16, 18) | self.hp,
                                       Const(0, 9))),
                ]
                m.d.sync += [
                    end_err.eq(ERR_OK),
                    end_q.eq(v_obj),
                    hp_delta.eq(2),
                ]
                m.next = "M3_END"

            with m.State("M3_END"):
                m.d.sync += [
                    self.done.eq(1),
                    self.q.eq(end_q),
                    self.err.eq(end_err),
                    self.hp.eq(self.hp + hp_delta),
                    self.s_count.eq(self.s_count + s_delta),
                ]
                m.next = "IDLE"

        if self.EXPOSE_RAM:
            m.d.comb += [
                self.dbg_heap_we.eq(heap.w_en),
                self.dbg_heap_wa.eq(heap.w_addr),
                self.dbg_heap_wd.eq(heap.w_data),
                self.dbg_heap_re.eq(heap.r_en),
                self.dbg_heap_ra.eq(heap.r_addr),
                self.dbg_names_we.eq(names.w_en),
                self.dbg_names_wa.eq(names.w_addr),
                self.dbg_names_wd.eq(names.w_data),
                self.dbg_syms_we.eq(syms.w_en),
                self.dbg_syms_wa.eq(syms.w_addr),
                self.dbg_syms_wd.eq(syms.w_data),
                self.dbg_syms_re.eq(syms.r_en),
                self.dbg_syms_ra.eq(syms.r_addr),
            ]
        return m


class M3Probe(M3):
    """M3 with RAM read/write probes on the interface for the independent gate."""

    EXPOSE_RAM = True
