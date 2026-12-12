#!/usr/bin/env python3
"""Private, paired ABBA PR4 benchmark. Runs two prebuilt, equivalent Linux binaries."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import signal
import statistics
import subprocess
import sys
import tempfile
import time
from zipfile import ZIP_DEFLATED, ZipFile

from summarize_present_trace import GUEST, PRESENT, read_timings, summarize_observation


def window_summary(lines, start, end):
    data = read_timings(lines)
    result = summarize_observation(data, start, end)
    intervals = sorted((r['interval_ns'] for r in data[PRESENT]
                        if start <= r['t_ns'] - r['interval_ns'] < r['t_ns'] <= end), reverse=True)
    n = math.ceil(len(intervals) * .01)
    result['one_percent_low_fps'] = 1e9 * n / sum(intervals[:n]) if n else None
    result['scene_ids'] = sorted({r['scene'] for r in data[GUEST] if start <= r['t_ns'] <= end})
    return result


def group_cpu_seconds(group):
    ticks = 0
    for path in Path('/proc').glob('[0-9]*/stat'):
        try:
            fields = path.read_text().rsplit(')', 1)[1].split()
            if int(fields[2]) == group:
                ticks += int(fields[11]) + int(fields[12])
        except (OSError, ValueError, IndexError):
            continue
    return ticks / os.sysconf('SC_CLK_TCK')


def wait_window(proc, seconds):
    deadline = time.monotonic() + seconds
    while proc.poll() is None and time.monotonic() < deadline:
        time.sleep(min(.2, max(0, deadline - time.monotonic())))
    return proc.poll() is None


def copy_profile(src, dest):
    for name in ('Config.toml', 'nsmbw_controls.ini', 'NAND/title/00010004/534d4e45',
                 'NAND/title/00010004/534d4e50'):
        p = src / name
        if p.is_dir():
            shutil.copytree(p, dest / name)
        elif p.is_file():
            (dest / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, dest / name)


def sha256(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def run_trial(args, trial, label, binary, root):
    home = root / trial
    state = home / 'WiiCompiled'
    state.mkdir(parents=True)
    copy_profile(args.profile / 'WiiCompiled', state)
    capture = root / (trial + '.zip')
    env = dict(os.environ, XDG_DATA_HOME=str(home), NSMBW_NO_UPDATE_CHECK='1')
    env.pop('MKW_FORCE_UNSUPPORTED_CPU', None)
    if args.isa == 'v2':
        env['MKW_FORCE_UNSUPPORTED_CPU'] = '1'
    for flag in ('NSMBW_AUTO_PRESS_SELFTEST', 'NSMBW_RESET_SAVE', 'NSMBW_RESET_WINDOW',
                 'AURORA_COALESCE_OVERDUE_PRESENTS', 'NSMBW_SKIP_FRAME_WAIT_TIMING'):
        env.pop(flag, None)
    cmd = [sys.executable, str(Path(__file__).with_name('profile_nsmbw_linux.py')),
           '--output', str(capture), '--state', str(state), '--mode', 'full', '--',
           str(binary), '--disc', str(args.disc)]
    proc = subprocess.Popen(cmd, env=env, start_new_session=True, cwd=binary.parent)
    start = end = None
    cpu = None
    complete = False
    try:
        input(f'\n{trial}: enter {args.scene} and return focus here. Press Enter to begin warm-up, then return focus to the game; do not change scene. ')
        if wait_window(proc, args.warmup):
            print(f'Measuring {args.seconds:g}s. Keep the specified scene unchanged.', flush=True)
            c0 = group_cpu_seconds(proc.pid)
            start = time.monotonic_ns()
            complete = wait_window(proc, args.seconds)
            end = time.monotonic_ns()
            c1 = group_cpu_seconds(proc.pid)
            if complete and c1 >= c0:
                cpu = (c1 - c0) / ((end - start) / 1e9) * 100
        print('Measurement ended. Close the game normally to finalize diagnostics.', flush=True)
        try:
            proc.wait(timeout=120)
        except subprocess.TimeoutExpired:
            complete = False
    finally:
        if proc.poll() is None:
            os.killpg(proc.pid, signal.SIGTERM)
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait()
    result = {'trial': trial, 'variant': label, 'binary_sha256': sha256(binary),
              'game_library_sha256': sha256(args.libraries[label]), 'revision': args.revision,
              'isa': args.isa, 'requested_scene': args.scene, 'window_complete': complete,
              'exit_status': proc.returncode, 'window_start_ns': start, 'window_end_ns': end,
              'process_group_cpu_percent_one_core': cpu}
    if capture.is_file():
        with ZipFile(capture) as z:
            lines = z.read('timing-trace.txt').decode().splitlines()
            settings = json.loads(z.read('hardware-and-settings.json'))
        result['settings'] = settings
        if start is not None and end > start:
            try:
                result['window'] = window_summary(lines, start, end)
            except (ValueError, KeyError, ZeroDivisionError) as exc:
                result['window_error'] = str(exc)
        staging = [tuple(map(int, m.groups())) for line in lines
                   if (m := re.fullmatch(r'\[aurora\]\[staging-wait\] maps=(\d+) polls=(\d+) total_us=(\d+) max_us=(\d+)', line))]
        result['whole_run_reported_staging'] = ({'maps': sum(r[0] for r in staging),
            'polls': sum(r[1] for r in staging), 'total_us': sum(r[2] for r in staging),
            'max_us': max(r[3] for r in staging)} if staging else None)
        result['whole_run_audio_worker_samples'] = [line for line in lines if line.startswith(('[nsmbw][audio] ', '[aurora][worker] '))]
    return result, capture


def comparable(trials):
    if len(trials) != 4:
        return False
    for t in trials:
        if not t.get('window_complete') or t.get('exit_status') != 0 or not t.get('window', {}).get('presents'):
            return False
        if len(t['window']['scene_ids']) != 1 or not t['settings'].get('renderer'):
            return False
        if not t['settings']['initial_video_settings'] or t['settings']['initial_video_settings'] != t['settings']['final_video_settings']:
            return False
    key = lambda t: (t['window']['scene_ids'], t['settings']['initial_video_settings'], t['settings']['renderer'])
    return all(key(t) == key(trials[0]) for t in trials[1:])


def paired_summary(trials):
    if not comparable(trials):
        return None
    metrics = {
        'fps': lambda t: t['window']['observation']['fps'],
        'guest_updates_per_second': lambda t: t['window']['observation']['guest_updates_per_second'],
        'one_percent_low_fps': lambda t: t['window']['one_percent_low_fps'],
        'p95_frame_ms': lambda t: t['window']['interval']['p95_ms'],
        'p99_frame_ms': lambda t: t['window']['interval']['p99_ms'],
        'process_group_cpu_percent_one_core': lambda t: t['process_group_cpu_percent_one_core'],
    }
    result = {}
    for name, extract in metrics.items():
        try:
            means = {variant: statistics.mean(extract(t) for t in trials if t['variant'] == variant)
                     for variant in ('baseline', 'optimized')}
            means['percent_change'] = (means['optimized'] / means['baseline'] - 1) * 100 if means['baseline'] else None
            result[name] = means
        except (TypeError, KeyError, statistics.StatisticsError):
            result[name] = None
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('baseline', 'optimized', 'disc', 'profile', 'output'):
        p.add_argument('--' + name, type=Path, required=True)
    p.add_argument('--scene', required=True, help='Repeatable idle scene description')
    p.add_argument('--isa', choices=('v2', 'v3'), default='v2')
    p.add_argument('--warmup', type=float, default=20)
    p.add_argument('--seconds', type=float, default=60)
    a = p.parse_args()
    for name in ('baseline', 'optimized', 'disc', 'profile', 'output'):
        setattr(a, name, getattr(a, name).resolve())
    if not all(x.is_file() and os.access(x, os.X_OK) for x in (a.baseline, a.optimized)):
        p.error('Both native launcher binaries must exist and be executable')
    if not (a.profile / 'WiiCompiled/Config.toml').is_file() or not (a.disc / 'sys/boot.bin').is_file():
        p.error('Supply an existing seeded XDG profile and one extracted DATA directory (sys/boot.bin)')
    with (a.disc / 'sys/boot.bin').open('rb') as f:
        header = f.read(8)
    a.revision = {b'SMNP01\x00\x01': 'P1', b'SMNE01\x00\x01': 'E1', b'SMNE01\x00\x02': 'E2'}.get(header)
    if a.revision is None:
        p.error('Unsupported disc header')
    if a.isa == 'v3':
        flags = next((line.split(':',1)[1].split() for line in Path('/proc/cpuinfo').read_text().splitlines() if line.startswith('flags')), [])
        if not {'avx2', 'fma', 'bmi1', 'bmi2', 'avx', 'f16c', 'movbe', 'abm', 'xsave'}.issubset(flags):
            p.error('CPU does not advertise the v3 ISA requirements')
    stem = 'NSMBWCompiled-' + a.revision + ('-compat' if a.isa == 'v2' else '') + '.so'
    a.libraries = {variant: getattr(a, variant).parent / stem for variant in ('baseline','optimized')}
    if not all(lib.is_file() for lib in a.libraries.values()):
        p.error('Both launchers must have the exact requested revision/ISA game library beside them: ' + stem)
    if a.output.exists() or a.output.suffix != '.zip' or not a.output.parent.is_dir():
        p.error('Output must be a new .zip in an existing directory')
    if not math.isfinite(a.seconds) or a.seconds <= 0 or not math.isfinite(a.warmup) or a.warmup < 0:
        p.error('Invalid measurement duration')
    if sha256(a.libraries['baseline']) == sha256(a.libraries['optimized']):
        p.error('The baseline and optimized game libraries are identical')
    for binary in (a.baseline, a.optimized):
        if any((parent / 'portable.txt').exists() for parent in [binary.parent, *binary.parent.parents][:5]):
            p.error('Portable mode would override isolated profiles')
    trials = []
    with tempfile.TemporaryDirectory(prefix='nsmbw-pr4-') as tmp, ZipFile(a.output, 'x', compression=ZIP_DEFLATED) as out:
        root = Path(tmp)
        try:
            for i, label in enumerate(('baseline', 'optimized', 'optimized', 'baseline'), 1):
                result, capture = run_trial(a, f'{i}-{label}', label, getattr(a, label), root)
                trials.append(result)
                if capture.exists():
                    out.write(capture, capture.name)
        finally:
            out.writestr('comparison.json', json.dumps({'comparable': comparable(trials), 'paired_means': paired_summary(trials), 'trials': trials,
                'limitations': 'CPU is process-group time over the measurement window; worker/audio/staging aggregates are whole-run samples, not timestamp-bounded. Missing instrumentation remains null. Human confirms identical route, build flags and hardware.'}, indent=2))
    print('Diagnostics saved:', a.output, 'Comparable:', comparable(trials))
    return 0 if comparable(trials) else 1


if __name__ == '__main__':
    raise SystemExit(main())
