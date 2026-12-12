#!/usr/bin/env python3
"""Summarize an AURORA_LOG_PRESENT_TIMES capture."""

import argparse
from itertools import groupby
import json
import math
from pathlib import Path
import statistics


def distribution(values):
    ordered = sorted(value / 1e6 for value in values)

    def percentile(fraction):
        return ordered[math.ceil(fraction * len(ordered)) - 1]

    return {
        "mean_ms": statistics.mean(ordered),
        "median_ms": statistics.median(ordered),
        "p95_ms": percentile(0.95),
        "p99_ms": percentile(0.99),
        "max_ms": ordered[-1],
    }


PRESENT = "[aurora][frame] "
GUEST = "[nsmbw][guest-frame] "
RETRACE = "[vi] [retrace] "


def read_timings(lines, start_ns=None, end_ns=None):
    timings = {tag: [] for tag in (PRESENT, GUEST, RETRACE)}
    for line in lines:
        for tag, rows in timings.items():
            _, found, fields = line.partition(tag)
            if not found:
                continue
            row = {key: int(value) for key, value in (field.split("=") for field in fields.split())}
            if start_ns is not None and row["t_ns"] - row.get("interval_ns", 0) < start_ns:
                break
            if end_ns is None or row["t_ns"] <= end_ns:
                rows.append(row)
            break
    return timings


def guest_cadence(rows, period_ns):
    intervals = [right["t_ns"] - left["t_ns"] for left, right in zip(rows, rows[1:])]
    if not intervals or sum(intervals) <= 0:
        return {"updates": len(rows)}
    elapsed = sum(intervals)
    result = {
        "updates": len(rows),
        "seconds": elapsed / 1e9,
        "updates_per_second": len(intervals) * 1e9 / elapsed,
        "interval": distribution(intervals),
    }
    if period_ns:
        result["vi_hz"] = 1e9 / period_ns
        result["cadence_vs_vi_percent"] = 100 * len(intervals) * period_ns / elapsed
        result["short_intervals"] = sum(2 * interval < period_ns for interval in intervals)
    return result


def summarize(timings):
    samples = timings[PRESENT]
    if not samples:
        raise ValueError("No complete presentation intervals in the selected range.")
    intervals = [row["interval_ns"] for row in samples]
    duration = sum(intervals) / 1e9
    duplicates = sum(row["duplicate"] for row in samples)
    results = {
        "presents": len(samples),
        "seconds": duration,
        "fps": len(samples) / duration,
        "effective_fps": (len(samples) - duplicates) / duration,
        "duplicate_presents": duplicates,
    }
    for name in ("interval", "acquire", "encode", "finish", "submit", "present", "total", "late"):
        results[name] = distribution([row[f"{name}_ns"] for row in samples])
    for name in ("surface_lock", "acquire_wait", "surface_acquire", "schedule_wait"):
        field = f"{name}_ns"
        if all(field in row for row in samples):
            results[name] = distribution([row[field] for row in samples])
    if all("obsolete_jobs" in row for row in samples):
        results["coalesced_before_present"] = sum(row["obsolete_jobs"] for row in samples)
        results["interpolated_slots"] = sum(row["interp"] for row in samples)
        results["late_at_dequeue"] = sum(row["late_ns"] > 0 for row in samples)
    retraces = timings[RETRACE]
    period_ns = None
    if retraces:
        period_ns = statistics.median(row["period_ns"] for row in retraces)
        late = [row["t_ns"] - row["deadline_ns"] for row in retraces]
        results["vi"] = {
            "delivered_retraces": len(retraces),
            "skipped_periods": sum(row["skipped"] for row in retraces),
            "resyncs": sum(row["skipped"] > 0 for row in retraces),
            "at_least_one_period_late": sum(
                debt >= row["period_ns"] for debt, row in zip(late, retraces)
            ),
            "deadline_lateness": distribution([max(0, debt) for debt in late]),
        }
        results["short_presentation_intervals"] = sum(2 * interval < period_ns for interval in intervals)
    guest = timings[GUEST]
    if guest:
        results["guest"] = guest_cadence(guest, period_ns)
        results["guest_segments"] = [
            {"scene": scene, "start_ns": segment[0]["t_ns"], **guest_cadence(segment, period_ns)}
            for scene, rows in groupby(guest, key=lambda row: row["scene"])
            if (segment := list(rows))
        ]
    return results


def summarize_observation(timings, start_ns, end_ns):
    """Measure cadence across a fixed window and phases over complete intervals."""
    if end_ns <= start_ns:
        raise ValueError("The observation must end after it starts.")
    duration = (end_ns - start_ns) / 1e9
    observed = {
        tag: [row for row in rows if start_ns <= row["t_ns"] <= end_ns]
        for tag, rows in timings.items()
    }
    presents = observed[PRESENT]
    complete = [row for row in presents if row["t_ns"] - row["interval_ns"] >= start_ns]
    results = summarize({**observed, PRESENT: complete}) if complete else {"presents": 0}
    count = len(presents)
    results["observation"] = {
        "seconds": duration,
        "presents": count,
        "fps": count / duration,
        "effective_fps": sum(not row["duplicate"] for row in presents) / duration,
        "guest_updates": len(observed[GUEST]),
        "guest_updates_per_second": len(observed[GUEST]) / duration,
        "leading_present_gap_ms": (presents[0]["t_ns"] - start_ns) / 1e6 if presents else None,
        "trailing_present_gap_ms": (end_ns - presents[-1]["t_ns"]) / 1e6 if presents else None,
    }
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path)
    parser.add_argument("--from-ns", type=int, help="Start time on the trace's monotonic clock")
    parser.add_argument("--to-ns", type=int, help="End time on the trace's monotonic clock")
    args = parser.parse_args()
    bounded = args.from_ns is not None and args.to_ns is not None
    with args.log.open(encoding="utf-8", errors="replace") as log:
        timings = read_timings(log, None if bounded else args.from_ns, args.to_ns)
    try:
        results = summarize_observation(timings, args.from_ns, args.to_ns) if bounded else summarize(timings)
    except ValueError as error:
        parser.exit(1, f"{error}\n")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
