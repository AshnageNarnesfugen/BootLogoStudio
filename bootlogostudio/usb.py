"""Unidades USB: listado, copia de archivos y grabación de la imagen."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field

from .i18n import tr
from .sysinfo import IS_WINDOWS

NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)


@dataclass
class Volume:
    device: str          # /dev/sdb1  |  E:
    fstype: str
    label: str
    mountpoint: str      # "" si no está montado
    size: int


@dataclass
class Disk:
    device: str          # /dev/sdb  |  \\.\PhysicalDrive2
    number: int | None   # número de disco en Windows
    model: str
    size: int
    volumes: list = field(default_factory=list)

    def describe(self) -> str:
        gb = self.size / 1e9
        vols = ", ".join(f"{v.label or v.device} ({v.fstype or '?'})" for v in self.volumes)
        return f"{self.model or 'USB'} — {gb:.1f} GB — {self.device}" + (f" — {vols}" if vols else "")


SYSTEM_MOUNTS = {"/", "/boot", "/boot/efi", "/efi", "/home", "/usr", "/var", "[SWAP]"}


def list_disks() -> list[Disk]:
    return _list_windows() if IS_WINDOWS else _list_linux()


def _list_linux() -> list[Disk]:
    out = subprocess.run(
        ["lsblk", "-J", "-b", "-o",
         "PATH,SIZE,MODEL,VENDOR,TRAN,RM,HOTPLUG,TYPE,MOUNTPOINTS,LABEL,FSTYPE"],
        capture_output=True, text=True, check=True).stdout
    disks = []
    for d in json.loads(out).get("blockdevices", []):
        if d.get("type") != "disk":
            continue
        if not (d.get("tran") == "usb" or d.get("rm") or d.get("hotplug")):
            continue
        vols, system = [], False
        for c in [d] + (d.get("children") or []):
            mps = [m for m in (c.get("mountpoints") or []) if m]
            if any(m in SYSTEM_MOUNTS for m in mps):
                system = True
            if c is d and d.get("children"):
                continue
            if c.get("fstype") or mps:
                vols.append(Volume(c["path"], c.get("fstype") or "", c.get("label") or "",
                                   mps[0] if mps else "", int(c.get("size") or 0)))
        if system or not int(d.get("size") or 0):
            continue
        model = " ".join(x.strip() for x in (d.get("vendor") or "", d.get("model") or "") if x)
        disks.append(Disk(d["path"], None, model, int(d["size"]), vols))
    return disks


def _ps(cmd: str) -> str:
    return subprocess.run(["powershell", "-NoProfile", "-Command", cmd],
                          capture_output=True, text=True, creationflags=NOWIN).stdout


def _list_windows() -> list[Disk]:
    js = _ps(
        "Get-Disk | Where-Object {$_.BusType -eq 'USB' -and -not $_.IsBoot -and "
        "-not $_.IsSystem} | ForEach-Object { $d=$_; [pscustomobject]@{"
        "n=$d.Number; model=$d.FriendlyName; size=$d.Size; vols=@(Get-Partition "
        "-DiskNumber $d.Number -ErrorAction SilentlyContinue | Where-Object DriveLetter "
        "| ForEach-Object { $v=Get-Volume -Partition $_; [pscustomobject]@{l="
        "[string]$_.DriveLetter; fs=$v.FileSystem; label=$v.FileSystemLabel; "
        "size=$v.Size}})}} | ConvertTo-Json -Depth 4")
    if not js.strip():
        return []
    data = json.loads(js)
    data = data if isinstance(data, list) else [data]
    disks = []
    for d in data:
        vols = [Volume(f"{v['l']}:", v.get("fs") or "", v.get("label") or "",
                       f"{v['l']}:\\", int(v.get("size") or 0)) for v in d.get("vols") or []]
        disks.append(Disk(rf"\\.\PhysicalDrive{d['n']}", int(d["n"]), d.get("model") or "",
                          int(d.get("size") or 0), vols))
    return disks


# ------------------------------------------------------------ montar (Linux)
def ensure_mounted(vol: Volume) -> str:
    if vol.mountpoint or IS_WINDOWS:
        return vol.mountpoint
    out = subprocess.run(["udisksctl", "mount", "-b", vol.device],
                         capture_output=True, text=True)
    m = re.search(r" at (.+?)\.?$", out.stdout.strip())
    if out.returncode or not m:
        raise OSError(out.stderr.strip() or tr("No se pudo montar la unidad"))
    return m.group(1)


# --------------------------------------------------- modo 1: copiar archivos
def copy_tree(src_dir: str, mountpoint: str, progress=None):
    """Copia el árbol al USB FAT32, sin borrar lo que ya haya en él (sólo se
    sobrescriben las rutas que coincidan)."""
    files = [os.path.join(r, f) for r, _, fs in os.walk(src_dir) for f in fs]
    need = sum(os.path.getsize(f) for f in files)
    if shutil.disk_usage(mountpoint).free < need:
        raise OSError(tr("No hay espacio suficiente en el USB"))
    for i, f in enumerate(files, 1):
        rel = os.path.relpath(f, src_dir)
        dst = os.path.join(mountpoint, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        # Quitar un logo de otro formato que hubiera quedado de antes.
        if os.path.basename(rel).upper().startswith("LOGO."):
            for old in os.listdir(os.path.dirname(dst)):
                if old.upper() in ("LOGO.BMP", "LOGO.JPG", "LOGO.GIF"):
                    os.remove(os.path.join(os.path.dirname(dst), old))
        shutil.copyfile(f, dst)
        if progress:
            progress(i, len(files), rel)
    if not IS_WINDOWS:
        subprocess.run(["sync"])


# ------------------------------------------------ modo 2: grabar la imagen
def write_image(img: str, disk: Disk, progress=None) -> None:
    """Graba la imagen completa en el disco (BORRA el USB). Pide permisos de
    administrador con pkexec (Linux) o UAC (Windows) y verifica al final."""
    size = os.path.getsize(img)
    if disk.size and size > disk.size:
        raise OSError(tr("La imagen no cabe en el USB"))
    if size % 512:
        raise OSError(tr("La imagen no es múltiplo de 512 bytes"))
    if IS_WINDOWS:
        return _write_windows(img, disk, size)
    for v in disk.volumes:
        if v.mountpoint:
            r = subprocess.run(["udisksctl", "unmount", "-b", v.device],
                               capture_output=True, text=True)
            if r.returncode:
                raise OSError(tr("No se pudo desmontar {dev}: {err}", dev=v.device,
                                 err=r.stderr.strip()))
    script = (
        'set -e; dev="$1"; img="$2"; size="$3"; '
        '[ -b "$dev" ] || { echo "no es un dispositivo de bloques" >&2; exit 2; }; '
        'dd if="$img" of="$dev" bs=4M conv=fsync oflag=direct status=progress; '
        'sync; echo VERIFICANDO >&2; '
        'cmp -n "$size" "$img" "$dev" && echo VERIFICADO >&2')
    p = subprocess.Popen(["pkexec", "sh", "-c", script, "sh", disk.device, img, str(size)],
                         stderr=subprocess.PIPE, stdout=subprocess.DEVNULL, text=True,
                         bufsize=1)
    err, buf = [], ""
    while True:
        ch = p.stderr.read(1)
        if not ch:
            break
        if ch in "\r\n":
            line, buf = buf.strip(), ""
            if not line:
                continue
            err.append(line)
            m = re.match(r"(\d+) bytes", line)
            if m and progress:
                progress(int(m.group(1)), size, tr("Grabando"))
            elif line == "VERIFICANDO" and progress:
                progress(size, size, tr("Verificando"))
        else:
            buf += ch
    if buf.strip():
        err.append(buf.strip())
    rc = p.wait()
    if rc == 126 or rc == 127:
        raise PermissionError(tr("Se canceló la autorización de administrador"))
    if rc != 0 or "VERIFICADO" not in err:
        raise OSError(tr("La grabación falló: {err}", err=" | ".join(err[-3:])))


def _write_windows(img: str, disk: Disk, size: int) -> None:
    """Escribe con PowerShell elevado: desconecta el disco, escribe en bruto
    sobre \\\\.\\PhysicalDriveN y lo vuelve a conectar."""
    log = os.path.join(tempfile.gettempdir(), "bootlogostudio-write.log")
    ps1 = os.path.join(tempfile.gettempdir(), "bootlogostudio-write.ps1")
    with open(ps1, "w", encoding="utf-8-sig") as f:
        f.write(f"""$ErrorActionPreference = 'Stop'
