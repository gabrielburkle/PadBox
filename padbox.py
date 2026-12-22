"""PadBox - soundboard leve para Windows.

- Botões quadrados com cor, emoji e nome
- Atalhos globais (funcionam com qualquer programa em foco)
- Mistura seu microfone + os sons e manda tudo para um cabo de áudio virtual
  (VB-Cable), então o Discord/OBS/etc. ouvem voz e sons ao mesmo tempo
- Você também ouve os sons nos seus fones
"""
import collections  # noqa: F401
import copy
import json
import os
import shutil
import sys
import threading
import time
import unicodedata
import traceback
import uuid
from pathlib import Path

import keyboard
import numpy as np
import sounddevice as sd
import soundfile as sf
from PySide6.QtCore import QLocale, QMimeData, QPoint, QRectF, QSize, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import (QColor, QDesktopServices, QDrag, QFont, QFontDatabase, QFontMetrics, QIcon, QMovie,
                           QPainter, QPainterPath, QPalette, QPen, QPixmap)
from PySide6.QtWidgets import QFrame
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QColorDialog, QComboBox, QDialog, QDialogButtonBox,
    QFileDialog, QFormLayout, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
    QListView, QListWidget, QListWidgetItem, QMainWindow, QMenu, QMessageBox, QPushButton,
    QScrollArea, QSlider,
    QVBoxLayout, QWidget,
)

APP = "PadBox"
SR = 48000
BLOCK = 1024
PAD = 132
GAP = 10
AUDIO_EXT = {".wav", ".mp3", ".ogg", ".flac", ".aif", ".aiff"}
PALETTE = ["#EF4444", "#F97316", "#EAB308", "#84CC16", "#10B981", "#14B8A6",
           "#06B6D4", "#3B82F6", "#6366F1", "#8B5CF6", "#D946EF", "#EC4899", "#64748B"]

if getattr(sys, "frozen", False):          # rodando como .exe (PyInstaller)
    EXE_DIR = Path(sys.executable).resolve().parent
    BASE_DIR = Path(getattr(sys, "_MEIPASS", EXE_DIR))
else:
    EXE_DIR = BASE_DIR = Path(__file__).resolve().parent
ASSETS = BASE_DIR / "assets"
TITLE_FAMILY = "Arial Black"   # trocada pela Anton quando a fonte carrega
DATA = Path(os.getenv("APPDATA") or Path.home()) / APP
SOUNDS = DATA / "sounds"
CONFIG = DATA / "config.json"

DEFAULTS = {
    "mic": "",            # "" = microfone padrão do Windows
    "cable": "",          # "" = procurar o VB-Cable sozinho, "__none__" = sem cabo
    "monitor": "",        # "" = saída padrão do Windows
    "monitor_on": True,
    "mic_gain": 1.0,
    "master": 1.0,
    "mic_muted": False,
    "stop_hotkey": "ctrl + alt + x",
    "recent_emojis": [],
    "suppress": False,   # bloquear a tecla do atalho nos outros programas
    "lang": "",           # "pt" ou "en" ("" = escolhe sozinho)
    "launches": 0,        # quantas vezes o PadBox já abriu
    "coffee_hide": False, # "Não mostrar de novo" na tela do café
    "coffee_muted": False,
    "lang_stamp": "",
    "pads": [],
}


LANG = "pt"
EN = {
    'Escolher emoji': 'Choose emoji',
    'Buscar emoji…  (ex.: risada, fogo, palmas, música)': 'Search emoji…  (e.g. laugh, fire, clap, music)',
    'Sem emoji': 'No emoji',
    'Cancelar': 'Cancel',
    'Sem atalho (clique para gravar)': 'No hotkey (click to record)',
    'Pressione as teclas...  (Esc = remover)': 'Press the keys...  (Esc = remove)',
    'Não consegui ouvir o teclado': "Couldn't listen to the keyboard",
    'Editar botão': 'Edit button',
    'clique para escolher': 'click to choose',
    'Trocar som...': 'Change sound...',
    'Nome': 'Name',
    'Emoji': 'Emoji',
    'Cor': 'Color',
    'Atalho': 'Hotkey',
    'Volume': 'Volume',
    'Som': 'Sound',
    'Salvar': 'Save',
    'Escolher som': 'Choose sound',
    'Áudio': 'Audio',
    'Configurações de áudio': 'Audio settings',
    'Padrão do Windows': 'Windows default',
    'Automático (procura o VB-Cable)': 'Automatic (finds VB-Cable)',
    'Nenhum (tocar só nos meus fones)': 'None (play only on my headphones)',
    'Ouvir os sons nos meus fones também': 'Also hear the sounds on my headphones',
    'Bloquear a tecla do atalho nos outros programas': 'Block the hotkey in other programs',
    'Com isso, apertar Num 1 não digita “1” no Discord, jogo, etc.': "With this, pressing Num 1 won't type “1” in Discord, games, etc.",
    'Meu microfone': 'My microphone',
    'Saída para o cabo virtual': 'Output to the virtual cable',
    'Meus fones / caixas': 'My headphones / speakers',
    'Atalho: parar tudo': 'Hotkey: stop everything',
    'Mic': 'Mic',
    'Sons': 'Sounds',
    '🎧 Ouvir': '🎧 Listen',
    '+ Adicionar som': '+ Add sound',
    'Nada tocando': 'Nothing playing',
    '🎙️ Mic ligado': '🎙️ Mic on',
    '🔇 Mic mudo': '🔇 Mic muted',
    'Atalhos globais indisponíveis: ': 'Global hotkeys unavailable: ',
    '▶  Tocar': '▶  Play',
    '✏️  Editar': '✏️  Edit',
    '←  Mover para trás': '←  Move back',
    '→  Mover para frente': '→  Move forward',
    '🗑  Remover': '🗑  Remove',
    'Remover': 'Remove',
    'Adicionar sons': 'Add sounds',
    'Tocar o som atual do início do trecho': 'Play the current sound from the start of the selection',
    'Parar tudo': 'Stop everything',
    'Recentes': 'Recent',
    'Rostos': 'Faces',
    'Pessoas': 'People',
    'Animais': 'Animals',
    'Comida': 'Food',
    'Lugares': 'Places',
    'Atividades': 'Activities',
    'Objetos': 'Objects',
    'Símbolos': 'Symbols',
    'Bandeiras': 'Flags',
    'Cabo virtual: ': 'Virtual cable: ',
    'Microfone: ': 'Microphone: ',
    'Fones/alto-falante: ': 'Headphones/speaker: ',
    'Arraste arquivos de som para cá\nou clique em “+ Adicionar som”.': 'Drag sound files here\nor click “+ Add sound”.',
    'Arraste as bordas para escolher onde o som começa e termina.\nClique (ou arraste a linha) para tocar a partir de um ponto.': 'Drag the edges to choose where the sound starts and ends.\nClick (or drag the line) to play from a point.',
    "Cabo virtual não encontrado, então o PadBox toca só nos seus fones. Instale o <a href='https://vb-audio.com/Cable/'>VB-Cable</a> e reinicie o PadBox.": "Virtual cable not found, so PadBox only plays on your headphones. Install <a href='https://vb-audio.com/Cable/'>VB-Cable</a> and restart PadBox.",
    "No Discord/OBS, escolha <b>CABLE Output</b> como microfone. Sem o VB-Cable? <a href='https://vb-audio.com/Cable/'>Baixe aqui</a> (grátis).": "In Discord/OBS, choose <b>CABLE Output</b> as your microphone. No VB-Cable? <a href='https://vb-audio.com/Cable/'>Download it here</a> (free).",
    'Erro de áudio — {err}': 'Audio error — {err}',
    'Não consegui abrir o som de “{name}”: {err}': "Couldn't open the sound of “{name}”: {err}",
    'Remover “{name}”?': 'Remove “{name}”?',
    'Não consegui importar “{name}”: {err}': "Couldn't import “{name}”: {err}",
    '▶  Tocando: ': '▶  Playing: ',
    'Idioma / Language': 'Idioma / Language',
    'A forma de onda do som aparece aqui quando você tocar um botão': "The sound's waveform shows up here when you play a button",
    'Escolher cor': 'Choose color',
    'Reinicie o PadBox para aplicar o idioma.': 'Restart PadBox to apply the language.',
    'Apoie o PadBox': 'Support PadBox',
    'Gostou do PadBOX?': 'Enjoying PadBOX?',
    'O PadBox é gratuito e feito por uma pessoa só. Se ele te ajuda no dia a dia, um cafezinho paga o próximo ajuste e as novas versões (eu tenho gatos).': 'PadBox is free and made by one person. If it helps you out, a coffee pays for the next fixes and new versions (I have cats).',
    'PIX · BRASIL': 'PIX · BRAZIL',
    'Aponte a câmera do app do seu banco ou copie o código.': "Point your bank app's camera at it or copy the code.",
    'Copiar Pix (copia e cola)': 'Copy Pix code',
    'Copiado!': 'Copied!',
    'ou, de fora do Brasil': 'or, from outside Brazil',
    'Apoiar no {name}': 'Support on {name}',
    'APOIAR': 'SUPPORT',
    'Uma página segura abre no seu navegador.': 'A secure page opens in your browser.',
    'No Brasil? O Pix também funciona:': 'In Brazil? Pix works too:',
    'Não mostrar de novo': "Don't show again",
    'Agora não': 'Not now',
    'Fechar': 'Close',
    'Som ligado: clique para silenciar': 'Sound on: click to mute',
    'Som silenciado: clique para ligar': 'Sound muted: click to unmute',
}


def tr(text):
    """Texto da interface no idioma atual (as chaves são os textos em português)."""
    return EN.get(text, text) if LANG == "en" else text


def detect_lang(cfg):
    """Idioma: instalador recém-rodado > o escolhido no app > o do sistema. Pode mexer em cfg."""
    try:
        f = EXE_DIR / "language.txt"          # escrito pelo instalador a cada instalação
        stamp = str(int(f.stat().st_mtime))
        if cfg.get("lang_stamp") != stamp:    # é uma instalação nova: vale a escolha dela
            code = f.read_text("utf-8-sig").strip().lower()[:2]
            if code in ("pt", "en"):
                cfg["lang"], cfg["lang_stamp"] = code, stamp
    except Exception:
        pass
    if cfg.get("lang") in ("pt", "en"):
        return cfg["lang"]
    return "pt" if QLocale.system().name().lower().startswith("pt") else "en"


def load_donate():
    try:
        return json.loads((ASSETS / "donate.json").read_text("utf-8"))
    except Exception:
        return {}


# ----------------------------------------------------------------- config
def load_config():
    cfg = copy.deepcopy(DEFAULTS)
    try:
        cfg.update(json.loads(CONFIG.read_text("utf-8")))
    except Exception:
        pass
    return cfg


def save_config(cfg):
    DATA.mkdir(parents=True, exist_ok=True)
    CONFIG.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), "utf-8")


# ---------------------------------------------------------------- devices
def audio_devices():
    """Lista (entradas, saídas) como [(índice, nome)], usando a API MME do Windows."""
    apis = sd.query_hostapis()
    api = next((i for i, a in enumerate(apis) if "MME" in a["name"]), sd.default.hostapi)
    ins, outs = [], []
    for i, d in enumerate(sd.query_devices()):
        if d["hostapi"] != api:
            continue
        if d["max_input_channels"] > 0:
            ins.append((i, d["name"]))
        if d["max_output_channels"] > 0:
            outs.append((i, d["name"]))
    return ins, outs


