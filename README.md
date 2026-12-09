# Simplified Chinese UI on a Japanese-market Sony A7R III (ILCE-7RM3, J1, fw 3.10)

日版索尼 A7R III 开启简体中文菜单的实测记录（中文说明在后）。

**Status: working.** Tested on one camera on 2026-12-09. Simplified Chinese can be selected in the
camera's own language menu, and the menu renders correctly. Use at your own risk.

## Camera

| Item | Value |
|---|---|
| Model | ILCE-7RM3 (Japanese market) |
| Backup region | `CX62000_J1` |
| Firmware | 3.10 |
| Language flags before | 1 / 35 (Japanese only; no language menu item) |

## Root cause

This is the same issue analysed in [Sony-PMCA-RE #769](https://github.com/ma1co/Sony-PMCA-RE/issues/769)
for the A7C II, and it also applies to the A7R III:

- `/usr/share/app/fontlist.dat` in fw 3.10 maps every UI font to the read-only `/usr` image,
  except the two Chinese fonts:
  ```
  FONT_S_CHINESE  /tmp/images/MYingHeiC-GB18030-SJ_wIcon.ltt
  FONT_T_CHINESE  /tmp/images/MYingHeiC-Big5-SJ_wIcon.ltt
  ```
- On this J1 body `/tmp/images` existed but was **empty**.
- After "Unlock all languages", the language list draws each language name in its own font, so scrolling the
  list to the Chinese rows makes font loading fail and the camera reboots. This is the crash reported in
  [#441](https://github.com/ma1co/Sony-PMCA-RE/issues/441) ("Japan a7riii").
- The language strings themselves (`string_simplifiedchinese.uxc`, `string_traditionalchinese.uxc`) are
  present in the firmware. Only the fonts are missing.

## Fix

1. **Get the fonts from Sony's official updater** (`Update_ILCE7RM3V310.exe`, from any Sony support site).
   They are in the firmware package under `0800_appli/tmp/images/`. `extract_fonts.py` carves the firmware
   `.dat` out of the updater (the 2022 re-release is not recognised by fwtool's exe parser), decrypts it
   with [fwtool.py](https://github.com/ma1co/fwtool.py), and checks the files against the package's own
   `0801_appli_sum/appli.sum`:

   | File | Size | CRC32 (appli.sum) |
   |---|---|---|
   | `MYingHeiC-GB18030-SJ_wIcon.ltt` | 1958432 | `9eaa9f8a` |
   | `MYingHeiC-Big5-SJ_wIcon.ltt` | 1150740 | `3e97d1db` |
   | `Sony_DI_Icons.ttf` | 545464 | `dac73d5e` |

   (These differ from the A7C II files in #769; use the ones from your own model's updater.)
   The font files are Sony's and are not included here.

2. **Write them to `/tmp/images` in service mode** (`font_install.py install`). Each file is uploaded under a
   `.tmp` name, MD5-checked on the camera with `busybox md5sum`, renamed, `sync`ed, and checked again.
   The USB / driver handling reuses
   [a7r3-ram-extension-menu](https://github.com/Kevin2651486613/a7r3-ram-extension-menu) (temporary
   libusb-win32 driver, restored automatically afterwards).

3. **Enable all 35 language flags** (backup props `0x010D008F + i`, `i = 7` Simplified Chinese,
   `i = 8` Traditional Chinese) with the PMCA-RE `LanguageTweak` logic. `font_install.py` does this after the
   fonts are in place.

4. **Power off, remove the battery, boot.** First *scroll* the language list past the Chinese rows without
   selecting anything. If that does not reboot the camera, the fonts load and it is safe to select 简体中文.

## Notes

- `Exception: Cannot overwrite backup` from the PMCA-RE backup patch was a false alarm here (as also reported in
  [#451](https://github.com/ma1co/Sony-PMCA-RE/issues/451)): the change was in effect after a power cycle.
  Read the flags back before retrying.
- Do **not** delete the `/tmp/images` fonts while the UI is in Chinese, or nothing can be drawn (#769).
- A factory reset may clean `/tmp/images` (#769 suspects a cleanup path in the service library). Keep the
  extracted fonts so you can re-run step 2.
- If the a7r3-ram-extension-menu tools fail with `Get-PnpDevice ... timed out after 20 seconds`, the PC's device
  query is just slow (13 s here); raising `timeout=20` in `tools/win_usb_driver.py` to 90 fixed it.
- `/tmp` is a FAT partition; the files show as `---x-----x` in `ls`, which did not stop the UI from reading them.
- Single-camera report. Writing to a camera's flash in service mode can brick it.

## Files

| File | Purpose |
|---|---|
| `extract_fonts.py` | Offline: pull the three fonts out of the official updater and verify them |
| `font_install.py` | Service mode: `probe` (read-only) or `install` (fonts + language flags) |
| `lang_unlock.py` | Service mode: `read`, `unlock`, `nochinese` (PR #356 style), shared helpers |

Expected layout next to the scripts: `a7r3/` = a7r3-ram-extension-menu checkout, `pmcafull/` = copy of
Sony-PMCA-RE's `pmca/` package with `platform/__init__.py` emptied (to avoid its APK dependencies),
`fonts/` = output of `extract_fonts.py`. Windows, Python 3.10+, run as administrator.

## Credits

- [Sony-PMCA-RE #769](https://github.com/ma1co/Sony-PMCA-RE/issues/769) — root-cause analysis and the font-restore method (A7C II)
- [Sony-PMCA-RE](https://github.com/ma1co/Sony-PMCA-RE) — service mode, backup and language tweak code; [PR #356](https://github.com/ma1co/Sony-PMCA-RE/pull/356) for the J1 Chinese flags
- [fwtool.py](https://github.com/ma1co/fwtool.py) — firmware decryption
- [a7r3-ram-extension-menu](https://github.com/Kevin2651486613/a7r3-ram-extension-menu) — A7R3 service-mode / driver tooling

---

## 中文说明

**结论：日版 A7R III（地区 `CX62000_J1`，固件 3.10）可以用上简体中文菜单。** 2026-12-09 在一台机器上实测成功。

**原因：** 固件里的 `fontlist.dat` 把简体、繁体中文字体指向 `/tmp/images`，而日版机这个目录是空的。解锁全部语言后，语言列表一滑到中文那一行，加载字体失败，相机就重启（即 #441 的现象）。中文语言包本身在固件里，缺的只是字体。

**做法（照 #769 在 A7C II 上的成功案例复现）：**
1. 从索尼官方 3.10 升级程序里解出三个字体文件（`extract_fonts.py`），并用升级包自带的 `appli.sum` 核对大小和 CRC32。字体版权属于索尼，本仓库不提供，请从官方升级包自行提取。
2. 维修模式下把字体写进 `/tmp/images`（`font_install.py install`）。每个文件先写成临时名，在相机上 MD5 校验通过后再改名，改名后再校验一次。
3. 打开全部 35 个语言开关（第 7、8 位分别是简体、繁体中文）。
4. 拔电池重启。**先只往下滑过中文那一行，不要选**。不重启，再选「简体中文」。

**注意：**
- PMCA-RE 报 `Cannot overwrite backup` 在这里是假警报，重启后改动已生效。重试前先读回确认。
- 界面是中文时，千万不要删除这几个字体，否则所有界面都无法绘制。
- 恢复出厂设置可能会清空 `/tmp/images`。请保留解出的字体，以便再写一次。
- 这只是单台机器的结果。维修模式下写入有变砖风险，后果自负。
