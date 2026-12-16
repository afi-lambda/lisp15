"""Synthesis, place and route, and bitstream for the M2 board top.

    python3 tools/synth_board.py --top board      # build/m2_board.bit + manifest
    python3 tools/synth_board.py --top echo       # build/m2_echo.bit  (the wire probe)

Flow: Amaranth elaborates ``M2Board`` or ``EchoTop`` to Verilog, yosys ``synth_ecp5``
maps it, nextpnr-ecp5 places and routes it for LFE5U-25F (CABGA256, speed 6) against
``tools/colorlight_5a_75b.lpf`` and ``ecppack`` packs the bitstream.

The build is staged and published as one record:

- inputs are resolved and checked before anything runs: the pin constraint file must
  place every port of the top with a LOCATE line, and nextpnr is never given
  ``--lpf-allow-unconstrained`` (an unplaced pin is a build failure, not a warning);
- every output is built in a staging directory; the previous manifest is removed when
  the build starts, so a failed rebuild cannot leave the previous bitstream and manifest
  presented as the result of this invocation;
- the routed report must time exactly one clock, the board's ``clk`` net, against the
  25 MHz constraint and meet it;
- on success the files move into the build directory and the manifest, written last and
  by rename, records the top, the pin map, the seed, the tool versions, fmax, utilization
  and the sha256 of every source and artifact.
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


def run(cmd, log_path, cwd=None):
    with open(log_path, "w") as handle:
        proc = subprocess.run([str(c) for c in cmd], stdout=handle,
                              stderr=subprocess.STDOUT, text=True, cwd=cwd)
    text = pathlib.Path(log_path).read_text()
    if proc.returncode != 0:
        print(text[-4000:])
        raise SystemExit(f"command failed ({proc.returncode}): {' '.join(map(str, cmd))}")
    return text


def tool_version(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    lines = (r.stdout or r.stderr).strip().splitlines()
    if r.returncode != 0 or not lines:
        raise SystemExit(f"{' '.join(cmd)} gave no version")
    return lines[0].strip()


def lpf_places(lpf_text, port_names):
    """Return the placed components named in an lpf, refusing a missing port."""
    placed = set(re.findall(r'^\s*LOCATE\s+COMP\s+"([^"]+)"\s+SITE\s+"([^"]+)"\s*;',
                            lpf_text, re.M))
    if not placed:
        raise SystemExit("the constraint file places no pins (no LOCATE COMP lines)")
    names = {name for name, _ in placed}
    missing = sorted(set(port_names) - names)
    if missing:
        raise SystemExit(f"the constraint file does not place port(s): {', '.join(missing)}")
    return {name: site for name, site in placed}


def resolve_lpf(lpf):
    path = pathlib.Path(lpf)
    if not path.is_absolute():
        path = ROOT / path
    path = path.resolve()
    if not path.exists():
        raise SystemExit(f"the constraint file {path} does not exist")
    return path


def parse_report(text):
    """Utilisation and fmax from nextpnr's report.json."""
    report = {}
    data = json.loads(text)
    util = data.get("utilization") or {}
    report["utilization"] = {k: v for k, v in util.items()
                             if isinstance(v, dict) and v.get("used")}
    fmax = {}
    for key, entry in (data.get("fmax") or {}).items():
        if isinstance(entry, dict) and "achieved" in entry:
            fmax[key] = {"achieved_mhz": entry["achieved"],
                         "constraint_mhz": entry.get("constraint")}
    if not fmax:
        raise SystemExit("nextpnr reported no clock domain: nothing was timed")
    report["fmax"] = fmax
    return report


#: the routed names nextpnr-ecp5 reports for the board's clock net (the global buffer
#: output; `clk` is the net before the buffer when no global is inserted)
SUPPORTED_CLK_NETS = ("$glbnet$clk$TRELLIS_IO_IN", "clk")


def is_board_clock(name):
    """True only for a supported routed name of the board's clk net (exact names)."""
    return name in SUPPORTED_CLK_NETS


def achieved_mhz(entry):
    """The achieved frequency as a finite positive number, or None."""
    import math
    try:
        value = float(entry.get("achieved_mhz"))
    except (TypeError, ValueError):
        return None
    if not math.isfinite(value) or value <= 0:
        return None
    return value


def check_timing(report):
    """Exactly one clock, the board's clk net, constrained at FREQ_MHZ and met."""
    clocks = report["fmax"]
    if len(clocks) != 1:
        raise SystemExit(f"nextpnr timed {len(clocks)} clocks ({sorted(clocks)}): expected one")
    (name, entry), = clocks.items()
    if not is_board_clock(name):
        raise SystemExit(f"nextpnr timed {name!r}, not the board's clk net")
    if entry.get("constraint_mhz") != FREQ_MHZ:
        raise SystemExit(f"the timed clock was constrained at {entry.get('constraint_mhz')} "
                         f"MHz, not {FREQ_MHZ}")
    achieved = achieved_mhz(entry)
    if achieved is None:
        raise SystemExit(f"the timed clock's achieved frequency is not a finite number: "
                         f"{entry.get('achieved_mhz')!r}")
    if achieved < FREQ_MHZ:
        raise SystemExit(f"fmax {achieved} MHz does not meet {FREQ_MHZ} MHz")
    return name, entry


