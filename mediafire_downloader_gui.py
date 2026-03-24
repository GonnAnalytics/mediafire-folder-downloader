"""
╔══════════════════════════════════════════════════════════════╗
║       MEDIAFIRE FOLDER DOWNLOADER — v2.0                     ║
║       Python 3.13+ · Windows · tkinter                       ║
╚══════════════════════════════════════════════════════════════╝

INSTALACIÓN (una sola vez en CMD):
    py -m pip install requests beautifulsoup4

EJECUCIÓN:
    py mediafire_downloader_gui.py

NOVEDADES v2.0:
  • Checkboxes para seleccionar archivos individualmente
  • Panel de progreso por archivo en descarga paralela (plegable)
  • Historial completo: carpetas visitadas + archivos descargados
  • Historial guardado en disco (mfd_history.json)
"""

# ══════════════════════════════════════════════════════════════
# BLOQUE 1 — IMPORTACIONES
# ══════════════════════════════════════════════════════════════

import os
import re
import json
import time
import threading
import concurrent.futures
from datetime import datetime

import tkinter as tk
from tkinter import ttk, filedialog, messagebox

import requests
from bs4 import BeautifulSoup


# ══════════════════════════════════════════════════════════════
# BLOQUE 2 — CONSTANTES
# ══════════════════════════════════════════════════════════════

API_BASE   = "https://www.mediafire.com/api/1.5"
CHUNK_SIZE = 1024 * 1024  # 1 MB

# Archivo donde se guarda el historial (misma carpeta que el .py)
HISTORIAL_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mfd_history.json")

COLOR = {
    "bg":       "#1a1a2e",
    "surface":  "#16213e",
    "card":     "#0f3460",
    "accent":   "#e94560",
    "accent2":  "#533483",
    "text":     "#eaeaea",
    "text_dim": "#8892a4",
    "success":  "#4ecca3",
    "warning":  "#f5a623",
    "error":    "#e94560",
    "border":   "#2d3561",
    "check_on": "#4ecca3",
}

FONT = {
    "title":   ("Consolas", 16, "bold"),
    "heading": ("Consolas", 11, "bold"),
    "body":    ("Consolas", 10),
    "small":   ("Consolas", 9),
    "mono":    ("Courier New", 9),
}

HEADERS_HTTP = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )
}


# ══════════════════════════════════════════════════════════════
# BLOQUE 3 — UTILIDADES PURAS
# ══════════════════════════════════════════════════════════════

def formatear_bytes(n_bytes):
    if n_bytes is None:
        return "—"
    try:
        n = int(n_bytes)
    except (ValueError, TypeError):
        return "—"
    for u in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024:
            return f"{n:.1f} {u}"
        n /= 1024
    return f"{n:.1f} PB"


def extraer_folder_key(url: str):
    m = re.search(r"mediafire\.com/folder/([a-zA-Z0-9]+)", url)
    return m.group(1) if m else None


def extension_icono(nombre: str) -> str:
    ext = os.path.splitext(nombre)[1].lower()
    return {
        ".mp3": "♪", ".flac": "♪", ".wav": "♪", ".ogg": "♪", ".aac": "♪",
        ".mp4": "▶", ".mkv": "▶", ".avi": "▶", ".mov": "▶",
        ".jpg": "i", ".jpeg": "i", ".png": "i", ".gif": "i",
        ".zip": "Z", ".rar": "Z", ".7z": "Z", ".tar": "Z",
        ".pdf": "P", ".doc": "W", ".docx": "W", ".txt": "T",
        ".exe": "E", ".iso": "D", ".py": "py",
    }.get(ext, "·")


# ══════════════════════════════════════════════════════════════
# BLOQUE 4 — HISTORIAL (lectura/escritura en JSON)
# ══════════════════════════════════════════════════════════════
#
# El historial se guarda en un archivo JSON en disco.
# JSON (JavaScript Object Notation) es un formato de texto
# estándar para guardar datos estructurados. Python lo maneja
# con el módulo json que ya viene incluido.
#
# Estructura del archivo:
# {
#   "carpetas": [
#     {"url": "...", "nombre": "...", "fecha": "...", "archivos": 5}
#   ],
#   "descargas": [
#     {"nombre": "...", "tamanio": "...", "fecha": "...", "carpeta_url": "..."}
#   ]
# }

