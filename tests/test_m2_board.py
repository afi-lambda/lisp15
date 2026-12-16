"""The M2 board: framing, the UARTs, the protocol and the pins.

Three levels, each proving one piece so a failure names its level:

- the wire format as pure functions on both sides (`lisp15.wire`), with literal byte
  vectors and refusals;
- the UARTs bit by bit, on the echo probe (no memory, no protocol), including a low stop
  bit and backpressure on the byte bench;
- the framed protocol on the bench (byte interface) and, once, behind the real UARTs
  on `M2Board`, bit by bit on both lines.
"""

import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))
sys.path.insert(0, os.path.join(HERE, "..", "tools"))

from amaranth import ClockDomain, Elaboratable, Module, Signal   # noqa: E402
from amaranth.sim import Simulator                               # noqa: E402

from lisp15 import board as B          # noqa: E402
from lisp15 import boot, objects as O, wire as W  # noqa: E402

DIVISOR = max(3, int(round(25_000_000 / 115_200)))     # 217 cycles per bit

REGIONS = ("heap", "stack", "syms", "names", "ucode", "rbuf", "pbuf")


class SimEcho(B.EchoTop):
    SIM = True


class SimBoard(B.M2Board):
    SIM = True


class SimEchoBench(Elaboratable):
    """EchoBench with its byte interface as ports and a clock domain."""

    def __init__(self):
        self.bench = B.EchoBench()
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


def run_bytes(requests, image=None, ready_pattern=None, sample=None):
    """Drive the byte bench through requests, collect each reply.

    ``ready_pattern`` is (ready_cycles, period): transmitter ready that fraction of
    cycles, to exercise backpressure. ``sample`` is an optional callback(ctx, marks)
    called every cycle so a test can watch the machine's start and region strobes.
    """
    top = B.M2ByteTop(image)
    sim = Simulator(top)
    replies = []
    marks = []

    async def bench(ctx):
        ctx.set(top.rx_data, 0)
        ctx.set(top.rx_strobe, 0)
        ctx.set(top.tx_ready, 1)
        await ctx.tick()
        cycle = 0

        def put_ready():
            nonlocal cycle
            if ready_pattern is None:
                ctx.set(top.tx_ready, 1)
            else:
                on, period = ready_pattern
                ctx.set(top.tx_ready, 1 if cycle % period < on else 0)
            cycle += 1

        def note():
            if sample is not None:
                sample(ctx, top)

        for frame in requests:
            assert len(frame) == W.REQ_LEN
            for byte in frame:
                put_ready()
                note()
                ctx.set(top.rx_data, byte)
                ctx.set(top.rx_strobe, 1)
                await ctx.tick()
            put_ready()
            ctx.set(top.rx_strobe, 0)
            got = []
            for _ in range(600):
                put_ready()
                note()
                if ctx.get(top.tx_strobe):
                    got.append(ctx.get(top.tx_data))
                await ctx.tick()
                if len(got) == W.RPL_LEN:
                    break
            replies.append(bytes(got))

    sim.add_testbench(bench)
    sim.add_clock(1e-6)
    sim.run()
    return replies


def bit_send(byte, stop=1):
    """Bits on the wire for one 8N1 byte, LSB first: start, 8 data, stop."""
    return [0] + [(byte >> i) & 1 for i in range(8)] + [stop]


