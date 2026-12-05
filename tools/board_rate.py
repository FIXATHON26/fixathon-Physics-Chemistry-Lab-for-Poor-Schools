#!/usr/bin/env python3
"""Measure the board's real telemetry rate from a recording (stdlib only; pyserial for `record`).

    python tools/board_rate.py record --port /dev/ttyACM0 --seconds 20 -o run.ndjson
    atech monitor --json | python tools/board_rate.py record --seconds 20 -o run.ndjson
    python tools/board_rate.py check run.ndjson [--json]

A recording is NDJSON, one line per telemetry packet: {"host_t": s, "seq": n, "packet": {...}}
(what `record` writes, and the format of tests/fixtures/). Bare packets, as the board prints
them, are accepted too; they carry no arrival time, so only the board clock can time them.

Time base per stream: the `s` line carries the board's own 32-bit millis (index 13), which is
used with wraparound. Other streams (`z`, or any key) carry no board clock and are timed by
host arrival (`host_t`), which is only as steady as the link; the report says which was used.

Statistics, all derived from the stream's own intervals:
  * rate = 1 / mean interval, 95% interval by bootstrap (resampling the intervals, fixed seed).
    The bootstrap treats intervals as independent; a periodic stall would make it too narrow.
  * gap = interval above Tukey's far fence, Q3 + 3*IQR, plus one clock tick (1 ms for millis; for
  host times the smallest step between distinct timestamps).
  * lines lost = per gap, round(interval / median regular interval) - 1.
  * duplicates = consecutive lines identical in clock, value and (when present) seq.
  * value changes = how often the value differs from the previous line.
"""

from __future__ import annotations

import argparse
import json
import random
import statistics
import sys
import time

CLOCK_INDEX = 13          # position of millis in the firmware's `s` value
CLOCK_MODULUS = 2 ** 32   # millis() is an unsigned 32-bit counter
BOOTSTRAP_DRAWS = 2000    # resamples; configuration, not a data threshold
BAUD = 115200             # same as web/app.js (Web Serial) and the board's serial link


# ---------------------------------------------------------------- recording

def _packet(obj):
    """(packet, host_t, seq) from a wrapped or bare line, or None."""
    if not isinstance(obj, dict):
        return None
    if isinstance(obj.get("packet"), dict):
        return obj["packet"], obj.get("host_t"), obj.get("seq")
    if "payload" in obj:
        return obj, None, None
    return None


def record(lines, out, seconds, clock=time.monotonic):
    """Write wrapped JSON lines from `lines` for `seconds`; returns (kept, skipped)."""
    t0 = clock()
    kept = skipped = 0
    for raw in lines:
        now = clock() - t0
        if isinstance(raw, bytes):
            raw = raw.decode("utf-8", "replace")
        raw = raw.strip()
        if raw:
            try:
                obj = json.loads(raw)
            except ValueError:
                obj = None
            got = _packet(obj)
            if got is None:
                skipped += 1
            else:
                kept += 1
                out.write(json.dumps({"host_t": round(now, 4), "seq": kept, "packet": got[0]}) + "\n")
        if now >= seconds:
            break
    return kept, skipped


def _serial_lines(port, seconds):
    try:
        import serial
    except ImportError:
        sys.exit("pyserial is not installed: pip install pyserial, or pipe lines in instead:\n"
                 "  atech monitor --json | python tools/board_rate.py record --seconds N -o file")
    deadline = time.monotonic() + seconds
    with serial.Serial(port, BAUD, timeout=0.5) as ser:
        while time.monotonic() < deadline:
            line = ser.readline()
            yield line if line else ""


# ---------------------------------------------------------------- analysis