def find_index(devices, name):
    return next((i for i, n in devices if n == name), None)


# --------------------------------------------------------------- atalhos
MODS = ("ctrl", "alt", "shift", "windows")
MOD_ALIAS = {
    "left ctrl": "ctrl", "right ctrl": "ctrl", "control": "ctrl",
    "left alt": "alt", "right alt": "alt", "alt gr": "alt",
    "left shift": "shift", "right shift": "shift",
    "left windows": "windows", "right windows": "windows", "win": "windows",
}
# scan codes do teclado numérico (com NumLock ligado)
KEYPAD = {82: "0", 79: "1", 80: "2", 81: "3", 75: "4", 76: "5", 77: "6", 71: "7",
          72: "8", 73: "9", 83: ".", 78: "+", 74: "-", 55: "*", 53: "/", 28: "enter"}


def key_name(ev):
    if getattr(ev, "is_keypad", False) and ev.scan_code in KEYPAD:
        return "num " + KEYPAD[ev.scan_code]
    n = (ev.name or "").lower()
    return MOD_ALIAS.get(n, n)


def split_combo(s):
    s = (s or "").strip().lower()
    if not s:
        return []
    if " + " in s:
        parts = s.split(" + ")
    elif s.startswith("num ") or "+" not in s.strip("+"):
        parts = [s]
    else:
        parts = s.split("+")
    return [MOD_ALIAS.get(p.strip(), p.strip()) for p in parts if p.strip()]


def parse_combo(s):
    return frozenset(split_combo(s))


def format_combo(names):
    mods = [m for m in MODS if m in names]
    return " + ".join(mods + [n for n in names if n not in MODS])


def pretty_combo(s):
    return " + ".join(p.upper() for p in split_combo(s))


def short_combo(s):
    parts = split_combo(s)
    if parts and all(p.startswith("num ") for p in parts):
        return "Num " + "+".join(p[4:] for p in parts)
    return "+".join(("Num " + p[4:]) if p.startswith("num ") else p.title() for p in parts)


class HotkeyManager:
    """Atalhos globais: aceita teclado numérico, combinações e 'acordes' (ex.: Num 0 + Num 1)."""

    def __init__(self, on_fire):
        self.on_fire = on_fire
        self.combos = {}
        self.chords = []
        self.down = {}
        self.blocked = set()
        self.paused = False
        self.suppress = False
        self.error = ""
        self._hooked = False

    def configure(self, mapping, suppress):
        combos = {}
        for hk, pid in mapping.items():
            ks = parse_combo(hk)
            if ks:
                combos[ks] = pid
        self.chords = [c for c in combos if len([k for k in c if k not in MODS]) >= 2]
        self.combos = combos
        if self._hooked and suppress != self.suppress:
            self.stop()
        self.suppress = suppress
        if not self._hooked:
            try:
                keyboard.hook(self._handle, suppress=suppress)
                self._hooked = True
                self.error = ""
            except Exception as e:
                self.error = str(e)

    def stop(self):
        if self._hooked:
            try:
                keyboard.unhook(self._handle)
            except Exception:
                pass
            self._hooked = False
        self.down.clear()
        self.blocked.clear()

    def _handle(self, ev):
        try:
            if self.paused:
                return True
            name = key_name(ev)
            now = time.time()
            if ev.event_type == "down":
                for k, t in list(self.down.items()):
                    if now - t > 8 and k not in MODS:
                        del self.down[k]
                repeat = name in self.down
                self.down[name] = now
                if repeat:
                    block = name in self.blocked
                else:
                    cur = frozenset(self.down)
                    pid = self.combos.get(cur)
                    block = False
                    if pid:
                        self.on_fire(pid)
                        block = True
                    elif name not in MODS and any(cur <= c for c in self.chords):
                        block = True  # primeira tecla de um acorde
                    if block and name not in MODS:
                        self.blocked.add(name)
                return not (self.suppress and block)
            self.down.pop(name, None)
            if name in self.blocked:
                self.blocked.discard(name)
                return not self.suppress
            return True
        except Exception:
            return True

    def capture(self, done):
        """Grava a próxima combinação digitada e chama done(texto). Esc sozinho = remover."""
        st = {"down": set(), "order": []}

        def h(ev):
            name = key_name(ev)
            if ev.event_type == "down":
                st["down"].add(name)
                if name not in st["order"]:
                    st["order"].append(name)
                return
            st["down"].discard(name)
            if st["down"]:
                return
            if not [n for n in st["order"] if n not in MODS]:
                st["order"].clear()
                return
            try:
                keyboard.unhook(h)
            except Exception:
                pass
            self.paused = False
            done("" if st["order"] == ["esc"] else format_combo(st["order"]))

        try:
            self.paused = True
            keyboard.hook(h)
            return True
        except Exception as e:
            self.paused = False
            self.error = str(e)
            return False


HK = None


# ----------------------------------------------------------------- audio
def load_audio(path):
    data, sr = sf.read(str(path), dtype="float32", always_2d=True)
    if data.shape[1] == 1:
        data = np.repeat(data, 2, axis=1)
    elif data.shape[1] > 2:
        data = data[:, :2]
    if sr != SR:
        n = int(round(len(data) * SR / sr))
        old = np.linspace(0, 1, len(data), endpoint=False)
        new = np.linspace(0, 1, n, endpoint=False)
        data = np.stack([np.interp(new, old, data[:, c]) for c in range(2)], axis=1)
    return np.ascontiguousarray(data, dtype=np.float32)


def compute_peaks(data, bins=800):
    """Resumo da forma de onda: 'bins' picos normalizados entre 0 e 1."""
    mono = np.abs(data).max(axis=1)
    n = len(mono)
    if n == 0:
        return np.zeros(1, np.float32)
    bins = max(1, min(bins, n))
    edges = np.linspace(0, n, bins + 1).astype(int)[:-1]
    pk = np.maximum.reduceat(mono, edges)
    pk = pk / max(float(pk.max()), 1e-6)
    return (pk ** 0.7).astype(np.float32)


class Buf:
    """Fila simples de amostras (ligação entre dois streams de áudio)."""

    def __init__(self, ch, maxlen):
        self.ch, self.max = ch, maxlen
        self.a = np.zeros((0, ch), np.float32)
        self.lock = threading.Lock()

    def push(self, x):
        with self.lock:
            self.a = np.concatenate((self.a, x))[-self.max:]

    def pull(self, n):
        with self.lock:
            out, self.a = self.a[:n], self.a[n:]
        if len(out) < n:
            out = np.concatenate((out, np.zeros((n - len(out), self.ch), np.float32)))
        return out

    def clear(self):
        with self.lock:
            self.a = np.zeros((0, self.ch), np.float32)


class Voice:
    __slots__ = ("pad_id", "data", "pos", "gain", "offset", "total")

    def __init__(self, pad_id, data, gain, offset, total):
        self.pad_id, self.data, self.pos, self.gain = pad_id, data, 0, gain
        self.offset, self.total = offset, total


