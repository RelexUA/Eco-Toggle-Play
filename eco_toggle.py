"""Eco Toggle: один клик в трее переключает ПК между ECO и PERFORMANCE.

ECO:         60 Гц  + план Power saver           + следующий профиль в NV UV Play
PERFORMANCE: 240 Гц + план Ultimate Performance  + следующий профиль в NV UV Play

Установка: pip install pystray pillow
Запуск без консоли: pythonw eco_toggle.py
"""
import ctypes
import math
import os
import subprocess
import sys
import threading
import time
from ctypes import wintypes

import pystray
from PIL import Image, ImageDraw

# ---------------- НАСТРОЙКИ ----------------
ECO_HZ = 60
PERF_HZ = 240
GUID_SAVER = "a1841308-3541-4fab-bc81-f71556f20b4a"
GUID_ULTIMATE = "e9a42b02-d5df-448d-aa00-03f14749eb61"
PLAY_EXE = "NV-UV-Play.exe"
PLAY_TITLE_RE = r"UV.*Play"  # заголовок главного окна
PLAY_SKIP_RE = r"GDI|Hidden|\.NET|SystemResource|MediaContext|Broadcast"
PLAY_PATH = r""  # необязательно, обычно пусто: путь к Play находится сам (если вписываете, то только в r"...")
ECO_PROFILE_SLOT = 1  # слот, в котором лежит eco-профиль
# --------------------------------------------

user32 = ctypes.windll.user32
NOWIN = 0x08000000  # CREATE_NO_WINDOW


DEBUG_STATE = {"on": "--debug" in sys.argv}  # по умолчанию ничего не пишется на диск; включается в меню трея
if getattr(sys, "frozen", False):
    _LOG_DIR = os.path.join(os.environ.get("LOCALAPPDATA", "."), "EcoToggle")
else:
    _LOG_DIR = os.path.dirname(os.path.abspath(__file__))
DEBUG_LOG = os.path.join(_LOG_DIR, "debug.log")