def load(path):
    """Streams from a recording: {name: {"t": [...], "vals": [...], "seq": [...], "clock": str}}."""
    raw = {}
    unreadable = 0
    with open(path, encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            try:
                got = _packet(json.loads(line))
            except ValueError:
                got = None
            if got is None:
                unreadable += 1
                continue
            packet, host_t, seq = got
            p = packet.get("payload") or {}
            if p.get("event_type", "sensor") != "sensor" or "key" not in p or "value" not in p:
                continue
            raw.setdefault(p["key"], []).append((host_t, seq, p["value"]))
    streams = {}
    for key, rows in raw.items():
        use_board = key == "s" and all(isinstance(v, list) and len(v) > CLOCK_INDEX for _, _, v in rows)
        if use_board:
            ticks = [v[CLOCK_INDEX] for _, _, v in rows]
            clock = "board millis"
            vals = [v[0] for _, _, v in rows]          # distance
        else:
            if any(h is None for h, _, _ in rows):
                streams[key] = {"skipped": "no board clock and no host_t in the recording"}
                continue
            ticks = [h for h, _, _ in rows]
            clock = "host arrival (not the board's clock)"
            vals = [v for _, _, v in rows]
        streams[key] = {"ticks": ticks, "vals": vals, "seq": [s for _, s, _ in rows],
                        "whole": [v for _, _, v in rows], "clock": clock, "board": use_board}
    return streams, unreadable


def _quantile(sorted_x, q):
    pos = q * (len(sorted_x) - 1)
    lo = int(pos)
    hi = min(lo + 1, len(sorted_x) - 1)
    return sorted_x[lo] + (sorted_x[hi] - sorted_x[lo]) * (pos - lo)


def analyse(name, s, seed=0):
    if "skipped" in s:
        return {"stream": name, "skipped": s["skipped"]}
    ticks, whole, seqs = s["ticks"], s["whole"], s["seq"]
    # duplicates: same clock, same value, same seq as the previous line
    keep = []
    dups = 0
    for i in range(len(ticks)):
        if i and ticks[i] == ticks[i - 1] and whole[i] == whole[i - 1] and seqs[i] == seqs[i - 1] \
                and (s["board"] or seqs[i] is not None):
            dups += 1
        else:
            keep.append(i)
    dups_known = s["board"] or all(q is not None for q in seqs)
    ticks = [ticks[i] for i in keep]
    vals = [s["vals"][i] for i in keep]
    out = {"stream": name, "clock": s["clock"], "lines": len(s["ticks"]),
           "duplicates": dups if dups_known else None}
    if len(ticks) < 3:
        out["error"] = "fewer than 3 distinct lines: no intervals to measure"
        return out
    scale = 1e-3 if s["board"] else 1.0           # millis -> seconds
    resets = 0
    ivs = []
    for a, b in zip(ticks, ticks[1:]):
        d = (b - a) % CLOCK_MODULUS if s["board"] else b - a   # 32-bit wraparound
        if s["board"] and d > CLOCK_MODULUS // 2:   # went backwards: the board restarted
            resets += 1
            continue
        if not s["board"] and d < 0:
            resets += 1
            continue
        ivs.append(d * scale)
    out["clock_resets"] = resets
    if len(ivs) < 2:
        out["error"] = "too few usable intervals"
        return out
    srt = sorted(ivs)
    q1, q3 = _quantile(srt, 0.25), _quantile(srt, 0.75)
    if s["board"]:
        tick = scale                                  # millis() counts whole milliseconds
    else:                                             # host times: their own finest step
        stamps = sorted(set(ticks))
        tick = min((b - a for a, b in zip(stamps, stamps[1:])), default=0.0)
    fence = q3 + 3 * (q3 - q1) + tick
    regular = [d for d in ivs if d <= fence]
    gaps = [d for d in ivs if d > fence]
    med = statistics.median(regular)
    batched = med <= 0
    if batched:
        # most lines share one timestamp: they arrived in bursts, so a per-line interval
        # says nothing about the sender; only the rate over the whole span (and seq) is usable
        out["note"] = ("lines arrive in bursts (median interval 0): gaps, jitter and lines lost "
                       "from intervals are not meaningful; the bootstrap assumes independent "
                       "intervals and is too narrow here; use the rate and seq")
        gaps, lost = [], None
    else:
        lost = sum(max(round(g / med) - 1, 0) for g in gaps)
    mean = statistics.fmean(ivs)
    rng = random.Random(seed)
    n = len(ivs)
    boots = sorted(statistics.fmean(rng.choices(ivs, k=n)) for _ in range(BOOTSTRAP_DRAWS))
    lo, hi = _quantile(boots, 0.025), _quantile(boots, 0.975)
    out.update({
        "intervals": n,
        "interval_median_ms": med * 1e3,
        "interval_iqr_ms": [q1 * 1e3, q3 * 1e3],
        "rate_hz": 1 / mean if mean > 0 else None,
        "rate_ci95_hz": [1 / hi if hi > 0 else None, 1 / lo if lo > 0 else None],
        "ci_method": f"bootstrap of the mean interval, {BOOTSTRAP_DRAWS} draws, seed {seed}",
        "jitter_ms": None if batched else statistics.pstdev(regular) * 1e3,
        "gap_fence_ms": None if batched else fence * 1e3,
        "gaps": None if batched else len(gaps),
        "longest_gap_ms": max(gaps) * 1e3 if gaps else None,
        "lines_lost": lost,
    })
    seqs_k = [seqs[i] for i in keep]
    if all(q is not None for q in seqs_k):
        out["seq_missing"] = sum(max(b - a - 1, 0) for a, b in zip(seqs_k, seqs_k[1:]))
    span = sum(ivs)
    changes = sum(1 for a, b in zip(vals, vals[1:]) if a != b)
    out["value_changes"] = changes
    out["value_changed_share"] = changes / (len(vals) - 1)
    out["value_changes_per_s"] = changes / span if span > 0 else None
    return out


def _f(x, spec=".2f"):
    return "-" if x is None else format(x, spec)


def table(reports, unreadable):
    rows = []
    for r in reports:
        rows.append(f"stream {r['stream']}  [{r.get('clock', '-')}]")
        if "skipped" in r or "error" in r:
            rows.append("  " + (r.get("skipped") or r["error"]))
            continue
        lo, hi = r["rate_ci95_hz"]
        rows += [
            f"  lines {r['lines']}  intervals {r['intervals']}  clock resets {r['clock_resets']}",
            f"  rate            {_f(r['rate_hz'])} Hz  (95% CI {_f(lo)} .. {_f(hi)}, {r['ci_method']})",
            f"  interval        median {_f(r['interval_median_ms'])} ms  IQR "
            f"{_f(r['interval_iqr_ms'][0])}..{_f(r['interval_iqr_ms'][1])} ms  jitter (sd) {_f(r['jitter_ms'])} ms",
            f"  gaps            {_f(r['gaps'], 'd')} above {_f(r['gap_fence_ms'])} ms  longest {_f(r['longest_gap_ms'])} ms"
            f"  lines lost {_f(r['lines_lost'], 'd')}" + (f"  seq missing {r['seq_missing']}" if "seq_missing" in r else ""),
            f"  duplicates      {_f(r['duplicates'], 'd')}",
            f"  value changes   {r['value_changes']} ({_f(100 * r['value_changed_share'], '.1f')}% of lines, "
            f"{_f(r['value_changes_per_s'])} per s)",
        ]
        if "note" in r:
            rows.append("  note: " + r["note"])
    if unreadable:
        rows.append(f"{unreadable} line(s) could not be read and were skipped")
    return "\n".join(rows)


def check(path):
    streams, unreadable = load(path)
    return [analyse(k, v) for k, v in sorted(streams.items())], unreadable


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="mode", required=True)
    r = sub.add_parser("record", help="save NDJSON from a serial port (or stdin) to a file")
    r.add_argument("--port", help="serial port; omit to read stdin")
    r.add_argument("--seconds", type=float, required=True)
    r.add_argument("-o", "--out", required=True)
    c = sub.add_parser("check", help="measure the rate in a recording")
    c.add_argument("file")
    c.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    if a.mode == "record":
        lines = _serial_lines(a.port, a.seconds) if a.port else sys.stdin
        with open(a.out, "w", encoding="utf-8") as f:
            kept, skipped = record(lines, f, a.seconds)
        print(f"{kept} packets saved to {a.out}, {skipped} non-packet lines skipped", file=sys.stderr)
        return 0
    reports, unreadable = check(a.file)
    if a.json:
        print(json.dumps({"streams": reports, "unreadable_lines": unreadable}, indent=2))
    else:
        print(table(reports, unreadable))
    return 0


if __name__ == "__main__":
    sys.exit(main())
