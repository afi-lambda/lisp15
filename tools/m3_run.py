"""Shared simulator driver for the M3 machine (tests, gate and figure).

One transaction: pulse start for one edge, then sample every cycle until done.
Records the number of cycles, the result registers, and every region write
enable/address/data observed while the command was in flight.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))

from amaranth import Signal                 # noqa: E402
from amaranth.sim import Simulator          # noqa: E402

from lisp15 import boot                     # noqa: E402
from lisp15.m3 import M3                    # noqa: E402

REGIONS = ("heap", "stack", "syms", "names")


class Machine:
    def __init__(self, image=None, cls=M3, hp=None, s=None):
        if image is None:
            image = boot.build_boot()
        self.dut = cls(image)
        self.collisions = []
        if hp is not None:
            self.dut.hp = Signal(13, init=hp)
        if s is not None:
            self.dut.s_count = Signal(10, init=s)
        self.sim = Simulator(self.dut)

    def run(self, script, max_cycles=2000):
        out = []

        async def bench(ctx):
            dut = self.dut
            for step in script:
                ctx.set(dut.start, 0)
                ctx.set(dut.cmd, step["cmd"])
                ctx.set(dut.a, step.get("a", 0))
                ctx.set(dut.b, step.get("b", 0))
                ctx.set(dut.din, step.get("din", 0))
                if "q" in step:
                    ctx.set(dut.q, step["q"])
                if "obj" in step:
                    ctx.set(dut.obj, step["obj"])
                await ctx.tick()
                ctx.set(dut.start, 1)
                await ctx.tick()
                ctx.set(dut.start, 0)
                writes = []
                cycles = 1
                done = ctx.get(dut.done)
                while not done and cycles < max_cycles:
                    await ctx.delay(1e-9)
                    for name in REGIONS:
                        reg = getattr(dut, name)
                        if ctx.get(reg.r_en) and ctx.get(reg.w_en):
                            self.collisions.append((name, step["cmd"]))
                        if ctx.get(reg.w_en):
                            writes.append((name, ctx.get(reg.w_addr), ctx.get(reg.w_data)))
                    await ctx.tick()
                    cycles += 1
                    done = ctx.get(dut.done)
                if not done:
                    raise AssertionError(f"command {step['cmd']} did not complete")
                snap = {
                    "q": ctx.get(dut.q), "err": ctx.get(dut.err),
                    "hp": ctx.get(dut.hp), "sp": ctx.get(dut.sp),
                    "obj": ctx.get(dut.obj), "s": ctx.get(dut.s_count),
                    "cycles": cycles, "writes": writes,
                }
                out.append(snap)
                # next transaction starts with start low one edge later
        self.sim.add_testbench(bench)
        self.sim.add_clock(1e-6)
        self.sim.run()
        return out

    def run_one(self, step, **kw):
        return self.run([step], **kw)[0]

    def trace_step(self, step, max_cycles=2000):
        """Drive one transaction and record state/writes for every cycle after the
        latch edge, up to and including the cycle where `done` is high."""
        hist = []

        def sample_writes(ctx):
            writes = []
            for name in REGIONS:
                reg = getattr(self.dut, name)
                if ctx.get(reg.w_en):
                    writes.append((name, ctx.get(reg.w_addr),
                                   ctx.get(reg.w_data)))
            return writes

        async def bench(ctx):
            dut = self.dut
            ctx.set(dut.start, 0)
            ctx.set(dut.cmd, step["cmd"])
            ctx.set(dut.a, step.get("a", 0))
            ctx.set(dut.b, step.get("b", 0))
            ctx.set(dut.din, step.get("din", 0))
            await ctx.tick()
            ctx.set(dut.start, 1)
            await ctx.tick()
            ctx.set(dut.start, 0)
            for _ in range(max_cycles):
                await ctx.delay(1e-9)
                hist.append({"done": ctx.get(dut.done), "err": ctx.get(dut.err),
                             "q": ctx.get(dut.q), "hp": ctx.get(dut.hp),
                             "s": ctx.get(dut.s_count), "writes": sample_writes(ctx)})
                await ctx.tick()
                if ctx.get(dut.done):
                    await ctx.delay(1e-9)
                    hist.append({"done": ctx.get(dut.done), "err": ctx.get(dut.err),
                                 "q": ctx.get(dut.q), "hp": ctx.get(dut.hp),
                                 "s": ctx.get(dut.s_count), "writes": sample_writes(ctx)})
                    break
            else:
                raise AssertionError("transaction did not complete")
            # the completion cycle was consumed above; verify done drops on the next
            await ctx.tick()
            await ctx.delay(1e-9)
            hist.append({"done": ctx.get(dut.done), "err": ctx.get(dut.err),
                         "q": ctx.get(dut.q), "hp": ctx.get(dut.hp),
                         "s": ctx.get(dut.s_count), "writes": sample_writes(ctx)})

        self.sim = Simulator(self.dut)
        self.sim.add_testbench(bench)
        self.sim.add_clock(1e-6)
        self.sim.run()
        return hist

    def run_earliest(self, steps, max_cycles=2000):
        """Issue each request in the cycle where the previous `done` is high."""
        out = []

        async def bench(ctx):
            dut = self.dut
            ctx.set(dut.start, 0)
            await ctx.tick()
            first = steps[0]
            ctx.set(dut.cmd, first["cmd"])
            ctx.set(dut.a, first.get("a", 0))
            ctx.set(dut.b, first.get("b", 0))
            ctx.set(dut.din, first.get("din", 0))
            ctx.set(dut.start, 1)
            await ctx.tick()
            ctx.set(dut.start, 0)
            done_seen = None
            for i, step in enumerate(steps):
                cycles = 1
                done = ctx.get(dut.done)
                while not done and cycles < max_cycles:
                    await ctx.tick()
                    cycles += 1
                    done = ctx.get(dut.done)
                if not done:
                    raise AssertionError(f"command {step['cmd']} did not complete")
                out.append({"done_seen": done_seen, "q": ctx.get(dut.q),
                            "err": ctx.get(dut.err), "hp": ctx.get(dut.hp),
                            "s": ctx.get(dut.s_count), "cycles": cycles})
                if i + 1 < len(steps):
                    nxt = steps[i + 1]
                    ctx.set(dut.cmd, nxt["cmd"])
                    ctx.set(dut.a, nxt.get("a", 0))
                    ctx.set(dut.b, nxt.get("b", 0))
                    ctx.set(dut.din, nxt.get("din", 0))
                    done_seen = ctx.get(dut.done)
                    assert done_seen == 1, ("no done-high window", i)
                    ctx.set(dut.start, 1)
                    await ctx.tick()          # latch edge
                    ctx.set(dut.start, 0)
                    assert ctx.get(dut.done) == 0, "done stayed high after latch"

        self.sim = Simulator(self.dut)
        self.sim.add_testbench(bench)
        self.sim.add_clock(1e-6)
        self.sim.run()
        return out
