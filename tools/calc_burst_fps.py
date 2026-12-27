#!/usr/bin/env python3
"""Compute real-world burst FPS from Panasonic LUMIX S5 JPEG / RW2 EXIF timestamps.

Supports:
  - Standard EXIF DateTimeOriginal (0x9003) + SubSecTimeOriginal (0x9291)
  - CreateDate (0x9004) + SubSecTimeDigitized (0x9292) / ModifyDate (0x0132) + SubSecTime (0x9290)
  - Panasonic RW2 (TIFF/II header with tag 0x55/0x002E or standard EXIF IFD) and JPEG APP1 EXIF
  - Optional exiftool fallback when available for MakerNote/High-Precision timestamps
  - Automatic burst-sequence segmentation (gap > --gap-sec starts a new burst group)

Usage:
  python3 tools/calc_burst_fps.py /path/to/photos_dir
  python3 tools/calc_burst_fps.py --gap-sec 1.2 P1000001.JPG P1000002.JPG ...
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import pathlib
import shutil
import struct
import subprocess
import sys

PHOTO_EXTS = {".jpg", ".jpeg", ".rw2", ".hif", ".heic"}


def _read_tiff_exif(blob: bytes, base: int = 0) -> dict[int, bytes]:
    tags: dict[int, bytes] = {}
    if base + 8 > len(blob):
        return tags
    endian = blob[base : base + 2]
    if endian == b"II":
        bo = "<"
    elif endian == b"MM":
        bo = ">"
    else:
        return tags
    magic = struct.unpack_from(bo + "H", blob, base + 2)[0]
    if magic not in (42, 85):  # 42=TIFF, 85=Panasonic RW2
        return tags
    ifd0 = struct.unpack_from(bo + "I", blob, base + 4)[0]

    def parse_ifd(off: int, depth: int = 0) -> None:
        if depth > 3 or off <= 0 or base + off + 2 > len(blob):
            return
        cnt = struct.unpack_from(bo + "H", blob, base + off)[0]
        p = base + off + 2
        type_sizes = {1: 1, 2: 1, 3: 2, 4: 4, 5: 8, 7: 1, 9: 4, 10: 8}
        for _ in range(cnt):
            if p + 12 > len(blob):
                break
            tag, typ, num, val_raw = struct.unpack_from(bo + "HHII", blob, p)
            sz = type_sizes.get(typ, 1) * num
            if sz <= 4:
                raw = blob[p + 8 : p + 8 + sz]
            else:
                voff = base + val_raw
                raw = blob[voff : voff + sz] if 0 <= voff and voff + sz <= len(blob) else b""
            if tag in (0x0132, 0x9003, 0x9004, 0x9290, 0x9291, 0x9292, 0x010F, 0x0110, 0x829A, 0x8827):
                tags[tag] = raw
            elif tag == 0x8769:  # ExifIFD
                parse_ifd(val_raw, depth + 1)
            p += 12

    parse_ifd(ifd0)
    return tags


def extract_exif_ts(path: pathlib.Path) -> tuple[float | None, str]:
    """Return (epoch_seconds, source_label) from EXIF DateTimeOriginal + SubSecTimeOriginal."""
    data = path.read_bytes()[:262144]  # EXIF is in the first 256 KB
    tags: dict[int, bytes] = {}
    if data[:2] == b"\xFF\xD8":
        i = 2
        while i + 4 <= len(data):
            if data[i] != 0xFF:
                break
            marker = data[i + 1]
            if marker in (0xDA, 0xD9):
                break
            seg_len = struct.unpack_from(">H", data, i + 2)[0]
            if seg_len < 2 or i + 2 + seg_len > len(data):
                break
            if marker == 0xE1 and data[i + 4 : i + 10] == b"Exif\x00\x00":
                tags = _read_tiff_exif(data, i + 10)
                break
            i += 2 + seg_len
    elif data[:2] in (b"II", b"MM"):
        tags = _read_tiff_exif(data, 0)

    def _str(tag_id: int) -> str:
        raw = tags.get(tag_id, b"")
        return raw.split(b"\x00", 1)[0].decode("ascii", "ignore").strip()

    for dt_tag, ss_tag, label in [
        (0x9003, 0x9291, "EXIF:DateTimeOriginal+SubSec"),
        (0x9004, 0x9292, "EXIF:CreateDate+SubSec"),
        (0x0132, 0x9290, "EXIF:ModifyDate+SubSec"),
    ]:
        dt_s = _str(dt_tag)
        if not dt_s or len(dt_s) < 19:
            continue
        try:
            dt = datetime.datetime.strptime(dt_s[:19], "%Y:%m:%d %H:%M:%S")
        except ValueError:
            continue
        ss = _str(ss_tag)
        frac = 0.0
        if ss and ss.isdigit():
            frac = float("0." + ss)
        return dt.timestamp() + frac, (label if ss else label.split("+")[0])
    return None, "none"


def extract_with_exiftool(paths: list[pathlib.Path]) -> dict[pathlib.Path, tuple[float, str]]:
    out: dict[pathlib.Path, tuple[float, str]] = {}
    if not shutil.which("exiftool") or not paths:
        return out
    cmd = [
        "exiftool", "-j", "-q", "-n",
        "-DateTimeOriginal", "-SubSecTimeOriginal", "-CreateDate", "-SubSecTimeDigitized",
        "-FileModifyDate",
        *[str(p) for p in paths],
    ]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0 or not r.stdout.strip():
        return out
    for item in json.loads(r.stdout):
        sf = pathlib.Path(item.get("SourceFile", ""))
        dt_s = str(item.get("DateTimeOriginal") or item.get("CreateDate") or "")
        ss = str(item.get("SubSecTimeOriginal") or item.get("SubSecTimeDigitized") or "")
        if len(dt_s) >= 19:
            try:
                dt = datetime.datetime.strptime(dt_s[:19], "%Y:%m:%d %H:%M:%S")
                frac = float("0." + ss) if ss.isdigit() else 0.0
                out[sf] = (dt.timestamp() + frac, "exiftool:SubSec" if ss else "exiftool:Sec")
            except ValueError:
                pass
    return out


def collect_files(inputs: list[str]) -> list[pathlib.Path]:
    files: list[pathlib.Path] = []
    for raw in inputs:
        p = pathlib.Path(raw)
        if p.is_dir():
            for child in sorted(p.rglob("*")):
                if child.is_file() and child.suffix.lower() in PHOTO_EXTS and not child.name.startswith("._"):
                    files.append(child)
        elif p.is_file() and p.suffix.lower() in PHOTO_EXTS:
            files.append(p)
    # Deduplicate RAW+JPEG pairs with identical stem in the same folder (prefer JPG for EXIF, note pair)
    by_stem: dict[tuple[pathlib.Path, str], list[pathlib.Path]] = {}
    for f in files:
        by_stem.setdefault((f.parent, f.stem.upper()), []).append(f)
    selected: list[pathlib.Path] = []
    for key in sorted(by_stem.keys()):
        grp = sorted(by_stem[key], key=lambda x: (0 if x.suffix.lower() in (".jpg", ".jpeg") else 1, x.name))
        selected.append(grp[0])
    return selected


def analyze_sequence(seq: list[tuple[pathlib.Path, float, str]]) -> dict:
    n = len(seq)
    t0 = seq[0][1]
    t1 = seq[-1][1]
    span = max(0.0, t1 - t0)
    gaps_ms = [(seq[i][1] - seq[i - 1][1]) * 1000.0 for i in range(1, n)]
    avg_fps = ((n - 1) / span) if (n >= 2 and span > 1e-6) else 0.0
    first_1s = sum(1 for _, ts, _ in seq if (ts - t0) < 1.0)
    first_3s = [ts for _, ts, _ in seq if (ts - t0) <= 3.0]
    fps_3s = ((len(first_3s) - 1) / (first_3s[-1] - t0)) if (len(first_3s) >= 2 and (first_3s[-1] - t0) > 1e-6) else avg_fps
    # Sliding 1.0s window peak shots
    peak_1s = 0
    for i in range(n):
        cnt = sum(1 for j in range(i, n) if (seq[j][1] - seq[i][1]) < 1.0)
        if cnt > peak_1s:
            peak_1s = cnt
    pos_gaps = [g for g in gaps_ms if g > 0.5]
    med_gap = sorted(pos_gaps)[len(pos_gaps) // 2] if pos_gaps else 0.0
    return {
        "count": n,
        "first_file": seq[0][0].name,
        "last_file": seq[-1][0].name,
        "span_sec": round(span, 3),
        "avg_fps": round(avg_fps, 2),
        "first_1s_shots": first_1s,
        "peak_1s_shots": peak_1s,
        "first_3s_fps": round(fps_3s, 2),
        "median_interval_ms": round(med_gap, 1),
        "min_interval_ms": round(min(pos_gaps), 1) if pos_gaps else 0.0,
        "max_interval_ms": round(max(pos_gaps), 1) if pos_gaps else 0.0,
        "timestamp_source": seq[0][2],
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="Calculate real LUMIX S5 burst FPS from EXIF timestamps.")
    ap.add_argument("inputs", nargs="+", help="Photo directory or file paths (JPG/RW2)")
    ap.add_argument("--gap-sec", type=float, default=1.5, help="Gap threshold in seconds to split bursts (default: 1.5)")
    ap.add_argument("--json", action="store_true", help="Output JSON summary")
    args = ap.parse_args()

    files = collect_files(args.inputs)
    if not files:
        print("No JPG/RW2 files found.", file=sys.stderr)
        sys.exit(2)

    records: list[tuple[pathlib.Path, float, str]] = []
    need_exiftool: list[pathlib.Path] = []
    for f in files:
        ts, src = extract_exif_ts(f)
        if ts is None:
            need_exiftool.append(f)
        else:
            records.append((f, ts, src))

    if need_exiftool:
        et = extract_with_exiftool(need_exiftool)
        for f in need_exiftool:
            if f in et:
                records.append((f, et[f][0], et[f][1]))
            else:
                records.append((f, os.path.getmtime(f), "fs:mtime(fallback)"))

    records.sort(key=lambda x: (x[1], x[0].name))
    groups: list[list[tuple[pathlib.Path, float, str]]] = []
    for rec in records:
        if not groups or (rec[1] - groups[-1][-1][1]) > args.gap_sec:
            groups.append([rec])
        else:
            groups[-1].append(rec)

    results = [analyze_sequence(g) for g in groups if len(g) >= 2]
    if args.json:
        print(json.dumps({"total_files": len(files), "burst_groups": results}, indent=2, ensure_ascii=False))
        return

    print(f"扫描到 {len(files)} 张独立快门照片（RAW+JPEG 同名已自动去重），识别到 {len(results)} 组连拍：")
    for idx, r in enumerate(results, 1):
        print(
            f"  [连拍 #{idx}] {r['first_file']} -> {r['last_file']} | 共 {r['count']} 张 / {r['span_sec']:.3f}s\n"
            f"           全程均值: {r['avg_fps']:.2f} fps | 前3秒均值: {r['first_3s_fps']:.2f} fps | "
            f"首秒: {r['first_1s_shots']} 张 | 峰值1秒: {r['peak_1s_shots']} 张\n"
            f"           帧间隔: 中位 {r['median_interval_ms']:.1f}ms (最窄 {r['min_interval_ms']:.1f}ms / 最宽 {r['max_interval_ms']:.1f}ms) | 来源: {r['timestamp_source']}"
        )


if __name__ == "__main__":
    main()
