"""ThinkPad: logo personalizado mediante la ISO de actualización de BIOS.

Flujo (el mismo que el manual con geteltorito, automatizado):
  1. Buscar en el catálogo de Lenovo el paquete de BIOS del tipo de máquina.
  2. Descargar la ISO "Bootable CD" (nombre xxURyyW.iso).
  3. Sacar la imagen de arranque El Torito (geteltorito).
  4. Meter LOGO.GIF/JPG/BMP en la carpeta FLASH de la partición FAT.
  5. Grabar a USB (imagen completa) o copiar los archivos a un USB FAT32.
El propio flasher de Lenovo es quien aplica el logo al arrancar del USB.
"""
from __future__ import annotations

import hashlib
import os
import re
import shutil
import tempfile
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass

from . import eltorito
from .fat import FatImage, FatError, first_partition_offset
from .i18n import tr

CATALOG = "https://download.lenovo.com/catalog/{mtm}_{os}.xml"
MOBILES = "https://download.lenovo.com/pccbbs/mobiles/"
UA = {"User-Agent": "Mozilla/5.0 BootLogoStudio"}
LOGO_NAMES = ("LOGO.BMP", "LOGO.JPG", "LOGO.GIF")

# Directorio de la imagen donde el flasher busca el logo.
FLASH_DIR = "FLASH"


def cache_dir() -> str:
    base = os.environ.get("LOCALAPPDATA") or os.environ.get("XDG_CACHE_HOME") \
        or os.path.expanduser("~/.cache")
    d = os.path.join(base, "BootLogoStudio")
    os.makedirs(d, exist_ok=True)
    return d


@dataclass
class BiosPackage:
    utility_id: str      # n24uj43w
    version: str         # 1.56
    date: str
    title: str

    @property
    def iso_name(self) -> str:
        # Convención de Lenovo: xxUJyyW = utilidad Windows, xxURyyW = ISO.
        return self.utility_id[:3] + "ur" + self.utility_id[5:] + ".iso"

    @property
    def iso_url(self) -> str:
        return MOBILES + self.iso_name

    @property
    def bios_id(self) -> str:
        # n24uj43w -> N24ET..; sólo informativo
        return self.utility_id[:3].upper()


def _get(url: str, timeout=30) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read()


def _exists(url: str) -> bool:
    try:
        req = urllib.request.Request(url, headers=UA, method="HEAD")
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status == 200
    except Exception:
        return False


def find_bios(mtm4: str) -> BiosPackage:
    """Paquete de BIOS más reciente para un tipo de máquina (4 caracteres)."""
    errors = []
    for os_name in ("Win11", "Win10", "Win7"):
        try:
            cat = ET.fromstring(_get(CATALOG.format(mtm=mtm4.upper(), os=os_name)))
        except Exception as e:
            errors.append(f"{os_name}: {e}")
            continue
        best = None
        for pkg in cat.iter("package"):
            if (pkg.findtext("category") or "").strip().upper() != "BIOS UEFI":
                continue
            loc = pkg.findtext("location") or ""
            try:
                d = ET.fromstring(_get(loc).decode("utf-8-sig"))
            except Exception as e:
                errors.append(f"{loc}: {e}")
                continue
            p = BiosPackage(d.get("id", ""), d.get("version", ""),
                            d.findtext("ReleaseDate") or "",
                            (d.findtext("Title/Desc") or "").strip())
            if re.fullmatch(r"[a-z0-9]{3}uj\d\dw", p.utility_id.lower()) and \
                    (best is None or _vkey(p.version) > _vkey(best.version)):
                best = p
        if best and _exists(best.iso_url):
            return best
        if best:
            errors.append(tr("No se encontró la ISO {url}", url=best.iso_url))
    raise LookupError(tr("No se encontró la ISO de BIOS para el tipo de máquina {mtm}. {err}",
                         mtm=mtm4, err="; ".join(errors[-3:])))


def _vkey(v: str):
    return tuple(int(x) for x in re.findall(r"\d+", v))


