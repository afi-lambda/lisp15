"""An 8N1 serial receiver and transmitter at the board's 25 MHz clock.

The receive path carries three fixes that were found the hard way on this board and are
kept here so the next top inherits them instead of rediscovering them:

* the receive pin goes through a two-flop synchroniser (``FFSynchronizer``, ``init=1``
  because the line idles high) before anything samples it. Sampling the raw pin loses
  framing deterministically -- 0x41 arrives as 0xd0, 0x01 as 0xc0;
* the receiver arms on an idle observation: a line held low by an unplugged cable or a
  closed port is idle, not an endless stream of zero bytes;
* ``data`` is driven combinationally from the shift register on the cycle ``strobe`` is
  high, never a registered copy that would hand every consumer the previous byte.
"""

from amaranth import Elaboratable, Module, Signal
from amaranth.lib.cdc import FFSynchronizer


class UartRx(Elaboratable):
    """8N1 receiver: one ``strobe`` per byte, one cycle wide."""

    def __init__(self, clk_freq=25_000_000, baud=115_200):
        self.divisor = max(3, int(round(clk_freq / baud)))
        self.rx = Signal()
        self.data = Signal(8)
        self.strobe = Signal()

    def elaborate(self, platform):
        m = Module()
        rx_sync = Signal(init=1)
        m.submodules.rx_sync = FFSynchronizer(self.rx, rx_sync, init=1)
        state = Signal(2)          # 0 idle, 1 start, 2 data, 3 stop
        count = Signal(range(self.divisor))
        bits = Signal(3)
        shift = Signal(8)
        armed = Signal()

        m.d.comb += self.strobe.eq(0)

        with m.Switch(state):
            with m.Case(0):
                with m.If(rx_sync):
                    m.d.sync += armed.eq(1)
                with m.Elif(armed):
                    # sample the middle of the start bit before believing it
                    m.d.sync += [state.eq(1), count.eq(self.divisor // 2),
                                 armed.eq(0)]
            with m.Case(1):
                with m.If(count == 0):
                    with m.If(rx_sync):
                        m.d.sync += state.eq(0)              # glitch, not a frame
                    with m.Else():
                        m.d.sync += [state.eq(2), count.eq(self.divisor - 1),
                                     bits.eq(0)]
                with m.Else():
                    m.d.sync += count.eq(count - 1)
            with m.Case(2):
                with m.If(count == 0):
                    m.d.sync += [shift.bit_select(bits, 1).eq(rx_sync),
                                 count.eq(self.divisor - 1)]
                    with m.If(bits == 7):
                        m.d.sync += state.eq(3)
                    with m.Else():
                        m.d.sync += bits.eq(bits + 1)
                with m.Else():
                    m.d.sync += count.eq(count - 1)
            with m.Default():
                with m.If(count == 0):
                    # the stop bit must be high to accept the byte: a low stop bit is
                    # a framing error, and a line held low after an idle high must not
                    # deliver a spurious zero byte
                    with m.If(rx_sync):
                        m.d.comb += self.strobe.eq(1)
                    m.d.sync += state.eq(0)
                with m.Else():
                    m.d.sync += count.eq(count - 1)

        m.d.comb += self.data.eq(shift)
        return m


class UartTx(Elaboratable):
    """8N1 transmitter: assert ``strobe`` when ``ready``, the byte is then sent."""

    def __init__(self, clk_freq=25_000_000, baud=115_200):
        self.divisor = max(3, int(round(clk_freq / baud)))
        self.data = Signal(8)
        self.strobe = Signal()
        self.ready = Signal()
        self.tx = Signal(init=1)

    def elaborate(self, platform):
        m = Module()
        state = Signal(2)          # 0 idle, 1 start, 2 data, 3 stop
        count = Signal(range(self.divisor))
        bits = Signal(3)
        shift = Signal(8)

        m.d.comb += [self.ready.eq(state == 0), self.tx.eq(1)]

        with m.Switch(state):
            with m.Case(0):
                with m.If(self.strobe):
                    m.d.sync += [state.eq(1), shift.eq(self.data),
                                 count.eq(self.divisor - 1)]
            with m.Case(1):
                m.d.comb += self.tx.eq(0)                    # start bit
                with m.If(count == 0):
                    m.d.sync += [state.eq(2), bits.eq(0), count.eq(self.divisor - 1)]
                with m.Else():
                    m.d.sync += count.eq(count - 1)
            with m.Case(2):
                m.d.comb += self.tx.eq(shift[0])
                with m.If(count == 0):
                    m.d.sync += count.eq(self.divisor - 1)
                    with m.If(bits == 7):
                        m.d.sync += state.eq(3)
                    with m.Else():
                        m.d.sync += [bits.eq(bits + 1), shift.eq(shift >> 1)]
                with m.Else():
                    m.d.sync += count.eq(count - 1)
            with m.Default():
                with m.If(count == 0):
                    m.d.sync += state.eq(0)
                with m.Else():
                    m.d.sync += count.eq(count - 1)
        return m
