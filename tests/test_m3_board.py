"""The M3 board: M3 command codes behind the framed protocol and UARTs."""

import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))
sys.path.insert(0, os.path.join(HERE, "..", "tools"))

from amaranth.sim import Simulator  # noqa: E402

from lisp15 import boot, objects as O, wire as W  # noqa: E402
from lisp15.m3_board import (M3Board, M3ByteTop, M3_IDENT_MAGIC,  # noqa: E402
                             M3_IDENT_WORD, M3_CMD_LAST)

DIVISOR = max(3, int(round(25_000_000 / 115_200)))


class SimM3Board(M3Board):
    SIM = True


def bit_send(byte, stop=1):
    return [0] + [(byte >> i) & 1 for i in range(8)] + [stop]


def pack_intern(name):
    word = 0
    for i, ch in enumerate(name):
        word |= (ord(ch) & 0x7F) << (7 * i)
    word |= (len(name) & 0x1F) << 112
    return {"cmd": 18, "a": word & 0x3FFFF, "b": (word >> 18) & 0x3FFFF,
            "din": (word >> 36) & ((1 << 90) - 1)}


def run_bytes(requests):
    top = M3ByteTop()
    sim = Simulator(top)
    replies = []

    async def bench(ctx):
        ctx.set(top.rx_data, 0)
        ctx.set(top.rx_strobe, 0)
        ctx.set(top.tx_ready, 1)
        await ctx.tick()
        for frame in requests:
            for byte in frame:
                ctx.set(top.rx_data, byte)
                ctx.set(top.rx_strobe, 1)
                await ctx.tick()
            ctx.set(top.rx_strobe, 0)
            got = []
            for _ in range(1200):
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


def test_m3_board_accepts_m3_commands_and_identifies_as_m3():
    """M3HW-01 - M3 bench serves codes 18..22 and answers with the M3 identity
    Claims: IDENT returns status 0, err 0, done 1, obj magic M3, q M3 word; INTERN A returns 0x2001A and hp 210; PROPERTY_GET on symbol 26/absent returns NIL; code 23 is BAD_CMD with unchanged state
    """
    intern = pack_intern("A")
    requests = [
        W.encode_request(W.CMD_IDENT),
        W.encode_request(18, intern["a"], intern["b"], intern["din"]),
        W.encode_request(19, a=0x2001A, b=0x20008),  # CAR indicator, absent on A
        W.encode_request(23, a=0, b=0),
    ]
    replies = run_bytes(requests)
    assert all(len(r) == W.RPL_LEN for r in replies), [len(r) for r in replies]
    ident, got_intern, get_miss, bad = [W.parse_reply(r) for r in replies]
    assert ident == {"status": 0, "err": 0, "done": 1, "hp": 0, "sp": 0,
                     "obj": M3_IDENT_MAGIC, "q": M3_IDENT_WORD}, ident
    assert got_intern["status"] == 0 and got_intern["err"] == 0
    assert got_intern["done"] == 1 and got_intern["hp"] == 210
    assert got_intern["q"] == 0x2001A, got_intern
    assert get_miss["status"] == 0 and get_miss["err"] == 0
    assert get_miss["q"] == O.nil(), get_miss
    assert bad["status"] == W.STATUS_BAD_CMD, bad
    idle = {"err": 0, "done": 0, "hp": 210, "sp": 0, "obj": 0,
            "q": O.nil()}
    assert {k: bad[k] for k in idle} == idle, bad
    assert M3_CMD_LAST == 22


def test_m3_board_sim_gate_matches_the_plan():
    """M3HW-02 - m3_hw --plan has no drift and --sim agrees with every expected reply
    Claims: plan_expectations reproduces the frozen rows and idle snapshot; byte-level M3ByteTop simulation produces the exact expected transcript with all checks passing
    """
    import m3_hw

    derived, idle = m3_hw.plan_expectations()
    assert m3_hw.check_derived(derived, idle) == []
    frames = m3_hw.clean_requests() + m3_hw.control_requests()
    replies = m3_hw.run_sequence_sim(frames)
    ok, checks = m3_hw.judge(m3_hw.expected_replies(), replies)
    assert ok, [c for c in checks if not c["ok"]]
    assert len(checks) == len(m3_hw.expected_replies())


