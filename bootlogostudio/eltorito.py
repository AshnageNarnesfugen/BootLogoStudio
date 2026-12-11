"""Extracción de la imagen de arranque El Torito de una ISO.

Reimplementación en Python puro de geteltorito (Rainer Krienke), para no
depender de Perl ni de herramientas externas, también en Windows.
"""
from __future__ import annotations

import struct
from dataclasses import dataclass

from .i18n import tr

SECTOR = 2048
VSECTOR = 512

MEDIA = {0: "no-emulation", 1: "1.2MB floppy", 2: "1.44MB floppy",
         3: "2.88MB floppy", 4: "hard disk"}
MEDIA_SIZE = {1: 1200 * 1024, 2: 1440 * 1024, 3: 2880 * 1024}


class ElToritoError(Exception):
    pass


@dataclass
class BootEntry:
    platform: int
    media: int
    load_segment: int
    sector_count: int   # sectores virtuales de 512 bytes
    load_rba: int       # sector ISO (2048 bytes)

    @property
    def media_name(self) -> str:
        return MEDIA.get(self.media, f"desconocido ({self.media})")


def _read(f, lba: int, count: int = 1) -> bytes:
    f.seek(lba * SECTOR)
    return f.read(count * SECTOR)


def boot_entry(path: str) -> BootEntry:
    with open(path, "rb") as f:
        brvd = _read(f, 17)
        if brvd[0] != 0 or brvd[1:6] != b"CD001" or \
                not brvd[7:30].startswith(b"EL TORITO SPECIFICATION"):
            raise ElToritoError(tr("La ISO no tiene registro de arranque El Torito"))
        cat_lba = struct.unpack_from("<I", brvd, 0x47)[0]
        cat = _read(f, cat_lba)
    if cat[0] != 1 or cat[0x1E:0x20] != b"\x55\xAA":
        raise ElToritoError(tr("Catálogo de arranque inválido"))
    platform = cat[1]
    words = struct.unpack_from("<16H", cat, 0)
    if sum(words) & 0xFFFF:
        raise ElToritoError(tr("Checksum del catálogo de arranque incorrecto"))
    e = cat[0x20:0x40]
    if e[0] != 0x88:
        raise ElToritoError(tr("La entrada de arranque por defecto no es arrancable"))
    media = e[1] & 0x0F
    # Entrada: indicador(1) medio(1) segmento(2) tipo de sistema(1) libre(1)
    #          sectores(2) LBA(4)
    seg = struct.unpack_from("<H", e, 2)[0]
    count = struct.unpack_from("<H", e, 6)[0]
    rba = struct.unpack_from("<I", e, 8)[0]
    return BootEntry(platform, media, seg or 0x7C0, count, rba)


def image_size(path: str, entry: BootEntry) -> int:
    if entry.media in MEDIA_SIZE:
        return MEDIA_SIZE[entry.media]
    if entry.media == 4:
        # Emulación de disco duro: el tamaño sale de la 1.ª partición del MBR.
        with open(path, "rb") as f:
            f.seek(entry.load_rba * SECTOR)
            mbr = f.read(512)
        if mbr[510:512] != b"\x55\xAA":
            raise ElToritoError(tr("La imagen de disco duro no tiene MBR válido"))
        start, nsect = struct.unpack_from("<II", mbr, 0x1BE + 8)
        return (start + nsect) * VSECTOR
    return entry.sector_count * VSECTOR


def extract(path: str, out: str) -> BootEntry:
    entry = boot_entry(path)
    size = image_size(path, entry)
    with open(path, "rb") as f, open(out, "wb") as o:
        f.seek(entry.load_rba * SECTOR)
        remaining = size
        while remaining:
            chunk = f.read(min(remaining, 1 << 20))
            if not chunk:
                raise ElToritoError(tr("La ISO está truncada"))
            o.write(chunk)
            remaining -= len(chunk)
    return entry
