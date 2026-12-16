# M3 fixtures — symbols and properties

Status: implemented in simulation. Machine-readable twin:
`docs/m3/m3-fixtures.json`; validator `tools/m3_fixtures.py --check`.
This is a representative table: `--check` validates **selected**
transcribed literals and boundary/refusal fields against the M0-R2 layout and the
decoded boot image, and checks this Markdown matches the JSON. The
behavioral tests carry their own transcribed literals and do not execute
this JSON.

| fixture | title | representative expectations |
|---|---|---|
| M3SIM-01 | Name input packet | name=zero length, length=0, expect_err=4 |
| M3SIM-02 | Boot hits and NIL identity | name=NIL, q=0x20000 |
| M3SIM-03 | Intern on miss | name=A, q=0x2001A, hp=210, s=27, rows=[207, 208, 209], row_values=['0x800000041', '0x403460002', '0x8000100cf'], record_index=26, record=0x201a01a, name_entry=0x100000000000000000000000000000041 |
| M3SIM-04 | Dynamic dereference | before=DEREF 0x2001A, expect_err=4 |
| M3SIM-05 | Generic property lookup | a=NIL, b=PNAME, q=0x50000 |
| M3SIM-06 | APVAL read | a=NIL, q=0x60000 |
| M3SIM-07 | Update guards | cmd=APVAL_SET, a=NIL, expect_err=7 |
| M3SIM-08 | Insert | a=NIL, b=CAR, value=7, q=7, hp=209, writes=[['heap', 207, '0x403420008'], ['heap', 208, '0x4000c0007'], ['syms', 0, '0x2019e00']] |
| M3SIM-09 | Replace | a=CAR, b=SUBR, value=9, q=9, hp=207, writes=[['heap', 58, '0x800000009']] |
| M3SIM-10 | Mutable APVAL and function independence | cmd=APVAL_SET, a=CAR, value=3, q=3, hp=209, writes=[['heap', 207, '0x403420007'], ['heap', 208, '0x400dc0003'], ['syms', 8, '0x2019e08']] |
| M3SIM-11 | Publication trace and earliest reissue | name=INTERN A trace, writes=[['heap', 207, '0x800000041'], ['heap', 208, '0x403460002'], ['heap', 209, '0x8000100cf'], ['names', 26, '0x100000000000000000000000000000041'], ['syms', 26, '0x201a01a']], pre_done={'hp': 207, 's': 26}, done_cycle={'hp': 210, 's': 27, 'q': '0x2001A'} |

## M3SIM-01 — Name input packet

- `cases`: `[{"name": "zero length", "length": 0, "expect_err": 4}, {"name": "length 17", "length": 17, "expect_err": 4}, {"name": "reserved bits nonzero", "reserved": 1, "expect_err": 4}, {"name": "slot past length nonzero", "slot3": 88, "expect_err": 4}]`
- `expect`: `{"q_preserved": true, "writes": 0}`

## M3SIM-02 — Boot hits and NIL identity

- `cases`: `[{"name": "NIL", "q": "0x20000"}, {"name": "NUMBERP", "q": "0x20019"}, {"name": "CDR NIL", "q": "0x10003"}, {"name": "ATOM NIL", "q": "0x20001"}, {"name": "NULL NIL", "q": "0x20001"}]`
- `expect`: `{"hp": 207, "s": 26, "writes": 0}`

## M3SIM-03 — Intern on miss

- `cases`: `[{"name": "A", "q": "0x2001A", "hp": 210, "s": 27, "rows": [207, 208, 209], "row_values": ["0x800000041", "0x403460002", "0x8000100cf"], "record_index": 26, "record": "0x201a01a", "name_entry": "0x100000000000000000000000000000041"}, {"name": "AB", "q": "0x2001B"}, {"name": "AC", "q": "0x2001C"}, {"name": "ABCDEFGHIJKLMNOP", "q": "0x2001A", "hp": 225, "name_entry": "0x10504f4e4d4c4b4a494847464544434241"}]`
- `boundaries`: `[{"hp": 4094, "name": "A", "expect_err": 1}, {"hp": 4093, "name": "A", "expect_err": 0, "hp_after": 4096}, {"hp": 4096, "name": "NIL", "expect_err": 0}, {"hp": 4094, "s": 512, "name": "A", "expect_err": 6}, {"s": 512, "name": "A", "expect_err": 6}]`
- `full_fill`: `{"count": 486, "first_q": "0x2001A", "last_q": "0x201FF", "hp": 3123, "s": 512, "last_name_entry": "0x400000000000000000000000035383441"}`