class Historial:
    """Gestiona la persistencia del historial en disco."""

    def __init__(self):
        # Cargamos el historial existente o empezamos con uno vacío
        self._datos = self._cargar()

    def _cargar(self) -> dict:
        """Lee el JSON del disco. Si no existe o está corrupto, devuelve vacío."""
        try:
            with open(HISTORIAL_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            return {"carpetas": [], "descargas": []}

    def _guardar(self):
        """Escribe el estado actual al disco."""
        # indent=2 hace el JSON legible por humanos (con sangría)
        with open(HISTORIAL_FILE, "w", encoding="utf-8") as f:
            json.dump(self._datos, f, ensure_ascii=False, indent=2)

    def registrar_carpeta(self, url: str, nombre: str, n_archivos: int):
        """Agrega o actualiza una carpeta en el historial."""
        # Removemos si ya existía (para actualizar con datos frescos)
        self._datos["carpetas"] = [
            c for c in self._datos["carpetas"] if c.get("url") != url
        ]
        # Insertamos al principio (más reciente primero)
        self._datos["carpetas"].insert(0, {
            "url":      url,
            "nombre":   nombre,
            "fecha":    datetime.now().strftime("%Y-%m-%d %H:%M"),
            "archivos": n_archivos,
        })
        # Guardamos solo las últimas 50 carpetas
        self._datos["carpetas"] = self._datos["carpetas"][:50]
        self._guardar()

    def registrar_descarga(self, nombre: str, tamanio_bytes, carpeta_url: str):
        """Registra un archivo descargado exitosamente."""
        self._datos["descargas"].insert(0, {
            "nombre":      nombre,
            "tamanio":     formatear_bytes(tamanio_bytes),
            "fecha":       datetime.now().strftime("%Y-%m-%d %H:%M"),
            "carpeta_url": carpeta_url,
        })
        # Guardamos solo las últimas 200 descargas
        self._datos["descargas"] = self._datos["descargas"][:200]
        self._guardar()

    def get_carpetas(self) -> list:
        return self._datos.get("carpetas", [])

    def get_descargas(self) -> list:
        return self._datos.get("descargas", [])

    def limpiar_carpetas(self):
        self._datos["carpetas"] = []
        self._guardar()

    def limpiar_descargas(self):
        self._datos["descargas"] = []
        self._guardar()


# ══════════════════════════════════════════════════════════════
# BLOQUE 5 — API MEDIAFIRE
# ══════════════════════════════════════════════════════════════

class MediaFireAPI:

    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update(HEADERS_HTTP)

    def info_carpeta(self, folder_key: str) -> dict | None:
        try:
            r = self.session.get(
                f"{API_BASE}/folder/get_info.php",
                params={"folder_key": folder_key, "response_format": "json"},
                timeout=12
            )
            r.raise_for_status()
            data = r.json()
            if data.get("response", {}).get("result") == "Success":
                return data["response"]["folder_info"]
        except Exception:
            pass
        return None

    def listar_archivos(self, folder_key: str) -> list[dict]:
        archivos = []
        chunk = 1
        while True:
            try:
                r = self.session.get(
                    f"{API_BASE}/folder/get_content.php",
                    params={
                        "folder_key":      folder_key,
                        "content_type":    "files",
                        "chunk":           chunk,
                        "chunk_size":      100,
                        "response_format": "json",
                    },
                    timeout=15
                )
                r.raise_for_status()
                data = r.json().get("response", {})
                if data.get("result") != "Success":
                    break
                contenido = data.get("folder_content", {})
                lote = contenido.get("files", [])
                if not lote:
                    break
                archivos.extend(lote)
                if contenido.get("more_chunks", "no") == "no":
                    break
                chunk += 1
                time.sleep(0.4)
            except Exception:
                break
        return archivos

    def link_descarga(self, quick_key: str) -> str | None:
        """
        Obtiene el link directo del archivo navegando la página HTML.
        El link real está en <a class="popsok"> dentro de la página.
        """
        pagina_url = f"https://www.mediafire.com/file/{quick_key}/file"
        try:
            resp = self.session.get(pagina_url, timeout=20, allow_redirects=True)
            resp.raise_for_status()
            soup = BeautifulSoup(resp.content, "html.parser")
            tag = soup.find("a", class_="popsok")
            if tag and tag.get("href"):
                return tag["href"]
            for a in soup.find_all("a", href=True):
                if "download.mediafire.com" in a["href"]:
                    return a["href"]
        except Exception:
            pass
        return None


# ══════════════════════════════════════════════════════════════
# BLOQUE 6 — MOTOR DE DESCARGA
# ══════════════════════════════════════════════════════════════

class MotorDescarga:

    def __init__(self, carpeta_destino: str,
                 cb_progreso=None,
                 cb_estado=None,
                 cb_log=None):
        self.carpeta_destino = carpeta_destino
        self.cb_progreso = cb_progreso or (lambda *a: None)
        self.cb_estado   = cb_estado   or (lambda *a: None)
        self.cb_log      = cb_log      or (lambda msg: None)
        self._api        = MediaFireAPI()
        self._lock       = threading.Lock()
        self._cancelado  = False
        self.exitosos    = 0
        self.fallidos    = 0

    def cancelar(self):
        self._cancelado = True

    def descargar_uno(self, archivo: dict) -> bool:
        if self._cancelado:
            return False

        nombre   = archivo.get("filename", "sin_nombre")
        qkey     = archivo.get("quickkey", "")
        size_str = archivo.get("size", "0")
        tamanio  = int(size_str) if str(size_str).isdigit() else 0
        ruta     = os.path.join(self.carpeta_destino, nombre)

        if os.path.exists(ruta):
            self.cb_estado(qkey, "existe", nombre, tamanio)
            with self._lock:
                self.exitosos += 1
            return True

        link = self._api.link_descarga(qkey)
        if not link:
            self.cb_estado(qkey, "error", f"Sin link: {nombre}", 0)
            with self._lock:
                self.fallidos += 1
            return False

        try:
            resp = self._api.session.get(link, stream=True, timeout=60)
            resp.raise_for_status()

            # Intentamos leer el tamaño real del header HTTP
            content_length = resp.headers.get("Content-Length")
            if content_length:
                tamanio = int(content_length)

            descargado = 0
            with open(ruta, "wb") as f:
                for chunk in resp.iter_content(chunk_size=CHUNK_SIZE):
                    if self._cancelado:
                        break
                    if chunk:
                        f.write(chunk)
                        descargado += len(chunk)
                        self.cb_progreso(qkey, descargado, tamanio)

            if self._cancelado:
                if os.path.exists(ruta):
                    os.remove(ruta)
                return False

            self.cb_estado(qkey, "ok", nombre, tamanio)
            with self._lock:
                self.exitosos += 1
            return True

        except Exception as e:
            if os.path.exists(ruta):
                os.remove(ruta)
            self.cb_estado(qkey, "error", f"{nombre}: {e}", 0)
            with self._lock:
                self.fallidos += 1
            return False

    def descargar_secuencial(self, archivos):
        for a in archivos:
            if self._cancelado:
                break
            self.descargar_uno(a)

    def descargar_paralelo(self, archivos, max_hilos=3):
        with concurrent.futures.ThreadPoolExecutor(max_workers=max_hilos) as pool:
            futuros = {pool.submit(self.descargar_uno, a): a for a in archivos}
            for f in concurrent.futures.as_completed(futuros):
                try:
                    f.result()
                except Exception:
                    pass


# ══════════════════════════════════════════════════════════════
# BLOQUE 7 — WIDGET: FILA DE PROGRESO INDIVIDUAL
# ══════════════════════════════════════════════════════════════
#
# Este widget representa UNA fila en el panel de descargas paralelas.
# Muestra: nombre del archivo + barra de progreso + porcentaje.
#
# Es una clase que hereda de tk.Frame — un widget personalizado.
# Así podemos crear muchos de estos y tratarlos como un solo objeto.

class FilaProgreso(tk.Frame):
    """
    Widget de una fila de progreso para una descarga individual.

    Usa tk.Canvas en lugar de ttk.Progressbar para la barra porque
    Canvas es completamente controlable en colores — no depende de
    los estilos ttk que pueden comportarse diferente según el SO.

    Un Canvas es como un lienzo de dibujo: podemos poner rectángulos,
    texto, líneas, etc. con coordenadas exactas.
    """

    BAR_W  = 160   # Ancho total de la barra en píxeles
    BAR_H  = 10    # Alto de la barra en píxeles

    def __init__(self, parent, nombre: str, tamanio: int, **kwargs):
        super().__init__(parent, bg=COLOR["surface"], **kwargs)
        self._tamanio  = tamanio
        self._pct      = 0.0

        # ── Nombre del archivo ──────────────────────────────
        nombre_corto = nombre[:38] + "…" if len(nombre) > 38 else nombre
        tk.Label(self,
            text=nombre_corto,
            font=FONT["small"],
            bg=COLOR["surface"],
            fg=COLOR["text"],
            anchor="w",
            width=40,
        ).pack(side=tk.LEFT, padx=(8, 6), pady=4)

        # ── Barra dibujada con Canvas ───────────────────────
        # El Canvas tiene fondo = color del trough (parte vacía)
        self._canvas = tk.Canvas(self,
            width=self.BAR_W,
            height=self.BAR_H,
            bg=COLOR["card"],          # Trough: fondo oscuro
            highlightthickness=1,
            highlightbackground=COLOR["border"],
        )
        self._canvas.pack(side=tk.LEFT, padx=(0, 8))

        # Rectángulo de relleno (empieza con ancho 0)
        # create_rectangle(x1, y1, x2, y2) — coordenadas de las esquinas
        self._barra_rect = self._canvas.create_rectangle(
            0, 0, 0, self.BAR_H,
            fill=COLOR["success"],
            outline="",            # Sin borde propio
        )

        # ── Label de progreso (MB descargados) ──────────────
        self._lbl_pct = tk.Label(self,
            text="esperando…",
            font=FONT["small"],
            bg=COLOR["surface"],
            fg=COLOR["text_dim"],
            width=18,
            anchor="w",
        )
        self._lbl_pct.pack(side=tk.LEFT, padx=(0, 4))

        # ── Indicador de estado ─────────────────────────────
        self._lbl_est = tk.Label(self,
            text="↓",
            font=FONT["small"],
            bg=COLOR["surface"],
            fg=COLOR["warning"],
        )
        self._lbl_est.pack(side=tk.LEFT, padx=(0, 6))

    def _dibujar_barra(self, pct: float):
        """Redibuja el rectángulo de relleno según el porcentaje."""
        ancho_relleno = int(self.BAR_W * pct / 100)
        # coords() actualiza las coordenadas del rectángulo existente
        self._canvas.coords(self._barra_rect, 0, 0, ancho_relleno, self.BAR_H)

    def actualizar(self, descargado: int, total: int):
        """Llamado frecuentemente desde el hilo de descarga."""
        if total > 0:
            pct = min(100.0, (descargado / total) * 100)
            self._pct = pct
            self._dibujar_barra(pct)
            self._lbl_pct.config(
                text=f"{formatear_bytes(descargado)} / {formatear_bytes(total)}"
            )
            self._lbl_est.config(text=f"{pct:.0f}%", fg=COLOR["warning"])

    def marcar_ok(self):
        self._dibujar_barra(100)
        self._canvas.itemconfig(self._barra_rect, fill=COLOR["success"])
        self._lbl_est.config(text="✓", fg=COLOR["success"])
        self._lbl_pct.config(fg=COLOR["success"])

    def marcar_error(self):
        self._canvas.itemconfig(self._barra_rect, fill=COLOR["error"])
        self._lbl_est.config(text="✗", fg=COLOR["error"])
        self._lbl_pct.config(fg=COLOR["error"])

    def marcar_existe(self):
        self._dibujar_barra(100)
        self._canvas.itemconfig(self._barra_rect, fill=COLOR["warning"])
        self._lbl_est.config(text="=", fg=COLOR["warning"])
        self._lbl_pct.config(text="ya existía", fg=COLOR["warning"])


# ══════════════════════════════════════════════════════════════
# BLOQUE 8 — VENTANA DE HISTORIAL
# ══════════════════════════════════════════════════════════════
#
# Ventana secundaria (Toplevel) que muestra el historial.
# tk.Toplevel es una ventana adicional independiente de la principal.

class VentanaHistorial(tk.Toplevel):
    """Ventana secundaria que muestra el historial de carpetas y descargas."""

    def __init__(self, parent, historial: Historial, cb_cargar_url=None):
        super().__init__(parent)
        self.title("Historial")
        self.geometry("780x540")
        self.configure(bg=COLOR["bg"])
        self.resizable(True, True)

        # cb_cargar_url: función de la ventana principal para cargar una URL
        self._historial    = historial
        self._cb_cargar    = cb_cargar_url

        # Centrar sobre la ventana padre
        self.transient(parent)    # Siempre encima del padre
        self.grab_set()           # Bloquea interacción con la ventana padre

        self._construir()

    def _construir(self):
        # Header
        hdr = tk.Frame(self, bg=COLOR["card"], pady=8)
        hdr.pack(fill=tk.X)
        tk.Frame(hdr, bg=COLOR["accent"], height=3).pack(fill=tk.X)
        tk.Label(hdr,
            text="  HISTORIAL",
            font=FONT["heading"],
            bg=COLOR["card"],
            fg=COLOR["accent"],
        ).pack(side=tk.LEFT, padx=12, pady=6)

        # Notebook (pestañas)
        # ttk.Notebook es el widget de pestañas de tkinter
        self._nb = ttk.Notebook(self)
        self._nb.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)

        self._tab_carpetas()
        self._tab_descargas()

    def _tab_carpetas(self):
        """Pestaña con el historial de carpetas visitadas."""
        frame = tk.Frame(self._nb, bg=COLOR["bg"])
        self._nb.add(frame, text="  Carpetas visitadas  ")

        # Botones
        btn_row = tk.Frame(frame, bg=COLOR["bg"])
        btn_row.pack(fill=tk.X, padx=8, pady=(8,4))

        ttk.Button(btn_row,
            text="Limpiar historial",
            style="Secondary.TButton",
            command=self._limpiar_carpetas,
        ).pack(side=tk.RIGHT)

        # Treeview de carpetas
        cols = ("nombre", "archivos", "fecha")
        tree = ttk.Treeview(frame,
            columns=cols,
            show="headings",
            style="Files.Treeview",
            selectmode="browse",
        )
        tree.heading("nombre",   text="Nombre carpeta")
        tree.heading("archivos", text="Archivos")
        tree.heading("fecha",    text="Última visita")
        tree.column("nombre",   width=340, anchor="w")
        tree.column("archivos", width=80,  anchor="center")
        tree.column("fecha",    width=130, anchor="center")

        sb = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=sb.set)
        sb.pack(side=tk.RIGHT, fill=tk.Y, padx=(0,8))
        tree.pack(fill=tk.BOTH, expand=True, padx=(8,0), pady=(0,8))

        # Poblar
        for c in self._historial.get_carpetas():
            tree.insert("", "end", values=(
                c.get("nombre", "—"),
                c.get("archivos", "?"),
                c.get("fecha", "—"),
            ), tags=("fila",))
            # Guardamos la URL como dato oculto usando el iid
        # Guardamos referencia a la lista de URLs en el mismo orden
        self._urls_carpetas = [c.get("url","") for c in self._historial.get_carpetas()]
        self._tree_carpetas = tree

        # Doble clic carga la URL en la app principal
        tree.bind("<Double-1>", self._on_doble_clic_carpeta)

        # Label de ayuda
        tk.Label(frame,
            text="Doble clic para cargar la URL en la aplicación",
            font=FONT["small"],
            bg=COLOR["bg"],
            fg=COLOR["text_dim"],
        ).pack(pady=(0,4))

    def _tab_descargas(self):
        """Pestaña con el historial de archivos descargados."""
        frame = tk.Frame(self._nb, bg=COLOR["bg"])
        self._nb.add(frame, text="  Archivos descargados  ")

        btn_row = tk.Frame(frame, bg=COLOR["bg"])
        btn_row.pack(fill=tk.X, padx=8, pady=(8,4))

        # Label con total
        descargas = self._historial.get_descargas()
        tk.Label(btn_row,
            text=f"{len(descargas)} archivos en el historial",
            font=FONT["small"],
            bg=COLOR["bg"],
            fg=COLOR["text_dim"],
        ).pack(side=tk.LEFT)

        ttk.Button(btn_row,
            text="Limpiar historial",
            style="Secondary.TButton",
            command=self._limpiar_descargas,
        ).pack(side=tk.RIGHT)

        cols = ("nombre", "tamanio", "fecha")
        tree = ttk.Treeview(frame,
            columns=cols,
            show="headings",
            style="Files.Treeview",
            selectmode="browse",
        )
        tree.heading("nombre",  text="Archivo")
        tree.heading("tamanio", text="Tamaño")
        tree.heading("fecha",   text="Fecha")
        tree.column("nombre",  width=380, anchor="w")
        tree.column("tamanio", width=90,  anchor="e")
        tree.column("fecha",   width=130, anchor="center")

        sb = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=sb.set)
        sb.pack(side=tk.RIGHT, fill=tk.Y, padx=(0,8))
        tree.pack(fill=tk.BOTH, expand=True, padx=(8,0), pady=(0,8))

        for d in descargas:
            tree.insert("", "end", values=(
                d.get("nombre", "—"),
                d.get("tamanio", "—"),
                d.get("fecha", "—"),
            ))

    def _on_doble_clic_carpeta(self, event):
        """Carga la URL seleccionada en la ventana principal y cierra el historial."""
        sel = self._tree_carpetas.selection()
        if not sel:
            return
        idx = self._tree_carpetas.index(sel[0])
        if idx < len(self._urls_carpetas) and self._cb_cargar:
            self._cb_cargar(self._urls_carpetas[idx])
            self.destroy()

    def _limpiar_carpetas(self):
        if messagebox.askyesno("Confirmar", "¿Borrar historial de carpetas?", parent=self):
            self._historial.limpiar_carpetas()
            self._tree_carpetas.delete(*self._tree_carpetas.get_children())

    def _limpiar_descargas(self):
        if messagebox.askyesno("Confirmar", "¿Borrar historial de descargas?", parent=self):
            self._historial.limpiar_descargas()
            messagebox.showinfo("Listo", "Historial de descargas borrado.", parent=self)
            self.destroy()


