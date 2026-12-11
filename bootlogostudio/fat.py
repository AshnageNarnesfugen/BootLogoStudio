"""Editor mínimo de sistemas de archivos FAT12/16/32 dentro de una imagen.

Sólo hace lo que hace falta para el logo: listar, leer, borrar y escribir
archivos con nombre 8.3 en un directorio existente. Puro Python, sin mtools
ni permisos de root, así funciona igual en Linux y en Windows.
"""
from __future__ import annotations

import struct
from dataclasses import dataclass

from .i18n import tr

ATTR_RO, ATTR_HIDDEN, ATTR_SYS, ATTR_VOL, ATTR_DIR, ATTR_ARCH = 1, 2, 4, 8, 16, 32
ATTR_LFN = 0x0F


class FatError(Exception):
    pass


@dataclass
class DirEntry:
    name: str           # "LOGO.BMP"
    attr: int
    cluster: int
    size: int
    offset: int         # posición absoluta de la entrada de 32 bytes
    lfn_offsets: list   # entradas LFN que la preceden
    long_name: str = "" # nombre largo (VFAT), si lo tiene

    @property
    def display(self) -> str:
        return self.long_name or self.name

    def matches(self, name: str) -> bool:
        n = name.upper()
        return n == self.name.upper() or (self.long_name and n == self.long_name.upper())

    @property
    def is_dir(self) -> bool:
        return bool(self.attr & ATTR_DIR)


def to_83(name: str) -> bytes:
    name = name.upper()
    base, _, ext = name.rpartition(".") if "." in name else (name, "", "")
    if not base or len(base) > 8 or len(ext) > 3:
        raise FatError(tr("'{name}' no es un nombre 8.3 válido", name=name))
    ok = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789$%'-_@~`!(){}^#&")
    if not set(base + ext) <= ok:
        raise FatError(tr("'{name}' tiene caracteres no válidos en 8.3", name=name))
    return base.ljust(8).encode() + ext.ljust(3).encode()


def from_83(raw: bytes, nt: int = 0) -> str:
    base = raw[:8].decode("latin-1").rstrip()
    ext = raw[8:11].decode("latin-1").rstrip()
    # Bits de Windows NT para nombres 8.3 en minúsculas (p. ej. BCP.evs).
    if nt & 0x08:
        base = base.lower()
    if nt & 0x10:
        ext = ext.lower()
    if base.startswith("\x05"):
        base = "\xe5" + base[1:]
    return f"{base}.{ext}" if ext else base