def dbg(*parts):
    if not DEBUG_STATE["on"]:
        return
    line = time.strftime("%H:%M:%S ") + " ".join(str(p) for p in parts)
    try:
        print(line, flush=True)
    except Exception:
        pass
    try:
        os.makedirs(_LOG_DIR, exist_ok=True)
        with open(DEBUG_LOG, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError:
        pass


class DEVMODEW(ctypes.Structure):
    _fields_ = [
        ("dmDeviceName", wintypes.WCHAR * 32), ("dmSpecVersion", wintypes.WORD),
        ("dmDriverVersion", wintypes.WORD), ("dmSize", wintypes.WORD),
        ("dmDriverExtra", wintypes.WORD), ("dmFields", wintypes.DWORD),
        ("dmPositionX", ctypes.c_long), ("dmPositionY", ctypes.c_long),
        ("dmDisplayOrientation", wintypes.DWORD), ("dmDisplayFixedOutput", wintypes.DWORD),
        ("dmColor", ctypes.c_short), ("dmDuplex", ctypes.c_short),
        ("dmYResolution", ctypes.c_short), ("dmTTOption", ctypes.c_short),
        ("dmCollate", ctypes.c_short), ("dmFormName", wintypes.WCHAR * 32),
        ("dmLogPixels", wintypes.WORD), ("dmBitsPerPel", wintypes.DWORD),
        ("dmPelsWidth", wintypes.DWORD), ("dmPelsHeight", wintypes.DWORD),
        ("dmDisplayFlags", wintypes.DWORD), ("dmDisplayFrequency", wintypes.DWORD),
        ("dmICMMethod", wintypes.DWORD), ("dmICMIntent", wintypes.DWORD),
        ("dmMediaType", wintypes.DWORD), ("dmDitherType", wintypes.DWORD),
        ("dmReserved1", wintypes.DWORD), ("dmReserved2", wintypes.DWORD),
        ("dmPanningWidth", wintypes.DWORD), ("dmPanningHeight", wintypes.DWORD),
    ]


def _mode():
    dm = DEVMODEW()
    dm.dmSize = ctypes.sizeof(DEVMODEW)
    user32.EnumDisplaySettingsW(None, -1, ctypes.byref(dm))  # -1 = текущий режим
    return dm


def current_hz():
    return _mode().dmDisplayFrequency


def _set_hz_legacy(hz):
    dm = _mode()
    dm.dmDisplayFrequency = hz
    dm.dmFields = 0x5C0000  # ширина|высота|биты|частота, как в настройках Windows
    user32.ChangeDisplaySettingsExW(None, ctypes.byref(dm), None, 1, None)  # 1 = сохранить


class _LUID(ctypes.Structure):
    _fields_ = [("lo", wintypes.DWORD), ("hi", ctypes.c_long)]


class _RAT(ctypes.Structure):
    _fields_ = [("n", wintypes.UINT), ("d", wintypes.UINT)]


class _SRC(ctypes.Structure):
    _fields_ = [("adapter", _LUID), ("id", wintypes.UINT), ("modeIdx", wintypes.UINT), ("flags", wintypes.UINT)]


class _TGT(ctypes.Structure):
    _fields_ = [("adapter", _LUID), ("id", wintypes.UINT), ("modeIdx", wintypes.UINT),
                ("tech", wintypes.UINT), ("rot", wintypes.UINT), ("scaling", wintypes.UINT),
                ("rate", _RAT), ("order", wintypes.UINT), ("avail", wintypes.BOOL), ("flags", wintypes.UINT)]


class _PATH(ctypes.Structure):
    _fields_ = [("src", _SRC), ("tgt", _TGT), ("flags", wintypes.UINT)]


class _MODE(ctypes.Structure):
    _fields_ = [("type", wintypes.UINT), ("id", wintypes.UINT), ("adapter", _LUID), ("data", ctypes.c_ubyte * 48)]


def _set_hz_ccd(hz):
    """Смена частоты как в настройках Windows (SetDisplayConfig), часто без чёрного экрана."""
    import struct
    npth, nmod = wintypes.UINT(), wintypes.UINT()
    if user32.GetDisplayConfigBufferSizes(2, ctypes.byref(npth), ctypes.byref(nmod)):  # 2 = только активные
        return "sizes"
    paths, modes = (_PATH * npth.value)(), (_MODE * nmod.value)()
    r = user32.QueryDisplayConfig(2, ctypes.byref(npth), paths, ctypes.byref(nmod), modes, None)
    if r:
        return f"query={r}"
    for p in paths[:npth.value]:
        if p.src.modeIdx < nmod.value:  # только основной монитор: позиция источника (0, 0)
            x, y = struct.unpack_from("ii", bytes(modes[p.src.modeIdx].data), 12)
            if (x, y) != (0, 0):
                continue
        p.tgt.modeIdx = 0xFFFFFFFF  # пусть система сама подберёт тайминг
        p.tgt.rate = _RAT(hz * 1000, 1000)
    # APPLY | USE_SUPPLIED_DISPLAY_CONFIG | ALLOW_CHANGES | SAVE_TO_DATABASE
    return user32.SetDisplayConfig(npth, paths, nmod, modes, 0x80 | 0x20 | 0x400 | 0x200)


def set_hz(hz):
    try:
        r = _set_hz_ccd(hz)
    except Exception as e:
        r = repr(e)
    time.sleep(0.8)
    if current_hz() == hz:
        return f"ccd ok ({r})"
    _set_hz_legacy(hz)
    return f"запасной способ (ccd={r})"


def _powercfg(*a):
    r = subprocess.run(["powercfg", *a], creationflags=NOWIN, capture_output=True)
    return r.returncode, r.stdout.decode("oem", "ignore")


def _find_scheme(pattern):
    import re
    _, out = _powercfg("/list")
    for m in re.finditer(r"([0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12})\s+\((.*?)\)", out, re.I):
        if re.search(pattern, m.group(1) + m.group(2), re.I):
            return m.group(1)


def set_power(eco):
    if eco:
        return _powercfg("/setactive", GUID_SAVER)[0]
    guid = _find_scheme(r"e9a42b02|ultimate|максимал")
    if not guid:  # плана нет в списке: создать копию Ultimate Performance
        import re
        _, out = _powercfg("-duplicatescheme", GUID_ULTIMATE)
        m = re.search(r"[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}", out, re.I)
        guid = m.group(0) if m else None
    return (guid, _powercfg("/setactive", guid)[0]) if guid else "план не найден"


def _title(h):
    n = user32.GetWindowTextLengthW(h)
    buf = ctypes.create_unicode_buffer(n + 1)
    user32.GetWindowTextW(h, buf, n + 1)
    return buf.value


_k32 = ctypes.WinDLL("kernel32", use_last_error=True)
_k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
_k32.OpenProcess.restype = wintypes.HANDLE
_k32.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
_k32.CloseHandle.argtypes = [wintypes.HANDLE]
_PATH_CACHE = os.path.join(os.environ.get("LOCALAPPDATA", "."), "EcoToggle", "play_path.txt")


def _exe_of_pid(pid):
    h = _k32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return None
    try:
        buf, n = ctypes.create_unicode_buffer(2048), wintypes.DWORD(2048)
        return buf.value if _k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n)) else None
    finally:
        _k32.CloseHandle(h)


