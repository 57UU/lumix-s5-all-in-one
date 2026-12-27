> [简体中文](./REAL_CAMERA_TEST_GUIDE.md) | **English**

# LUMIX S5 All-in-One `v1.2.0` — Real-Camera Verification Checklist

Use alongside the **[Install & Upgrade Guide](INSTALL_GUIDE.en.md)** to verify each subsystem and clean rollback on hardware.

---

## 1. Boot & Control Center Basics

- [ ] **Stable Cold Boot & Native Menu Entry**: Insert SD card into Slot 1 after battery pull and verify clean boot with zero freeze/reboot; open **Setup → Others → `ControlCenter`** (`控制中心` in Chinese) and confirm the menu label renders cleanly and steadily.
- [ ] **Dual-Resolution UI**: Rear LCD fits full `960×640` with zero black borders or clipping; EVF switches cleanly to `1024×768` full-black backdrop and locks out rear LCD touch.
- [ ] **Dials & Touch**: Front/rear top dials switch 8 categories, rear wheel/up-down select rows, `SET`/left-right adjust values, `DISP` opens 3-line help, half-shutter exits instantly to shoot.
- [ ] **Auto-Save & Reload**: Toggle an option, exit, reboot, and confirm the change persists via `S5_CC.CFG`.
- [ ] **Card-Out Stock Fallback**: Power off, remove SD card, reboot — camera behaves 100% stock.

---

## 2. Video & Audio (`S5_VID.S5P`)

- [ ] **6K / 5.9K / 1080p 120p w/ Audio**: Confirm `6K OG 3:2 23.98p`, `5.9K Full 29.97p`, and `FHD Full 119.88p 10b` (PAL `100.00p`) appear in MOV menu; record a 1080p 120p clip and verify clean 48 kHz audio track.
- [ ] **Standalone Unlimited REC**: Toggle **Unlimited Video Recording Time** independently of format unlocks.
- [ ] **3K Open Gate (`2880×1920 3:2`)**: Record 48/50/60p, verify `2880×1920` output, and confirm returning to Still mode preserves normal 3:2 / 4:3 photo aspect ratio.
- [ ] **44-Format Favorites Manager**: Verify sensor area tags (`OG 3:2`, `Full`, `APS-C`, `APS-C 4:3`) and confirm **Favorites Only** filters the native MOV menu cleanly.
- [ ] **ALL-I / 10-bit S&Q / 24-bit LPCM / Cinema Mode**: Record short test clips and confirm specs via MediaInfo/ffprobe.

---

## 3. Autofocus & AI Subject Detection (`S5_AF.S5P`)

- [ ] **AF-C / AF-S Optimization**: Verify reduced video focus pulsing and faster, steadier AF-S lock on fast primes.
- [ ] **Hot-Swap AI Categories & AF Takeover**: Cycle All Subjects / Cat & Dog / Bird / Car / Motorbike / Airplane / Train / Small Target; verify live boxes lock focus and hide completely inside native menus & playback.
- [ ] **Touch Mode**: Verify Stock / Multi-Box Tap / Tap-to-Track modes cooperate cleanly with Touch AF.

---

## 4. Burst, Color & Portrait Beauty (`S5_PHOTO.S5P` / `S5_COLOR.S5P`)

- [ ] **Combined Burst Toggles & Zero Artifacts**: Enable Dial-II `H+`, E-Shutter Max, AF-C Burst Max, and E-Shutter SFX simultaneously; verify audible click, faster AF-C burst, and zero colored stripe corruption.
- [ ] **Handheld 96MP / Live ND / 30s Time-Lapse AE**: Shoot sample frames and verify clean output.
- [ ] **Real-Time LUT & Boot Color Preservation**: With `lutSlot=0`, camera keeps last color on boot; press `Fn` quick bar to switch ARRI LogC3 (Slot 14), K1S1 (Slot 15), or SD `.cube`; verify playback has no double-LUT shift.
- [ ] **Portrait Face Beauty**: Located at the bottom of **Color & Film**; verify subtle JPEG skin smoothing with untouched RAW files.

---

