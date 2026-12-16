"""The M2 board: the machine, the framed serial channel, and the two pins.

``M2Bench`` is the machine with the framed protocol and the byte interface exposed --
what the protocol tests drive, because a protocol test should not have to produce bit
timings to send a byte.

``M2Board`` adds the two UARTs, the power-on reset and the pins (``clk`` P6, ``uart_tx``
P11, ``uart_rx`` M13 on this bench's 5A-75B -- see ``tools/colorlight_5a_75b.lpf``).

``EchoTop`` is the wire proof, with no memory, no machine and no framing: a byte
received is a byte sent back. If the echo comes back, the pins, baud and cable are
good, and any later failure belongs to the machine or the protocol; if not, nothing in
the framed channel can be blamed for interpreting it wrong.

The reset is a power-on counter in a reset-less ``por`` domain. The resettable ``sync``
registers are held in synchronous reset for the first ``power_on_cycles - 1`` rising edges
(15 by default) and released after that edge: the machine's registers take their Amaranth
``init`` values (``hp`` = the image's 207, the FSM in IDLE, ``done`` low) and the protocol
starts in WAIT_SYNC. The ``por`` counter itself is not reset. Without this every flop
would start at whatever the configuration stream left, which is what the init values
assume away.

The framed channel is a stop-and-wait bench protocol, not a queue:

- one request at a time: a reply is sent before the next request is accepted, and a byte
  that arrives while the protocol is executing or transmitting a reply is not queued (the
  host waits for the 30-byte reply; the protocol stops ignoring input when the last reply
  byte is handed to the transmitter, not when its stop bit has finished on the pin);
- a request is a fixed 21 bytes and the sync byte is looked for only in WAIT_SYNC; a
  partial request leaves the protocol in PAYLOAD with no timeout, and the next sync byte
  is consumed as a payload byte (0xA5 is legal payload), so loss of framing needs a
  reconfiguration or reset before retrying;
- the request slots are the full bytes: ``a`` is 24 bits, ``b`` 24 bits, ``din`` 96 bits,
  and the machine uses the low 18, 18 and 90 bits. The high bits of each slot are ignored
  padding; the host builder refuses a value that does not fit, and ``wire.parse_request``
  returns the full slots.
"""

from amaranth import Array, Cat, ClockDomain, ClockSignal, Const, Elaboratable, Module, ResetSignal, Signal

from . import wire as W
from .m1 import M2
from .uart import UartRx, UartTx

# protocol states, exposed by name so a test can name the state it samples
WAIT_SYNC, PAYLOAD, DECIDE, WAIT_DONE, TX = 0, 1, 2, 3, 4


class M2Bench(Elaboratable):
    """The M2 machine plus the framed protocol, byte in / byte out, no UART."""

    def __init__(self, image=None):
        self.machine = M2(image)
        self.rx_data = Signal(8)
        self.rx_strobe = Signal()
        self.tx_data = Signal(8)
        self.tx_strobe = Signal()
        self.tx_ready = Signal()
        #: the protocol state, so a test can check the machine is not driven while idle
        self.state = Signal(3)
        self.ports = [self.rx_data, self.rx_strobe, self.tx_data, self.tx_strobe,
                      self.tx_ready]

    def elaborate(self, platform):
        m = Module()
        dut = self.machine
        m.submodules.machine = dut

        # the 20 bytes after the sync: cmd, a, b, din, sum
        payload = Signal(8 * 20)
        count = Signal(5)
        snap_status = Signal(2)
        snap_err = Signal(3)
        snap_done = Signal()
        snap_hp = Signal(W.HP_BITS)
        snap_sp = Signal(W.SP_BITS)
        snap_obj = Signal(W.OBJ_BITS)
        snap_q = Signal(W.Q_BITS)

        # -- receive -----------------------------------------------------------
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

        # -- what the payload says ---------------------------------------------
        # byte-aligned: cmd [0:8], a [8:32], b [32:56], din [56:152], sum [152:160]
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
            bad_cmd.eq(~ident & (cmd_b > W.CMD_LAST)),
        ]

        # the machine's command port is driven from the latched payload for one cycle,
        # only when the frame is accepted: a bad frame executes nothing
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
                    # the refused frame changed nothing: the reply states what the
                    # machine holds now, with status = bad checksum
                    m.d.sync += snap_from_machine(W.STATUS_BAD_SUM) + [
                        self.state.eq(TX), count.eq(0)]
                with m.Elif(ident):
                    m.d.sync += [
                        snap_status.eq(W.STATUS_OK), snap_err.eq(0), snap_done.eq(1),
                        snap_hp.eq(0), snap_sp.eq(0), snap_obj.eq(W.IDENT_MAGIC),
                        snap_q.eq(W.IDENT_WORD),
                        self.state.eq(TX), count.eq(0)]
                with m.Elif(bad_cmd):
                    m.d.sync += snap_from_machine(W.STATUS_BAD_CMD) + [
                        self.state.eq(TX), count.eq(0)]
                with m.Else():
                    # `go` is high in this cycle: the machine latches at this edge
                    m.d.sync += self.state.eq(WAIT_DONE)
            with m.Case(WAIT_DONE):
                m.d.comb += self.tx_strobe.eq(0)
                with m.If(dut.done):
                    m.d.sync += snap_from_machine(W.STATUS_OK) + [
                        self.state.eq(TX), count.eq(0)]

        # -- reply -------------------------------------------------------------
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
            # one byte at a time, on the transmitter's ready: tx_strobe is one cycle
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


