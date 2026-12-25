#!/usr/bin/env python3
"""Blood Scale — independent Python cross-check.

This is a second, separate implementation of the Scale conversion
rules, written from the same written spec (see SPELL.md) — not a port
of the Blood source. Python integers are unbounded, so this
implementation applies the spec's u64 caps explicitly; the Blood side
enforces the same caps with guards that run before each multiply.
The court's standard: both implementations run over the same corpus
and must produce byte-identical stdout and the same exit code, or the
spell does not count as verified.

The corpus has three layers:

1. The hand-listed cases in fixtures/conversions.txt — the boundary
   corpus: 0, 1 drop, 999999 drops, exactly 1 XRP, the supply-scale
   figures, the u64 maximum and one past it, and every refusal shape.
2. Cases that live only in this script: byte-level lines a text
   fixture cannot carry (a tab separator, a DEL byte, a carriage
   return), stray-space forms, and an empty line to prove the skip.
3. A generated sweep: boundary values around every power of ten, the
   u64 landmarks, and 40 fixed-seed pseudo-random u64 values, each
   rendered as a drops line and as the matching XRP line. The sweep
   is generated and consumed inside one run, so the seed's exact
   values do not matter — agreement does.

Usage:
    python3 scale.py check [corpus-file]    # run both, compare, print AGREE
    python3 scale.py judge                  # Python implementation alone (stdin)
"""

import random
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BINARY = HERE / "blood_scale"
FIXTURES = HERE / "fixtures" / "conversions.txt"

U64_MAX = 2**64 - 1
MILLION = 1_000_000


def verdict(line: bytes) -> bytes:
    def invalid(reason: bytes) -> bytes:
        return b"INVALID reason=" + reason + b" input=" + line

    if line.count(b" ") != 1:
        return invalid(b"bad_form")
    unit, amount = line.split(b" ")
    if not unit or not amount:
        return invalid(b"bad_form")
    if unit not in (b"drops", b"xrp"):
        return invalid(b"bad_unit")
    if amount.startswith(b"-"):
        return invalid(b"negative")
    if unit == b"drops":
        if not amount.isdigit():
            return invalid(b"bad_amount")
        v = int(amount)
        if v > U64_MAX:
            return invalid(b"overflow")
        return b"OK drops=%d xrp=%d.%06d" % (v, v // MILLION, v % MILLION)
    # xrp
    if amount.count(b".") > 1:
        return invalid(b"bad_amount")
    if b"." in amount:
        whole_s, frac_s = amount.split(b".")
    else:
        whole_s, frac_s = amount, b""
    if not whole_s.isdigit():
        return invalid(b"bad_amount")
    if b"." in amount and not frac_s.isdigit():
        return invalid(b"bad_amount")
    if len(frac_s) > 6:
        return invalid(b"too_precise")
    whole = int(whole_s)
    if whole > U64_MAX:
        return invalid(b"overflow")
    micro = int(frac_s) * 10 ** (6 - len(frac_s)) if frac_s else 0
    if whole > (U64_MAX - micro) // MILLION:
        return invalid(b"overflow")
    drops = whole * MILLION + micro
    return b"OK xrp=%d.%06d drops=%d" % (whole, micro, drops)


def run(data: bytes) -> tuple[bytes, int]:
    out = []
    ok = 0
    invalid = 0
    for raw in data.split(b"\n"):
        line = raw[:-1] if raw.endswith(b"\r") else raw
        if len(line) == 0:
            continue
        v = verdict(line)
        if v.startswith(b"OK"):
            ok += 1
        else:
            invalid += 1
        out.append(v)
    out.append(b"SCALE ok=%d invalid=%d" % (ok, invalid))
    return b"\n".join(out) + b"\n", (0 if invalid == 0 else 1)


SCRIPT_CASES = [
    b"drops\t5",          # a tab is not the separator -> bad_form
    b"drops 5\x7f",       # a DEL byte in the amount -> bad_amount
    b" xrp 1",            # a leading space -> bad_form
    b"xrp 1 ",            # a trailing space -> bad_form
    b"drops 42\r",        # a carriage return is tolerated
    b"xrp 99999999999999999999999999.000001",  # whole part overflows
    b"drops 184467440737095516150",            # far past u64
    b"",
]


def sweep_lines() -> list:
    rng = random.Random(20261225)
    vals = [0, 1, 2, 999999, 1000000, 1000001, 10**17 - 1, 10**17,
            2**64 - 1, 2**63, 2**32]
    for k in range(0, 18):
        for d in (-1, 0, 1):
            v = 10**k + d
            if 0 <= v <= U64_MAX:
                vals.append(v)
    for _ in range(40):
        vals.append(rng.randrange(0, 2**64))
    lines = []
    for v in vals:
        lines.append(b"drops %d" % v)
        lines.append(b"xrp %d.%06d" % (v // MILLION, v % MILLION))
    return lines


def build_corpus() -> list:
    lines = []
    for raw in FIXTURES.read_bytes().split(b"\n"):
        line = raw[:-1] if raw.endswith(b"\r") else raw
        if line:
            lines.append(line)
    lines.extend(SCRIPT_CASES)
    lines.extend(sweep_lines())
    return lines


def main() -> int:
    if len(sys.argv) >= 2 and sys.argv[1] == "judge":
        data = sys.stdin.buffer.read()
        out, code = run(data)
        sys.stdout.buffer.write(out)
        return code
    if len(sys.argv) >= 2 and sys.argv[1] == "check":
        if len(sys.argv) > 2:
            data = Path(sys.argv[2]).read_bytes()
            n = sum(1 for ln in data.split(b"\n") if ln)
        else:
            lines = build_corpus()
            data = b"\n".join(lines) + b"\n"
            n = len(lines)
        proc = subprocess.run([str(BINARY)], input=data, capture_output=True)
        mine, my_code = run(data)
        if proc.stdout == mine and proc.returncode == my_code:
            nl = bytes([10])
            print(f"AGREE stdout={len(mine)}B exit={my_code} lines={mine.count(nl)} corpus={n}")
            return 0
        print("DISAGREE")
        print("--- blood stdout ---")
        sys.stdout.buffer.write(proc.stdout)
        print("--- python stdout ---")
        sys.stdout.buffer.write(mine)
        print(f"--- exits: blood={proc.returncode} python={my_code}")
        return 1
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
