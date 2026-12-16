#!/usr/bin/env python3
"""The M2 hardware gate: run the M2 command sequence on the board and compare.

    python3 tools/m2_hw.py --plan
    python3 tools/m2_hw.py --sim
    python3 tools/m2_hw.py --port /dev/ttyUSB1 --bitstream build/m2_board.bit --program

Three modes, one expectation table. ``--plan`` re-derives the frozen rows from the
Amaranth simulation of the M2 RTL on the boot image (drift is a refusal before any port
opens), ``--sim`` runs the gate against ``M2ByteTop`` (byte bench), and the default mode
runs it on the wire after programming the bitstream.

The sequence starts from the machine's reset state (hp = 207, sp = 0, q = 0) as the
bitstream configures it. Every expectation carries the whole reply: status, done, err,
hp, sp, obj and q. The two negative controls follow the clean sequence:

- a CONS frame with valid operands and one flipped checksum byte must answer status 1
  and leave every machine field at the idle snapshot (done low, err/hp/sp/obj/q as the
  last command left them);
- an unknown wire command 0x21 -- whose low five bits would alias the allocating CONS
  command 1 -- with valid operands must answer status 2 and change nothing;
- a valid READ_HEAP after the controls checks that no delayed side effect occurred.

In board mode the bitstream is first checked against the sibling manifest (sha256, top
name, the exact pin map and the timed 25 MHz clock); that is local consistency between
the file and its build record, not an attestation of the device. With ``--program`` the
gate runs openFPGALoader on that same file, requires success, and only then opens the
port -- one bench run records programming and the serial verdict together. Without
``--program`` a board verdict is refused.
"""

import argparse
import hashlib
import json
import os
import pathlib
import re
import subprocess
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
DIN = 0x123456789ABCDEF0123

#: the board top and the pins this gate is for (the bench's 5A-75B, measured)
EXPECTED_TOP = "lisp15.board:M2Board"
EXPECTED_PINS = {"clk": "P6", "uart_tx": "P11", "uart_rx": "M13"}

SEQ = [
    {"cmd": 2, "a": 0},                                  # READ_HEAP 0
    {"cmd": 15, "a": CONS_207},                          # DEREF of a dangling pointer
    {"cmd": 1, "a": O.integer(7), "b": NIL},             # CONS(7, NIL) -> row 207
    {"cmd": 2, "a": 207},                                # READ_HEAP 207
    {"cmd": 16, "a": CONS_207},                          # CAR -> 7
    {"cmd": 17, "a": CONS_207},                          # CDR -> NIL
    {"cmd": 17, "a": NIL},                               # CDR(NIL) -> symbol 0 plist
    {"cmd": 3, "a": 1},                                  # READ_SYM 1
    {"cmd": 15, "a": CONS_207},                          # DEREF, now live
    {"cmd": 4, "a": 1},                                  # READ_NAME 1
    {"cmd": 4, "a": 22},                                 # READ_NAME 22
    {"cmd": 11, "a": NIL},                               # CHECK
    {"cmd": 12, "a": NIL},                               # ATOM
    {"cmd": 13, "a": NIL},                               # NULL
    {"cmd": 14, "a": NIL, "b": NIL},                     # EQ identical
    {"cmd": 14, "a": O.integer(1), "b": O.integer(2)},   # EQ distinct fixnums
    {"cmd": 5, "a": 0, "b": 0, "din": DIN},              # PUSH the 90-bit frame
    {"cmd": 7, "a": 0},                                  # READ_STACK 0
    {"cmd": 0, "a": 0},                                  # NOP
    {"cmd": 16, "a": NIL},                               # CAR of an atom, refused
]

