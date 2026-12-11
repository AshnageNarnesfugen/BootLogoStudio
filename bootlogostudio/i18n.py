"""Idiomas de la interfaz (español / inglés).

El texto en español del código es la clave; EN tiene la traducción. Uso:
    tr("Descargando {iso}…", iso=nombre)
Si falta una traducción se muestra el texto en español (las pruebas
comprueban que no falte ninguna).
"""
from __future__ import annotations

import json
import locale
import os
import sys

LANGS = {"es": "Español", "en": "English"}
_lang = "es"


# ------------------------------------------------------------- preferencias
def _config_path() -> str:
    base = os.environ.get("APPDATA") or os.environ.get("XDG_CONFIG_HOME") \
        or os.path.expanduser("~/.config")
    return os.path.join(base, "BootLogoStudio", "settings.json")


def _load_settings() -> dict:
    try:
        with open(_config_path(), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _system_lang() -> str:
    for var in ("LC_ALL", "LC_MESSAGES", "LANGUAGE", "LANG"):
        v = os.environ.get(var)
        if v:
            return "es" if v.lower().startswith("es") else "en"
    if sys.platform == "win32":
        try:
            import ctypes
            lid = ctypes.windll.kernel32.GetUserDefaultUILanguage()
            return "es" if (lid & 0x3FF) == 0x0A else "en"
        except Exception:
            pass
    try:
        loc = locale.getlocale()[0] or ""
    except ValueError:
        loc = ""
    return "es" if loc.lower().startswith(("es", "spanish")) else "en"


def init(lang: str | None = None):
    global _lang
    lang = lang or os.environ.get("BOOTLOGOSTUDIO_LANG") or _load_settings().get("lang") \
        or _system_lang()
    _lang = lang if lang in LANGS else "en"


def current() -> str:
    return _lang


def set_language(lang: str):
    """Cambia y guarda el idioma."""
    init(lang)
    s = _load_settings()
    s["lang"] = _lang
    try:
        os.makedirs(os.path.dirname(_config_path()), exist_ok=True)
        with open(_config_path(), "w", encoding="utf-8") as f:
            json.dump(s, f)
    except OSError:
        pass


def tr(text: str, **kw) -> str:
    if _lang == "en":
        text = EN.get(text, text)
    return text.format(**kw) if kw else text


def human(n: int) -> str:
    """Tamaño legible con el separador decimal del idioma."""
    s = f"{n / 1024:.1f} KB" if n < 1 << 20 else f"{n / (1 << 20):.1f} MB"
    return s.replace(".", ",") if _lang == "es" else s


# ------------------------------------------------------------------ catálogo
EN = {
    # --- ventana y navegación
    "1   Equipo y BIOS": "1   Computer and BIOS",
    "2   Diseñar el logo": "2   Design the logo",
    "3   Aplicar": "3   Apply",
    "← Atrás": "← Back",
    "Siguiente →": "Next →",
    "Idioma": "Language",

    # --- página 1
    "Tu equipo": "Your computer",
    "Fabricante": "Manufacturer",
    "Modelo": "Model",
    "Tipo de máquina": "Machine type",
    "Placa": "Board",
    "Fecha de la BIOS": "BIOS date",
    "Modo de arranque": "Boot mode",
    "BIOS heredada / desconocido": "Legacy BIOS / unknown",
    "activado": "enabled",
    "desactivado": "disabled",
    "desconocido": "unknown",
    "Tipo de BIOS": "BIOS type",
    "detectado": "detected",
    "Automático": "Automatic",
    "Guiado": "Guided",
    "No compatible": "Not supported",
    "Logo actual del firmware (tabla ACPI BGRT)": "Current firmware logo (ACPI BGRT table)",
    "{w}×{h} píxeles. Es lo que el firmware muestra ahora; tu BIOS admite al menos ese tamaño.":
        "{w}×{h} pixels. This is what the firmware shows now; your BIOS accepts at least "
        "this size.",
    "Usarlo como punto de partida": "Use it as a starting point",
    "No se pudo leer la imagen BGRT.": "Could not read the BGRT image.",
    "Límites:": "Limits:",
    "hasta": "up to",
    "ajustables": "adjustable",
    "Fuentes:": "Sources:",
    "Logo actual del firmware": "Current firmware logo",

    # --- página 2
    "Haz clic aquí para abrir una imagen\no suéltala encima": "Click here to open an image\nor drop one on it",
    "Simulación {w}×{h}": "Preview {w}×{h}",
    "Arrastra el logo para moverlo; «Centrar» lo devuelve al centro. Doble clic para cambiar "
    "de imagen.":
        "Drag the logo to move it; “Center” puts it back in the middle. Double-click to "
        "change the image.",
    "Abrir imagen…": "Open image…",
    "Ninguna imagen": "No image",
    "Encuadre": "Framing",
    "Modo:": "Mode:",
    "Zoom:": "Zoom:",
    "Fondo:": "Background:",
    "Del borde": "From edge",
    "Usa el color de la esquina de la imagen como fondo":
        "Use the image's corner color as the background",
    "Centrar": "Center",
    "Archivo resultante": "Output file",
    "Máx.": "Max",
    "Lienzo:": "Canvas:",
    "Formato:": "Format:",
    "Recortar los bordes del color de fondo": "Trim background-colored borders",
    "El firmware centra el logo: un borde liso sólo gasta bytes.":
        "The firmware centers the logo: a plain border only wastes bytes.",
    "Reducir el lienzo si no cabe": "Shrink the canvas if it doesn't fit",
    "Guardar logo como…": "Save logo as…",
    "Límites del firmware": "Firmware limits",
    "fijos": "fixed",
    "Resolución máx.:": "Max resolution:",
    "Tamaño máx.:": "Max size:",
    "Límite fijo del firmware": "Fixed firmware limit",
    "Simulación": "Preview",
    "esta pantalla": "this screen",
    "Automático (el mejor que quepa)": "Automatic (best that fits)",
    "Ajustar (sin recortar)": "Fit (no cropping)",
    "Rellenar (recorta)": "Fill (crops)",
    "Estirar": "Stretch",
    "Tamaño original": "Original size",
    "Elegir imagen": "Choose image",
    "Imágenes": "Images",
    "Todo": "All files",
    "No se pudo abrir la imagen:\n{e}": "Could not open the image:\n{e}",
    "Color de fondo": "Background color",
    "{a} de {b}": "{a} of {b}",
    "No cabe.": "Doesn't fit.",
    "Demasiado grande": "Too large",
    "Lienzo reducido para que quepa.": "Canvas shrunk to fit.",
    "Primero prepara un logo que quepa.": "First prepare a logo that fits.",
    "Guardar logo": "Save logo",

    # --- imaging
    "BMP 24 bits": "BMP 24-bit",
    "BMP 8 bits, 256 colores": "BMP 8-bit, 256 colors",
    "GIF, {c} colores": "GIF, {c} colors",
    "JPEG calidad {q}": "JPEG quality {q}",
    "La imagen mide {w}×{h}; el máximo es {mw}×{mh}":
        "The image is {w}×{h}; the maximum is {mw}×{mh}",
    "Ni con la calidad más baja cabe en {kb} KB (lo más pequeño: {best} KB con {detail}). "
    "Reduce el tamaño del lienzo o recorta el fondo.":
        "Even at the lowest quality it doesn't fit in {kb} KB (smallest: {best} KB with "
        "{detail}). Make the canvas smaller or trim the background.",
    "Formato {f} no admitido": "Format {f} not supported",
    "Resolución por encima del límite": "Resolution above the limit",
    "Archivo por encima del tamaño máximo": "File above the maximum size",
    "JPEG progresivo: el firmware no lo admite": "Progressive JPEG: the firmware doesn't support it",

    # --- página 3, común
    "Pasos": "Steps",
    "Logo listo: {f}": "Logo ready: {f}",
    "Todavía no hay un logo válido (paso 2).": "There is no valid logo yet (step 2).",
    "Primero prepara un logo válido en el paso 2.": "First prepare a valid logo in step 2.",
    "Actualizar": "Refresh",
    "Error al listar: {e}": "Error listing drives: {e}",
    "(no hace falta USB)": "(no USB needed)",
    "sin montar": "not mounted",
    "No hay ningún USB conectado": "No USB drive connected",
    "No hay ningún USB FAT32 conectado": "No FAT32 USB drive connected",
    "Guardado en {p}": "Saved to {p}",

    # --- Lenovo
    "1 · Actualización de BIOS de Lenovo": "1 · Lenovo BIOS update",
    "Tipo de máquina:": "Machine type:",
    "Los 4 primeros caracteres del tipo de máquina (p. ej. 20L6)":
        "The first 4 characters of the machine type (e.g. 20L6)",
    "Buscar y descargar": "Find and download",
    "Usar una ISO que ya tengo…": "Use an ISO I already have…",
    "Aún no hay ISO.": "No ISO yet.",
    "2 · Crear el USB": "2 · Create the USB drive",
    "Grabar la imagen completa en el USB (borra el USB; lo más fiable)":
        "Write the full image to the USB drive (erases the drive; most reliable)",
    "Copiar los archivos a un USB FAT32 ya formateado (no borra nada; sólo arranque UEFI)":
        "Copy the files to an already formatted FAT32 USB drive (erases nothing; UEFI boot "
        "only)",
    "Sólo guardar la imagen .img (para grabarla con otra herramienta)":
        "Only save the .img image (to write it with another tool)",
    "USB para volver al logo de Lenovo (sin logo; al flashear responde N a «Keep the custom "
    "start up image?»)":
        "USB drive to go back to the Lenovo logo (no logo; when flashing answer N to “Keep the "
        "custom start up image?”)",
    "Crear USB": "Create USB drive",
    "Escribe los 4 primeros caracteres del tipo de máquina (está en la etiqueta de debajo, "
    "p. ej. 20L6).":
        "Enter the first 4 characters of the machine type (it's on the label underneath, "
        "e.g. 20L6).",
    "Consultando el catálogo de Lenovo…": "Querying the Lenovo catalog…",
    "Descargando {iso} (BIOS {v})…": "Downloading {iso} (BIOS {v})…",
    "Descargando {iso}: {a} de {b}": "Downloading {iso}: {a} of {b}",
    "Comprobando la ISO…": "Checking the ISO…",
    "ISO de BIOS de Lenovo": "Lenovo BIOS ISO",
    "{iso} — imagen de BIOS {bios}": "{iso} — BIOS image {bios}",
    " (versión {v})": " (version {v})",
    "Es la misma versión que tienes instalada: sólo cambiará el logo.":
        "It's the same version you have installed: only the logo will change.",
    "Tu BIOS es la {cur}. <b>Al aplicar el logo también se actualizará a la {ver}.</b>":
        "Your BIOS is {cur}. <b>Applying the logo will also update it to {ver}.</b>",
    "✔ El flasher de esta ISO admite el logo personalizado.":
        "✔ This ISO's flasher supports a custom logo.",
    "✘ No se encontró soporte de logo en el flasher de esta ISO.":
        "✘ No logo support was found in this ISO's flasher.",
    "Primero busca o elige la ISO de BIOS (punto 1).": "First find or choose the BIOS ISO (part 1).",
    "Conecta un USB y pulsa «Actualizar».": "Plug in a USB drive and click “Refresh”.",
    "Guardar imagen": "Save image",
    "Imagen": "Image",
    "Se BORRARÁ todo el contenido de:\n\n{d}\n\n¿Seguro que quieres continuar?":
        "ALL the contents of this drive will be ERASED:\n\n{d}\n\nAre you sure you want to "
        "continue?",
    "Extrayendo la imagen El Torito e insertando el logo…":
        "Extracting the El Torito image and inserting the logo…",
    "Imagen guardada en {p}": "Image saved to {p}",
    "USB grabado y verificado.": "USB drive written and verified.",
    "Copiando {f}": "Copying {f}",
    "Archivos copiados a {p}.": "Files copied to {p}.",
    "Sigue los pasos de abajo para aplicarlo.": "Follow the steps below to apply it.",
    "Ahora reinicia, pulsa F12 y arranca desde el USB.":
        "Now restart, press F12 and boot from the USB drive.",
    "Grabando": "Writing",
    "Verificando": "Verifying",

    # --- HP
    "Aplicar con HP Client Management Script Library": "Apply with HP Client Management Script Library",
    "Sólo si la BIOS tiene contraseña": "Only if the BIOS has a password",
    "Contraseña de la BIOS:": "BIOS password:",
    "Aplicar en este equipo": "Apply on this computer",
    "Restaurar logo de HP": "Restore HP logo",
    "Guardar logo + script .ps1…": "Save logo + .ps1 script…",
    "Sólo en Windows": "Windows only",
    "Esperando la autorización de administrador…": "Waiting for administrator authorization…",
    "Hecho. Reinicia para ver el cambio.": "Done. Restart to see the change.",
    "Carpeta de destino": "Destination folder",
    "Guardado en {d}.\n\nEn el equipo HP, abre PowerShell como administrador en esa carpeta y "
    "ejecuta:\npowershell -ExecutionPolicy Bypass -File aplicar-logo-hp.ps1":
        "Saved to {d}.\n\nOn the HP computer, open PowerShell as administrator in that folder "
        "and run:\npowershell -ExecutionPolicy Bypass -File aplicar-logo-hp.ps1",

    # --- guiado / no compatible
    "Preparar el archivo": "Prepare the file",
    "USB FAT32:": "FAT32 USB:",
    "Guardar en el USB": "Save to the USB drive",
    "Guardar en una carpeta…": "Save to a folder…",
    "Conecta un USB formateado en FAT32.": "Plug in a FAT32-formatted USB drive.",
    "Sin vía oficial": "No official method",
    "Boot Logo Studio no reescribe ROMs de BIOS: un error ahí puede dejar el equipo sin "
    "arrancar y, en placas con firma de BIOS, el flasheo de una ROM modificada se rechaza o "
    "rompe la cadena de confianza.":
        "Boot Logo Studio does not rewrite BIOS ROMs: a mistake there can leave the computer "
        "unable to boot, and on boards with signed BIOS, flashing a modified ROM is rejected or "
        "breaks the chain of trust.",
    "Puedes preparar y guardar igualmente el logo en el paso 2.":
        "You can still prepare and save the logo in step 2.",

    # --- errores internos
    "HPCMSL sólo funciona en Windows": "HPCMSL only works on Windows",
    "Se canceló la autorización de administrador": "Administrator authorization was cancelled",
    "No se pudo montar la unidad": "Could not mount the drive",
    "No hay espacio suficiente en el USB": "Not enough free space on the USB drive",
    "La imagen no cabe en el USB": "The image doesn't fit on the USB drive",
    "La imagen no es múltiplo de 512 bytes": "The image is not a multiple of 512 bytes",
    "No se pudo desmontar {dev}: {err}": "Could not unmount {dev}: {err}",
    "La grabación falló: {err}": "Writing failed: {err}",
    "Disco no válido": "Invalid disk",
    "No se encontró la ISO de BIOS para el tipo de máquina {mtm}. {err}":
        "No BIOS ISO was found for machine type {mtm}. {err}",
    "No se encontró la ISO {url}": "ISO not found: {url}",
    "Descarga cancelada": "Download cancelled",
    "Descarga incompleta": "Incomplete download",
    "La ISO no tiene carpeta FLASH: no parece una actualización de BIOS ThinkPad":
        "The ISO has no FLASH folder: it doesn't look like a ThinkPad BIOS update",
    "No cabe el logo en la imagen": "The logo doesn't fit in the image",
    "La verificación del logo escrito falló": "Verification of the written logo failed",
    "La ISO no tiene registro de arranque El Torito": "The ISO has no El Torito boot record",
    "Catálogo de arranque inválido": "Invalid boot catalog",
    "Checksum del catálogo de arranque incorrecto": "Wrong boot catalog checksum",
    "La entrada de arranque por defecto no es arrancable": "The default boot entry is not bootable",
    "La imagen de disco duro no tiene MBR válido": "The hard disk image has no valid MBR",
    "La ISO está truncada": "The ISO is truncated",
    "'{name}' no es un nombre 8.3 válido": "'{name}' is not a valid 8.3 name",
    "'{name}' tiene caracteres no válidos en 8.3": "'{name}' has characters not valid in 8.3",
    "Sector de arranque FAT inválido": "Invalid FAT boot sector",
    "BPB FAT inválido": "Invalid FAT BPB",
    "FAT32 sin clúster raíz": "FAT32 without a root cluster",
    "Imagen truncada": "Truncated image",
    "Cadena de clústeres en bucle": "Cluster chain loops",
    "No queda espacio libre en la imagen FAT": "No free space left in the FAT image",
    "No existe el directorio '{path}' en la imagen": "Directory '{path}' doesn't exist in the image",
    "No existe el archivo '{path}'": "File '{path}' doesn't exist",
    "El directorio raíz está lleno": "The root directory is full",
    "La imagen no tiene sector de arranque válido": "The image has no valid boot sector",
    "El MBR no tiene una primera partición": "The MBR has no first partition",

    # --- perfiles de fabricante (vendors.py)
    "HP empresarial (EliteBook, ProBook, ZBook, Elite/ProDesk)":
        "HP business (EliteBook, ProBook, ZBook, Elite/ProDesk)",
    "ASUS (placas base con MyLogo)": "ASUS (motherboards with MyLogo)",
    "Gigabyte (placas base)": "Gigabyte (motherboards)",
    "HP de consumo (Pavilion, Envy, Omen, Victus)": "HP consumer (Pavilion, Envy, Omen, Victus)",
    "Otro / genérico": "Other / generic",
    "ISO de actualización de BIOS (El Torito) + LOGO.xxx en la carpeta FLASH. El flasher "
    "oficial de Lenovo aplica el logo al arrancar del USB.":
        "BIOS update ISO (El Torito) + LOGO.xxx in the FLASH folder. Lenovo's official flasher "
        "applies the logo when booting from the USB drive.",
    "Conecta el cargador y deja la batería por encima del 25 %.":
        "Plug in the charger and keep the battery above 25%.",
    "En la BIOS (F1): Startup → UEFI/Legacy Boot no debe estar en «Legacy Only». Desactiva "
    "Secure Boot sólo si el USB no arranca.":
        "In the BIOS (F1): Startup → UEFI/Legacy Boot must not be “Legacy Only”. Disable "
        "Secure Boot only if the USB drive doesn't boot.",
    "Arranca con F12 y elige el USB.": "Boot with F12 and choose the USB drive.",
    "Elige «Update system program». Cuando pregunte «A custom start up image file was found… "
    "Do you apply…?», responde Y.":
        "Choose “Update system program”. When it asks “A custom start up image file was found… "
        "Do you apply…?”, answer Y.",
    "No apagues durante el flasheo. El equipo se reinicia solo.":
        "Don't power off while flashing. The computer restarts by itself.",
    "Límites del README del flasher: LOGO.BMP / LOGO.JPG / LOGO.GIF, 60 KB como máximo "
    "(fijo). El README no fija la resolución: 768×432 es el valor prudente que usa la "
    "comunidad, pero puedes subirlo. Si el flasher la rechaza, lo dice («not correct / too "
    "large for this system») y no aplica nada.":
        "Limits from the flasher's README: LOGO.BMP / LOGO.JPG / LOGO.GIF, 60 KB maximum "
        "(fixed). The README sets no resolution: 768×432 is the cautious value the community "
        "uses, but you can raise it. If the flasher rejects it, it says so (“not correct / too "
        "large for this system”) and applies nothing.",
    "Para volver al logo de Lenovo: graba un USB sin logo y, cuando pregunte «Keep the custom "
    "start up image file?», responde N.":
        "To go back to the Lenovo logo: write a USB drive without a logo and, when it asks "
        "“Keep the custom start up image file?”, answer N.",
    "Si el flasher se niega por ser la misma versión («equal or older than ROM»), desactiva "
    "«Secure Rollback Prevention» en Security → UEFI BIOS Update Option.":
        "If the flasher refuses because it's the same version (“equal or older than ROM”), "
        "disable “Secure Rollback Prevention” in Security → UEFI BIOS Update Option.",
    "El logo también lo usan Windows y el tema «bgrt» de Plymouth en Linux, porque lo toman de "
    "la tabla ACPI BGRT.":
        "Windows and Plymouth's “bgrt” theme on Linux also use the logo, because they take it "
        "from the ACPI BGRT table.",
    "HP Client Management Script Library: Set-HPFirmwareBootLogo (Windows, PowerShell como "
    "administrador).":
        "HP Client Management Script Library: Set-HPFirmwareBootLogo (Windows, PowerShell as "
        "administrator).",
    "Requiere Windows. En Linux la app guarda el logo y el script .ps1.":
        "Requires Windows. On Linux the app saves the logo and the .ps1 script.",
    "En Windows: pulsa «Aplicar en este equipo» (pedirá permisos de administrador e instalará "
    "HPCMSL si falta).":
        "On Windows: click “Apply on this computer” (it will ask for administrator rights and "
        "install HPCMSL if missing).",
    "Si la BIOS tiene contraseña de administrador, escríbela en el campo.":
        "If the BIOS has an administrator password, type it in the field.",
    "Reinicia: el logo aparece en el siguiente arranque.":
        "Restart: the logo appears on the next boot.",
    "Para quitarlo: «Restaurar logo de HP» (Clear-HPFirmwareBootLogo).":
        "To remove it: “Restore HP logo” (Clear-HPFirmwareBootLogo).",
    "Límites oficiales de HP: JPEG, 1024×768 como máximo, 32 751 bytes como máximo.":
        "HP's official limits: JPEG, 1024×768 maximum, 32,751 bytes maximum.",
    "Sólo funciona en equipos empresariales con BIOS compatible.":
        "Only works on business computers with a compatible BIOS.",
    "MyLogo desde la propia BIOS: se carga la imagen desde un USB FAT32.":
        "MyLogo from the BIOS itself: the image is loaded from a FAT32 USB drive.",
    "Guarda el logo en un USB formateado en FAT32.": "Save the logo to a FAT32-formatted USB drive.",
    "Entra en la BIOS (Supr/F2) → modo avanzado (F7) → Tool.":
        "Enter the BIOS (Del/F2) → advanced mode (F7) → Tool.",
    "Si tu placa tiene «ASUS MyLogo» o «Boot Logo», abre el archivo del USB y confirma. La "
    "placa reescribe la BIOS y se reinicia.":
        "If your board has “ASUS MyLogo” or “Boot Logo”, open the file from the USB drive and "
        "confirm. The board rewrites the BIOS and restarts.",
    "En Boot → Boot Logo Display / Full Screen Logo: actívalo.":
        "In Boot → Boot Logo Display / Full Screen Logo: enable it.",
    "Los límites cambian según la placa y ASUS no los publica para los modelos actuales. Si la "
    "BIOS rechaza la imagen, baja la resolución o el tamaño en «Límites».":
        "The limits vary by board and ASUS doesn't publish them for current models. If the "
        "BIOS rejects the image, lower the resolution or size under “Limits”.",
    "Hay usuarios que informan fallos en algunas placas (Z690, X99).":
        "Some users report failures on certain boards (Z690, X99).",
    "Splash personalizado desde la BIOS del NUC (Visual BIOS / Aptio).":
        "Custom splash from the NUC's BIOS (Visual BIOS / Aptio).",
    "Guarda el logo en un USB FAT32.": "Save the logo to a FAT32 USB drive.",
    "Sigue la guía oficial del NUC para personalizar la pantalla de inicio y carga el archivo "
    "desde el USB.":
        "Follow the official NUC guide to customize the splash screen and load the file from "
        "the USB drive.",
    "Guía de ASUS para NUC: JPG, 60 KB como máximo, 1920×1080 como máximo.":
        "ASUS guide for NUC: JPG, 60 KB maximum, 1920×1080 maximum.",
    "Face-Wizard de Gigabyte (Windows) reescribe el logo en la BIOS.":
        "Gigabyte's Face-Wizard (Windows) rewrites the logo in the BIOS.",
    "Guarda el logo con esta app.": "Save the logo with this app.",
    "En Windows, abre Face-Wizard (web de Gigabyte), elige «Load picture» con el archivo y "
    "aplícalo.":
        "On Windows, open Face-Wizard (Gigabyte website), choose “Load picture” with the file "
        "and apply it.",
    "Face-Wizard es antiguo y Gigabyte no lo da por compatible con todas las placas ni con "
    "Windows 10/11.":
        "Face-Wizard is old and Gigabyte doesn't list it as compatible with all boards or with "
        "Windows 10/11.",
    "Algunos modelos recientes permiten cambiar el logo desde Lenovo Vantage; otros no lo "
    "permiten.":
        "Some recent models let you change the logo from Lenovo Vantage; others don't.",
    "En Windows, busca en Lenovo Vantage una opción de logo de arranque. Si no aparece, tu "
    "modelo no lo admite.":
        "On Windows, look for a boot logo option in Lenovo Vantage. If it isn't there, your "
        "model doesn't support it.",
    "No hay una vía documentada común a toda la gama.":
        "There is no documented method common to the whole range.",
    "Estas BIOS no admiten logo personalizado; HPCMSL sólo funciona en equipos empresariales.":
        "These BIOSes don't support a custom logo; HPCMSL only works on business computers.",
    "Dell sólo pone logos personalizados para clientes OEM. Dell Command | Configure no tiene "
    "ninguna opción de logo.":
        "Dell only sets custom logos for OEM customers. Dell Command | Configure has no logo "
        "option.",
    "Para quitar un logo OEM ya grabado y volver al de Dell, Dell documenta ejecutar el "
    "actualizador de BIOS con el parámetro /DellLogo.":
        "To remove an OEM logo and go back to Dell's, Dell documents running the BIOS updater "
        "with the /DellLogo parameter.",
    "MSI no publica ninguna herramienta. La única vía es modificar la ROM (AMI ChangeLogo) y "
    "flashearla. Esta app no lo hace: puede brickear la placa e invalidar la verificación de "
    "firma de la BIOS.":
        "MSI publishes no tool. The only way is to modify the ROM (AMI ChangeLogo) and flash "
        "it. This app doesn't do that: it can brick the board and break BIOS signature "
        "verification.",
    "ASRock no ofrece herramienta oficial; la vía de la comunidad es AMI ChangeLogo sobre la "
    "ROM, que puede invalidar Secure Flash. Esta app no modifica ROMs.":
        "ASRock offers no official tool; the community route is AMI ChangeLogo on the ROM, "
        "which can break Secure Flash. This app doesn't modify ROMs.",
    "Prepara un logo con los límites que pida tu BIOS y guárdalo en un USB.":
        "Prepare a logo with the limits your BIOS requires and save it to a USB drive.",
    "Ajusta los límites a lo que diga el manual de tu placa o portátil.":
        "Set the limits to what your board's or laptop's manual says.",
    "Guarda el logo en un USB FAT32 y cárgalo desde la BIOS, si esta tiene la opción.":
        "Save the logo to a FAT32 USB drive and load it from the BIOS, if it has the option.",
    "README.TXT dentro de la ISO de BIOS (FLASH/README.TXT)":
        "README.TXT inside the BIOS ISO (FLASH/README.TXT)",
}

init()
