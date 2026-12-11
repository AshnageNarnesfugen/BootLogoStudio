"""Pruebas del núcleo: FAT, El Torito, codificación del logo e interfaz.

Necesita mkfs.fat y fsck.fat (dosfstools), mtools y xorriso.
Ejecutar desde la raíz del repo:  python -I tests/test_core.py
"""
import os
import random
import shutil
import struct
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from PIL import Image, ImageDraw  # noqa: E402

from bootlogostudio import eltorito, imaging, lenovo  # noqa: E402
from bootlogostudio.fat import FatImage, first_partition_offset  # noqa: E402

TMP = tempfile.mkdtemp(prefix="bls-test-")


def run(*cmd):
    subprocess.run(cmd, check=True, capture_output=True)


def fsck(path):
    r = subprocess.run(["fsck.fat", "-n", path], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


def test_fat_types():
    for kind, size, nfiles in ((12, "1440", 30), (16, "40000", 100), (32, "300000", 600)):
        p = os.path.join(TMP, f"v{kind}.img")
        run("mkfs.fat", "-C", "-F", str(kind), p, size)
        blob = os.urandom(59000)
        with FatImage(p) as fs:
            assert fs.type == kind
            for i in range(nfiles):  # en FAT32 obliga a extender el directorio
                fs.write(f"F{i}.BIN", os.urandom(random.randint(0, 3000)))
            fs.write("LOGO.BMP", blob)
            fs.write("LOGO.BMP", blob[:100])
            fs.delete("F3.BIN")
            assert fs.read("LOGO.BMP") == blob[:100]
        fsck(p)
        print(f"  FAT{kind} ok")


def make_thinkpad_like_iso() -> str:
    """ISO con arranque El Torito en emulación de disco duro (MBR + FAT16),
    con la misma estructura que una ISO de BIOS ThinkPad."""
    part_sectors = 40000
    img = os.path.join(TMP, "hd.img")
    with open(img, "wb") as f:
        f.truncate((32 + part_sectors) * 512)
    run("mkfs.fat", "-F", "16", "--offset", "32", img, str(part_sectors // 2))
    with open(img, "r+b") as f:
        mbr = bytearray(512)
        struct.pack_into("<B3sB3sII", mbr, 0x1BE, 0x80, b"\0\0\0", 0x06, b"\0\0\0",
                         32, part_sectors)
        mbr[510:512] = b"\x55\xAA"
        f.write(mbr)
    env = dict(os.environ, MTOOLS_SKIP_CHECK="1")
    spec = f"{img}@@{32 * 512}"
    subprocess.run(["mmd", "-i", spec, "::FLASH", "::FLASH/N24ET81W", "::EFI", "::EFI/BOOT"],
                   check=True, env=env)
    files = {"README.TXT": b"NOTES ON CUSTOM START UP IMAGES\r\n",
             "BOOTX64.EFI": b"MZ...logo.gif logo.jpg logo.bmp...",
             "SHELLFLASH.EFI": b"MZ shell", "OLDLOGO.GIF": b"GIF89a"}
    for name, data in files.items():
        p = os.path.join(TMP, name)
        with open(p, "wb") as f:
            f.write(data)
    subprocess.run(["mcopy", "-i", spec, os.path.join(TMP, "README.TXT"),
                    os.path.join(TMP, "SHELLFLASH.EFI"), "::FLASH/"], check=True, env=env)
    subprocess.run(["mcopy", "-i", spec, os.path.join(TMP, "BOOTX64.EFI"), "::EFI/BOOT/"],
                   check=True, env=env)
    subprocess.run(["mcopy", "-i", spec, os.path.join(TMP, "OLDLOGO.GIF"),
                    "::FLASH/LOGO.GIF"], check=True, env=env)
    root = os.path.join(TMP, "isoroot")
    os.makedirs(root)
    shutil.copy(img, os.path.join(root, "boot.img"))
    iso = os.path.join(TMP, "test.iso")
    run("xorriso", "-as", "mkisofs", "-quiet", "-b", "boot.img", "-hard-disk-boot",
        "-o", iso, root)
    return iso, img


def test_eltorito_and_lenovo():
    iso, original = make_thinkpad_like_iso()
    out = os.path.join(TMP, "out.img")
    entry = eltorito.extract(iso, out)
    assert entry.media == 4, entry
    with open(original, "rb") as a, open(out, "rb") as b:
        assert a.read() == b.read(), "la imagen extraída no coincide"
    info = lenovo.inspect_iso(iso)
    assert info.flasher_has_logo and info.bios_dirs == ["N24ET81W"], info
    assert info.existing_logo == "LOGO.GIF"
    logo = os.urandom(50000)
    lenovo.build_image(iso, logo, "JPG", out)
    off = first_partition_offset(out)
    with FatImage(out, off) as fs:
        assert fs.read("FLASH/LOGO.JPG") == logo
        assert fs.find("FLASH/LOGO.GIF") is None, "el logo antiguo debe borrarse"
        assert fs.find("FLASH/SHELLFLASH.EFI").long_name == "SHELLFLASH.EFI"
    part = os.path.join(TMP, "part.img")
    with open(out, "rb") as f, open(part, "wb") as g:
        f.seek(off)
        g.write(f.read())
    fsck(part)
    tree = os.path.join(TMP, "tree")
    os.makedirs(tree)
    lenovo.extract_tree(out, tree)
    assert open(os.path.join(tree, "FLASH", "LOGO.JPG"), "rb").read() == logo
    assert os.path.exists(os.path.join(tree, "FLASH", "SHELLFLASH.EFI"))
    print("  El Torito + Lenovo ok")


def test_imaging():
    src = Image.new("RGBA", (1200, 800), (0, 0, 0, 0))
    ImageDraw.Draw(src).ellipse((100, 100, 1100, 700), fill=(230, 30, 60, 255))
    lim = imaging.Limits(768, 432, 60 * 1024)
    enc, _ = imaging.encode_fitting(src, imaging.Layout(768, 432), lim)
    imaging.verify(enc.data, lim)
    hp = imaging.Limits(1024, 768, 32751, ["JPEG"])
    noise = Image.effect_noise((1024, 768), 80).convert("RGBA")
    enc, _ = imaging.encode_fitting(noise, imaging.Layout(1024, 768), hp)
    assert enc.fmt == "JPEG" and len(enc.data) <= 32751
    assert "progressive" not in Image.open(__import__("io").BytesIO(enc.data)).info
    print("  imagen ok")


def test_translations():
    """Todo texto que pasa por tr() y todo texto de perfil tiene traducción,
    con las mismas variables {x} en ambos idiomas."""
    import ast
    import re
    import string
    from bootlogostudio import i18n
    from bootlogostudio.vendors import PROFILES, STATUS_LABEL
    from bootlogostudio.imaging import FIT_MODES
    keys = set()
    pkg = os.path.join(ROOT, "bootlogostudio")
    for f in os.listdir(pkg):
        if not f.endswith(".py") or f == "i18n.py":
            continue
        tree = ast.parse(open(os.path.join(pkg, f), encoding="utf-8").read())
        for n in ast.walk(tree):
            if isinstance(n, ast.Call) and getattr(n.func, "id", None) == "tr" and n.args \
                    and isinstance(n.args[0], ast.Constant):
                keys.add(n.args[0].value)
    for p in PROFILES:
        keys.update(x for x in [p.name, p.method, p.os_note, *p.steps, *p.notes,
                                *[s for s in p.sources if not s.startswith("http")]] if x)
    keys.update(STATUS_LABEL.values())
    keys.update(FIT_MODES.values())
    keys -= {"Lenovo ThinkPad", "Intel / ASUS NUC", "Lenovo IdeaPad / Legion / Yoga",
             "Dell", "MSI", "ASRock", "Secure Boot"}
    missing = sorted(k for k in keys if k not in i18n.EN)
    assert not missing, "Faltan traducciones:\n" + "\n".join(missing)
    fields = lambda t: sorted(x[1] for x in string.Formatter().parse(t) if x[1])
    for k, v in i18n.EN.items():
        assert fields(k) == fields(v), f"Variables distintas: {k!r} / {v!r}"
    i18n.init("en")
    assert i18n.tr("Descargando {iso}: {a} de {b}", iso="x.iso", a="1", b="2") == \
        "Downloading x.iso: 1 of 2"
    i18n.init("es")
    print(f"  traducciones ok ({len(keys)} textos)")


def test_gui():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    from bootlogostudio import gui
    app = QApplication.instance() or QApplication([])
    from bootlogostudio import i18n
    for lang in ("es", "en"):
        i18n.init(lang)
        w = gui.MainWindow()
        w.show()
        for i in range(w.mach.combo.count()):
            w.mach.combo.setCurrentIndex(i)
            for step in range(3):
                w.steps.setCurrentRow(step)
                app.processEvents()
        w.close()
    i18n.init("es")
    print("  interfaz ok (es, en)")


if __name__ == "__main__":
    try:
        os.environ["BOOTLOGOSTUDIO_LANG"] = "es"
        for t in (test_fat_types, test_eltorito_and_lenovo, test_imaging, test_translations,
                  test_gui):
            print(t.__name__)
            t()
        print("TODO OK")
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
