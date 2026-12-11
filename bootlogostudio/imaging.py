"""Preparación del logo: encuadre en el lienzo y codificación dentro de los
límites del firmware (formato, resolución y tamaño de archivo)."""
from __future__ import annotations

import io
from dataclasses import dataclass, field

from PIL import Image, ImageOps

from .i18n import tr

# Se traducen al mostrarlos (tr en la interfaz).
FIT_MODES = {
    "contain": "Ajustar (sin recortar)",
    "cover": "Rellenar (recorta)",
    "stretch": "Estirar",
    "original": "Tamaño original",
}

EXT = {"GIF": "GIF", "JPEG": "JPG", "BMP": "BMP"}


@dataclass
class Limits:
    max_w: int
    max_h: int
    max_bytes: int
    formats: list = field(default_factory=lambda: ["GIF", "JPEG", "BMP"])


@dataclass
class Layout:
    width: int
    height: int
    fit: str = "contain"
    zoom: float = 1.0          # 1.0 = lo que dé el modo de encaje
    bg: tuple = (0, 0, 0)
    offset_x: int = 0
    offset_y: int = 0


@dataclass
class Encoded:
    data: bytes
    fmt: str                   # GIF / JPEG / BMP
    detail: str                # "GIF, 256 colores" ...
    width: int
    height: int

    @property
    def ext(self) -> str:
        return EXT[self.fmt]


class EncodeError(Exception):
    pass


def load(path: str) -> Image.Image:
    img = Image.open(path)
    img = ImageOps.exif_transpose(img)
    img.load()
    if getattr(img, "n_frames", 1) > 1:
        img.seek(0)
    return img.convert("RGBA")


def compose(src: Image.Image, lay: Layout) -> Image.Image:
    """Coloca la imagen sobre un lienzo opaco del tamaño pedido."""
    W, H = lay.width, lay.height
    sw, sh = src.size
    if lay.fit == "stretch":
        w, h = W, H
    elif lay.fit == "original":
        w, h = sw, sh
    else:
        k = (min if lay.fit == "contain" else max)(W / sw, H / sh)
        w, h = sw * k, sh * k
    w, h = max(1, round(w * lay.zoom)), max(1, round(h * lay.zoom))
    scaled = src.resize((w, h), Image.LANCZOS) if (w, h) != (sw, sh) else src
    canvas = Image.new("RGBA", (W, H), lay.bg + (255,))
    x = (W - w) // 2 + lay.offset_x
    y = (H - h) // 2 + lay.offset_y
    canvas.paste(scaled, (x, y), scaled)
    return canvas.convert("RGB")


def trim_to_content(img: Image.Image, bg: tuple) -> Image.Image:
    """Recorta los bordes del color de fondo (el firmware centra el logo, así
    que un borde liso sólo gasta bytes)."""
    diff = Image.new("RGB", img.size, bg)
    from PIL import ImageChops
    box = ImageChops.difference(img, diff).getbbox()
    return img.crop(box) if box else img


# ------------------------------------------------------------- codificación
def _gif(img, colors):
    q = img.quantize(colors=colors, method=Image.Quantize.MEDIANCUT,
                     dither=Image.Dither.FLOYDSTEINBERG)
    b = io.BytesIO()
    q.save(b, "GIF", interlace=False, optimize=True)
    return b.getvalue()


def _jpeg(img, quality):
    b = io.BytesIO()
    # JPEG base (no progresivo) y sin EXIF: los decodificadores de firmware
    # suelen fallar con JPEG progresivo.
    img.save(b, "JPEG", quality=quality, progressive=False, optimize=True,
             subsampling=0 if quality >= 90 else 2)
    return b.getvalue()


def _bmp(img, bits):
    b = io.BytesIO()
    if bits == 24:
        img.save(b, "BMP")
    else:
        img.quantize(colors=256, method=Image.Quantize.MEDIANCUT).save(b, "BMP")
    return b.getvalue()


