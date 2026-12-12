# Building and developing NSMBWiicompiled

This page is for building the port from source and working on it. For upstream releases see the [README](../README.md). Experimental fork builds require your own disc and local compilation.

The game's PowerPC code is translated ahead of time into C++ by [WiiCompiled](https://github.com/patchzyy/Wiicompiled)'s translator, compiled natively, and rendered through [aurora](https://github.com/encounter/aurora). [`docs/MASTER_PLAN.md`](MASTER_PLAN.md) is the full plan and dated progress log; [`docs/issues.md`](issues.md) lists every bug fixed (Symptom / Root cause / Fix / Scope); [`CLAUDE.md`](../CLAUDE.md) has the working norms and the most useful debugging notes.

## Regional Linux source builds

The integrated fork provides eight disc-revision targets. See [regional verification](REGIONAL_SUPPORT.md) for evidence and limitations. A local build uses your original game files; never commit or redistribute disc images, extracted data, generated game code, compiled game libraries or saves. Use a normal user account, not root. The build may take substantial disk space and time.

Install the Linux prerequisites in [Native Linux / AppImage](#native-linux--appimage-experimental), Clang/LLVM, CMake 3.25+, Ninja, Python 3, Git, curl and the .NET 8 SDK. First-time dependency downloads require network access. An optional initial CMake cache for an independently prepared offline dependency directory is `projects/nsmbw/tools/offline_cache.cmake`; set `NSMBW_OFFLINE_DEPS` before using it. From the repository root, prepare the pinned community map and extractor (only P1 does not need the map):

```bash
mkdir -p NSMBW-Maps .nsmbw-local/tools/nodtool
# If a map already exists, verify its hash instead of replacing it.
if [ ! -f NSMBW-Maps/address-map.txt ]; then
  curl -fL https://raw.githubusercontent.com/NSMBW-Community/NSMBW-Maps/e681c0654b4965cd32847274347efbe2fe34c6b4/address-map.txt \
    -o NSMBW-Maps/address-map.txt
fi
test "$(git hash-object NSMBW-Maps/address-map.txt)" = e93c976f9d99ee213f64d2f271aa28d7579fccac
# Stop if the preceding verification fails; do not use an unverified map.
cmake "-DOUT=$PWD/.nsmbw-local/tools/nodtool" -P projects/nsmbw/linux/fetch_nodtool.cmake
export NSMBW_OFFLINE_NODTOOL_DIR="$PWD/.nsmbw-local/tools/nodtool"
export CMAKE_BUILD_PARALLEL_LEVEL=2
```

The driver accepts an ISO, WBFS, RVZ or an extracted partition containing `sys/` and `files/` (or its parent containing `DATA/`). The same applies to its reference-disc options. Extract ZIP and 7z containers first. Temporary extractions are removed after the build, and the launcher separately caches image imports. No ISO conversion is needed for RVZ.

| Target | Reference inputs | Additional local-build flags |
| --- | --- | --- |
| `P1` | None | None |
| `E1`, `E2`, `P2`, `J2` | P1 (`--pal-disc`) | None |
| `J1` | P1 (`--pal-disc`) | `--experimental-j1` |
| `K` | P1 and P2 (`--pal-disc`, `--p2-disc`) | `--experimental-k` |
| `W` | P1, P2 and K (`--pal-disc`, `--p2-disc`, `--k-disc`) | `--experimental-w` |

P1 may be reused if its reference code has already been imported and verified. Build from the repository root, replacing example paths with your own files:

```bash
# P1 (existing PAL target)
python3 projects/nsmbw/tools/build_from_disc_linux.py "/path/to/P1.wbfs" \
  --version P1 --isa v2 --threads 2
# E2, E1, P2 or J2: substitute both the file path and target
python3 projects/nsmbw/tools/build_from_disc_linux.py "/path/to/E2.wbfs" \
  --version E2 --pal-disc "/path/to/P1.wbfs" --isa v2 --threads 2
# J1, directly from an RVZ
python3 projects/nsmbw/tools/build_from_disc_linux.py "/path/to/J1.rvz" \
  --version J1 --pal-disc "/path/to/P1.wbfs" --experimental-j1 --isa v3 --threads 2
# Korea
python3 projects/nsmbw/tools/build_from_disc_linux.py "/path/to/K.wbfs" \
  --version K --pal-disc "/path/to/P1.wbfs" --p2-disc "/path/to/P2.wbfs" \
  --experimental-k --isa v3 --threads 2
# Asia/Taiwan
python3 projects/nsmbw/tools/build_from_disc_linux.py "/path/to/W.wbfs" \
  --version W --pal-disc "/path/to/P1.wbfs" --p2-disc "/path/to/P2.wbfs" \
  --k-disc "/path/to/K.wbfs" --experimental-w --isa v3 --threads 2
```

`v3` requires full x86-64-v3 CPU support; `v2` is the compatibility target. The new regional development builds were smoke-tested on v3; see the regional evidence for limits on v2 and Windows. Use the resulting per-target build directory and a separate XDG data profile, for example:

```bash
XDG_DATA_HOME="$HOME/nsmbw-tests/J1" \
  ./build-linux-nsmbw-J1-v3/NSMBWCompiled --disc "/path/to/J1.rvz"
```

The root `build_nsmbw_linux.sh` remains the single-disc E2 candidate helper. It is **not** the universal regional driver; the explicit reference-verified E2 path above is preferred for contribution verification. Do not bypass the experimental packaging safeguards. The additional targets are for local builds, and publishing this source does not constitute an upstream binary release.

## How this differs from decompilation

- **Recompilation is the deliverable.** WiiCompiled's translator pipeline (PowerPC decode → IR/SSA lift → C++ emit → native compile) produces the actual playable build.
- **[NSMBW-Decomp](https://github.com/NSMBW-Community/NSMBW-Decomp) is reference material, not the goal.** Its symbol maps and verified source are used as ground truth to make the recompilation correct; this project isn't trying to extend or finish that decomp itself.

## Repository layout

| Path | What it is |
| --- | --- |
| `translator/` | The game-agnostic PowerPC → C++ translator (decoder, IR/SSA lifter, emitter), from WiiCompiled; NSMBW added the multi-module shard emitter |
| `runtime/` | Shared runtime: HLE implementations of Wii SDK calls (GX, OS, audio, input, DVD, etc.) plus NSMBW-specific product code (`runtime/src/product/`). NSMBW-only branches are `#ifdef MKW_RUNTIME_PRODUCT_NSMBW` |
| `aurora-main/` | Vendored [aurora](https://github.com/encounter/aurora): GX-to-modern-GPU (D3D12/Vulkan via Dawn/WebGPU) compatibility layer |
| `projects/nsmbw/` | NSMBW's manifest (`nsmbw.yml`), per-REL manifests (`nsmbw-d_*.yml`, linked by `modules.txt`), `function_map.txt` (real NSMBW addresses; also seeds translation), native overrides (`native/*.cpp`, each commented with the evidence for its binding; files ending `_diag.cpp` are diagnostics, not fixes), and `tools/` (run, screenshot, packaging and asset scripts) |
| `projects/mkwii/` | The original Mario Kart Wii project this was forked alongside, kept for reference |
| `docs/` | This page, the plan and progress log, the issues index |

## Building

Prerequisites (from `translator/README.md`): .NET 8 SDK, CMake ≥ 3.16, Ninja, Clang/LLVM (LLVM-MinGW targeting `x86-64-v3` is the tested path; MSVC is not), and a checkout of NSMBW-Decomp *inside* this directory (`NSMBW-Decomp/`, gitignored) holding `original/wiimj2d.dol` and the four `original/*.rel` files from your own dump. The manifests read `NSMBW-Decomp/original/`.

The following is the original manual translation and build procedure. For automated Linux builds, see [regional Linux source builds](#regional-linux-source-builds) or the [E2 root build helper](#usa-revision-2-e2--experimental-contribution). From the repo root:

```bash
# 1. Translate main.dol (start = the DOL entry point) and each REL (start = its _prolog).
dotnet run --project translator/src/Translator.Cli -- translate-recursive 0x80004050 \
  --project projects/nsmbw/nsmbw.yml --outdir build/nsmbw/functions \
  --output-metadata build/nsmbw/base_translation_output.json --threads 8
# repeat per REL with --project projects/nsmbw/nsmbw-<rel>.yml,
# --outdir build/nsmbw-<rel>/functions, --output-metadata build/nsmbw-<rel>/base_translation_output.json

# 2. One combined data initialiser for main.dol + all four RELs.
dotnet run --project translator/src/Translator.Cli -- generate-nsmbw-data-init \
  --project projects/nsmbw/nsmbw.yml \
  --rel-projects projects/nsmbw/nsmbw-d_basesNP.yml,projects/nsmbw/nsmbw-d_en_bossNP.yml,projects/nsmbw/nsmbw-d_enemiesNP.yml,projects/nsmbw/nsmbw-d_profileNP.yml

# 3. Build-shard manifest. Rerun whenever a PPC_NATIVE_OVERRIDE is added or removed under
#    projects/nsmbw/native/, or the build crashes with missing_target at that address.
dotnet run --project translator/src/Translator.Cli -- emit-nsmbw-build-shards \
  --project projects/nsmbw/nsmbw.yml --modules-file projects/nsmbw/modules.txt \
  --native-source-dir projects/nsmbw/native

# 4. Configure once, then build.
cmake -S runtime -B build_nsmbw -G Ninja -DCMAKE_BUILD_TYPE=Release -DMKW_BUILD_NSMBW=ON \
  -DCMAKE_C_COMPILER=clang -DCMAKE_CXX_COMPILER=clang++   # LLVM-MinGW on PATH
cmake --build build_nsmbw --target NSMBWCompiled
```

Step 1 also has to be re-run when a guest function that is only reachable through a function pointer is added to `function_map.txt` (symptom: `missing_target - guest address 0x... was called but is not translated`).

A dev build (`build_nsmbw`) has a console and no first-launch setup: set `dvd_root` in `%LOCALAPPDATA%\WiiCompiled\Config.toml` to an extracted disc. Run it with the helper, which captures the stderr log and periodic window screenshots:

```powershell
.\projects\nsmbw\tools\run_nsmbw.ps1 -Tag test -Seconds 120 -ShotEvery 10 -EnvVars @('NSMBW_AUTO_PRESS_SELFTEST=1')
```

Output lands in `build_nsmbw\nsmbw_test.err.log` and `build_nsmbw\shots\`. Scene changes appear as `createRoot(profile=0x..)` lines (0 BOOT, 3 world map, 5 title *and* levels, 6/7 course-in, 8 cutscene, 10 file select). The NAND save (`%LOCALAPPDATA%\WiiCompiled\NAND\title\00010004\534d4e50\wiimj2d.sav`) is kept between runs, so a started file resumes at the world map; `NSMBW_RESET_SAVE=1` deletes it at launch. With the self-test presses on, a resumed save gets from boot to 1-1 in about 30 seconds.

## Packaging

### Native Linux / AppImage (experimental)

The native target requires Linux x86-64, Clang, CMake 3.25+, Ninja, .NET 8,
Python 3 and the development packages for SDL's X11/Wayland and audio backends.
On Ubuntu 24.04:

```bash
sudo apt-get install clang cmake ninja-build pkg-config libasound2-dev libpulse-dev \
  libx11-dev libxext-dev libxrandr-dev libxcursor-dev libxi-dev libxfixes-dev \
  libxss-dev libxtst-dev libwayland-dev libxkbcommon-dev libegl1-mesa-dev \
  libgl1-mesa-dev libudev-dev libfreetype-dev libpng-dev zlib1g-dev file
```

For a clean native build, the Linux driver automates the existing translator
and CMake steps. See [regional Linux source builds](#regional-linux-source-builds) for all eight targets and direct image input. Install the .NET 8 SDK (check `dotnet --list-sdks`); the build
also needs network access for NuGet and the native dependencies on the first
run. Extract your own disc's data partition with Dolphin or nodtool first.
Pass the folder containing `sys/` and `files/`, or its parent containing `DATA/`.

```bash
# PAL rev 1 (SMNP01): compatible x86-64-v2 build, suitable for older CPUs
python3 projects/nsmbw/tools/build_from_disc_linux.py "/path/to/PAL/DATA" --version P1 --isa v2
./build-linux-nsmbw-P1-v2/NSMBWCompiled --disc "/path/to/PAL/DATA"

# USA rev 1 (SMNE01): requires PAL reference code and the community address map
# Place the existing community address-map.txt in NSMBW-Maps/address-map.txt.
python3 projects/nsmbw/tools/build_from_disc_linux.py "/path/to/USA/DATA" --version E1 \
  --pal-disc "/path/to/PAL/DATA" --isa v2
./build-linux-nsmbw-E1-v2/NSMBWCompiled --disc "/path/to/USA/DATA"
```

The driver validates the disc ID/revision, extracts the DOL and four RELs with
the existing unpacking tool, refuses to overwrite different reference code,
passes all four REL manifests to each translation for cross-module relocation,
and generates the combined data initializer and shard manifest. The USA mapping
step uses the existing PAL code (or `--pal-disc`) and
`NSMBW-Maps/address-map.txt`. It keeps P1/E1 generated code separate and defaults
to v2. Use `--isa v3` on AVX2/FMA-capable systems, `--threads 2` on low-memory
systems, `--translate-only` to stop before native compilation, or `--build-dir`
to set a custom build directory. To rebuild after host-only C++ changes, use
the existing CMake helper directly with the same version and ISA. Keep disc
files and generated game code local; do not add them to Git.

### USA revision 2 (E2) — experimental contribution

E2 is a **development target**, not a supported release yet. P1/E1 remain separate targets. Both launchers detect the disc revision and require its exact game library. Linux E2 gameplay has been demonstrated; both Windows v2 and v3 candidates cross-compiled but have not been run on Windows. See [regional verification](REGIONAL_SUPPORT.md).

For Ubuntu/Debian x86-64, the root helper manages local dependencies, disc extraction, translation and compilation:

```bash
bash build_nsmbw_linux.sh --isa v2 "/path/to/own-rev2.wbfs"
# Or choose v3 (full x86-64-v3 support) or both.
# For runtime-only edits with matching generated outputs:
bash build_nsmbw_linux.sh --isa v2 --reuse-translated "/path/to/own-rev2.wbfs"
```

The helper also accepts an ISO, RVZ or extracted DATA folder, uses vendor SDL3 3.4.4 static PIC, and keeps separate ISA build directories. `--use-installed-tools` skips the system-package installer; `--no-launch` skips launching. Use a separate test data directory and back up existing saves (E1 and E2 share the USA title ID). Windows requires a supported graphics driver and the [Microsoft Visual C++ v14 x64 runtime](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist/).

The lower-level steps remain available:

```bash
# Optional: inspect/stage only, without .NET or the PAL reference.
python3 projects/nsmbw/tools/build_from_disc_linux.py /path/to/USA-rev2/DATA \
  --version E2 --import-only
# Optional: structural audit + isolated UNVERIFIED candidate tables, no PAL/.NET.
# Requires the community map described below.
python3 projects/nsmbw/tools/build_from_disc_linux.py /path/to/USA-rev2/DATA \
  --version E2 --prepare-e2
# Private native boot testing with your E2 disc and the community map.
python3 projects/nsmbw/tools/build_from_disc_linux.py /path/to/USA-rev2/DATA \
  --version E2 --experimental-e2 --isa v2
./build-linux-nsmbw-E2-candidate-v2/NSMBWCompiled --disc /path/to/USA-rev2/DATA

# Run the PAL reference comparison and build through the regular path.
python3 projects/nsmbw/tools/build_from_disc_linux.py /path/to/USA-rev2/DATA \
  --version E2 --pal-disc /path/to/PAL-rev1/DATA --isa v2
```

Use the [community NSMBW-Maps address-map.txt](https://github.com/NSMBW-Community/NSMBW-Maps/blob/master/address-map.txt)
with P1, E1 and E2 entries (E2 extends E1). The generator composes both range
sets before emitting the compile-time P1-to-E2 map. A bounded E2-only overlay
corrects the `d_basesNP` BSS displacement, without editing the external map
or changing P1/E1 mappings. The E2 generator checks the original REL section
and all 13 currently affected native data references against relocation
operands. See [mapping evidence](E2_SUPPORT.md#mapping-verification). The E2 driver validates
the DOL entry/SDA bases and each REL's prolog offset, fix size, BSS size and
aligned resident length against the supplied revision's measured layout. The
mapping comparison still requires the original P1 reference. `--prepare-e2`
checks REL imports/relocations and boot constructor targets, then writes
`function_map.candidate.txt` and `generated_nsmbw-E2-candidate/` separately
from the normal build inputs. With `--experimental-e2`, the driver translates
those candidate inputs and selects them explicitly in CMake. Add
`--translate-only` to generate all five translation outputs, the combined
initializer, runtime config and shards without compiling C++. The candidate
build carries a marker that makes the normal Linux and Windows packaging paths reject experimental E2 outputs. Normal E2
builds still run the PAL reference comparison, which reports exact raw word
matches, differences and unavailable words without proving semantic
equivalence. E2 saves use the USA
Wii title ID, as E1 does; back up existing saves before testing. See [regional verification](REGIONAL_SUPPORT.md) for evidence and limitations.

For manual builds, the generated initializer assembly selects ELF or COFF using the target compiler, so the same generated blobs can be used on Linux or Windows. Put the generated runtime header where
the shared runtime includes it:

```bash
mkdir -p generated_nsmbw/generated
cp generated_nsmbw/RuntimeConfig.h generated_nsmbw/generated/RuntimeConfig.h
bash projects/nsmbw/tools/build_nsmbw_linux.sh
```

The helper builds NSMBW only, without requiring Mario Kart Wii translations.
Its first argument is the build directory; remaining arguments go to CMake.
Use `-DMKW_HOST_ISA=v2` in a separate directory for a compatibility build, or
`-DNSMBW_GAME_VERSION=E1` after generating the USA version's translations.
Copy the game libraries you want to ship into one build directory before packaging.

```bash
./build-linux-nsmbw/NSMBWCompiled --disc "/path/to/game.wbfs"
```

Open the AppImage, select **Disc image...** and choose your ISO, RVZ or WBFS.
The bundled nodtool extracts the data partition once. Setup checks the region,
revision and available game library before saving the disc location. You can also
select **Extracted folder...**. Optionally install a Dolphin HD texture pack, then
press **Play**. Later launches use the saved copy. Hold Shift at launch or pass
`--setup` to reopen setup.

`--disc` takes an image or an extracted folder. For unattended setup use
`NSMBW_SETUP_IMAGE`, `NSMBW_SETUP_FOLDER` or `NSMBW_SETUP_TEXTURES`.
`NSMBW_SETUP_SHOW=1` forces the window.

Saves, settings and controls use `$XDG_DATA_HOME/WiiCompiled`, defaulting to
`~/.local/share/WiiCompiled`. New image imports are cached in `discs/images/` using a receipt keyed by the source path, size and modification time. Existing extracted folders can still be selected directly.
Logs, caches and HD textures are in `nsmbw_data/` under that directory.
The existing `portable.txt` mode also works for a writable unpacked installation;
do not put that marker inside an AppImage.

For a local comparison, keep the existing profile and use a new XDG data directory. The testing-only packager can stage local v2 and v3 outputs. Keep the launch helper, checksum manifest and all parts beside each other. A copied profile includes settings, controls and the USA save. It excludes shader caches, so seed both runs equivalently when comparing performance.

```bash
bash launch_nsmbw_linux.sh --isa v2 --disc "/path/to/own-rev2.wbfs" \
  --copy-profile "$HOME/.local/share" --profile "$HOME/nsmbw-e2-test" \
  --capture "$HOME/nsmbw-e2-test.zip" --capture-mode full
```

Use `--capture-mode light` for aggregate pacing and `--capture-mode audio` or `graphics` to focus on those subsystems. Full capture records guest frames, presentation and VI retraces. A crash capture records the error and the recent guest timing events. Review captures before sharing them. The playtest package is built locally from the developer's own disc and is excluded from the upstream source export.

Pass both `--from-ns` and `--to-ns` to `summarize_present_trace.py` to measure a fixed interval of the trace. `observation` reports cadence over the entire window and the gaps at its edges. The interval and phase distributions use complete presentation intervals within that window.

Install the x86-64 `linuxdeploy` AppImage and its `appimage` output plugin from
[linuxdeploy](https://github.com/linuxdeploy/linuxdeploy/releases) and
[linuxdeploy-plugin-appimage](https://github.com/linuxdeploy/linuxdeploy-plugin-appimage/releases).
Make both executable and put them on PATH, with the plugin named
`linuxdeploy-plugin-appimage`. Then:

```bash
python3 projects/nsmbw/tools/package_nsmbw_linux.py build-linux-nsmbw
```

The result is `dist/NSMBWCompiled-x86_64.AppImage`. The package includes only the
launcher, nodtool, selected game libraries, runtime seeds, bootstrap files and licenses;
it does not copy an extracted disc, texture pack, save or `portable.txt`.
`--appdir-only` stages the files for inspection without bundling dependencies.
Build on the oldest distribution you intend to support; bundling does not remove
the minimum glibc requirement. Test outside the source tree on a machine with
Vulkan drivers installed.

The launcher and packaging checks do not need a game disc:

```bash
cmake -S runtime/tests/linux -B build-linux-tests -G Ninja \
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_C_COMPILER=clang -DCMAKE_CXX_COMPILER=clang++
cmake --build build-linux-tests --parallel 4
ctest --test-dir build-linux-tests --output-on-failure
python3 projects/nsmbw/tools/test_linux_launcher.py build-linux-tests
python3 projects/nsmbw/tools/test_run_nsmbw_linux.py
```

These checks compile the launcher and product entry point, then exercise setup,
library loading, AppDir staging and the run harness with temporary fixtures. They
do not verify gameplay or graphics.

A smoke run against a real build is scripted like the Windows `run_nsmbw.ps1`
(script by LeRatierBretonnien, [#17](https://github.com/ral1009/NSMBWiicompiled/pull/17)):

```bash
python3 projects/nsmbw/tools/run_nsmbw_linux.py --build-dir build-linux-nsmbw \
  --tag smoke --seconds 120 --shot-every 10 --env NSMBW_LOG_STATE_CHANGES=1
```

It writes `nsmbw_smoke.err.log` and best-effort screenshots to the build directory. Scene changes are printed as `[scene] profile=0x.. NAME`. A run that reaches its time limit exits 0; a launcher that exits early passes its exit code through. `--launcher <path>` targets a portable copy. The harness is tested without a game by `test_run_nsmbw_linux.py`.

For a network-free core test run, use the vendored libco and toml11 only:

```bash
cmake -S runtime/tests/linux -B build-linux-core-tests -G Ninja \
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_C_COMPILER=clang -DCMAKE_CXX_COMPILER=clang++ \
  -DNSMBW_LINUX_CORE_TESTS_ONLY=ON
cmake --build build-linux-core-tests --parallel 4
ctest --test-dir build-linux-core-tests --output-on-failure
```

This exercises the fiber stack, memory fault handler, XDG/config paths, build
driver orchestration (mocked translator calls), and binary embed expansion. It
is not a replacement for the launcher, actual translation or gameplay tests.

### Windows package

```powershell
.\projects\nsmbw\tools\package_nsmbw.ps1
```

This writes `dist\NSMBWCompiled-v<version>-<commit>.zip` from the release build (`build_release\`, configured with `-DNSMBW_RELEASE=ON`). The version is set in one place, `NSMBW_VERSION_DOT` in `runtime/cmake/NsmbwProduct.cmake` (exe version resource, the launcher's update check, and the zip name; `package_nsmbw.ps1` reads it, `-Version` overrides). Tag the GitHub release `v<version>`: the launcher compares that tag with its own version (`nsmbw_launcher_update.cpp`; `NSMBW_NO_UPDATE_CHECK=1` turns it off, `NSMBW_UPDATE_URL=<url or file>` points it elsewhere, `projects/nsmbw/tools/test_launcher_update.cpp` tests it). A newer release gets a prompt before the game loads (`nsmbw_launcher_update_prompt.cpp`), which downloads and verifies the new zip into `update\`, installs it (`nsmbw_launcher_update_install.cpp`; only files in the zip are replaced, the old ones kept as `.old` until the next start) and restarts; installs are tested by `projects/nsmbw/tools/test_update_install.ps1`, and the prompt and download by `projects/nsmbw/tools/test_update_prompt.ps1` (it starts `update_test_server.py`). The zip holds everything the exe loads from its own folder:
- `NSMBWCompiled.exe`
- the DLLs it imports that Windows doesn't ship: SDL3, Dawn, the two DirectX shader compiler DLLs, libc++, libunwind, libpng and zlib
- `dsp_coef.bin` (the audio mixer's resampling table), `initial_pipeline_cache.db` (the starting shader list), `initial_texture_preload.txt` (which HD-pack files each scene loads, so they are loaded before the scene fades in), `DolphinTool.exe` and its licenses
- `wii_bootstrap\`, the files a fresh emulated NAND is seeded with
- `PLAYING.txt`, setup instructions for the player

On first launch the launcher shows a setup window (`runtime/src/product/nsmbw_launcher_setup.cpp`; all builds since 2026-11-14): the disc (a disc image, extracted using the bundled extractor (nodtool for WBFS/ISO in the E2 candidate, DolphinTool for existing packages/formats), or a previously extracted folder), an optional HD texture pack, and a placeholder for Riivolution mods. The disc ID in `sys\boot.bin` chooses the game DLL; a disc this build has no matching DLL for is named and refused. It reopens when Shift is held while starting the game. `NSMBW_SETUP_IMAGE=<rvz>`, `NSMBW_SETUP_FOLDER=<folder>` and `NSMBW_SETUP_TEXTURES=<dir>` script it, and `NSMBW_SETUP_SHOW=1` forces the window. Release builds have no console window and log to `nsmbw_data\NSMBWCompiled.log`, and they need a D3D12 or Vulkan GPU. Since 2026-11-14 the game is a DLL, `NSMBWCompiled-P1.dll` (P1 = PAL rev 1), and `NSMBWCompiled.exe` is a small launcher (`runtime/src/product/nsmbw_launcher.cpp`) that checks the CPU, loads the right DLL and calls its `NsmbwGameMain()`. Building the `NSMBWCompiled` target builds both. The main DLL needs an AVX2 CPU (it targets `x86-64-v3`); the compat DLL below removes that requirement. To profile, resolve against the DLL (`resolve_profile.py`'s default), not the exe. `package_nsmbw.ps1 -Private` builds the developer's own no-setup folder instead, which contains the game and must never be shared.

### Other game versions (USA rev 1, "E1")

The upstream E1 implementation has reached title, map and levels (see [issues log](issues.md)); the fork maintainer has also reported full-game Linux verification (see [regional verification](REGIONAL_SUPPORT.md)). Every guest address in the C++ is written as a PAL address; `runtime/include/nsmbw_va.h` maps them for another version. Steps, from the repo root (Python with `-I`; the USA disc extracted with Dolphin):

```
python -I projects/nsmbw/tools/unpack_game_code.py <extracted USA disc> NSMBW-Versions/E1
python -I projects/nsmbw/tools/map_function_map.py E1 NSMBW-Versions/E1 NSMBW-Versions/E1/function_map.txt --prove
python -I projects/nsmbw/tools/va_codemod.py --check        # every address routed (0 files would change)
python -I projects/nsmbw/tools/gen_version_tables.py E1      # writes generated_nsmbw-E1/
```

Then translate with the generated projects (`generated_nsmbw-E1/projects/*.yml`, outputs `build/nsmbw-E1*`): `translate-recursive 0x80004050` for `nsmbw.yml`; for each REL its `_prolog` (USA: d_profileNP 0x807684C0, d_basesNP 0x8076D680, d_enemiesNP 0x809A2CC0, d_en_bossNP 0x80B1C940) with `--rel-projects` listing all four. Then `generate-nsmbw-data-init ... --out generated_nsmbw-E1/data_sections_init.cpp --runtime-config-out generated_nsmbw-E1/RuntimeConfig.h` (copy that header into `generated_nsmbw-E1/generated/`), `emit-nsmbw-build-shards --project generated_nsmbw-E1/projects/nsmbw.yml --modules-file generated_nsmbw-E1/projects/modules.txt --native-source-dir generated_nsmbw-E1/native_scan --out generated_nsmbw-E1/build_shards`, and configure `build_nsmbw-E1` with `-DNSMBW_GAME_VERSION=E1`. Re-run `gen_version_tables.py` after changing overrides. `run_nsmbw.ps1 -BuildDir build_nsmbw-E1` runs it (give that folder a `portable.txt`).

When adding a guest address to C++: write the PAL value, run `va_codemod.py`. In shared runtime files outside `projects/nsmbw/native` and `runtime/src/product`, wrap it with `NSMBW_VA(...)` by hand. A literal that is not an address gets `// nsmbw-va: not an address`.

### CPUs without AVX2 (the compat DLL)

`-DMKW_HOST_ISA=v2` builds the same game, as `NSMBWCompiled-P1-compat.dll`, for `x86-64-v2` (SSE4.2: Intel Nehalem 2008+, AMD Bulldozer 2011+) instead of `x86-64-v3`. Configure it in its own folder with the same options as the build it pairs with, plus that flag: `build_release_compat\` next to `build_release\`, or `build_compat\` next to `build_nsmbw\`:

```
cmake -S runtime -B build_release_compat -G Ninja -DCMAKE_BUILD_TYPE=Release -DMKW_BUILD_NSMBW=ON -DNSMBW_RELEASE=ON -DMKW_HOST_ISA=v2 -DCMAKE_C_COMPILER=clang -DCMAKE_CXX_COMPILER=clang++
cmake --build build_release_compat --target NSMBWCompiled
```

The USA game has its own compat folder, `build_release_compat-E1\`: the same line plus `-DNSMBW_GAME_VERSION=E1` (it makes `NSMBWCompiled-E1-compat.dll`, which `package_nsmbw.ps1` also ships).

`package_nsmbw.ps1` also copies the USA game, `NSMBWCompiled-E1.dll`, from `build_release-E1\` (configured like `build_release\` plus `-DNSMBW_GAME_VERSION=E1`; `-UsaBuildDir` to override) and warns when it is missing. It copies `NSMBWCompiled-P1-compat.dll` into the package when it finds it, and warns when it doesn't or when the two DLLs were built more than an hour apart. Players never choose: on a CPU without AVX2 the launcher loads the compat DLL instead of the main one (`nsmbw_launcher.cpp`, using `MkwHostCpuMeetsLevel` from `runtime/src/host_cpu_baseline.cpp`). `MKW_FORCE_UNSUPPORTED_CPU=1` makes the launcher treat the CPU as lacking AVX2. (Before 2026-11-14 the compat build was a second exe that the main exe started; that hand-off is gone.)

The compat exe computes the same float results. PowerPC's fused multiply-add (one rounding) is emulated exactly with SSE2 (`runtime/include/isa/ppc_isa_fma_compat.h`), not as a multiply followed by an add, which rounds twice. `projects/nsmbw/tools/test_fma_compat.cpp` checks it bit for bit against the FMA instruction (build line at its top; needs an FMA CPU). Double-precision multiply-adds call the C library's exact software `fma` in that build.

Test a package from a folder **outside** this repo. When a file is missing next to the exe, the runtime looks for it in `runtime/assets/` by walking up from the working directory, so inside the checkout a missing file goes unnoticed.

## Where the features live

- **Options menu** (`runtime/src/product/nsmbw_options_menu.cpp`, `nsmbw_menu_draw.cpp`, `nsmbw_menu_art.cpp`): drawn with the game's own window, buttons, cursor, fonts and sounds, read from the player's disc. F10 opens it; Shift+F10 opens the older ImGui settings bar.
- **Options button** in the pause and world-map menus: the layouts are patched from the player's disc at startup (`runtime/src/product/nsmbw_layout_patch.cpp`) and the game code that counts buttons is overridden (`projects/nsmbw/native/nsmbw_pause_options.cpp`, `nsmbw_map_options.cpp`).
- **Exit** in uncleared courses: `projects/nsmbw/native/nsmbw_pause_exit.cpp`. **Full save** from the world map: `nsmbw_wm_full_save.cpp`.
- **Category volumes**: `projects/nsmbw/native/nsmbw_sound_volumes.cpp`.
- **Controls**: per-context action bindings in `runtime/src/product/nsmbw_controls.cpp`, saved to `%LOCALAPPDATA%\WiiCompiled\nsmbw_controls.ini`. `NSMBW_LEGACY_PAD_MAPPING=1` restores the old fixed table.
- **Button prompts**: [Kenney's Input Prompts](https://kenney.nl/assets/input-prompts) (CC0), built into the executable (`runtime/src/product/nsmbw_button_glyphs.cpp`, generated from `projects/nsmbw/tools/nsmbw_button_glyphs.cpp.in` by `gen_button_glyphs.py`). Keyboard keys with long names are drawn as symbol keycaps (`projects/nsmbw/tools/draw_key_icons.py`). `NSMBW_GLYPH_TEST=xbox|playstation|switch|keyboard` pins a set; `NSMBW_LOG_GLYPHS=1` logs each change.
- **HD texture packs**: aurora's Dolphin-compatible replacement (`aurora-main/lib/gfx/texture_replacement.cpp`). By hand: copy the pack's `SMN` folder into `nsmbw_data\texture_replacements\` next to the exe and turn the option on, or set `texture_replacements = true` under `[video]` in Config.toml.

## Debugging notes worth knowing before touching this code

Three bug classes account for almost every fix so far (full write-ups in `CLAUDE.md`):

- **Dead override at MKW's address.** An SDK function is natively overridden at *Mario Kart Wii's* address in the shared runtime, so it's silently dead for NSMBW. Symptoms look like rendering/logic bugs, but the function ran as translated code with no host-side effect. Check `projects/nsmbw/function_map.txt` for NSMBW's real addresses before suspecting the host implementation.
- **Inlined leaf.** The translator inlines small leaf functions into their callers, which bypasses a native override bound at that leaf's address. If a bound function's HLE never logs a call, check the generated shards for `inline leaf 0x<addr>`; handle the effect at a level the translator can't inline away (an SPR write, an MMIO register).
- **Override drops guest-side bookkeeping.** A native override replaces an SDK function *including* its stores to guest globals that other, still-translated SDK code reads later (`GXBeginDisplayList`, `GXLoadTexObj`). Read the translated body before binding and mirror those stores.

All diagnostics are off unless their environment variable is set. `CLAUDE.md` has the complete list; the most used:

| Variable | Shows |
| --- | --- |
| `NSMBW_LOG_STATE_CHANGES=1` | every scene state-machine transition by name (`dScGameSetup_c::StateID_...`) |
| `NSMBW_LOG_IDLE_THREADS=1` | thread states when the scheduler idles, plus the sleeping thread's call chain |
| `NSMBW_LOG_DRAW_TEXGEN=<profile>` (+ `_TICK=<min VI tick>`, `_MINVP=<min viewport height>`, `_MAX=<draws>`) | per draw: VI tick, bound texture, texgen, TEV, blend, alpha test, fog, cull, projection, viewport/scissor, SU scale |
| `NSMBW_LOG_TEXFMT=<profile>` | each `GXLoadTexObj` (format, size, filter) interleaved with raw draws |
| `NSMBW_DUMP_TEXTURES=<dir>` (+ `NSMBW_DUMP_TEXTURES_SCENE=<profile>`) | decoded textures as PPM/PGM (`projects/nsmbw/tools/ppm2png.ps1` converts) |
| `NSMBW_LOG_INTERP=1` | presented vs real FPS, frame pacing, game-thread spare time |
| `AURORA_GPU_TIMING=1` | GPU time per render pass every 2 s |
| `AURORA_LOG_TEXTURE_STATS=1` | live GPU textures and texture-cache sizes every 2 s |
| `NSMBW_AUTO_PRESS_SELFTEST=1`, `NSMBW_AUTO_PRESS_TICKS=<n>` | synthesise a press every 60 ticks: A everywhere except the world map, where it taps right once and then presses 2 |
| `NSMBW_LOG_NAND=1` | every NAND `IOS_*` call with path, size and result |
| `NSMBW_LOG_INPUT=1` | each change in the keyboard sample handed to `KPADRead` |
| `NSMBW_LOG_OPTIONS_MENU=1`, `NSMBW_FIRST_LAUNCH_OPTIONS=1` | options menu opens / closes; force the first-launch open |
| `NSMBW_SHOW_BOOT_SCREENS=1` | keep the Wii Remote strap and controller screens at boot |

For frame profiling, set `AURORA_LOG_PRESENT_TIMES=1`, `AURORA_LOG_STAGING_WAIT=1` and `AURORA_LOG_WORKER_TIMING=1`. The current default uses cooperative staging waits and original static EFB bindings; `AURORA_STAGING_BUSY_POLL=1` restores the old wait for comparison, and `AURORA_REUSE_EFB_BIND_GROUPS=1` opts into experimental binding reuse. Leave both switches unset for the default. Use `summarize_present_trace.py` to compare matched scenes and settings; see [regional verification](REGIONAL_SUPPORT.md) for limits on performance claims.

`NSMBW_FRAME_WAIT_TIMING=1` enables experimental NSMBW guest timing while the producer waits for the graphics worker. `NSMBW_SKIP_FRAME_WAIT_TIMING=1` selects the baseline and takes precedence if both variables are set. Use matching profiles, cache state, API, driver, present mode, rendering settings and input. Compare guest cadence, presentation cadence, FIFO waits, retrace deadlines and audio debt for the same scene.

### Direct RVZ input and private Japanese revision 1 builds

The Linux launcher already imports RVZ, ISO and WBFS through bundled nodtool. The root
E2 helper now accepts RVZ too. The regional Python build driver accepts images directly
using the same pinned Linux nodtool (no conversion to ISO). Pass `--nodtool` with the
pinned binary, set `NSMBW_OFFLINE_NODTOOL_DIR` to its directory, or use the root helper's
`.nsmbw-local/tools/nodtool/nodtool`. Extract outer ZIP/7z archives first. Temporary disc
extractions are removed when the driver exits; the original image is not changed.

```bash
# Inspect/import genuine SMNJ01 revision 1 without translating.
python3 projects/nsmbw/tools/build_from_disc_linux.py "/path/to/Japan-rev1.rvz" \
  --version J1 --nodtool /path/to/nodtool --import-only
# Translate and build a local J1 native target (P1 original reference + pinned map required).
python3 projects/nsmbw/tools/build_from_disc_linux.py "/path/to/Japan-rev1.rvz" \
  --version J1 --nodtool /path/to/nodtool --pal-disc /path/to/PAL-rev1/DATA \
  --experimental-j1 --isa v3
```

Use a separate XDG test data directory: both Japanese revisions have the original
SMNJ NAND title identity. J1 has native Linux v3 smoke and maintainer-reported full-game verification; public packaging is still blocked pending further review.
The Windows setup prefers the pinned nodtool for RVZ if present, with its existing
DolphinTool fallback retained. Windows runtime behavior has not yet been tested.