class Engine:
    def __init__(self):
        self.lock = threading.Lock()
        self.voices = []
        self.cache = {}
        self.streams = []
        self.mic_buf = Buf(1, BLOCK * 6)
        self.mon_buf = Buf(2, BLOCK * 6)
        self.has_cable = False
        self.master = 1.0
        self.mic_gain = 1.0
        self.mic_muted = False
        self.monitor_on = True

    # -- sons
    def audio(self, path):
        key = str(path)
        if key not in self.cache:
            self.cache[key] = load_audio(path)
        return self.cache[key]

    def forget(self, path):
        self.cache.pop(str(path), None)

    def play(self, pad_id, data, gain, start=0.0, end=1.0):
        """Toca o trecho [start, end] (frações de 0 a 1) do som."""
        n = len(data)
        s = int(max(0.0, min(1.0, start)) * n)
        e = int(max(0.0, min(1.0, end)) * n)
        if e - s < 64:
            e = min(n, s + 64)
            s = max(0, e - 64)
        seg = data[s:e]
        if s > 0 or e < n:
            seg = seg.copy()
            f = min(120, len(seg) // 2)  # fade de ~2,5 ms para não dar estalo no corte
            if f > 0:
                ramp = np.linspace(0, 1, f, dtype=np.float32)[:, None]
                if s > 0:
                    seg[:f] *= ramp
                if e < n:
                    seg[-f:] *= ramp[::-1]
        with self.lock:
            self.voices = [v for v in self.voices if v.pad_id != pad_id]
            self.voices.append(Voice(pad_id, seg, gain, s, n))

    def stop_pad(self, pad_id):
        with self.lock:
            self.voices = [v for v in self.voices if v.pad_id != pad_id]

    def stop_all(self):
        with self.lock:
            self.voices = []

    def state(self):
        with self.lock:
            return {v.pad_id: ((v.offset + v.pos) / max(1, v.total), v.pos / max(1, len(v.data)))
                    for v in self.voices}

    def _render(self, frames):
        mix = np.zeros((frames, 2), np.float32)
        with self.lock:
            alive = []
            for v in self.voices:
                n = min(frames, len(v.data) - v.pos)
                if n > 0:
                    mix[:n] += v.data[v.pos:v.pos + n] * v.gain
                    v.pos += n
                if v.pos < len(v.data):
                    alive.append(v)
            self.voices = alive
        mix *= self.master
        return mix

    # -- callbacks
    def _cable_cb(self, outdata, frames, time, status):
        mix = self._render(frames)
        if self.monitor_on:
            self.mon_buf.push(mix)
        mic = self.mic_buf.pull(frames)
        out = mix if self.mic_muted else mix + mic * self.mic_gain
        np.clip(out, -1.0, 1.0, out=out)
        outdata[:] = out

    def _mic_cb(self, indata, frames, time, status):
        self.mic_buf.push(indata[:, :1])

    def _mon_cb(self, outdata, frames, time, status):
        mix = self.mon_buf.pull(frames) if self.has_cable else self._render(frames)
        out = np.clip(mix, -1.0, 1.0)
        outdata[:] = out

    # -- ciclo de vida
    def start(self, mic_i, cable_i, mon_i):
        self.stop()
        errors = []
        self.mic_buf.clear()
        self.mon_buf.clear()
        self.has_cable = False
        if cable_i is not None:
            try:
                s = sd.OutputStream(samplerate=SR, device=cable_i, channels=2, dtype="float32",
                                    blocksize=BLOCK, latency="low", callback=self._cable_cb)
                s.start()
                self.streams.append(s)
                self.has_cable = True
            except Exception as e:
                errors.append(tr("Cabo virtual: ") + str(e))
        if self.has_cable:
            try:
                s = sd.InputStream(samplerate=SR, device=mic_i, channels=1, dtype="float32",
                                   blocksize=BLOCK, latency="low", callback=self._mic_cb)
                s.start()
                self.streams.append(s)
            except Exception as e:
                errors.append(tr("Microfone: ") + str(e))
        try:
            s = sd.OutputStream(samplerate=SR, device=mon_i, channels=2, dtype="float32",
                                blocksize=BLOCK, latency="low", callback=self._mon_cb)
            s.start()
            self.streams.append(s)
        except Exception as e:
            errors.append(tr("Fones/alto-falante: ") + str(e))
        return errors

    def stop(self):
        for s in self.streams:
            try:
                s.stop()
                s.close()
            except Exception:
                pass
        self.streams = []


# -------------------------------------------------------------------- UI
STYLE = """
* { font-family: 'Segoe UI'; font-size: 13px; color: #e7e9ee; }
QMainWindow, QDialog { background: #14161b; }
QLabel#muted { color: #8a90a0; }
QLabel#banner { background: #3a2226; border: 1px solid #6b2f38; border-radius: 10px; padding: 9px 12px; }
QLabel#banner a { color: #ffb4bd; }
QLineEdit, QComboBox { background: #1d2028; border: 1px solid #2b2f3b; border-radius: 9px; padding: 7px 9px; }
QComboBox QAbstractItemView { background: #1d2028; selection-background-color: #2e3f78; border: 1px solid #2b2f3b; }
QPushButton { background: #1d2028; border: 1px solid #2b2f3b; border-radius: 9px; padding: 7px 13px; }
QPushButton:hover { background: #262a35; }
QPushButton:checked { background: #2e3f78; border-color: #4f6ee0; }
QPushButton#accent { background: #4f6ee0; border-color: #4f6ee0; font-weight: 600; }
QPushButton#accent:hover { background: #6280f0; }
QPushButton#stop { background: #3a2226; border-color: #6b2f38; }
QPushButton#stop:hover { background: #4a2a30; }
QSlider::groove:horizontal { height: 4px; background: #2b2f3b; border-radius: 2px; }
QSlider::sub-page:horizontal { background: #6d8cff; border-radius: 2px; }
QSlider::handle:horizontal { background: #f2f4f8; width: 14px; height: 14px; margin: -5px 0; border-radius: 7px; }
QScrollArea { border: none; background: #14161b; }
QScrollArea > QWidget > QWidget { background: #14161b; }
QScrollBar:vertical { background: transparent; width: 10px; }
QScrollBar::handle:vertical { background: #2b2f3b; border-radius: 5px; min-height: 30px; }
QScrollBar::add-line, QScrollBar::sub-line { height: 0; }
QMenu { background: #1d2028; border: 1px solid #2b2f3b; padding: 5px; }
QMenu::item { padding: 6px 22px; border-radius: 6px; }
QMenu::item:selected { background: #2e3f78; }
QCheckBox { spacing: 8px; }
QListWidget { background: #14161b; border: none; outline: 0; }
QListWidget::item:hover { background: #262a35; border-radius: 9px; }
QListWidget::item:selected { background: #2e3f78; border-radius: 9px; }
"""


PAD_MIME = "application/x-padbox-pad"


class PadWidget(QWidget):
    clicked = Signal(str)
    menu = Signal(str, QPoint)
    swapRequested = Signal(str, str)     # (id de quem foi arrastado, id de quem recebeu)

    def __init__(self, pad):
        super().__init__()
        self.pad = pad
        self.progress = None
        self.hover = False
        self.down = False
        self.dragging = False       # este botão está sendo arrastado
        self.drop_hover = False     # outro botão está sobre este
        self.press_pos = None
        self.setFixedSize(PAD, PAD)
        self.setCursor(Qt.PointingHandCursor)
        self.setAcceptDrops(True)

    def set_progress(self, p):
        if p != self.progress:
            self.progress = p
            self.update()

    def enterEvent(self, e):
        self.hover = True
        self.update()

    def leaveEvent(self, e):
        self.hover = self.down = False
        self.update()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.down = True
            self.press_pos = e.position().toPoint()
            self.update()
        elif e.button() == Qt.RightButton:
            self.menu.emit(self.pad["id"], e.globalPosition().toPoint())

    def mouseMoveEvent(self, e):
        # clicou e puxou: começa a arrastar o botão
        if not (e.buttons() & Qt.LeftButton) or not self.down or self.press_pos is None:
            return
        if (e.position().toPoint() - self.press_pos).manhattanLength() < QApplication.startDragDistance():
            return
        self.down = False
        self.press_pos = None
        self.start_drag()

    def start_drag(self):
        mime = QMimeData()
        mime.setData(PAD_MIME, self.pad["id"].encode("utf-8"))
        drag = QDrag(self)
        drag.setMimeData(mime)
        pm = self.grab()
        drag.setPixmap(pm)
        drag.setHotSpot(QPoint(pm.width() // 2, pm.height() // 2))
        self.dragging = True
        self.update()
        drag.exec(Qt.MoveAction)
        try:
            self.dragging = self.hover = False
            self.update()
        except RuntimeError:        # o botão já foi recriado pela nova ordem
            pass

    def mouseReleaseEvent(self, e):
        self.press_pos = None
        if e.button() == Qt.LeftButton and self.down:
            self.down = False
            self.update()
            if self.rect().contains(e.position().toPoint()):
                self.clicked.emit(self.pad["id"])

    # -- receber outro botão arrastado
    def _dragged_id(self, e):
        md = e.mimeData()
        if md.hasFormat(PAD_MIME):
            pid = bytes(md.data(PAD_MIME)).decode("utf-8")
            if pid != self.pad["id"]:
                return pid
        return None

    def dragEnterEvent(self, e):
        if self._dragged_id(e):
            self.drop_hover = True
            self.update()
            e.acceptProposedAction()
        else:
            e.ignore()      # arquivos de áudio continuam subindo para a janela

    def dragMoveEvent(self, e):
        if self._dragged_id(e):
            e.acceptProposedAction()
        else:
            e.ignore()

    def dragLeaveEvent(self, e):
        self.drop_hover = False
        self.update()

    def dropEvent(self, e):
        pid = self._dragged_id(e)
        self.drop_hover = False
        self.update()
        if pid:
            e.acceptProposedAction()
            self.swapRequested.emit(pid, self.pad["id"])

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(4, 4, -4, -4)
        if self.down:
            r = r.adjusted(2, 2, -2, -2)
        base = QColor(self.pad["color"])
        if self.hover:
            base = base.lighter(112)
        if self.dragging:
            p.setOpacity(0.35)
        path = QPainterPath()
        path.addRoundedRect(r, 18, 18)
        p.fillPath(path, base)
        lum = 0.299 * base.red() + 0.587 * base.green() + 0.114 * base.blue()
        fg = QColor("#101216") if lum > 150 else QColor("#ffffff")

        if self.progress is not None:
            p.save()
            p.setClipPath(path)
            bar = QColor(fg)
            bar.setAlpha(120)
            p.fillRect(QRectF(r.left(), r.bottom() - 7, r.width() * self.progress, 7), bar)
            p.restore()
            p.setPen(QPen(fg, 2.5))
            p.setBrush(Qt.NoBrush)
            p.drawPath(path)

        # atalho (canto superior)
        hk = self.pad.get("hotkey", "")
        if hk:
            f = QFont("Segoe UI")
            f.setPixelSize(10)
            p.setFont(f)
            c = QColor(fg)
            c.setAlpha(170)
            p.setPen(c)
            txt = QFontMetrics(f).elidedText(short_combo(hk), Qt.ElideRight, int(r.width() - 16))
            p.drawText(QRectF(r.left() + 9, r.top() + 7, r.width() - 16, 14), Qt.AlignLeft | Qt.AlignVCenter, txt)

        # emoji
        emo = self.pad.get("emoji", "")
        if uses_image(emo):
            sz = 44
            p.drawPixmap(int(r.center().x() - sz / 2), int(r.top() + 20 + (54 - sz) / 2), emoji_pixmap(emo, sz))
        else:
            f = QFont("Segoe UI Emoji")
            f.setPixelSize(40)
            p.setFont(f)
            p.setPen(fg)
            p.drawText(QRectF(r.left(), r.top() + 20, r.width(), 54), Qt.AlignCenter, emo)

        # nome
        f = QFont("Segoe UI")
        f.setPixelSize(14)
        f.setWeight(QFont.DemiBold)
        p.setFont(f)
        p.setPen(fg)
        txt = QFontMetrics(f).elidedText(self.pad["name"], Qt.ElideRight, int(r.width() - 18))
        p.drawText(QRectF(r.left() + 9, r.bottom() - 40, r.width() - 18, 26), Qt.AlignCenter, txt)

        # alvo da troca: contorno branco
        if self.drop_hover:
            p.setOpacity(1.0)
            p.setPen(QPen(QColor("#ffffff"), 3))
            p.setBrush(Qt.NoBrush)
            p.drawPath(path)


class WaveformWidget(QWidget):
    """Forma de onda do último som tocado.

    - arraste as bordas para escolher o trecho (início e fim)
    - clique ou arraste a linha de reprodução: ao soltar, toca a partir dali
    """
    trimChanged = Signal(float, float)
    seekPlay = Signal(float)
    dragStarted = Signal()
    GRAB = 9
    PAD_X = 18

    def __init__(self):
        super().__init__()
        self.setFixedHeight(100)
        self.setMouseTracking(True)
        self.setToolTip(tr("Arraste as bordas para escolher onde o som começa e termina.\n"
                        "Clique (ou arraste a linha) para tocar a partir de um ponto."))
        self.peaks = None
        self.color = QColor("#6d8cff")
        self.title = ""
        self.duration = 0.0
        self.progress = None
        self.start, self.end = 0.0, 1.0
        self.drag = None
        self.drag_pos = 0.0

    def set_wave(self, peaks, color, title, duration, start=0.0, end=1.0):
        self.peaks, self.color, self.title, self.duration = peaks, QColor(color), title, duration
        self.start, self.end = start, end
        self.progress = None
        self.drag = None
        self.update()

    def clear(self):
        self.peaks = None
        self.progress = None
        self.update()

    def set_progress(self, p):
        if p != self.progress:
            self.progress = p
            self.update()

    # -- geometria
    def _geom(self):
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        return r, r.left() + self.PAD_X, r.right() - self.PAD_X, r.top() + 28, r.bottom() - 12

    def _frac(self, x):
        _, left, right, _, _ = self._geom()
        return min(1.0, max(0.0, (x - left) / max(1.0, right - left)))

    def _x(self, f):
        _, left, right, _, _ = self._geom()
        return left + f * (right - left)

    def _min_gap(self):
        return min(0.5, 0.05 / max(self.duration, 0.05))

    def _hit(self, x):
        ds, de = abs(x - self._x(self.start)), abs(x - self._x(self.end))
        if min(ds, de) > self.GRAB:
            return None
        if ds == de:
            return "start" if x < self._x(self.start) else "end"
        return "start" if ds < de else "end"

    # -- mouse
    def mousePressEvent(self, e):
        if self.peaks is None or e.button() != Qt.LeftButton:
            return
        x = e.position().x()
        self.drag = self._hit(x) or "play"
        if self.drag == "play":
            self.drag_pos = self._frac(x)
        self.dragStarted.emit()
        self.update()

    def mouseMoveEvent(self, e):
        x = e.position().x()
        if self.drag is None:
            if self.peaks is not None:
                self.setCursor(Qt.SizeHorCursor if self._hit(x) else Qt.PointingHandCursor)
            return
        f, gap = self._frac(x), self._min_gap()
        if self.drag == "start":
            self.start = max(0.0, min(f, self.end - gap))
        elif self.drag == "end":
            self.end = min(1.0, max(f, self.start + gap))
        else:
            self.drag_pos = f
        self.update()

    def mouseReleaseEvent(self, e):
        if self.drag is None or e.button() != Qt.LeftButton:
            return
        d, self.drag = self.drag, None
        if d == "play":
            self.seekPlay.emit(self.drag_pos)
        else:
            self.trimChanged.emit(self.start, self.end)
        self.update()

    # -- desenho
    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r, left, right, top, bottom = self._geom()
        bg = QPainterPath()
        bg.addRoundedRect(r, 14, 14)
        p.fillPath(bg, QColor("#1b1e26"))

        if self.peaks is None:
            p.setPen(QColor("#6f7585"))
            p.drawText(r, Qt.AlignCenter, tr("A forma de onda do som aparece aqui quando você tocar um botão"))
            return

        W = right - left
        mid, half = (top + bottom) / 2, (bottom - top) / 2
        x0, x1 = left + self.start * W, left + self.end * W
        cur = self.drag_pos if self.drag == "play" else self.progress
        played_to = left + cur * W if cur is not None else None

        # área do trecho escolhido
        c = QColor(self.color)
        c.setAlpha(30)
        p.setPen(Qt.NoPen)
        p.setBrush(c)
        p.drawRoundedRect(QRectF(x0, top - 6, x1 - x0, bottom - top + 12), 6, 6)

        step = 4.0
        n = max(1, int(W / step))
        L = len(self.peaks)
        for b in range(n):
            lo = int(b * L / n)
            hi = max(lo + 1, int((b + 1) * L / n))
            v = float(self.peaks[lo:hi].max())
            h = max(1.5, v * half)
            x = left + b * step
            col = QColor(self.color)
            if x < x0 - 1 or x > x1:
                col.setAlpha(45)
            elif played_to is not None and x > played_to:
                col.setAlpha(110)
            p.setBrush(col)
            p.drawRoundedRect(QRectF(x, mid - h, 2.4, h * 2), 1.2, 1.2)

        # alças de início e fim
        for x in (x0, x1):
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#f2f4f8"))
            p.drawRoundedRect(QRectF(x - 3.5, top - 8, 7, bottom - top + 16), 3.5, 3.5)
            p.setPen(QPen(QColor("#9aa1b2"), 1))
            p.drawLine(int(x - 1), int(mid - 7), int(x - 1), int(mid + 7))
            p.drawLine(int(x + 1), int(mid - 7), int(x + 1), int(mid + 7))

        if played_to is not None:
            p.setPen(QPen(QColor("#ffffff"), 2))
            p.drawLine(int(played_to), int(top - 8), int(played_to), int(bottom + 8))

        f = QFont("Segoe UI")
        f.setPixelSize(12)
        p.setFont(f)
        p.setPen(QColor("#aab0bf"))
        box = QRectF(left, r.top() + 6, right - left, 16)
        p.drawText(box, Qt.AlignLeft | Qt.AlignVCenter, self.title)
        d = self.duration
        if cur is not None:
            t = f"{cur * d:0.2f} s / {d:0.2f} s"
        else:
            t = f"{self.start * d:0.2f} s  →  {self.end * d:0.2f} s"
        p.drawText(box, Qt.AlignRight | Qt.AlignVCenter, t)


class SquareButton(QWidget):
    """Botão quadrado (▶ ou ■) no mesmo estilo dos botões de som."""
    clicked = Signal()

    def __init__(self, kind, tip, size=100):
        super().__init__()
        self.kind = kind
        self.hover = self.down = False
        self.setFixedSize(size, size)
        self.setToolTip(tip)
        self.setCursor(Qt.PointingHandCursor)

    def enterEvent(self, e):
        self.hover = True
        self.update()

    def leaveEvent(self, e):
        self.hover = self.down = False
        self.update()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.down = True
            self.update()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and self.down:
            self.down = False
            self.update()
            if self.rect().contains(e.position().toPoint()):
                self.clicked.emit()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(2, 2, -2, -2)
        if self.down:
            r = r.adjusted(2, 2, -2, -2)
        path = QPainterPath()
        path.addRoundedRect(r, 18, 18)
        p.fillPath(path, QColor("#262a35") if self.hover else QColor("#1d2028"))
        p.setPen(QPen(QColor("#2b2f3b"), 1))
        p.drawPath(path)
        c = r.center()
        s = r.width() * 0.17
        p.setPen(Qt.NoPen)
        if self.kind == "play":
            p.setBrush(QColor("#34d399"))
            tri = QPainterPath()
            tri.moveTo(c.x() - s * 0.8, c.y() - s * 1.2)
            tri.lineTo(c.x() + s * 1.3, c.y())
            tri.lineTo(c.x() - s * 0.8, c.y() + s * 1.2)
            tri.closeSubpath()
            p.drawPath(tri)
        else:
            p.setBrush(QColor("#f06a6a"))
            p.drawRoundedRect(QRectF(c.x() - s, c.y() - s, s * 2, s * 2), 4, 4)


class LogoCluster(QWidget):
    """Bichinho (atrás, espelhado) + mãozinha + bandeira, todos animados."""
    K = 0.6                       # escala na barra de cima
    BOX = (8, 34, 178, 128)       # área útil da composição
    DEM, DEM_S = (8, 56), 1.5     # bichinho (x, y) e escala
    FLAG, FLAG_S = (90, 36), 0.78  # bandeira (x, y) e escala
    HAND, HAND_S = (10, 36), 1.3  # mãozinha da setinha (x, y) e escala

    def __init__(self):
        super().__init__()
        self.movies = {}
        for key, name in (("dem", "demonio.gif"), ("flag", "bandeira.gif"), ("hand", "mao.gif")):
            path = ASSETS / name
            if path.exists():
                mv = QMovie(str(path))
                mv.frameChanged.connect(lambda _=0: self.update())
                mv.start()
                self.movies[key] = mv
        x0, y0, x1, y1 = self.BOX
        self.setFixedSize(int((x1 - x0) * self.K) + 2, int((y1 - y0) * self.K) + 2)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.scale(self.K, self.K)
        p.translate(-self.BOX[0] + 1 / self.K, -self.BOX[1] + 1 / self.K)
        dem = self.movies.get("dem")
        if dem:
            pm = dem.currentPixmap()
            p.save()
            p.translate(self.DEM[0] + pm.width() * self.DEM_S, self.DEM[1])
            p.scale(-self.DEM_S, self.DEM_S)       # espelhado na horizontal
            p.drawPixmap(0, 0, pm)
            p.restore()
        for key, pos, sc in (("flag", self.FLAG, self.FLAG_S), ("hand", self.HAND, self.HAND_S)):
            mv = self.movies.get(key)
            if mv:
                p.save()
                p.translate(pos[0], pos[1])
                p.scale(sc, sc)
                p.drawPixmap(0, 0, mv.currentPixmap())
                p.restore()


CATS = [("Smileys & Emotion", "😀", "Rostos"), ("People & Body", "👋", "Pessoas"),
        ("Animals & Nature", "🐶", "Animais"), ("Food & Drink", "🍔", "Comida"),
        ("Travel & Places", "🚗", "Lugares"), ("Activities", "⚽", "Atividades"),
        ("Objects", "💡", "Objetos"), ("Symbols", "❤️", "Símbolos"), ("Flags", "🏁", "Bandeiras")]
_EMOJIS = None
# palavras extras em português para a busca (o nome oficial nem sempre é o que a gente digita)
EXTRA = {
    "laugh": "risada riso gargalhada rir", "joy": "alegria risada", "clap": "palmas aplauso",
    "fire": "fogo chama", "music": "musica", "musical": "musica", "sound": "som",
    "speaker": "som caixa", "loud": "alto", "party": "festa", "birthday": "aniversario",
    "heart": "coracao amor", "kiss": "beijo", "angry": "raiva bravo", "cry": "choro chorar",
    "sad": "triste", "sleep": "dormir sono", "money": "dinheiro grana", "gun": "arma",
    "skull": "caveira", "ghost": "fantasma", "devil": "diabo demonio", "poop": "coco cocô",
    "cat": "gato", "dog": "cachorro", "soccer": "futebol", "football": "futebol",
    "car": "carro", "beer": "cerveja", "eyes": "olhos", "thumbs": "joinha", "muscle": "forte musculo",
    "explosion": "explosao boom", "bomb": "bomba", "alarm": "alarme", "bell": "sino",
    "drum": "bateria tambor", "guitar": "guitarra violao", "trumpet": "trompete corneta",
    "microphone": "microfone", "phone": "telefone celular", "game": "jogo", "trophy": "trofeu",
    "crown": "coroa", "rainbow": "arco-iris", "rain": "chuva", "snow": "neve", "sun": "sol",
    "moon": "lua", "scream": "grito susto", "shock": "choque surpresa", "surprise": "surpresa",
    "cool": "legal", "sunglasses": "oculos escuros", "wink": "piscadinha", "think": "pensando",
    "facepalm": "vergonha", "bye": "tchau", "wave": "tchau oi", "pray": "obrigado reza", "rocket": "foguete",
}


def norm(text):
    t = unicodedata.normalize("NFD", text.lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


try:
    from PySide6.QtSvg import QSvgRenderer
except Exception:                     # sem QtSvg: tudo cai no emoji de texto do Windows
    QSvgRenderer = None

_TW_DIR = ASSETS / "twemoji"
_EMO_PIX = {}        # cache de imagens já desenhadas
_EMO_VER = {}        # emoji -> versão do Unicode (preenchido por load_emojis)
_USE_IMG = {}        # emoji -> True/False (cache de uses_image)
_WIN_SUPPORT = None


def twemoji_file(e):
    """Arquivo SVG do Twemoji para esse emoji (ou None)."""
    cps = [f"{ord(c):x}" for c in e]
    base = cps if "200d" in cps else [c for c in cps if c != "fe0f"]
    for name in ("-".join(base), "-".join(c for c in cps if c != "fe0f"), "-".join(cps)):
        f = _TW_DIR / f"{name}.svg"
        if f.exists():
            return f
    return None


def is_flag(e):
    """Bandeira de país (2 letras regionais) ou de região (Inglaterra, Escócia, Gales)."""
    cps = [ord(c) for c in e]
    if len(cps) == 2 and all(0x1F1E6 <= c <= 0x1F1FF for c in cps):
        return True
    return len(cps) > 2 and cps[0] == 0x1F3F4 and 0xE0020 <= cps[1] <= 0xE007F


def _win_support():
    """(versão máxima de emoji, métricas da fonte) do Windows desta máquina."""
    global _WIN_SUPPORT
    if _WIN_SUPPORT is None:
        build = getattr(sys.getwindowsversion(), "build", 0)
        _WIN_SUPPORT = (15.0 if build >= 22000 else 12.1, QFontMetrics(QFont("Segoe UI Emoji")))
    return _WIN_SUPPORT


def uses_image(e):
    """True se o emoji deve ser desenhado com a imagem do Twemoji: bandeiras (o Windows não
    desenha) e emojis novos demais para o Windows desta máquina."""
    if not e or QSvgRenderer is None:
        return False
    r = _USE_IMG.get(e)
    if r is None:
        r = False
        if twemoji_file(e) is not None:
            if is_flag(e):
                r = True
            elif sys.platform == "win32":
                max_ver, fm = _win_support()
                cps = [ord(c) for c in e if ord(c) not in (0xFE0F, 0x200D, 0x20E3)
                       and not 0x1F3FB <= ord(c) <= 0x1F3FF]
                r = _EMO_VER.get(e, 0) > max_ver or not all(fm.inFontUcs4(cp) for cp in cps)
        _USE_IMG[e] = r
    return r


def emoji_pixmap(e, size):
    """Imagem do emoji (nítida em telas de alta densidade)."""
    key = (e, size)
    pm = _EMO_PIX.get(key)
    if pm is None:
        dpr = 2
        pm = QPixmap(size * dpr, size * dpr)
        pm.fill(Qt.transparent)
        pm.setDevicePixelRatio(dpr)
        f = twemoji_file(e)
        if f is not None:
            pa = QPainter(pm)
            pa.setRenderHint(QPainter.Antialiasing)
            QSvgRenderer(str(f)).render(pa, QRectF(0, 0, size, size))
            pa.end()
        _EMO_PIX[key] = pm
    return pm


def load_emojis():
    """Lista de (emoji, categoria, nome, texto_de_busca), só com o que o Windows sabe desenhar."""
    global _EMOJIS
    if _EMOJIS is not None:
        return _EMOJIS
    try:
        raw = json.loads((ASSETS / "emojis.json").read_text("utf-8"))
    except Exception:
        raw = []
    max_ver, fm = 99.0, None
    if sys.platform == "win32":
        build = getattr(sys.getwindowsversion(), "build", 0)
        max_ver = 15.0 if build >= 22000 else 12.1
        fm = QFontMetrics(QFont("Segoe UI Emoji"))
    items = []
    for e, cat, pt, en, tags, ver in raw:
        _EMO_VER[e] = ver
        has_img = QSvgRenderer is not None and twemoji_file(e) is not None
        if ver > max_ver and not has_img:
            continue
        if fm is not None and not has_img:
            cps = [ord(c) for c in e if ord(c) not in (0xFE0F, 0x200D, 0x20E3)
                   and not 0x1F3FB <= ord(c) <= 0x1F3FF]
            if not all(fm.inFontUcs4(cp) for cp in cps):
                continue
        extra = " ".join(v for k, v in EXTRA.items() if k in f"{en} {tags}")
        items.append((e, cat, en if LANG == "en" else pt, norm(f"{pt} {en} {tags} {extra}")))
    _EMOJIS = items
    return items


class EmojiPicker(QDialog):
    """Lista de emojis para escolher (com categorias e busca em português)."""

    def __init__(self, parent=None, recents=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Escolher emoji"))
        self.resize(480, 480)
        self.choice = None
        self.items = load_emojis()
        self.names = {it[0]: it[2] for it in self.items}
        self.recents = [r for r in (recents or []) if r in self.names]
        self.cat = None

        self.search = QLineEdit()
        self.search.setPlaceholderText(tr("Buscar emoji…  (ex.: risada, fogo, palmas, música)"))
        self.search.textChanged.connect(self.on_search)

        row = QHBoxLayout()
        row.setSpacing(4)
        self.cat_btns = {}
        for key, emo, label in [("recent", "🕘", "Recentes")] + CATS:
            b = QPushButton(emo)
            b.setCheckable(True)
            b.setFixedSize(40, 36)
            b.setToolTip(tr(label))
            b.setStyleSheet("font-family:'Segoe UI Emoji'; font-size:17px; padding:0;")
            b.clicked.connect(lambda _=False, k=key: self.show_cat(k))
            row.addWidget(b)
            self.cat_btns[key] = b
        row.addStretch()

        self.list = QListWidget()
        self.list.setFlow(QListView.LeftToRight)
        self.list.setWrapping(True)
        self.list.setResizeMode(QListView.Adjust)
        self.list.setMovement(QListView.Static)
        self.list.setGridSize(QSize(46, 46))
        self.list.setIconSize(QSize(30, 30))
        self.list.setUniformItemSizes(True)
        self.list.setMouseTracking(True)
        self.list.setStyleSheet("QListWidget { font-family: 'Segoe UI Emoji'; font-size: 26px; }")
        self.list.itemClicked.connect(lambda it: self.choose(it.data(Qt.UserRole + 1)))
        self.list.entered.connect(lambda idx: self.info.setText(idx.data(Qt.UserRole) or ""))

        self.info = QLabel(" ")
        self.info.setObjectName("muted")
        none = QPushButton(tr("Sem emoji"))
        none.clicked.connect(lambda: self.choose(""))
        cancel = QPushButton(tr("Cancelar"))
        cancel.clicked.connect(self.reject)
        bottom = QHBoxLayout()
        bottom.addWidget(self.info, 1)
        bottom.addWidget(none)
        bottom.addWidget(cancel)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 16, 16, 14)
        lay.setSpacing(10)
        lay.addWidget(self.search)
        lay.addLayout(row)
        lay.addWidget(self.list, 1)
        lay.addLayout(bottom)
        self.show_cat("recent" if self.recents else CATS[0][0])

    def fill(self, pairs):
        self.list.setUpdatesEnabled(False)
        self.list.clear()
        for e, name in pairs:
            if uses_image(e):
                it = QListWidgetItem(QIcon(emoji_pixmap(e, 30)), "")
            else:
                it = QListWidgetItem(e)
            it.setTextAlignment(Qt.AlignCenter)
            it.setToolTip(name)
            it.setData(Qt.UserRole, name)
            it.setData(Qt.UserRole + 1, e)
            self.list.addItem(it)
        self.list.setUpdatesEnabled(True)

    def show_cat(self, key):
        self.cat = key
        for k, b in self.cat_btns.items():
            b.setChecked(k == key)
        if self.search.text():
            self.search.blockSignals(True)
            self.search.clear()
            self.search.blockSignals(False)
        if key == "recent":
            self.fill([(e, self.names[e]) for e in self.recents])
        else:
            self.fill([(e, n) for e, c, n, _ in self.items if c == key])

    def on_search(self, text):
        words = norm(text).split()
        if not words:
            self.show_cat(self.cat or CATS[0][0])
            return
        for b in self.cat_btns.values():
            b.setChecked(False)
        hits = [(e, n) for e, _, n, hay in self.items if all(w in hay for w in words)]
        hits.sort(key=lambda h: 0 if all(w in norm(h[1]) for w in words) else 1)  # nome exato primeiro
        self.fill(hits[:500])

    def choose(self, e):
        self.choice = e
        self.accept()


class HotkeyButton(QPushButton):
    captured = Signal(str)

    def __init__(self, value=""):
        super().__init__()
        self.value = value
        self.captured.connect(self._done)
        self.clicked.connect(self._start)
        self._refresh()

    def _refresh(self):
        self.setText(pretty_combo(self.value) if self.value else tr("Sem atalho (clique para gravar)"))

    def _start(self):
        self.setText(tr("Pressione as teclas...  (Esc = remover)"))
        self.setEnabled(False)
        if HK is None or not HK.capture(self.captured.emit):
            self.setEnabled(True)
            self.setText(tr("Não consegui ouvir o teclado"))

    def _done(self, v):
        self.value = v
        self.setEnabled(True)
        self._refresh()


class EditDialog(QDialog):
    def __init__(self, pad, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Editar botão"))
        self.setMinimumWidth(420)
        self.pad = dict(pad)
        self.new_src = None

        self.name = QLineEdit(pad["name"])
        self.emoji_value = pad.get("emoji", "")
        self.emoji_btn = QPushButton()
        self.emoji_btn.setFixedSize(70, 48)
        self.emoji_btn.setStyleSheet("font-family:'Segoe UI Emoji'; font-size:26px; padding:0;")
        self.emoji_btn.clicked.connect(self.pick_emoji)
        hint = QLabel(tr("clique para escolher"))
        hint.setObjectName("muted")
        emo_row = QHBoxLayout()
        emo_row.addWidget(self.emoji_btn)
        emo_row.addWidget(hint, 1)
        self._refresh_emoji()
        self.hotkey = HotkeyButton(pad.get("hotkey", ""))
        self.volume = QSlider(Qt.Horizontal)
        self.volume.setRange(0, 150)
        self.volume.setValue(int(pad.get("volume", 1.0) * 100))
        self.file_lbl = QLabel(pad["file"].split("_", 1)[-1])
        self.file_lbl.setObjectName("muted")
        pick = QPushButton(tr("Trocar som..."))
        pick.clicked.connect(self.pick_file)

        # cores
        self.color = pad["color"]
        sw = QHBoxLayout()
        sw.setSpacing(6)
        self.swatches = []
        for c in PALETTE:
            b = QPushButton()
            b.setFixedSize(24, 24)
            b.clicked.connect(lambda _=False, c=c: self.set_color(c))
            sw.addWidget(b)
            self.swatches.append((b, c))
        more = QPushButton("...")
        more.setFixedSize(30, 24)
        more.setStyleSheet("padding:0")
        more.clicked.connect(self.custom_color)
        sw.addWidget(more)
        sw.addStretch()
        self.paint_swatches()

        form = QFormLayout()
        form.setVerticalSpacing(12)
        form.addRow(tr("Nome"), self.name)
        form.addRow(tr("Emoji"), emo_row)
        form.addRow(tr("Cor"), sw)
        form.addRow(tr("Atalho"), self.hotkey)
        form.addRow(tr("Volume"), self.volume)
        row = QHBoxLayout()
        row.addWidget(self.file_lbl, 1)
        row.addWidget(pick)
        form.addRow(tr("Som"), row)

        bb = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Save).setText(tr("Salvar"))
        bb.button(QDialogButtonBox.Save).setObjectName("accent")
        bb.button(QDialogButtonBox.Cancel).setText(tr("Cancelar"))
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 20, 20, 16)
        lay.setSpacing(16)
        lay.addLayout(form)
        lay.addWidget(bb)

    def _refresh_emoji(self):
        if uses_image(self.emoji_value):
            self.emoji_btn.setText("")
            self.emoji_btn.setIcon(QIcon(emoji_pixmap(self.emoji_value, 30)))
            self.emoji_btn.setIconSize(QSize(30, 30))
        else:
            self.emoji_btn.setIcon(QIcon())
            self.emoji_btn.setText(self.emoji_value or "＋")

    def pick_emoji(self):
        cfg = getattr(self.parent(), "cfg", None)
        dlg = EmojiPicker(self, cfg.get("recent_emojis", []) if cfg is not None else [])
        if dlg.exec() and dlg.choice is not None:
            self.emoji_value = dlg.choice
            self._refresh_emoji()
            if cfg is not None and dlg.choice:
                rec = [x for x in cfg.get("recent_emojis", []) if x != dlg.choice]
                cfg["recent_emojis"] = ([dlg.choice] + rec)[:24]
                save_config(cfg)

    def paint_swatches(self):
        for b, c in self.swatches:
            border = "#ffffff" if c.lower() == self.color.lower() else "transparent"
            b.setStyleSheet(f"background:{c}; border:2px solid {border}; border-radius:12px;")

    def set_color(self, c):
        self.color = c
        self.paint_swatches()

    def custom_color(self):
        c = QColorDialog.getColor(QColor(self.color), self, tr("Escolher cor"))
        if c.isValid():
            self.set_color(c.name())

    def pick_file(self):
        exts = " ".join(f"*{e}" for e in sorted(AUDIO_EXT))
        path, _ = QFileDialog.getOpenFileName(self, tr("Escolher som"), "", f"{tr('Áudio')} ({exts})")
        if path:
            self.new_src = path
            self.file_lbl.setText(Path(path).name)

    def result_pad(self):
        p = dict(self.pad)
        p.update(name=self.name.text().strip() or tr("Som"), emoji=self.emoji_value,
                 color=self.color, hotkey=self.hotkey.value, volume=self.volume.value() / 100)
        return p


class SettingsDialog(QDialog):
    def __init__(self, cfg, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Configurações de áudio"))
        self.setMinimumWidth(520)
        ins, outs = audio_devices()

        self.mic = QComboBox()
        self.mic.addItem(tr("Padrão do Windows"), "")
        for _, n in ins:
            self.mic.addItem(n, n)
        self.cable = QComboBox()
        self.cable.addItem(tr("Automático (procura o VB-Cable)"), "")
        self.cable.addItem(tr("Nenhum (tocar só nos meus fones)"), "__none__")
        for _, n in outs:
            self.cable.addItem(n, n)
        self.mon = QComboBox()
        self.mon.addItem(tr("Padrão do Windows"), "")
        for _, n in outs:
            self.mon.addItem(n, n)
        for box, key in ((self.mic, "mic"), (self.cable, "cable"), (self.mon, "monitor")):
            i = box.findData(cfg[key])
            box.setCurrentIndex(max(0, i))
            box.setMaximumWidth(380)
        self.mon_on = QCheckBox(tr("Ouvir os sons nos meus fones também"))
        self.mon_on.setChecked(cfg["monitor_on"])
        self.stop_hk = HotkeyButton(cfg["stop_hotkey"])
        self.suppress = QCheckBox(tr("Bloquear a tecla do atalho nos outros programas"))
        self.suppress.setToolTip(tr("Com isso, apertar Num 1 não digita “1” no Discord, jogo, etc."))
        self.suppress.setChecked(cfg.get("suppress", False))

        note = QLabel(tr("No Discord/OBS, escolha <b>CABLE Output</b> como microfone. "
            "Sem o VB-Cable? <a href='https://vb-audio.com/Cable/'>Baixe aqui</a> (grátis)."))
        note.setObjectName("muted")
        note.setOpenExternalLinks(True)
        note.setWordWrap(True)

        form = QFormLayout()
        form.setVerticalSpacing(12)
        form.addRow(tr("Meu microfone"), self.mic)
        form.addRow(tr("Saída para o cabo virtual"), self.cable)
        form.addRow(tr("Meus fones / caixas"), self.mon)
        form.addRow("", self.mon_on)
        form.addRow(tr("Atalho: parar tudo"), self.stop_hk)
        form.addRow("", self.suppress)
        self.lang = QComboBox()
        self.lang.addItem("Português", "pt")
        self.lang.addItem("English", "en")
        self.lang.setCurrentIndex(0 if LANG == "pt" else 1)
        form.addRow(tr("Idioma / Language"), self.lang)

        bb = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Save).setText(tr("Salvar"))
        bb.button(QDialogButtonBox.Save).setObjectName("accent")
        bb.button(QDialogButtonBox.Cancel).setText(tr("Cancelar"))
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 20, 20, 16)
        lay.setSpacing(16)
        lay.addLayout(form)
        lay.addWidget(note)
        lay.addWidget(bb)

    def values(self):
        return {"mic": self.mic.currentData(), "cable": self.cable.currentData(),
                "monitor": self.mon.currentData(), "monitor_on": self.mon_on.isChecked(),
                "stop_hotkey": self.stop_hk.value, "suppress": self.suppress.isChecked(),
                "lang": self.lang.currentData()}


try:
    from PySide6.QtMultimedia import QSoundEffect
except Exception:      # sem QtMultimedia a tela do café fica só sem o som
    QSoundEffect = None

COFFEE = "#F5A524"


def painted_icon(size, draw, *args):
    """Desenha um ícone vetorial (nítido em telas de alta densidade)."""
    pm = QPixmap(size * 2, size * 2)
    pm.setDevicePixelRatio(2)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    draw(p, size, *args)
    p.end()
    return pm


def _pen(p, s, color):
    p.setPen(QPen(QColor(color), s * 0.075, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setBrush(Qt.NoBrush)


def draw_cup(p, s, color=COFFEE):
    k = s / 24.0
    _pen(p, s, color)
    cup = QPainterPath()
    cup.moveTo(4 * k, 9 * k)
    cup.lineTo(16 * k, 9 * k)
    cup.lineTo(16 * k, 14 * k)
    cup.cubicTo(16 * k, 16.76 * k, 13.76 * k, 19 * k, 11 * k, 19 * k)
    cup.lineTo(9 * k, 19 * k)
    cup.cubicTo(6.24 * k, 19 * k, 4 * k, 16.76 * k, 4 * k, 14 * k)
    cup.closeSubpath()
    p.drawPath(cup)
    handle = QPainterPath()
    handle.moveTo(16 * k, 10 * k)
    handle.lineTo(17.5 * k, 10 * k)
    handle.cubicTo(18.88 * k, 10 * k, 20 * k, 11.12 * k, 20 * k, 12.5 * k)
    handle.cubicTo(20 * k, 13.88 * k, 18.88 * k, 15 * k, 17.5 * k, 15 * k)
    handle.lineTo(16 * k, 15 * k)
    p.drawPath(handle)
    p.drawLine(QPoint(int(8 * k), int(3 * k)), QPoint(int(8 * k), int(5.5 * k)))
    p.drawLine(QPoint(int(12 * k), int(3 * k)), QPoint(int(12 * k), int(5.5 * k)))


def draw_speaker(p, s, on, color):
    k = s / 24.0
    _pen(p, s, color)
    body = QPainterPath()
    body.moveTo(3 * k, 9 * k)
    body.lineTo(7.5 * k, 9 * k)
    body.lineTo(12.5 * k, 5 * k)
    body.lineTo(12.5 * k, 19 * k)
    body.lineTo(7.5 * k, 15 * k)
    body.lineTo(3 * k, 15 * k)
    body.closeSubpath()
    p.drawPath(body)
    if on:                                  # ondas de som
        for r in (4, 7.5):
            p.drawArc(QRectF((12.5 - r) * k, (12 - r) * k, 2 * r * k, 2 * r * k), -50 * 16, 100 * 16)
    else:                                   # "x" de mudo
        p.drawLine(QPoint(int(16 * k), int(9.5 * k)), QPoint(int(21.5 * k), int(14.5 * k)))
        p.drawLine(QPoint(int(21.5 * k), int(9.5 * k)), QPoint(int(16 * k), int(14.5 * k)))


COFFEE_STYLE = """
QDialog { background: #14161b; }
QLabel { color: #f2f4f8; background: transparent; }
QLabel#cMuted { color: #aab0bd; }
QLabel#cKicker { color: %(c)s; font-size: 12px; font-weight: 600; letter-spacing: 1px; }
QFrame#cCard { background: #1b1e26; border: 1px solid #2b303b; border-radius: 16px; }
QFrame#cCard QLabel { background: transparent; }
QPushButton#cPrimary { background: %(c)s; color: #14161b; border: 0; border-radius: 10px;
                       font-size: 15px; font-weight: 600; min-height: 44px; padding: 0 16px; }
QPushButton#cPrimary:hover { background: #ffb940; }
QPushButton#cSecond { background: transparent; color: #f2f4f8; border: 1px solid #3b4252;
                      border-radius: 10px; font-size: 15px; font-weight: 500; min-height: 44px; padding: 0 16px; }
QPushButton#cSecond:hover { background: #20242d; }
QPushButton#cGhost { background: #262a34; color: #f2f4f8; border: 0; border-radius: 10px;
                     font-size: 15px; font-weight: 500; min-height: 44px; padding: 0 22px; }
QPushButton#cGhost:hover { background: #2f3441; }
QPushButton#cSpeaker { background: transparent; border: 0; border-radius: 10px; }
QPushButton#cSpeaker:hover { background: #20242d; }
QCheckBox { color: #aab0bd; font-size: 14px; spacing: 10px; }
QCheckBox::indicator { width: 18px; height: 18px; border: 1px solid #3b4252; border-radius: 5px; background: #1b1e26; }
QCheckBox::indicator:checked { background: %(c)s; border-color: %(c)s; }
""" % {"c": COFFEE}


class CoffeeDialog(QDialog):
    """Tela do "me pague um café": mostra o Pix e/ou o link internacional, com o cogumelo dançando."""

    def __init__(self, cfg, auto=False, parent=None):
        super().__init__(parent)
        self.cfg = cfg
        self.auto = auto
        self.info = load_donate()
        self.pix = (self.info.get("pix_payload") or "").strip()
        self.url = (self.info.get("intl_url") or "").strip()
        self.intl_name = self.info.get("intl_name") or "Ko-fi"
        self.sfx = None
        self.setWindowTitle(tr("Apoie o PadBox"))
        self.setStyleSheet(COFFEE_STYLE)
        self.setFixedWidth(640)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(40, 36, 40, 32)
        lay.setSpacing(24)

        # ---- cabeçalho: copo + título + cogumelo + som
        head = QHBoxLayout()
        head.setSpacing(14)
        cup = QLabel()
        cup.setPixmap(painted_icon(34, draw_cup))
        head.addWidget(cup)
        title = QLabel(tr("Gostou do PadBOX?"))
        title.setStyleSheet(f"font-family: '{TITLE_FAMILY}'; font-size: 38px; font-weight: 400; color: #f2f4f8;")
        head.addWidget(title)
        gif = ASSETS / "cogumelo.gif"
        if gif.exists():
            self.movie = QMovie(str(gif))
            self.movie.setScaledSize(QSize(84, 57))
            mush = QLabel()
            mush.setFixedSize(84, 57)
            mush.setMovie(self.movie)
            self.movie.start()
            head.addWidget(mush)
        wav = ASSETS / "cogumelo.wav"
        if QSoundEffect is not None and wav.exists():
            self.sfx = QSoundEffect(self)
            self.sfx.setSource(QUrl.fromLocalFile(str(wav)))
            self.sfx.setLoopCount(-2)          # -2 = repetir para sempre
            self.sfx.setVolume(0.7)
            self.sfx.setMuted(bool(cfg.get("coffee_muted")))
            self.btn_snd = QPushButton()
            self.btn_snd.setObjectName("cSpeaker")
            self.btn_snd.setFixedSize(44, 44)
            self.btn_snd.setIconSize(QSize(26, 26))
            self.btn_snd.setCursor(Qt.PointingHandCursor)
            self.btn_snd.clicked.connect(self.toggle_sound)
            head.addWidget(self.btn_snd)
            self._speaker_icon()
            self.sfx.statusChanged.connect(self._sfx_status)
        head.addStretch()
        lay.addLayout(head)

        txt = QLabel(tr("O PadBox é gratuito e feito por uma pessoa só. Se ele te ajuda no dia a dia, "
                        "um cafezinho paga o próximo ajuste e as novas versões (eu tenho gatos)."))
        txt.setObjectName("cMuted")
        txt.setWordWrap(True)
        txt.setStyleSheet("font-size: 15px;")
        lay.addWidget(txt)

        lay.addWidget(self._build_card())

        # ---- rodapé
        foot = QHBoxLayout()
        self.chk = QCheckBox(tr("Não mostrar de novo"))
        self.chk.setVisible(auto)
        foot.addWidget(self.chk)
        foot.addStretch()
        close = QPushButton(tr("Agora não") if auto else tr("Fechar"))
        close.setObjectName("cGhost")
        close.setCursor(Qt.PointingHandCursor)
        close.clicked.connect(self.accept)
        foot.addWidget(close)
        lay.addLayout(foot)

    # ------------------------------------------------------------ pedaços
    def _qr(self, size):
        lbl = QLabel()
        lbl.setFixedSize(size, size)
        lbl.setAlignment(Qt.AlignCenter)
        lbl.setStyleSheet("background: #ffffff; border-radius: 12px;")
        pm = QPixmap(str(ASSETS / "pix_qr.png"))
        if not pm.isNull():
            lbl.setPixmap(pm.scaled(size - 16, size - 16, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        return lbl

    def _button(self, text, kind, slot):
        b = QPushButton(text)
        b.setObjectName(kind)
        b.setCursor(Qt.PointingHandCursor)
        b.clicked.connect(slot)
        return b

    def _label(self, text, name="cMuted", size=14):
        l = QLabel(text)
        l.setObjectName(name)
        l.setWordWrap(True)
        if name == "cMuted":
            l.setStyleSheet(f"font-size: {size}px;")
        return l

    def _build_card(self):
        card = QFrame()
        card.setObjectName("cCard")
        has_pix = bool(self.pix) and (ASSETS / "pix_qr.png").exists()
        english = LANG == "en" and bool(self.url)
        if english or not has_pix:
            # inglês: link internacional primeiro, Pix (se houver) fica embaixo
            col = QVBoxLayout(card)
            col.setContentsMargins(24, 24, 24, 24)
            col.setSpacing(12)
            if self.url:
                col.addWidget(self._label(tr("APOIAR"), "cKicker"))
                col.addWidget(self._label(tr("Uma página segura abre no seu navegador.")))
                col.addWidget(self._button(tr("Apoiar no {name}").format(name=self.intl_name), "cPrimary", self.open_url))
            if has_pix:
                if self.url:
                    col.addSpacing(6)
                    col.addWidget(self._label(tr("No Brasil? O Pix também funciona:")))
                row = QHBoxLayout()
                row.setSpacing(18)
                row.addWidget(self._qr(130))
                right = QVBoxLayout()
                right.addStretch()
                self.btn_copy = self._button(tr("Copiar Pix (copia e cola)"), "cSecond", self.copy_pix)
                right.addWidget(self.btn_copy)
                right.addStretch()
                row.addLayout(right, 1)
                col.addLayout(row)
            return card
        # português: Pix primeiro, link internacional como segunda opção
        row = QHBoxLayout(card)
        row.setContentsMargins(24, 24, 24, 24)
        row.setSpacing(28)
        row.addWidget(self._qr(192), 0, Qt.AlignVCenter)
        right = QVBoxLayout()
        right.setSpacing(10)
        right.addStretch()
        right.addWidget(self._label(tr("PIX · BRASIL"), "cKicker"))
        right.addWidget(self._label(tr("Aponte a câmera do app do seu banco ou copie o código.")))
        self.btn_copy = self._button(tr("Copiar Pix (copia e cola)"), "cPrimary", self.copy_pix)
        right.addWidget(self.btn_copy)
        if self.url:
            sep = self._label(tr("ou, de fora do Brasil"), size=12)
            sep.setAlignment(Qt.AlignCenter)
            right.addWidget(sep)
            right.addWidget(self._button(tr("Apoiar no {name}").format(name=self.intl_name), "cSecond", self.open_url))
        right.addStretch()
        row.addLayout(right, 1)
        return card

    # ------------------------------------------------------------ ações
    def copy_pix(self):
        QApplication.clipboard().setText(self.pix)
        old = self.btn_copy.text()
        self.btn_copy.setText(tr("Copiado!"))
        QTimer.singleShot(1800, lambda: self.btn_copy.setText(old) if self.btn_copy else None)

    def open_url(self):
        QDesktopServices.openUrl(QUrl(self.url))

    def _speaker_icon(self):
        on = not self.sfx.isMuted()
        self.btn_snd.setIcon(QIcon(painted_icon(26, draw_speaker, on, COFFEE if on else "#7d8494")))
        self.btn_snd.setToolTip(tr("Som ligado: clique para silenciar") if on
                                else tr("Som silenciado: clique para ligar"))

    def _sfx_status(self):
        if self.sfx.status() == QSoundEffect.Status.Error:   # sem placa de som / formato recusado
            self.btn_snd.hide()

    def toggle_sound(self):
        self.sfx.setMuted(not self.sfx.isMuted())
        self.cfg["coffee_muted"] = self.sfx.isMuted()
        save_config(self.cfg)
        self._speaker_icon()

    # --------------------------------------------- o som toca só com a tela aberta
    def showEvent(self, e):
        super().showEvent(e)
        if self.sfx is not None:
            self.sfx.play()

    def _stop_sound(self):
        if self.sfx is not None:
            self.sfx.stop()
        if getattr(self, "movie", None) is not None:
            self.movie.stop()

    def done(self, r):
        self._stop_sound()
        if self.auto and self.chk.isChecked():
            self.cfg["coffee_hide"] = True
            save_config(self.cfg)
        super().done(r)

    def closeEvent(self, e):
        self._stop_sound()
        super().closeEvent(e)



class Main(QMainWindow):
    trigger = Signal(str)

    def __init__(self):
        super().__init__()
        self.setWindowTitle("PadBox")
        self.resize(940, 640)
        self.setAcceptDrops(True)
        self.cfg = load_config()
        self.engine = Engine()
        self.widgets = {}
        self.order = []
        self.cols = 0
        self._now_text = None
        self.current = None
        self.peaks = {}
        SOUNDS.mkdir(parents=True, exist_ok=True)
        global HK
        HK = HotkeyManager(lambda pid: self.trigger.emit(pid))
        self._build_ui()
        self.trigger.connect(self.on_trigger)
        self.rebuild()
        self.start_audio()
        self.register_hotkeys()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(40)
        self.maybe_coffee()

    # ---------------------------------------------------------- layout
    def _slider(self, value, on_change):
        s = QSlider(Qt.Horizontal)
        s.setRange(0, 150)
        s.setValue(int(value * 100))
        s.setFixedWidth(110)
        s.valueChanged.connect(on_change)
        s.sliderReleased.connect(lambda: save_config(self.cfg))
        return s

    def _build_ui(self):
        root = QWidget()
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(22, 18, 22, 16)
        outer.setSpacing(14)

        top = QHBoxLayout()
        top.setSpacing(10)
        title = QLabel("PadBOX")
        title.setObjectName("title")
        title.setStyleSheet(f"font-family: '{TITLE_FAMILY}'; font-size: 32px; "
                            "font-weight: 400; color: #f2f4f8;")
        self.logo = LogoCluster()
        brand = QHBoxLayout()          # nome + bichinho bem juntinhos
        brand.setContentsMargins(0, 0, 0, 0)
        brand.setSpacing(2)
        brand.addWidget(title)
        brand.addWidget(self.logo)
        top.addLayout(brand)
        top.addStretch()

        self.btn_mic = QPushButton()
        self.btn_mic.setCheckable(True)
        self.btn_mic.setChecked(not self.cfg["mic_muted"])
        self.btn_mic.toggled.connect(self.on_mic_toggle)
        self.on_mic_toggle(self.btn_mic.isChecked())
        top.addWidget(self.btn_mic)
        lbl = QLabel(tr("Mic"))
        lbl.setObjectName("muted")
        top.addWidget(lbl)
        self.s_mic = self._slider(self.cfg["mic_gain"], self.on_mic_gain)
        top.addWidget(self.s_mic)
        lbl = QLabel(tr("Sons"))
        lbl.setObjectName("muted")
        top.addWidget(lbl)
        self.s_master = self._slider(self.cfg["master"], self.on_master)
        top.addWidget(self.s_master)

        self.btn_mon = QPushButton(tr("🎧 Ouvir"))
        self.btn_mon.setCheckable(True)
        self.btn_mon.setChecked(self.cfg["monitor_on"])
        self.btn_mon.toggled.connect(self.on_monitor_toggle)
        top.addWidget(self.btn_mon)
        b = QPushButton()
        b.setIcon(QIcon(painted_icon(20, draw_cup)))
        b.setIconSize(QSize(20, 20))
        b.setFixedWidth(42)
        b.setToolTip(tr("Apoie o PadBox"))
        b.clicked.connect(lambda: self.open_coffee(False))
        top.addWidget(b)
        b = QPushButton("⚙")
        b.setToolTip(tr("Configurações de áudio"))
        b.clicked.connect(self.open_settings)
        top.addWidget(b)
        b = QPushButton(tr("+ Adicionar som"))
        b.setObjectName("accent")
        b.clicked.connect(self.add_dialog)
        top.addWidget(b)
        outer.addLayout(top)

        self.banner = QLabel()
        self.banner.setObjectName("banner")
        self.banner.setWordWrap(True)
        self.banner.setOpenExternalLinks(True)
        self.banner.hide()
        outer.addWidget(self.banner)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        container = QWidget()
        cv = QVBoxLayout(container)
        cv.setContentsMargins(0, 0, 0, 0)
        self.empty = QLabel(tr("Arraste arquivos de som para cá\nou clique em “+ Adicionar som”."))
        self.empty.setObjectName("muted")
        self.empty.setAlignment(Qt.AlignCenter)
        self.empty.setMinimumHeight(260)
        cv.addWidget(self.empty)
        gw = QWidget()
        self.grid = QGridLayout(gw)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(GAP)
        self.grid.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        cv.addWidget(gw)
        cv.addStretch()
        self.scroll.setWidget(container)
        outer.addWidget(self.scroll, 1)

        wrow = QHBoxLayout()
        wrow.setSpacing(GAP)
        self.wave = WaveformWidget()
        self.wave.trimChanged.connect(self.on_trim)
        self.wave.seekPlay.connect(self.on_seek)
        self.wave.dragStarted.connect(self.on_drag_start)
        wrow.addWidget(self.wave, 1)
        self.btn_play = SquareButton("play", tr("Tocar o som atual do início do trecho"))
        self.btn_play.clicked.connect(self.play_current)
        wrow.addWidget(self.btn_play)
        self.btn_stop = SquareButton("stop", tr("Parar tudo"))
        self.btn_stop.clicked.connect(self.engine.stop_all)
        wrow.addWidget(self.btn_stop)
        outer.addLayout(wrow)

        self.now = QLabel(tr("Nada tocando"))
        self.now.setObjectName("muted")
        outer.addWidget(self.now)

        self.engine.master = self.cfg["master"]
        self.engine.mic_gain = self.cfg["mic_gain"]
        self.engine.mic_muted = self.cfg["mic_muted"]
        self.engine.monitor_on = self.cfg["monitor_on"]

    # ----------------------------------------------------------- áudio
    def start_audio(self):
        ins, outs = audio_devices()
        mic_i = find_index(ins, self.cfg["mic"])
        cable = self.cfg["cable"]
        if cable == "":
            cable_i = next((i for i, n in outs if "CABLE Input" in n), None)
        elif cable == "__none__":
            cable_i = None
        else:
            cable_i = find_index(outs, cable)
        mon_i = find_index(outs, self.cfg["monitor"])
        errors = self.engine.start(mic_i, cable_i, mon_i)

        msgs = []
        if cable_i is None and cable != "__none__":
            msgs.append(tr("Cabo virtual não encontrado, então o PadBox toca só nos seus fones. "
                        "Instale o <a href='https://vb-audio.com/Cable/'>VB-Cable</a> e reinicie o PadBox."))
        msgs += [tr("Erro de áudio — {err}").format(err=e) for e in errors]
        self.banner.setText("<br>".join(msgs))
        self.banner.setVisible(bool(msgs))

    def open_coffee(self, auto=False):
        CoffeeDialog(self.cfg, auto, self).exec()

    def maybe_coffee(self):
        """Mostra a tela do café sozinha na 3ª abertura e, depois, a cada 25 (se não pediram para parar)."""
        n = int(self.cfg.get("launches", 0)) + 1
        self.cfg["launches"] = n
        save_config(self.cfg)
        if self.cfg.get("coffee_hide"):
            return
        if n == 3 or (n > 3 and n % 25 == 0):
            QTimer.singleShot(1500, lambda: self.open_coffee(True))

    def open_settings(self):
        dlg = SettingsDialog(self.cfg, self)
        ok = dlg.exec()
        if ok:
            lang_changed = dlg.values()["lang"] != LANG
            self.cfg.update(dlg.values())
            self.engine.monitor_on = self.cfg["monitor_on"]
            self.btn_mon.blockSignals(True)
            self.btn_mon.setChecked(self.cfg["monitor_on"])
            self.btn_mon.blockSignals(False)
            save_config(self.cfg)
            self.start_audio()
            if lang_changed:
                QMessageBox.information(self, "PadBox", tr("Reinicie o PadBox para aplicar o idioma."))
        self.register_hotkeys()

    def on_mic_toggle(self, on):
        self.cfg["mic_muted"] = not on
        self.engine.mic_muted = not on
        self.btn_mic.setText(tr("🎙️ Mic ligado") if on else tr("🔇 Mic mudo"))
        save_config(self.cfg)

    def on_mic_gain(self, v):
        self.cfg["mic_gain"] = v / 100
        self.engine.mic_gain = v / 100

    def on_master(self, v):
        self.cfg["master"] = v / 100
        self.engine.master = v / 100

    def on_monitor_toggle(self, on):
        self.cfg["monitor_on"] = on
        self.engine.monitor_on = on
        save_config(self.cfg)

    # --------------------------------------------------------- atalhos
    def register_hotkeys(self):
        mapping = {p["hotkey"]: p["id"] for p in self.cfg["pads"] if p.get("hotkey")}
        if self.cfg["stop_hotkey"]:
            mapping[self.cfg["stop_hotkey"]] = "__stop__"
        HK.configure(mapping, self.cfg.get("suppress", False))
        if HK.error:
            self.now.setText(tr("Atalhos globais indisponíveis: ") + HK.error)

    def on_trigger(self, pid):
        if pid == "__stop__":
            self.engine.stop_all()
        else:
            self.play_pad(pid)

    # ------------------------------------------------------------ pads
    def pad_by_id(self, pid):
        return next((p for p in self.cfg["pads"] if p["id"] == pid), None)

    def play_pad(self, pid, start=None):
        pad = self.pad_by_id(pid)
        if not pad:
            return
        try:
            data = self.engine.audio(SOUNDS / pad["file"])
        except Exception as e:
            self.now.setText(tr("Não consegui abrir o som de “{name}”: {err}").format(name=pad['name'], err=e))
            return
        s, e = pad.get("start", 0.0), pad.get("end", 1.0)
        if start is not None:  # tocar a partir de um ponto escolhido na waveform
            s = start
            if s >= e:
                e = 1.0
        self.engine.play(pid, data, pad.get("volume", 1.0), s, e)
        self.current = pid
        self.show_wave(pad, data)

    def play_current(self):
        if self.current:
            self.play_pad(self.current)
        elif self.cfg["pads"]:
            self.play_pad(self.cfg["pads"][0]["id"])

    def on_seek(self, frac):
        if self.current:
            self.play_pad(self.current, start=frac)

    def on_trim(self, start, end):
        pad = self.pad_by_id(self.current) if self.current else None
        if pad:
            pad["start"], pad["end"] = round(start, 5), round(end, 5)
            save_config(self.cfg)
            self.play_pad(self.current)   # ao soltar a alça, toca o trecho novo

    def on_drag_start(self):
        if self.current:                   # enquanto arrasta, o som para
            self.engine.stop_pad(self.current)

    def show_wave(self, pad, data=None):
        path = SOUNDS / pad["file"]
        try:
            if data is None:
                data = self.engine.audio(path)
            key = str(path)
            if key not in self.peaks:
                self.peaks[key] = compute_peaks(data)
            title = f"{pad.get('emoji', '')} {pad['name']}".strip()
            self.wave.set_wave(self.peaks[key], pad["color"], title, len(data) / SR,
                               pad.get("start", 0.0), pad.get("end", 1.0))
        except Exception:
            self.wave.clear()

    def rebuild(self):
        for w in self.widgets.values():
            w.setParent(None)
            w.deleteLater()
        self.widgets = {}
        self.order = []
        for pad in self.cfg["pads"]:
            w = PadWidget(pad)
            w.clicked.connect(self.play_pad)
            w.menu.connect(self.pad_menu)
            w.swapRequested.connect(self.swap_pads)
            self.widgets[pad["id"]] = w
            self.order.append(pad["id"])
        self.empty.setVisible(not self.order)
        self.relayout(force=True)
        cur = self.pad_by_id(self.current) if self.current else None
        if cur:
            self.show_wave(cur)
        else:
            self.current = None
            self.wave.clear()

    def relayout(self, force=False):
        cols = max(1, self.scroll.viewport().width() // (PAD + GAP))
        if cols == self.cols and not force:
            return
        self.cols = cols
        while self.grid.count():
            self.grid.takeAt(0)
        for i, pid in enumerate(self.order):
            self.grid.addWidget(self.widgets[pid], i // cols, i % cols)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.relayout()

    def pad_menu(self, pid, pos):
        m = QMenu(self)
        a_play = m.addAction(tr("▶  Tocar"))
        a_edit = m.addAction(tr("✏️  Editar"))
        m.addSeparator()
        a_left = m.addAction(tr("←  Mover para trás"))
        a_right = m.addAction(tr("→  Mover para frente"))
        m.addSeparator()
        a_del = m.addAction(tr("🗑  Remover"))
        act = m.exec(pos)
        if act == a_play:
            self.play_pad(pid)
        elif act == a_edit:
            self.edit_pad(pid)
        elif act == a_left:
            self.move_pad(pid, -1)
        elif act == a_right:
            self.move_pad(pid, 1)
        elif act == a_del:
            self.remove_pad(pid)

    def swap_pads(self, a, b):
        """Troca de lugar dois botões (chamado ao soltar um botão sobre outro)."""
        pads = self.cfg["pads"]
        ia = next((i for i, p in enumerate(pads) if p["id"] == a), None)
        ib = next((i for i, p in enumerate(pads) if p["id"] == b), None)
        if ia is None or ib is None or ia == ib:
            return
        pads[ia], pads[ib] = pads[ib], pads[ia]
        save_config(self.cfg)
        QTimer.singleShot(0, self.rebuild)   # depois que o arrastar terminar

    def move_pad(self, pid, d):
        pads = self.cfg["pads"]
        i = next(i for i, p in enumerate(pads) if p["id"] == pid)
        j = i + d
        if 0 <= j < len(pads):
            pads[i], pads[j] = pads[j], pads[i]
            save_config(self.cfg)
            self.rebuild()

    def remove_pad(self, pid):
        pad = self.pad_by_id(pid)
        if not pad:
            return
        if QMessageBox.question(self, tr("Remover"), tr("Remover “{name}”?").format(name=pad['name'])) != QMessageBox.Yes:
            return
        self.engine.stop_pad(pid)
        self.cfg["pads"] = [p for p in self.cfg["pads"] if p["id"] != pid]
        if not any(p["file"] == pad["file"] for p in self.cfg["pads"]):
            self.engine.forget(SOUNDS / pad["file"])
            (SOUNDS / pad["file"]).unlink(missing_ok=True)
        save_config(self.cfg)
        self.rebuild()
        self.register_hotkeys()

    def edit_pad(self, pid):
        pad = self.pad_by_id(pid)
        dlg = EditDialog(pad, self)
        ok = dlg.exec()
        if ok:
            new = dlg.result_pad()
            if dlg.new_src:
                dest = self.import_file(dlg.new_src)
                if dest:
                    new["file"] = dest.name
                    new["start"], new["end"] = 0.0, 1.0
            i = self.cfg["pads"].index(pad)
            self.cfg["pads"][i] = new
            save_config(self.cfg)
            self.rebuild()
        self.register_hotkeys()

    # ------------------------------------------------------- importar
    def import_file(self, src):
        src = Path(src)
        dest = SOUNDS / f"{uuid.uuid4().hex[:8]}_{src.name}"
        try:
            shutil.copy2(src, dest)
            self.engine.audio(dest)  # valida se dá pra ler
        except Exception as e:
            dest.unlink(missing_ok=True)
            self.now.setText(tr("Não consegui importar “{name}”: {err}").format(name=src.name, err=e))
            return None
        return dest

    def add_files(self, paths):
        added = 0
        for path in paths:
            dest = self.import_file(path)
            if not dest:
                continue
            n = len(self.cfg["pads"])
            self.cfg["pads"].append({
                "id": uuid.uuid4().hex[:10], "name": Path(path).stem[:24], "emoji": "🔊",
                "color": PALETTE[n % len(PALETTE)], "file": dest.name, "hotkey": "", "volume": 1.0,
            })
            added += 1
        if added:
            save_config(self.cfg)
            self.rebuild()

    def add_dialog(self):
        exts = " ".join(f"*{e}" for e in sorted(AUDIO_EXT))
        paths, _ = QFileDialog.getOpenFileNames(self, tr("Adicionar sons"), "", f"{tr('Áudio')} ({exts})")
        if paths:
            self.add_files(paths)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        paths = [u.toLocalFile() for u in e.mimeData().urls()]
        self.add_files([p for p in paths if Path(p).suffix.lower() in AUDIO_EXT])

    # ----------------------------------------------------------- tick
    def tick(self):
        st = self.engine.state()
        for pid, w in self.widgets.items():
            v = st.get(pid)
            w.set_progress(v[1] if v else None)
        cur = st.get(self.current)
        self.wave.set_progress(cur[0] if cur else None)
        if st:
            names = []
            for pid in st:
                p = self.pad_by_id(pid)
                if p:
                    names.append(f"{p.get('emoji', '')} {p['name']}".strip())
            text = tr("▶  Tocando: ") + "   ".join(names)
        else:
            text = tr("Nada tocando")
        if text != self._now_text and (st or self._now_text is not None):
            self._now_text = text
            self.now.setText(text)

    def closeEvent(self, e):
        save_config(self.cfg)
        self.engine.stop()
        HK.stop()
        super().closeEvent(e)


def main():
    global TITLE_FAMILY, LANG

    def hook(t, v, tb):
        DATA.mkdir(parents=True, exist_ok=True)
        (DATA / "erro.log").write_text("".join(traceback.format_exception(t, v, tb)), "utf-8")
        sys.__excepthook__(t, v, tb)

    sys.excepthook = hook
    if sys.platform == "win32":
        try:  # faz a barra de tarefas usar o ícone do PadBox (e não o do Python)
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("PadBox.Soundboard")
        except Exception:
            pass
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    cfg0 = load_config()
    before = dict(cfg0)
    LANG = detect_lang(cfg0)
    cfg0["lang"] = LANG
    if cfg0 != before:                  # guarda o idioma (do instalador ou do sistema)
        save_config(cfg0)
    fid = QFontDatabase.addApplicationFont(str(ASSETS / "Anton-Regular.ttf"))
    if fid >= 0 and QFontDatabase.applicationFontFamilies(fid):
        TITLE_FAMILY = QFontDatabase.applicationFontFamilies(fid)[0]
    if (ASSETS / "padbox.png").exists():
        app.setWindowIcon(QIcon(str(ASSETS / "padbox.png")))
    pal = QPalette()
    pal.setColor(QPalette.Window, QColor("#14161b"))
    pal.setColor(QPalette.WindowText, QColor("#e7e9ee"))
    pal.setColor(QPalette.Base, QColor("#1d2028"))
    pal.setColor(QPalette.Text, QColor("#e7e9ee"))
    pal.setColor(QPalette.Link, QColor("#ffb4bd"))
    pal.setColor(QPalette.Button, QColor("#1d2028"))
    pal.setColor(QPalette.ButtonText, QColor("#e7e9ee"))
    app.setPalette(pal)
    app.setStyleSheet(STYLE)
    win = Main()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
