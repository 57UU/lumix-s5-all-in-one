[简体中文](./README.md) | **English**

# LUMIX S5 All-in-One `v1.2.1`

Open-source modular custom firmware for Panasonic Lumix DC-S5 / DC-S5D (official FW `V2.90`) with Luminol `S5P3` interoperability.

Built on a layered architecture: unified base `S5___V30.bin` + hot-swappable core `S5_MOD.BIN` + 8 modular `.S5P` plugins + optional `MODS/` extensions.
All features boot OFF in RAM by default, roll back atomically on demand, and vanish cleanly when the SD card is removed.

> ℹ️ **Official Release `v1.2.1` Safety Notice**  
> This release passes the full offline verification suite (54 protected-region boot integrity checks, 7/7 tamper-injection tests, 182/182 static redline guards, 48/48 ARMv7-A QEMU regressions, host Dual-33³ tests, and 9/9 LumiPrism unit tests). Not every feature has been exhaustively field-tested on hardware and bugs may still exist, so enable features cautiously and test before critical shoots. Before flashing, keep battery ≥ 50%, prepare an official `S5___V29.bin` recovery SD card, and never power off or eject the card during the update. All mods run purely in RAM and can be reset in-camera or by removing the SD card.  
> Released under permissive open-source licenses; community testing, feedback, and PRs are always welcome.

> 🚫 **Never Cross-Flash**: If your camera previously ran Luminol or another custom base, never flash directly on top of it.
> Restore official `S5___V29.bin` first (SHA-256: `b2ec4aeec209693b874df8dfdf11fc85b38fa4675b44ec554b7a167f430827e1`) and remove old `S5_MOD.BIN`, `S5_CC.CFG`, and `MODS/` from the SD card.

<p align="center">
  <img src="docs/screenshots/cc_overview_grid.png" alt="LumiPrism v1.2.1 in-camera Control Center" width="920" />
</p>

---

## Highlights in `v1.2.1`

- **Fixed AI AF & Stock AF Regression (P0)**: Completed the full CEVA-XM4 DSP hot-swap sequence (`CEVA_STOP 0x067977BC` -> write 4 MiB weights + low-alias D-Cache flush -> `CEVA_START 0x067976FA` -> poll ready & clear Pipe 3 busy flag `0x08AA7B74` -> `CEVA_LOAD 0x0679782C`) and fixed the AF-mode address across all plugins to verified **`0x090C946F`** (`3=MF`, `5/6=AF-C`), ensuring both custom AI models and stock Mode 0 operate reliably.
- **AI Subject Confidence Filtering, Smart Switching, 1.5 s Memory & Subject AF/AE Priority**: Alongside writing stock AF (`0x090C663C`) and multi-zone AE subject channels (`0x090C64C4`, `0x090C7970..0x090C7998`, `0x090C714C` + `0x090C723C`), `S5_AF.S5P` now enforces strict dual-threshold gating (default enter `0.62` / keep `0.48`, tunable via AFTUNE), geometry sanity filtering, same-class NMS (`IoU ≥ 0.45`), 2-frame debounce for moderate-confidence (`0.62–0.75`) targets, and a 4-box OSD cap. Multi-subject scenes prioritize the highest-confidence subject, switch after a `+0.10` challenger holds for 15 frames, and keep a `1.5 s / 45-frame` wide-gate memory for instant reacquisition when a subject briefly exits frame.
- **5-Tier Burst System (14-bit Lossless / 12-bit E-Shutter / Mech-EFC) & FPS Benchmark**:
  - `0 Off`: Stock 14-bit RAW+JPEG (~7 fps AF-S / ~5 fps AF-C)
  - `1 Balanced 14b`: E-Shutter `wait_vds -> 1`, lossless 14-bit RAW+JPEG
  - `2 Max 14b`: E-Shutter `wait_vds -> 0`, lossless 14-bit RAW+JPEG (measured `7.93 fps` AF-S vs `7.10 fps` stock)
  - `3 E-12bit`: Switches only active E-Shutter bursts to 12-bit readout via safe 2-arg `GET_BITDEPTH (0x06520828)` + downstream DMA packing `0x065207D8` (measured `9.37 fps` avg / **`10 fps`** peak AF-S; single shot, mechanical shutter, High-Res, and video stay 14-bit; **⚠️ Use JPEG-only: 12-bit RW2 headers still carry 14-bit white levels and decode dark/green**)
  - `4 Mech-EFC + E-12bit`: Includes Tier 3 plus full EFC (`shutter=2`) support and both mechanical delay sites (`0x06708B20` + `0x06708B3C`), removing the 1-VD pad and trimming reset delay from `50 ms` to `26 ms`
  - **AF-C Live-View Restart Gate & Lock-Leak Fix**: Hooks `0x06736152 (bl 0x064A8150)` to prevent AF-C from falling back to slow per-frame live-view restarts after frame 1 and fixes the `0x067360E8` hold-lock leak across Mechanical, EFC, E-Shutter, and Dial-II `H+`
  - **True 30 fps**: IMX410 24MP full-frame readout physically caps full-res burst; use **6K Photo 260M Short-GOP** (18MP JPEG only) for genuine 30 fps capture.
  - Includes `python3 tools/calc_burst_fps.py <photo_dir>` to measure real burst fps from EXIF millisecond timestamps.
