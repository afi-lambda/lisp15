"""Synchronous memory regions at the M0 shapes (docs/m0/M0-EXIT.md section 2).

Every region has one write port and one read port, read latency one clock.
"""

from amaranth import Elaboratable, Module, Signal
from amaranth.hdl import Memory


class Region(Elaboratable):
    def __init__(self, width, depth, init=None, ram_style=None,
                 read_transparent=True):
        self.width = width
        self.depth = depth
        self.init = init
        self.ram_style = ram_style
        self.read_transparent = read_transparent
        self.w_addr = Signal(range(depth))
        self.w_data = Signal(width)
        self.w_en = Signal()
        self.r_addr = Signal(range(depth))
        self.r_en = Signal()
        self.r_data = Signal(width)

    def elaborate(self, platform):
        m = Module()
        if self.ram_style is None:
            mem = Memory(width=self.width, depth=self.depth, init=self.init)
        else:
            mem = Memory(width=self.width, depth=self.depth, init=self.init,
                         attrs={"ram_style": self.ram_style})
        m.submodules.mem = mem
        wp = mem.write_port(domain="sync")
        if self.read_transparent:
            rp = mem.read_port(domain="sync")
        else:
            rp = mem.read_port(domain="sync", transparent=False)
        m.d.comb += [
            wp.addr.eq(self.w_addr),
            wp.data.eq(self.w_data),
            wp.en.eq(self.w_en),
            rp.addr.eq(self.r_addr),
            rp.en.eq(self.r_en),
            self.r_data.eq(rp.data),
        ]
        return m
