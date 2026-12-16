"""The M2 board: framing, the UARTs, the protocol and the pins.

Three levels, each proving one piece so a failure names its level:

- the wire format as pure functions on both sides (`lisp15.wire`), with refusals;
- the UARTs bit by bit, on the echo probe (no memory, no protocol);
- the framed protocol on the bench (byte interface) and, once, behind the real UARTs
  on `M2Board`, bit by bit on both lines.
"""

import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))

from amaranth import ClockDomain, Elaboratable, Module, Signal   # noqa: E402
from amaranth.sim import Simulator                               # noqa: E402

from lisp15 import board as B          # noqa: E402
from lisp15 import boot, objects as O, wire as W  # noqa: E402

DIVISOR = max(3, int(round(25_000_000 / 115_200)))     # 217 cycles per bit


class SimEcho(B.EchoTop):
    SIM = True


class SimBoard(B.M2Board):
    SIM = True


def run_bytes(requests, image=None):
    """Drive the bench through requests, collect each 30-byte reply, return replies."""
    top = B.M2ByteTop(image)
    sim = Simulator(top)
    replies = []

    async def bench(ctx):
        ctx.set(top.rx_data, 0)
        ctx.set(top.rx_strobe, 0)
        ctx.set(top.tx_ready, 1)          # the transmitter is always ready here
        await ctx.tick()
        for frame in requests:
            assert len(frame) == W.REQ_LEN
            for byte in frame:
                ctx.set(top.rx_data, byte)
                ctx.set(top.rx_strobe, 1)
                await ctx.tick()
            ctx.set(top.rx_strobe, 0)
            got = []
            for _ in range(80):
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


def bit_send(byte):
    """Bits on the wire for one 8N1 byte, LSB first: start, 8 data, stop."""
    return [0] + [(byte >> i) & 1 for i in range(8)] + [1]


