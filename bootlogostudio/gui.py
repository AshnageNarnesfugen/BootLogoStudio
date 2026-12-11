"""Interfaz gráfica de Boot Logo Studio (PySide6, Linux y Windows)."""
from __future__ import annotations

import io
import os
import re
import shutil
import sys
import tempfile
import traceback

from PIL import Image
from PySide6.QtCore import QPoint, QRect, QSize, Qt, QThread, QTimer, Signal
from PySide6.QtGui import (QColor, QFont, QGuiApplication, QIcon, QImage,
                           QPainter, QPalette, QPixmap)
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QCheckBox, QColorDialog, QComboBox, QFileDialog,
    QFormLayout, QFrame, QGridLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit,
    QListWidget, QListWidgetItem, QMainWindow, QMessageBox, QProgressBar,
    QPushButton, QRadioButton, QScrollArea, QSizePolicy, QSlider, QSpinBox,
    QStackedWidget, QVBoxLayout, QWidget)

from . import __version__, hp, i18n, imaging, lenovo, sysinfo, usb
from .i18n import human, tr
from .imaging import Layout, Limits
from .vendors import BY_KEY, PROFILES, STATUS_LABEL

APP = "Boot Logo Studio"
ICON = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "icon.png")
STATUS_COLOR = {"auto": "#2e9e5b", "guiado": "#c9891a", "no": "#c0392b"}


# ------------------------------------------------------------------ utilidades
def pil_to_qimage(img: Image.Image) -> QImage:
    img = img.convert("RGBA")
    q = QImage(img.tobytes("raw", "RGBA"), img.width, img.height, QImage.Format_RGBA8888)
    return q.copy()


def bios_version(s: str) -> str:
    m = re.search(r"\((\s*[\d.]+)\s*\)", s)
    return m.group(1).strip() if m else ""


def card(title: str = "") -> tuple[QGroupBox, QVBoxLayout]:
    g = QGroupBox(title)
    lay = QVBoxLayout(g)
    lay.setSpacing(8)
    return g, lay


def wrap_label(text: str = "", rich=False) -> QLabel:
    l = QLabel(text)
    l.setWordWrap(True)
    l.setTextInteractionFlags(Qt.TextSelectableByMouse | Qt.LinksAccessibleByMouse)
    l.setOpenExternalLinks(True)
    if rich:
        l.setTextFormat(Qt.RichText)
    return l


class Worker(QThread):
    progress = Signal(int, int, str)
    done = Signal(object)
    failed = Signal(str)

    def __init__(self, fn, *args):
        super().__init__()
        self.fn, self.args = fn, args
        self.cancelled = False

    def run(self):
        try:
            self.done.emit(self.fn(*self.args, progress=self._p))
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            self.failed.emit(str(e) or e.__class__.__name__)

    def _p(self, a, b, msg=""):
        self.progress.emit(int(a), int(b), str(msg))


