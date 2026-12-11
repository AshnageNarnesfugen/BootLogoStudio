"""Identificación de la máquina (Linux y Windows)."""
from __future__ import annotations

import json
import os
import platform
import subprocess
from dataclasses import dataclass

IS_WINDOWS = platform.system() == "Windows"


@dataclass
class Machine:
    vendor: str = ""
    product: str = ""        # Lenovo: tipo de máquina (20L6S2R700)
    model: str = ""          # "ThinkPad T480"
    bios_vendor: str = ""
    bios_version: str = ""
    bios_date: str = ""
    board: str = ""
    uefi: bool = False
    secure_boot: str = "desconocido"

    @property
    def mtm4(self) -> str:
        return self.product[:4].upper()

    @property
    def family(self) -> str:
        """Clave del perfil de fabricante que mejor encaja."""
        v = self.vendor.lower()
        m = f"{self.model} {self.product}".lower()
        if "lenovo" in v:
            return "lenovo_thinkpad" if "thinkpad" in m else "lenovo_consumer"
        if v.startswith("hp") or "hewlett" in v:
            return "hp_business" if any(k in m for k in (
                "elitebook", "probook", "zbook", "elitedesk", "prodesk",
                "z2", "z4", "z6", "z8", "elite", "pro ")) else "hp_consumer"
        if "dell" in v:
            return "dell"
        if "asus" in v:
            return "asus"
        if "gigabyte" in v:
            return "gigabyte"
        if "micro-star" in v or v.startswith("msi"):
            return "msi"
        if "asrock" in v:
            return "asrock"
        return "generic"


def _sys(name: str) -> str:
    try:
        with open(f"/sys/class/dmi/id/{name}") as f:
            return f.read().strip()
    except OSError:
        return ""


def _linux() -> Machine:
    m = Machine(_sys("sys_vendor"), _sys("product_name"), _sys("product_version"),
                _sys("bios_vendor"), _sys("bios_version"), _sys("bios_date"),
                _sys("board_name"))
    m.uefi = os.path.isdir("/sys/firmware/efi")
    sb = "/sys/firmware/efi/efivars/SecureBoot-8be4df61-93ca-11d2-aa0d-00e098032b8c"
    try:
        with open(sb, "rb") as f:
            m.secure_boot = "activado" if f.read()[-1] == 1 else "desactivado"
    except OSError:
        pass
    return m


def _windows() -> Machine:
    ps = (
        "$c=Get-CimInstance Win32_ComputerSystem;"
        "$p=Get-CimInstance Win32_ComputerSystemProduct;"
        "$b=Get-CimInstance Win32_BIOS;"
        "$bb=Get-CimInstance Win32_BaseBoard;"
        "$sb=try{Confirm-SecureBootUEFI}catch{$null};"
        "[pscustomobject]@{vendor=$c.Manufacturer;product=$p.Name;"
        "model=$p.Version;biosv=$b.Manufacturer;bios=$b.SMBIOSBIOSVersion;"
        "date=$b.ReleaseDate.ToString('MM/dd/yyyy');board=$bb.Product;"
        "uefi=($env:firmware_type -eq 'UEFI');sb=$sb}|ConvertTo-Json")
    try:
        out = subprocess.run(["powershell", "-NoProfile", "-Command", ps],
                             capture_output=True, text=True, timeout=30,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        d = json.loads(out.stdout)
    except Exception:
        return Machine()
    m = Machine(d.get("vendor") or "", d.get("product") or "", d.get("model") or "",
                d.get("biosv") or "", d.get("bios") or "", d.get("date") or "",
                d.get("board") or "")
    m.uefi = bool(d.get("uefi"))
    if d.get("sb") is not None:
        m.secure_boot = "activado" if d["sb"] else "desactivado"
    return m


def detect() -> Machine:
    return _windows() if IS_WINDOWS else _linux()


def current_firmware_logo() -> bytes | None:
    """Logo que el firmware dejó en la tabla ACPI BGRT (sólo Linux). Es el
    mismo que reutilizan Windows y el tema bgrt de Plymouth."""
    try:
        with open("/sys/firmware/acpi/bgrt/image", "rb") as f:
            return f.read()
    except OSError:
        return None