# Derived from the M2 Amaranth simulation on the boot image (see --plan).
# Each entry: err, hp, sp, obj, q; the machine replies must also carry status 0 and done 1.
FROZEN = [
    {"err": 0, "hp": 207, "sp": 0, "obj": 0, "q": 0x40004004E},
    {"err": 4, "hp": 207, "sp": 0, "obj": 0, "q": 0x40004004E},
    {"err": 0, "hp": 208, "sp": 0, "obj": CONS_207, "q": 0x40004004E},
    {"err": 0, "hp": 208, "sp": 0, "obj": CONS_207, "q": 0x800000007},
    {"err": 0, "hp": 208, "sp": 0, "obj": CONS_207, "q": 0x7},
    {"err": 0, "hp": 208, "sp": 0, "obj": CONS_207, "q": NIL},
    {"err": 0, "hp": 208, "sp": 0, "obj": CONS_207, "q": 0x10003},
    {"err": 0, "hp": 208, "sp": 0, "obj": CONS_207, "q": 0x2001001},
    {"err": 0, "hp": 208, "sp": 0, "obj": CONS_207, "q": 0x800000007},
    {"err": 0, "hp": 208, "sp": 0, "obj": CONS_207,
     "q": 0x100000000000000000000000000000054},
    {"err": 0, "hp": 208, "sp": 0, "obj": CONS_207,
     "q": 0xA00000000000045434E45524546464944},
    {"err": 0, "hp": 208, "sp": 0, "obj": CONS_207, "q": 0x1},
    {"err": 0, "hp": 208, "sp": 0, "obj": CONS_207, "q": 0x20001},
    {"err": 0, "hp": 208, "sp": 0, "obj": CONS_207, "q": 0x20001},
    {"err": 0, "hp": 208, "sp": 0, "obj": CONS_207, "q": 0x20001},
    {"err": 0, "hp": 208, "sp": 0, "obj": CONS_207, "q": NIL},
    {"err": 0, "hp": 208, "sp": 1, "obj": CONS_207, "q": NIL},
    {"err": 0, "hp": 208, "sp": 1, "obj": CONS_207, "q": DIN},
    {"err": 0, "hp": 208, "sp": 1, "obj": CONS_207, "q": DIN},
    {"err": 4, "hp": 208, "sp": 1, "obj": CONS_207, "q": DIN},
]

#: the machine's idle snapshot after the last row above (done has fallen back to 0)
IDLE_SNAPSHOT = {"err": 4, "done": 0, "hp": 208, "sp": 1, "obj": CONS_207, "q": DIN}

#: a valid observation after the controls: row 207 must still read as CONS(7, NIL)
FOLLOW_UP_ROW = {"err": 0, "done": 1, "hp": 208, "sp": 1, "obj": CONS_207,
                 "q": 0x800000007}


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
        self.drain()

    def drain(self, quiet=0.05, limit=0.5):
        end = time.monotonic() + limit
        while time.monotonic() < end:
            try:
                if not os.read(self.fd, 256):
                    time.sleep(min(quiet, max(0.0, end - time.monotonic())))
            except BlockingIOError:
                time.sleep(min(quiet, max(0.0, end - time.monotonic())))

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


def plan_expectations():
    """Re-derive the frozen rows and idle snapshot from the M2 RTL."""
    import m2_run
    from lisp15 import boot
    out = m2_run.Machine(boot.build_boot()).run(SEQ)
    derived = []
    for row in out:
        e = row["edges"][2]
        derived.append({"err": e["err"], "hp": e["hp"], "sp": e["sp"],
                        "obj": e["obj"], "q": e["q"]})
    # the idle snapshot: done low, every other field as the last command left it
    last = out[-1]["after"]
    idle = {"err": last["err"], "done": last["done"], "hp": last["hp"],
            "sp": last["sp"], "obj": last["obj"], "q": last["q"]}
    return derived, idle


def check_derived(derived, idle):
    problems = []
    for i, (got, want) in enumerate(zip(derived, FROZEN)):
        if got != want:
            problems.append(f"row {i}: derived {got} != frozen {want}")
    if len(derived) != len(FROZEN):
        problems.append(f"{len(derived)} rows derived, {len(FROZEN)} frozen")
    if idle != IDLE_SNAPSHOT:
        problems.append(f"idle snapshot derived {idle} != frozen {IDLE_SNAPSHOT}")
    return problems


def clean_requests():
    """The IDENT probe, then the 20 command frames (din forwarded when present)."""
    requests = [W.encode_ident()]
    for step in SEQ:
        requests.append(W.encode_request(step["cmd"], step.get("a", 0),
                                         step.get("b", 0), step.get("din", 0)))
    return requests


