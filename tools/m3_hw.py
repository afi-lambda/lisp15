#!/usr/bin/env python3
"""The M3 hardware gate: M3 commands over the framed serial channel.

    python3 tools/m3_hw.py --plan
    python3 tools/m3_hw.py --sim
    python3 tools/m3_hw.py --port /dev/ttyUSB1 --bitstream build/m3_board.bit --program

Same stop-and-wait frame and 30-byte reply layout as M2.  M3 adds command codes
18..22 and its own identity word/magic; the board top is
``lisp15.m3_board:M3Board`` on the same clk/uart pins.
"""

import argparse
import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import time

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))

from lisp15 import objects as O        # noqa: E402
from lisp15 import wire as W           # noqa: E402
from m2_hw import (Serial, judge, run_exchanges, program_bitstream,  # noqa: E402
                   key_for_path)

NIL = O.nil()
CONS_207 = 0x100CF
DIN = 0x123456789ABCDEF0123
EXPECTED_TOP = "lisp15.m3_board:M3Board"
EXPECTED_PINS = {"clk": "P6", "uart_tx": "P11", "uart_rx": "M13"}


def pack_intern(name):
    word = 0
    for i, ch in enumerate(name):
        word |= (ord(ch) & 0x7F) << (7 * i)
    word |= (len(name) & 0x1F) << 112
    return {"cmd": 18, "a": word & 0x3FFFF, "b": (word >> 18) & 0x3FFFF,
            "din": (word >> 36) & ((1 << 90) - 1)}


SEQ = [
    {"cmd": 2, "a": 0},                                  # READ_HEAP 0
    {"cmd": 1, "a": 7, "b": NIL},                        # CONS(7,NIL) -> row 207
    {"cmd": 16, "a": CONS_207},                          # CAR -> 7
    {"cmd": 17, "a": CONS_207},                          # CDR -> NIL
    {"cmd": 17, "a": NIL},                               # CDR(NIL) -> symbol 0 plist
    {"cmd": 3, "a": 1},                                  # READ_SYM 1
    {"cmd": 4, "a": 1},                                  # READ_NAME 1
    pack_intern("M3"),                                   # INTERN miss: symbol 26
    pack_intern("M3"),                                   # INTERN hit
    {"cmd": 19, "a": 0x2001A, "b": 0x20008},             # PROPERTY_GET absent CAR
    {"cmd": 20, "a": 0x2001A, "b": 0x20008, "din": 7},   # PROPERTY_PUT insert CAR=7
    {"cmd": 19, "a": 0x2001A, "b": 0x20008},             # PROPERTY_GET present
    {"cmd": 21, "a": NIL},                               # APVAL_GET NIL -> NIL
    {"cmd": 21, "a": 0x2001A},                           # APVAL_GET absent
    {"cmd": 22, "a": 0x2001A, "din": 9},                 # APVAL_SET insert 9
    {"cmd": 21, "a": 0x2001A},                           # APVAL_GET present
    {"cmd": 4, "a": 26},                                 # READ_NAME 26
    {"cmd": 2, "a": 207},                                # READ_HEAP 207
]

