"""The wire format between the host and the M2 board: constants and pure functions.

Both ends import this module: the RTL takes the constants and the host takes the
builders and parsers. That is deliberate -- a host that builds a frame wrong and a
board that parses it wrong look identical from the outside, so there is one description
of the frame and the tests assert the two ends agree on it.

Request frame, 21 bytes, host to board:

    off  len  field
    0    1    sync 0xA5
    1    1    command: 0..17 machine codes, 0xFE IDENT
    2    3    a, little-endian 18 bits
    5    3    b, little-endian 18 bits
    8    12   din, little-endian 90 bits
    20   1    sum of bytes 1..19, low 8 bits

Reply frame, 30 bytes, board to host, always the same length:

    off  len  field
    0    1    sync 0x5A
    1    1    status: 0 ok, 1 bad checksum, 2 unknown command
    2    1    err from the machine
    3    1    done from the machine
    4    2    hp, little-endian 13 bits
    6    2    sp, little-endian 10 bits
    8    3    obj, little-endian 18 bits
    11   18   q, little-endian 144 bits
    29   1    sum of bytes 1..28, low 8 bits

A reply with status != 0 carries the machine's current state unchanged: the refused
frame did not execute anything. IDENT (0xFE) is answered without touching the machine
and carries IDENT_MAGIC in obj and IDENT_WORD in q, so a host can tell an answering board
that speaks this protocol implementation from silence; the word names the protocol, not
the bitstream or its sha256.

The slots are the full bytes: `a` is 24 wire bits, `b` 24 and `din` 96, while the machine
uses 18, 18 and 90. The high bits of each slot are ignored padding: the builder refuses a
value that does not fit its field, the parser returns the full slot values, and the RTL
truncates them to the machine's widths.

The channel is a stop-and-wait bench protocol: the host sends one frame and reads the
30-byte reply before sending the next; the board does not queue requests received while
it is executing or replying, and a partial frame leaves it waiting for the rest of the
21 bytes (the sync byte is only recognised where a request starts).
"""

REQ_SYNC = 0xA5
RPL_SYNC = 0x5A
CMD_IDENT = 0xFE
CMD_LAST = 17                     # highest machine code on the M2 five-bit port

STATUS_OK = 0
STATUS_BAD_SUM = 1
STATUS_BAD_CMD = 2

A_BITS = 18
B_BITS = 18
DIN_BITS = 90
Q_BITS = 144
HP_BITS = 13
SP_BITS = 10
OBJ_BITS = 18
ERR_BITS = 3

REQ_LEN = 21
RPL_LEN = 30
#: bytes covered by each checksum: sync is excluded, the checksum byte is excluded
REQ_SUM_SPAN = (1, 20)
RPL_SUM_SPAN = (1, 29)

IDENT_MAGIC = 0x1A2               # in obj, bits 8:0 of the 18-bit field
IDENT_WORD = int.from_bytes(b"LISP15-M2-BOARD!", "little")


def checksum(data):
    """Sum of ``data``, low 8 bits."""
    return sum(data) & 0xFF


def encode_request(cmd, a=0, b=0, din=0):
    """A 21-byte request frame. Fields wider than their slot are refused, not masked."""
    if not 0 <= cmd <= 0xFF:
        raise ValueError(f"command {cmd} does not fit in a byte")
    if not 0 <= a < (1 << A_BITS):
        raise ValueError(f"a={a} does not fit in {A_BITS} bits")
    if not 0 <= b < (1 << B_BITS):
        raise ValueError(f"b={b} does not fit in {B_BITS} bits")
    if not 0 <= din < (1 << DIN_BITS):
        raise ValueError(f"din={din} does not fit in {DIN_BITS} bits")
    body = bytes([
        cmd,
        a & 0xFF, (a >> 8) & 0xFF, (a >> 16) & 0xFF,
        b & 0xFF, (b >> 8) & 0xFF, (b >> 16) & 0xFF,
        *[(din >> (8 * i)) & 0xFF for i in range(12)],
    ])
    frame = bytes([REQ_SYNC]) + body + bytes([checksum(body)])
    assert len(frame) == REQ_LEN
    return frame


def encode_ident():
    return encode_request(CMD_IDENT)


def encode_reply(status, err=0, done=0, hp=0, sp=0, obj=0, q=0):
    """A 30-byte reply frame, for tests and for the model side."""
    body = bytes([
        status & 0xFF, err & 0xFF, done & 0xFF,
        hp & 0xFF, (hp >> 8) & 0xFF,
        sp & 0xFF, (sp >> 8) & 0xFF,
        obj & 0xFF, (obj >> 8) & 0xFF, (obj >> 16) & 0xFF,
        *[(q >> (8 * i)) & 0xFF for i in range(18)],
    ])
    frame = bytes([RPL_SYNC]) + body + bytes([checksum(body)])
    assert len(frame) == RPL_LEN
    return frame


def parse_request(frame):
    """Validate a 21-byte request; returns dict(cmd, a, b, din) or raises ValueError."""
    frame = bytes(frame)
    if len(frame) != REQ_LEN:
        raise ValueError(f"request is {len(frame)} bytes, not {REQ_LEN}")
    if frame[0] != REQ_SYNC:
        raise ValueError(f"request sync is 0x{frame[0]:02x}, not 0x{REQ_SYNC:02x}")
    body = frame[1:20]
    if checksum(body) != frame[20]:
        raise ValueError("request checksum does not match")
    return {
        "cmd": frame[1],
        "a": int.from_bytes(frame[2:5], "little"),
        "b": int.from_bytes(frame[5:8], "little"),
        "din": int.from_bytes(frame[8:20], "little"),
    }


def parse_reply(frame):
    """Validate a 30-byte reply; returns a dict or raises ValueError."""
    frame = bytes(frame)
    if len(frame) != RPL_LEN:
        raise ValueError(f"reply is {len(frame)} bytes, not {RPL_LEN}")
    if frame[0] != RPL_SYNC:
        raise ValueError(f"reply sync is 0x{frame[0]:02x}, not 0x{RPL_SYNC:02x}")
    body = frame[1:29]
    if checksum(body) != frame[29]:
        raise ValueError("reply checksum does not match")
    return {
        "status": frame[1],
        "err": frame[2],
        "done": frame[3],
        "hp": int.from_bytes(frame[4:6], "little"),
        "sp": int.from_bytes(frame[6:8], "little"),
        "obj": int.from_bytes(frame[8:11], "little"),
        "q": int.from_bytes(frame[11:29], "little"),
    }


def ident_expected():
    """The reply fields an IDENT frame must produce, as the board computes them."""
    return {"status": STATUS_OK, "err": 0, "done": 1, "hp": 0, "sp": 0,
            "obj": IDENT_MAGIC, "q": IDENT_WORD}
