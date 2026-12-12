#!/usr/bin/env bash
set -euo pipefail

fail() {
    printf 'NSMBW: %s\n' "$*" >&2
    exit 1
}

usage() {
    cat <<'EOF'
Usage: bash launch_nsmbw_linux.sh [options]
  --isa v2|v3           CPU build. v2 is the default.
  --disc PATH           E2 WBFS, ISO or extracted DATA folder.
  --profile DIR         XDG data directory containing WiiCompiled.
  --copy-profile DIR    Copy Config.toml, controls and the E2 save from an XDG
                        data directory into a new --profile directory.
  --capture FILE.zip    Play normally and save diagnostics when you exit.
  --capture-mode MODE   full (default), light, audio, graphics or crash.
  --setup               Open the graphical disc launcher.
  --extract-only        Verify and extract the package, then exit.

Place the script beside the Linux checksum file and archive parts.
EOF
}

isa=v2 disc= profile= copy_profile= capture= capture_mode=
setup=0 extract_only=0
while (( $# )); do
    case "$1" in
        --isa|--disc|--profile|--copy-profile|--capture|--capture-mode)
            (( $# >= 2 )) && [[ -n "$2" ]] || fail "$1 requires a value."
            case "$1" in
                --isa) isa=$2 ;;
                --disc) disc=$2 ;;
                --profile) profile=$2 ;;
                --copy-profile) copy_profile=$2 ;;
                --capture) capture=$2 ;;
                --capture-mode) capture_mode=$2 ;;
            esac
            shift 2
            ;;
        --setup) setup=1; shift ;;
        --extract-only) extract_only=1; shift ;;
        -h|--help) usage; exit 0 ;;
        *) fail "Unknown option $1. Run with --help." ;;
    esac
done
[[ "$isa" == v2 || "$isa" == v3 ]] || fail 'Choose v2 or v3.'
[[ -z "$copy_profile" || -n "$profile" ]] || fail '--copy-profile requires --profile.'
[[ -z "$capture_mode" || -n "$capture" ]] || fail '--capture-mode requires --capture.'
case "${capture_mode:=full}" in
    full|light|audio|graphics|crash) ;;
    *) fail 'Choose capture mode full, light, audio, graphics or crash.' ;;
esac

