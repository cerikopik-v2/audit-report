"""Build and verify a POSIX-compatible WordPress plugin ZIP archive.

PowerShell's Compress-Archive writes Windows backslashes ('\\') in raw ZIP
headers, which breaks extraction on Linux WordPress servers. This script builds
wordpress/briz-audit-report.zip with strict POSIX forward slashes ('/'),
explicit directory entries, Unix permissions (0755/0644), LF line endings, and
binary header verification.
"""

from __future__ import annotations

import argparse
import datetime
import os
import pathlib
import struct
import sys
import tempfile
import zipfile

ROOT_DIR = pathlib.Path(__file__).resolve().parent.parent
PLUGIN_SLUG = "briz-audit-report"
PLUGIN_DIR = ROOT_DIR / "wordpress" / PLUGIN_SLUG
DEFAULT_OUTPUT = ROOT_DIR / "wordpress" / f"{PLUGIN_SLUG}.zip"
TEXT_EXTENSIONS = {".php", ".txt", ".css", ".js", ".md", ".json", ".html"}
IGNORED_NAMES = {".DS_Store", "Thumbs.db"}


def _mtime_tuple(path: pathlib.Path) -> tuple[int, int, int, int, int, int]:
    dt = datetime.datetime.fromtimestamp(path.stat().st_mtime)
    return (max(dt.year, 1980), dt.month, dt.day, dt.hour, dt.minute, dt.second)


def _read_normalized_bytes(path: pathlib.Path) -> bytes:
    raw = path.read_bytes()
    if raw.startswith(b"\xef\xbb\xbf"):
        raise ValueError(f"UTF-8 BOM detected in {path}")
    if path.suffix.lower() in TEXT_EXTENSIONS:
        raw = raw.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    return raw


