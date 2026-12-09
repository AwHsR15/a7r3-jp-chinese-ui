"""Unlock all UI languages on a Sony ILCE-7RM3 via service mode.

Reuses the a7r3-ram-extension-menu USB/driver flow (temporary libusb-win32,
auto-restored) and the LanguageTweak logic from ma1co/Sony-PMCA-RE.
Usage: python lang_unlock.py read|unlock|restore
"""
import datetime
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "a7r3" / "tools"))
import a7r3_addon_console as con  # noqa: E402

sys.path.insert(0, str(ROOT))
from pmcafull.platform.backup import BackupInterface, BackupPatchDataInterface  # noqa: E402
from pmcafull.platform.tweaks import TweakInterface  # noqa: E402


class Adapter:
    """Backup API of PMCA-RE's SenserPlatformBackend on top of the vendored camera object."""

    def __init__(self, cam):
        self.dev = cam

    def readBackup(self, id):
        return self.dev.readBackup(id)

    def writeBackup(self, id, data):
        self.dev.writeBackup(id, data)

    def syncBackup(self):
        self.dev.saveBackup(0)

    def getBackupStatus(self):
        return self.dev.getBackupPresetDataStatus()

    def getBackupData(self):
        return self.dev.getBackupPresetData(True)

    def setBackupData(self, data):
        self.dev.setBackupPresetData(2, data)

    def setBackupProtection(self, enable):
        self.dev.setBackupId1(enable)


def describe(ad):
    ti = TweakInterface(ad)
    bi = BackupInterface(BackupPatchDataInterface(ad))
    lt = ti._tweaks["language"][1]
    model = bytes(bi.readProp("modelName")).split(b"\0")[0].decode("latin1", "replace")
    region = bi.getRegion()
    avail = lt.available()
    print(f"[*] modelName={model!r} region={region!r}")
    print(f"[*] language tweak available={avail}")
    if avail:
        print(f"[*] language: {lt.strValue()} enabled(all)={lt.enabled()}")
        print(f"[*] raw flags: {list(bytearray(lt.read()))}")
    return ti, lt, model, avail


def probe(sh):
    """Read-only look at the font setup (issue #769: zh fonts expected in /tmp/images)."""
    cmds = [
        "/bin/busybox grep -i -E 'CHINESE|images|JAPAN' /usr/share/app/fontlist.dat 2>&1",
        "/bin/busybox ls -la /tmp/images 2>&1",
        "/bin/busybox ls -la /tmp 2>&1",
        "/bin/busybox --list 2>&1 | /bin/busybox tr '\\n' ' '",
    ]
    for c in cmds:
        print(f"$ {c}")
        try:
            print(sh(c, 20))
        except Exception as exc:
            print(f"[!] {exc}")


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "read"
    with con.SonyDriverGuard(auto_restore=True):
        seen = set()
        ctx, backend, sh = con.open_service_session(
            on_wait_senser=lambda: con.ensure_service_mode_driver_ready(seen)
        )
        try:
            ad = Adapter(backend.dev)
            out = ROOT / "camera_backup"
            out.mkdir(exist_ok=True)
            ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            raw = ad.getBackupData()
            (out / f"backup_preset_{ts}.bin").write_bytes(raw)
            print(f"[+] saved settings backup ({len(raw)} bytes) -> camera_backup/backup_preset_{ts}.bin")

            ti, lt, model, avail = describe(ad)
            try:
                cur = bytearray(ad.readBackup(0x010D008E))
                print(f"[*] current language prop 0x010D008E = {list(cur)}")
            except Exception as exc:
                print(f"[!] cannot read current language prop: {exc}")
            probe(sh)
            if mode == "read":
                return 0
            if mode == "nochinese":
                if "ILCE-7RM3" not in model.upper() or not avail:
                    print("[!] refusing to write")
                    return 2
                flags = bytearray([1] * 35)
                flags[7] = 2  # Simplified Chinese
                flags[8] = 2  # Traditional Chinese
                ti._tweaks["language"][1]._backup.writeProp("language", flags)
                ti.apply()
                print("[+] applied: all languages except zh-Hans / zh-Hant")
                describe(ad)
                return 0
            if "ILCE-7RM3" not in model.upper():
                print("[!] model is not ILCE-7RM3, refusing to write")
                return 2
            if not avail:
                print("[!] language tweak not available on this camera, nothing written")
                return 3
            want = mode == "unlock"
            if lt.enabled() == want:
                print("[*] already in requested state, nothing written")
                return 0
            ti.setEnabled("language", want)
            ti.apply()
            print("[+] applied")
            describe(ad)
            return 0
        finally:
            ctx.__exit__(None, None, None)


if __name__ == "__main__":
    rc = main()
    print(f"[*] done rc={rc}")
    sys.exit(rc)
