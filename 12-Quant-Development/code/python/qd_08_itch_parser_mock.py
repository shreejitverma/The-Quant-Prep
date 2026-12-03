"""Feed-handler arithmetic and a mock binary parser: every Python-checked number in note 08.

Backs `12-Quant-Development/08-Market-Data-Feed-Handlers-and-Protocols.md`.
The ITCH 5.0 and MoldUDP64 handler itself is C++ (`code/cpp/itch50_feed_handler.hpp`); this script
re-derives the note's worked numbers by routes that share no code with it:
- the Add Order bytes of worked example 1 are packed here with `struct` from the spec offsets and
  compared with the hex string the C++ demo prints;
- the ITCH payload of worked example 2 is summed from spec lengths that are themselves rebuilt from
  the field widths of each message;
- timestamp width, Price(4) range, packing efficiency and the 10 GbE packet rate use exact integer
  and `fractions.Fraction` arithmetic;
- the count of cent prices that `int(price * 10000)` mis-scales is recomputed with exact rational
  arithmetic and correctly rounded conversions (`float(Fraction)`), not with float multiplication.
The mock message format at the bottom is deliberately simplified and is not real ITCH.
Every quoted number is printed as ``label = value`` and asserted.
Run it with `python 12-Quant-Development/code/python/qd_08_itch_parser_mock.py`.
"""

from __future__ import annotations

import io
import struct
from fractions import Fraction

# Field widths after the 11-byte common header (type 1, stock locate 2, tracking number 2, timestamp 6),
# read from the message formats of the TotalView-ITCH 5.0 specification.
COMMON_HEADER = 1 + 2 + 2 + 6
FIELD_WIDTHS = {
    "S": (1,),
    "R": (8, 1, 1, 4, 1, 1, 2, 1, 1, 1, 1, 1, 4, 1),
    "H": (8, 1, 1, 4),
    "Y": (8, 1),
    "L": (4, 8, 1, 1, 1),
    "V": (8, 8, 8),
    "W": (1,),
    "K": (8, 4, 1, 4),
    "J": (8, 4, 4, 4, 4),
    "h": (8, 1, 1),
    "A": (8, 1, 4, 8, 4),
    "F": (8, 1, 4, 8, 4, 4),
    "E": (8, 4, 8),
    "C": (8, 4, 8, 1, 4),
    "X": (8, 4),
    "D": (8,),
    "U": (8, 8, 4, 4),
    "P": (8, 1, 4, 8, 4, 8),
    "Q": (8, 8, 4, 8, 1),
    "B": (8,),
    "I": (8, 8, 1, 8, 4, 4, 4, 1, 1),
    "N": (8, 1),
    "O": (8, 1, 4, 4, 4, 8, 4, 4),
}
# Lengths as quoted in the note's tables.
QUOTED_LENGTHS = {
    "S": 12, "R": 39, "H": 25, "Y": 20, "L": 26, "V": 35, "W": 12, "K": 28, "J": 35, "h": 21, "A": 36, "F": 40,
    "E": 31, "C": 36, "X": 23, "D": 19, "U": 35, "P": 44, "Q": 40, "B": 19, "I": 50, "N": 20, "O": 48,
}  # fmt: skip


def exact(label: str, value, expected) -> None:
    assert value == expected, f"{label}: computed {value}, quoted {expected}"
    print(f"    {label} = {value}")


def spec_numbers() -> None:
    print("ITCH 5.0 message lengths from field widths")
    lengths = {t: COMMON_HEADER + sum(w) for t, w in FIELD_WIDTHS.items()}
    exact("message types", len(lengths), 23)
    for t, quoted in QUOTED_LENGTHS.items():
        exact(f"length of {t}", lengths[t], quoted)
    exact("longest message", max(lengths, key=lengths.get), "I")

    print("worked example 1: Add Order bytes")
    ts = (9 * 3600 + 30 * 60) * 10**9 + 1_000  # one microsecond after 09:30:00
    exact("timestamp ns", ts, 34_200_000_001_000)
    add = (
        b"A"
        + struct.pack(">HH", 1, 0)
        + ts.to_bytes(6, "big")
        + struct.pack(">Q", 1)
        + b"B"
        + struct.pack(">I", 300)
        + b"QPDEMO  "
        + struct.pack(">I", round(Fraction("100.0000") * 10_000))
    )
    exact("Add Order length", len(add), 36)
    # The hex string printed by code/cpp/itch50_feed_handler.cpp, spaces removed.
    demo_hex = "41 0001 0000 1F1ACED9F3E8 0000000000000001 42 0000012C 515044454D4F2020 000F4240".replace(" ", "")
    exact("Add Order hex", add.hex().upper(), demo_hex)

    print("worked example 2: payload of the 16-message session")
    session = ["S"] + ["A"] * 6 + ["F"] + ["E"] * 2 + ["X"] * 2 + ["U", "C", "P", "D"]
    exact("messages", len(session), 16)
    exact("ITCH payload bytes", sum(lengths[t] for t in session), 510)

    print("worked example 3: timestamp and price widths")
    ns_per_day = 86_400 * 10**9
    exact("ns per day", ns_per_day, 86_400_000_000_000)
    exact("bits for a day of ns", ns_per_day.bit_length(), 47)
    exact("48-bit maximum", 2**48 - 1, 281_474_976_710_655)
    hours = Fraction(2**48 - 1, 3600 * 10**9)
    exact("48-bit range in hours (1 dp)", round(float(hours), 1), 78.2)
    max_price = 200_000 * 10_000
    exact("Price(4) maximum hex", f"{max_price:08X}", "77359400")
    assert max_price < 2**32

    print("worked example 4: packing efficiency and line rate")
    for k, quoted in ((1, "0.6207"), (10, "0.9000")):
        eff = Fraction(lengths["A"] * k, 20 + (2 + lengths["A"]) * k)
        exact(f"efficiency with {k} adds", f"{float(eff):.4f}", quoted)
    below_mold = 8 + 20 + 14 + 4 + 8 + 12  # UDP, IPv4, Ethernet header, FCS, preamble, inter-frame gap
    exact("bytes per frame below MoldUDP64", below_mold, 66)
    frame = 20 + 2 + lengths["A"] + below_mold
    exact("one Add Order per frame, bytes", frame, 124)
    pps = Fraction(10 * 10**9, frame * 8)
    exact("10 GbE packets per second (millions, 2 dp)", f"{float(pps) / 1e6:.2f}", "10.08")


