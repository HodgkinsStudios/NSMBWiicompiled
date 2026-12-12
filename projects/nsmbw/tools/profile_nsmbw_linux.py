#!/usr/bin/env python3
"""Run a private Linux test build and export selected performance diagnostics."""

import argparse
from collections import deque
import json
import os
from pathlib import Path
import platform
import re
import resource
import subprocess
import time
import tomllib
from zipfile import ZIP_DEFLATED, ZipFile

from summarize_present_trace import GUEST, PRESENT, RETRACE, read_timings, summarize_observation


DIAGNOSTICS = (
    "NSMBW_LOG_FRAME_PACING", "NSMBW_LOG_INTERP", "NSMBW_LOG_AUDIO_BACKLOG",
    "AURORA_LOG_PRESENT_TIMES", "AURORA_LOG_STAGING_WAIT", "AURORA_LOG_WORKER_TIMING",
    "AURORA_LOG_COPY_BINDINGS",
)
CAPTURE_MODES = {
    "full": DIAGNOSTICS,
    "light": ("NSMBW_LOG_INTERP",),
    "audio": ("NSMBW_LOG_INTERP", "NSMBW_LOG_AUDIO_BACKLOG"),
    "graphics": ("NSMBW_LOG_INTERP", "AURORA_LOG_WORKER_TIMING", "AURORA_LOG_STAGING_WAIT"),
    "crash": ("NSMBW_LOG_INTERP", "NSMBW_LOG_FRAME_PACING"),
}
METRIC_ROWS = (PRESENT, GUEST, RETRACE, "[aurora][staging-wait] ", "[aurora][copy-bindings] ")
METRIC_TEXT = ("[aurora][worker] ", "[aurora][present] ", "[nsmbw][audio] ", "[nsmbw][interp] ")
FATAL = re.compile(r"\[nsmbw\] crash: (missing_target|access_violation|exception)(?: - (.*))?")
MISSING_TARGET = re.compile(
    r"guest address (0x[0-9a-fA-F]{1,8}) was called but is not translated or registered "
    r"\(caller LR=(0x[0-9a-fA-F]{1,8})\) \(guest target \1\)"
)
SCENE = re.compile(r"(?:^| )scene=(\d+)(?: |$)")
VIDEO_KEYS = (
    "graphics_api", "display_mode", "window_width", "window_height",
    "resolution_multiplier", "frame_interpolation_fps", "skip_unready_pipelines",
    "disable_copy_filter", "texture_replacements",
)


def video_settings(path):
    try:
        with path.open("rb") as file:
            video = tomllib.load(file).get("video", {})
        result = {}
        for key in VIDEO_KEYS:
            value = video.get(key)
            if isinstance(value, (bool, int, float)) or (
                isinstance(value, str) and re.fullmatch(r"[a-zA-Z0-9_ -]{1,35}", value)
            ):
                result[key] = value
        return result
    except (OSError, ValueError):
        return {}


def host_description():
    cpuinfo = Path("/proc/cpuinfo").read_text(encoding="utf-8")
    model = re.search(r"^model name\s*:\s*(.*)$", cpuinfo, re.MULTILINE)
    memory = Path("/proc/meminfo").read_text(encoding="utf-8")
    total = re.search(r"^MemTotal:\s*(\d+) kB", memory, re.MULTILINE)
    return {
        "operating_system": platform.freedesktop_os_release().get("PRETTY_NAME"),
        "kernel": platform.release(),
        "machine": platform.machine(),
        "processor": model.group(1) if model else None,
        "available_logical_cpus": len(os.sched_getaffinity(0)),
        "physical_memory_kib": int(total.group(1)) if total else None,
    }


def log_stamp(path):
    try:
        stat = path.stat()
        return stat.st_ino, stat.st_mtime_ns, stat.st_size
    except FileNotFoundError:
        return None


