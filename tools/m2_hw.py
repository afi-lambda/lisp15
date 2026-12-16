#!/usr/bin/env python3
"""The M2 hardware gate: run the M2 command sequence on the board and compare.

    python3 tools/m2_hw.py --plan                  # model only, no port opens
    python3 tools/m2_hw.py --sim                   # the same gate on the byte bench
    python3 tools/m2_hw.py --port /dev/ttyUSB1 --bitstream build/m2_board.bit

Three modes, one comparison: the frozen expectations below are re-derived from the
Amaranth simulation in ``--plan`` (drift is a refusal before any port opens), the same
gate runs against ``M2ByteTop`` in ``--sim``, and the default mode runs it on the wire.
The transport is the only thing that differs.

The sequence starts from the machine's reset state (hp = 207, sp = 0, q = 0) as the
bitstream configures it. Every expectation carries the whole reply: err, hp, sp, obj,
q, and done. Two negative controls follow the clean sequence: a frame whose checksum is
wrong must answer status 1 and change nothing, and an unknown command must answer
status 2 and change nothing.

A board verdict names the bitstream it judged: the sha256 of the file and the sibling
manifest's pin map are checked before the port is opened, and a bitstream without a
manifest that places clk, uart_tx and uart_rx is refused.
"""

import argparse
import hashlib
import json
import os
import pathlib
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))

from lisp15 import objects as O        # noqa: E402
from lisp15 import wire as W           # noqa: E402

NIL = O.nil()
CONS_207 = 0x100CF
SEQ = [
    {"cmd": 2, "a": 0},                      # READ_HEAP 0
    {"cmd": 15, "a": CONS_207},              # DEREF of a dangling pointer
    {"cmd": 1, "a": NIL, "b": NIL},          # CONS(NIL, NIL)
    {"cmd": 2, "a": 207},                    # READ_HEAP 207
    {"cmd": 3, "a": 1},                      # READ_SYM 1
    {"cmd": 15, "a": CONS_207},              # DEREF, now live
    {"cmd": 16, "a": CONS_207},              # CAR
    {"cmd": 17, "a": CONS_207},              # CDR
    {"cmd": 4, "a": 1},                      # READ_NAME 1
    {"cmd": 4, "a": 22},                     # READ_NAME 22
    {"cmd": 11, "a": NIL},                   # CHECK
    {"cmd": 12, "a": NIL},                   # ATOM
    {"cmd": 13, "a": NIL},                   # NULL
    {"cmd": 14, "a": NIL, "b": NIL},         # EQ identical
    {"cmd": 14, "a": O.integer(1), "b": O.integer(2)},  # EQ distinct fixnums
    {"cmd": 16, "a": NIL},                   # CAR of an atom, refused
]

# Derived from the M2 Amaranth simulation on the boot image (see --plan).
# Each entry: err, hp, sp, obj, q; the board's reply must also carry status 0 and done 1.
FROZEN = [
    {"err": 0, "hp": 207, "sp": 0, "obj": 0, "q": 0x40004004E},
    {"err": 4, "hp": 207, "sp": 0, "obj": 0, "q": 0x40004004E},
    {"err": 0, "hp": 208, "sp": 0, "obj": CONS_207, "q": 0x40004004E},
    {"err": 0, "hp": 208, "sp": 0, "obj": CONS_207, "q": 0x800020000},
    {"err": 0, "hp": 208, "sp": 0, "obj": CONS_207, "q": 0x2001001},
    {"err": 0, "hp": 208, "sp": 0, "obj": CONS_207, "q": 0x800020000},
    {"err": 0, "hp": 208, "sp": 0, "obj": CONS_207, "q": NIL},
    {"err": 0, "hp": 208, "sp": 0, "obj": CONS_207, "q": NIL},
    {"err": 0, "hp": 208, "sp": 0, "obj": CONS_207,
     "q": 0x100000000000000000000000000000054},
    {"err": 0, "hp": 208, "sp": 0, "obj": CONS_207,
     "q": 0xA00000000000045434E45524546464944},
    {"err": 0, "hp": 208, "sp": 0, "obj": CONS_207, "q": 0x1},
    {"err": 0, "hp": 208, "sp": 0, "obj": CONS_207, "q": 0x20001},
    {"err": 0, "hp": 208, "sp": 0, "obj": CONS_207, "q": 0x20001},
    {"err": 0, "hp": 208, "sp": 0, "obj": CONS_207, "q": 0x20001},
    {"err": 0, "hp": 208, "sp": 0, "obj": CONS_207, "q": NIL},
    {"err": 4, "hp": 208, "sp": 0, "obj": CONS_207, "q": NIL},
]


