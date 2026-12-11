# Boot Logo Studio

**English** · [Español](README.es.md)

A graphical editor for the BIOS/UEFI boot logo, for Linux and Windows. It
detects your computer, picks its manufacturer's method, fits the image to the
firmware's limits, and then either prepares the USB drive or applies the
change. The interface is available in English and Spanish, follows the system
language, and can be switched from the top-right corner.

## Downloads

**Releases** has packages for each system:

| System | File |
|---|---|
| Windows | `BootLogoStudio-x.y.z-Setup.exe` (installer) or `…-portable.exe` |
| Arch Linux | `boot-logo-studio-x.y.z-1-any.pkg.tar.zst` → `sudo pacman -U …` |
| Debian / Ubuntu / Mint | `boot-logo-studio_x.y.z_amd64.deb` → `sudo apt install ./…` |
| Fedora / openSUSE | `boot-logo-studio-x.y.z-1.x86_64.rpm` → `sudo dnf install ./…` |
| Any Linux | `BootLogoStudio-x.y.z-x86_64.AppImage` or the `.tar.gz` |

## Manufacturers

| Profile | Status | How |
|---|---|---|
| Lenovo ThinkPad | Automatic | BIOS ISO → El Torito → `FLASH/LOGO.xxx` → USB → official flasher |
| HP business | Automatic (Windows) | HPCMSL `Set-HPFirmwareBootLogo` (JPEG, ≤1024×768, ≤32,751 B) |
| ASUS boards / NUC / Gigabyte / Lenovo consumer | Guided | Prepares the file, saves it to a USB drive and explains the steps |
| Dell, MSI, ASRock, HP consumer | Not supported | No end-user method; the app does not modify ROMs |

## ThinkPad

1. Finds the BIOS package in Lenovo's catalog
   (`download.lenovo.com/catalog/<MTM>_Win11.xml`) and derives the ISO name
   (`n24uj43w` → `n24ur43w.iso`).
2. Extracts the El Torito boot image with `eltorito.py`, a pure-Python
   geteltorito.
3. Writes `LOGO.GIF|JPG|BMP` into the `FLASH` folder of the FAT16 partition
   with `fat.py`, a pure-Python FAT12/16/32 editor that needs no root and no
   mtools.
4. USB drive: it can write the whole image (pkexec dd, verified with cmp),
   copy the files to a FAT32 drive without erasing it, or just save the `.img`.

Lenovo's flasher asks “A custom start up image file was found… Do you
apply…?” (answer Y). To go back to the factory logo, create a USB drive
without a logo and answer N to “Keep the custom start up image file?”.

The flasher's only fixed limit is 60 KB. Lenovo's README sets no resolution.

## Development

Run from source with `./boot-logo-studio` (Linux) or `BootLogoStudio.bat`
(Windows), after `pip install -r requirements.txt`. Tests:
`python -I tests/test_core.py` (they need dosfstools, mtools and xorriso).

To publish a version, bump `__version__` in `bootlogostudio/__init__.py` and
`pkgver` in `packaging/arch/PKGBUILD`, then push a `vX.Y.Z` tag: the workflow
in `.github/workflows/build.yml` builds everything and creates the release.

Translations live in `bootlogostudio/i18n.py`. The Spanish text in the code is
the key, and the tests fail if a string has no English translation.