def test_the_wire_format_matches_literal_vectors_and_refuses_bad_frames():
    """M2HW-01 - the wire format matches literal byte vectors and refuses bad frames
    Claims: requests and replies encode and decode to their fields and equal fixed byte vectors (sync, offsets, widths and checksum span); a wrong sync, length or checksum is refused; the RTL module takes its constants from the same wire module
    """
    assert W.REQ_SYNC == 0xA5 and W.RPL_SYNC == 0x5A
    assert B.W is W, "the RTL protocol must take its constants from lisp15.wire"
    cmd = W.encode_request(16, a=O.cons(1), b=O.nil(), din=0x123456789ABCDEF0123)
    # literal: sync, cmd 0x10, a=0x010001, b=0x020000, din=0x123456789ABCDEF0123, sum
    assert cmd.hex() == "a5100100010000022301efcdab89674523010000f8"
    assert W.encode_request(2, a=0).hex() == \
        "a50200000000000000000000000000000000000002"
    assert W.encode_ident().hex() == \
        "a5fe000000000000000000000000000000000000fe"
    assert len(cmd) == W.REQ_LEN == 21
    assert W.parse_request(cmd) == {"cmd": 16, "a": O.cons(1), "b": O.nil(),
                                    "din": 0x123456789ABCDEF0123}
    with pytest.raises(ValueError, match="checksum"):
        W.parse_request(cmd[:-1] + bytes([cmd[-1] ^ 1]))
    with pytest.raises(ValueError, match="sync"):
        W.parse_request(bytes([0]) + cmd[1:])
    with pytest.raises(ValueError, match="bytes"):
        W.parse_request(cmd[:-1])
    with pytest.raises(ValueError, match="does not fit"):
        W.encode_request(1, a=1 << 18)

    reply = W.encode_reply(0, err=4, done=1, hp=208, sp=3, obj=0x100CF, q=0x0A95D3B7)
    # literal: 5a, status 0, err 4, done 1, hp 0x00d0, sp 0x0003, obj 0x0100cf,
    # q little-endian 0x0A95D3B7, 13 zero bytes, sum 0xd1
    assert reply.hex() == \
        "5a000401d0000300cf0001b7d3950a0000000000000000000000000000d1"
    assert len(reply) == W.RPL_LEN == 30
    assert W.parse_reply(reply) == {"status": 0, "err": 4, "done": 1, "hp": 208,
                                     "sp": 3, "obj": 0x100CF, "q": 0x0A95D3B7}
    with pytest.raises(ValueError, match="checksum"):
        W.parse_reply(reply[:-1] + bytes([reply[-1] ^ 1]))
    with pytest.raises(ValueError, match="sync"):
        W.parse_reply(bytes([0xA5]) + reply[1:])
    with pytest.raises(ValueError, match="bytes"):
        W.parse_reply(reply + b"\x00")
    ident = W.parse_reply(W.encode_reply(**W.ident_expected()))
    assert ident["obj"] == W.IDENT_MAGIC and ident["q"] == W.IDENT_WORD


