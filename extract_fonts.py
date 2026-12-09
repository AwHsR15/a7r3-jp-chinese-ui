"""Extract the Chinese UI fonts from Sony's official ILCE-7RM3 v3.10 Windows updater.

Usage:
  python extract_fonts.py <Update_ILCE7RM3V310.exe> <path-to-fwtool.py-checkout> <workdir>

Steps (all offline, nothing touches the camera):
  1. The 2022 re-release of the updater is not recognised by fwtool, so the embedded
     firmware .dat is carved out by searching for its magic header.
  2. fwtool (github.com/ma1co/fwtool.py) decrypts it into firmware.tar.
  3. 0800_appli/tmp/images/* are extracted and checked against 0801_appli_sum/appli.sum.
Needs ~1 GB of free disk space in <workdir>.
"""
import mmap
import os
import re
import subprocess
import sys
import tarfile
import zlib
from pathlib import Path

DAT_MAGIC = b"\x89\x55\x46\x55\x0d\x0a\x1a\x0a"
FONT_DIR = "0800_appli/tmp/images/"
SUM_FILE = "0801_appli_sum/appli.sum"


def carve_dat(exe: Path, out: Path) -> None:
    with open(exe, "rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as m:
        off = m.find(DAT_MAGIC)
        if off < 0:
            sys.exit("firmware .dat header not found in updater")
        print(f"[*] firmware .dat found at offset {off}")
        with open(out, "wb") as o:
            o.write(m[off:])


def parse_sum(text: str) -> dict:
    # lines: type,crc32,size,mode,...,path,
    sums = {}
    for line in text.splitlines():
        parts = line.split(",")
        if len(parts) > 10 and parts[0] == "0":
            sums[parts[10]] = (int(parts[1], 16), int(parts[2], 16))
    return sums


def main() -> None:
    exe, fwtool_dir, work = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    work.mkdir(parents=True, exist_ok=True)
    dat = work / "firmware.dat"
    carve_dat(exe, dat)
    unpacked = work / "unpacked"
    subprocess.run([sys.executable, "fwtool.py", "unpack", "-f", str(dat), "-o", str(unpacked)],
                   cwd=fwtool_dir, check=False)  # it may stop after writing firmware.tar
    tar_path = unpacked / "firmware.tar"
    if not tar_path.is_file():
        sys.exit("fwtool did not produce firmware.tar")
    os.remove(dat)

    out = work / "fonts"
    out.mkdir(exist_ok=True)
    with tarfile.open(tar_path) as t:
        sums = parse_sum(t.extractfile(SUM_FILE).read().decode("latin1"))
        for m in t.getmembers():
            if m.isfile() and m.name.startswith(FONT_DIR):
                data = t.extractfile(m).read()
                rel = m.name[len("0800_appli/"):]
                crc, size = sums[rel]
                ok = (zlib.crc32(data) & 0xFFFFFFFF) == crc and len(data) == size
                print(f"[{'OK' if ok else 'BAD'}] {rel} {len(data)} bytes crc32={crc:08x}")
                if not ok:
                    sys.exit("checksum mismatch, do not use these files")
                (out / Path(rel).name).write_bytes(data)
    print(f"[+] fonts written to {out}")


if __name__ == "__main__":
    main()
