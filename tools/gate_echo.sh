#!/bin/sh
# Independent Verilog simulation of the echo probe (build/m2_echo.v from EchoTop's
# UARTs): the bench drives uart_rx one bit per 217 cycles and decodes uart_tx from its
# start edge, so neither side of the test reuses the DUT's UART code.
#
# Exit status is the testbench's own: no pipeline masks it. The success marker must be
# the exact line and there must be five "ok:" lines. `--selftest` also builds two
# mutants of the emitted Verilog (a receiver tied idle, an inverted transmit bit),
# requires each substitution to change the source, requires each mutant to compile, and
# requires the simulator to exit nonzero with the expected FAIL diagnostic.
set -e
cd "$(dirname "$0")/.."
mkdir -p build
PYTHONPATH=src .venv/bin/python - <<'EOF'
from amaranth.back import verilog
from lisp15.board import EchoTop
top = EchoTop()
open("build/m2_echo.v", "w").write(verilog.convert(top, name="top", ports=top.ports))
EOF

compile_case() {
    # $1 = verilog file, $2 = Mdir name; returns verilator's status
    rm -rf "build/$2"
    verilator --binary --timing -Wno-fatal -Wno-lint --top tb \
        --Mdir "build/$2" -o tb_echo tools/tb_echo.v "$1" >/dev/null 2>&1
}

check_out() {
    # $1 = captured output file; returns 0 only on exact success shape
    grep -qx 'GATE ECHO OK' "$1"
    [ "$(grep -c '^ok: ' "$1")" -eq 5 ]
}

# --- the real gate ---------------------------------------------------------
if ! compile_case build/m2_echo.v vsim_echo; then
    echo "GATE ECHO FAILED (compile)"
    exit 1
fi
set +e
"build/vsim_echo/tb_echo" > build/vsim_echo.out 2>&1
status=$?
set -e
grep -E '^(ok:|FAIL|GATE)' build/vsim_echo.out || true
if [ "$status" -ne 0 ] || ! check_out build/vsim_echo.out; then
    echo "GATE ECHO FAILED"
    exit 1
fi

# --- mutants: each must compile and then fail with its own diagnostic ------
if [ "$1" = "--selftest" ]; then
    sed "s/\.rx(uart_rx)/.rx(1'b1)/" build/m2_echo.v > build/m2_echo_noreply.v
    if cmp -s build/m2_echo.v build/m2_echo_noreply.v; then
        echo "SELFTEST FAILED: the no-reply substitution changed nothing"
        exit 1
    fi
    sed 's/tx = shift\[0\];/tx = ~shift[0];/' build/m2_echo.v > build/m2_echo_wrong.v
    if cmp -s build/m2_echo.v build/m2_echo_wrong.v; then
        echo "SELFTEST FAILED: the wrong-byte substitution changed nothing"
        exit 1
    fi
    for case in "noreply:FAIL: no reply start bit" "wrong:FAIL: sent "; do
        name=${case%%:*}
        want=${case#*:}
        if ! compile_case "build/m2_echo_${name}.v" "vsim_${name}"; then
            echo "SELFTEST FAILED: the ${name} mutant did not compile"
            exit 1
        fi
        set +e
        "build/vsim_${name}/tb_echo" > "build/vsim_${name}.out" 2>&1
        status=$?
        set -e
        if [ "$status" -eq 0 ]; then
            echo "SELFTEST FAILED: the ${name} mutant exited 0"
            exit 1
        fi
        if ! grep -q "$want" "build/vsim_${name}.out"; then
            echo "SELFTEST FAILED: the ${name} mutant failed without its diagnostic"
            cat "build/vsim_${name}.out"
            exit 1
        fi
    done
    echo "GATE ECHO SELFTEST OK"
fi
