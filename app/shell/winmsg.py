"""A hidden Win32 window on its own thread: the notification-area icon and the
global hotkey.

Both need a window procedure and a message loop, and Windows delivers a hotkey
only to the thread that registered it -- neither fits inside Tk's event loop.
So this runs its own loop and calls back into the agent, which marshals the
work onto the Tk thread.
"""

from __future__ import annotations

import ctypes
import threading
from ctypes import wintypes
from pathlib import Path

from app.shell import hotkeys

user32 = ctypes.WinDLL("user32", use_last_error=True)
shell32 = ctypes.WinDLL("shell32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

LRESULT = ctypes.c_ssize_t
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)

WM_DESTROY, WM_CLOSE, WM_COMMAND, WM_HOTKEY = 0x0002, 0x0010, 0x0111, 0x0312
WM_LBUTTONUP, WM_RBUTTONUP, WM_NULL = 0x0202, 0x0205, 0x0000
WM_APP = 0x8000
WM_TRAY = WM_APP + 1        # the tray icon's callback message
WM_SET_HOTKEY = WM_APP + 2  # "(re)register the hotkey", posted from another thread
WM_QUIT_AGENT = WM_APP + 3

NIM_ADD, NIM_MODIFY, NIM_DELETE = 0, 1, 2
NIF_MESSAGE, NIF_ICON, NIF_TIP = 0x01, 0x02, 0x04
IMAGE_ICON, LR_LOADFROMFILE, LR_DEFAULTSIZE = 1, 0x0010, 0x0040
MF_STRING, MF_SEPARATOR = 0x0000, 0x0800
TPM_RIGHTBUTTON, TPM_RETURNCMD, TPM_NONOTIFY = 0x0002, 0x0100, 0x0080
HOTKEY_ID = 1
_class_serial = 0

# ctypes guesses C int for every untyped argument, which truncates the 64-bit
# handles these calls take, so each one used here is declared in full.
HMENU, HICON, HWND_, LPVOID = wintypes.HMENU, wintypes.HICON, wintypes.HWND, wintypes.LPVOID
user32.DefWindowProcW.restype = LRESULT
user32.DefWindowProcW.argtypes = [HWND_, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.RegisterClassW.restype = wintypes.ATOM
user32.RegisterClassW.argtypes = [LPVOID]
user32.CreateWindowExW.restype = HWND_
user32.CreateWindowExW.argtypes = [
    wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
    ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
    HWND_, HMENU, wintypes.HINSTANCE, LPVOID]
user32.DestroyWindow.argtypes = [HWND_]
user32.LoadImageW.restype = wintypes.HANDLE
user32.LoadImageW.argtypes = [
    wintypes.HINSTANCE, wintypes.LPCWSTR, wintypes.UINT, ctypes.c_int, ctypes.c_int, wintypes.UINT]
user32.CreatePopupMenu.restype = HMENU
user32.AppendMenuW.argtypes = [HMENU, wintypes.UINT, ctypes.c_size_t, wintypes.LPCWSTR]
user32.TrackPopupMenu.restype = ctypes.c_int
user32.TrackPopupMenu.argtypes = [
    HMENU, wintypes.UINT, ctypes.c_int, ctypes.c_int, ctypes.c_int, HWND_, LPVOID]
user32.DestroyMenu.argtypes = [HMENU]
user32.PostMessageW.argtypes = [HWND_, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.SetForegroundWindow.argtypes = [HWND_]
user32.GetMessageW.argtypes = [LPVOID, HWND_, wintypes.UINT, wintypes.UINT]
user32.RegisterHotKey.argtypes = [HWND_, ctypes.c_int, wintypes.UINT, wintypes.UINT]
user32.UnregisterHotKey.argtypes = [HWND_, ctypes.c_int]
shell32.Shell_NotifyIconW.argtypes = [wintypes.DWORD, LPVOID]
shell32.Shell_NotifyIconW.restype = wintypes.BOOL
kernel32.GetModuleHandleW.restype = wintypes.HMODULE
kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]


class NOTIFYICONDATAW(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD), ("hWnd", wintypes.HWND), ("uID", wintypes.UINT),
        ("uFlags", wintypes.UINT), ("uCallbackMessage", wintypes.UINT), ("hIcon", wintypes.HICON),
        ("szTip", wintypes.WCHAR * 128), ("dwState", wintypes.DWORD), ("dwStateMask", wintypes.DWORD),
        ("szInfo", wintypes.WCHAR * 256), ("uVersion", wintypes.UINT),
        ("szInfoTitle", wintypes.WCHAR * 64), ("dwInfoFlags", wintypes.DWORD),
        ("guidItem", ctypes.c_byte * 16), ("hBalloonIcon", wintypes.HICON),
    ]