def download(url: str, progress=None, cancel=None) -> str:
    dest = os.path.join(cache_dir(), os.path.basename(url))
    if os.path.exists(dest) and os.path.getsize(dest) > 1 << 20:
        return dest
    tmp = dest + ".part"
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r, open(tmp, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        done = 0
        while True:
            if cancel and cancel():
                raise InterruptedError(tr("Descarga cancelada"))
            chunk = r.read(1 << 16)
            if not chunk:
                break
            f.write(chunk)
            done += len(chunk)
            if progress:
                progress(done, total)
    if total and os.path.getsize(tmp) != total:
        raise IOError(tr("Descarga incompleta"))
    os.replace(tmp, dest)
    return dest


@dataclass
class IsoInfo:
    path: str
    bios_dirs: list
    flasher_has_logo: bool
    existing_logo: str | None
    free_bytes: int
    readme: str


def inspect_iso(iso: str) -> IsoInfo:
    """Comprueba que la ISO es una actualización ThinkPad con soporte de logo."""
    with tempfile.TemporaryDirectory() as td:
        img = os.path.join(td, "boot.img")
        eltorito.extract(iso, img)
        off = first_partition_offset(img)
        with FatImage(img, off) as fs:
            try:
                names = [e.name for e in fs.listdir(fs._resolve_dir(FLASH_DIR))]
            except FatError:
                raise FatError(tr("La ISO no tiene carpeta FLASH: no parece una "
                               "actualización de BIOS ThinkPad"))
            dirs = [n for n in names if re.fullmatch(r"[A-Z0-9]{3}ET\w+", n)]
            has_logo = False
            for efi in ("EFI/BOOT/BOOTX64.EFI", f"{FLASH_DIR}/SHELLFLASH.EFI"):
                try:
                    if b"logo.gif" in fs.read(efi).lower():
                        has_logo = True
                        break
                except FatError:
                    pass
            try:
                readme = fs.read(f"{FLASH_DIR}/README.TXT").decode("latin-1")
            except FatError:
                readme = ""
            if "CUSTOM START UP" in readme.upper():
                has_logo = True
            existing = next((n for n in names if n in LOGO_NAMES), None)
            return IsoInfo(iso, dirs, has_logo, existing, fs.free_bytes(), readme)


def build_image(iso: str, logo: bytes | None, ext: str | None, out_img: str) -> str:
    """Genera la imagen USB arrancable con el logo dentro.

    logo=None genera una imagen sin logo (sirve para volver al de fábrica:
    el flasher pregunta si conservar el personalizado)."""
    eltorito.extract(iso, out_img)
    off = first_partition_offset(out_img)
    with FatImage(out_img, off) as fs:
        for n in LOGO_NAMES:
            fs.delete(f"{FLASH_DIR}/{n}")
        if logo is not None:
            if fs.free_bytes() < len(logo) + fs.cluster_size:
                raise FatError(tr("No cabe el logo en la imagen"))
            path = f"{FLASH_DIR}/LOGO.{ext.upper()}"
            fs.write(path, logo)
            if fs.read(path) != logo:
                raise FatError(tr("La verificación del logo escrito falló"))
    return out_img


def extract_tree(img: str, dest: str, progress=None) -> int:
    """Copia todos los archivos de la partición FAT de la imagen a una
    carpeta (p. ej., la raíz de un USB FAT32 ya formateado)."""
    off = first_partition_offset(img)
    n = 0
    with FatImage(img, off) as fs:
        def walk(cluster, rel):
            nonlocal n
            for e in fs.listdir(cluster):
                if e.name in (".", ".."):
                    continue
                target = os.path.join(dest, rel, e.display)
                if e.is_dir:
                    os.makedirs(target, exist_ok=True)
                    walk(e.cluster, os.path.join(rel, e.display))
                else:
                    data = fs.read("/".join([*rel.split(os.sep), e.name]).strip("/"))
                    with open(target, "wb") as f:
                        f.write(data)
                    n += 1
                    if progress:
                        progress(n, e.name)
        walk(0, "")
    return n


def sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()
