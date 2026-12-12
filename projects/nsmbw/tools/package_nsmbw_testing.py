#!/usr/bin/env python3
"""Stage a private E2 testing bundle from completed candidate builds."""

import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess
import tempfile
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[3]
MARKER = "NSMBW_EXPERIMENTAL_E2.txt"
RUNTIME = (
    MARKER, "dsp_coef.bin", "initial_pipeline_cache.db", "initial_texture_preload.txt",
    "nodtool-LICENSE",
)
LINUX_PRIVATE_LIBS = (
    "libpng16.so.16", "libz.so.1", "libfreetype.so.6", "libbz2.so.1.0",
    "libbrotlidec.so.1", "libbrotlicommon.so.1",
)
BUILD_SETTINGS = (
    "CMAKE_BUILD_TYPE", "CMAKE_GENERATOR", "CMAKE_POSITION_INDEPENDENT_CODE",
    "MKW_HOST_ISA", "NSMBW_GAME_VERSION", "NSMBW_EXPERIMENTAL_E2",
    "AURORA_SDL3_PROVIDER", "AURORA_SDL3_LINKAGE", "AURORA_SDL3_VERSION", "SDL_LIBUDEV",
    "AURORA_DAWN_PROVIDER", "AURORA_DAWN_LINKAGE", "AURORA_DAWN_VERSION",
    "AURORA_DAWN_PACKAGE_URL_HASH",
)