def scaling_numbers() -> None:
    print("price scaling: truncation against rounding")
    truncated = sum(1 for c in range(1, 100_000) if int(c / 100 * 10000) != c * 100)
    rounded = sum(1 for c in range(1, 100_000) if round(c / 100 * 10000) != c * 100)
    # Independent route: the same two IEEE 754 operations done in exact rational arithmetic, each
    # followed by a correctly rounded conversion to double, then an exact comparison with the target.
    exact_route = 0
    for c in range(1, 100_000):
        price = float(Fraction(c, 100))  # the double nearest to c / 100
        scaled = float(Fraction(price) * 10_000)  # the double nearest to price * 10000
        if Fraction(scaled).__floor__() != c * 100:
            exact_route += 1
    exact("cent prices from 0.01 to 999.99", len(range(1, 100_000)), 99_999)
    exact("mis-scaled by int()", truncated, 5228)
    exact("mis-scaled by int(), exact rational route", exact_route, 5228)
    exact("mis-scaled by round()", rounded, 0)
    exact("repr(0.57 * 10000)", repr(0.57 * 10000), "5699.999999999999")
    exact("int(0.57 * 10000)", int(0.57 * 10000), 5699)
    assert Fraction(0.57) < Fraction(57, 100), "0.57 is stored just below 57/100, which is why truncation loses a tick"


class ItchParserMock:
    """Parser for a simplified fixed-length binary message (a mock, not real ITCH).

    Layout, big-endian: message type 1, timestamp 8, order id 8, price 4 (price * 10000), quantity 4, side 1.
    """

    MESSAGE_FORMAT = ">BQQIIc"
    MESSAGE_SIZE = struct.calcsize(MESSAGE_FORMAT)

    def create_mock_packet(self, msg_type: int, timestamp: int, order_id: int, price: float, qty: int, side: str) -> bytes:
        # round, not int(): int() truncates, and 0.57 * 10000 is 5699.999999999999 in binary floating point.
        price_int = round(price * 10000)
        return struct.pack(self.MESSAGE_FORMAT, msg_type, timestamp, order_id, price_int, qty, side.encode("ascii"))

    def parse_stream(self, stream):
        """Yield parsed messages; a partial message at the end raises ValueError instead of being dropped."""
        while True:
            data = stream.read(self.MESSAGE_SIZE)
            if not data:
                break
            if len(data) < self.MESSAGE_SIZE:
                raise ValueError(f"truncated message: {len(data)} of {self.MESSAGE_SIZE} bytes")
            msg_type, timestamp, order_id, price_int, quantity, side = struct.unpack(self.MESSAGE_FORMAT, data)
            yield {
                "type": msg_type,
                "timestamp": timestamp,
                "order_id": order_id,
                "price_ticks": price_int,  # integer ten-thousandths: compare and aggregate on this, not on a float
                "quantity": quantity,
                "side": side.decode("ascii"),
            }


def mock_parser() -> None:
    print("mock fixed-length parser")
    parser = ItchParserMock()
    exact("mock message size", parser.MESSAGE_SIZE, 1 + 8 + 8 + 4 + 4 + 1)
    buffer = io.BytesIO()
    buffer.write(parser.create_mock_packet(1, 1600000000, 101, 150.25, 100, "B"))
    buffer.write(parser.create_mock_packet(1, 1600000005, 102, 150.30, 50, "S"))
    buffer.seek(0)
    parsed = list(parser.parse_stream(buffer))
    exact(
        "parsed messages",
        [(m["timestamp"], m["order_id"], m["side"], m["quantity"], m["price_ticks"]) for m in parsed],
        [(1600000000, 101, "B", 100, 1_502_500), (1600000005, 102, "S", 50, 1_503_000)],
    )
    # A stream that ends inside a message reports the truncation after the complete messages.
    cut = io.BytesIO(parser.create_mock_packet(1, 1600000010, 103, 150.20, 10, "B") + b"\x01\x02\x03\x04")
    got = []
    try:
        for msg in parser.parse_stream(cut):
            got.append(msg["order_id"])
    except ValueError as exc:
        print(f"    truncated tail reported: {exc}")
        truncation_reported = True
    else:
        truncation_reported = False
    assert got == [103] and truncation_reported


def main() -> None:
    spec_numbers()
    scaling_numbers()
    mock_parser()
    print("all checks passed")


if __name__ == "__main__":
    main()
