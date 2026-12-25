# Blood Scale — the spell

**Status:** Cast

## Purpose

The spell converts between XRP and drops. The spell uses integer arithmetic only. The spell is exact at the boundaries: zero, one drop, the largest supply figures, and the u64 maximum convert to the digit. The spell refuses what it cannot represent exactly. A float never touches the amount, in either direction.

## The conversion law

- One XRP is 1,000,000 drops. The fraction always renders as exactly six digits.
- An XRP amount with more than six fractional digits is refused as `too_precise`. The spell never rounds. The spell never truncates a caller's amount into a different amount.
- A negative amount is refused as `negative`. The native amounts in this spell's scope are counts, and a count below zero is a caller error, not a conversion.
- A value beyond the u64 range is refused as `overflow`. The spell checks before it multiplies, so no arithmetic wraps.
- Leading zeros are accepted and normalized away in the rendering. The rendering is the canonical form: no leading zeros on the whole part, exactly six digits on the fraction.

## Stance

- **Stance:** Jailed.
- **Declared capabilities:** `std.sys.Stdio` only.
- **Enforced restriction:** the Blood compiler enforces the capability jail. The spell declares no Fs, Env, or Net service, and `main` provides none, so the compiled binary cannot read files, read the environment, or open a socket. No other mechanism restricts this spell, and none is claimed.

## Protocol

The spell reads standard input as lines. The spell tolerates one trailing carriage return per line. The spell skips empty lines. A line is exactly two tokens under one space: a unit and an amount. The spell prints one verdict line per input line. The spell prints one summary line last.

- `SCALE ok=<n> invalid=<m>`
- The exit code is 0 when `invalid` is 0. The exit code is 1 otherwise.

## Formats

A drops conversion earns this line:

```
OK drops=<n> xrp=<whole>.<ffffff>
```

An XRP conversion earns this line:

```
OK xrp=<whole>.<ffffff> drops=<n>
```

- The fraction renders padded to exactly six digits in both directions.
- The whole part renders as a plain integer, with no leading zeros.

A refused conversion earns this line:

```
INVALID reason=<reason> input=<the line as given>
```

The checks run in this order. The first failure names the verdict.

1. `bad_form` — the line is not exactly two non-empty tokens under one space. A tab is not the separator. A second space is a second token boundary and fails here.
2. `bad_unit` — the unit token is neither `drops` nor `xrp`. The units are lowercase and exact.
3. `negative` — the amount opens with `-`. The sign refuses before any grammar work, so `-0` and `-0.5` land here too.
4. `bad_amount` — the amount breaks its grammar: a non-digit byte, a drops amount with a point, an XRP amount with no whole digits, a bare point, or a second point. Exponent forms (`1e6`) land here: the spell parses decimal text digit by digit and holds no exponent grammar.
5. `too_precise` — an XRP amount with more than six fractional digits. Trailing zeros do not save it: `1.0000000` refuses, because the caller's text claims a precision the ledger does not hold.
6. `overflow` — the value, or the converted value, exceeds u64. `18446744073709551615` drops converts. One drop more refuses. `18446744073709.551615` XRP is exactly the u64 maximum in drops and converts; `18446744073709.551616` refuses.

## Scope

This spell converts the native unit only. Issued-currency amounts carry their own decimal rules on the ledger, and this spell does not convert them. The IOU amount form stands in `blood-xrpl`'s `amounts.blood`, where the oracle defines it. This spell also converts single amounts only: it holds no running totals and no state between lines.

## Limits

The spell holds the whole input in memory. The spell imposes no line-count or byte limit of its own. A caller that needs a limit runs Blood Measure over the stream first.

## Failure modes

- A malformed conversion is a verdict, not a crash. Every input line earns exactly one verdict line.
- The spell never approximates. Any input it cannot convert exactly earns a refusal with the reason named. Silence and rounding are both failures this spell does not have.

## Communion battery

This spell speaks to no COM gate directly. Exact amount handling is a correctness property of the Ledger writing, not a transport property. This chapter marks no COM gate passed. The battery stands 0/12 until a dedicated qualification run.
