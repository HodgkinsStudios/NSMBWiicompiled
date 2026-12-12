<p align="center">
  <img src="NSMBWRECOMPART.png" width="400" alt="New Super Mario Bros. Wiicompiled">
</p>

---

**New Super Mario Bros. Wii as a native PC game.** Play in high resolution, widescreen or ultrawide, at up to 240 fps, in any language your disc has, with keyboard or any gamepad, Dolphin HD texture packs, any character and up to four players. No emulator needed.

<p align="center">
  <img src="docs/images/hero.jpg" alt="The title screen in widescreen at high resolution" width="800">
</p>

**[Download the latest upstream release](https://github.com/ral1009/NSMBWiicompiled/releases/latest)**

> [!IMPORTANT]
> The upstream release described here contains no game assets: no levels, graphics, music or sound. You need your own copy of the game, dumped from the **PAL disc (SMNP01) or the USA disc (SMNE01), revision 1**. The development fork also supports building the additional revisions listed below from your own discs. Please do not request game files.

## Development fork status

This is **HodgkinsStudios' development fork** of [ral1009/NSMBWiicompiled](https://github.com/ral1009/NSMBWiicompiled), building on the original project and [RivierGrullon's native Linux contribution (#7)](https://github.com/ral1009/NSMBWiicompiled/pull/7). The integrated source is intended to support focused upstream contributions. The original credits, licensing and upstream release link remain unchanged.

> [!NOTE]
> This is a source-development branch, not an official upstream release. Build locally from your own legally dumped discs. No original disc images, extracted game data, generated translations, saves or locally compiled game libraries are distributed by this fork. Changes are being prepared for focused upstream review.

### Regional compatibility

| Region | Disc ID | Revision | Source target | Linux hardware playtest¹ |
| --- | --- | ---: | --- | --- |
| Europe (PAL) | `SMNP01` | 1 | `P1` (existing) | Pass |
| Europe (PAL) | `SMNP01` | 2 | `P2` | Pass |
| USA | `SMNE01` | 1 | `E1` (existing) | Pass |
| USA | `SMNE01` | 2 | `E2` | Pass |
| Japan | `SMNJ01` | 1 | `J1` | Pass |
| Japan | `SMNJ01` | 2 | `J2` | Pass |
| Korea | `SMNK01` | 0 | `K` | Pass |
| Asia / Taiwan | `SMNW01` | 0 | `W` | Pass |

¹ **8/8 targeted revisions**: the fork maintainer reports completing the game 100% on each revision on Linux hardware, including all minigames, multiplayer, save/load, correct visuals/audio and smooth gameplay (December 12, 2026). These are maintainer-reported playtests, not independent certification or measured performance benchmarks. See [regional verification](docs/REGIONAL_SUPPORT.md) for the distinct automated and native smoke-test evidence, limitations and save identities.

The fork extends native Linux building and importing, revision-specific PowerPC address mapping and runtime support, and shared runtime fixes. The regional build driver accepts ISO, WBFS, RVZ and extracted DATA directories; the actual J1 RVZ import, gameplay and cached re-import were tested. ZIP/7z containers must be extracted first. Exact disc revision and matching native library selection are checked; there is no cross-region executable fallback.

### Build and test on Linux

Install the Linux prerequisites and follow the [regional build guide](docs/BUILDING.md#regional-linux-source-builds). Build each target from your own disc and required reference discs. For example, the existing interactive E2-only helper is:

```bash
bash build_nsmbw_linux.sh --isa v2
```

For other revisions (and reference-verified E2), use `projects/nsmbw/tools/build_from_disc_linux.py`. Choose `v2` for compatible older x86-64 CPUs or `v3` only on a CPU supporting the full x86-64-v3 feature set. Preserve separate test profiles and build directories. The experimental local-build/packaging safeguards remain in place while upstream review and wider platform verification are pending.

## Contents
- [Development fork status](#development-fork-status)
- [System requirements](#system-requirements)
- [How to install](#how-to-install)
- [Features](#features)
- [Controls](#controls)
- [Future plans](#future-plans)
- [Known issues](#known-issues)
- [FAQ](#faq)
- [Building from source](#building-from-source)
- [Credits](#credits)

## System requirements

The following requirements describe the upstream Windows release. For native Linux and additional regional source builds, see [Development fork status](#development-fork-status).
- Windows 10 or 11, 64-bit
- A 64-bit CPU with SSE4.2: Intel Nehalem (2008) or newer, AMD Bulldozer (2011) or newer. CPUs with AVX2 (Intel Haswell or newer, any AMD Ryzen) run the faster build; older ones get a compatibility build automatically (see [Known issues](#known-issues))
- A GPU with Direct3D 12 or Vulkan; integrated graphics work (see [FAQ](#faq))
- About 1 GB of free space
- Your own dump of the PAL or USA disc (revision 1) as `.rvz`, `.iso` or `.wbfs`. Dolphin's [ripping guide](https://dolphin-emu.org/docs/guides/ripping-games/) explains how to dump a disc from a Wii.

## How to install

For the upstream Windows release:
1. Download the zip from the [releases page](https://github.com/ral1009/NSMBWiicompiled/releases/latest) and extract all of it into its own folder.
2. Run `NSMBWCompiled.exe`.
3. In the setup window, pick your disc image. It is extracted once into a `disc` folder next to the game, which takes a few seconds. You can also pick a folder you already extracted with Dolphin. The window shows which version it found (PAL or USA).
4. Optionally, install a Dolphin HD texture pack from the same window, then press **Play**. Hold **Shift** while starting the game to come back to this window later.
5. The options menu opens before the title screen the first time, so you can set resolution, frame rate and controls before playing. Press **F10** to open it again at any time.

Later launches go straight to the game.

## Features

The features below describe the original project. The integrated fork retains these features; see the [regional test evidence](docs/REGIONAL_SUPPORT.md) for the scope of maintainer playtests and independent verification.

### An options menu that looks like it belongs
Press **F10**, or choose **Options** in the pause menu or the world-map menu. The menu uses the game's own windows, buttons, fonts, animations and sounds.

| | |
|---|---|
| ![The options menu](docs/images/options.webp) | ![The world-map menu with its Options button](docs/images/map-menu.jpg) |

**Save** in that world-map menu always does a full save and lets you keep playing, at any point in the game. The original only offers Quick Save, which quits to the title screen, until you beat the final boss.

- **Graphics:** windowed, borderless or fullscreen; resolution from native (528p) up to 6K; aspect ratio (16:9, an experimental 21:9, or the game's own letterboxed 4:3); frame interpolation; HD textures
- **Audio:** separate volumes for music, sound effects and menu sounds
- **Controls:** pick which controller each player uses, and rebind any button, including to combinations such as L + R
- **System:** the game's language, the title screen's look, the power-up freeze, an FPS counter, the Wii's CRT anti-flicker blur (copy filter, off by default), and **Quit game**

To quit: press **+** (keyboard: **=** or **Esc**) twice on the title screen (the first press shows a prompt), select **Quit game** twice in the options menu, or close the window. Progress since your last save is lost, as on the Wii.

### Your disc's languages
Choose **Language** in the options menu (System) and restart: English, French, German, Spanish or Italian, whichever your PAL/USA disc has. The Japanese, Korean and Taiwanese builds use their original regional game resources. Some added native menu text retains an English fallback; the original game text is not replaced.

### Title screen biomes
The title screen's flat grass level can be desert, snow, beach, forest, mountain, sky, lava, underground or underwater, each with its world's own background and lighting. By default a random one is picked each time the title loads; choose one, or Grass for the original, under **Title screen** in the options menu (System).

### High resolution and widescreen
Render at up to 6K (3456 rows, 6.5 times the Wii's native 528). Pick a preset by height: 528p (native), 720p, 1080p, 1440p, 4K, 5K, 6K, or Auto to match the window. The game logic still runs at 60 fps like the original. **Frame interpolation** adds in-between frames for 120, 180 or 240 fps on high-refresh monitors, or **Match display** to follow your monitor's exact refresh rate.

### Ultrawide 21:9 (experimental)
Set **Aspect ratio** to 21:9 in the options menu (it applies after a restart). You see more of each level and of the world map, nothing is stretched, and the HUD moves to the screen edges. Rooms narrower than the wider view are zoomed in so their walls reach the edges.

| | |
|---|---|
| ![A lava level in 21:9](docs/images/volcano-21x9.webp) | ![An ice level in 21:9](docs/images/ice-21x9.webp) |

### HD texture packs
Dolphin texture packs for NSMBW work without changes. Install one during setup, or later by copying it into the game folder, and switch it on or off in the options menu while you play. Tested with *NSMBW HD v2.81* and nymo642's [HD HUD Tweaks](https://gamebanana.com/mods/480785). No packs are included; download them from their authors.

![World 1-1 with the HD texture pack](docs/images/hd-1-1.jpg)

### Keyboard, gamepads and multiplayer
- Every SDL-supported gamepad works: Xbox, PlayStation, Switch Pro and most others.
- Buttons are bound separately for levels, the world map and menus, so jump and confirm can sit on different buttons. A binding can also be a combination: hold the buttons together when binding.
- On-screen button prompts show the buttons you actually press, for the controller you last used.
- Each connected gamepad is a player, up to four, and the keyboard is player 1. Other players can share the keyboard too: set their controller to Keyboard and give them keys of their own.

| | |
|---|---|
| ![The controls screen, with separate bindings for courses, the world map, menus and the options menu](docs/images/controls.jpg) | ![Mario and Luigi riding a skeleton platform over lava](docs/images/volcano.jpg) |

### Play as any character
After choosing the number of players, every player, player 1 included, picks Mario, Luigi, Blue Toad or Yellow Toad. To switch later, open **Add/Drop Players** in the world-map menu, pick on player 1's card, then press OK. The choice is kept in your save file.

![Four players choosing their characters, with Luigi as player 1](docs/images/character-select.webp)

### Small changes to the game
- **Exit** in the pause menu works in any course, even one you haven't cleared yet.
- **Save** on the world map always saves fully and keeps playing. The original only offers Quick Save until the final boss is beaten.
- The Wii Remote strap and "hold the remote sideways" screens are skipped.
- The opening cutscene and hint movies can be skipped: press **-** once to show the prompt, then again to skip.
- The options menu pauses the whole game, sound and hint-movie replays included.
- **Optional: no power-up freeze.** The game stops everything for about a second while a player grows, shrinks or changes power-up, and while another player dies. Turn off **Power-up freeze** in the options menu (System) and the level keeps moving. On by default.
- **Save backups.** Your save is copied to a `SaveBackups` folder each time you start the game; the last 10 copies are kept.

### Screenshots

| | |
|---|---|
| ![The World 4 map in 21:9](docs/images/world4-map-21x9.webp) | ![The World 5 map in 21:9](docs/images/world5-map-21x9.webp) |
| ![Mario and Luigi playing together](docs/images/coop.jpg) | ![Course clear with two players](docs/images/course-clear.jpg) |
| ![The World 4 map](docs/images/world-map.jpg) | ![A forest level](docs/images/forest.jpg) |

## Controls

Defaults; change them in **Options → Controls**.

| Action | Gamepad | Keyboard |
|---|---|---|
| Jump / confirm | A (Cross) | Z or Space; Enter in menus |
| Run, fireball / back | X / B (Square / Circle) | X; Backspace in menus |
| Spin jump | Shoulder buttons | C |
| Pause | Start | = or Esc |
| Move | D-pad, left stick | Arrow keys |
| Tilt (tilting platforms) | Right stick left / right | A / D |
| Skip cutscene / hint movie (press twice) | Back (-) | - |
| Options menu | Back + Start (- and +) | F10 |
| Switch options tab | LB / RB | Q / E |

## Future plans

Upstream roadmap (retained for context; not a fork release promise):
Next release (0.4.0):
- Riivolution mod support
- Rumble and gyro tilt on controllers that have them
- Assist options, starting with infinite lives
- A toggle for players bumping into each other in co-op
- Game speed and hold-to-fast-forward
- Practice tools: instant restart, level timer, death counter, input display

Later:
- Upstream integration and wider platform validation for the additional regional source targets (see [regional compatibility](#regional-compatibility))
- Full-screen 4:3 and 16:10
- Extended levels in ultrawide (so narrow rooms show more instead of zooming in)
- A released native Linux [AppImage](https://github.com/ral1009/NSMBWiicompiled/pull/7) (by RivierGrullon). Experimental native builds already work from source; LeRatierBretonnien verified a PAL revision 1 level in [#17](https://github.com/ral1009/NSMBWiicompiled/pull/17). The fork extends this work.
- Android and Mac

## Known issues
- **Brief stutters the first time you see a new area.** The game ships with about 2,000 prepared shaders collected from playing through the worlds, but not every area is covered yet; anything missing is compiled on first visit, saved, and does not stutter again.
- **21:9 is experimental.** It shows more of each level and of the world map, with the HUD at the screen edges and the world unstretched. Rooms narrower than the 21:9 view (most bonus rooms and some pipe rooms) are zoomed in so their walls reach the screen edges; the camera scrolls up and down in them, so a little of the ceiling is off screen until you climb. Aspect ratio changes apply after a restart. 16:10 is not supported (it uses 16:9 with thin bars); 4:3 is the game's own mode, with black bars above and below.
- **5K and 6K are not available with frame interpolation on**, because they ran badly on the hardware tested.
- **No Wii Remote support.** Use a keyboard or gamepad.
- The fork supports local source builds for the eight revisions listed above; this does not change the upstream release. Experimental packaging gates are intentionally retained.
- **v0.3.0 and earlier deleted a disc image kept inside the game's `disc` folder** when you picked it (issue #10, fixed in 0.3.1). If you used one of those versions that way, re-copy the image.
- **With an HD texture pack, text is only in HD in English.** Each language has its own font files, and packs are made for the English ones.
- Please report any regional differences to the fork, including the exact disc ID/revision, host OS, ISA and reproduction steps.
- **CPU compatibility:** the earlier E2 v2 build was played on non-AVX2 Linux hardware. The launcher selects compatible libraries automatically; not every ISA/OS combination has been tested.

## FAQ

#### Is this an emulator?
No. The game's code was translated ahead of time into a native PC program (static recompilation), the same approach as [WiiCompiled](https://github.com/patchzyy/Wiicompiled) for Mario Kart Wii. The game's assets still come from your disc.

#### Which versions of the game work?
The upstream release linked above supports PAL and USA revision 1. This development fork has source-build targets for all eight revisions in the [regional compatibility table](#regional-compatibility). Each revision requires its own locally translated game library; matching is based on the disc header, not the filename.

#### Where are my saves and settings?
On Windows, `%LOCALAPPDATA%\WiiCompiled\`; on native Linux, `$XDG_DATA_HOME/WiiCompiled` (default `~/.local/share/WiiCompiled`). Settings are in `Config.toml`, controls in `nsmbw_controls.ini`, and saves in `NAND/title/00010004/<title-id>/wiimj2d.sav`. Each region retains its original Wii title ID; revisions within a region share that identity. Back up existing saves before switching revisions. See [regional save identities](docs/REGIONAL_SUPPORT.md#save-data). An empty `portable.txt` beside the launcher selects writable local `UserData` mode.

#### It runs slowly on my laptop. What should I change?
Lower the resolution first. On an Intel Iris Xe laptop (measured before the presets were renamed), 528p and 792p held 180 fps with frame interpolation, 1056p held 120 and 2112p held 60; pick the preset at or below the height that suits you. Keep the game window in front, since a covered window can run noticeably slower.

#### Does it run on Linux or the Steam Deck?
Native Linux x86-64 source builds are available in this fork, including all eight regional targets. The upstream Windows release can also run through Proton or Wine. RivierGrullon verified the USA build to level 1-1 on Bazzite, and LeRatierBretonnien verified a PAL revision 1 level. Full AppImage and Steam Deck validation are pending.

#### Something broke. Where is the log?
For the upstream release, see `nsmbw_data\NSMBWCompiled.log`. On native Linux it is under `$XDG_DATA_HOME/WiiCompiled/nsmbw_data/` (default `~/.local/share/WiiCompiled/nsmbw_data/`). Report experimental fork issues to [this fork](https://github.com/HodgkinsStudios/NSMBWiicompiled/issues); report upstream release issues to [upstream](https://github.com/ral1009/NSMBWiicompiled/issues). Review logs for personal information before sharing.

## Building from source
You don't need to build the upstream Windows release to play. Testing this development fork requires building from source. To build the port yourself or work on it, see [docs/BUILDING.md](docs/BUILDING.md).

## Credits
- [WiiCompiled](https://github.com/patchzyy/Wiicompiled), the Mario Kart Wii recompilation this port is built on
- [aurora](https://github.com/encounter/aurora), which draws the game's graphics on modern GPUs
- [Dolphin](https://github.com/dolphin-emu/dolphin)'s `DolphinTool`, which extracts your disc image (GPLv2+)
- Button prompt art: [Kenney's Input Prompts](https://kenney.nl/assets/input-prompts) (CC0)
- Contributors: RivierGrullon (native Linux launcher, [#7](https://github.com/ral1009/NSMBWiicompiled/pull/7)), ElAmine01 (language option, [#11](https://github.com/ral1009/NSMBWiicompiled/pull/11)), LeRatierBretonnien (Linux config check, smoke-test script and boot crash fix, [#17](https://github.com/ral1009/NSMBWiicompiled/pull/17))
- Fork development: HodgkinsStudios (native Linux build and launcher improvements, additional regional revisions, disc import improvements, and shared runtime work; based on the upstream work above)
- Repository art (Will be added to game): [POOTERMAN](https://www.deviantart.com/pooterman)

The upstream project is a student project, made with AI assistance. HodgkinsStudios fork development also uses AI assistance and is intended for eventual upstream review. Licensed under [GPL-3.0](LICENSE); third-party licenses are in [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).