def key_for(path, root=None):
    path = pathlib.Path(path).resolve()
    root = pathlib.Path(root or ROOT).resolve()
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return str(path)


def build(spec, name, lpf_arg, seed, build_dir=None):
    """Build and publish one bitstream; return the manifest record.

    The manifest is removed before anything else happens and published only after every
    artifact exists, so a failed rebuild leaves no record to accept.
    """
    build_dir = pathlib.Path(build_dir or (ROOT / "build")).resolve()
    build_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = build_dir / f"{name}.inputs.json"
    if manifest_path.exists():
        manifest_path.unlink()          # invalidate the previous acceptance record first
    lpf_path = resolve_lpf(lpf_arg)
    lpf_text = lpf_path.read_text()
    top, ports = load_top(spec)
    placed = lpf_places(lpf_text, [p.name for p in ports])

    stage = build_dir / f".stage-{name}-{os.getpid()}"
    if stage.exists():
        shutil.rmtree(stage)
    stage.mkdir(parents=True)
    try:
        vpath = stage / f"{name}.v"
        vpath.write_text(verilog.convert(top, name="top", ports=ports))

        jpath = stage / f"{name}.json"
        ylog = stage / f"{name}.yosys.log"
        script = f"read_verilog {name}.v; synth_ecp5 -top top -json {name}.json"
        yosys_version = tool_version(["yosys", "-V"])
        run(["yosys", "-q", "-p", script], ylog, cwd=stage)

        cfg = stage / f"{name}.config"
        rpt = stage / f"{name}.report.json"
        pnr_log = stage / f"{name}.nextpnr.log"
        nextpnr_version = tool_version(["nextpnr-ecp5", "--version"])
        run([
            "nextpnr-ecp5", "--json", jpath.name, "--lpf", lpf_path,
            DEVICE, "--package", PACKAGE, "--speed", SPEED,
            "--freq", str(FREQ_MHZ), "--seed", str(seed),
            "--placer", "heap", "--router", "router2",
            "--report", rpt.name, "--textcfg", cfg.name,
        ], pnr_log, cwd=stage)
        report = parse_report(rpt.read_text())
        clk_name, clk_entry = check_timing(report)

        ecppack_version = tool_version(["ecppack", "--version"])
        ecplog = stage / f"{name}.ecppack.log"
        bit = stage / f"{name}.bit"
        run(["ecppack", "--bootaddr", "0", cfg.name, bit.name], ecplog, cwd=stage)

        # publish: move every artifact into the build directory, then write the manifest
        # last and by rename, so it exists only beside a complete set it describes
        published = []
        for f in (vpath, jpath, ylog, cfg, rpt, pnr_log, ecplog, bit):
            dest = build_dir / f.name
            os.replace(f, dest)
            published.append(dest)
        sources = sorted((ROOT / "src" / "lisp15").glob("*.py"))
        inputs = sources + [ROOT / "tools" / "synth_board.py", lpf_path]
        digests = {key_for(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}
        for dest in published:
            digests[dest.name] = hashlib.sha256(dest.read_bytes()).hexdigest()
        record = {
            "top": spec,
            "pins": placed,
            "freq_mhz": FREQ_MHZ,
            "seed": str(seed),
            "clock": clk_name,
            "tool": {"yosys": yosys_version, "nextpnr": nextpnr_version,
                     "ecppack": ecppack_version, "script": script,
                     "nextpnr_args": ["--speed", SPEED, "--package", PACKAGE,
                                      "--freq", str(FREQ_MHZ), "--seed", str(seed),
                                      "--placer", "heap", "--router", "router2"]},
            "utilization": report["utilization"],
            "fmax": report["fmax"],
            "protocol": {"req_len": W.REQ_LEN, "rpl_len": W.RPL_LEN,
                         "req_sync": W.REQ_SYNC, "rpl_sync": W.RPL_SYNC},
            "lpf": key_for(lpf_path),
            "files": digests,
        }
        tmp_manifest = stage / ".manifest.partial"
        tmp_manifest.write_text(json.dumps(record, indent=2) + "\n")
        os.replace(tmp_manifest, manifest_path)
        return record
    finally:
        shutil.rmtree(stage, ignore_errors=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--top", choices=sorted(TOPS), default="board")
    parser.add_argument("--lpf", default=str(ROOT / "tools" / "colorlight_5a_75b.lpf"))
    parser.add_argument("--seed", default="1")
    args = parser.parse_args(argv)
    spec, name = TOPS[args.top]
    record = build(spec, name, args.lpf, args.seed)
    print("pins: " + ", ".join(f"{k}={v}" for k, v in sorted(record["pins"].items())))
    for key in ("DP16KD", "PDPW16KD", "TRELLIS_COMB", "TRELLIS_FF", "MULT18X18D"):
        entry = record["utilization"].get(key)
        if entry:
            print(f"{key:12s} {entry.get('used')}/{entry.get('available')}")
    for clk, entry in record["fmax"].items():
        print(f"fmax {clk}: {entry['achieved_mhz']} MHz (constraint {entry['constraint_mhz']} MHz)")
    bit = ROOT / "build" / f"{name}.bit"
    if not bit.exists():
        bit = pathlib.Path("build") / f"{name}.bit"
    print(f"bitstream {bit} ({bit.stat().st_size} bytes)")
    print(f"manifest {bit.with_suffix('.inputs.json')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
