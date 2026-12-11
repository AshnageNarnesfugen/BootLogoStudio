# Boot Logo Studio

[English](README.md) · **Español**

Editor gráfico del logo de arranque de la BIOS/UEFI para Linux y Windows.
Detecta el equipo y elige el método de su fabricante. También ajusta la
imagen a los límites del firmware y prepara el USB o aplica el cambio.
La interfaz está en español e inglés: sigue el idioma del sistema y se cambia
arriba a la derecha.

## Descargas

En **Releases** hay paquetes para cada sistema:

| Sistema | Archivo |
|---|---|
| Windows | `BootLogoStudio-x.y.z-Setup.exe` (instalador) o `…-portable.exe` |
| Arch Linux | `boot-logo-studio-x.y.z-1-any.pkg.tar.zst` → `sudo pacman -U …` |
| Debian / Ubuntu / Mint | `boot-logo-studio_x.y.z_amd64.deb` → `sudo apt install ./…` |
| Fedora / openSUSE | `boot-logo-studio-x.y.z-1.x86_64.rpm` → `sudo dnf install ./…` |
| Cualquier Linux | `BootLogoStudio-x.y.z-x86_64.AppImage` o el `.tar.gz` |

Para publicar una versión: sube `__version__` en `bootlogostudio/__init__.py`
y empuja una etiqueta `vX.Y.Z`. El workflow `.github/workflows/build.yml` compila
todo y crea la release. Cada push a `main` deja los paquetes como artefactos.

Desde el código: `./boot-logo-studio` (Linux) o `BootLogoStudio.bat` (Windows),
con `pip install -r requirements.txt`. Pruebas: `python -I tests/test_core.py`
(necesitan dosfstools, mtools y xorriso).

## Fabricantes

| Perfil | Estado | Cómo |
|---|---|---|
| Lenovo ThinkPad | Automático | ISO de BIOS → El Torito → `FLASH/LOGO.xxx` → USB → flasher oficial |
| HP empresarial | Automático (Windows) | HPCMSL `Set-HPFirmwareBootLogo` (JPEG, ≤1024×768, ≤32 751 B) |
| ASUS placas / NUC / Gigabyte / Lenovo consumo | Guiado | Prepara el archivo, lo guarda en un USB y explica los pasos |
| Dell, MSI, ASRock, HP consumo | No compatible | No hay vía para usuarios; la app no modifica ROMs |

## ThinkPad (equipo base: T480 20L6)

1. Busca el paquete de BIOS en el catálogo de Lenovo
   (`download.lenovo.com/catalog/<MTM>_Win11.xml`) y deduce la ISO
   (`n24uj43w` → `n24ur43w.iso`). Se guarda en `~/.cache/BootLogoStudio`.
2. Extrae la imagen de arranque El Torito con `eltorito.py`, un geteltorito
   en Python puro.
3. Escribe `LOGO.GIF|JPG|BMP` en la carpeta `FLASH` de la partición FAT16 con
   `fat.py`, un editor FAT12/16/32 en Python puro, sin root ni mtools.
4. Para el USB hay tres opciones: grabar la imagen entera (pkexec dd y
   verificación con cmp), copiar los archivos a un USB FAT32 (no borra nada)
   o guardar el `.img`.

El flasher de Lenovo pregunta «A custom start up image file was found… Do you
apply…?» (Y). Para volver al logo de fábrica: crea un USB sin logo y responde N
a «Keep the custom start up image file?».

Límite fijo del flasher: 60 KB. El README de Lenovo no fija la resolución.

## Estructura

- `bootlogostudio/eltorito.py`: extracción El Torito
- `bootlogostudio/fat.py`: lectura y escritura FAT (8.3 + nombres largos)
- `bootlogostudio/imaging.py`: encuadre y codificación dentro de los límites
- `bootlogostudio/lenovo.py`, `hp.py`: métodos por fabricante
- `bootlogostudio/usb.py`: listado de USB, copia y grabación (Linux y Windows)
- `bootlogostudio/vendors.py`: perfiles, límites y pasos
- `bootlogostudio/gui.py`: interfaz PySide6
