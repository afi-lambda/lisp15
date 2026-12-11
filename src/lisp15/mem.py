"""Synchronous memory regions at the M0 shapes (docs/m0/M0-EXIT.md section 2).

Every region has one write port and one read port, read latency one clock.
"""

from amaranth import Elaboratable, Module, Signal
from amaranth.hdl import Memory


class Region(Elaboratable):
    def __init__(self, width, depth, init=None):
        self.width = width
        self.depth = depth
        self.init = init
        self.w_addr = Signal(range(depth))
        self.w_data = Signal(width)
        self.w_en = Signal()
        self.r_addr = Signal(range(depth))
        self.r_en = Signal()
        self.r_data = Signal(width)

    def elaborate(self, platform):
        m = Module()
        mem = Memory(width=self.width, depth=self.depth, init=self.init)
        m.submodules.mem = mem
        wp = mem.write_port(domain="sync")
        rp = mem.read_port(domain="sync")
        m.d.comb += [
            wp.addr.eq(self.w_addr),
            wp.data.eq(self.w_data),
            wp.en.eq(self.w_en),
            rp.addr.eq(self.r_addr),
            rp.en.eq(self.r_en),
            self.r_data.eq(rp.data),
        ]
        return m