def test_m3_board_resets_then_runs_a_real_command_through_the_uart():
    """M3HW-03 - M3Board holds reset for 15 edges, then answers a real M3 command bit by bit
    Claims: reset_active is high before edge 1 and after edges 1..14 and low after edge 15; after release a bit-banged READ_SYM 1 answers status 0, err 0, done 1, hp 207, sp 0, obj 0, q 0x2001001 with high stop bits
    """
    top = SimM3Board(power_on_cycles=16)
    sim = Simulator(top)
    result = {"reset": []}

    async def tick(ctx, n=1):
        for _ in range(n):
            await ctx.tick()

    async def bench(ctx):
        ctx.set(top.uart_rx, 1)
        result["reset"].append(("before", ctx.get(top.reset_active)))
        for k in range(1, 17):
            await tick(ctx)
            result["reset"].append((k, ctx.get(top.reset_active)))
        await tick(ctx, 30)
        for byte in W.encode_request(3, a=1):
            for bit in bit_send(byte):
                ctx.set(top.uart_rx, bit)
                await tick(ctx, DIVISOR)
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
    assert reply == {"status": 0, "err": 0, "done": 1, "hp": 207, "sp": 0,
                     "obj": 0, "q": 0x2001001}, reply


def test_m3_board_retained_record_matches_its_manifest():
    """M3HW-04 - retained M3 board verdict and manifest agree
    Claims: docs/m3/m3-board-manifest.json records top lisp15.m3_board:M3Board, pins clk=P6/uart_tx=P11/uart_rx=M13, 16 DP16KD, 3 IO and the bitstream sha256; docs/m3/m3-board-verdict.json says ok with 22/22 checks and the same artifact sha256 and manifest sha256
    """
    import hashlib
    import json
    manifest_path = os.path.join(HERE, "..", "docs", "m3", "m3-board-manifest.json")
    verdict_path = os.path.join(HERE, "..", "docs", "m3", "m3-board-verdict.json")
    manifest_raw = open(manifest_path, "rb").read()
    manifest = json.loads(manifest_raw)
    verdict = json.load(open(verdict_path))
    assert manifest["top"] == "lisp15.m3_board:M3Board"
    assert manifest["pins"] == {"clk": "P6", "uart_tx": "P11", "uart_rx": "M13"}
    assert manifest["utilization"]["DP16KD"]["used"] == 16
    assert manifest["utilization"]["TRELLIS_IO"]["used"] == 3
    bit_sha = manifest["files"]["m3_board.bit"]
    assert len(bit_sha) == 64
    assert manifest["files"]["m3_board.v"]
    assert verdict["ok"] is True
    assert verdict["mode"] == "board"
    assert len(verdict["checks"]) == 22
    assert all(c["ok"] for c in verdict["checks"])
    assert verdict["bitstream"]["sha256"] == bit_sha
    assert verdict["program"]["done"] is True and verdict["program"]["returncode"] == 0
    assert hashlib.sha256(manifest_raw).hexdigest() == verdict["bitstream"]["manifest_sha256"]


def test_m3_hw_binds_reported_sha_to_the_bytes_given_to_the_loader(tmp_path):
    """M3HW-05 - the reported artifact hash is the hash of the programmed bytes
    Claims: check_bitstream reads the source bitstream exactly once; verify_and_program hands the injected loader a private .bit file outside the artifact path, its bytes hash to the reported artifact_sha256, and the staging directory is removed afterwards
    """
    import hashlib
    import json
    import pathlib
    import m3_hw

    raw = b"M3-BOARD-TEST-IMAGE\x00\x01"
    bit = tmp_path / "fake.bit"
    bit.write_bytes(raw)
    manifest = tmp_path / "fake.inputs.json"
    manifest.write_text(json.dumps({
        "top": "lisp15.m3_board:M3Board",
        "pins": {"clk": "P6", "uart_tx": "P11", "uart_rx": "M13"},
        "fmax": {"$glbnet$clk$TRELLIS_IO_IN": {"achieved_mhz": 50.0,
                                              "constraint_mhz": 25}},
        "files": {"fake.bit": hashlib.sha256(raw).hexdigest()},
    }))
    seen = {}

    def fake_program(path, **kwargs):
        seen["path"] = path
        seen["sha"] = hashlib.sha256(path.read_bytes()).hexdigest()
        return {"cmd": [], "returncode": 0, "done": True}, True

    original = pathlib.Path.read_bytes
    reads = {"source": 0}

    def counting_read(self):
        if self.resolve() == bit.resolve():
            reads["source"] += 1
        return original(self)

    pathlib.Path.read_bytes = counting_read
    try:
        info, record, ok = m3_hw.verify_and_program(str(bit), program=fake_program)
    finally:
        pathlib.Path.read_bytes = original
    assert reads["source"] == 1, reads
    assert ok is True
    assert record["artifact_sha256"] == hashlib.sha256(raw).hexdigest()
    assert seen["sha"] == record["artifact_sha256"]
    assert seen["path"].suffix == ".bit"
    assert seen["path"].resolve() != bit.resolve()
    assert seen["path"].parent.name.startswith(".verified-")
    assert not seen["path"].exists() and not seen["path"].parent.exists()
