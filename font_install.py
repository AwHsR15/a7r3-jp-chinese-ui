"""Restore the Chinese UI fonts to /tmp/images on an ILCE-7RM3 (method of Sony-PMCA-RE issue #769).

Files come from the official ILCE-7RM3 v3.10 updater (0800_appli/tmp/images) and were
checked against its appli.sum (size + CRC32). Each file is uploaded to a .tmp name,
MD5-verified on the camera, then renamed into place and verified again.
Then all 35 language flags are enabled (current UI language is NOT changed).
Usage: python font_install.py probe|install
"""
import hashlib
import io
import re
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "a7r3" / "tools"))
import a7r3_addon_console as con  # noqa: E402

sys.path.insert(0, str(ROOT))
from lang_unlock import Adapter, describe  # noqa: E402

BB = "/bin/busybox"
DEST = "/tmp/images"
FONTS = {  # name: (size, crc32 from official appli.sum)
    "MYingHeiC-GB18030-SJ_wIcon.ltt": (0x1DE220, 0x9EAA9F8A),
    "MYingHeiC-Big5-SJ_wIcon.ltt": (0x118F14, 0x3E97D1DB),
    "Sony_DI_Icons.ttf": (0x852B8, 0xDAC73D5E),
}


def remote_md5(sh, path):
    out = sh(f"if [ -f {path} ]; then {BB} md5sum {path}; fi")
    m = re.search(r"([0-9a-f]{32})\s+" + re.escape(path), out)
    return m.group(1) if m else None


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "probe"
    payload = {}
    for name, (size, crc) in FONTS.items():
        data = (ROOT / "fonts" / name).read_bytes()
        if len(data) != size or (zlib.crc32(data) & 0xFFFFFFFF) != crc:
            print(f"[!] local file {name} does not match appli.sum, abort")
            return 2
        payload[name] = (data, hashlib.md5(data).hexdigest())
    print("[+] local fonts match official appli.sum")

    with con.SonyDriverGuard(auto_restore=True):
        seen = set()
        ctx, backend, sh = con.open_service_session(
            on_wait_senser=lambda: con.ensure_service_mode_driver_ready(seen)
        )
        try:
            print(sh(f"{BB} grep -E 'CHINESE' /usr/share/app/fontlist.dat"))
            print(sh(f"{BB} ls -la {DEST} 2>&1; {BB} ls -la /tmp 2>&1"))
            state = {n: remote_md5(sh, f"{DEST}/{n}") for n in FONTS}
            for n, (_, want) in payload.items():
                print(f"[*] {n}: camera md5={state[n]} want={want} {'OK' if state[n] == want else 'MISSING/DIFF'}")
            if mode == "probe":
                describe(Adapter(backend.dev))
                return 0

            print(sh(f"{BB} mkdir -p {DEST}; echo RC_$?"))
            for n, (data, want) in payload.items():
                final = f"{DEST}/{n}"
                if state[n] == want:
                    print(f"[*] {n} already correct, skip")
                    continue
                tmp = final + ".tmp"
                print(f"[*] uploading {n} ({len(data)} bytes)...")
                backend.writeFile(tmp, io.BytesIO(data))
                got = remote_md5(sh, tmp)
                if got != want:
                    sh(f"{BB} rm -f {tmp}")
                    raise RuntimeError(f"md5 mismatch after upload of {n}: {got}")
                print(sh(f"{BB} mv -f {tmp} {final}; {BB} sync; echo RC_$?"))
                got = remote_md5(sh, final)
                if got != want:
                    raise RuntimeError(f"md5 mismatch after rename of {n}: {got}")
                print(f"[+] {n} installed and verified")
            print(sh(f"{BB} sync; {BB} ls -la {DEST}"))

            ad = Adapter(backend.dev)
            ti, lt, model, avail = describe(ad)
            if avail and not lt.enabled():
                print("[*] enabling all 35 language flags (incl. zh-Hans / zh-Hant)...")
                ti.setEnabled("language", True)
                try:
                    ti.apply()
                    print("[+] applied")
                except Exception as exc:
                    print(f"[!] apply reported: {exc} (others saw it take effect after power cycle)")
                describe(ad)
            return 0
        finally:
            ctx.__exit__(None, None, None)


if __name__ == "__main__":
    rc = main()
    print(f"[*] done rc={rc}")
    sys.exit(rc)
