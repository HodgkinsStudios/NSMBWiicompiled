#!/usr/bin/env bash
# Private, controlled E2 pair: same checkout, generated code and build options.
set -Eeuo pipefail
umask 077
[[ $# == 3 ]] || { echo 'Usage: bash prepare_pr5_pair.sh v2|v3 /path/to/disc /path/to/new-work-directory'; exit 2; }
[[ $1 == v2 || $1 == v3 ]] || exit 2
isa=$1; disc=$(realpath -e -- "$2"); work=$(realpath -m -- "$3")
[[ ! -e $work ]] || { echo 'Choose a new work directory; existing data will not be overwritten.'; exit 1; }
[[ $EUID != 0 ]] || { echo 'Run as your normal Linux user.'; exit 1; }
[[ $(uname -sm) == 'Linux x86_64' ]] || exit 1
base=762d74aa5448da2a3097929493c051ab83be22df
perf=c3c3c417e9795fdae35abd1eb47759a3eddae417
mkdir -p -- "$work"
git clone --no-checkout https://github.com/HodgkinsStudios/NSMBWiicompiled.git "$work/source"
cd "$work/source"
git checkout --detach "$base"
git cat-file -e "$perf^{commit}"
paths=(aurora-main/lib/aurora.cpp aurora-main/lib/gfx/common.cpp)
check_blobs() {
  [[ $(git hash-object "${paths[0]}") == "$1" && $(git hash-object "${paths[1]}") == "$2" ]] || { echo 'Unexpected source blob hash'; exit 1; }
}
check_blobs 85ae7524ab675e581e5f9c35da1617e475fc3456 d7492a9a8522cc54834895dc49e960432c623b02
[[ -z $(git status --porcelain) ]] || exit 1
build="build-linux-nsmbw-E2-candidate-$isa"
lib=NSMBWCompiled-E2.so; [[ $isa != v2 ]] || lib=NSMBWCompiled-E2-compat.so
build_flags=(--isa "$isa" --no-launch)
[[ ${PR5_USE_INSTALLED_TOOLS:-0} != 1 ]] || build_flags+=(--use-installed-tools)
copy_build() {
  local variant=$1
  mkdir -- "$work/$variant"
  for f in NSMBWCompiled "$lib" NSMBW_EXPERIMENTAL_E2.txt dsp_coef.bin initial_pipeline_cache.db initial_texture_preload.txt nodtool nodtool-LICENSE wii_bootstrap; do
    cp -a -- "$build/$f" "$work/$variant/"
  done
  sha256sum "$work/$variant/NSMBWCompiled" "$work/$variant/$lib"
}
bash build_nsmbw_linux.sh "${build_flags[@]}" "$disc"
copy_build baseline
# Only the two exact PR5 blobs replace the E2 baseline files. Nothing else from the PR5 branch is merged.
git restore --source="$perf" --worktree -- "${paths[@]}"
check_blobs b2150dcd389f782af8cdc620c31a0bbe6f34e127 611f0ada0a414eb2a0b5beb07ba426030a8b623a
[[ $(git diff --name-only | LC_ALL=C sort) == $(printf '%s\n' "${paths[@]}" | LC_ALL=C sort) ]] || { echo 'Unexpected tracked source differences'; exit 1; }
git diff --check
# Same generated translation and same build folder; only runtime renderer source differs.
bash build_nsmbw_linux.sh "${build_flags[@]}" --reuse-translated "$disc"
copy_build optimized
# Reject an accidentally different launcher or identical game library.
cmp -s "$work/baseline/NSMBWCompiled" "$work/optimized/NSMBWCompiled" || { echo 'Launchers differ unexpectedly'; exit 1; }
if cmp -s "$work/baseline/$lib" "$work/optimized/$lib"; then echo 'Game libraries are identical'; exit 1; fi
if [[ -f $disc ]]; then hash=$(sha256sum < "$disc"); disc="$PWD/.nsmbw-local/discs/${hash%% *}"; fi
[[ -f $disc/sys/boot.bin ]] || disc="$disc/DATA"
[[ -f $disc/sys/boot.bin ]] || { echo 'Could not locate extracted DATA'; exit 1; }
python3 - "$work" "$isa" "$base" "$perf" "$disc" "$lib" <<'PY'
import hashlib,json,sys
from pathlib import Path
w,isa,base,perf,disc,lib=sys.argv[1:]; w=Path(w)
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
    return h.hexdigest()
m={'baseline_commit':base,'performance_commit':perf,'isa':isa,'revision':'E2','libraries':{v:sha(w/v/lib) for v in ('baseline','optimized')},'launcher_sha256':sha(w/'baseline/NSMBWCompiled'),'source_changes':['aurora-main/lib/aurora.cpp','aurora-main/lib/gfx/common.cpp']}
(w/'pair-manifest.json').write_text(json.dumps(m,indent=2)+'\n')
(w/'disc-path.txt').write_text(disc+'\n')
PY
printf '\nPrivate build pair ready in %s. Run benchmark_pr5.py next.\n' "$work"
