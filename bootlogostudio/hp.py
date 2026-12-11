"""HP empresarial: logo con HP Client Management Script Library (HPCMSL)."""
from __future__ import annotations

import os
import subprocess
import tempfile

from .i18n import tr
from .sysinfo import IS_WINDOWS

NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _q(s: str) -> str:
    return "'" + s.replace("'", "''") + "'"


def script(logo_path: str | None, password: str = "", log: str = "") -> str:
    pw = f" -Password {_q(password)}" if password else ""
    action = (f"Set-HPFirmwareBootLogo -File {_q(logo_path)}{pw}" if logo_path
              else f"Clear-HPFirmwareBootLogo{pw}")
    out = f" | Out-File {_q(log)}" if log else ""
    return f"""# Generado por Boot Logo Studio. Ejecutar como administrador.
$ErrorActionPreference = 'Stop'
try {{
  if (-not (Get-Module -ListAvailable -Name HP.Firmware)) {{
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    Install-PackageProvider -Name NuGet -Force -Scope CurrentUser | Out-Null
    Install-Module -Name HPCMSL -Force -AcceptLicense -Scope CurrentUser
  }}
  Import-Module HP.Firmware
  {action}
  'OK'{out}
}} catch {{ $_.ToString(){out} }}
"""


def save_script(path: str, logo_path: str | None, password: str = ""):
    with open(path, "w", encoding="utf-8-sig") as f:
        f.write(script(logo_path, password))


def apply(logo_path: str | None, password: str = "") -> str:
    """Ejecuta el script elevado (UAC) y devuelve "OK" o el error."""
    if not IS_WINDOWS:
        raise OSError(tr("HPCMSL sólo funciona en Windows"))
    log = os.path.join(tempfile.gettempdir(), "bootlogostudio-hp.log")
    ps1 = os.path.join(tempfile.gettempdir(), "bootlogostudio-hp.ps1")
    with open(ps1, "w", encoding="utf-8-sig") as f:
        f.write(script(logo_path, password, log))
    if os.path.exists(log):
        os.remove(log)
    subprocess.run(["powershell", "-NoProfile", "-Command",
                    "Start-Process powershell -Verb RunAs -Wait -WindowStyle Hidden "
                    f"-ArgumentList '-NoProfile -ExecutionPolicy Bypass -File \"{ps1}\"'"],
                   creationflags=NOWIN)
    try:
        os.remove(ps1)  # puede llevar la contraseña de la BIOS
    except OSError:
        pass
    if not os.path.exists(log):
        return tr("Se canceló la autorización de administrador")
    with open(log, encoding="utf-8-sig", errors="replace") as f:
        res = f.read().strip()
    os.remove(log)
    return res