class WNDCLASSW(ctypes.Structure):
    _fields_ = [
        ("style", wintypes.UINT), ("lpfnWndProc", WNDPROC), ("cbClsExtra", ctypes.c_int),
        ("cbWndExtra", ctypes.c_int), ("hInstance", wintypes.HINSTANCE), ("hIcon", wintypes.HICON),
        ("hCursor", wintypes.HANDLE), ("hbrBackground", wintypes.HBRUSH),
        ("lpszMenuName", wintypes.LPCWSTR), ("lpszClassName", wintypes.LPCWSTR),
    ]


class TrayAgent:
    """Owns the hidden window for the whole life of the background process.

    `menu` is a list of (command, label) pairs; `on_command` is called with the
    command string, `on_hotkey` with nothing. Both run on the message thread.
    """

    def __init__(self, icon: Path, tip: str, menu: list[tuple[str, str]], on_command, on_hotkey):
        self._icon_path = icon
        self._tip = tip[:127]
        self._menu = menu
        self._on_command = on_command
        self._on_hotkey = on_hotkey
        self._hwnd = None
        self._hicon = None
        self._wndproc = WNDPROC(self._handle)  # a reference must outlive the window
        self._ready = threading.Event()
        self._pending_combo: str | None = None
        self._hotkey_result: bool | None = None
        self._hotkey_done = threading.Event()
        self._taskbar_created = user32.RegisterWindowMessageW("TaskbarCreated")
        self._thread = threading.Thread(target=self._run, name="triton-tray", daemon=True)

    # ------------------------------------------------------------- public
    def start(self, timeout: float = 5.0) -> bool:
        self._thread.start()
        return self._ready.wait(timeout) and self._hwnd is not None

    def set_hotkey(self, combo: str | None, timeout: float = 3.0) -> bool:
        """Register (or with None, clear) the global hotkey. False if Windows
        refused it, which in practice means another app owns that combination."""
        if self._hwnd is None:
            return False
        self._pending_combo = combo
        self._hotkey_done.clear()
        user32.PostMessageW(self._hwnd, WM_SET_HOTKEY, 0, 0)
        if not self._hotkey_done.wait(timeout):
            return False
        return bool(self._hotkey_result)

    def stop(self) -> None:
        if self._hwnd is not None:
            user32.PostMessageW(self._hwnd, WM_QUIT_AGENT, 0, 0)

    # ------------------------------------------------------- message thread
    def _run(self) -> None:
        try:
            self._create_window()
            self._add_icon()
        finally:
            self._ready.set()
        if self._hwnd is None:
            return
        msg = wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))

    def _create_window(self) -> None:
        global _class_serial
        _class_serial += 1
        # the window procedure belongs to the class, not the window, so sharing one
        # class name would send a second agent's messages to the first one's handler
        name = f"TritonTrayWindow{_class_serial}"
        cls = WNDCLASSW()
        cls.lpfnWndProc = self._wndproc
        cls.hInstance = kernel32.GetModuleHandleW(None)
        cls.lpszClassName = name
        if not user32.RegisterClassW(ctypes.byref(cls)):
            return
        self._hwnd = user32.CreateWindowExW(
            0, name, "Triton", 0, 0, 0, 0, 0, None, None, cls.hInstance, None)

    def _icon_handle(self):
        if self._hicon is None and self._icon_path.exists():
            self._hicon = user32.LoadImageW(
                None, str(self._icon_path), IMAGE_ICON, 0, 0, LR_LOADFROMFILE | LR_DEFAULTSIZE)
        return self._hicon

    def _notify_data(self) -> NOTIFYICONDATAW:
        data = NOTIFYICONDATAW()
        data.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
        data.hWnd = self._hwnd
        data.uID = 1
        data.uFlags = NIF_MESSAGE | NIF_ICON | NIF_TIP
        data.uCallbackMessage = WM_TRAY
        data.hIcon = self._icon_handle() or 0
        data.szTip = self._tip
        return data

    def _add_icon(self) -> None:
        if self._hwnd:
            shell32.Shell_NotifyIconW(NIM_ADD, ctypes.byref(self._notify_data()))

    def _remove_icon(self) -> None:
        if self._hwnd:
            shell32.Shell_NotifyIconW(NIM_DELETE, ctypes.byref(self._notify_data()))

    def _show_menu(self) -> None:
        menu = user32.CreatePopupMenu()
        for index, (_command, label) in enumerate(self._menu, start=1):
            user32.AppendMenuW(menu, MF_SEPARATOR if label is None else MF_STRING, index, label)
        point = wintypes.POINT()
        user32.GetCursorPos(ctypes.byref(point))
        # the menu only closes on click-away while its owner is in front
        user32.SetForegroundWindow(self._hwnd)
        chosen = user32.TrackPopupMenu(
            menu, TPM_RIGHTBUTTON | TPM_RETURNCMD | TPM_NONOTIFY, point.x, point.y, 0, self._hwnd, None)
        user32.PostMessageW(self._hwnd, WM_NULL, 0, 0)
        user32.DestroyMenu(menu)
        if 1 <= chosen <= len(self._menu):
            self._on_command(self._menu[chosen - 1][0])

    def _apply_hotkey(self) -> None:
        user32.UnregisterHotKey(self._hwnd, HOTKEY_ID)
        combo = self._pending_combo
        parsed = hotkeys.parse(combo) if combo else None
        if parsed is None:
            self._hotkey_result = combo is None  # clearing it always succeeds
        else:
            mods, vk = parsed
            self._hotkey_result = bool(user32.RegisterHotKey(self._hwnd, HOTKEY_ID, mods, vk))
        self._hotkey_done.set()

    def _handle(self, hwnd, msg, wparam, lparam):
        if msg == WM_TRAY:
            if lparam in (WM_LBUTTONUP,):
                self._on_command("quick")
            elif lparam == WM_RBUTTONUP:
                self._show_menu()
            return 0
        if msg == WM_HOTKEY:
            self._on_hotkey()
            return 0
        if msg == WM_SET_HOTKEY:
            self._apply_hotkey()
            return 0
        if msg == WM_QUIT_AGENT or msg == WM_CLOSE:
            user32.UnregisterHotKey(hwnd, HOTKEY_ID)
            self._remove_icon()
            user32.DestroyWindow(hwnd)
            return 0
        if msg == WM_DESTROY:
            user32.PostQuitMessage(0)
            return 0
        if msg == self._taskbar_created:
            self._add_icon()  # Explorer restarted and dropped every tray icon
            return 0
        return user32.DefWindowProcW(hwnd, msg, wparam, lparam)


class _MONITORINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]


user32.MonitorFromPoint.restype = wintypes.HANDLE
user32.MonitorFromPoint.argtypes = [wintypes.POINT, wintypes.DWORD]
user32.GetMonitorInfoW.argtypes = [wintypes.HANDLE, LPVOID]


def work_area_at_cursor() -> tuple[int, int, int, int]:
    """(left, top, right, bottom) of the usable desktop on the screen the mouse
    is on, so the quick window opens where the user is looking and clear of the
    taskbar. Falls back to a safe default if the call fails."""
    try:
        point = wintypes.POINT()
        user32.GetCursorPos(ctypes.byref(point))
        monitor = user32.MonitorFromPoint(point, 2)  # MONITOR_DEFAULTTONEAREST
        info = _MONITORINFO()
        info.cbSize = ctypes.sizeof(_MONITORINFO)
        if user32.GetMonitorInfoW(monitor, ctypes.byref(info)):
            r = info.rcWork
            return r.left, r.top, r.right, r.bottom
    except Exception:  # noqa: BLE001
        pass
    return 0, 0, user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)