def control_requests():
    """A corrupt CONS frame with valid operands and an aliasing unknown command."""
    corrupt = bytearray(W.encode_request(1, a=NIL, b=NIL))     # CONS, valid operands
    corrupt[20] ^= 0x40                                        # one bad checksum byte
    alias = W.encode_request(0x21, a=NIL, b=NIL)               # low 5 bits = 1 (CONS)
    observation = W.encode_request(2, a=207)                   # READ_HEAP 207
    return [bytes(corrupt), alias, observation]


def expected_replies():
    """Every frame sent and the complete reply each must produce."""
    plan = [dict(W.ident_expected(), n="IDENT", kind="probe")]
    for i, row in enumerate(FROZEN):
        plan.append({"status": 0, "done": 1, **row, "n": f"seq {i}", "kind": "command"})
    plan.append({"status": W.STATUS_BAD_SUM, **IDLE_SNAPSHOT,
                 "n": "corrupt CONS frame", "kind": "control"})
    plan.append({"status": W.STATUS_BAD_CMD, **IDLE_SNAPSHOT,
                 "n": "unknown 0x21 frame", "kind": "control"})
    plan.append({"status": 0, **FOLLOW_UP_ROW, "n": "READ_HEAP after controls",
                 "kind": "observation"})
    return plan


def judge(expected, replies):
    """Compare a full transcript with the expectation table.

    Exact cardinality is required in both directions: a missing reply or an extra one
    fails the verdict (an empty transcript must not pass).
    """
    checks = []
    ok_all = True
    if len(replies) != len(expected):
        ok_all = False
        checks.append({"ok": False,
                       "why": f"got {len(replies)} replies for {len(expected)} requests"})
    for want, rep in zip(expected, replies):
        want_fields = {k: v for k, v in want.items() if k not in ("n", "kind")}
        try:
            if len(rep) != W.RPL_LEN:
                raise ValueError(f"reply is {len(rep)} bytes, not {W.RPL_LEN}")
            got = W.parse_reply(rep)
        except ValueError as e:
            checks.append({"name": want.get("n"), "ok": False, "why": f"unreadable: {e}",
                           "raw": bytes(rep).hex()})
            ok_all = False
            continue
        good = all(got.get(k) == v for k, v in want_fields.items())
        checks.append({"name": want.get("n"), "ok": good,
                       "got": {k: got.get(k) for k in want_fields},
                       "want": want_fields})
        ok_all = ok_all and good
    return ok_all, checks


def run_exchanges(exchange, requests):
    """Exchange frames in order; stop the transcript at the first unusable reply."""
    replies = []
    for frame in requests:
        rep = exchange(frame)
        replies.append(rep)
        try:
            if len(rep) != W.RPL_LEN:
                raise ValueError(f"{len(rep)} bytes, not {W.RPL_LEN}")
            W.parse_reply(rep)
        except ValueError:
            break
    return replies


def run_gate(exchange):
    """The full gate over a transport: IDENT preflight, sequence, controls, observation."""
    frames = clean_requests() + control_requests()
    expected = expected_replies()
    checks = []
    # IDENT first, alone: a bad or absent IDENT must not be followed by any command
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
    """Local consistency of a bitstream file and its build manifest, for this gate.

    Not an attestation of the device: the file's sha256, the top name, the exact pin map
    and the single timed 25 MHz clock are checked against the build record. The
    programming run recorded beside the serial verdict is what ties the file to the board.
    """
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
    raw = manifest.read_bytes()
    record = json.loads(raw)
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
    if record.get("top") != EXPECTED_TOP:
        raise SystemExit(f"the manifest names top {record.get('top')!r}, not {EXPECTED_TOP!r}")
    pins = record.get("pins") or {}
    if pins != EXPECTED_PINS:
        raise SystemExit(f"the manifest's pin map {pins} is not the board's {EXPECTED_PINS}")
    clocks = record.get("fmax") or {}
    if len(clocks) != 1:
        raise SystemExit(f"the manifest records {len(clocks)} timed clocks, not one")
    (clk, entry), = clocks.items()
    import synth_board
    if not synth_board.is_board_clock(clk):
        raise SystemExit(f"the manifest times {clk!r}, not the board's clk net")
    achieved = synth_board.achieved_mhz(entry)
    if entry.get("constraint_mhz") != 25.0 or achieved is None or achieved < 25.0:
        raise SystemExit(f"the manifest's timed clock {clk!r} is not clk at 25 MHz met: {entry}")
    try:
        rel = path.resolve().relative_to(ROOT.resolve()).as_posix()
    except ValueError:
        rel = str(path)
    return {"path": rel, "sha256": digest,
            "manifest": key_for_path(manifest),
            "manifest_sha256": hashlib.sha256(raw).hexdigest(),
            "pins": pins, "top": record["top"], "fmax": clocks,
            "utilization": record.get("utilization", {}),
            "raw_bytes": path.read_bytes()}


