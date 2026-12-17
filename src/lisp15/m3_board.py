"""The M3 board: the M3 machine, framed protocol, UARTs and the three pins.

This is the M3 counterpart of ``lisp15.board.M2Board``.  The framing, reply layout
and pins are identical to M2; the differences are the machine (``lisp15.m3.M3``),
the accepted command range (0..22, the five M3 commands are codes 18..22), and the
identity word/magic so a host can distinguish an M3 board from an M2 board.
The M2 board top and ``lisp15.wire`` are left untouched.
"""

from amaranth import Array, Cat, ClockDomain, ClockSignal, Const, Elaboratable, Module, ResetSignal, Signal

from . import wire as W
from .m3 import M3
from .uart import UartRx, UartTx

WAIT_SYNC, PAYLOAD, DECIDE, WAIT_DONE, TX = 0, 1, 2, 3, 4

M3_CMD_LAST = 22
M3_IDENT_MAGIC = 0x1A3
M3_IDENT_WORD = int.from_bytes(b"LISP15-M3-BOARD!", "little")


class M3Bench(Elaboratable):
    """The M3 machine plus the framed protocol, byte in / byte out, no UART."""

    def __init__(self, image=None):
        self.machine = M3(image)
        self.rx_data = Signal(8)
        self.rx_strobe = Signal()
        self.tx_data = Signal(8)
        self.tx_strobe = Signal()
        self.tx_ready = Signal()
        self.state = Signal(3)
        self.ports = [self.rx_data, self.rx_strobe, self.tx_data, self.tx_strobe,
                      self.tx_ready]

    def elaborate(self, platform):
        m = Module()
        dut = self.machine
        m.submodules.machine = dut

        payload = Signal(8 * 20)
        count = Signal(5)
        snap_status = Signal(2)
        snap_err = Signal(3)
        snap_done = Signal()
        snap_hp = Signal(W.HP_BITS)
        snap_sp = Signal(W.SP_BITS)
        snap_obj = Signal(W.OBJ_BITS)
        snap_q = Signal(W.Q_BITS)

        with m.Switch(self.state):
            with m.Case(WAIT_SYNC):
                m.d.comb += self.tx_strobe.eq(0)
                with m.If(self.rx_strobe & (self.rx_data == W.REQ_SYNC)):
                    m.d.sync += [self.state.eq(PAYLOAD), count.eq(0)]
            with m.Case(PAYLOAD):
                m.d.comb += self.tx_strobe.eq(0)
                with m.If(self.rx_strobe):
                    m.d.sync += payload.bit_select(count * 8, 8).eq(self.rx_data)
                    with m.If(count == 19):
                        m.d.sync += self.state.eq(DECIDE)
                    with m.Else():
                        m.d.sync += count.eq(count + 1)

        cmd_b = payload[0:8]
        a_b = payload[8:32]
        b_b = payload[32:56]
        din_b = payload[56:152]
        rx_sum = payload[152:160]
        calc_wide = Signal(13)
        calc_sum = Signal(8)
        m.d.comb += calc_wide.eq(Const(0) + sum(payload[8 * i:8 * i + 8] for i in range(19)))
        m.d.comb += calc_sum.eq(calc_wide[0:8])
        bad_sum = Signal()
        ident = Signal()
        bad_cmd = Signal()
        m.d.comb += [
            bad_sum.eq(calc_sum != rx_sum),
            ident.eq(cmd_b == W.CMD_IDENT),
            bad_cmd.eq(~ident & (cmd_b > M3_CMD_LAST)),
        ]

        go = Signal()
        m.d.comb += [
            go.eq((self.state == DECIDE) & ~bad_sum & ~ident & ~bad_cmd),
            dut.start.eq(go),
            dut.cmd.eq(payload[0:5]),
            dut.a.eq(a_b[0:18]),
            dut.b.eq(b_b[0:18]),
            dut.din.eq(din_b[0:90]),
        ]

        def snap_from_machine(status):
            return [
                snap_status.eq(status), snap_err.eq(dut.err), snap_done.eq(dut.done),
                snap_hp.eq(dut.hp), snap_sp.eq(dut.sp), snap_obj.eq(dut.obj),
                snap_q.eq(dut.q),
            ]

        with m.Switch(self.state):
            with m.Case(DECIDE):
                m.d.comb += self.tx_strobe.eq(0)
                with m.If(bad_sum):
                    m.d.sync += snap_from_machine(W.STATUS_BAD_SUM) + [
                        self.state.eq(TX), count.eq(0)]
                with m.Elif(ident):
                    m.d.sync += [
                        snap_status.eq(W.STATUS_OK), snap_err.eq(0), snap_done.eq(1),
                        snap_hp.eq(0), snap_sp.eq(0), snap_obj.eq(M3_IDENT_MAGIC),
                        snap_q.eq(M3_IDENT_WORD),
                        self.state.eq(TX), count.eq(0)]
                with m.Elif(bad_cmd):
                    m.d.sync += snap_from_machine(W.STATUS_BAD_CMD) + [
                        self.state.eq(TX), count.eq(0)]
                with m.Else():
                    m.d.sync += self.state.eq(WAIT_DONE)
            with m.Case(WAIT_DONE):
                m.d.comb += self.tx_strobe.eq(0)
                with m.If(dut.done):
                    m.d.sync += snap_from_machine(W.STATUS_OK) + [
                        self.state.eq(TX), count.eq(0)]

        rb = [Signal(8, name=f"reply_byte{i}") for i in range(W.RPL_LEN)]
        m.d.comb += [
            rb[0].eq(W.RPL_SYNC),
            rb[1].eq(snap_status),
            rb[2].eq(snap_err),
            rb[3].eq(snap_done),
            rb[4].eq(snap_hp[0:8]),
            rb[5].eq(snap_hp[8:13]),
            rb[6].eq(snap_sp[0:8]),
            rb[7].eq(snap_sp[8:10]),
            rb[8].eq(snap_obj[0:8]),
            rb[9].eq(snap_obj[8:16]),
            rb[10].eq(snap_obj[16:18]),
        ]
        for i in range(18):
            m.d.comb += rb[11 + i].eq(snap_q[8 * i:8 * i + 8])
        sum_wide = Signal(13)
        m.d.comb += sum_wide.eq(Const(0) + sum(rb[1:29]))
        m.d.comb += rb[29].eq(sum_wide[0:8])

        with m.If(self.state == TX):
            m.d.comb += [
                self.tx_data.eq(Array(rb)[count]),
                self.tx_strobe.eq(self.tx_ready),
            ]
            with m.If(self.tx_ready):
                with m.If(count == W.RPL_LEN - 1):
                    m.d.sync += [self.state.eq(WAIT_SYNC), count.eq(0)]
                with m.Else():
                    m.d.sync += count.eq(count + 1)
        with m.If(self.state != TX):
            m.d.comb += self.tx_data.eq(Array(rb)[0])
        return m


