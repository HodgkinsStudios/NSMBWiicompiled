#!/usr/bin/env python3
"""Private hardware benchmark of the exact PR5 pair, using shared upstream diagnostics.
No game files, saves, full logs or paths are included in the JSON output.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import re
import shutil
import signal
import statistics
import subprocess
import tempfile
import time

BASE = '762d74aa5448da2a3097929493c051ab83be22df'
PERF = 'c3c3c417e9795fdae35abd1eb47759a3eddae417'
FILES = ['aurora-main/lib/aurora.cpp', 'aurora-main/lib/gfx/common.cpp']
ORDER = ('baseline', 'optimized', 'optimized', 'baseline')
SCENE = re.compile(r'^\[nsmbw\]\[interp\] scene=(\d+) target=(\d+) slots=\d+/\d+ fps=([\d.]+) effective=([\d.]+) p95=([\d.]+)ms \|')
GUEST = re.compile(r'^\[nsmbw\]\[interp\] game frames/s=([\d.]+) ')
FIFO = re.compile(r'^\[nsmbw\]\[interp\]   fifo drain wait for worker: ([\d.]+) ms per 2 s, longest ([\d.]+) ms')
ADAPTER = re.compile(r'^  (API|Device|Driver): (.+)$')
FATAL = re.compile(r'missing_target|\[nsmbw\] crash:|fatal error|Device lost', re.I)


def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def cpu_ticks(pid):
    fields = Path(f'/proc/{pid}/stat').read_text().rsplit(')', 1)[1].split()
    return (int(fields[11]) + int(fields[12])) / os.sysconf('SC_CLK_TCK')


def wait_for(proc, seconds):
    deadline = time.monotonic() + seconds
    while proc.poll() is None and time.monotonic() < deadline:
        time.sleep(min(0.2, max(0, deadline - time.monotonic())))
    return proc.poll() is None


def samples(text):
    rows, partial = [], {}
    for line in text.splitlines():
        if m := GUEST.match(line):
            partial = {'guest_frames_per_s_reported': float(m[1])}
        if m := FIFO.match(line):
            partial['fifo_wait_ms_per_2s'] = float(m[1])
        if m := SCENE.match(line):
            rows.append({'scene': int(m[1]), 'target': int(m[2]), 'fps': float(m[3]),
                         'effective_fps': float(m[4]), 'reported_p95_ms': float(m[5]), **partial})
            partial = {}
    return rows


def adapter(text):
    return {m[1].lower(): m[2] for line in text.splitlines() if (m := ADAPTER.fullmatch(line))}


def host():
    model = re.search(r'^model name\s*:\s*(.+)$', Path('/proc/cpuinfo').read_text(), re.M)
    return {'os': platform.freedesktop_os_release().get('PRETTY_NAME', 'Linux'),
            'kernel': platform.release(), 'cpu': model[1] if model else platform.machine(),
            'logical_cpus_available': len(os.sched_getaffinity(0))}


def stage_profile(source, dest):
    dest.mkdir(parents=True)
    for name in ('Config.toml', 'nsmbw_controls.ini', 'NAND/title/00010004/534d4e45'):
        p = source / name
        if p.is_dir():
            shutil.copytree(p, dest / name)
        elif p.is_file():
            (dest / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, dest / name)
    (dest / 'options_menu_shown').touch()


def read_segment(path, start=0, end=None):
    with path.open('rb') as f:
        f.seek(start)
        return f.read().decode('utf-8', 'replace') if end is None else f.read(max(0, end-start)).decode('utf-8','replace')


def run_trial(args, root, index, variant):
    trial = root / str(index)
    xdg = trial / 'data'
    profile = xdg / 'WiiCompiled'
    stage_profile(args.profile, profile)
    config = profile / 'Config.toml'
    log = profile / 'nsmbw_data/NSMBWCompiled.log'
    env = {k:v for k,v in os.environ.items() if not k.startswith(('NSMBW_', 'AURORA_', 'MKW_'))}
    # Do not change the actual graphics/audio backend. No synthetic input or experimental overrides.
    env.update(XDG_DATA_HOME=str(xdg), XDG_CONFIG_HOME=str(trial/'config'), XDG_CACHE_HOME=str(trial/'cache'),
               NSMBW_NO_UPDATE_CHECK='1', NSMBW_KEEP_STATE='1', NSMBW_LOG_INTERP='1')
    if args.manifest['isa'] == 'v2':
        env['MKW_FORCE_UNSUPPORTED_CPU'] = '1'
    binary = args.work / variant / 'NSMBWCompiled'
    r = {'trial': index, 'variant': variant, 'complete': False, 'config_unchanged': False}
    with (trial/'launcher.log').open('wb') as stdout:
        proc = subprocess.Popen([str(binary), '--disc', str(args.disc)], cwd=binary.parent,
                                env=env, start_new_session=True, stdout=stdout, stderr=subprocess.STDOUT)
        try:
            input(f'\nTrial {index}/4: {variant}. Enter the same {args.scene_label}; return here and press Enter, then focus game. Do not move or change settings. ')
            if not wait_for(proc,args.warmup) or not log.is_file():
                return r
            config_hash = sha(config)
            r['measurement_config_sha256'] = config_hash
            offset = log.stat().st_size
            start = time.monotonic(); c0 = cpu_ticks(proc.pid)
            print(f'Measuring {args.seconds:g} seconds; stay at the same scene.', flush=True)
            if not wait_for(proc,args.seconds):
                return r
            c1 = cpu_ticks(proc.pid); duration = time.monotonic()-start
            end = log.stat().st_size
            # Shared diagnostic counters have a rolling window. Drop the first record
            # (may straddle start); keep only newline-terminated completed records.
            window = read_segment(log,offset,end)
            if not window.endswith('\n'):
                window=window.rsplit('\n',1)[0] if '\n' in window else ''
            rows = samples(window)[1:]
            r.update(complete=True, seconds=duration, cpu_percent_one_core=(c1-c0)/duration*100,
                     samples=rows, renderer=adapter(read_segment(log,0,end)),
                     fatal_marker=bool(FATAL.search(read_segment(log,0,end))))
            r['config_unchanged'] = config.is_file() and sha(config)==config_hash
            print('Measurement complete. Close the game normally now.', flush=True)
            try:
                proc.wait(timeout=120)
            except subprocess.TimeoutExpired:
                r['complete']=False
        finally:
            if proc.poll() is None:
                os.killpg(proc.pid,signal.SIGTERM)
                try:proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid,signal.SIGKILL); proc.wait()
            r['exit_status']=proc.returncode
    return r


def summarize(trials, scene):
    if len(trials)!=4 or tuple(r['variant'] for r in trials)!=ORDER:
        return None
    if any(not r.get('complete') or not r.get('config_unchanged') or r.get('exit_status')!=0 or r.get('fatal_marker') or
           len(r.get('samples',[]))<3 or not r.get('renderer',{}).get('device') or
           any(s['scene']!=scene for s in r['samples']) for r in trials):
        return None
    if any(r['renderer']!=trials[0]['renderer'] for r in trials):return None
    if re.search(r'swiftshader|llvmpipe|lavapipe|software rasterizer|basic render driver|\(CPU\)', ' '.join(trials[0]['renderer'].values()), re.I):return None
    if not trials[0].get('measurement_config_sha256') or any(r.get('measurement_config_sha256')!=trials[0]['measurement_config_sha256'] for r in trials):return None
    if len({s['target'] for r in trials for s in r['samples']})!=1:return None
    metrics=['fps','effective_fps','reported_p95_ms','guest_frames_per_s_reported','fifo_wait_ms_per_2s','cpu_percent_one_core']
    results={}
    for key in metrics:
        try:
            groups={v:statistics.mean(r[key] if key=='cpu_percent_one_core' else statistics.mean(s[key] for s in r['samples'])
                         for r in trials if r['variant']==v) for v in ('baseline','optimized')}
            if not all(math.isfinite(x) for x in groups.values()):return None
            groups['percent_change']=100*(groups['optimized']/groups['baseline']-1) if groups['baseline'] else None
            results[key]=groups
        except (KeyError,statistics.StatisticsError):results[key]=None
    return results


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path,help='directory created by prepare_pr5_pair.sh')
    p.add_argument('--profile',type=Path,default=Path(os.environ.get('XDG_DATA_HOME',Path.home()/'.local/share'))/'WiiCompiled')
    p.add_argument('--scene',type=int,default=3)
    p.add_argument('--scene-label',default='World 1 map, idle at the same node')
    p.add_argument('--warmup',type=float,default=20)
    p.add_argument('--seconds',type=float,default=60)
    p.add_argument('--output',type=Path,default=Path('PR5_HARDWARE_RESULTS.json'))
    a=p.parse_args(); a.work=a.work.resolve(); a.profile=a.profile.resolve()
    if not math.isfinite(a.warmup) or not math.isfinite(a.seconds) or a.warmup<10 or a.seconds<20:p.error('Warm-up >=10 and measure >=20 seconds')
    if a.output.exists():p.error('Output already exists; choose a new path')
    if not (a.profile/'Config.toml').is_file():p.error('Provide the existing WiiCompiled profile directory containing Config.toml')
    if os.environ.get('SDL_AUDIODRIVER')=='dummy' or os.environ.get('SDL_VIDEODRIVER')=='dummy':p.error('Use the normal physical display and audio devices')
    a.manifest=json.loads((a.work/'pair-manifest.json').read_text()); a.disc=Path((a.work/'disc-path.txt').read_text().strip())
    m=a.manifest
    if (m['baseline_commit'],m['performance_commit'],m['revision'],m['source_changes'])!=(BASE,PERF,'E2',FILES) or m['isa'] not in ('v2','v3'):p.error('Unexpected pair manifest')
    with (a.disc/'sys/boot.bin').open('rb') as f:
        if f.read(8)!=b'SMNE01\x00\x02':p.error('Expected USA Rev 2 disc')
    lib='NSMBWCompiled-E2'+('-compat' if m['isa']=='v2' else '')+'.so'
    for v in ('baseline','optimized'):
        if sha(a.work/v/lib)!=m['libraries'][v] or sha(a.work/v/'NSMBWCompiled')!=m['launcher_sha256']:p.error('Pair binary hashes differ from manifest')
        if any((d/'portable.txt').exists() for d in [a.work/v,*list((a.work/v).parents)[:5]]):p.error('Portable mode would bypass isolated profiles')
    if m['libraries']['baseline']==m['libraries']['optimized']:p.error('Identical game libraries')
    trials=[]
    try:
        with tempfile.TemporaryDirectory(prefix='nsmbw-pr5-') as temp:
            for i,v in enumerate(ORDER,1):
                trials.append(run_trial(a,Path(temp),i,v))
                if not trials[-1].get('complete') or trials[-1].get('exit_status')!=0:break
    finally:
        comparison=summarize(trials,a.scene)
        # Host identification and summary diagnostics only; no raw game logs or save files.
        result={'pair':m,'host':host(),'requested_scene':a.scene_label,'requested_scene_id':a.scene,
                'config_sha256':sha(a.profile/'Config.toml'),'warmup_seconds':a.warmup,'measurement_seconds':a.seconds,
                'comparable':comparison is not None,'means':comparison,'trials':trials,
                'limitations':'Reported FPS, guest rate and p95 are averages of upstream rolling summaries, not raw per-frame percentiles. CPU is process CPU time normalized to one core. Human must verify identical node, power settings, real GPU and workload. No staging comparison because the baseline lacks matching instrumentation.'}
        with a.output.open('x') as f:json.dump(result,f,indent=2);f.write('\n')
    print('Saved',a.output,'comparable:',comparison is not None)
    return 0 if comparison is not None else 1

if __name__=='__main__':raise SystemExit(main())