# ══════════════════════════════════════════════════════════════
# BLOQUE 9 — VENTANA PRINCIPAL
# ══════════════════════════════════════════════════════════════

class App(tk.Tk):

    def __init__(self):
        super().__init__()
        self.title("MediaFire Folder Downloader")
        self.geometry("980x800")
        self.minsize(820, 640)
        self.configure(bg=COLOR["bg"])
        self._centrar_ventana(980, 800)

        # Estado interno
        self._archivos: list[dict] = []
        self._motor: MotorDescarga | None = None
        self._descargando = False
        self._url_actual  = ""

        # Checkboxes: mapeamos quickkey → BooleanVar
        # BooleanVar es una variable observable de tkinter que vale True/False
        self._checks: dict[str, tk.BooleanVar] = {}

        # Filas de progreso individual (para descarga paralela)
        # mapeamos quickkey → FilaProgreso
        self._filas_progreso: dict[str, FilaProgreso] = {}

        # Historial persistente
        self._historial = Historial()

        # Variables tkinter
        self.var_url      = tk.StringVar()
        self.var_destino  = tk.StringVar(value=os.path.expanduser("~/Downloads"))
        self.var_modo     = tk.StringVar(value="secuencial")
        self.var_hilos    = tk.IntVar(value=3)
        self.var_estado   = tk.StringVar(value="Esperando URL...")
        self.var_progreso = tk.DoubleVar(value=0.0)
        self.var_total    = tk.StringVar(value="0 seleccionados")

        self._aplicar_estilos()
        self._construir_ui()
        self.protocol("WM_DELETE_WINDOW", self._on_cerrar)

    # ── Helpers ──────────────────────────────────────────────

    def _centrar_ventana(self, w, h):
        x = (self.winfo_screenwidth()  - w) // 2
        y = (self.winfo_screenheight() - h) // 2
        self.geometry(f"{w}x{h}+{x}+{y}")

    def _aplicar_estilos(self):
        s = ttk.Style(self)
        s.theme_use("clam")
        s.configure(".",
            background=COLOR["bg"],
            foreground=COLOR["text"],
            font=FONT["body"],
        )
        s.configure("Files.Treeview",
            background=COLOR["surface"],
            foreground=COLOR["text"],
            fieldbackground=COLOR["surface"],
            rowheight=28,
            borderwidth=0,
            font=FONT["body"],
        )
        s.configure("Files.Treeview.Heading",
            background=COLOR["card"],
            foreground=COLOR["accent"],
            font=FONT["heading"],
            borderwidth=0,
            relief="flat",
        )
        s.map("Files.Treeview",
            background=[("selected", COLOR["card"])],
            foreground=[("selected", COLOR["success"])],
        )
        s.configure("Accent.Horizontal.TProgressbar",
            troughcolor=COLOR["surface"],
            background=COLOR["accent"],
            borderwidth=0,
            lightcolor=COLOR["accent"],
            darkcolor=COLOR["accent"],
        )
        s.configure("Accent.TButton",
            background=COLOR["accent"],
            foreground=COLOR["text"],
            font=FONT["heading"],
            borderwidth=0,
            padding=(12, 8),
            relief="flat",
        )
        s.map("Accent.TButton",
            background=[("active", COLOR["accent2"]), ("disabled", COLOR["border"])],
        )
        s.configure("Secondary.TButton",
            background=COLOR["card"],
            foreground=COLOR["text"],
            font=FONT["body"],
            borderwidth=0,
            padding=(10, 6),
            relief="flat",
        )
        s.map("Secondary.TButton",
            background=[("active", COLOR["accent2"]), ("disabled", COLOR["border"])],
        )
        s.configure("Dark.TEntry",
            fieldbackground=COLOR["surface"],
            foreground=COLOR["text"],
            borderwidth=1,
            relief="flat",
        )
        s.configure("Dark.TRadiobutton",
            background=COLOR["surface"],
            foreground=COLOR["text"],
            font=FONT["body"],
        )
        s.map("Dark.TRadiobutton",
            background=[("active", COLOR["surface"])],
        )
        s.configure("Dark.Vertical.TScrollbar",
            background=COLOR["card"],
            troughcolor=COLOR["surface"],
            borderwidth=0,
            arrowsize=12,
        )
        # Estilo para las barras de progreso individuales del panel paralelo
        # Usamos un trough más oscuro para que contraste con el relleno verde
        s.configure("Item.Horizontal.TProgressbar",
            troughcolor=COLOR["card"],
            background=COLOR["success"],
            borderwidth=0,
            lightcolor=COLOR["success"],
            darkcolor=COLOR["success"],
            thickness=10,
        )
        s.configure("TNotebook",
            background=COLOR["bg"],
            borderwidth=0,
        )
        s.configure("TNotebook.Tab",
            background=COLOR["surface"],
            foreground=COLOR["text_dim"],
            font=FONT["body"],
            padding=(10, 4),
        )
        s.map("TNotebook.Tab",
            background=[("selected", COLOR["card"])],
            foreground=[("selected", COLOR["accent"])],
        )

    # ── Construcción de la UI ─────────────────────────────────

    def _construir_ui(self):
        self._header()
        self._panel_url()

        # Marco principal con dos columnas: archivos (izq) + progreso paralelo (der)
        self._main_frame = tk.Frame(self, bg=COLOR["bg"])
        self._main_frame.pack(fill=tk.BOTH, expand=True, padx=0)

        self._panel_archivos()       # columna izquierda / principal
        self._panel_progreso_par()   # columna derecha (oculta hasta descarga paralela)
        self._panel_opciones()
        self._panel_barra()
        self._panel_log()

    def _header(self):
        frame = tk.Frame(self, bg=COLOR["card"])
        frame.pack(fill=tk.X)
        tk.Frame(frame, bg=COLOR["accent"], height=3).pack(fill=tk.X)
        inner = tk.Frame(frame, bg=COLOR["card"], padx=16, pady=10)
        inner.pack(fill=tk.X)
        tk.Label(inner,
            text="MEDIAFIRE FOLDER DOWNLOADER",
            font=FONT["title"],
            bg=COLOR["card"],
            fg=COLOR["accent"],
        ).pack(side=tk.LEFT)

        # Botón historial en el header
        ttk.Button(inner,
            text="Historial",
            style="Secondary.TButton",
            command=self._abrir_historial,
        ).pack(side=tk.RIGHT, padx=(0,8))

        tk.Label(inner,
            text="v2.0",
            font=FONT["small"],
            bg=COLOR["card"],
            fg=COLOR["text_dim"],
        ).pack(side=tk.RIGHT, padx=(0,16))

    def _panel_url(self):
        frame = tk.Frame(self, bg=COLOR["bg"], padx=14, pady=10)
        frame.pack(fill=tk.X)
        tk.Label(frame,
            text="URL de la carpeta MediaFire",
            font=FONT["heading"],
            bg=COLOR["bg"],
            fg=COLOR["text_dim"],
        ).pack(anchor="w", pady=(0,4))

        row = tk.Frame(frame, bg=COLOR["bg"])
        row.pack(fill=tk.X)
        self._entry_url = ttk.Entry(row,
            textvariable=self.var_url,
            style="Dark.TEntry",
            font=FONT["body"],
        )
        self._entry_url.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0,8))
        self._entry_url.bind("<Return>", lambda e: self._on_buscar())
        self._btn_buscar = ttk.Button(row,
            text="Buscar archivos",
            style="Accent.TButton",
            command=self._on_buscar,
        )
        self._btn_buscar.pack(side=tk.LEFT)

    def _panel_archivos(self):
        """
        Tabla de archivos con CHECKBOXES.

        tkinter no tiene un widget Treeview con checkboxes nativo.
        La solución es usar una columna especial con texto "☑" / "☐"
        y manejar los clics manualmente con bind("<Button-1>").

        Cada fila tiene asociada una BooleanVar en self._checks[quickkey].
        """
        # Este frame ocupa el espacio principal (expand=True)
        self._frame_archivos = tk.Frame(self._main_frame, bg=COLOR["bg"], padx=14)
        self._frame_archivos.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # ── Encabezado de sección ──
        hdr = tk.Frame(self._frame_archivos, bg=COLOR["bg"])
        hdr.pack(fill=tk.X, pady=(0,4))
        tk.Label(hdr,
            text="Archivos encontrados",
            font=FONT["heading"],
            bg=COLOR["bg"],
            fg=COLOR["text_dim"],
        ).pack(side=tk.LEFT)
        tk.Label(hdr,
            textvariable=self.var_total,
            font=FONT["small"],
            bg=COLOR["bg"],
            fg=COLOR["accent"],
        ).pack(side=tk.RIGHT)

        # ── Botones de selección rápida ──
        btn_row = tk.Frame(self._frame_archivos, bg=COLOR["bg"])
        btn_row.pack(fill=tk.X, pady=(0,6))
        for texto, cmd in [
            ("Marcar todo",        self._check_todo),
            ("Desmarcar todo",     self._check_ninguno),
            ("Invertir",           self._check_invertir),
        ]:
            ttk.Button(btn_row, text=texto,
                style="Secondary.TButton", command=cmd,
            ).pack(side=tk.LEFT, padx=(0,6))

        # ── Treeview con columna de checkbox ──
        tree_wrap = tk.Frame(self._frame_archivos, bg=COLOR["border"], bd=1)
        tree_wrap.pack(fill=tk.BOTH, expand=True)

        # La columna "#0" (árbol) la usamos para el checkbox visual
        # Las columnas "nombre", "tamanio", "tipo", "estado" son las normales
        self._tree = ttk.Treeview(tree_wrap,
            columns=("nombre", "tamanio", "tipo", "estado"),
            show="tree headings",
            selectmode="none",       # ← desactivamos la selección azul nativa
            style="Files.Treeview",
        )
        self._tree.heading("#0",      text=" ✓",     anchor="center")
        self._tree.heading("nombre",  text="Archivo", anchor="w")
        self._tree.heading("tamanio", text="Tamaño",  anchor="e")
        self._tree.heading("tipo",    text="Tipo",    anchor="center")
        self._tree.heading("estado",  text="Estado",  anchor="center")

        self._tree.column("#0",      width=36,  minwidth=36,  anchor="center", stretch=False)
        self._tree.column("nombre",  width=360, minwidth=140, anchor="w")
        self._tree.column("tamanio", width=90,  minwidth=70,  anchor="e")
        self._tree.column("tipo",    width=80,  minwidth=60,  anchor="center")
        self._tree.column("estado",  width=110, minwidth=80,  anchor="center")

        sb = ttk.Scrollbar(tree_wrap, orient="vertical", command=self._tree.yview,
                           style="Dark.Vertical.TScrollbar")
        self._tree.configure(yscrollcommand=sb.set)
        sb.pack(side=tk.RIGHT, fill=tk.Y)
        self._tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # Clic en cualquier parte de la fila → toggle checkbox
        self._tree.bind("<Button-1>", self._on_clic_fila)

        # Tags de color
        self._tree.tag_configure("par",    background=COLOR["surface"])
        self._tree.tag_configure("impar",  background=COLOR["bg"])
        self._tree.tag_configure("ok",     foreground=COLOR["success"])
        self._tree.tag_configure("error",  foreground=COLOR["error"])
        self._tree.tag_configure("existe", foreground=COLOR["warning"])

    def _panel_progreso_par(self):
        """
        Panel lateral para progreso por archivo (descarga paralela).
        Empieza oculto. Se muestra cuando comienza una descarga paralela.

        Este panel contiene:
          - Un header con botón para plegar/desplegar
          - Un Frame scrollable con una FilaProgreso por archivo activo
        """
        # Frame contenedor (oculto inicialmente)
        self._frame_par = tk.Frame(self._main_frame, bg=COLOR["surface"], width=320)
        # NO hacemos pack todavía — lo mostraremos cuando sea necesario

        hdr = tk.Frame(self._frame_par, bg=COLOR["card"], pady=6)
        hdr.pack(fill=tk.X)
        tk.Frame(hdr, bg=COLOR["accent2"], height=2).pack(fill=tk.X)

        hdr_inner = tk.Frame(hdr, bg=COLOR["card"], padx=10)
        hdr_inner.pack(fill=tk.X, pady=4)

        tk.Label(hdr_inner,
            text="Descargas activas",
            font=FONT["heading"],
            bg=COLOR["card"],
            fg=COLOR["text"],
        ).pack(side=tk.LEFT)

        # Botón plegar/desplegar
        self._var_plegado = tk.BooleanVar(value=False)
        self._btn_plegar = tk.Button(hdr_inner,
            text="▲",
            font=FONT["small"],
            bg=COLOR["card"],
            fg=COLOR["text_dim"],
            bd=0,
            cursor="hand2",
            command=self._toggle_panel_par,
        )
        self._btn_plegar.pack(side=tk.RIGHT)

        # Canvas + Scrollbar para las filas de progreso
        # Usamos Canvas porque Frame no tiene scrollbar nativo
        self._canvas_par = tk.Canvas(self._frame_par,
            bg=COLOR["surface"],
            highlightthickness=0,
        )
        self._sb_par = ttk.Scrollbar(self._frame_par,
            orient="vertical",
            command=self._canvas_par.yview,
            style="Dark.Vertical.TScrollbar",
        )
        self._canvas_par.configure(yscrollcommand=self._sb_par.set)

        # Frame interior del canvas (donde van las FilaProgreso)
        self._frame_filas = tk.Frame(self._canvas_par, bg=COLOR["surface"])
        self._canvas_par.create_window((0, 0), window=self._frame_filas, anchor="nw")

        # Actualizar el scrollregion cuando cambien los contenidos
        self._frame_filas.bind("<Configure>",
            lambda e: self._canvas_par.configure(
                scrollregion=self._canvas_par.bbox("all")
            )
        )

        self._sb_par.pack(side=tk.RIGHT, fill=tk.Y)
        self._canvas_par.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

    def _toggle_panel_par(self):
        """Pliega o despliega el area de filas de progreso."""
        plegado = self._var_plegado.get()
        if plegado:
            # Desplegar
            self._canvas_par.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
            self._sb_par.pack(side=tk.RIGHT, fill=tk.Y)
            self._btn_plegar.config(text="▲")
            self._var_plegado.set(False)
        else:
            # Plegar
            self._canvas_par.pack_forget()
            self._sb_par.pack_forget()
            self._btn_plegar.config(text="▼")
            self._var_plegado.set(True)

    def _mostrar_panel_par(self, mostrar: bool):
        """Muestra u oculta el panel lateral de progreso paralelo."""
        if mostrar:
            self._frame_par.pack(side=tk.RIGHT, fill=tk.Y, padx=(0,14), pady=(0,0))
        else:
            self._frame_par.pack_forget()

    def _panel_opciones(self):
        frame = tk.Frame(self, bg=COLOR["surface"], padx=14, pady=10)
        frame.pack(fill=tk.X)

        # Destino
        row1 = tk.Frame(frame, bg=COLOR["surface"])
        row1.pack(fill=tk.X, pady=(0,8))
        tk.Label(row1, text="Guardar en:",
            font=FONT["body"], bg=COLOR["surface"], fg=COLOR["text_dim"],
            width=13, anchor="w").pack(side=tk.LEFT)
        ttk.Entry(row1, textvariable=self.var_destino,
            style="Dark.TEntry", font=FONT["body"],
        ).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0,8))
        ttk.Button(row1, text="Examinar…",
            style="Secondary.TButton", command=self._on_examinar,
        ).pack(side=tk.LEFT)

        # Modo
        row2 = tk.Frame(frame, bg=COLOR["surface"])
        row2.pack(fill=tk.X, pady=(0,8))
        tk.Label(row2, text="Modo:",
            font=FONT["body"], bg=COLOR["surface"], fg=COLOR["text_dim"],
            width=13, anchor="w").pack(side=tk.LEFT)
        for txt, val in [("Secuencial (1x1)", "secuencial"), ("Paralelo (simultáneo)", "paralelo")]:
            ttk.Radiobutton(row2, text=txt,
                variable=self.var_modo, value=val,
                style="Dark.TRadiobutton",
                command=self._on_modo_cambio,
            ).pack(side=tk.LEFT, padx=(0,20))

        # Hilos
        row3 = tk.Frame(frame, bg=COLOR["surface"])
        row3.pack(fill=tk.X, pady=(0,8))
        tk.Label(row3, text="Hilos:",
            font=FONT["body"], bg=COLOR["surface"], fg=COLOR["text_dim"],
            width=13, anchor="w").pack(side=tk.LEFT)
        self._spin = tk.Spinbox(row3, from_=1, to=8,
            textvariable=self.var_hilos, width=4,
            bg=COLOR["surface"], fg=COLOR["text"],
            buttonbackground=COLOR["card"], font=FONT["body"], relief="flat",
        )
        self._spin.pack(side=tk.LEFT)
        tk.Label(row3,
            text="(recomendado: 3)",
            font=FONT["small"], bg=COLOR["surface"], fg=COLOR["text_dim"],
        ).pack(side=tk.LEFT, padx=8)
        self._on_modo_cambio()

        # Botones de acción
        row4 = tk.Frame(frame, bg=COLOR["surface"])
        row4.pack(fill=tk.X)
        self._btn_dl = ttk.Button(row4,
            text="Descargar seleccionados",
            style="Accent.TButton",
            command=self._on_descargar,
            state="disabled",
        )
        self._btn_dl.pack(side=tk.LEFT, padx=(0,8))
        self._btn_cancel = ttk.Button(row4,
            text="Cancelar",
            style="Secondary.TButton",
            command=self._on_cancelar,
            state="disabled",
        )
        self._btn_cancel.pack(side=tk.LEFT)

    def _panel_barra(self):
        frame = tk.Frame(self, bg=COLOR["bg"], padx=14, pady=6)
        frame.pack(fill=tk.X)
        ttk.Progressbar(frame,
            variable=self.var_progreso,
            style="Accent.Horizontal.TProgressbar",
            mode="determinate", maximum=100,
        ).pack(fill=tk.X, pady=(0,3))
        tk.Label(frame, textvariable=self.var_estado,
            font=FONT["small"], bg=COLOR["bg"], fg=COLOR["text_dim"],
        ).pack(anchor="w")

    def _panel_log(self):
        frame = tk.Frame(self, bg=COLOR["bg"], padx=14)
        frame.pack(fill=tk.X, pady=(0,12))
        tk.Label(frame, text="Registro de actividad",
            font=FONT["small"], bg=COLOR["bg"], fg=COLOR["text_dim"],
        ).pack(anchor="w", pady=(0,3))
        wrap = tk.Frame(frame, bg=COLOR["border"], bd=1)
        wrap.pack(fill=tk.X)
        self._log = tk.Text(wrap, height=5,
            bg=COLOR["surface"], fg=COLOR["text_dim"],
            font=FONT["mono"], state="disabled",
            wrap=tk.WORD, relief="flat", padx=8, pady=6,
        )
        self._log.pack(fill=tk.X)
        self._log.tag_configure("ok",      foreground=COLOR["success"])
        self._log.tag_configure("error",   foreground=COLOR["error"])
        self._log.tag_configure("warning", foreground=COLOR["warning"])
        self._log.tag_configure("info",    foreground=COLOR["text_dim"])

    # ── Checkboxes ────────────────────────────────────────────

    def _on_clic_fila(self, event):
        """
        Maneja el clic en cualquier parte de una fila del Treeview.
        Identifica en qué fila hizo clic y togglea su checkbox.
        """
        # identify_row devuelve el iid de la fila bajo las coordenadas del clic
        iid = self._tree.identify_row(event.y)
        if not iid:
            return
        if iid in self._checks:
            # Toggle: invertir el valor actual
            self._checks[iid].set(not self._checks[iid].get())
            self._actualizar_icono_check(iid)
            self._actualizar_contador()

    def _actualizar_icono_check(self, iid: str):
        """Actualiza el símbolo ☑/☐ en la columna #0 de la fila."""
        marcado = self._checks[iid].get()
        # item(iid, text=...) modifica el texto de la columna árbol (#0)
        self._tree.item(iid, text=" ☑" if marcado else " ☐")

    def _check_todo(self):
        for iid, var in self._checks.items():
            var.set(True)
            self._actualizar_icono_check(iid)
        self._actualizar_contador()

    def _check_ninguno(self):
        for iid, var in self._checks.items():
            var.set(False)
            self._actualizar_icono_check(iid)
        self._actualizar_contador()

    def _check_invertir(self):
        for iid, var in self._checks.items():
            var.set(not var.get())
            self._actualizar_icono_check(iid)
        self._actualizar_contador()

    def _actualizar_contador(self):
        n = sum(1 for v in self._checks.values() if v.get())
        self.var_total.set(f"{n} seleccionado{'s' if n != 1 else ''}")

    def _archivos_seleccionados(self) -> list[dict]:
        """Devuelve solo los archivos cuyo checkbox está marcado."""
        return [a for a in self._archivos
                if self._checks.get(a.get("quickkey", ""), tk.BooleanVar()).get()]

    # ── Lógica de búsqueda ────────────────────────────────────

    def _on_buscar(self):
        url = self.var_url.get().strip()
        if not url:
            messagebox.showwarning("URL vacía", "Ingresá una URL de carpeta de MediaFire.")
            return
        fk = extraer_folder_key(url)
        if not fk:
            messagebox.showerror("URL inválida",
                "No se pudo extraer la clave.\n"
                "Ejemplo: https://www.mediafire.com/folder/CLAVE/nombre")
            return
        self._url_actual = url
        self._btn_buscar.configure(state="disabled")
        self._limpiar_tabla()
        self.var_estado.set("Consultando MediaFire...")
        self._log_append(f"Buscando archivos: {fk}", "info")
        threading.Thread(target=self._buscar_hilo, args=(fk,), daemon=True).start()

    def _buscar_hilo(self, fk: str):
        api = MediaFireAPI()
        info = api.info_carpeta(fk)
        nombre = info.get("name", "Carpeta") if info else "Carpeta"
        archivos = api.listar_archivos(fk)
        self.after(0, lambda: self._on_busqueda_ok(archivos, nombre))

    def _on_busqueda_ok(self, archivos, nombre):
        self._btn_buscar.configure(state="normal")
        self._archivos = archivos
        if not archivos:
            self.var_estado.set("No se encontraron archivos.")
            self._log_append("Sin archivos. ¿La carpeta es pública?", "error")
            return
        self._poblar_tabla(archivos)
        self._check_todo()
        self.var_estado.set(f"{nombre}  —  {len(archivos)} archivos")
        self._log_append(f"Encontrados {len(archivos)} archivos en '{nombre}'", "ok")
        self._btn_dl.configure(state="normal")

        # Registrar en historial
        self._historial.registrar_carpeta(self._url_actual, nombre, len(archivos))

    def _poblar_tabla(self, archivos):
        self._limpiar_tabla()
        for i, a in enumerate(archivos):
            qkey  = a.get("quickkey", str(i))
            nombre = a.get("filename", "—")
            tam   = formatear_bytes(a.get("size"))
            tipo  = a.get("filetype", "—").upper()
            tag   = "par" if i % 2 == 0 else "impar"

            # Creamos una BooleanVar para este archivo
            var = tk.BooleanVar(value=False)
            self._checks[qkey] = var

            self._tree.insert("", "end",
                iid=qkey,
                text=" ☐",       # checkbox inicial desmarcado
                values=(nombre, tam, tipo, "Pendiente"),
                tags=(tag,),
            )

    def _limpiar_tabla(self):
        for item in self._tree.get_children():
            self._tree.delete(item)
        self._checks.clear()
        self.var_total.set("0 seleccionados")
        self._btn_dl.configure(state="disabled")

    # ── Descarga ──────────────────────────────────────────────

    def _on_examinar(self):
        d = filedialog.askdirectory(title="Carpeta destino", initialdir=self.var_destino.get())
        if d:
            self.var_destino.set(d)

    def _on_modo_cambio(self):
        estado = "normal" if self.var_modo.get() == "paralelo" else "disabled"
        self._spin.configure(state=estado)

    def _on_descargar(self):
        if self._descargando:
            return
        sel = self._archivos_seleccionados()
        if not sel:
            messagebox.showinfo("Sin selección", "Marcá al menos un archivo.")
            return
        destino = self.var_destino.get().strip()
        if not destino:
            messagebox.showerror("Sin destino", "Especificá la carpeta de destino.")
            return
        try:
            os.makedirs(destino, exist_ok=True)
        except OSError as e:
            messagebox.showerror("Error", f"No se pudo crear la carpeta:\n{e}")
            return

        modo  = self.var_modo.get()
        hilos = self.var_hilos.get()

        if not messagebox.askyesno("Confirmar",
            f"Descargar {len(sel)} archivo(s)?\n\n"
            f"Destino: {destino}\n"
            f"Modo: {'Paralelo (' + str(hilos) + ' hilos)' if modo == 'paralelo' else 'Secuencial'}"):
            return

        self._descargando = True
        self._btn_dl.configure(state="disabled")
        self._btn_cancel.configure(state="normal")
        self._btn_buscar.configure(state="disabled")
        self.var_progreso.set(0)

        # Si es paralelo, preparamos el panel lateral
        if modo == "paralelo":
            self._preparar_panel_par(sel)
            self._mostrar_panel_par(True)
        else:
            self._mostrar_panel_par(False)

        self._total_dl   = len(sel)
        self._completados = 0

        self._motor = MotorDescarga(
            carpeta_destino=destino,
            cb_progreso=self._cb_progreso,
            cb_estado=self._cb_estado,
        )

        threading.Thread(
            target=self._descargar_hilo,
            args=(sel, modo, hilos),
            daemon=True,
        ).start()

    def _preparar_panel_par(self, archivos: list[dict]):
        """Crea una FilaProgreso por cada archivo en el panel lateral."""
        # Limpiamos filas anteriores
        for w in self._frame_filas.winfo_children():
            w.destroy()
        self._filas_progreso.clear()

        for a in archivos:
            qkey   = a.get("quickkey", "")
            nombre = a.get("filename", "—")
            tam    = int(a.get("size","0")) if str(a.get("size","0")).isdigit() else 0

            fila = FilaProgreso(self._frame_filas, nombre, tam)
            fila.pack(fill=tk.X, pady=1)
            self._filas_progreso[qkey] = fila

        # Separator final para estética
        tk.Frame(self._frame_filas, bg=COLOR["surface"], height=8).pack()

    def _descargar_hilo(self, archivos, modo, hilos):
        if modo == "paralelo":
            self._motor.descargar_paralelo(archivos, max_hilos=hilos)
        else:
            self._motor.descargar_secuencial(archivos)
        self.after(0, self._on_descarga_completa)

    def _cb_progreso(self, qkey, descargado, total):
        """Callback de progreso — actualiza barra global y fila individual."""
        def _upd():
            # Barra global
            if total > 0:
                pct_archivo = descargado / total
                pct_global = ((self._completados + pct_archivo) / self._total_dl) * 100
                self.var_progreso.set(pct_global)
                self.var_estado.set(
                    f"Descargando...  {formatear_bytes(descargado)} / {formatear_bytes(total)}"
                    f"  —  {self._completados}/{self._total_dl} completados"
                )
            # Fila individual (si existe en el panel paralelo)
            if qkey in self._filas_progreso:
                self._filas_progreso[qkey].actualizar(descargado, total)
        self.after(0, _upd)

    def _cb_estado(self, qkey, estado, nombre, tamanio):
        """Callback de estado final de un archivo."""
        def _upd():
            self._completados += 1
            pct = (self._completados / self._total_dl) * 100
            self.var_progreso.set(pct)

            # Actualizar la columna Estado en la tabla principal
            self._set_estado_fila(qkey, {
                "ok":     ("Descargado", "ok"),
                "existe": ("Ya existía", "existe"),
                "error":  ("Error",      "error"),
            }.get(estado, ("?", "info")))

            # Actualizar fila de progreso lateral
            if qkey in self._filas_progreso:
                if estado == "ok":
                    self._filas_progreso[qkey].marcar_ok()
                elif estado == "existe":
                    self._filas_progreso[qkey].marcar_existe()
                else:
                    self._filas_progreso[qkey].marcar_error()

            # Log
            tags = {"ok": "ok", "existe": "warning", "error": "error"}
            prefijos = {"ok": "✓", "existe": "=", "error": "✗"}
            self._log_append(f"{prefijos.get(estado,'?')} {nombre}", tags.get(estado, "info"))

            # Registrar en historial si fue exitoso
            if estado == "ok":
                self._historial.registrar_descarga(nombre, tamanio, self._url_actual)

        self.after(0, _upd)

    def _on_descarga_completa(self):
        self._descargando = False
        self._btn_dl.configure(state="normal")
        self._btn_cancel.configure(state="disabled")
        self._btn_buscar.configure(state="normal")
        self.var_progreso.set(100)
        ex = self._motor.exitosos
        fa = self._motor.fallidos
        self.var_estado.set(f"Completado — {ex} exitosos · {fa} errores")
        self._log_append(f"─── Fin: {ex} OK · {fa} errores ───",
                         "ok" if fa == 0 else "warning")
        if fa == 0:
            messagebox.showinfo("Listo", f"Se descargaron {ex} archivo(s).")
        else:
            messagebox.showwarning("Con errores",
                f"Exitosos: {ex}\nFallidos: {fa}\nRevisá el log.")

    def _set_estado_fila(self, qkey, estado_tag: tuple):
        texto, tag = estado_tag
        try:
            vals = list(self._tree.item(qkey, "values"))
            if len(vals) >= 4:
                vals[3] = texto
                self._tree.item(qkey, values=tuple(vals), tags=(tag,))
        except tk.TclError:
            pass

    def _on_cancelar(self):
        if self._motor:
            self._motor.cancelar()
        self._log_append("Descarga cancelada por el usuario.", "warning")
        self.var_estado.set("Cancelado.")
        self._btn_cancel.configure(state="disabled")

    # ── Historial ─────────────────────────────────────────────

    def _abrir_historial(self):
        """Abre la ventana de historial."""
        VentanaHistorial(self, self._historial, cb_cargar_url=self._cargar_url_desde_historial)

    def _cargar_url_desde_historial(self, url: str):
        """Carga una URL del historial en el campo y lanza la búsqueda."""
        self.var_url.set(url)
        self._on_buscar()

    # ── Utilidades GUI ────────────────────────────────────────

    def _log_append(self, msg: str, tag: str = "info"):
        ts = time.strftime("%H:%M:%S")
        self._log.configure(state="normal")
        self._log.insert("end", f"[{ts}] {msg}\n", tag)
        self._log.see("end")
        self._log.configure(state="disabled")

    def _on_cerrar(self):
        if self._descargando:
            if not messagebox.askyesno("Descarga en curso",
                "Hay una descarga activa. ¿Salir de todas formas?"):
                return
            if self._motor:
                self._motor.cancelar()
        self.destroy()


# ══════════════════════════════════════════════════════════════
# BLOQUE 10 — PUNTO DE ENTRADA
# ══════════════════════════════════════════════════════════════

if __name__ == "__main__":
    try:
        app = App()
        app.mainloop()
    except KeyboardInterrupt:
        pass