class Serial:
    """Minimal raw 8N1 port at a fixed baud rate, non-blocking, with a deadline."""

    def __init__(self, path, baud=115200, timeout=2.0):
        import termios
        import tty
        self.path = path
        self.timeout = timeout
        self.fd = os.open(path, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
        tty.setraw(self.fd)
        attrs = termios.tcgetattr(self.fd)
        speed = {9600: termios.B9600, 115200: termios.B115200}[baud]
        attrs[4] = speed
        attrs[5] = speed
        attrs[6][termios.VMIN] = 0
        attrs[6][termios.VTIME] = 0
        termios.tcsetattr(self.fd, termios.TCSANOW, attrs)
        termios.tcflush(self.fd, termios.TCIOFLUSH)
        # the kernel's queue is not the adapter's: drain until the line is quiet
        self.drain()

    def drain(self, quiet=0.05, limit=0.5):
        end = time.monotonic() + limit
        last = b""
        while time.monotonic() < end:
            try:
                chunk = os.read(self.fd, 256)
            except BlockingIOError:
                chunk = b""
            if chunk:
                last = chunk
                continue
            time.sleep(min(quiet, max(0.0, end - time.monotonic())))
            try:
                if not os.read(self.fd, 256) and last is not None:
                    pass
            except BlockingIOError:
                pass
        return last

    def write(self, data, timeout=None):
        payload = memoryview(bytes(data))
        deadline = time.monotonic() + (timeout if timeout is not None else self.timeout)
        while payload:
            if time.monotonic() >= deadline:
                raise TimeoutError("the write did not finish inside its budget")
            try:
                written = os.write(self.fd, payload)
            except BlockingIOError:
                written = 0
            if written:
                payload = payload[written:]
                continue
            time.sleep(0.001)

    def read(self, count):
        out = b""
        deadline = time.monotonic() + self.timeout
        while len(out) < count and time.monotonic() < deadline:
            try:
                out += os.read(self.fd, count - len(out))
            except BlockingIOError:
                time.sleep(0.002)
            except OSError:
                time.sleep(0.005)
        return out

    def exchange(self, frame):
        self.drain(quiet=0.01, limit=0.05)
        self.write(frame)
        return self.read(W.RPL_LEN)

    def close(self):
        os.close(self.fd)


def run_sequence_sim(requests):
    """Drive M2ByteTop at byte level through the whole sequence in one simulation."""
    from amaranth.sim import Simulator
    from lisp15.board import M2ByteTop
    top = M2ByteTop()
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


def plan_expectations():
    """Re-derive the frozen expectations from the M2 RTL and refuse drift."""
    import m2_run
    from lisp15 import boot
    out = m2_run.Machine(boot.build_boot()).run(SEQ)
    derived = []
    for row in out:
        e = row["edges"][2]
        derived.append({"err": e["err"], "hp": e["hp"], "sp": e["sp"],
                        "obj": e["obj"], "q": e["q"]})
    return derived


def check_derived(derived):
    problems = []
    for i, (got, want) in enumerate(zip(derived, FROZEN)):
        if got != want:
            problems.append(f"row {i}: derived {got} != frozen {want}")
    if len(derived) != len(FROZEN):
        problems.append(f"{len(derived)} rows derived, {len(FROZEN)} frozen")
    return problems


def check_bitstream(path):
    """Name the artifact, and refuse one whose manifest does not place the three pins."""
    path = pathlib.Path(path)
    if not path.exists() and (ROOT / path).exists():
        path = ROOT / path
    if not path.exists():
        raise SystemExit(f"bitstream {path} does not exist")
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    manifest = path.with_suffix(".inputs.json")
    if not manifest.exists():
        raise SystemExit(f"no manifest beside {path} (expected {manifest.name}); "
                         "build with tools/synth_board.py")
    record = json.loads(manifest.read_text())
    recorded = None
    for key, value in record.get("files", {}).items():
        if key == path.name or key.endswith("/" + path.name):
            recorded = value
            break
    if recorded is None:
        raise SystemExit(f"the manifest beside {path} does not record it: "
                         "it cannot be the bitstream that build produced")
    if recorded != digest:
        raise SystemExit(f"bitstream sha256 {digest} does not match the manifest's {recorded}")
    pins = record.get("pins", {})
    missing = [p for p in ("clk", "uart_tx", "uart_rx") if p not in pins]
    if missing:
        raise SystemExit(f"the manifest places no pin for: {', '.join(missing)}")
    return {"path": str(path), "sha256": digest, "pins": pins,
            "fmax": record.get("fmax", {}), "utilization": record.get("utilization", {})}


def judge(requests, replies, expected_ident=None):
    """Compare replies (bytes) with FROZEN; return (ok, checks)."""
    checks = []
    expected_ident = expected_ident or W.ident_expected()
    frames = []
    # the first request is IDENT; the rest are the sequence plus the two controls
    ok_all = True
    for n, (req, rep) in enumerate(zip(requests, replies)):
        want = expected_ident if n == 0 else FROZEN[n - 1]
        try:
            got = W.parse_reply(rep)
        except ValueError as e:
            checks.append({"n": n, "ok": False, "why": f"reply unreadable: {e}",
                           "raw": rep.hex()})
            ok_all = False
            continue
        if n == 0:
            want_full = dict(expected_ident)
        else:
            want_full = {"status": 0, "done": 1, **want}
        good = all(got.get(k) == v for k, v in want_full.items())
        checks.append({"n": n, "ok": good, "cmd": req[1],
                       "got": {k: got.get(k) for k in want_full},
                       "want": want_full})
        ok_all = ok_all and good
    return ok_all, checks


def control_frames():
    """The two negative controls: a broken checksum and an unknown command."""
    corrupt = bytearray(W.encode_request(2, a=0))
    corrupt[20] ^= 0x40
    return [bytes(corrupt), W.encode_request(0x33, a=0)]


def judge_all(all_requests, all_replies):
    """The clean sequence and the two controls against one list of replies."""
    n_clean = 1 + len(SEQ)
    requests, replies = all_requests[:n_clean], all_replies[:n_clean]
    ok, checks = judge(requests, replies)
    last = FROZEN[-1]
    control_ok = True
    for name, status, reply_bytes in zip(
            ("bad checksum", "unknown command"),
            (W.STATUS_BAD_SUM, W.STATUS_BAD_CMD), all_replies[n_clean:]):
        try:
            got = W.parse_reply(reply_bytes)
        except ValueError as e:
            checks.append({"control": name, "ok": False, "why": str(e)})
            control_ok = False
            continue
        same = (got["status"] == status and got["hp"] == last["hp"]
                and got["sp"] == last["sp"] and got["obj"] == last["obj"]
                and got["q"] == last["q"])
        checks.append({"control": name, "ok": same, "got": got})
        control_ok = control_ok and same
    return ok and control_ok, checks


def clean_and_control_requests():
    requests = [W.encode_ident()] + [
        W.encode_request(step["cmd"], step.get("a", 0), step.get("b", 0))
        for step in SEQ]
    return requests + control_frames()


def run_board(port_path, timeout=2.0):
    port = Serial(port_path, timeout=timeout)
    try:
        all_requests = clean_and_control_requests()
        replies = [port.exchange(frame) for frame in all_requests]
    finally:
        port.close()
    return judge_all(all_requests, replies)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", action="store_true",
                        help="re-derive the frozen expectations, open no port")
    parser.add_argument("--sim", action="store_true",
                        help="run the gate against M2ByteTop (no hardware)")
    parser.add_argument("--port", default="/dev/ttyUSB1")
    parser.add_argument("--bitstream", default=None,
                        help="the bitstream the board is running (required on hardware)")
    parser.add_argument("--json", default=None, help="write the verdict JSON here")
    args = parser.parse_args(argv)
    t0 = time.time()
    verdict = {"mode": "plan" if args.plan else "sim" if args.sim else "board",
               "ok": False}
    try:
        derived = plan_expectations()
        problems = check_derived(derived)
        verdict["derived"] = derived
        if problems:
            verdict["why"] = problems
            raise SystemExit(2)
        if args.plan:
            for i, row in enumerate(derived):
                print(f"{i:2d} cmd={SEQ[i]['cmd']:2d} err={row['err']} hp={row['hp']} "
                      f"sp={row['sp']} obj=0x{row['obj']:x} q=0x{row['q']:x}")
            verdict["ok"] = True
            print("plan: the model reproduces the frozen expectations")
            return 0
        if args.sim:
            all_requests = clean_and_control_requests()
            replies = run_sequence_sim(all_requests)
            ok, checks = judge_all(all_requests, replies)
            verdict["checks"] = checks
            verdict["ok"] = ok
            print(f"sim: {'ok' if ok else 'FAILED'}")
            if not ok:
                for c in checks:
                    if not c["ok"]:
                        print("  ", c)
            return 0 if ok else 1
        # hardware
        if not args.bitstream:
            raise SystemExit("--bitstream is required for a board verdict")
        verdict["bitstream"] = check_bitstream(args.bitstream)
        ok, checks = run_board(args.port)
        verdict["checks"] = checks
        verdict["ok"] = ok
        print(f"board {args.port}: {'ok' if ok else 'FAILED'} "
              f"({sum(1 for c in checks if c['ok'])}/{len(checks)} checks)")
        for c in checks:
            if not c["ok"]:
                print("  ", json.dumps(c))
        return 0 if ok else 1
    finally:
        verdict["seconds"] = round(time.time() - t0, 2)
        if args.json:
            pathlib.Path(args.json).write_text(json.dumps(verdict, indent=2, default=str) + "\n")


if __name__ == "__main__":
    sys.exit(main())