# ------------------------------------------------------------ vista previa
class BootPreview(QWidget):
    """Simula la pantalla de arranque. Se puede arrastrar el logo y soltar
    una imagen encima."""
    moved = Signal(int, int)
    dropped = Signal(str)
    open_requested = Signal()

    def __init__(self):
        super().__init__()
        self.setMinimumSize(480, 270)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setAcceptDrops(True)
        self.screen = QSize(1920, 1080)
        self.logo: QImage | None = None
        self.bg = QColor(0, 0, 0)
        self.footer = ""
        self._drag: QPoint | None = None
        self._start = (0, 0)
        self.offset = (0, 0)
        self.setCursor(Qt.OpenHandCursor)

    def set_state(self, logo, bg, footer, offset):
        self.logo, self.bg, self.footer, self.offset = logo, QColor(*bg), footer, offset
        if self._drag is None:
            self.setCursor(Qt.PointingHandCursor if logo is None else Qt.OpenHandCursor)
        self.update()

    def _rect(self) -> QRect:
        sw, sh = self.screen.width(), self.screen.height()
        k = min(self.width() / sw, (self.height()) / sh)
        w, h = int(sw * k), int(sh * k)
        return QRect((self.width() - w) // 2, (self.height() - h) // 2, w, h)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        r = self._rect()
        p.fillRect(self.rect(), self.palette().window())
        p.setPen(QColor(90, 90, 90))
        p.drawRect(r.adjusted(-1, -1, 0, 0))
        p.fillRect(r, self.bg)
        k = r.width() / self.screen.width()
        if self.logo is not None:
            w, h = self.logo.width() * k, self.logo.height() * k
            x = r.x() + (r.width() - w) / 2
            y = r.y() + (r.height() - h) / 2
            p.drawImage(QRect(int(x), int(y), max(1, int(w)), max(1, int(h))), self.logo)
        else:
            p.setPen(QColor(150, 150, 150))
            p.drawText(r, Qt.AlignCenter, tr("Haz clic aquí para abrir una imagen\no suéltala encima"))
        if self.footer:
            f = QFont()
            f.setPixelSize(max(8, int(22 * k)))
            p.setFont(f)
            p.setPen(QColor(200, 200, 200))
            p.drawText(r.adjusted(int(30 * k), 0, 0, -int(30 * k)),
                       Qt.AlignLeft | Qt.AlignBottom, self.footer)
        p.setPen(QColor(120, 120, 120))
        f = QFont()
        f.setPixelSize(11)
        p.setFont(f)
        p.drawText(r.adjusted(6, 4, -6, 0), Qt.AlignRight | Qt.AlignTop,
                   tr("Simulación {w}×{h}", w=self.screen.width(), h=self.screen.height()))

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and self.logo is None:
            # Sin imagen, el recuadro funciona como botón «Abrir imagen…».
            self.open_requested.emit()
            return
        if e.button() == Qt.LeftButton and self.logo is not None:
            self._drag = e.position().toPoint()
            self._start = self.offset
            self.setCursor(Qt.ClosedHandCursor)

    def mouseMoveEvent(self, e):
        if self._drag is not None:
            k = self._rect().width() / self.screen.width()
            d = e.position().toPoint() - self._drag
            self.moved.emit(self._start[0] + int(d.x() / k), self._start[1] + int(d.y() / k))

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.open_requested.emit()

    def mouseReleaseEvent(self, _):
        self._drag = None
        self.setCursor(Qt.PointingHandCursor if self.logo is None else Qt.OpenHandCursor)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        urls = e.mimeData().urls()
        if urls and urls[0].isLocalFile():
            self.dropped.emit(urls[0].toLocalFile())


# ===================================================================== páginas
class MachinePage(QWidget):
    profile_changed = Signal(object)
    use_bgrt = Signal(object)

    def __init__(self, machine: sysinfo.Machine):
        super().__init__()
        self.machine = machine
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        inner = QWidget()
        lay = QVBoxLayout(inner)
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setFrameShape(QFrame.NoFrame)
        sc.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        sc.setWidget(inner)
        outer.addWidget(sc)
        self.bgrt: Image.Image | None = None

        g, gl = card(tr("Tu equipo"))
        form = QFormLayout()
        rows = [(tr("Fabricante"), machine.vendor), (tr("Modelo"), machine.model or machine.product),
                (tr("Tipo de máquina"), machine.product), (tr("Placa"), machine.board),
                ("BIOS", f"{machine.bios_vendor} {machine.bios_version}".strip()),
                (tr("Fecha de la BIOS"), machine.bios_date),
                (tr("Modo de arranque"), "UEFI" if machine.uefi else tr("BIOS heredada / desconocido")),
                ("Secure Boot", tr(machine.secure_boot))]
        for k, v in rows:
            form.addRow(f"{k}:", wrap_label(v or "—"))
        gl.addLayout(form)
        lay.addWidget(g)

        g, gl = card(tr("Tipo de BIOS"))
        row = QHBoxLayout()
        self.combo = QComboBox()
        detected = machine.family
        for p in PROFILES:
            tag = "  ← " + tr("detectado") if p.key == detected else ""
            self.combo.addItem(f"{tr(p.name)}  [{tr(STATUS_LABEL[p.status])}]{tag}", p.key)
        self.combo.setCurrentIndex(self.combo.findData(detected))
        row.addWidget(self.combo, 1)
        self.badge = QLabel()
        row.addWidget(self.badge)
        gl.addLayout(row)
        self.info = wrap_label(rich=True)
        gl.addWidget(self.info)
        lay.addWidget(g)

        cur = sysinfo.current_firmware_logo()
        if cur:
            g, gl = card(tr("Logo actual del firmware (tabla ACPI BGRT)"))
            try:
                im = Image.open(io.BytesIO(cur))
                lbl = QLabel()
                pm = QPixmap.fromImage(pil_to_qimage(im))
                lbl.setPixmap(pm.scaled(360, 160, Qt.KeepAspectRatio, Qt.SmoothTransformation))
                gl.addWidget(lbl)
                gl.addWidget(wrap_label(tr(
                    "{w}×{h} píxeles. Es lo que el firmware muestra ahora; tu BIOS "
                    "admite al menos ese tamaño.", w=im.width, h=im.height)))
                self.bgrt = im.convert("RGBA")
                use = QPushButton(tr("Usarlo como punto de partida"))
                use.clicked.connect(lambda: self.use_bgrt.emit(self.bgrt))
                gl.addWidget(use, 0, Qt.AlignLeft)
            except Exception:
                gl.addWidget(QLabel(tr("No se pudo leer la imagen BGRT.")))
            lay.addWidget(g)

        lay.addStretch(1)
        self.combo.currentIndexChanged.connect(self._changed)
        self._changed()

    @property
    def profile(self):
        return BY_KEY[self.combo.currentData()]

    def _changed(self):
        p = self.profile
        c = STATUS_COLOR[p.status]
        self.badge.setText(tr(STATUS_LABEL[p.status]))
        self.badge.setStyleSheet(f"background:{c};color:white;border-radius:9px;"
                                 "padding:3px 10px;font-weight:bold")
        lim = p.limits
        upto = tr("hasta")
        parts = [f"<p>{tr(p.method)}</p>",
                 f"<p><b>{tr('Límites:')}</b> {', '.join(lim.formats)} · {upto} "
                 f"{lim.max_w}×{lim.max_h} px · {upto} {human(lim.max_bytes)}"
                 + (f" ({tr('ajustables')})" if p.editable_limits else "") + "</p>"]
        if p.os_note:
            parts.append(f"<p><i>{tr(p.os_note)}</i></p>")
        if p.notes:
            parts.append("<ul>" + "".join(f"<li>{tr(n)}</li>" for n in p.notes) + "</ul>")
        if p.sources:
            parts.append(f"<p>{tr('Fuentes:')} " + " · ".join(
                f'<a href="{s}">{s}</a>' if s.startswith("http") else tr(s)
                for s in p.sources) + "</p>")
        self.info.setText("".join(parts))
        self.profile_changed.emit(p)


class LogoPage(QWidget):
    encoded_changed = Signal(object)

    def __init__(self):
        super().__init__()
        self.src: Image.Image | None = None
        self.src_path = ""
        self.encoded: imaging.Encoded | None = None
        self.profile = None
        self.limits = Limits(768, 432, 60 * 1024)
        self.bg = (0, 0, 0)
        self.offset = [0, 0]
        self.timer = QTimer(self, singleShot=True, interval=180, timeout=self.render)

        lay = QHBoxLayout(self)
        left = QVBoxLayout()
        self.preview = BootPreview()
        self.preview.moved.connect(self._moved)
        self.preview.dropped.connect(self.load)
        self.preview.open_requested.connect(self.open_dialog)
        left.addWidget(self.preview, 1)
        hint = QLabel(tr("Arrastra el logo para moverlo; «Centrar» lo devuelve al centro. "
                         "Doble clic para cambiar de imagen."))
        hint.setStyleSheet("color:gray")
        left.addWidget(hint)
        lay.addLayout(left, 3)

        side = QWidget()
        sl = QVBoxLayout(side)
        sl.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setWidget(side)
        scroll.setMinimumWidth(430)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        lay.addWidget(scroll, 2)

        b = QPushButton(tr("Abrir imagen…"))
        b.setObjectName("primary")
        b.clicked.connect(self.open_dialog)
        sl.addWidget(b)
        self.src_label = wrap_label(tr("Ninguna imagen"))
        self.src_label.setStyleSheet("color:gray")
        sl.addWidget(self.src_label)

        g, gl = card(tr("Encuadre"))
        f = QFormLayout()
        self.fit = QComboBox()
        for k, v in imaging.FIT_MODES.items():
            self.fit.addItem(tr(v), k)
        f.addRow(tr("Modo:"), self.fit)
        zrow = QHBoxLayout()
        self.zoom = QSlider(Qt.Horizontal, minimum=5, maximum=300, value=100)
        self.zoom_l = QLabel("100 %")
        self.zoom_l.setMinimumWidth(48)
        zrow.addWidget(self.zoom)
        zrow.addWidget(self.zoom_l)
        f.addRow(tr("Zoom:"), zrow)
        crow = QHBoxLayout()
        self.bg_btn = QPushButton()
        self.bg_btn.clicked.connect(self.pick_bg)
        auto_bg = QPushButton(tr("Del borde"))
        auto_bg.setToolTip(tr("Usa el color de la esquina de la imagen como fondo"))
        auto_bg.clicked.connect(self.bg_from_image)
        crow.addWidget(self.bg_btn, 1)
        crow.addWidget(auto_bg)
        f.addRow(tr("Fondo:"), crow)
        center = QPushButton(tr("Centrar"))
        center.clicked.connect(self.recenter)
        f.addRow("", center)
        gl.addLayout(f)
        sl.addWidget(g)

        g, gl = card(tr("Archivo resultante"))
        f = QFormLayout()
        srow = QHBoxLayout()
        self.cw = QSpinBox(minimum=16, maximum=8192)
        self.ch = QSpinBox(minimum=16, maximum=8192)
        srow.addWidget(self.cw)
        srow.addWidget(QLabel("×"))
        srow.addWidget(self.ch)
        maxb = QPushButton(tr("Máx."))
        maxb.clicked.connect(self.max_canvas)
        srow.addWidget(maxb)
        f.addRow(tr("Lienzo:"), srow)
        self.fmt = QComboBox()
        f.addRow(tr("Formato:"), self.fmt)
        self.trim = QCheckBox(tr("Recortar los bordes del color de fondo"))
        self.trim.setToolTip(tr("El firmware centra el logo: un borde liso sólo gasta bytes."))
        self.shrink = QCheckBox(tr("Reducir el lienzo si no cabe"))
        self.shrink.setChecked(True)
        f.addRow(self.trim)
        f.addRow(self.shrink)
        gl.addLayout(f)
        self.meter = QProgressBar()
        self.meter.setTextVisible(True)
        gl.addWidget(self.meter)
        self.result = wrap_label()
        gl.addWidget(self.result)
        save = QPushButton(tr("Guardar logo como…"))
        save.clicked.connect(self.save_as)
        gl.addWidget(save)
        sl.addWidget(g)

        self.lim_box, gl = card(tr("Límites del firmware"))
        f = QFormLayout()
        self.lw = QSpinBox(minimum=16, maximum=8192)
        self.lh = QSpinBox(minimum=16, maximum=8192)
        lrow = QHBoxLayout()
        lrow.addWidget(self.lw)
        lrow.addWidget(QLabel("×"))
        lrow.addWidget(self.lh)
        f.addRow(tr("Resolución máx.:"), lrow)
        self.lkb = QSpinBox(minimum=1, maximum=16384, suffix=" KB")
        f.addRow(tr("Tamaño máx.:"), self.lkb)
        gl.addLayout(f)
        sl.addWidget(self.lim_box)

        g, gl = card(tr("Simulación"))
        self.scr = QComboBox()
        s = QGuiApplication.primaryScreen()
        native = (int(s.size().width() * s.devicePixelRatio()),
                  int(s.size().height() * s.devicePixelRatio())) if s else (1920, 1080)
        sizes = [native] + [x for x in [(1920, 1080), (1366, 768), (1600, 900), (2560, 1440),
                                        (3840, 2160), (1920, 1200), (2560, 1600)] if x != native]
        for i, (w, h) in enumerate(sizes):
            self.scr.addItem(f"{w}×{h}" + (f"  ({tr('esta pantalla')})" if i == 0 else ""),
                             (w, h))
        gl.addWidget(self.scr)
        sl.addWidget(g)
        sl.addStretch(1)

        for w in (self.fit, self.fmt, self.scr):
            w.currentIndexChanged.connect(self.schedule)
        for w in (self.cw, self.ch, self.lkb):
            w.valueChanged.connect(self.schedule)
        for w in (self.lw, self.lh):
            w.valueChanged.connect(self.max_canvas)
            w.valueChanged.connect(self.schedule)
        for w in (self.trim, self.shrink):
            w.toggled.connect(self.schedule)
        self.zoom.valueChanged.connect(lambda v: (self.zoom_l.setText(f"{v} %"), self.schedule()))
        self._paint_bg()

    # ------------------------------------------------------------- estado
    def set_profile(self, p):
        self.profile = p
        lim = p.limits
        for w, v in ((self.lw, lim.max_w), (self.lh, lim.max_h),
                     (self.lkb, max(1, lim.max_bytes // 1024))):
            w.blockSignals(True)
            w.setValue(v)
            w.blockSignals(False)
        self.lim_box.setEnabled(p.editable_limits)
        self.lkb.setEnabled(not p.hard_bytes)
        self.lkb.setToolTip(tr("Límite fijo del firmware") if p.hard_bytes else "")
        self.lim_box.setTitle(tr("Límites del firmware")
                              + ("" if p.editable_limits else f" ({tr('fijos')})"))
        self.fmt.blockSignals(True)
        self.fmt.clear()
        self.fmt.addItem(tr("Automático (el mejor que quepa)"), "auto")
        for f in lim.formats:
            self.fmt.addItem(imaging.EXT[f], f)
        self.fmt.blockSignals(False)
        self.max_canvas()
        self.schedule()

    def current_limits(self) -> Limits:
        p = self.profile
        if p and not p.editable_limits:
            return p.limits
        kb = self.lkb.value() * 1024
        if p and (p.hard_bytes or kb == (p.limits.max_bytes // 1024) * 1024):
            kb = p.limits.max_bytes
        return Limits(self.lw.value(), self.lh.value(), kb,
                      p.limits.formats if p else ["GIF", "JPEG", "BMP"])

    def max_canvas(self):
        lim = self.current_limits()
        for w, v in ((self.cw, lim.max_w), (self.ch, lim.max_h)):
            w.setMaximum(v)
            w.setValue(v)

    def schedule(self):
        lim = self.current_limits()
        self.cw.setMaximum(lim.max_w)
        self.ch.setMaximum(lim.max_h)
        self.timer.start()

    # ------------------------------------------------------------ acciones
    def open_dialog(self):
        path, _ = QFileDialog.getOpenFileName(
            self, tr("Elegir imagen"), os.path.expanduser("~"),
            tr("Imágenes") + " (*.png *.jpg *.jpeg *.gif *.bmp *.webp *.tif *.tiff *.ico);;"
            + tr("Todo") + " (*)")
        if path:
            self.load(path)

    def load(self, path: str):
        try:
            img = imaging.load(path)
        except Exception as e:
            QMessageBox.warning(self, APP, tr("No se pudo abrir la imagen:\n{e}", e=e))
            return
        self.load_image(img, os.path.basename(path))

    def load_image(self, img: Image.Image, name: str):
        self.src = img
        self.src_label.setText(f"{name} — {img.width}×{img.height}")
        self.offset = [0, 0]
        if self.fit.currentData() != "original" and img.width <= self.cw.value() \
                and img.height <= self.ch.value() and name == tr("Logo actual del firmware"):
            self.fit.setCurrentIndex(self.fit.findData("original"))
        self.render()

    def pick_bg(self):
        c = QColorDialog.getColor(QColor(*self.bg), self, tr("Color de fondo"))
        if c.isValid():
            self.bg = (c.red(), c.green(), c.blue())
            self._paint_bg()
            self.schedule()

    def bg_from_image(self):
        if self.src is None:
            return
        px = self.src.getpixel((0, 0))
        self.bg = tuple(px[:3]) if px[3] > 0 else (0, 0, 0)
        self._paint_bg()
        self.schedule()

    def _paint_bg(self):
        r, g, b = self.bg
        fg = "black" if r * .3 + g * .59 + b * .11 > 128 else "white"
        self.bg_btn.setText(f"#{r:02x}{g:02x}{b:02x}")
        self.bg_btn.setStyleSheet(f"background:rgb({r},{g},{b});color:{fg}")

    def recenter(self):
        self.offset = [0, 0]
        self.render()

    def _moved(self, x, y):
        self.offset = [x, y]
        self.schedule()

    def render(self):
        lim = self.current_limits()
        self.preview.screen = QSize(*self.scr.currentData())
        footer = ("To interrupt normal startup, press Enter"
                  if self.profile and self.profile.key == "lenovo_thinkpad" else "")
        if self.src is None:
            self.preview.set_state(None, self.bg, footer, tuple(self.offset))
            self.meter.setRange(0, lim.max_bytes)
            self.meter.setValue(0)
            self.meter.setFormat(tr("{a} de {b}", a="0", b=human(lim.max_bytes)))
            return
        lay = Layout(self.cw.value(), self.ch.value(), self.fit.currentData(),
                     self.zoom.value() / 100, self.bg, *self.offset)
        try:
            enc, img = imaging.encode_fitting(self.src, lay, lim, self.fmt.currentData(),
                                              self.trim.isChecked(), self.shrink.isChecked())
            imaging.verify(enc.data, lim)
        except imaging.EncodeError as e:
            self.encoded = None
            self.result.setText(f"<span style='color:#c0392b'><b>{tr('No cabe.')}</b> "
                                f"{e}</span>")
            self.meter.setRange(0, 1)
            self.meter.setValue(1)
            self.meter.setFormat(tr("Demasiado grande"))
            self.meter.setStyleSheet("QProgressBar::chunk{background:#c0392b}")
            self.encoded_changed.emit(None)
            return
        self.encoded = enc
        # La vista previa muestra lo que se va a grabar, decodificado.
        shown = Image.open(io.BytesIO(enc.data))
        self.preview.set_state(pil_to_qimage(shown), self.bg, footer, tuple(self.offset))
        self.meter.setRange(0, lim.max_bytes)
        self.meter.setValue(len(enc.data))
        self.meter.setFormat(tr("{a} de {b}", a=human(len(enc.data)),
                                b=human(lim.max_bytes)))
        self.meter.setStyleSheet("QProgressBar::chunk{background:#2e9e5b}")
        shrunk = (enc.width, enc.height) != (self.cw.value(), self.ch.value()) \
            and not self.trim.isChecked()
        self.result.setText(
            f"<b>LOGO.{enc.ext}</b> · {enc.detail} · {enc.width}×{enc.height} px"
            + (f"<br><span style='color:#c9891a'>{tr('Lienzo reducido para que quepa.')}"
               "</span>" if shrunk else ""))
        self.encoded_changed.emit(enc)

    def save_as(self):
        if not self.encoded:
            QMessageBox.information(self, APP, tr("Primero prepara un logo que quepa."))
            return
        path, _ = QFileDialog.getSaveFileName(
            self, tr("Guardar logo"), os.path.join(os.path.expanduser("~"), f"LOGO.{self.encoded.ext}"))
        if path:
            with open(path, "wb") as f:
                f.write(self.encoded.data)


class ApplyPage(QWidget):
    def __init__(self, machine: sysinfo.Machine, logo_page: LogoPage):
        super().__init__()
        self.machine = machine
        self.logo_page = logo_page
        self.profile = None
        self.iso: str | None = None
        self.worker: Worker | None = None
        self.outer = QVBoxLayout(self)
        self.outer.setContentsMargins(0, 0, 0, 0)
        self.body: QWidget | None = None
        self.mode = None

    def set_profile(self, p):
        self.profile = p
        self.mode = None
        if self.body:
            self.body.deleteLater()
        self.body = QWidget()
        lay = QVBoxLayout(self.body)
        lay.setContentsMargins(0, 0, 0, 0)
        {"lenovo_thinkpad": self._lenovo, "hp_business": self._hp}.get(
            p.key, self._guided if p.status == "guiado" else self._unsupported)(lay)
        if p.steps:
            g, gl = card(tr("Pasos"))
            gl.addWidget(wrap_label("<ol>" + "".join(f"<li>{tr(s)}</li>" for s in p.steps)
                                    + "</ol>", rich=True))
            lay.addWidget(g)
        lay.addStretch(1)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setWidget(self.body)
        while self.outer.count():
            it = self.outer.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        self.outer.addWidget(scroll)
        self.body = scroll

    # ------------------------------------------------------------ comunes
    def _logo_summary(self) -> QLabel:
        self.logo_lbl = wrap_label(rich=True)
        self.refresh_logo()
        return self.logo_lbl

    def refresh_logo(self, *_):
        if not hasattr(self, "logo_lbl"):
            return
        try:
            enc = self.logo_page.encoded
            self.logo_lbl.setText(
                tr("Logo listo: {f}", f=f"<b>LOGO.{enc.ext}</b> · {enc.width}×{enc.height} · "
                   f"{human(len(enc.data))}") if enc else
                "<span style='color:#c0392b'>"
                + tr("Todavía no hay un logo válido (paso 2).") + "</span>")
        except RuntimeError:
            pass

    def _progress_row(self, lay):
        self.pbar = QProgressBar()
        self.pbar.hide()
        self.plabel = wrap_label()
        lay.addWidget(self.pbar)
        lay.addWidget(self.plabel)

    def _run(self, fn, *args, on_done=None, busy=()):
        if self.worker and self.worker.isRunning():
            return
        self.pbar.show()
        self.pbar.setRange(0, 0)
        for b in busy:
            b.setEnabled(False)
        w = Worker(fn, *args)

        def prog(a, b, msg):
            if b:
                self.pbar.setRange(0, 1000)
                self.pbar.setValue(int(a * 1000 / b))
            self.plabel.setText(msg)

        def fin(res):
            self.pbar.hide()
            for b in busy:
                b.setEnabled(True)
            if on_done:
                on_done(res)

        def fail(msg):
            self.pbar.hide()
            for b in busy:
                b.setEnabled(True)
            self.plabel.setText(f"<span style='color:#c0392b'>{msg}</span>")
            QMessageBox.critical(self, APP, msg)

        w.progress.connect(prog)
        w.done.connect(fin)
        w.failed.connect(fail)
        self.worker = w
        w.start()

    def _need_logo(self) -> imaging.Encoded | None:
        enc = self.logo_page.encoded
        if not enc:
            QMessageBox.information(self, APP, tr("Primero prepara un logo válido en el paso 2."))
        return enc

    # ------------------------------------------------------------- Lenovo
    def _lenovo(self, lay):
        g, gl = card(tr("1 · Actualización de BIOS de Lenovo"))
        row = QHBoxLayout()
        row.addWidget(QLabel(tr("Tipo de máquina:")))
        self.mtm = QLineEdit(self.machine.mtm4 if "lenovo" in self.machine.vendor.lower() else "")
        self.mtm.setMaxLength(4)
        self.mtm.setFixedWidth(70)
        self.mtm.setToolTip(tr("Los 4 primeros caracteres del tipo de máquina (p. ej. 20L6)"))
        row.addWidget(self.mtm)
        self.find_btn = QPushButton(tr("Buscar y descargar"))
        self.find_btn.setObjectName("primary")
        self.find_btn.clicked.connect(self.lenovo_find)
        row.addWidget(self.find_btn)
        local = QPushButton(tr("Usar una ISO que ya tengo…"))
        local.clicked.connect(self.lenovo_local)
        row.addWidget(local)
        row.addStretch(1)
        gl.addLayout(row)
        self.iso_lbl = wrap_label(tr("Aún no hay ISO."), rich=True)
        gl.addWidget(self.iso_lbl)
        lay.addWidget(g)

        g, gl = card(tr("2 · Crear el USB"))
        gl.addWidget(self._logo_summary())
        self.mode = QButtonGroup(self)
        modes = [("image", tr("Grabar la imagen completa en el USB (borra el USB; lo más fiable)")),
                 ("copy", tr("Copiar los archivos a un USB FAT32 ya formateado (no borra nada; "
                          "sólo arranque UEFI)")),
                 ("save", tr("Sólo guardar la imagen .img (para grabarla con otra herramienta)"))]
        for i, (k, t) in enumerate(modes):
            rb = QRadioButton(t)
            rb.setProperty("mode", k)
            self.mode.addButton(rb, i)
            gl.addWidget(rb)
        self.mode.button(0).setChecked(True)
        drow = QHBoxLayout()
        self.disks = QComboBox()
        self.disks.setMinimumWidth(320)
        drow.addWidget(QLabel("USB:"))
        drow.addWidget(self.disks, 1)
        ref = QPushButton(tr("Actualizar"))
        ref.clicked.connect(self.refresh_disks)
        drow.addWidget(ref)
        gl.addLayout(drow)
        self.restore = QCheckBox(tr("USB para volver al logo de Lenovo (sin logo; al flashear "
                                 "responde N a «Keep the custom start up image?»)"))
        gl.addWidget(self.restore)
        self.make_btn = QPushButton(tr("Crear USB"))
        self.make_btn.setObjectName("primary")
        self.make_btn.clicked.connect(self.lenovo_make)
        gl.addWidget(self.make_btn)
        self._progress_row(gl)
        lay.addWidget(g)
        self.mode.idToggled.connect(lambda *_: self.refresh_disks())
        self.refresh_disks()

    def refresh_disks(self):
        if not hasattr(self, "disks"):
            return
        self.disks.clear()
        mode = self.mode.checkedButton().property("mode") if self.mode else "copy"
        try:
            disks = usb.list_disks()
        except Exception as e:
            self.disks.addItem(tr("Error al listar: {e}", e=e), None)
            return
        if mode == "save":
            self.disks.addItem(tr("(no hace falta USB)"), None)
            self.disks.setEnabled(False)
            return
        self.disks.setEnabled(True)
        for d in disks:
            if mode == "image":
                self.disks.addItem(d.describe(), d)
            else:
                for v in d.volumes:
                    if v.fstype.lower() in ("vfat", "fat32", "fat", "fat16"):
                        self.disks.addItem(
                            f"{v.label or v.device} — {v.fstype} — "
                            f"{v.mountpoint or tr('sin montar')} — {d.model}", v)
        if not self.disks.count():
            self.disks.addItem(tr("No hay ningún USB FAT32 conectado") if mode == "copy"
                               else tr("No hay ningún USB conectado"), None)

    def lenovo_find(self):
        mtm = self.mtm.text().strip().upper()
        if len(mtm) != 4:
            QMessageBox.information(self, APP, tr("Escribe los 4 primeros caracteres del tipo "
                                    "de máquina (está en la etiqueta de debajo, p. ej. 20L6)."))
            return

        def job(progress):
            progress(0, 0, tr("Consultando el catálogo de Lenovo…"))
            pkg = lenovo.find_bios(mtm)
            progress(0, 0, tr("Descargando {iso} (BIOS {v})…", iso=pkg.iso_name,
                              v=pkg.version))
            path = lenovo.download(pkg.iso_url, lambda a, b: progress(
                a, b, tr("Descargando {iso}: {a} de {b}", iso=pkg.iso_name, a=human(a),
                         b=human(b))))
            progress(0, 0, tr("Comprobando la ISO…"))
            return pkg, path, lenovo.inspect_iso(path)

        self._run(job, on_done=lambda r: self._iso_ready(r[1], r[2], r[0]),
                  busy=(self.find_btn,))

    def lenovo_local(self):
        path, _ = QFileDialog.getOpenFileName(self, tr("ISO de BIOS de Lenovo"),
                                              os.path.expanduser("~"),
                                              "ISO (*.iso);;" + tr("Todo") + " (*)")
        if path:
            self._run(lambda progress: lenovo.inspect_iso(path),
                      on_done=lambda info: self._iso_ready(path, info, None))

    def _iso_ready(self, path, info: lenovo.IsoInfo, pkg):
        self.iso = path
        cur = bios_version(self.machine.bios_version)
        ver = pkg.version if pkg else ""
        bios = ", ".join(info.bios_dirs) or "?"
        lines = [tr("{iso} — imagen de BIOS {bios}", iso=f"<b>{os.path.basename(path)}</b>",
                    bios=bios) + (tr(" (versión {v})", v=ver) if ver else "")]
        if cur and ver:
            if ver == cur:
                lines.append(tr("Es la misma versión que tienes instalada: sólo cambiará el logo."))
            else:
                lines.append(tr("Tu BIOS es la {cur}. <b>Al aplicar el logo también se "
                                "actualizará a la {ver}.</b>", cur=cur, ver=ver))
        if info.flasher_has_logo:
            lines.append("<span style='color:#2e9e5b'>"
                         + tr("✔ El flasher de esta ISO admite el logo personalizado.")
                         + "</span>")
        else:
            lines.append("<span style='color:#c0392b'>"
                         + tr("✘ No se encontró soporte de logo en el flasher de esta ISO.")
                         + "</span>")
        self.iso_lbl.setText("<br>".join(lines))
        self.plabel.setText("")

    def lenovo_make(self):
        if not self.iso:
            QMessageBox.information(self, APP, tr("Primero busca o elige la ISO de BIOS (punto 1)."))
            return
        restore = self.restore.isChecked()
        enc = None if restore else self._need_logo()
        if not restore and not enc:
            return
        mode = self.mode.checkedButton().property("mode")
        target = self.disks.currentData()
        if mode != "save" and target is None:
            QMessageBox.information(self, APP, tr("Conecta un USB y pulsa «Actualizar»."))
            return
        out = None
        if mode == "save":
            out, _ = QFileDialog.getSaveFileName(
                self, tr("Guardar imagen"), os.path.join(os.path.expanduser("~"),
                                                     "thinkpad-logo-usb.img"),
                tr("Imagen") + " (*.img)")
            if not out:
                return
        if mode == "image":
            r = QMessageBox.warning(
                self, APP, tr("Se BORRARÁ todo el contenido de:\n\n{d}\n\n¿Seguro que "
                              "quieres continuar?", d=target.describe()),
                QMessageBox.Yes | QMessageBox.Cancel,
                QMessageBox.Cancel)
            if r != QMessageBox.Yes:
                return
        iso = self.iso

        def job(progress):
            work = tempfile.mkdtemp(prefix="bootlogo-")
            try:
                img = os.path.join(work, "usb.img")
                progress(0, 0, tr("Extrayendo la imagen El Torito e insertando el logo…"))
                lenovo.build_image(iso, enc.data if enc else None,
                                   enc.ext if enc else None, img)
                if mode == "save":
                    shutil.copyfile(img, out)
                    return tr("Imagen guardada en {p}", p=out)
                if mode == "image":
                    usb.write_image(img, target, progress)
                    return tr("USB grabado y verificado.")
                mp = usb.ensure_mounted(target)
                tree = os.path.join(work, "tree")
                os.makedirs(tree)
                lenovo.extract_tree(img, tree)
                usb.copy_tree(tree, mp, lambda i, n, f: progress(i, n, tr("Copiando {f}", f=f)))
                return tr("Archivos copiados a {p}.", p=mp)
            finally:
                shutil.rmtree(work, ignore_errors=True)

        def done(msg):
            self.plabel.setText(f"<span style='color:#2e9e5b'><b>{msg}</b></span> "
                                + tr("Sigue los pasos de abajo para aplicarlo."))
            QMessageBox.information(self, APP, msg + (
                "" if mode == "save" else
                "\n\n" + tr("Ahora reinicia, pulsa F12 y arranca desde el USB.")))

        self._run(job, on_done=done, busy=(self.make_btn,))

    # ----------------------------------------------------------------- HP
    def _hp(self, lay):
        g, gl = card(tr("Aplicar con HP Client Management Script Library"))
        gl.addWidget(self._logo_summary())
        f = QFormLayout()
        self.hp_pw = QLineEdit()
        self.hp_pw.setEchoMode(QLineEdit.Password)
        self.hp_pw.setPlaceholderText(tr("Sólo si la BIOS tiene contraseña"))
        f.addRow(tr("Contraseña de la BIOS:"), self.hp_pw)
        gl.addLayout(f)
        row = QHBoxLayout()
        self.hp_apply = QPushButton(tr("Aplicar en este equipo"))
        self.hp_apply.setObjectName("primary")
        self.hp_apply.clicked.connect(lambda: self.hp_run(False))
        clear = QPushButton(tr("Restaurar logo de HP"))
        clear.clicked.connect(lambda: self.hp_run(True))
        export = QPushButton(tr("Guardar logo + script .ps1…"))
        export.clicked.connect(self.hp_export)
        for b in (self.hp_apply, clear):
            b.setEnabled(sysinfo.IS_WINDOWS)
            if not sysinfo.IS_WINDOWS:
                b.setToolTip(tr("Sólo en Windows"))
        row.addWidget(self.hp_apply)
        row.addWidget(clear)
        row.addWidget(export)
        row.addStretch(1)
        gl.addLayout(row)
        self._progress_row(gl)
        lay.addWidget(g)

    def hp_run(self, clear: bool):
        enc = None if clear else self._need_logo()
        if not clear and not enc:
            return
        pw = self.hp_pw.text()

        def job(progress):
            path = None
            if enc:
                path = os.path.join(tempfile.gettempdir(), "bootlogostudio-logo.jpg")
                with open(path, "wb") as f:
                    f.write(enc.data)
            progress(0, 0, tr("Esperando la autorización de administrador…"))
            res = hp.apply(path, pw)
            if res != "OK":
                raise OSError(res)
            return tr("Hecho. Reinicia para ver el cambio.")

        self._run(job, on_done=lambda m: (self.plabel.setText(m),
                                          QMessageBox.information(self, APP, m)))

    def hp_export(self):
        enc = self._need_logo()
        if not enc:
            return
        d = QFileDialog.getExistingDirectory(self, tr("Carpeta de destino"), os.path.expanduser("~"))
        if not d:
            return
        logo = os.path.join(d, "LOGO.JPG")
        with open(logo, "wb") as f:
            f.write(enc.data)
        hp.save_script(os.path.join(d, "aplicar-logo-hp.ps1"), "LOGO.JPG")
        hp.save_script(os.path.join(d, "restaurar-logo-hp.ps1"), None)
        QMessageBox.information(self, APP, tr(
            "Guardado en {d}.\n\nEn el equipo HP, abre PowerShell como administrador en esa "
            "carpeta y ejecuta:\npowershell -ExecutionPolicy Bypass -File aplicar-logo-hp.ps1",
            d=d))

    # ------------------------------------------------------------- guiado
    def _guided(self, lay):
        g, gl = card(tr("Preparar el archivo"))
        gl.addWidget(self._logo_summary())
        drow = QHBoxLayout()
        self.disks = QComboBox()
        drow.addWidget(QLabel(tr("USB FAT32:")))
        drow.addWidget(self.disks, 1)
        ref = QPushButton(tr("Actualizar"))
        ref.clicked.connect(self.refresh_disks)
        drow.addWidget(ref)
        gl.addLayout(drow)
        row = QHBoxLayout()
        b = QPushButton(tr("Guardar en el USB"))
        b.setObjectName("primary")
        b.clicked.connect(self.guided_usb)
        b2 = QPushButton(tr("Guardar en una carpeta…"))
        b2.clicked.connect(self.logo_page.save_as)
        row.addWidget(b)
        row.addWidget(b2)
        row.addStretch(1)
        gl.addLayout(row)
        self._progress_row(gl)
        lay.addWidget(g)
        self.refresh_disks()

    def guided_usb(self):
        enc = self._need_logo()
        vol = self.disks.currentData()
        if not enc:
            return
        if vol is None:
            QMessageBox.information(self, APP, tr("Conecta un USB formateado en FAT32."))
            return
        try:
            mp = usb.ensure_mounted(vol)
            path = os.path.join(mp, f"LOGO.{enc.ext}")
            with open(path, "wb") as f:
                f.write(enc.data)
                f.flush()
                os.fsync(f.fileno())
        except Exception as e:
            QMessageBox.critical(self, APP, str(e))
            return
        self.plabel.setText(tr("Guardado en {p}", p=path))
        QMessageBox.information(self, APP, tr("Guardado en {p}", p=path))

    def _unsupported(self, lay):
        g, gl = card(tr("Sin vía oficial"))
        gl.addWidget(wrap_label(
            f"<p>{tr(self.profile.method)}</p><p>"
            + tr("Boot Logo Studio no reescribe ROMs de BIOS: un error ahí puede dejar el "
                 "equipo sin arrancar y, en placas con firma de BIOS, el flasheo de una ROM "
                 "modificada se rechaza o rompe la cadena de confianza.")
            + "</p><p>" + tr("Puedes preparar y guardar igualmente el logo en el paso 2.")
            + "</p>", rich=True))
        lay.addWidget(g)


# ================================================================== ventana
class MainWindow(QMainWindow):
    def __init__(self, machine: sysinfo.Machine | None = None):
        super().__init__()
        self.setWindowTitle(f"{APP} {__version__}")
        self.resize(1180, 760)
        self.machine = machine or sysinfo.detect()

        root = QWidget()
        h = QHBoxLayout(root)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)
        self.steps = QListWidget()
        self.steps.setObjectName("steps")
        self.steps.setFixedWidth(210)
        for t in (tr("1   Equipo y BIOS"), tr("2   Diseñar el logo"), tr("3   Aplicar")):
            QListWidgetItem(t, self.steps)
        h.addWidget(self.steps)

        right = QVBoxLayout()
        right.setContentsMargins(18, 14, 18, 14)
        head = QLabel(f"<span style='font-size:18pt;font-weight:600'>{APP}</span>"
                      f"<br><span style='color:gray'>{self.machine.vendor} "
                      f"{self.machine.model} · BIOS {self.machine.bios_version}</span>")
        hrow = QHBoxLayout()
        hrow.addWidget(head, 1)
        self.lang = QComboBox()
        self.lang.setToolTip(tr("Idioma"))
        for code, name in i18n.LANGS.items():
            self.lang.addItem(name, code)
        self.lang.setCurrentIndex(self.lang.findData(i18n.current()))
        self.lang.currentIndexChanged.connect(self._change_language)
        hrow.addWidget(self.lang, 0, Qt.AlignTop)
        right.addLayout(hrow)
        self.stack = QStackedWidget()
        self.logo = LogoPage()
        self.mach = MachinePage(self.machine)
        self.apply = ApplyPage(self.machine, self.logo)
        for w in (self.mach, self.logo, self.apply):
            self.stack.addWidget(w)
        right.addWidget(self.stack, 1)
        nav = QHBoxLayout()
        self.back = QPushButton(tr("← Atrás"))
        self.next = QPushButton(tr("Siguiente →"))
        self.next.setObjectName("primary")
        nav.addStretch(1)
        nav.addWidget(self.back)
        nav.addWidget(self.next)
        right.addLayout(nav)
        h.addLayout(right, 1)
        self.setCentralWidget(root)

        self.mach.profile_changed.connect(self._profile)
        self.mach.use_bgrt.connect(lambda im: (self.logo.load_image(im, tr("Logo actual del firmware")),
                                               self.steps.setCurrentRow(1)))
        self.logo.encoded_changed.connect(self.apply.refresh_logo)
        self.steps.currentRowChanged.connect(self._go)
        self.back.clicked.connect(lambda: self.steps.setCurrentRow(self.stack.currentIndex() - 1))
        self.next.clicked.connect(lambda: self.steps.setCurrentRow(self.stack.currentIndex() + 1))
        self._profile(self.mach.profile)
        self.steps.setCurrentRow(0)

    def _profile(self, p):
        self.logo.set_profile(p)
        self.apply.set_profile(p)

    def _change_language(self):
        """Guarda el idioma y rehace la ventana conservando el trabajo."""
        i18n.set_language(self.lang.currentData())
        new = MainWindow(self.machine)
        new.mach.combo.setCurrentIndex(self.mach.combo.currentIndex())
        if self.logo.src is not None:
            lp, np_ = self.logo, new.logo
            np_.bg = lp.bg
            np_._paint_bg()
            for a in ("fit", "fmt", "scr"):
                getattr(np_, a).setCurrentIndex(getattr(lp, a).currentIndex())
            for a in ("lw", "lh", "lkb", "cw", "ch", "zoom"):
                getattr(np_, a).setValue(getattr(lp, a).value())
            np_.trim.setChecked(lp.trim.isChecked())
            np_.shrink.setChecked(lp.shrink.isChecked())
            np_.load_image(lp.src, lp.src_label.text().split(" — ")[0])
            np_.offset = list(lp.offset)
            np_.render()
        if self.apply.iso and hasattr(new.apply, "iso_lbl"):
            new.apply.iso = self.apply.iso
            new.apply.iso_lbl.setText(os.path.basename(self.apply.iso))
        new.steps.setCurrentRow(self.stack.currentIndex())
        new.setGeometry(self.geometry())
        new.show()
        global _window
        _window = new
        self.close()
        self.deleteLater()

    def _go(self, i):
        self.stack.setCurrentIndex(i)
        self.back.setVisible(i > 0)
        self.next.setVisible(i < 2)
        if i == 2:
            self.apply.refresh_logo()


STYLE = """
QListWidget#steps { border: none; padding-top: 70px; font-size: 11pt;
  background: palette(alternate-base); }
QListWidget#steps::item { padding: 12px 18px; }
QListWidget#steps::item:selected { background: palette(highlight);
  color: palette(highlighted-text); }
QGroupBox { font-weight: 600; border: 1px solid palette(mid); border-radius: 8px;
  margin-top: 12px; padding: 12px 10px 10px 10px; }
QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 4px; }
QGroupBox QLabel, QGroupBox QCheckBox, QGroupBox QRadioButton { font-weight: normal; }
QPushButton { padding: 6px 14px; border-radius: 6px; }
QPushButton#primary { background: #2f6fde; color: white; font-weight: 600;
  border: none; }
QPushButton#primary:disabled { background: palette(mid); }
QProgressBar { border: 1px solid palette(mid); border-radius: 5px; text-align: center;
  min-height: 18px; }
"""


def main():
    app = QApplication(sys.argv)
    app.setApplicationName(APP)
    app.setApplicationVersion(__version__)
    app.setDesktopFileName("boot-logo-studio")
    app.setWindowIcon(QIcon(ICON))
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    global _window
    _window = MainWindow()
    if len(sys.argv) > 1 and os.path.isfile(sys.argv[1]):
        _window.logo.load(sys.argv[1])
    _window.show()
    sys.exit(app.exec())


_window = None


if __name__ == "__main__":
    main()