FROZEN = [
    {"err": 0, "hp": 207, "sp": 0, "obj": 0, "q": 0x40004004E},
    {"err": 0, "hp": 208, "sp": 0, "obj": CONS_207, "q": 0x40004004E},
    {"err": 0, "hp": 208, "sp": 0, "obj": CONS_207, "q": 0x7},
    {"err": 0, "hp": 208, "sp": 0, "obj": CONS_207, "q": NIL},
    {"err": 0, "hp": 208, "sp": 0, "obj": CONS_207, "q": 0x10003},
    {"err": 0, "hp": 208, "sp": 0, "obj": CONS_207, "q": 0x2001001},
    {"err": 0, "hp": 208, "sp": 0, "obj": CONS_207,
     "q": 0x100000000000000000000000000000054},
    {"err": 0, "hp": 212, "sp": 0, "obj": CONS_207, "q": 0x2001A},
    {"err": 0, "hp": 212, "sp": 0, "obj": CONS_207, "q": 0x2001A},
    {"err": 0, "hp": 212, "sp": 0, "obj": CONS_207, "q": NIL},
    {"err": 0, "hp": 214, "sp": 0, "obj": CONS_207, "q": 0x7},
    {"err": 0, "hp": 214, "sp": 0, "obj": CONS_207, "q": 0x40007},
    {"err": 0, "hp": 214, "sp": 0, "obj": CONS_207, "q": 0x60000},
    {"err": 0, "hp": 214, "sp": 0, "obj": CONS_207, "q": NIL},
    {"err": 0, "hp": 216, "sp": 0, "obj": CONS_207, "q": 0x9},
    {"err": 0, "hp": 216, "sp": 0, "obj": CONS_207, "q": 0x40009},
    {"err": 0, "hp": 216, "sp": 0, "obj": CONS_207,
     "q": 0x20000000000000000000000000000334D},
    {"err": 0, "hp": 216, "sp": 0, "obj": CONS_207, "q": 0x800000007},
]

IDLE_SNAPSHOT = {"err": 0, "done": 0, "hp": 216, "sp": 0, "obj": CONS_207,
                 "q": 0x800000007}
FOLLOW_UP_ROW = {"err": 0, "done": 1, "hp": 216, "sp": 0, "obj": CONS_207,
                 "q": 0x800000007}


def plan_expectations():
    """Re-derive the frozen rows from the M3 RTL simulation."""
    import m3_run
    from lisp15 import boot
    out = m3_run.Machine(boot.build_boot()).run(SEQ)
    derived = [{"err": row["err"], "hp": row["hp"], "sp": row["sp"],
                "obj": row["obj"], "q": row["q"]} for row in out]
    last = out[-1]
    idle = {"err": last["err"], "done": 0, "hp": last["hp"], "sp": last["sp"],
            "obj": last["obj"], "q": last["q"]}
    return derived, idle


def check_derived(derived, idle):
    problems = []
    if len(derived) != len(FROZEN):
        problems.append(f"{len(derived)} rows derived, {len(FROZEN)} frozen")
    for i, (got, want) in enumerate(zip(derived, FROZEN)):
        if got != want:
            problems.append(f"row {i}: derived {got} != frozen {want}")
    if idle != IDLE_SNAPSHOT:
        problems.append(f"idle snapshot derived {idle} != frozen {IDLE_SNAPSHOT}")
    return problems


def clean_requests():
    requests = [W.encode_request(W.CMD_IDENT)]
    for step in SEQ:
        requests.append(W.encode_request(step["cmd"], step.get("a", 0),
                                         step.get("b", 0), step.get("din", 0)))
    return requests


def control_requests():
    corrupt = bytearray(W.encode_request(1, a=NIL, b=NIL))
    corrupt[20] ^= 0x40
    alias = W.encode_request(0x21, a=NIL, b=NIL)       # low five bits = 1 (CONS)
    observation = W.encode_request(2, a=207)
    return [bytes(corrupt), alias, observation]


def ident_expected():
    from lisp15.m3_board import M3_IDENT_MAGIC, M3_IDENT_WORD
    return {"status": 0, "err": 0, "done": 1, "hp": 0, "sp": 0,
            "obj": M3_IDENT_MAGIC, "q": M3_IDENT_WORD}


def expected_replies():
    plan = [dict(ident_expected(), n="IDENT", kind="probe")]
    for i, row in enumerate(FROZEN):
        plan.append({"status": 0, "done": 1, **row, "n": f"seq {i}",
                     "kind": "command"})
    plan.append({"status": W.STATUS_BAD_SUM, **IDLE_SNAPSHOT,
                 "n": "corrupt CONS frame", "kind": "control"})
    plan.append({"status": W.STATUS_BAD_CMD, **IDLE_SNAPSHOT,
                 "n": "unknown 0x21 frame", "kind": "control"})
    plan.append({"status": 0, **FOLLOW_UP_ROW, "n": "READ_HEAP after controls",
                 "kind": "observation"})
    return plan