## M3SIM-04 — Dynamic dereference

- `cases`: `[{"before": "DEREF 0x2001A", "expect_err": 4}, {"after": "intern A; DEREF 0x2001A", "q": "0x201a01a"}, {"after": "intern A; CDR 0x2001A", "q": "0x100d0"}, {"after": "intern A; DEREF 0x2001B", "expect_err": 4}, {"after": "intern A; DEREF 0x28000", "expect_err": 4}]`

## M3SIM-05 — Generic property lookup

- `cases`: `[{"a": "NIL", "b": "PNAME", "q": "0x50000"}, {"a": "NIL", "b": "APVAL", "q": "0x60000"}, {"a": "NIL", "b": "CAR", "q": "0x20000"}, {"a": "T", "b": "PNAME", "q": "0x50007"}, {"a": "CAR", "b": "PNAME", "q": "0x50034"}, {"a": "CAR", "b": "SUBR", "q": "0x40000"}, {"a": "CAR", "b": "CAR", "q": "0x20000"}]`
- `refusals`: `["cons subject", "cons indicator", "dead indicator", "dead subject", "FUNCTION subject"]`

## M3SIM-06 — APVAL read

- `cases`: `[{"a": "NIL", "q": "0x60000"}, {"a": "T", "q": "0x60001"}, {"a": "LAMBDA", "q": "0x20000"}]`
- `ignores_b`: `true`

## M3SIM-07 — Update guards

- `cases`: `[{"cmd": "APVAL_SET", "a": "NIL", "expect_err": 7}, {"cmd": "APVAL_SET", "a": "T", "expect_err": 7}, {"cmd": "PROPERTY_PUT", "a": "NIL", "b": "APVAL", "expect_err": 7}, {"cmd": "PROPERTY_PUT", "a": "NIL", "b": "PNAME", "expect_err": 7}, {"cmd": "PROPERTY_PUT", "a": "CAR", "b": "PNAME", "expect_err": 7}]`
- `priority`: `"malformed err 4 before read-only err 7; no writes"`

## M3SIM-08 — Insert

- `cases`: `[{"a": "NIL", "b": "CAR", "value": 7, "q": 7, "hp": 209, "writes": [["heap", 207, "0x403420008"], ["heap", 208, "0x4000c0007"], ["syms", 0, "0x2019e00"]]}, {"hp": 4095, "a": "NIL", "b": "CAR", "value": 7, "expect_err": 1}, {"hp": 4094, "a": "NIL", "b": "CAR", "value": 7, "expect_err": 0, "hp_after": 4096}]`

## M3SIM-09 — Replace

- `cases`: `[{"a": "CAR", "b": "SUBR", "value": 9, "q": 9, "hp": 207, "writes": [["heap", 58, "0x800000009"]]}, {"a": "NIL", "b": "CAR", "value": 9, "writes": [["heap", 208, "0x4000c0009"]]}, {"hp": 4096, "a": "CAR", "b": "SUBR", "value": 9, "expect_err": 0}]`

## M3SIM-10 — Mutable APVAL and function independence

- `cases`: `[{"cmd": "APVAL_SET", "a": "CAR", "value": 3, "q": 3, "hp": 209, "writes": [["heap", 207, "0x403420007"], ["heap", 208, "0x400dc0003"], ["syms", 8, "0x2019e08"]]}, {"cmd": "APVAL_SET", "a": "CAR", "value": "NIL", "writes": [["heap", 208, "0x400de0000"]]}, {"coexist": ["EXPR", "FEXPR", "SUBR", "FSUBR", "APVAL"], "symbol": "LAMBDA", "hp": 218, "q_values": ["0x500CF", "0x40001", "0x60001", "0x70041", "0x40005"]}]`

## M3SIM-11 — Publication trace and earliest reissue

- `cases`: `[{"name": "INTERN A trace", "writes": [["heap", 207, "0x800000041"], ["heap", 208, "0x403460002"], ["heap", 209, "0x8000100cf"], ["names", 26, "0x100000000000000000000000000000041"], ["syms", 26, "0x201a01a"]], "pre_done": {"hp": 207, "s": 26}, "done_cycle": {"hp": 210, "s": 27, "q": "0x2001A"}}, {"name": "earliest reissue", "first": "NIL", "second": "NUMBERP", "done_seen": [1], "q_after": ["0x20000", "0x20019"]}]`

