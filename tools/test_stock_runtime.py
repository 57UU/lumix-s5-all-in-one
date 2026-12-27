#!/usr/bin/env python3
"""Build and test the runtime offline with stock signature verification.

No update package is generated. All emulation output stays in work/audit-run.
"""
from pathlib import Path
import hashlib
import shutil
import subprocess
import sys

import build_all as build

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / "work" / "audit-run"


def run(*args):
    subprocess.run(args, cwd=ROOT, check=True)


def main():
    for sub in ["tests", "tools", "reports", "work", "dist/MODS", "build/stock_ecdsa"]:
        (RUN / sub).mkdir(parents=True, exist_ok=True)
    for tool in ["gen_zh_font.py", "s5_version.py"]:
        run(sys.executable, ROOT / "tools" / tool)
    base = RUN / "build" / "stock_ecdsa"
    print(build.build_sd_mod(RUN / "build", base / "S5_MOD.BIN"))
    modules = build.build_plugins(RUN / "build", base / "S5_MODS")
    assert len(modules) == 8
    build.build_base_program(build.DEFAULT_DEC_DIR, base, False)
    build.build_base_postboot3(build.DEFAULT_DEC_DIR, base)
    build.build_osdover(build.DEFAULT_DEC_DIR, base)

    mods = RUN / "dist" / "MODS"
    sources = sorted((ROOT / "s5p3_pkgs").glob("*.c")) + [ROOT / "examples/hello_s5p3.c"]
    packages = []
    for src in sources:
        name = "HELLO" if src.stem == "hello_s5p3" else src.stem.upper()
        dest = mods / (name + ".S5P")
        run(sys.executable, "tools/build_s5p3.py", src, "-o", dest,
            *(["--ext48"] if name == "LIDAREYE" else []))
        packages.append(dest)
    manifest = mods / "LIST.TXT"
    default = ROOT / "dist/MODS/LIST.TXT"
    if default.exists():
        shutil.copyfile(default, manifest)
    else:
        manifest.write_text("".join(f"#{p.name}\n" for p in packages), encoding="ascii")
    artifacts = [base / "S5_MOD.BIN", *(base / "S5_MODS" / m["file"] for m in modules),
                 *packages, manifest]
    (RUN / "SHA256SUMS.txt").write_text("".join(
        f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(RUN)}\n" for p in artifacts))

    suites = sorted((ROOT / "tests").glob("test_v*_qemu.py"))
    for src in [*suites, ROOT / "tests/qemu_harness.py", ROOT / "tools/capture_emulator_ui.py",
                ROOT / "tools/default_S5_CC.CFG"]:
        shutil.copyfile(src, RUN / src.relative_to(ROOT))
    for script in [*suites, ROOT / "tools/capture_emulator_ui.py"]:
        capture = script.name == "capture_emulator_ui.py"
        run("docker", "run", "--rm", "--network=none", "-e", "S5_TEST_STOCK_BASE=1",
            "-v", f"{RUN}:/work", "-v", f"{ROOT}/work/s5_v29_decrypted:/work/work/s5_v29_decrypted:ro",
            "-v", f"{ROOT}/dist/S5_AF:/work/dist/S5_AF:ro",
            *(["-v", f"{ROOT}/work/af_predictions.json:/work/af_predictions.json:ro"]
              if (ROOT / "work/af_predictions.json").is_file() else []),
            "-w", "/work", "s5-qemu:alpine", "python3", script.relative_to(ROOT),
            *(["--capture"] if capture else []))
    run(sys.executable, RUN / "tools/capture_emulator_ui.py", "--render")


if __name__ == "__main__":
    main()
