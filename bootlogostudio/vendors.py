"""Perfiles de fabricante: límites del logo, método y estado de soporte.

Estados:
  auto    – la app hace todo el proceso (verificado o con herramienta oficial)
  guiado  – la app prepara el archivo y explica los pasos en la BIOS
  no      – el fabricante no ofrece vía para usuarios; la app no modifica
            ROMs de BIOS (riesgo de brickeo), sólo lo explica
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .imaging import Limits


@dataclass
class Profile:
    key: str
    name: str
    status: str
    limits: Limits
    method: str
    steps: list = field(default_factory=list)
    notes: list = field(default_factory=list)
    sources: list = field(default_factory=list)
    os_note: str = ""
    editable_limits: bool = False
    hard_bytes: bool = False     # el tamaño máximo no se puede cambiar


STATUS_LABEL = {"auto": "Automático", "guiado": "Guiado", "no": "No compatible"}

PROFILES = [
    Profile(
        "lenovo_thinkpad", "Lenovo ThinkPad", "auto",
        Limits(768, 432, 60 * 1024, ["GIF", "JPEG", "BMP"]),
        "ISO de actualización de BIOS (El Torito) + LOGO.xxx en la carpeta FLASH. "
        "El flasher oficial de Lenovo aplica el logo al arrancar del USB.",
        steps=[
            "Conecta el cargador y deja la batería por encima del 25 %.",
            "En la BIOS (F1): Startup → UEFI/Legacy Boot no debe estar en "
            "«Legacy Only». Desactiva Secure Boot sólo si el USB no arranca.",
            "Arranca con F12 y elige el USB.",
            "Elige «Update system program». Cuando pregunte «A custom start up "
            "image file was found… Do you apply…?», responde Y.",
            "No apagues durante el flasheo. El equipo se reinicia solo.",
        ],
        notes=[
            "Límites del README del flasher: LOGO.BMP / LOGO.JPG / LOGO.GIF, "
            "60 KB como máximo (fijo). El README no fija la resolución: 768×432 "
            "es el valor prudente que usa la comunidad, pero puedes subirlo. Si el "
            "flasher la rechaza, lo dice («not correct / too large for this "
            "system») y no aplica nada.",
            "Para volver al logo de Lenovo: graba un USB sin logo y, cuando "
            "pregunte «Keep the custom start up image file?», responde N.",
            "Si el flasher se niega por ser la misma versión («equal or older "
            "than ROM»), desactiva «Secure Rollback Prevention» en "
            "Security → UEFI BIOS Update Option.",
            "El logo también lo usan Windows y el tema «bgrt» de Plymouth en "
            "Linux, porque lo toman de la tabla ACPI BGRT.",
        ],
        sources=["README.TXT dentro de la ISO de BIOS (FLASH/README.TXT)"],
        editable_limits=True, hard_bytes=True,
    ),
    Profile(
        "hp_business", "HP empresarial (EliteBook, ProBook, ZBook, Elite/ProDesk)",
        "auto",
        Limits(1024, 768, 32751, ["JPEG"]),
        "HP Client Management Script Library: Set-HPFirmwareBootLogo (Windows, "
        "PowerShell como administrador).",
        steps=[
            "En Windows: pulsa «Aplicar en este equipo» (pedirá permisos de "
            "administrador e instalará HPCMSL si falta).",
            "Si la BIOS tiene contraseña de administrador, escríbela en el campo.",
            "Reinicia: el logo aparece en el siguiente arranque.",
            "Para quitarlo: «Restaurar logo de HP» (Clear-HPFirmwareBootLogo).",
        ],
        notes=["Límites oficiales de HP: JPEG, 1024×768 como máximo, "
               "32 751 bytes como máximo.",
               "Sólo funciona en equipos empresariales con BIOS compatible."],
        sources=["https://developers.hp.com/hp-client-management/doc/set-hpfirmwarebootlogo"],
        os_note="Requiere Windows. En Linux la app guarda el logo y el script .ps1.",
    ),
    Profile(
        "asus", "ASUS (placas base con MyLogo)", "guiado",
        Limits(1024, 768, 1024 * 1024, ["JPEG", "BMP", "GIF"]),
        "MyLogo desde la propia BIOS: se carga la imagen desde un USB FAT32.",
        steps=[
            "Guarda el logo en un USB formateado en FAT32.",
            "Entra en la BIOS (Supr/F2) → modo avanzado (F7) → Tool.",
            "Si tu placa tiene «ASUS MyLogo» o «Boot Logo», abre el archivo del USB "
            "y confirma. La placa reescribe la BIOS y se reinicia.",
            "En Boot → Boot Logo Display / Full Screen Logo: actívalo.",
        ],
        notes=["Los límites cambian según la placa y ASUS no los publica para los "
               "modelos actuales. Si la BIOS rechaza la imagen, baja la resolución "
               "o el tamaño en «Límites».",
               "Hay usuarios que informan fallos en algunas placas (Z690, X99)."],
        editable_limits=True,
    ),
    Profile(
        "nuc", "Intel / ASUS NUC", "guiado",
        Limits(1920, 1080, 60 * 1024, ["JPEG"]),
        "Splash personalizado desde la BIOS del NUC (Visual BIOS / Aptio).",
        steps=["Guarda el logo en un USB FAT32.",
               "Sigue la guía oficial del NUC para personalizar la pantalla de "
               "inicio y carga el archivo desde el USB."],
        notes=["Guía de ASUS para NUC: JPG, 60 KB como máximo, 1920×1080 como "
               "máximo."],
        sources=["https://www.asus.com/support/FAQ/1052560"],
        editable_limits=True,
    ),
    Profile(
        "gigabyte", "Gigabyte (placas base)", "guiado",
        Limits(1024, 768, 1024 * 1024, ["JPEG", "BMP", "GIF"]),
        "Face-Wizard de Gigabyte (Windows) reescribe el logo en la BIOS.",
        steps=["Guarda el logo con esta app.",
               "En Windows, abre Face-Wizard (web de Gigabyte), elige «Load "
               "picture» con el archivo y aplícalo."],
        notes=["Face-Wizard es antiguo y Gigabyte no lo da por compatible con "
               "todas las placas ni con Windows 10/11."],
        sources=["https://www.gigabyte.com/MicroSite/121/tech_facewizard.htm"],
        editable_limits=True,
    ),
    Profile(
        "lenovo_consumer", "Lenovo IdeaPad / Legion / Yoga", "guiado",
        Limits(1920, 1080, 1024 * 1024, ["JPEG", "BMP", "GIF"]),
        "Algunos modelos recientes permiten cambiar el logo desde Lenovo Vantage; "
        "otros no lo permiten.",
        steps=["Guarda el logo con esta app.",
               "En Windows, busca en Lenovo Vantage una opción de logo de arranque. "
               "Si no aparece, tu modelo no lo admite."],
        notes=["No hay una vía documentada común a toda la gama."],
        editable_limits=True,
    ),
    Profile(
        "hp_consumer", "HP de consumo (Pavilion, Envy, Omen, Victus)", "no",
        Limits(1024, 768, 32751, ["JPEG"]),
        "Estas BIOS no admiten logo personalizado; HPCMSL sólo funciona en "
        "equipos empresariales.",
    ),
    Profile(
        "dell", "Dell", "no",
        Limits(1024, 768, 60 * 1024, ["BMP"]),
        "Dell sólo pone logos personalizados para clientes OEM. Dell Command | "
        "Configure no tiene ninguna opción de logo.",
        notes=["Para quitar un logo OEM ya grabado y volver al de Dell, Dell "
               "documenta ejecutar el actualizador de BIOS con el parámetro "
               "/DellLogo."],
        sources=["https://www.dell.com/support/kbdoc/en-us/000129832"],
    ),
    Profile(
        "msi", "MSI", "no",
        Limits(1024, 768, 60 * 1024, ["BMP"]),
        "MSI no publica ninguna herramienta. La única vía es modificar la ROM "
        "(AMI ChangeLogo) y flashearla. Esta app no lo hace: puede brickear la "
        "placa e invalidar la verificación de firma de la BIOS.",
    ),
    Profile(
        "asrock", "ASRock", "no",
        Limits(1024, 768, 60 * 1024, ["BMP"]),
        "ASRock no ofrece herramienta oficial; la vía de la comunidad es AMI "
        "ChangeLogo sobre la ROM, que puede invalidar Secure Flash. Esta app no "
        "modifica ROMs.",
    ),
    Profile(
        "generic", "Otro / genérico", "guiado",
        Limits(1024, 768, 60 * 1024, ["JPEG", "BMP", "GIF"]),
        "Prepara un logo con los límites que pida tu BIOS y guárdalo en un USB.",
        steps=["Ajusta los límites a lo que diga el manual de tu placa o portátil.",
               "Guarda el logo en un USB FAT32 y cárgalo desde la BIOS, si esta "
               "tiene la opción."],
        editable_limits=True,
    ),
]

BY_KEY = {p.key: p for p in PROFILES}