class FatImage:
    def __init__(self, path: str, offset: int = 0):
        self.path = path
        self.offset = offset
        self.f = open(path, "r+b")
        self._parse()

    def close(self):
        self.f.flush()
        self.f.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    # ---------------------------------------------------------------- BPB
    def _parse(self):
        bs = self._pread(0, 512)
        if bs[510:512] != b"\x55\xAA":
            raise FatError(tr("Sector de arranque FAT inválido"))
        (self.bps, self.spc, self.reserved, self.nfats, self.root_entries,
         tot16, _media, fat16) = struct.unpack_from("<HBHBHHBH", bs, 11)
        tot32 = struct.unpack_from("<I", bs, 32)[0]
        if self.bps not in (512, 1024, 2048, 4096) or self.spc == 0:
            raise FatError(tr("BPB FAT inválido"))
        self.total = tot16 or tot32
        if fat16:
            self.fat_sectors = fat16
            self.root_cluster = 0
        else:
            self.fat_sectors = struct.unpack_from("<I", bs, 36)[0]
            self.root_cluster = struct.unpack_from("<I", bs, 44)[0]
        self.fsinfo = struct.unpack_from("<H", bs, 48)[0] if not fat16 else 0
        self.cluster_size = self.bps * self.spc
        self.fat_start = self.reserved * self.bps
        root_dir_sectors = (self.root_entries * 32 + self.bps - 1) // self.bps
        self.root_start = self.fat_start + self.nfats * self.fat_sectors * self.bps
        self.data_start = self.root_start + root_dir_sectors * self.bps
        data_sectors = self.total - (self.data_start // self.bps)
        self.nclusters = data_sectors // self.spc
        if self.nclusters < 4085:
            self.type = 12
        elif self.nclusters < 65525:
            self.type = 16
        else:
            self.type = 32
        if self.type == 32 and not self.root_cluster:
            raise FatError(tr("FAT32 sin clúster raíz"))
        fat_bytes = self.fat_sectors * self.bps
        self.fat = bytearray(self._pread(self.fat_start, fat_bytes))
        self.eoc = {12: 0xFFF, 16: 0xFFFF, 32: 0x0FFFFFFF}[self.type]

    def _pread(self, pos: int, n: int) -> bytes:
        self.f.seek(self.offset + pos)
        data = self.f.read(n)
        if len(data) != n:
            raise FatError(tr("Imagen truncada"))
        return data

    def _pwrite(self, pos: int, data: bytes):
        self.f.seek(self.offset + pos)
        self.f.write(data)

    # ---------------------------------------------------------------- FAT
    def _get(self, c: int) -> int:
        if self.type == 12:
            v = struct.unpack_from("<H", self.fat, c + c // 2)[0]
            return v >> 4 if c & 1 else v & 0xFFF
        if self.type == 16:
            return struct.unpack_from("<H", self.fat, c * 2)[0]
        return struct.unpack_from("<I", self.fat, c * 4)[0] & 0x0FFFFFFF

    def _set(self, c: int, v: int):
        if self.type == 12:
            i = c + c // 2
            old = struct.unpack_from("<H", self.fat, i)[0]
            new = (old & 0x000F) | (v << 4) if c & 1 else (old & 0xF000) | (v & 0xFFF)
            struct.pack_into("<H", self.fat, i, new)
        elif self.type == 16:
            struct.pack_into("<H", self.fat, c * 2, v)
        else:
            old = struct.unpack_from("<I", self.fat, c * 4)[0]
            struct.pack_into("<I", self.fat, c * 4, (old & 0xF0000000) | (v & 0x0FFFFFFF))

    def _is_end(self, v: int) -> bool:
        return v >= self.eoc - 7

    def _flush_fat(self):
        for i in range(self.nfats):
            self._pwrite(self.fat_start + i * self.fat_sectors * self.bps, bytes(self.fat))
        if self.type == 32 and self.fsinfo not in (0, 0xFFFF):
            # Invalida la pista de clústeres libres de FSInfo ("desconocido"),
            # que es lo que pide la especificación si no se mantiene.
            pos = self.fsinfo * self.bps
            if self._pread(pos, 4) == b"RRaA":
                self._pwrite(pos + 488, b"\xff" * 8)

    def chain(self, start: int) -> list[int]:
        out, c = [], start
        while 2 <= c < self.nclusters + 2:
            if c in out:
                raise FatError(tr("Cadena de clústeres en bucle"))
            out.append(c)
            c = self._get(c)
            if self._is_end(c):
                break
        return out

    def free_bytes(self) -> int:
        free = sum(1 for c in range(2, self.nclusters + 2) if self._get(c) == 0)
        return free * self.cluster_size

    def _alloc(self, n: int) -> list[int]:
        got = []
        for c in range(2, self.nclusters + 2):
            if self._get(c) == 0:
                got.append(c)
                if len(got) == n:
                    break
        if len(got) < n:
            raise FatError(tr("No queda espacio libre en la imagen FAT"))
        for a, b in zip(got, got[1:]):
            self._set(a, b)
        self._set(got[-1], self.eoc)
        return got

    def _cpos(self, c: int) -> int:
        return self.data_start + (c - 2) * self.cluster_size

    # ---------------------------------------------------------- directorios
    def _dir_regions(self, cluster: int) -> list[tuple[int, int]]:
        """(posición, longitud) de las zonas que ocupa un directorio."""
        if cluster == 0 and self.type != 32:
            return [(self.root_start, self.root_entries * 32)]
        if cluster == 0:
            cluster = self.root_cluster
        return [(self._cpos(c), self.cluster_size) for c in self.chain(cluster)]

    def _slots(self, cluster: int):
        for pos, ln in self._dir_regions(cluster):
            raw = self._pread(pos, ln)
            for i in range(0, ln, 32):
                yield pos + i, raw[i:i + 32]

    def listdir(self, cluster: int = 0) -> list[DirEntry]:
        out, lfn, parts = [], [], []
        for off, e in self._slots(cluster):
            if e[0] == 0:
                break
            if e[0] == 0xE5:
                lfn, parts = [], []
                continue
            attr = e[11]
            if attr == ATTR_LFN:
                lfn.append(off)
                parts.append((e[13], e[1:11] + e[14:26] + e[28:32]))
                continue
            if attr & ATTR_VOL:
                lfn, parts = [], []
                continue
            raw = e[:11]
            csum = 0
            for b in raw:
                csum = (((csum & 1) << 7) + (csum >> 1) + b) & 0xFF
            long = ""
            if parts and all(c == csum for c, _ in parts):
                u = b"".join(p for _, p in reversed(parts)).decode("utf-16-le", "replace")
                long = u.split("\x00", 1)[0].rstrip("\uffff")
            hi, lo = struct.unpack_from("<H", e, 20)[0], struct.unpack_from("<H", e, 26)[0]
            out.append(DirEntry(from_83(raw, e[12]), attr, (hi << 16) | lo,
                                struct.unpack_from("<I", e, 28)[0], off,
                                lfn if long else [], long))
            lfn, parts = [], []
        return out

    def _resolve_dir(self, path: str) -> int:
        cluster = 0
        for part in [p for p in path.replace("\\", "/").split("/") if p]:
            for e in self.listdir(cluster):
                if e.is_dir and e.matches(part):
                    cluster = e.cluster
                    break
            else:
                raise FatError(tr("No existe el directorio '{path}' en la imagen", path=path))
        return cluster

    def find(self, path: str) -> DirEntry | None:
        d, _, name = path.replace("\\", "/").rpartition("/")
        for e in self.listdir(self._resolve_dir(d)):
            if e.matches(name):
                return e
        return None

    def read(self, path: str) -> bytes:
        e = self.find(path)
        if e is None or e.is_dir:
            raise FatError(tr("No existe el archivo '{path}'", path=path))
        data = b"".join(self._pread(self._cpos(c), self.cluster_size)
                        for c in self.chain(e.cluster)) if e.cluster else b""
        return data[:e.size]

    def delete(self, path: str) -> bool:
        e = self.find(path)
        if e is None:
            return False
        if e.is_dir:
            raise FatError("delete() no borra directorios")
        for off in e.lfn_offsets + [e.offset]:
            self._pwrite(off, b"\xE5")
        for c in self.chain(e.cluster) if e.cluster else []:
            self._set(c, 0)
        self._flush_fat()
        return True

    def _free_slot(self, cluster: int) -> int:
        for off, e in self._slots(cluster):
            if e[0] in (0x00, 0xE5):
                return off
        if cluster == 0 and self.type != 32:
            raise FatError(tr("El directorio raíz está lleno"))
        # Extender el directorio con un clúster nuevo, a ceros.
        last = self.chain(cluster or self.root_cluster)[-1]
        new = self._alloc(1)[0]
        self._set(last, new)
        self._pwrite(self._cpos(new), bytes(self.cluster_size))
        self._flush_fat()
        return self._cpos(new)

    def write(self, path: str, data: bytes, attr: int = ATTR_ARCH):
        d, _, name = path.replace("\\", "/").rpartition("/")
        raw_name = to_83(name)
        dcluster = self._resolve_dir(d)
        self.delete(path)
        clusters = self._alloc(-(-len(data) // self.cluster_size)) if data else []
        for i, c in enumerate(clusters):
            chunk = data[i * self.cluster_size:(i + 1) * self.cluster_size]
            self._pwrite(self._cpos(c), chunk.ljust(self.cluster_size, b"\0"))
        self._flush_fat()
        first = clusters[0] if clusters else 0
        import time
        t = time.localtime()
        ftime = (t.tm_hour << 11) | (t.tm_min << 5) | (t.tm_sec // 2)
        fdate = ((max(t.tm_year, 1980) - 1980) << 9) | (t.tm_mon << 5) | t.tm_mday
        entry = struct.pack("<11sBBBHHHHHHHI", raw_name, attr, 0, 0, ftime, fdate,
                            fdate, first >> 16, ftime, fdate, first & 0xFFFF, len(data))
        self._pwrite(self._free_slot(dcluster), entry)
        self.f.flush()


def first_partition_offset(path: str) -> int:
    """Desplazamiento de la 1.ª partición si la imagen lleva MBR; 0 si es un
    volumen FAT "a pelo" (superfloppy)."""
    with open(path, "rb") as f:
        s = f.read(512)
    if s[510:512] != b"\x55\xAA":
        raise FatError(tr("La imagen no tiene sector de arranque válido"))
    # Un sector de arranque FAT empieza con un salto (EB xx 90 / E9 xx xx)
    # y tiene un BPB razonable; un MBR no.
    bps = struct.unpack_from("<H", s, 11)[0]
    if s[0] in (0xEB, 0xE9) and bps in (512, 1024, 2048, 4096) and s[13]:
        return 0
    start = struct.unpack_from("<I", s, 0x1BE + 8)[0]
    if not start:
        raise FatError(tr("El MBR no tiene una primera partición"))
    return start * 512