def key_for_path(path):
    """Repo-relative posix path when inside the repository, else the absolute path."""
    path = pathlib.Path(path).resolve()
    try:
        return path.relative_to(ROOT.resolve()).as_posix()
    except ValueError:
        return str(path)


def program_bitstream(bitstream, board="colorlight", cable_index="1", freq="100000",
                      timeout=300, cwd=None):
    """Program the given file over JTAG; return (record, ok)."""
    path = pathlib.Path(bitstream)
    arg = path
    if cwd is not None and path.is_absolute() and path.is_relative_to(pathlib.Path(cwd)):
        arg = path.relative_to(pathlib.Path(cwd))
    cmd = ["openFPGALoader", "-b", board, "--cable-index", str(cable_index),
           "--freq", str(freq), str(arg)]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, cwd=cwd)
    out = (r.stdout or "") + (r.stderr or "")
    done = re.search(r"^Done\b", out, re.M) is not None
    record = {"cmd": cmd, "returncode": r.returncode, "done": done,
              "tail": "\n".join(out.strip().splitlines()[-3:])}
    return record, r.returncode == 0 and done


def verify_and_program(bitstream_arg, program=program_bitstream, board="colorlight",
                       cable_index="1", freq="100000"):
    """Check the manifest, then program a private copy of the exact hashed bytes.

    The bytes read for the digest are the bytes written to the loader's file, so a
    rebuild between hashing and programming cannot substitute another bitstream. The
    record names the original artifact and its digest beside the loader invocation.
    """
    info = check_bitstream(bitstream_arg)
    raw = info.pop("raw_bytes")
    loader = ROOT / "build" / (".verified-" + pathlib.Path(info["path"]).name)
    loader.parent.mkdir(parents=True, exist_ok=True)
    loader.write_bytes(raw)
    loader_key = key_for_path(loader)
    try:
        record, ok = program(loader, board=board, cable_index=cable_index, freq=freq,
                             cwd=ROOT)
    finally:
        try:
            loader.unlink()
        except OSError:
            pass
    record = dict(record)
    record["artifact"] = info["path"]
    record["artifact_sha256"] = info["sha256"]
    record["loader_file"] = loader_key
    record["loader_file_bytes"] = len(raw)
    return info, record, ok


def run_sequence_sim(requests):
    """Drive M2ByteTop at byte level through a list of frames in one simulation."""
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


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", action="store_true",
                        help="re-derive the frozen expectations, open no port")
    parser.add_argument("--sim", action="store_true",
                        help="run the gate against M2ByteTop (no hardware)")
    parser.add_argument("--port", default="/dev/ttyUSB1")
    parser.add_argument("--bitstream", default=None)
    parser.add_argument("--program", action="store_true",
                        help="program the hashed bitstream with openFPGALoader before "
                             "the serial run (required for a board verdict)")
    parser.add_argument("--board", default="colorlight")
    parser.add_argument("--cable-index", default="1")
    parser.add_argument("--jtag-freq", default="100000")
    parser.add_argument("--timeout", type=float, default=2.0)
    parser.add_argument("--json", default=None, help="write the verdict JSON here")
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
        # board
        if not args.bitstream:
            raise SystemExit("--bitstream is required for a board verdict")
        if not args.program:
            raise SystemExit("--program is required for a board verdict: the verdict "
                             "records the programming run and the serial run together")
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