- **Rewritten In-Camera Safe Format (Zero Hang)**: Deletes only camera media trees (`DCIM\`, `PRIVATE\`, `MISC\`) on the selected slot while preserving `S5_MOD.BIN`, `S5_MODS\`, `MODS\`, `S5_CC.CFG`, `LUT\`, and `S5_AF\`, then runs the exact stock completion protocol (100% status, FAT cache refresh `0x063EA1EA`, completion callback, and job slot release `0x063EA800`) so formatting finishes cleanly without hanging.
- **Luminol `S5P3` Compatibility & Full USB-C `LUMIXLAB.S5P`**: Dynamic UI slots expanded to 128 items / 24 pages (heap-allocated, zero Core BSS growth), verified in Docker ARMv7-A QEMU loading upstream compiled `mfasst.s5p`, `wm.s5p`, and full USB-C `LUMIXLAB.S5P` (`PID 0x2387` + `"DC-S9"` shadow spoof + LUT/gallery transfer; wireless BLE/Wi-Fi gracefully notes an isolated NET base is required).

---

## Core Architecture Features (`v1.2.0` Foundation)

- **Smoother Cold Boot & Rock-Solid UI**: Table-driven CRC32, incremental single-plugin apply, cached `MENU_BG.BIN`/WAV scans, OpenVG context validation, and single-strip `vgFinish()` VRAM fallback pair with 32 px dirty-strip caching (zero uploads on idle) to fix intermittent menu hangs and half-screen rendering.
- **Scrollable Vertical Pickers & Cleaner UI**: Every 4+ option row opens a scrollable vertical picker on `SET`, paired with cleaner copy and less technical clutter.
- **Real AI AF Takeover & Stable Tracking**: Modes 1–10 fully suppress stock hardware face detection and Pipe 2, stop/restart the CEVA-XM4 DSP cleanly when hot-swapping weights, and drive real AF focus via the Focus-Window post-hook. Built-in dual-threshold confidence filtering, highest-confidence default pick, sticky anti-jump locking, and 1 s occlusion memory.
- **Full Bilingual In-Camera UI**: Automatically follows camera language (Simplified Chinese / English) with manual override, covering all 8 pages and all 108 `DISP` help items.
- **Streaming `.cube` & Dual-33³ LUT Engine**: Streams `9³ / 17³ / 33³ / 65³` `.cube` files with a 2 KiB buffer. Chained dual LUTs use 12-bit Q4 Dual-33³ math, cutting Log→Rec.709 mean error by 67.7% vs Dual-17³.
- **Upgraded `v1.2` AI AF Models**: Five dedicated CEVA-XM4 models (All Subjects, Human & Eye, Wildlife, Vehicles, Small Targets) are published in [`lumix-s5-ai-af-models`](https://github.com/Lucas-Qh-Lai/lumix-s5-ai-af-models) and bundled directly in LumiPrism for automatic SD sync.
- **Luminol `S5P3` Interoperability**: Ships 13 optional single-file plugins (all OFF by default), including read-only `PREFLIGHT.S5P`, live `AFTUNE.S5P`, and clearly labeled `[EXP]` experimental plugins.
- **Critical Stability Fixes**: Resolved Handheld 96MP missing-argument bugs, Bank 0/1 cache translation gaps, legacy redline/OSD writes, wrong V2.90 recovery SHA-256, and Windows drive-root `mkdir` errors.

---

## Quick Start

| Workflow | Steps |
|---|---|
| **First-Time Install** | 1. Use LumiPrism to write base, core, plugins, and bundled AI models to SD **Slot 1**<br>2. Turn off Wi-Fi/Bluetooth → switch to `S` + `P` → hold `PLAY ▶ + AF-ON` on power-on for USB Service Mode → run one-time USB-C unlock<br>3. Unplug USB while powered ON, then run **Setup → Version Disp. → Firmware Update** (~3 min) |
| **Routine Upgrade** | Overwrite `S5_MOD.BIN` and `S5_MODS/` via LumiPrism while preserving `S5_CC.CFG` and `LUT/` — no USB required |
| **LUT-Only Minimal** | Apply the one-click **LUT Only** preset in-camera or in LumiPrism to run only the color plugin |

---

## Companion Repositories & Licenses

All three repositories are open-source, commercial-friendly, and provided "as is" with zero liability:

| Project | Repository | License |
|---|---|---|
| Firmware & All-in-One | [`Lucas-Qh-Lai/lumix-s5-all-in-one`](https://github.com/Lucas-Qh-Lai/lumix-s5-all-in-one) | MIT License |
| LumiPrism Desktop App | [`Lucas-Qh-Lai/lumiprism`](https://github.com/Lucas-Qh-Lai/lumiprism) | MIT License |
| AI AF Models (CEVA-XM4) | [`Lucas-Qh-Lai/lumix-s5-ai-af-models`](https://github.com/Lucas-Qh-Lai/lumix-s5-ai-af-models) | Apache License 2.0 |

---

## Documentation

- [Changelog](CHANGELOG.en.md) · [Install & Upgrade Guide](docs/INSTALL_GUIDE.en.md) · [Conflict Matrix](docs/CONFLICT_MATRIX.en.md) · [Real-Camera Test Guide](docs/REAL_CAMERA_TEST_GUIDE.en.md) · [Developer Architecture](docs/DEVELOPER_ARCHITECTURE.en.md)

## Disclaimer

Independent community project, unaffiliated with Panasonic Corporation.
Ensure battery ≥ 50% and never cut power or remove the SD card during firmware updates. By using this software, you acknowledge and assume all associated risks.