def write_build_configuration(build, dest):
    cache = build / "CMakeCache.txt"
    if not cache.is_file():
        return
    settings = {}
    for line in cache.read_text(encoding="utf-8").splitlines():
        key, separator, value = line.partition("=")
        if separator:
            settings[key.partition(":")[0]] = value
    version = ".".join(settings.get(f"CMAKE_CACHE_{part}_VERSION", "") for part in ("MAJOR", "MINOR", "PATCH"))
    lines = [f"CMAKE_VERSION={version}"]
    compiler = build / "CMakeFiles" / version / "CMakeCXXCompiler.cmake"
    if compiler.is_file():
        for line in compiler.read_text(encoding="utf-8").splitlines():
            for key in ("CMAKE_CXX_COMPILER_ID", "CMAKE_CXX_COMPILER_VERSION"):
                if line.startswith(f'set({key} "'):
                    value = line.split('"', 2)[1]
                    lines.append(f"{key}={value}")
    lines.extend(f"{name}={settings[name]}" for name in BUILD_SETTINGS if name in settings)
    (dest / "BUILD-CONFIGURATION.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_windows_launcher(root, isa):
    (root / f"run-{isa}.cmd").write_text(
        "@echo off\n"
        "setlocal DisableDelayedExpansion\n"
        f'pushd "%~dp0{isa}" || exit /b 1\n'
        "NSMBWCompiled.exe %*\n"
        'set "game_status=%ERRORLEVEL%"\n'
        "popd\n"
        "exit /b %game_status%\n",
        encoding="ascii",
        newline="\r\n",
    )


def stage(build, dest, isa, windows):
    launcher = "NSMBWCompiled.exe" if windows else "NSMBWCompiled"
    game = "NSMBWCompiled-E2" + ("-compat" if isa == "v2" else "") + (".dll" if windows else ".so")
    extractor = "nodtool.exe" if windows else "nodtool"
    if not (build / MARKER).is_file():
        raise ValueError(f"{build} lacks the experimental E2 marker")
    dest.mkdir()
    for name in (launcher, game, extractor, *RUNTIME):
        shutil.copy2(build / name, dest)
    shutil.copytree(build / "wii_bootstrap", dest / "wii_bootstrap")
    write_build_configuration(build, dest)
    if windows:
        for name in ("SDL3.dll", "webgpu_dawn.dll", "dxcompiler.dll", "dxil.dll",
                     "libc++.dll", "libunwind.dll", "libpng16.dll", "libz.dll"):
            if (build / name).is_file():
                shutil.copy2(build / name, dest)
        return

    with (dest / "dependency-check.txt").open("w") as evidence:
        for name in (launcher, game, extractor):
            target = dest / name
            if name != extractor:
                subprocess.run(["strip", "--strip-debug", target], check=True)
            evidence.write(f"\n{name}\n")
            evidence.flush()
            subprocess.run(["readelf", "-d", "-V", target], stdout=evidence, check=True)
        resolved = subprocess.check_output(["ldd", "-r", dest / game], text=True, stderr=subprocess.STDOUT)
        if "not found" in resolved or "undefined symbol" in resolved:
            raise ValueError(f"Unresolved game dependencies in {build}:\n{resolved}")
        evidence.write(resolved)
    lib = dest / "lib"
    lib.mkdir()
    for line in resolved.splitlines():
        name, _, detail = line.strip().partition(" => ")
        if name in LINUX_PRIVATE_LIBS:
            shutil.copy2(Path(detail.rsplit(" (", 1)[0]), lib / name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", required=True)
    parser.add_argument("--source-zip", type=Path, required=True)
    parser.add_argument("--v2", type=Path, required=True)
    parser.add_argument("--v3", type=Path)
    parser.add_argument("--windows", action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not args.windows and args.v3 is None:
        parser.error("both Linux builds are required")
    with args.source_zip.open("rb") as source:
        digest = hashlib.file_digest(source, "sha256").hexdigest()
    with tempfile.TemporaryDirectory(dir=args.output.resolve().parent) as work:
        root = Path(work) / f"NSMBWRecomp_{args.checkpoint}_Testing"
        root.mkdir()
        stage(args.v2.resolve(), root / "v2", "v2", args.windows)
        if args.v3 is not None:
            stage(args.v3.resolve(), root / "v3", "v3", args.windows)
        for name in ("LICENSE", "THIRD-PARTY-NOTICES.md"):
            shutil.copy2(ROOT / name, root)
        shutil.copy2(Path(__file__).with_name("summarize_present_trace.py"), root)
        variant = "v2 or v3" if args.v3 else "v2"
        if args.windows:
            write_windows_launcher(root, "v2")
            if args.v3 is not None:
                write_windows_launcher(root, "v3")
            launch = (
                f"Use a run-*.cmd script for {variant}, or open NSMBWCompiled.exe in that folder. "
                "Append --setup to open the launcher or --disc followed by your quoted image or DATA path. "
                "Install a current x64 graphics driver and the "
                "[Microsoft Visual C++ v14 x64 runtime]"
                "(https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist/)."
            )
        else:
            shutil.copy2(Path(__file__).with_name("profile_nsmbw_linux.py"), root)
            run = root / "run.sh"
            run.write_text(
                "#!/usr/bin/env bash\nset -euo pipefail\n"
                'base=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)\n'
                'case "${1:-v2}" in v2|v3) cpu=${1:-v2};; *) printf "%s\\n" "Choose v2 or v3" >&2; exit 2;; esac\n'
                'if (( $# )); then shift; fi\n'
                'cd -- "$base/$cpu"\n'
                'export LD_LIBRARY_PATH="$PWD/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"\n'
                'exec ./NSMBWCompiled "$@"\n',
                encoding="utf-8",
            )
            run.chmod(0o755)
            launch = (
                "Use bash run.sh v2 for compatibility or bash run.sh v3 on x86-64-v3 hardware. "
                "Append --setup to open the launcher or --disc followed by your quoted image or DATA path. "
                "See dependency-check.txt for the host ELF ABI, including glibc and libstdc++ versions. "
                "Install the Vulkan loader and driver, PipeWire and GBM libraries for your distro.\n\n"
                "Use the accompanying launch_nsmbw_linux.sh with the Linux SHA-256 manifest and archive parts "
                "to verify and extract this package, reuse an existing profile or make a private test copy. "
                "Add --capture timing.zip to that script for a performance recording."
            )
        (root / "TESTING.md").write_text(
            f"# {args.checkpoint} private E2 testing build\n\n"
            f"Companion source archive `{args.source_zip.name}`\n\n"
            f"Source SHA-256 `{digest}`\n\n"
            f"{launch}\n\n"
            "Each variant's BUILD-CONFIGURATION.txt records the compiler and dependency settings.\n\n"
            "Bring your own SMNE01 revision 2 WBFS, ISO or extracted DATA folder. "
            "The launcher stores imports separately from its saves. Use a separate test profile when comparing builds.\n\n"
            "The E2 candidate still requires the PAL reference comparison before release. "
            "Keep this package private.\n",
            encoding="utf-8",
        )
        with ZipFile(args.output, "x", compression=ZIP_DEFLATED, compresslevel=5) as archive:
            for path in sorted(root.rglob("*")):
                if path.is_file():
                    archive.write(path, path.relative_to(root.parent))
    with ZipFile(args.output) as archive:
        if bad := archive.testzip():
            raise SystemExit(f"ZIP integrity check failed for {bad}")


if __name__ == "__main__":
    main()