base=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
shopt -s nullglob
manifests=("$base"/NSMBWRecomp_*_Linux_Testing.sha256)
(( ${#manifests[@]} == 1 )) || fail 'Put exactly one Linux checksum manifest beside this script.'
manifest=${manifests[0]}
archive="${manifest##*/}"
archive="${archive%.sha256}.zip"
package="$base/${archive%_Linux_Testing.zip}_Testing"
checksum=
parts=()
part_hashes=()
while read -r hash name extra; do
    [[ "$hash" =~ ^[0-9a-f]{64}$ && -z "$extra" ]] || fail 'Invalid checksum manifest.'
    if [[ "$name" == "$archive" && -z "$checksum" ]]; then
        checksum=$hash
        continue
    fi
    printf -v expected '%s.part%03d' "$archive" "$((${#parts[@]} + 1))"
    [[ "$name" == "$expected" ]] || fail "Expected archive part $expected."
    parts+=("$base/$name")
    part_hashes+=("$hash")
done < "$manifest"
[[ -n "$checksum" ]] || fail 'The full archive checksum is missing.'

verified_install() {
    [[ -f "$package/.archive-sha256" &&
       $(<"$package/.archive-sha256") == "$checksum" &&
       -x "$package/run.sh" && -x "$package/v2/NSMBWCompiled" &&
       -x "$package/v3/NSMBWCompiled" ]]
}

checksum_matches() {
    local actual
    actual=$(sha256sum < "$2") || return 1
    [[ "${actual%% *}" == "$1" ]]
}

if ! verified_install; then
    [[ ! -e "$package" ]] || fail "An existing package could not be verified at $package."
    work=$(mktemp -d -- "$base/.nsmbw-extract.XXXXXX")
    trap 'rm -rf -- "$work"' EXIT
    if (( ${#parts[@]} )); then
        for index in "${!parts[@]}"; do
            checksum_matches "${part_hashes[index]}" "${parts[index]}" ||
                fail "Checksum failed for ${parts[index]##*/}."
        done
        zip="$work/$archive"
        cat -- "${parts[@]}" > "$zip"
    else
        zip="$base/$archive"
    fi
    checksum_matches "$checksum" "$zip" ||
        fail 'Linux archive checksum failed.'
    unzip -q -- "$zip" -d "$work"
    extracted="$work/${package##*/}"
    chmod +x -- "$extracted/run.sh" "$extracted"/v{2,3}/{NSMBWCompiled,nodtool}
    printf '%s\n' "$checksum" > "$extracted/.archive-sha256"
    mv -nT -- "$extracted" "$package"
    verified_install || fail "Could not publish the verified package at $package."
    rm -rf -- "$work"
    trap - EXIT
fi
if (( extract_only )); then
    printf '%s\n' "$package"
    exit 0
fi

if [[ -n "$profile" ]]; then
    export XDG_DATA_HOME
    XDG_DATA_HOME=$(realpath -m -- "$profile")
fi
data_root=${XDG_DATA_HOME:-}
if [[ "$data_root" != /* ]]; then
    data_root="$HOME/.local/share"
fi
state="$data_root/WiiCompiled"
ancestor="$package/$isa"
for (( level=0; level<=4; ++level )); do
    if [[ -f "$ancestor/portable.txt" ]]; then
        [[ -z "$profile" ]] || fail "The portable marker in $ancestor overrides --profile."
        state="$ancestor/UserData"
        break
    fi
    ancestor=$(dirname -- "$ancestor")
done

if [[ -n "$copy_profile" ]]; then
    source_state=$(realpath -e -- "$copy_profile/WiiCompiled") || fail 'The source WiiCompiled profile was not found.'
    [[ -d "$source_state" && ! -e "$state" && ! -L "$state" ]] ||
        fail 'The profile destination must be new.'
    mkdir -p -- "$data_root"
    work=$(mktemp -d -- "$data_root/.nsmbw-profile.XXXXXX")
    trap 'rm -rf -- "$work"' EXIT
    save=NAND/title/00010004/534d4e45
    for item in Config.toml nsmbw_controls.ini "$save"; do
        if [[ -e "$source_state/$item" ]]; then
            mkdir -p -- "$work/profile/$(dirname -- "$item")"
            cp -rL -- "$source_state/$item" "$work/profile/$item"
        fi
    done
    [[ -d "$work/profile" ]] || fail 'The source contains no reusable settings or E2 save.'
    mv -nT -- "$work/profile" "$state"
    [[ ! -e "$work/profile" ]] || fail 'The destination profile already exists.'
    rm -rf -- "$work"
    trap - EXIT
fi

if [[ -z "$disc" && "$setup" == 0 ]]; then
    if [[ -f "$state/Config.toml" ]]; then
        disc=$(python3 - "$state/Config.toml" <<'PY'
import sys
import tomllib
try:
    with open(sys.argv[1], "rb") as config:
        path = tomllib.load(config).get("paths", {}).get("dvd_root", "")
    if isinstance(path, str):
        print(path)
except (OSError, ValueError):
    pass
PY
        )
        [[ -d "$disc" ]] || disc=
    fi
    if [[ -z "$disc" && -t 0 ]]; then
        IFS= read -r -p 'Path to your USA Rev 2 WBFS, ISO or DATA folder (Enter opens setup): ' disc
        case "$disc" in
            \"*\") disc=${disc:1:-1} ;;
            \'*\') disc=${disc:1:-1} ;;
        esac
    fi
fi

args=("$isa")
if [[ -n "$disc" ]]; then
    disc=$(realpath -e -- "$disc") || fail 'The disc path does not exist.'
    args+=(--disc "$disc")
else
    setup=1
fi
if (( setup )); then
    args+=(--setup)
fi
unset NSMBW_RESET_SAVE NSMBW_RESET_WINDOW NSMBW_AUTO_PRESS_SELFTEST
if [[ -n "$capture" ]]; then
    exec python3 "$package/profile_nsmbw_linux.py" --output "$capture" --state "$state" --mode "$capture_mode" -- \
        bash "$package/run.sh" "${args[@]}"
fi
exec bash "$package/run.sh" "${args[@]}"