def run_gate(exchange):
    frames = clean_requests() + control_requests()
    expected = expected_replies()
    checks = []
    ident_reply = exchange(frames[0])
    try:
        if len(ident_reply) != W.RPL_LEN:
            raise ValueError(f"reply is {len(ident_reply)} bytes, not {W.RPL_LEN}")
        got = W.parse_reply(ident_reply)
    except ValueError as e:
        return False, [{"name": "IDENT", "ok": False, "why": f"unreadable: {e}",
                        "raw": bytes(ident_reply).hex()}]
    want = {k: v for k, v in expected[0].items() if k not in ("n", "kind")}
    if any(got.get(k) != v for k, v in want.items()):
        return False, [{"name": "IDENT", "ok": False, "got": got, "want": want}]
    checks.append({"name": "IDENT", "ok": True})
    replies = run_exchanges(exchange, frames[1:])
    ok, rest = judge(expected[1:], replies)
    checks.extend(rest)
    sent = 1 + len(replies)
    return ok and sent == len(frames), checks


def check_bitstream(path):
    path = pathlib.Path(path)
    if not path.exists() and (ROOT / path).exists():
        path = ROOT / path
    if not path.exists():
        raise SystemExit(f"bitstream {path} does not exist")
    raw_bytes = path.read_bytes()
    digest = hashlib.sha256(raw_bytes).hexdigest()
    manifest = path.with_suffix(".inputs.json")
    if not manifest.exists():
        raise SystemExit(f"no manifest beside {path} (expected {manifest.name})")
    raw = manifest.read_bytes()
    record = json.loads(raw)
    recorded = None
    for key, value in record.get("files", {}).items():
        if key == path.name or key.endswith("/" + path.name):
            recorded = value
            break
    if recorded is None:
        raise SystemExit(f"the manifest beside {path} does not record it")
    if recorded != digest:
        raise SystemExit(f"bitstream sha256 {digest} does not match manifest {recorded}")
    if record.get("top") != EXPECTED_TOP:
        raise SystemExit(f"manifest top {record.get('top')!r}, not {EXPECTED_TOP!r}")
    pins = record.get("pins") or {}
    if pins != EXPECTED_PINS:
        raise SystemExit(f"manifest pins {pins} != {EXPECTED_PINS}")
    clocks = record.get("fmax") or {}
    if len(clocks) != 1:
        raise SystemExit(f"manifest records {len(clocks)} timed clocks, not one")
    (clk, entry), = clocks.items()
    import synth_board
    if not synth_board.is_board_clock(clk):
        raise SystemExit(f"manifest times {clk!r}, not the board's clk net")
    achieved = synth_board.achieved_mhz(entry)
    if entry.get("constraint_mhz") != 25.0 or achieved is None or achieved < 25.0:
        raise SystemExit(f"manifest clock {clk!r} does not meet 25 MHz: {entry}")
    try:
        rel = path.resolve().relative_to(ROOT.resolve()).as_posix()
    except ValueError:
        rel = str(path)
    return {"path": rel, "sha256": digest, "manifest": key_for_path(manifest),
            "manifest_sha256": hashlib.sha256(raw).hexdigest(), "pins": pins,
            "top": record["top"], "fmax": clocks,
            "utilization": record.get("utilization", {}),
            "raw_bytes": raw_bytes}