def _exe_by_window():
    """Главное окно Play существует и в трее, по нему находим процесс и путь к exe."""
    import re
    found = []

    def cb(h, _):
        t = _title(h)
        if re.search(PLAY_TITLE_RE, t) and not re.search(PLAY_SKIP_RE, t):
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(h, ctypes.byref(pid))
            p = _exe_of_pid(pid.value)
            if p and p.lower().endswith(PLAY_EXE.lower()):
                found.append(p)
        return not found

    user32.EnumWindows(ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)(cb), 0)
    return found[0] if found else None


def _exe_by_powershell():
    """Запасной способ: WMI отдаёт путь даже для процессов с повышенными правами."""
    cmd = ("[Console]::OutputEncoding=[Text.Encoding]::UTF8;"
           f"(Get-CimInstance Win32_Process -Filter \"Name='{PLAY_EXE}'\" | Select-Object -First 1).ExecutablePath")
    r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", cmd],
                       creationflags=NOWIN, capture_output=True, timeout=20)
    return r.stdout.decode("utf-8", "ignore").strip() or None


def _exe_from_autorun():
    """Если у Play включён автозапуск Windows, путь лежит в реестре."""
    import re
    import winreg
    for root in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        try:
            with winreg.OpenKey(root, r"Software\Microsoft\Windows\CurrentVersion\Run") as k:
                for i in range(winreg.QueryInfoKey(k)[1]):
                    data = str(winreg.EnumValue(k, i)[1])
                    m = re.search(r'([A-Za-z]:\\[^"]*?' + re.escape(PLAY_EXE) + ")", data, re.I)
                    if m:
                        return m.group(1)
        except OSError:
            pass
    return None


def _find_play_exe():
    """Путь к NV-UV-Play.exe без ручной настройки: окно, запомненный путь, PLAY_PATH, WMI, автозапуск."""
    def cached():
        try:
            with open(_PATH_CACHE, encoding="utf-8") as f:
                return f.read().strip()
        except OSError:
            return None

    for name, fn in (("окно", _exe_by_window), ("запомненный путь", cached), ("PLAY_PATH", lambda: PLAY_PATH),
                     ("WMI", _exe_by_powershell), ("автозапуск", _exe_from_autorun)):
        try:
            p = fn()
        except Exception as e:
            dbg("  поиск Play:", name, "ошибка", repr(e))
            continue
        ok = bool(p) and os.path.isfile(p)
        dbg("  поиск Play:", name, "->", p if ok else "не найден")
        if ok:
            try:  # запомнить: в следующий раз Play может быть закрыт
                os.makedirs(os.path.dirname(_PATH_CACHE), exist_ok=True)
                with open(_PATH_CACHE, "w", encoding="utf-8") as f:
                    f.write(p)
            except OSError:
                pass
            return p
    return None