$n = {disk.number}; $img = '{img}'; $log = '{log}'
try {{
  $d = Get-Disk -Number $n
  if ($d.BusType -ne 'USB' -or $d.IsBoot -or $d.IsSystem) {{ throw 'Disco no válido' }}
  Clear-Disk -Number $n -RemoveData -RemoveOEM -Confirm:$false -ErrorAction SilentlyContinue
  Set-Disk -Number $n -IsOffline $true
  $src = [IO.File]::OpenRead($img)
  $dst = New-Object IO.FileStream ('\\\\.\\PhysicalDrive' + $n), 'Open', 'ReadWrite', 'None', 4096, 'WriteThrough'
  $buf = New-Object byte[] (4MB)
  while (($r = $src.Read($buf, 0, $buf.Length)) -gt 0) {{
    $dst.Write($buf, 0, $r)
  }}
  $dst.Flush(); $dst.Close(); $src.Close()
  Set-Disk -Number $n -IsOffline $false
  'OK' | Out-File $log
}} catch {{ $_.ToString() | Out-File $log; Set-Disk -Number $n -IsOffline $false -ErrorAction SilentlyContinue }}
""")
    if os.path.exists(log):
        os.remove(log)
    subprocess.run(["powershell", "-NoProfile", "-Command",
                    f"Start-Process powershell -Verb RunAs -Wait -WindowStyle Hidden "
                    f"-ArgumentList '-NoProfile -ExecutionPolicy Bypass -File \"{ps1}\"'"],
                   creationflags=NOWIN)
    res = open(log, encoding="utf-8-sig", errors="replace").read().strip() \
        if os.path.exists(log) else tr("Se canceló la autorización de administrador")
    if res != "OK":
        raise OSError(tr(res))