def test_the_echo_probe_returns_each_byte_on_the_wire():
    """M2HW-02 - the UARTs carry bytes both ways, driven and decoded bit by bit
    Claims: the echo top returns 0x00, 0xFF, 0x55 and 0xA3 with a high stop bit; a frame whose stop bit is low is rejected, with a concurrent monitor showing tx idle from before the malformed byte through a bounded reply window, and the next valid byte is still echoed; the transmitter is decoded bit by bit from its start edge
    """
    top = SimEcho(power_on_cycles=16)
    sim = Simulator(top)
    got = []
    results = []
    low = []
    phase = {"name": None}

    async def monitor(ctx):
        # concurrent: records any cycle in which tx is low while a phase is armed
        while True:
            if phase["name"] and ctx.get(top.uart_tx) == 0:
                low.append(phase["name"])
            await ctx.tick()

    async def drive(ctx, byte, stop=1):
        ctx.set(top.uart_rx, 1)
        await ctx.tick()
        await ctx.tick()
        for bit in bit_send(byte, stop):
            ctx.set(top.uart_rx, bit)
            for _ in range(DIVISOR):
                await ctx.tick()

    async def receive(ctx):
        for _ in range(DIVISOR * 3):
            if ctx.get(top.uart_tx) == 0:
                break
            await ctx.tick()
        else:
            return None
        # detection is about one cycle into the start bit; bit 0 is centred 1.5 bits in
        for _ in range(DIVISOR + DIVISOR // 2 - 1):
            await ctx.tick()
        value = 0
        for i in range(8):
            if i:
                for _ in range(DIVISOR):
                    await ctx.tick()
            value |= ctx.get(top.uart_tx) << i
        for _ in range(DIVISOR):          # the stop bit centre
            await ctx.tick()
        stop = ctx.get(top.uart_tx)
        for _ in range(DIVISOR // 2):
            await ctx.tick()
        return (value, stop) if stop == 1 else ("bad stop bit", value)

    async def bench(ctx):
        ctx.set(top.uart_rx, 1)
        for _ in range(40):
            await ctx.tick()
        for byte in (0x00, 0xFF, 0x55, 0xA3):
            await drive(ctx, byte)
            got.append(await receive(ctx))
            for _ in range(DIVISOR * 2):
                await ctx.tick()
        # a frame with a low stop bit is a framing error: no reply. The monitor runs
        # from before the malformed byte through a bounded reply window.
        phase["name"] = "malformed"
        await drive(ctx, 0x41, stop=0)
        for _ in range(DIVISOR * 12):
            await ctx.tick()
        phase["name"] = "window"
        for _ in range(DIVISOR * 2):
            await ctx.tick()
        results.append(list(low))
        phase["name"] = None
        # then a valid byte is echoed again
        await drive(ctx, 0x42)
        got.append(await receive(ctx))

    sim.add_testbench(bench)
    sim.add_testbench(monitor, background=True)
    sim.add_clock(1e-6)
    sim.add_clock(1e-6, domain="por")
    sim.run()
    assert got[:4] == [(b, 1) for b in (0x00, 0xFF, 0x55, 0xA3)], got
    assert results == [[]], ("a low stop bit produced a reply on tx", results)
    assert got[4] == (0x42, 1), got


def test_the_echo_bench_keeps_a_byte_arriving_on_the_dequeue_edge():
    """M2HW-03 - EchoBench keeps the byte that arrives on the dequeue edge
    Claims: a pending byte handed to the transmitter on the same edge a new byte arrives loses neither (tx sees the old one, the new stays pending); a byte arriving while pending cannot leave sets overrun and does not replace the pending byte
    """
    top = SimEchoBench()
    sim = Simulator(top)
    seen = []

    async def bench(ctx):
        ctx.set(top.rx_data, 0)
        ctx.set(top.rx_strobe, 0)
        ctx.set(top.tx_ready, 0)
        await ctx.tick()
        # A arrives, cannot leave yet
        ctx.set(top.rx_data, 0x11)
        ctx.set(top.rx_strobe, 1)
        await ctx.tick()
        ctx.set(top.rx_strobe, 0)
        # B arrives while pending A cannot leave: overrun, A stays
        ctx.set(top.rx_data, 0x22)
        ctx.set(top.rx_strobe, 1)
        await ctx.tick()
        ctx.set(top.rx_strobe, 0)
        seen.append(("overrun after blocked B", ctx.get(top.bench.overrun)))
        # now transmitter ready AND C arrives on the same edge: A leaves, C stays
        ctx.set(top.rx_data, 0x33)
        ctx.set(top.rx_strobe, 1)
        ctx.set(top.tx_ready, 1)
        await ctx.delay(1e-9)
        if ctx.get(top.tx_strobe):
            seen.append(("deq byte", ctx.get(top.tx_data)))
        await ctx.tick()
        ctx.set(top.rx_strobe, 0)
        # C is now pending: let it leave, keeping tx_ready high for the empty check
        ctx.set(top.tx_ready, 1)
        await ctx.delay(1e-9)
        if ctx.get(top.tx_strobe):
            seen.append(("second deq", ctx.get(top.tx_data)))
        await ctx.tick()
        await ctx.delay(1e-9)
        seen.append(("empty after", ctx.get(top.tx_strobe)))

    sim.add_testbench(bench)
    sim.add_clock(1e-6)
    sim.run()
    assert ("overrun after blocked B", 1) in seen, seen
    assert ("deq byte", 0x11) in seen, seen
    assert ("second deq", 0x33) in seen, seen
    assert ("empty after", 0) in seen, seen


def test_the_framed_protocol_on_bench_executes_nothing_for_refused_frames():
    """M2HW-04 - the bench protocol runs commands, refuses bad frames and keeps backpressured replies whole
    Claims: with the transmitter stalled 1 cycle in 3 the replies are still complete and parse; IDENT, a corrupt frame and an unknown command whose low five bits alias CONS never assert the machine's start or a region strobe; high padding bits in a slot are ignored (READ_HEAP with a=0|1<<23 reads row 0); a partial request leaves the protocol in PAYLOAD and a following sync byte is consumed as payload, not treated as a new frame
    """
    nil = O.nil()
    ident = W.encode_request(W.CMD_IDENT)
    corrupt = bytearray(W.encode_request(1, a=nil, b=nil))
    corrupt[20] ^= 0x40
    alias = W.encode_request(0x21, a=nil, b=nil)
    good = W.encode_request(2, a=0)
    padded = bytearray(good)
    padded[4] = 0x80                    # high padding bit of the a slot (bit 23)
    padded[20] = W.checksum(bytes(padded[1:20]))
    padded = bytes(padded)

    requests = [ident, bytes(corrupt), alias, padded, good]
    starts = {}
    strobes = {}

    def sample(ctx, top):
        idx = sample.index
        starts.setdefault(idx, 0)
        strobes.setdefault(idx, False)
        if ctx.get(top.bench.machine.start):
            starts[idx] += 1
        for r in REGIONS:
            region = getattr(top.bench.machine, r)
            if ctx.get(region.r_en) or ctx.get(region.w_en):
                strobes[idx] = True

    sample.index = 0
    # wrap run_bytes per request to attribute observations to the frame being exchanged
    replies = []
    for n, frame in enumerate(requests):
        sample.index = n
        replies.append(run_bytes([frame], ready_pattern=(1, 3), sample=sample)[0])
    parsed = [W.parse_reply(r) for r in replies]
    assert [p["status"] for p in parsed[:3]] == [0, W.STATUS_BAD_SUM, W.STATUS_BAD_CMD]
    for n in (0, 1, 2):
        assert starts[n] == 0, (n, starts[n])
        assert strobes[n] is False, (n, "a region strobed on a refused frame")
    assert parsed[3]["q"] == 0x40004004E, "padding bit must be ignored, not added"
    assert parsed[4]["q"] == 0x40004004E

    # partial request: the protocol stays in PAYLOAD and consumes a sync byte as payload
    top = B.M2ByteTop()
    sim = Simulator(top)
    state = {}
    partial = W.encode_request(2, a=0)[:10]

    async def bench(ctx):
        ctx.set(top.rx_data, 0)
        ctx.set(top.rx_strobe, 0)
        ctx.set(top.tx_ready, 1)
        await ctx.tick()
        for byte in partial:
            ctx.set(top.rx_data, byte)
            ctx.set(top.rx_strobe, 1)
            await ctx.tick()
        ctx.set(top.rx_strobe, 0)
        await ctx.tick()
        state["after_partial"] = ctx.get(top.bench.state)
        ctx.set(top.rx_data, W.REQ_SYNC)
        ctx.set(top.rx_strobe, 1)
        await ctx.tick()
        ctx.set(top.rx_strobe, 0)
        await ctx.tick()
        state["after_sync"] = ctx.get(top.bench.state)
        state["tx"] = ctx.get(top.tx_strobe)

    sim.add_testbench(bench)
    sim.add_clock(1e-6)
    sim.run()
    assert state["after_partial"] == B.PAYLOAD
    assert state["after_sync"] == B.PAYLOAD, "the sync byte inside a frame was treated as a header"
    assert state["tx"] == 0


def test_the_m2_bench_refuses_the_m3_command_codes_without_touching_the_machine():
    """M2HW-09 - the M2 bench answers BAD_CMD for codes 18..22 and leaves the machine idle
    Claims: codes 18, 19, 20, 21 and 22 on the M2 byte bench return status BAD_CMD with the idle state fields unchanged (err 0, done 0, hp 207, sp 0, obj 0, q 0) and never assert start or any region strobe
    """
    idle = {"err": 0, "done": 0, "hp": 207, "sp": 0, "obj": 0, "q": 0}
    for code in range(18, 23):
        observed = {"starts": 0, "strobes": False}

        def sample(ctx, top):
            if ctx.get(top.bench.machine.start):
                observed["starts"] += 1
            for r in REGIONS:
                region = getattr(top.bench.machine, r)
                if ctx.get(region.r_en) or ctx.get(region.w_en):
                    observed["strobes"] = True

        reply = run_bytes([W.encode_request(code, a=O.nil(), b=O.nil())],
                          sample=sample)[0]
        parsed = W.parse_reply(reply)
        assert parsed["status"] == W.STATUS_BAD_CMD, (code, parsed)
        assert {k: parsed[k] for k in idle} == idle, (code, parsed)
        assert observed == {"starts": 0, "strobes": False}, (code, observed)


def test_the_board_resets_then_runs_a_real_command_through_the_uart():
    """M2HW-05 - M2Board holds reset for 15 edges, then answers a real command bit by bit
    Claims: reset_active is high before the first edge and after edges 1..14 and low after edge 15; after release a bit-banged READ_SYM 1 answers with status 0, err 0, done 1, hp 207, sp 0, obj 0 and q 0x2001001, with a high stop bit on every decoded byte
    """
    top = SimBoard(power_on_cycles=16)
    sim = Simulator(top)
    result = {"reset": []}

    async def tick(ctx, n=1):
        for _ in range(n):
            await ctx.tick()

    async def send(ctx, frame):
        for byte in frame:
            for bit in bit_send(byte):
                ctx.set(top.uart_rx, bit)
                await tick(ctx, DIVISOR)

    async def bench(ctx):
        ctx.set(top.uart_rx, 1)
        result["reset"].append(("before", ctx.get(top.reset_active)))
        for k in range(1, 17):
            await tick(ctx)
            result["reset"].append((k, ctx.get(top.reset_active)))
        await tick(ctx, 30)
        request = W.encode_request(3, a=1)       # READ_SYM 1: a real machine command
        await send(ctx, request)
        got = []
        for _ in range(W.RPL_LEN):
            for _ in range(DIVISOR * 4):
                if ctx.get(top.uart_tx) == 0:
                    break
                await ctx.tick()
            else:
                got.append(None)
                continue
            await tick(ctx, DIVISOR // 2)
            value = 0
            for i in range(8):
                await tick(ctx, DIVISOR)
                value |= ctx.get(top.uart_tx) << i
            await tick(ctx, DIVISOR)          # stop bit centre
            if ctx.get(top.uart_tx) != 1:
                result["stop"] = "low"
            await tick(ctx, DIVISOR // 2)
            got.append(value)
        result["got"] = got

    sim.add_testbench(bench)
    sim.add_clock(1e-6)
    sim.add_clock(1e-6, domain="por")
    sim.run()
    reset = dict(result["reset"])
    assert reset["before"] == 1 and reset[1] == 1 and reset[14] == 1
    assert reset[15] == 0 and reset[16] == 0, result["reset"]
    assert result.get("stop") != "low"
    assert None not in result["got"], result["got"]
    reply = W.parse_reply(bytes(result["got"]))
    assert reply == {"status": 0, "err": 0, "done": 1, "hp": 207, "sp": 0, "obj": 0,
                     "q": 0x2001001}, reply


def test_the_hardware_gate_requires_exact_transcripts_and_a_good_ident(tmp_path, monkeypatch):
    """M2HW-06 - the hardware gate requires exact transcripts, an IDENT preflight and a matching manifest
    Claims: judge fails an empty reply list, a missing final reply and an extra reply, and a checksum-valid reply with one wrong field; run_gate stops after an unreadable or wrong IDENT without sending a command, and stops the transcript after a short reply; check_bitstream refuses a missing manifest, a wrong sha, wrong top, wrong pins, a non-board clock name, a NaN achieved frequency and a wrong constraint; verify_and_program resolves a repo-relative path from outside the repo, hands the loader a private copy of the exact hashed bytes, records the artifact path and digest, removes the copy, and a failed programming run never opens the port; the byte bench passes the whole gate
    """
    import hashlib
    import json

    import m2_hw

    derived, idle = m2_hw.plan_expectations()
    assert m2_hw.check_derived(derived, idle) == []
    drifted = list(derived)
    drifted[0] = dict(drifted[0], hp=206)
    assert m2_hw.check_derived(drifted, idle), "a changed row must be reported as drift"
    assert m2_hw.check_derived(derived, dict(idle, done=1)), "a changed idle snapshot must drift"

    expected = m2_hw.expected_replies()
    frames = m2_hw.clean_requests() + m2_hw.control_requests()
    replies = m2_hw.run_sequence_sim(frames)
    ok, checks = m2_hw.judge(expected, replies)
    assert ok and all(c["ok"] for c in checks), [c for c in checks if not c["ok"]]
    # cardinality: no replies, one missing, one extra
    ok_empty, _ = m2_hw.judge(expected, [])
    assert not ok_empty, "an empty transcript must not pass"
    assert not m2_hw.judge(expected, replies[:-1])[0], "a missing reply must fail"
    assert not m2_hw.judge(expected, replies + [replies[-1]])[0], "an extra reply must fail"
    # a checksum-valid reply with one wrong field
    wrong = W.encode_reply(0, err=0, done=1, hp=208, sp=1, obj=m2_hw.CONS_207, q=0xBAD)
    bad = list(replies)
    bad[1] = wrong
    assert not m2_hw.judge(expected, bad)[0], "a wrong q must fail even with a valid checksum"

    # IDENT preflight: a bad or absent IDENT sends no further frame
    calls = []

    def stub_bad(frame):
        calls.append(frame)
        return b""

    ok_gate, checks = m2_hw.run_gate(stub_bad)
    assert not ok_gate and len(calls) == 1, "a missing IDENT must stop before any command"
    wrong_ident = W.encode_reply(W.STATUS_OK, err=0, done=1, hp=0, sp=0,
                                 obj=W.IDENT_MAGIC, q=W.IDENT_WORD ^ 1)
    calls.clear()
    ok_gate, _ = m2_hw.run_gate(lambda f: (calls.append(f), wrong_ident)[1])
    assert not ok_gate and len(calls) == 1, "a wrong IDENT must stop before any command"

    # a short reply mid-sequence stops the transcript
    seq = list(replies)
    seq[5] = seq[5][:3]
    sent = []

    def stub_short(frame):
        i = len(sent)
        sent.append(frame)
        return seq[i] if i < len(seq) else b""

    ok_gate, _ = m2_hw.run_gate(stub_short)
    assert not ok_gate
    assert len(sent) == 1 + 5, f"transcript continued past the short reply: {len(sent)}"

    # the good transcript through the same transport passes
    sent.clear()

    def stub_good(frame):
        i = len(sent)
        sent.append(frame)
        return replies[i]

    ok_gate, checks = m2_hw.run_gate(stub_good)
    assert ok_gate and len(sent) == len(frames), (len(sent), len(frames))

    bit = tmp_path / "m2_board.bit"
    bit.write_bytes(b"\x00" * 64)
    with pytest.raises(SystemExit, match="manifest"):
        m2_hw.check_bitstream(bit)
    digest = hashlib.sha256(bit.read_bytes()).hexdigest()
    manifest = tmp_path / "m2_board.inputs.json"
    record = {"top": m2_hw.EXPECTED_TOP,
              "pins": dict(m2_hw.EXPECTED_PINS),
              "fmax": {"$glbnet$clk$TRELLIS_IO_IN": {"achieved_mhz": 58.0,
                                                    "constraint_mhz": 25.0}},
              "files": {"build/m2_board.bit": digest}}
    manifest.write_text(json.dumps(record))
    named = m2_hw.check_bitstream(bit)
    assert named["sha256"] == digest and named["pins"]["uart_rx"] == "M13"
    for patch, match in (
            ({"files": {"build/m2_board.bit": "0" * 64}}, "does not match"),
            ({"top": "lisp15.board:EchoTop"}, "top"),
            ({"pins": {"clk": "P6", "uart_tx": "P11"}}, "pin map"),
            ({"pins": {"clk": "P6", "uart_tx": "P11", "uart_rx": "M14"}}, "pin map"),
            ({"fmax": {"$glbnet$clk$TRELLIS_IO_IN": {"achieved_mhz": 58.0,
                                                    "constraint_mhz": 30.0}}}, "25 MHz"),
            ({"fmax": {"$glbnet$clk$TRELLIS_IO_IN": {"achieved_mhz": float("nan"),
                                                    "constraint_mhz": 25.0}}}, "25 MHz"),
            ({"fmax": {"not_clk": {"achieved_mhz": 58.0, "constraint_mhz": 25.0}}},
             "clk net"),
            ({"fmax": {}}, "timed clocks"),
    ):
        changed = dict(record)
        changed.update(patch)
        manifest.write_text(json.dumps(changed))
        with pytest.raises(SystemExit, match=match):
            m2_hw.check_bitstream(bit)

    # verify_and_program: the loader gets a private copy of the exact hashed bytes;
    # the fallback resolves a repo-relative path from outside the repo; a failed
    # programming run never opens the port
    root = tmp_path / "repo"
    (root / "build").mkdir(parents=True)
    fake_bit = root / "build" / "m2_board.bit"
    fake_bit.write_bytes(b"\x5a" * 96)
    fake_digest = hashlib.sha256(fake_bit.read_bytes()).hexdigest()
    (root / "build" / "m2_board.inputs.json").write_text(json.dumps({
        "top": m2_hw.EXPECTED_TOP, "pins": dict(m2_hw.EXPECTED_PINS),
        "fmax": {"$glbnet$clk$TRELLIS_IO_IN": {"achieved_mhz": 57.0,
                                              "constraint_mhz": 25.0}},
        "files": {"m2_board.bit": fake_digest}}))
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)
    monkeypatch.setattr(m2_hw, "ROOT", root)
    captured = {}

    def fake_program(loader, board=None, cable_index=None, freq=None, cwd=None):
        captured["bytes"] = loader.read_bytes()
        captured["loader"] = str(loader)
        captured["cwd"] = str(cwd)
        return {"cmd": ["openFPGALoader", "stub"], "returncode": 0, "done": True}, True

    info, rec, ok = m2_hw.verify_and_program("build/m2_board.bit", program=fake_program)
    assert ok and captured["bytes"] == fake_bit.read_bytes()
    assert captured["loader"].startswith(str(root / "build"))
    assert captured["cwd"] == str(root)
    assert rec["artifact"] == "build/m2_board.bit"
    assert rec["artifact_sha256"] == fake_digest
    assert rec["loader_file"].startswith("build/.verified-m2_board.bit")
    assert not (root / "build" / ".verified-m2_board.bit").exists(), "the copy was left behind"

    # a failed programming run returns before the port is opened
    monkeypatch.setattr(m2_hw, "verify_and_program",
                        lambda *a, **k: ({}, {"cmd": [], "returncode": 1,
                                              "done": False}, False))

    def no_port(*a, **k):
        raise AssertionError("the port was opened after a failed programming run")

    monkeypatch.setattr(m2_hw, "Serial", no_port)
    assert m2_hw.main(["--port", "/dev/never", "--bitstream", "build/m2_board.bit",
                       "--program"]) == 1


def test_the_pin_file_places_every_port_and_the_build_is_staged(tmp_path, monkeypatch):
    """M2HW-07 - the pin file places the three ports and a failed rebuild publishes no manifest
    Claims: tools/colorlight_5a_75b.lpf places clk P6, uart_tx P11, uart_rx M13 and states 25 MHz; lpf_places refuses a file that places no pin or omits a port; check_timing refuses zero or two clocks, a non-clk clock and a bad constraint; a build over an existing manifest whose nextpnr fails leaves no manifest and no staging directory
    """
    import synth_board

    lpf = open(os.path.join(HERE, "..", "tools", "colorlight_5a_75b.lpf")).read()
    placed = synth_board.lpf_places(lpf, ["clk", "uart_tx", "uart_rx"])
    assert placed == {"clk": "P6", "uart_tx": "P11", "uart_rx": "M13"}
    assert "FREQUENCY NET \"clk\" 25.0 MHz;" in lpf
    with pytest.raises(SystemExit, match="places no pins"):
        synth_board.lpf_places("# nothing here\n", ["clk"])
    with pytest.raises(SystemExit, match="led"):
        synth_board.lpf_places(lpf, ["clk", "uart_tx", "uart_rx", "led"])

    good = {"fmax": {"$glbnet$clk$TRELLIS_IO_IN": {"achieved_mhz": 58.0,
                                                  "constraint_mhz": 25.0}}}
    assert synth_board.check_timing(good)[0] == "$glbnet$clk$TRELLIS_IO_IN"
    with pytest.raises(SystemExit, match="clocks"):
        synth_board.check_timing({"fmax": {}})
    with pytest.raises(SystemExit, match="clocks"):
        synth_board.check_timing({"fmax": {**good["fmax"], "other": good["fmax"]
                                           ["$glbnet$clk$TRELLIS_IO_IN"]}})
    with pytest.raises(SystemExit, match="clk net"):
        synth_board.check_timing({"fmax": {"$glbnet$uart$X": {"achieved_mhz": 58.0,
                                                             "constraint_mhz": 25.0}}})
    with pytest.raises(SystemExit, match="clk net"):
        synth_board.check_timing({"fmax": {"not_clk": {"achieved_mhz": 58.0,
                                                       "constraint_mhz": 25.0}}})
    with pytest.raises(SystemExit, match="clk net"):
        synth_board.check_timing({"fmax": {"$glbnet$clk$X": {"achieved_mhz": 58.0,
                                                            "constraint_mhz": 30.0}}})
    with pytest.raises(SystemExit, match="MHz"):
        synth_board.check_timing({"fmax": {"$glbnet$clk$TRELLIS_IO_IN":
                                           {"achieved_mhz": 58.0,
                                            "constraint_mhz": 30.0}}})
    with pytest.raises(SystemExit, match="finite"):
        synth_board.check_timing({"fmax": {"$glbnet$clk$TRELLIS_IO_IN":
                                           {"achieved_mhz": float("nan"),
                                            "constraint_mhz": 25.0}}})
    assert synth_board.is_board_clock("$glbnet$clk$TRELLIS_IO_IN")
    assert not synth_board.is_board_clock("not_clk")

    build_dir = tmp_path / "build"
    build_dir.mkdir()
    bit = build_dir / "m2_echo.bit"
    manifest = build_dir / "m2_echo.inputs.json"
    bit.write_bytes(b"old")
    manifest.write_text('{"ok": true}')
    stub = tmp_path / "bin"
    stub.mkdir()
    fake = stub / "nextpnr-ecp5"
    fake.write_text("#!/bin/sh\nif [ \"$1\" = \"--version\" ]; then echo 'nextpnr fake'; exit 0; fi\n"
                    "echo 'nextpnr refused'; exit 1\n")
    fake.chmod(0o755)
    monkeypatch.setenv("PATH", f"{stub}:{os.environ['PATH']}")
    with pytest.raises(SystemExit, match="nextpnr"):
        synth_board.build("lisp15.board:EchoTop", "m2_echo",
                          os.path.join(HERE, "..", "tools", "colorlight_5a_75b.lpf"),
                          "1", build_dir=str(build_dir))
    assert not manifest.exists(), "a failed rebuild left the previous manifest in place"
    assert not list(build_dir.glob(".stage-*")), "the staging directory survived a failure"


def test_a_request_sent_while_the_reply_is_blocked_is_not_queued():
    """M2HW-08 - the bench does not queue a request that arrives while a reply is blocked
    Claims: with the transmitter held unready during a reply, a complete second request is ignored; when the transmitter is released exactly the first 30-byte reply is sent and the protocol returns to WAIT_SYNC with no further byte
    """
    nil = O.nil()
    first = W.encode_request(2, a=0)        # READ_HEAP 0
    second = W.encode_request(1, a=nil, b=nil)  # CONS(NIL, NIL), must not execute
    top = B.M2ByteTop()
    sim = Simulator(top)
    result = {}

    async def bench(ctx):
        ctx.set(top.rx_data, 0)
        ctx.set(top.rx_strobe, 0)
        ctx.set(top.tx_ready, 0)
        await ctx.tick()
        for frame in (first, second):
            for byte in frame:
                ctx.set(top.rx_data, byte)
                ctx.set(top.rx_strobe, 1)
                await ctx.tick()
            ctx.set(top.rx_strobe, 0)
            await ctx.tick()
        got = []
        ctx.set(top.tx_ready, 1)
        for _ in range(300):
            if ctx.get(top.tx_strobe):
                got.append(ctx.get(top.tx_data))
            await ctx.tick()
        result["got"] = bytes(got)
        result["state"] = ctx.get(top.bench.state)
        result["hp"] = ctx.get(top.bench.machine.hp)

    sim.add_testbench(bench)
    sim.add_clock(1e-6)
    sim.run()
    assert result["state"] == B.WAIT_SYNC
    assert len(result["got"]) == W.RPL_LEN, len(result["got"])
    reply = W.parse_reply(result["got"])
    assert reply["status"] == 0 and reply["q"] == 0x40004004E and reply["hp"] == 207
    assert result["hp"] == 207, "the ignored CONS must not have allocated a row"