def candidates(fmts, floor=False):
    """Variantes de mejor a peor calidad visual. Con floor=True se omiten las
    que degradan demasiado (mejor reducir el lienzo que usarlas)."""
    seq = []
    if "BMP" in fmts:
        seq += [("BMP", 24, tr("BMP 24 bits")), ("BMP", 8, tr("BMP 8 bits, 256 colores"))]
    if "GIF" in fmts:
        seq += [("GIF", 256, tr("GIF, {c} colores", c=256))]
    if "JPEG" in fmts:
        seq += [("JPEG", q, tr("JPEG calidad {q}", q=q)) for q in (95, 90, 85, 80)]
    if "GIF" in fmts:
        seq += [("GIF", 128, tr("GIF, {c} colores", c=128))]
    if "JPEG" in fmts:
        seq += [("JPEG", q, tr("JPEG calidad {q}", q=q)) for q in (75, 70, 65, 60, 55, 50)]
    if "GIF" in fmts:
        seq += [("GIF", c, tr("GIF, {c} colores", c=c)) for c in (64, 32, 16)]
    if floor:
        return seq
    if "JPEG" in fmts:
        seq += [("JPEG", q, tr("JPEG calidad {q}", q=q)) for q in (45, 40, 35, 30, 25)]
    if "GIF" in fmts:
        seq += [("GIF", c, tr("GIF, {c} colores", c=c)) for c in (8, 4, 2)]
    return seq


def encode(img: Image.Image, limits: Limits, fmt: str = "auto",
           floor: bool = False) -> Encoded:
    if img.width > limits.max_w or img.height > limits.max_h:
        raise EncodeError(tr("La imagen mide {w}×{h}; el máximo es {mw}×{mh}", w=img.width,
                             h=img.height, mw=limits.max_w, mh=limits.max_h))
    fmts = limits.formats if fmt == "auto" else [fmt]
    best = None
    for kind, arg, label in candidates(fmts, floor):
        data = {"GIF": _gif, "JPEG": _jpeg, "BMP": _bmp}[kind](img, arg)
        if best is None or len(data) < len(best.data):
            best = Encoded(data, kind, label, img.width, img.height)
        if len(data) <= limits.max_bytes:
            return Encoded(data, kind, label, img.width, img.height)
    raise EncodeError(tr(
        "Ni con la calidad más baja cabe en {kb} KB (lo más pequeño: {best} KB con {detail}). "
        "Reduce el tamaño del lienzo o recorta el fondo.", kb=limits.max_bytes // 1024,
        best=len(best.data) // 1024, detail=best.detail))


def encode_fitting(src: Image.Image, lay: Layout, limits: Limits,
                   fmt: str = "auto", trim: bool = False,
                   shrink: bool = True) -> tuple[Encoded, Image.Image]:
    """Compone y codifica; si no cabe y shrink=True, reduce el lienzo en
    pasos del 10 % hasta que quepa."""
    lay = Layout(**vars(lay))
    lay.width, lay.height = min(lay.width, limits.max_w), min(lay.height, limits.max_h)
    last = None
    steps = 12 if shrink else 1
    for i in range(steps):
        img = compose(src, lay)
        if trim:
            img = trim_to_content(img, lay.bg)
        try:
            # Primero calidad decente reduciendo el lienzo (hasta ~50 %);
            # sólo después se acepta degradar mucho los colores.
            return encode(img, limits, fmt, floor=shrink and i < 7), img
        except EncodeError as e:
            last = e
            if not shrink:
                break
            lay.width = max(16, int(lay.width * 0.9))
            lay.height = max(16, int(lay.height * 0.9))
            lay.offset_x, lay.offset_y = int(lay.offset_x * 0.9), int(lay.offset_y * 0.9)
    raise last


def verify(data: bytes, limits: Limits) -> str:
    """Comprobación final de lo que se va a escribir."""
    im = Image.open(io.BytesIO(data))
    if im.format not in limits.formats:
        raise EncodeError(tr("Formato {f} no admitido", f=im.format))
    if im.width > limits.max_w or im.height > limits.max_h:
        raise EncodeError(tr("Resolución por encima del límite"))
    if len(data) > limits.max_bytes:
        raise EncodeError(tr("Archivo por encima del tamaño máximo"))
    if im.format == "JPEG" and im.info.get("progressive"):
        raise EncodeError(tr("JPEG progresivo: el firmware no lo admite"))
    return f"{im.format} {im.width}×{im.height}, {len(data):,} bytes".replace(",", ".")