def verify_and_program(bitstream_arg, program=program_bitstream,
                       board="colorlight", cable_index="1", freq="100000"):
    info = check_bitstream(bitstream_arg)
    raw = info.pop("raw_bytes")
    (ROOT / "build").mkdir(parents=True, exist_ok=True)
    stage_dir = pathlib.Path(tempfile.mkdtemp(prefix=".verified-", dir=ROOT / "build"))
    try:
        loader = stage_dir / pathlib.Path(info["path"]).name
        loader.write_bytes(raw)
        loader_key = key_for_path(loader)
        record, ok = program(loader, board=board, cable_index=cable_index,
                             freq=freq, cwd=ROOT)
    finally:
        shutil.rmtree(stage_dir, ignore_errors=True)
    record = dict(record)
    record["artifact"] = info["path"]
    record["artifact_sha256"] = info["sha256"]
    record["loader_file"] = loader_key
    record["loader_file_bytes"] = len(raw)
    return info, record, ok


def run_sequence_sim(requests):
    from amaranth.sim import Simulator
    from lisp15.m3_board import M3ByteTop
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
            for _ in range(600):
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


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", action="store_true")
    parser.add_argument("--sim", action="store_true")
    parser.add_argument("--port", default="/dev/ttyUSB1")
    parser.add_argument("--bitstream", default=None)
    parser.add_argument("--program", action="store_true")
    parser.add_argument("--board", default="colorlight")
    parser.add_argument("--cable-index", default="1")
    parser.add_argument("--jtag-freq", default="100000")
    parser.add_argument("--timeout", type=float, default=2.0)
    parser.add_argument("--json", default=None)
    args = parser.parse_args(argv)
    t0 = time.time()
    verdict = {"mode": "plan" if args.plan else "sim" if args.sim else "board",
               "ok": False}
    try:
        derived, idle = plan_expectations()
        problems = check_derived(derived, idle)
        verdict["derived"] = {"rows": derived, "idle": idle}
        if problems:
            verdict["why"] = problems
            print("drift:", problems)
            return 2
        if args.plan:
            for i, row in enumerate(derived):
                print(f"{i:2d} cmd={SEQ[i]['cmd']:2d} err={row['err']} hp={row['hp']} "
                      f"sp={row['sp']} obj=0x{row['obj']:x} q=0x{row['q']:x}")
            print("idle snapshot:", idle)
            verdict["ok"] = True
            print("plan: the model reproduces the frozen expectations")
            return 0
        if args.sim:
            frames = clean_requests() + control_requests()
            replies = run_sequence_sim(frames)
            ok, checks = judge(expected_replies(), replies)
            verdict["checks"] = checks
            verdict["ok"] = ok
            print(f"sim: {'ok' if ok else 'FAILED'} "
                  f"({sum(1 for c in checks if c['ok'])}/{len(checks)} checks)")
            for c in checks:
                if not c["ok"]:
                    print("  ", json.dumps(c, default=str))
            return 0 if ok else 1
        if not args.bitstream:
            raise SystemExit("--bitstream is required for a board verdict")
        if not args.program:
            raise SystemExit("--program is required for a board verdict")
        info, prog, prog_ok = verify_and_program(args.bitstream, board=args.board,
                                                 cable_index=args.cable_index,
                                                 freq=args.jtag_freq)
        verdict["bitstream"] = info
        verdict["program"] = prog
        if not prog_ok:
            verdict["why"] = "openFPGALoader did not report Done"
            print("board: FAILED - programming failed:", prog)
            return 1
        port = Serial(args.port, timeout=args.timeout)
        try:
            ok, checks = run_gate(port.exchange)
        finally:
            port.close()
        verdict["checks"] = checks
        verdict["ok"] = ok
        passed = sum(1 for c in checks if c["ok"])
        print(f"board {args.port}: {'ok' if ok else 'FAILED'} ({passed}/{len(checks)} checks)")
        for c in checks:
            if not c["ok"]:
                print("  ", json.dumps(c, default=str))
        return 0 if ok else 1
    finally:
        verdict["seconds"] = round(time.time() - t0, 2)
        if args.json:
            pathlib.Path(args.json).write_text(json.dumps(verdict, indent=2, default=str) + "\n")


if __name__ == "__main__":
    sys.exit(main())
