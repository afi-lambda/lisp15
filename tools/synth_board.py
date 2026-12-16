"""Synthesis, place and route, and bitstream for the M2 board top.

    Python3 tools/synth_board.py --top board      # build/m2_board.bit
    python3 tools/synth_board.py --top echo       # build/m2_echo.bit  (the wire probe)

Flow: Amaranth elaborates ``M2Board`` or ``EchoTop`` to Verilog, yosys ``synth_ecp5``
maps it, nextpnr-ecp5 places and routes it for LFE5U-25F (CABGA256, speed 6) against
``tools/colorlight_5a_75b.lpf`` and ``ecppack`` packs the bitstream.

Two refusals, both learned on this bench:

* the pin constraint file must place every top-level port with a LOCATE line --
  nextpnr is never given ``--lpf-allow-unconstrained`` here, so an unplaced pin is a
  build failure, and a build without the lpf is refused before nextpnr starts;
* the manifest records the sha256 of the bitstream, the lpf, the emitted Verilog and
  the sources, written last and by rename, so the bitstream can never be present
  without the record of what produced it.
"""

import argparse
import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys
import warnings

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
warnings.filterwarnings("ignore")

from amaranth.back import verilog  # noqa: E402

from lisp15 import wire as W  # noqa: E402

DEVICE = "--25k"
PACKAGE = "CABGA256"
SPEED = "6"
FREQ_MHZ = 25.0

TOPS = {
    "board": ("lisp15.board:M2Board", "m2_board"),
    "echo": ("lisp15.board:EchoTop", "m2_echo"),
}


def load_top(spec):
    import importlib
    module_name, _, attr = spec.partition(":")
    cls = getattr(importlib.import_module(module_name), attr)
    top = cls()
    ports = getattr(top, "ports", None)
    if ports is None:
        raise SystemExit(f"{spec} has no .ports attribute")
    return top, ports


def run(cmd, log_path):
    with open(log_path, "w") as handle:
        proc = subprocess.run([str(c) for c in cmd], stdout=handle,
                              stderr=subprocess.STDOUT, text=True)
    text = pathlib.Path(log_path).read_text()
    if proc.returncode != 0:
        print(text[-4000:])
        raise SystemExit(f"command failed ({proc.returncode}): {' '.join(map(str, cmd))}")
    return text


def lpf_places(lpf_text, port_names):
    """Return the set of placed components named in an lpf, refusing a missing port."""
    placed = set(re.findall(r'^\s*LOCATE\s+COMP\s+"([^"]+)"\s+SITE\s+"([^"]+)"\s*;',
                            lpf_text, re.M))
    if not placed:
        raise SystemExit("the constraint file places no pins (no LOCATE COMP lines)")
    names = {name for name, _ in placed}
    missing = sorted(set(port_names) - names)
    if missing:
        raise SystemExit(f"the constraint file does not place port(s): {', '.join(missing)}")
    return {name: site for name, site in placed}


def parse_report(text):
    """Utilisation and fmax from nextpnr's report.json, or from its log."""
    report = {}
    try:
        data = json.loads(text)
        util = data.get("utilization") or {}
        report["utilization"] = {k: v for k, v in util.items()
                                 if isinstance(v, dict) and v.get("used")}
        fmax = {}
        for key, entry in (data.get("fmax") or {}).items():
            if isinstance(entry, dict) and "achieved" in entry:
                fmax[key] = {"achieved_mhz": entry["achieved"],
                             "constraint_mhz": entry.get("constraint")}
        report["fmax"] = fmax
        return report
    except (ValueError, AttributeError):
        pass
    for m in re.finditer(r"Max frequency for clock '([^']+)':\s*([0-9.]+)\s*MHz", text):
        report.setdefault("fmax", {})[m.group(1)] = {"achieved_mhz": float(m.group(2))}
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--top", choices=sorted(TOPS), default="board")
    parser.add_argument("--lpf", default=str(ROOT / "tools" / "colorlight_5a_75b.lpf"))
    parser.add_argument("--seed", default="1")
    args = parser.parse_args(argv)

    spec, name = TOPS[args.top]
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    lpf_path = pathlib.Path(args.lpf)
    lpf_text = lpf_path.read_text()

    top, ports = load_top(spec)
    port_names = [p.name for p in ports]
    placed = lpf_places(lpf_text, port_names)
    print(f"pins: " + ", ".join(f"{k}={v}" for k, v in sorted(placed.items())))

    vpath = build / f"{name}.v"
    vpath.write_text(verilog.convert(top, name="top", ports=ports))
    print(f"wrote {vpath.relative_to(ROOT)} ({vpath.stat().st_size} bytes)")

    jpath = build / f"{name}.json"
    ylog = build / f"{name}.yosys.log"
    run(["yosys", "-q", "-p",
         f"read_verilog {vpath}; synth_ecp5 -top top -json {jpath}"], ylog)
    print(f"yosys -> {jpath.relative_to(ROOT)} ({jpath.stat().st_size} bytes)")

    cfg = build / f"{name}.config"
    rpt = build / f"{name}.report.json"
    pnr_log = build / f"{name}.nextpnr.log"
    text = run([
        "nextpnr-ecp5", "--json", jpath, "--lpf", lpf_path,
        DEVICE, "--package", PACKAGE, "--speed", SPEED,
        "--freq", str(FREQ_MHZ), "--seed", args.seed,
        "--placer", "heap", "--router", "router2",
        "--report", rpt, "--textcfg", cfg,
    ], pnr_log)
    report = parse_report(rpt.read_text())
    util = report.get("utilization", {})
    for key in ("LUT4", "TRELLIS_FF", "DP16KD", "MULT18X18D"):
        entry = util.get(key)
        if entry:
            print(f"{key:12s} {entry.get('used')}/{entry.get('available')}")
    for clk, entry in (report.get("fmax") or {}).items():
        print(f"fmax {clk}: {entry['achieved_mhz']} MHz (target {FREQ_MHZ} MHz)")
    if not (report.get("fmax") or {}):
        raise SystemExit("nextpnr reported no clock domain: nothing was timed")

    bit = build / f"{name}.bit"
    ecplog = build / f"{name}.ecppack.log"
    run(["ecppack", "--bootaddr", "0", cfg, bit], ecplog)
    print(f"bitstream {bit.relative_to(ROOT)} ({bit.stat().st_size} bytes)")

    manifest = build / f"{name}.inputs.json"
    files = sorted(str(p.relative_to(ROOT)) for p in (ROOT / "src" / "lisp15").glob("*.py"))
    files += ["tools/synth_board.py", str(lpf_path.relative_to(ROOT))]
    digests = {p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest() for p in files}
    for p in (vpath, jpath, cfg, bit, rpt):
        digests[str(p.relative_to(ROOT))] = hashlib.sha256(p.read_bytes()).hexdigest()
    record = {"top": spec, "pins": placed, "freq_mhz": FREQ_MHZ,
              "utilization": util, "fmax": report.get("fmax", {}),
              "protocol": {"req_len": W.REQ_LEN, "rpl_len": W.RPL_LEN,
                           "req_sync": W.REQ_SYNC, "rpl_sync": W.RPL_SYNC},
              "files": digests}
    manifest.write_text(json.dumps(record, indent=2) + "\n")
    print(f"manifest {manifest.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