def test_the_wire_format_round_trips_and_refuses_bad_frames():
    """M2HW-01 - the wire format round-trips and refuses bad frames
    Claims: requests and replies encode and decode to their fields; a wrong sync, length or checksum is refused; the RTL module takes its constants from the same wire module
    """
    assert W.REQ_SYNC == 0xA5 and W.RPL_SYNC == 0x5A
    assert B.W is W, "the RTL protocol must take its constants from lisp15.wire"
    cmd = W.encode_request(16, a=O.cons(1), b=O.nil(), din=0x123456789ABCDEF0123)
    assert len(cmd) == W.REQ_LEN
    assert W.parse_request(cmd) == {"cmd": 16, "a": O.cons(1), "b": O.nil(),
                                    "din": 0x123456789ABCDEF0123}
    assert W.encode_request(3, a=1) == W.encode_request(3, a=1)
    with pytest.raises(ValueError, match="checksum"):
        W.parse_request(cmd[:-1] + bytes([cmd[-1] ^ 1]))
    with pytest.raises(ValueError, match="sync"):
        W.parse_request(bytes([0]) + cmd[1:])
    with pytest.raises(ValueError, match="bytes"):
        W.parse_request(cmd[:-1])
    with pytest.raises(ValueError, match="does not fit"):
        W.encode_request(1, a=1 << 18)

    reply = W.encode_reply(0, err=4, done=1, hp=208, sp=3, obj=0x100CF,
                           q=(0x2A5 << 18) | 0x1D3B7)
    assert len(reply) == W.RPL_LEN
    assert W.parse_reply(reply) == {"status": 0, "err": 4, "done": 1, "hp": 208,
                                     "sp": 3, "obj": 0x100CF,
                                     "q": (0x2A5 << 18) | 0x1D3B7}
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
    Claims: the echo top returns 0x00, 0xFF, 0x55 and 0xA3 exactly, with the receive line driven one bit per divisor cycles and the transmit line decoded one bit at a time
    """
    top = SimEcho(power_on_cycles=16)
    sim = Simulator(top)
    got = []

    async def drive(ctx, byte):
        ctx.set(top.uart_rx, 1)
        await ctx.tick()
        await ctx.tick()
        for bit in bit_send(byte):
            ctx.set(top.uart_rx, bit)
            for _ in range(DIVISOR):
                await ctx.tick()

    async def bench(ctx):
        ctx.set(top.uart_rx, 1)
        for _ in range(40):
            await ctx.tick()          # past the power-on reset, line idle
        for byte in (0x00, 0xFF, 0x55, 0xA3):
            await drive(ctx, byte)
            # wait for the start bit on tx
            for _ in range(DIVISOR * 3):
                if ctx.get(top.uart_tx) == 0:
                    break
                await ctx.tick()
            else:
                got.append(None)
                continue
            # sample at the middle of each bit: the start bit already began
            for _ in range(DIVISOR // 2):
                await ctx.tick()
            value = 0
            for i in range(8):
                for _ in range(DIVISOR):
                    await ctx.tick()
                value |= ctx.get(top.uart_tx) << i
            for _ in range(DIVISOR):      # stop bit
                await ctx.tick()
            got.append(value)
            # let the transmitter return to idle before the next byte
            for _ in range(DIVISOR * 2):
                await ctx.tick()

    sim.add_testbench(bench)
    sim.add_clock(1e-6)
    sim.add_clock(1e-6, domain="por")
    sim.run()
    assert got == [0x00, 0xFF, 0x55, 0xA3], got


def test_the_framed_protocol_runs_m2_commands_on_bench():
    """M2HW-03 - the framed protocol runs M2 commands on the bench and refuses bad frames
    Claims: IDENT answers with its magic without touching the machine; after reset hp is 207 and sp 0; CONS(NIL,NIL) returns 0x100CF and hp 208; READ_HEAP of row 207 returns 0x800020000; DEREF of a dangling pointer gives err 4 and leaves q; CAR and CDR of the live cons return NIL; READ_SYM 1 returns 0x2001001; CAR of NIL is refused with err 4; a bad checksum answers status 1 and changes nothing; an unknown command answers status 2
    """
    nil = O.nil()
    cons = 0x100CF                     # cons row 207, the first row after the boot image
    ident = W.encode_request(W.CMD_IDENT)
    cons_req = W.encode_request(1, a=nil, b=nil)
    read_heap = W.encode_request(2, a=207)
    deref_dangling = W.encode_request(15, a=cons)       # before CONS: row 207 is past hp
    deref_live = W.encode_request(15, a=cons)           # after CONS: live
    car_cons = W.encode_request(16, a=cons)
    cdr_cons = W.encode_request(17, a=cons)
    read_sym = W.encode_request(3, a=1)
    car_nil = W.encode_request(16, a=nil)
    bad_sum = bytearray(cons_req)
    bad_sum[20] ^= 0x40
    unknown = W.encode_request(0x33, a=nil)

    # the dangling DEREF comes before the CONS that makes row 207 live
    reqs = [ident, deref_dangling, cons_req, read_heap, read_sym, deref_live,
            car_cons, cdr_cons, bytes(bad_sum), unknown, car_nil]
    replies = [W.parse_reply(r) for r in run_bytes(reqs)]
    (i, dd, c, rh, rs, dl, car, cdr, bs, unk, cn) = replies

    assert i == W.ident_expected()
    assert c["status"] == 0 and c["err"] == 0 and c["done"] == 1
    assert c["obj"] == cons and c["hp"] == 208 and c["sp"] == 0
    assert rh["q"] == 0x800020000, hex(rh["q"])
    assert dd["err"] == 4 and dd["status"] == 0    # dangling DEREF refused
    assert rs["q"] == 0x2001001, hex(rs["q"])
    assert dl["err"] == 0 and dl["q"] == 0x800020000
    assert car["err"] == 0 and car["q"] == nil
    assert cdr["err"] == 0 and cdr["q"] == nil
    assert bs["status"] == W.STATUS_BAD_SUM
    assert unk["status"] == W.STATUS_BAD_CMD and unk["hp"] == 208
    assert cn["err"] == 4 and cn["status"] == 0


def test_the_board_identifies_itself_through_the_uart():
    """M2HW-04 - the board answers IDENT through the real UARTs, both lines bit by bit
    Claims: with the receive pin driven one bit per divisor cycles and the transmit pin decoded the same way, M2Board answers IDENT with status 0 and the magic in obj and q; the power-on reset released the machine so hp is 207 and sp 0
    """
    top = SimBoard(power_on_cycles=16)
    sim = Simulator(top)
    result = {}

    async def tick(ctx, n=1):
        for _ in range(n):
            await ctx.tick()

    async def bench(ctx):
        ctx.set(top.uart_rx, 1)
        await tick(ctx, 30)            # past the power-on reset, line idle
        result["hp0"] = ctx.get(top.bench.machine.hp)
        request = W.encode_ident()
        for byte in request:
            for bit in bit_send(byte):
                ctx.set(top.uart_rx, bit)
                await tick(ctx, DIVISOR)
        # the receiver answers in the middle of the last stop bit, so the reply begins
        # before that bit time ends: start looking for its start bit at once
        # decode 30 bytes from the transmit pin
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
            await tick(ctx, DIVISOR)
            got.append(value)
        result["got"] = got

    sim.add_testbench(bench)
    sim.add_clock(1e-6)
    sim.add_clock(1e-6, domain="por")
    sim.run()
    assert result["hp0"] == 207
    assert None not in result["got"], result["got"]
    reply = W.parse_reply(bytes(result["got"]))
    assert reply == W.ident_expected()


def test_the_hardware_gate_refuses_drift_and_unnamed_bitstreams(tmp_path):
    """M2HW-05 - the hardware gate re-derives its expectations and refuses an unnamed bitstream
    Claims: --plan mode re-derives the frozen rows from the M2 RTL and reports a changed frozen row as drift; check_bitstream refuses a missing manifest, a manifest whose sha256 does not match the file, and a manifest that places no pin for a port; the byte bench passes the clean sequence and both controls
    """
    sys.path.insert(0, os.path.join(HERE, "..", "tools"))
    import m2_hw

    derived = m2_hw.plan_expectations()
    assert m2_hw.check_derived(derived) == []
    drifted = list(derived)
    drifted[0] = dict(drifted[0], hp=206)
    assert m2_hw.check_derived(drifted), "a changed row must be reported as drift"

    bit = tmp_path / "m2_board.bit"
    bit.write_bytes(b"\x00" * 64)
    with pytest.raises(SystemExit, match="manifest"):
        m2_hw.check_bitstream(bit)
    import hashlib
    digest = hashlib.sha256(bit.read_bytes()).hexdigest()
    manifest = tmp_path / "m2_board.inputs.json"
    record = {"files": {"build/m2_board.bit": digest},
              "pins": {"clk": "P6", "uart_tx": "P11", "uart_rx": "M13"}}
    manifest.write_text(__import__("json").dumps(record))
    named = m2_hw.check_bitstream(bit)
    assert named["sha256"] == digest and named["pins"]["uart_tx"] == "P11"
    record["files"]["build/m2_board.bit"] = "0" * 64
    manifest.write_text(__import__("json").dumps(record))
    with pytest.raises(SystemExit, match="does not match"):
        m2_hw.check_bitstream(bit)
    record["files"]["build/m2_board.bit"] = digest
    record["pins"] = {"clk": "P6"}
    manifest.write_text(__import__("json").dumps(record))
    with pytest.raises(SystemExit, match="uart_tx"):
        m2_hw.check_bitstream(bit)

    all_requests = m2_hw.clean_and_control_requests()
    replies = m2_hw.run_sequence_sim(all_requests)
    ok, checks = m2_hw.judge_all(all_requests, replies)
    assert ok and all(c["ok"] for c in checks), [c for c in checks if not c["ok"]]
    # a reply with one flipped byte must fail the comparison, not pass by default
    replies[1] = replies[1][:-1] + bytes([replies[1][-1] ^ 1])
    ok2, checks2 = m2_hw.judge_all(all_requests, replies)
    assert not ok2


def test_the_pin_file_places_every_port_and_no_unplaced_pin_is_allowed():
    """M2HW-06 - the pin constraints place the three ports and refuse a missing one
    Claims: tools/colorlight_5a_75b.lpf places clk on P6, uart_tx on P11 and uart_rx on M13 and states 25 MHz; synth_board.lpf_places refuses a file that places no pin and a file that omits a port
    """
    sys.path.insert(0, os.path.join(HERE, "..", "tools"))
    import synth_board

    lpf = open(os.path.join(HERE, "..", "tools", "colorlight_5a_75b.lpf")).read()
    placed = synth_board.lpf_places(lpf, ["clk", "uart_tx", "uart_rx"])
    assert placed == {"clk": "P6", "uart_tx": "P11", "uart_rx": "M13"}
    assert "FREQUENCY NET \"clk\" 25.0 MHz;" in lpf
    with pytest.raises(SystemExit, match="places no pins"):
        synth_board.lpf_places("# nothing here\n", ["clk"])
    with pytest.raises(SystemExit, match="led"):
        synth_board.lpf_places(lpf, ["clk", "uart_tx", "uart_rx", "led"])