def play_command(*args):
    """Команда для работающего Play (он остаётся в трее): --profile N или --restore-default."""
    exe = _find_play_exe()
    if not exe:
        return "Play не найден: запустите NV-UV-Play один раз, дальше путь запомнится сам"
    r = subprocess.run([exe, *args], cwd=os.path.dirname(exe), creationflags=NOWIN,
                       capture_output=True, timeout=15)
    return f"{' '.join(args)} -> код {r.returncode}"


def _leaf(a, b, w):
    (ax, ay), (bx, by) = a, b
    dx, dy = bx - ax, by - ay
    ln = math.hypot(dx, dy)
    nx, ny = -dy / ln, dx / ln
    l, r = [], []
    for i in range(31):
        t = i / 30
        k = math.sin(math.pi * t) ** 0.8 * w / 2
        l.append((ax + dx * t + nx * k, ay + dy * t + ny * k))
        r.append((ax + dx * t - nx * k, ay + dy * t - ny * k))
    return l + r[::-1]


def make_icon(eco):
    """Tray icon in the same style as the app icon: green leaf = ECO, orange bolt = PERFORMANCE."""
    s = 256
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((8, 8, 248, 248), radius=70, fill=(40, 200, 120, 255) if eco else (255, 120, 55, 255))
    if eco:
        d.polygon(_leaf((62, 198), (196, 58), 118), fill=(255, 255, 255, 255))
    else:
        bolt = [(36, 8), (16, 36), (30, 36), (26, 58), (48, 26), (34, 26)]
        d.polygon([(128 + (x - 32) * 3.5, 128 + (y - 33) * 3.5) for x, y in bolt], fill=(255, 255, 255, 255))
    return img.resize((64, 64), Image.LANCZOS)


_mutex = ctypes.WinDLL("kernel32", use_last_error=True).CreateMutexW(None, False, "EcoToggleSingleInstance")
if ctypes.get_last_error() == 183:  # уже запущена
    dbg("EXIT: another copy is already running (close it from the tray first)")
    raise SystemExit

state = {"eco": current_hz() <= ECO_HZ}
busy = threading.Lock()


def refresh(icon):
    icon.icon = make_icon(state["eco"])
    icon.title = "ECO: 60 Гц" if state["eco"] else "PERFORMANCE: 240 Гц"


def step(name, fn):
    try:
        dbg(name, "ok", fn())
    except Exception:
        import traceback
        dbg(name, "ERROR", traceback.format_exc())  # ошибка одного шага не мешает остальным


def toggle(icon, item=None):
    if not busy.acquire(blocking=False):
        return
    try:
        state["eco"] = not state["eco"]
        eco = state["eco"]
        dbg("toggle ->", "ECO" if eco else "PERFORMANCE")
        step("power", lambda: set_power(eco))
        step("play", lambda: play_command("--profile", str(ECO_PROFILE_SLOT)) if eco else play_command("--restore-default"))
        step("hz", lambda: set_hz(ECO_HZ if eco else PERF_HZ))
        refresh(icon)
    finally:
        busy.release()


def toggle_debug(icon, item):
    DEBUG_STATE["on"] = not DEBUG_STATE["on"]
    dbg("журнал отладки включён, файл:", DEBUG_LOG)


def quit_app(icon, item):
    icon.stop()


menu = pystray.Menu(
    pystray.MenuItem("Переключить", toggle, default=True),  # левый клик
    pystray.MenuItem("Журнал отладки", toggle_debug, checked=lambda item: DEBUG_STATE["on"]),
    pystray.MenuItem("Выход", quit_app),
)
tray = pystray.Icon("eco_toggle", make_icon(state["eco"]), "Eco Toggle", menu)
refresh(tray)
dbg("started, log:", DEBUG_LOG)
tray.run()