def build_zip(output_path: pathlib.Path) -> list[str]:
    """Package PLUGIN_DIR into output_path with POSIX ZIP metadata."""
    if not PLUGIN_DIR.is_dir():
        raise FileNotFoundError(f"Plugin directory not found: {PLUGIN_DIR}")

    output_path.parent.mkdir(parents=True, exist_ok=True)

    dirs: list[pathlib.Path] = [PLUGIN_DIR]
    files: list[pathlib.Path] = []
    for root, dirnames, filenames in os.walk(PLUGIN_DIR):
        dirnames[:] = sorted(d for d in dirnames if d not in IGNORED_NAMES and not d.startswith("."))
        root_path = pathlib.Path(root)
        for d in dirnames:
            dirs.append(root_path / d)
        for f in sorted(filenames):
            if f in IGNORED_NAMES or f.startswith("."):
                continue
            files.append(root_path / f)

    written_entries: list[str] = []
    with zipfile.ZipFile(output_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for d in dirs:
            rel = d.relative_to(PLUGIN_DIR.parent).as_posix().rstrip("/") + "/"
            info = zipfile.ZipInfo(rel, date_time=_mtime_tuple(d))
            info.create_system = 3  # Unix
            info.external_attr = (0o40755 << 16) | 0x10
            zf.writestr(info, b"")
            written_entries.append(rel)

        for f in files:
            rel = f.relative_to(PLUGIN_DIR.parent).as_posix()
            data = _read_normalized_bytes(f)
            info = zipfile.ZipInfo(rel, date_time=_mtime_tuple(f))
            info.create_system = 3  # Unix
            info.external_attr = 0o100644 << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            zf.writestr(info, data)
            written_entries.append(rel)

    return written_entries


def _parse_raw_lfh_names(blob: bytes) -> list[bytes]:
    names: list[bytes] = []
    pos = 0
    while True:
        idx = blob.find(b"PK\x03\x04", pos)
        if idx == -1:
            break
        if idx + 30 > len(blob):
            raise ValueError("Truncated Local File Header in ZIP")
        _, _, _, _, _, _, _, _, fn_len, ex_len = struct.unpack_from("<HHHHHIIIHH", blob, idx + 4)
        fn = blob[idx + 30 : idx + 30 + fn_len]
        names.append(fn)
        pos = idx + 30 + fn_len + ex_len
    return names


def _parse_raw_cdh_entries(blob: bytes) -> list[tuple[bytes, int, int]]:
    entries: list[tuple[bytes, int, int]] = []
    eocd = blob.rfind(b"PK\x05\x06")
    if eocd == -1:
        raise ValueError("End of Central Directory record not found")
    _, _, _, _, cd_size, cd_offset, _ = struct.unpack_from("<HHHHIIH", blob, eocd + 4)
    pos = cd_offset
    end = cd_offset + cd_size
    while pos < end:
        if blob[pos : pos + 4] != b"PK\x01\x02":
            raise ValueError(f"Invalid Central Directory Header signature at offset {pos}")
        ver_made, _, _, _, _, _, _, _, _, fn_len, ex_len, cmt_len, _, _, ext_attr, _ = struct.unpack_from(
            "<HHHHHHIIIHHHHHII", blob, pos + 4
        )
        create_system = (ver_made >> 8) & 0xFF
        fn = blob[pos + 46 : pos + 46 + fn_len]
        entries.append((fn, create_system, ext_attr))
        pos += 46 + fn_len + ex_len + cmt_len
    return entries


def verify_zip(zip_path: pathlib.Path) -> None:
    """Verify raw ZIP binary headers (LFH + CDH) for Linux WordPress compatibility."""
    blob = zip_path.read_bytes()
    lfh_names = _parse_raw_lfh_names(blob)
    cdh_entries = _parse_raw_cdh_entries(blob)

    if not lfh_names or not cdh_entries:
        raise ValueError("ZIP archive contains no entries")

    for raw_name in lfh_names:
        if b"\\" in raw_name:
            raise ValueError(f"Backslash in LFH entry name: {raw_name!r}")

    cdh_names: set[str] = set()
    for raw_name, create_system, ext_attr in cdh_entries:
        if b"\\" in raw_name:
            raise ValueError(f"Backslash in CDH entry name: {raw_name!r}")
        if create_system != 3:
            raise ValueError(f"Expected Unix create_system=3 for {raw_name!r}, got {create_system}")
        name = raw_name.decode("utf-8")
        cdh_names.add(name)
        if not name.endswith("/") and (ext_attr >> 16) == 0:
            raise ValueError(f"Missing Unix file permissions for {name}")

    expected_dirs = {f"{PLUGIN_SLUG}/", f"{PLUGIN_SLUG}/assets/"}
    missing_dirs = expected_dirs - cdh_names
    if missing_dirs:
        raise ValueError(f"Missing required directory entries: {sorted(missing_dirs)}")

    expected_main = f"{PLUGIN_SLUG}/{PLUGIN_SLUG}.php"
    if expected_main not in cdh_names:
        raise ValueError(f"Missing main plugin file: {expected_main}")

    with zipfile.ZipFile(zip_path, "r") as zf:
        bad = zf.testzip()
        if bad is not None:
            raise ValueError(f"Corrupted ZIP CRC for entry: {bad}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Build POSIX-compatible WordPress plugin ZIP")
    parser.add_argument(
        "--check",
        action="store_true",
        help="Build into a temporary file and verify headers without modifying wordpress/*.zip",
    )
    parser.add_argument(
        "--output",
        type=pathlib.Path,
        default=DEFAULT_OUTPUT,
        help="Output ZIP file path",
    )
    args = parser.parse_args()

    if args.check:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_zip = pathlib.Path(tmpdir) / f"{PLUGIN_SLUG}.zip"
            entries = build_zip(tmp_zip)
            verify_zip(tmp_zip)
            print(f"OK (--check): verified {len(entries)} POSIX ZIP entries")
            for entry in entries:
                print(f"  - {entry}")
        return 0

    entries = build_zip(args.output)
    verify_zip(args.output)
    size = args.output.stat().st_size
    print(f"Built & verified {args.output.relative_to(ROOT_DIR)} ({size} bytes, {len(entries)} POSIX entries):")
    for entry in entries:
        print(f"  - {entry}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