def filtered_log(path):
    lines = []
    adapter = {}
    recent = deque(maxlen=24)
    last_scene = None
    crash = None
    with path.open(encoding="utf-8", errors="replace") as log:
        for line in log:
            line = line.rstrip()
            row = any(line.startswith(prefix) and re.fullmatch(r"[a-z_]+=-?\d+(?: [a-z_]+=-?\d+)*", line[len(prefix):])
                      for prefix in METRIC_ROWS)
            metric = any(line.startswith(prefix) and re.fullmatch(r"[\w .,:/%=+()|\-]+", line[len(prefix):])
                         for prefix in METRIC_TEXT)
            if row or (metric and not re.search(r"(?:^|[\s=(])/[\w.]", line)):
                lines.append(line)
                recent.append(line)
                if line.startswith((GUEST, "[nsmbw][interp] scene=")) and (scene := SCENE.search(line)):
                    if int(scene[1]) < 0xFFFFFFFF:
                        last_scene = int(scene[1])
            if fatal := FATAL.fullmatch(line):
                crash = {"reason": fatal[1], "last_observed_scene": last_scene, "recent_events": list(recent)}
                if fatal[1] == "missing_target" and (details := MISSING_TARGET.fullmatch(fatal[2] or "")):
                    crash.update(guest_target=details[1], guest_caller_lr=details[2])
            if found := re.fullmatch(r"  (API|Device|Driver): ([\w .,:+()\-]+)", line):
                adapter[found[1].lower()] = found[2]
    return lines, adapter, crash


def profile(output, state, command, mode="full"):
    config = state / "Config.toml"
    log = state / "nsmbw_data/NSMBWCompiled.log"
    prior_log = log_stamp(log)
    start_settings = video_settings(config)
    # Set the capture preset independently from flags exported by an earlier run.
    # Keep the game's renderer, experiment and profile settings on the child.
    env = {key: value for key, value in os.environ.items() if key not in DIAGNOSTICS}
    env.update(dict.fromkeys(CAPTURE_MODES[mode], "1"))
    prior_usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    started = time.monotonic_ns()
    result = subprocess.run(command, env=env, check=False)
    completed = time.monotonic_ns()
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    current_log = log_stamp(log)
    lines, adapter, crash = filtered_log(log) if current_log and current_log != prior_log else ([], {}, None)
    timing = {"present_timing_collected": False}
    if "AURORA_LOG_PRESENT_TIMES" in env:
        timings = read_timings(lines, end_ns=completed)
        if any(timings.values()):
            timing = summarize_observation(timings, started, completed)
        else:
            timing = {"error": "No guest, presentation or retrace timing events were captured."}
    metadata = {
        "host": host_description(),
        "renderer": adapter,
        "game_exit_status": result.returncode,
        "session_wall_seconds": (completed - started) / 1e9,
        "process_cpu_seconds": (usage.ru_utime - prior_usage.ru_utime)
        + (usage.ru_stime - prior_usage.ru_stime),
        "process_peak_rss_kib": usage.ru_maxrss,
        "initial_video_settings": start_settings,
        "final_video_settings": video_settings(config),
        "capture_mode": mode,
        "metrics_enabled": [key for key in DIAGNOSTICS if key in env],
        "overdue_queue_coalescing": "AURORA_COALESCE_OVERDUE_PRESENTS" in env,
        "frame_wait_timing_requested": env.get("NSMBW_FRAME_WAIT_TIMING") == "1"
        and "NSMBW_SKIP_FRAME_WAIT_TIMING" not in env,
    }
    with ZipFile(output, "x", compression=ZIP_DEFLATED) as archive:
        archive.writestr("hardware-and-settings.json", json.dumps(metadata, indent=2) + "\n")
        archive.writestr("timing-summary.json", json.dumps(timing, indent=2) + "\n")
        archive.writestr("timing-trace.txt", "\n".join(lines) + "\n")
        if result.returncode != 0:
            crash = {"game_exit_status": result.returncode, **(crash or {})}
            archive.writestr("crash-report.json", json.dumps(crash, indent=2) + "\n")
    print(f"Saved diagnostics to {output}")
    return result.returncode if result.returncode >= 0 else 128 - result.returncode


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--mode", choices=CAPTURE_MODES, default="full")
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not command:
        parser.error("supply the game launcher command after --")
    if args.output.suffix.lower() != ".zip" or args.output.exists() or not args.output.parent.is_dir():
        parser.error("--output must be a new .zip in an existing directory")
    raise SystemExit(profile(args.output, args.state, command, args.mode))


if __name__ == "__main__":
    main()
