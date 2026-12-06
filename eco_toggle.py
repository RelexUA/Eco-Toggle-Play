"""Eco Toggle: один клик в трее переключает ПК между ECO и PERFORMANCE.

ECO:         60 Гц  + план Power saver           + следующий профиль в NV UV Play
PERFORMANCE: 240 Гц + план Ultimate Performance  + следующий профиль в NV UV Play

Установка: pip install pystray pillow
Запуск без консоли: pythonw eco_toggle.py
"""
import ctypes
import math
import subprocess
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
# Горячая клавиша "Next profile" из настроек NV UV Play: Ctrl + Left Alt + Page Down
# В Play должны быть заняты ровно 2 слота (обычный и eco), тогда Next просто переключает их.
VK_CTRL, VK_LALT, VK_NEXT = 0x11, 0xA4, 0x22
PLAY_EXE = "NV-UV-Play.exe"
PLAY_TITLE_RE = r"UV.*Play"  # заголовок главного окна
PLAY_SKIP_RE = r"GDI|Hidden|\.NET|SystemResource|MediaContext|Broadcast"
ECO_BUTTON_RE = r"Slot 1"
STOCK_BUTTON_RE = r"Restore default"
# --------------------------------------------

user32 = ctypes.windll.user32
NOWIN = 0x08000000  # CREATE_NO_WINDOW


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


def press_next_profile():
    keys = [(VK_CTRL, 0), (VK_LALT, 0), (VK_NEXT, 1)]  # 1 = extended key
    for vk, ext in keys:
        user32.keybd_event(vk, 0, ext, 0)
        time.sleep(0.03)
    for vk, ext in reversed(keys):
        user32.keybd_event(vk, 0, ext | 2, 0)
        time.sleep(0.03)


def _title(h):
    n = user32.GetWindowTextLengthW(h)
    buf = ctypes.create_unicode_buffer(n + 1)
    user32.GetWindowTextW(h, buf, n + 1)
    return buf.value


def _pid_of(hwnd):
    p = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(p))
    return p.value


def _play_hwnds(pid):
    """Только главное окно Play (по заголовку), без служебных окон процесса."""
    import re
    found = []

    def cb(h, _):
        t = _title(h)
        if _pid_of(h) == pid and re.search(PLAY_TITLE_RE, t) and not re.search(PLAY_SKIP_RE, t):
            found.append(h)
        return True

    user32.EnumWindows(ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)(cb), 0)
    return found


def _play_buttons(hwnds):
    from pywinauto import Desktop
    for h in hwnds:
        w = Desktop(backend="uia").window(handle=h).wrapper_object()
        yield from w.descendants(control_type="Button")


def click_play_button(regex):
    """Нажимает кнопку в окне Play. Если окно спрятано в трей, на миг показывает его
    (свёрнутым или за краем экрана), нажимает и прячет обратно."""
    import re
    from pywinauto import Application
    app = Application(backend="uia").connect(path=PLAY_EXE, timeout=3)
    hw = _play_hwnds(app.process)
    hidden = [h for h in hw if not user32.IsWindowVisible(h)]
    seen = []

    def try_click():
        for _ in range(5):
            seen.clear()
            for b in _play_buttons(hw):
                t = b.window_text() or ""
                seen.append(t)
                if re.search(regex, t, re.I):
                    b.invoke()
                    return True
            time.sleep(0.3)
        return False

    rects = {}
    ok = try_click() if not hidden else False
    if hidden and not ok:  # способ 1: показать свёрнутым без фокуса
        for h in hidden:
            user32.ShowWindow(h, 7)  # SW_SHOWMINNOACTIVE
        ok = try_click()
    if hidden and not ok:  # способ 2: показать за пределами экрана
        for h in hidden:
            r = wintypes.RECT()
            user32.GetWindowRect(h, ctypes.byref(r))
            rects[h] = (r.left, r.top)
            user32.SetWindowPos(h, 0, -32000, -32000, 0, 0, 0x15)  # NOSIZE|NOZORDER|NOACTIVATE
            user32.ShowWindow(h, 4)  # SW_SHOWNOACTIVATE
        ok = try_click()
    if hidden and not ok:  # способ 3: показать обычным окном на секунду
        for h in hidden:
            if h in rects:
                user32.SetWindowPos(h, 0, *rects[h], 0, 0, 0x15)
            user32.ShowWindow(h, 9)  # SW_RESTORE
        ok = try_click()
    time.sleep(0.2)
    for h in hidden:
        user32.ShowWindow(h, 0)  # SW_HIDE, обратно в трей
        if h in rects:
            user32.SetWindowPos(h, 0, *rects[h], 0, 0, 0x15)
    return f"clicked={ok} окон={len(hw)} скрытых={len(hidden)} заголовки={[_title(h) for h in hw]} кнопки={seen[:12]}"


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


if "--dump" in __import__("sys").argv:  # показать названия всех кнопок в окне Play
    from pywinauto import Application
    _app = Application(backend="uia").connect(path=PLAY_EXE)
    for b in _play_buttons(_play_hwnds(_app.process)):
        print(repr(b.window_text()))
    raise SystemExit

_mutex = ctypes.WinDLL("kernel32", use_last_error=True).CreateMutexW(None, False, "EcoToggleSingleInstance")
if ctypes.get_last_error() == 183:  # уже запущена
    raise SystemExit

state = {"eco": current_hz() <= ECO_HZ}
busy = threading.Lock()


def refresh(icon):
    icon.icon = make_icon(state["eco"])
    icon.title = "ECO: 60 Гц" if state["eco"] else "PERFORMANCE: 240 Гц"


def step(name, fn):
    try:
        fn()
    except Exception:
        pass  # логирование отключено: ошибка одного шага не мешает остальным


def toggle(icon, item=None):
    if not busy.acquire(blocking=False):
        return
    try:
        state["eco"] = not state["eco"]
        eco = state["eco"]
        step("power", lambda: set_power(eco))
        step("play", lambda: click_play_button(ECO_BUTTON_RE if eco else STOCK_BUTTON_RE))
        step("hz", lambda: set_hz(ECO_HZ if eco else PERF_HZ))
        refresh(icon)
    finally:
        busy.release()


def quit_app(icon, item):
    icon.stop()


menu = pystray.Menu(
    pystray.MenuItem("Переключить", toggle, default=True),  # левый клик
    pystray.MenuItem("Выход", quit_app),
)
tray = pystray.Icon("eco_toggle", make_icon(state["eco"]), "Eco Toggle", menu)
refresh(tray)
tray.run()