class M2ByteTop(Elaboratable):
    """M2Bench with its byte interface as top-level ports, for byte-level simulation.

    Same protocol as ``M2Board`` without the UARTs or the power-on reset: a protocol
    test should not have to produce bit timings to send a byte.
    """

    def __init__(self, image=None):
        self.bench = M2Bench(image)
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


class M2Board(Elaboratable):
    """The board top: M2Bench behind the two UARTs, on the three measured pins.

    ``SIM = True`` is the simulation mode: the domains are declared but the clock pin is
    not wired to them, so the simulator can drive the two clocks (``sync`` and ``por``)
    itself. The logic is the same in both modes; only the two clock nets differ.
    """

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
        self.bench = M2Bench(image)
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
        # high for the first power_on_cycles - 1 edges: one more is spent in the
        # reset register itself before the first real edge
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


class EchoBench(Elaboratable):
    """One byte in flight: a byte received is sent back, the next waits or overruns.

    Byte interface (rx_data/rx_strobe, tx_data/tx_strobe/tx_ready), so the simultaneous
    dequeue and enqueue case can be driven directly: when the pending byte is handed to
    the transmitter on the same edge a new byte arrives, the transmitter sees the old one
    and the new one stays pending. A byte arriving while a pending byte cannot leave
    sets ``overrun`` and does not replace it.
    """

    def __init__(self):
        self.rx_data = Signal(8)
        self.rx_strobe = Signal()
        self.tx_data = Signal(8)
        self.tx_strobe = Signal()
        self.tx_ready = Signal()
        self.overrun = Signal()
        self.ports = [self.rx_data, self.rx_strobe, self.tx_ready,
                      self.tx_data, self.tx_strobe]

    def elaborate(self, platform):
        m = Module()
        holding = Signal(8)
        pending = Signal()
        deq = Signal()
        m.d.comb += [
            deq.eq(pending & self.tx_ready),
            self.tx_data.eq(holding),
            self.tx_strobe.eq(deq),
        ]
        with m.If(self.rx_strobe & pending & ~self.tx_ready):
            m.d.sync += self.overrun.eq(1)
        with m.Elif(self.rx_strobe & (~pending | self.tx_ready)):
            # enqueue; when deq is also high the old byte leaves on this edge and the
            # new one takes its place, so the later `pending.eq(0)` cannot drop it
            m.d.sync += [holding.eq(self.rx_data), pending.eq(1)]
        with m.Elif(deq):
            m.d.sync += pending.eq(0)
        return m


class EchoTop(Elaboratable):
    """The wire proof: one byte in flight, a byte received is a byte sent back."""

    SIM = False

    def __init__(self, clk_freq=25_000_000, baud=115_200, power_on_cycles=16):
        self.clk_freq = clk_freq
        self.baud = baud
        self.power_on_cycles = power_on_cycles
        self.clk = Signal(name="clk")
        self.uart_rx = Signal()
        self.uart_tx = Signal()
        self.bench = EchoBench()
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
            rx.rx.eq(self.uart_rx), self.uart_tx.eq(tx.tx),
            bench.rx_data.eq(rx.data), bench.rx_strobe.eq(rx.strobe),
            tx.data.eq(bench.tx_data), tx.strobe.eq(bench.tx_strobe),
            bench.tx_ready.eq(tx.ready),
        ]
        return m