## 5. Live Photo, Flash, Monitoring & System

- [ ] **Live Photo Isolation**: Capture a 3 s Live Photo in Still mode; confirm Video mode stays unaffected and reboot resets Live Photo to OFF.
- [ ] **120 Hz LV / WFM / False Color / Power-Off Curtain**: Confirm smooth 120 Hz preview, False Color OFF by default, and automatic curtain close on shutdown.
- [ ] **3.77× Playback / Safe Format / LUMIX Flow**: Confirm noticeably faster UHS-I playback entry and Safe Format preserving SD mod files.
- [ ] **One-Click Factory Reset**: Confirm **Plugins → Factory Reset All** drops active hook count to 0 and restores stock AI model.

---

## `v1.2.1` Real-Camera Priority Verification Checklist

> ℹ️ **Official Release `v1.2.1` Verification Notice**: This release passes all offline gates (54 protected-region boot checks, 182/182 static guards, 48/48 QEMU regressions, and 9/9 LumiPrism tests). Keep battery ≥ 50% and an official `S5___V29.bin` recovery card ready; updating to the `v1.2.1` unified base `S5___V30.bin` is recommended when upgrading from `v1.1.x` or `v1.2.0-beta` for cold-boot lock hardening (ABI v4 compatible).

1. **Cold-Boot Stability & Menu Fluidity**: Power on from a battery pull, open native menus and `ControlCenter`, and verify clean startup plus responsive dial/touch toggling.
2. **Extended-Use Stability & Zero Half-Screen Render**: Shoot, enter playback, switch LCD/EVF, and enter/exit `ControlCenter` repeatedly over 10+ minutes; confirm it never hangs unable to enter or renders only the top half.
3. **Native Menu Label & Vertical Quick-Picker**: Under **Setup → Others**, confirm **`控制中心`** (ZH) / **`ControlCenter`** (EN) displays steadily, and pressing `SET` on any 4+ option row opens a scrollable vertical picker.
4. **Stock AF Model Suppression (Stock Only in Mode 0)**: In Modes 1–10, verify factory HW face detection no longer interferes; switching back to Mode 0 cleanly restores stock AF.
5. **Real AI Autofocus Takeover**: Place a person/vehicle off-center in Tracking / 1-Area+ / Zone+ AF with Mode 1 or 2 and half-press shutter; confirm the lens focuses onto the AI-detected subject box while MF mode stays untouched.
6. **4-Part AI Stability Check**:
   - **Strict Confidence Gate + NMS + 2-Frame Debounce**: Cluttered backgrounds no longer spam false boxes (`< 0.62` dropped, overlapping duplicates removed via NMS, capped at 4 clean boxes).
   - **Highest-Confidence Priority & Switching**: Defaults to the highest-confidence target; switches smoothly if a stronger challenger leads by `+0.10` for ~0.5 s (15 frames) or after the locked subject leaves frame.
   - **1.5 s Wide-Gate Reacquisition Memory**: When the locked subject briefly leaves frame or is occluded (≤ 1.5 s) and returns, focus rapidly reacquires it.
7. **Burst AF-C / EFC / 12-bit JPEG-Only Check**:
   - **Tier 3 (E-12bit)**: Set camera quality to **JPEG-only**, test AF-S and AF-C (with AF-C Burst = Max), and verify with `python3 tools/calc_burst_fps.py <dir>` that AF-C no longer stalls at ~4.4 fps.
   - **Tier 4 (Mech-EFC + E-12bit)**: Test EFC on Dial I in AF-S and AF-C; confirm EFC shutter mode is preserved and accelerated.
   - **Dial-II `H+`**: Confirm automatic E-Shutter switch and unlocked AF-C speed.
8. **In-Camera Safe Format Check**:
   - Enable **Safe SD Format** under System & Audio, then run native **Format (Slot 1)**.
   - Confirm formatting completes cleanly and exits back to menu without hanging.
   - Verify `DCIM\` media is purged while `S5_MOD.BIN`, `S5_MODS\`, `S5_CC.CFG`, `LUT\`, and `S5_AF\` remain intact across reboot.