class M3ByteTop(Elaboratable):
    """M3Bench with its byte interface as top-level ports, for byte-level simulation."""

    def __init__(self, image=None):
        self.bench = M3Bench(image)
        self.rx_data = Signal(8)
        self.rx_strobe = Signal()
        self.tx_ready = Signal()
        self.tx_data = Signal(8)
        self.tx_strobe = Signal()
        self.ports = [self.rx_data, self.rx_strobe, self.tx_ready,
                      self.tx_data, self.tx_strobe]

    def elaborate(self, platform):
        m = Module()
        m.domains.sync = ClockDomain("sync")
        m.submodules.bench = b = self.bench
        m.d.comb += [
            b.rx_data.eq(self.rx_data), b.rx_strobe.eq(self.rx_strobe),
            b.tx_ready.eq(self.tx_ready),
            self.tx_data.eq(b.tx_data), self.tx_strobe.eq(b.tx_strobe),
        ]
        return m


class M3Board(Elaboratable):
    """The board top: M3Bench behind the two UARTs on the three measured pins."""

    SIM = False

    def __init__(self, clk_freq=25_000_000, baud=115_200, power_on_cycles=16,
                 image=None):
        if power_on_cycles < 4:
            raise ValueError("power_on_cycles must be at least 4")
        self.clk_freq = clk_freq
        self.baud = baud
        self.power_on_cycles = power_on_cycles
        self.clk = Signal(name="clk")
        self.uart_rx = Signal()
        self.uart_tx = Signal()
        self.bench = M3Bench(image)
        self.ports = [self.clk, self.uart_rx, self.uart_tx]

    def elaborate(self, platform):
        m = Module()
        m.domains.sync = ClockDomain("sync")
        m.domains.por = ClockDomain("por", reset_less=True)
        if not self.SIM:
            m.d.comb += [ClockSignal("sync").eq(self.clk),
                         ClockSignal("por").eq(self.clk)]
        por = Signal(range(self.power_on_cycles), init=0)
        with m.If(por + 1 < self.power_on_cycles):
            m.d.por += por.eq(por + 1)
        self.reset_active = Signal(name="sync_reset")
        m.d.comb += [
            self.reset_active.eq(por + 1 < self.power_on_cycles),
            ResetSignal("sync").eq(self.reset_active),
        ]

        m.submodules.rx = rx = UartRx(clk_freq=self.clk_freq, baud=self.baud)
        m.submodules.tx = tx = UartTx(clk_freq=self.clk_freq, baud=self.baud)
        m.submodules.bench = bench = self.bench
        m.d.comb += [
            rx.rx.eq(self.uart_rx),
            self.uart_tx.eq(tx.tx),
            bench.rx_data.eq(rx.data),
            bench.rx_strobe.eq(rx.strobe),
            tx.data.eq(bench.tx_data),
            tx.strobe.eq(bench.tx_strobe),
            bench.tx_ready.eq(tx.ready),
        ]
        return m
