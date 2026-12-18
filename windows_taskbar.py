"""Give the Chromium app windows a native Windows taskbar identity."""

import ctypes
from ctypes import wintypes
from pathlib import Path
import subprocess
import sys
from uuid import UUID


APP_NAME = "Tell Me Im Cute"
PROPERTY_FORMAT = UUID("9f4c2855-9f79-4b39-a8d0-e1d42de1d5f3")
PROPERTY_STORE = UUID("886d8eeb-8cf2-4446-8d02-cdba1dbdcf99")
BROWSER_NAMES = {"msedge.exe", "chrome.exe", "chromium.exe"}


class GUID(ctypes.Structure):
    _fields_ = [("bytes", ctypes.c_ubyte * 16)]

    @classmethod
    def make(cls, value):
        return cls.from_buffer_copy(value.bytes_le)


class PropertyKey(ctypes.Structure):
    _fields_ = [("fmtid", GUID), ("pid", wintypes.DWORD)]


class VariantValue(ctypes.Union):
    _fields_ = [("string", ctypes.c_wchar_p), ("storage", ctypes.c_void_p * 2)]


class PropVariant(ctypes.Structure):
    _fields_ = [("vt", ctypes.c_ushort), ("reserved", ctypes.c_ushort * 3), ("value", VariantValue)]


def window_titles(port):
    suffix = f" · {port}"
    return {APP_NAME + suffix, "DM-32UV flasher · " + APP_NAME + suffix}


def bind(dll, name, result, *arguments):
    function = getattr(dll, name)
    function.restype = result
    function.argtypes = arguments
    return function


def checked(result):
    if result < 0:
        raise OSError(f"Windows taskbar API returned 0x{result & 0xffffffff:08x}")


class Taskbar:
    def __init__(self, app):
        self.app = app
        self.icons = {}
        self.user = ctypes.windll.user32
        self.kernel = ctypes.windll.kernel32
        self.shell = ctypes.windll.shell32
        self.ole = ctypes.windll.ole32
        self.callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        self.enum_windows = bind(self.user, "EnumWindows", wintypes.BOOL, self.callback_type, wintypes.LPARAM)
        self.visible = bind(self.user, "IsWindowVisible", wintypes.BOOL, wintypes.HWND)
        self.title = bind(self.user, "GetWindowTextW", ctypes.c_int, wintypes.HWND, wintypes.LPWSTR, ctypes.c_int)
        self.class_name = bind(self.user, "GetClassNameW", ctypes.c_int, wintypes.HWND, wintypes.LPWSTR, ctypes.c_int)
        self.window_pid = bind(self.user, "GetWindowThreadProcessId", wintypes.DWORD, wintypes.HWND, ctypes.POINTER(wintypes.DWORD))
        self.open_process = bind(self.kernel, "OpenProcess", wintypes.HANDLE, wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
        self.process_name = bind(self.kernel, "QueryFullProcessImageNameW", wintypes.BOOL, wintypes.HANDLE, wintypes.DWORD,
                                 wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD))
        self.close_handle = bind(self.kernel, "CloseHandle", wintypes.BOOL, wintypes.HANDLE)
        self.get_store = bind(self.shell, "SHGetPropertyStoreForWindow", ctypes.c_long,
                              wintypes.HWND, ctypes.POINTER(GUID), ctypes.POINTER(ctypes.c_void_p))
        self.clear = bind(self.ole, "PropVariantClear", ctypes.c_long, ctypes.POINTER(PropVariant))
        self.send = bind(self.user, "SendMessageTimeoutW", wintypes.LPARAM, wintypes.HWND, wintypes.UINT,
                         wintypes.WPARAM, wintypes.LPARAM, wintypes.UINT, wintypes.UINT,
                         ctypes.POINTER(ctypes.c_size_t))
        self.load_icon = bind(self.user, "LoadImageW", wintypes.HANDLE, wintypes.HINSTANCE, wintypes.LPCWSTR,
                              wintypes.UINT, ctypes.c_int, ctypes.c_int, wintypes.UINT)
        self.dpi = bind(self.user, "GetDpiForWindow", wintypes.UINT, wintypes.HWND)
        self.metrics = bind(self.user, "GetSystemMetricsForDpi", ctypes.c_int, ctypes.c_int, wintypes.UINT)
        self.initialize = bind(self.ole, "CoInitializeEx", ctypes.c_long, ctypes.c_void_p, wintypes.DWORD)
        self.uninitialize = bind(self.ole, "CoUninitialize", None)
        self.exe = Path(sys.executable).resolve()
        arguments = [str(self.exe)]
        icon_resource = self.exe
        if not getattr(sys, "frozen", False):
            arguments.append(str(app / "launch.py"))
            icon_resource = app / "ui/foundry.ico"
        self.properties = {2: subprocess.list2cmdline(arguments), 3: f"{icon_resource},0",
                           4: APP_NAME, 5: "MoemenShahawy.TellMeImCute"}

    def is_browser(self, hwnd):
        pid = wintypes.DWORD()
        self.window_pid(hwnd, ctypes.byref(pid))
        process = self.open_process(0x1000, False, pid.value)
        if not process:
            return False
        try:
            buffer = ctypes.create_unicode_buffer(32768)
            size = wintypes.DWORD(len(buffer))
            return bool(self.process_name(process, 0, buffer, ctypes.byref(size))) and Path(buffer.value).name.lower() in BROWSER_NAMES
        finally:
            self.close_handle(process)

    def find_windows(self, titles):
        found = []

        @self.callback_type
        def inspect(hwnd, _):
            if self.visible(hwnd):
                title = ctypes.create_unicode_buffer(256)
                self.title(hwnd, title, len(title))
                if title.value in titles:
                    name = ctypes.create_unicode_buffer(128)
                    self.class_name(hwnd, name, len(name))
                    if name.value == "Chrome_WidgetWin_1" and self.is_browser(hwnd):
                        found.append(hwnd)
            return True

        self.enum_windows(inspect, 0)
        return found

    def store_properties(self, hwnd):
        store = ctypes.c_void_p()
        iid = GUID.make(PROPERTY_STORE)
        checked(self.get_store(hwnd, ctypes.byref(iid), ctypes.byref(store)))
        table = ctypes.cast(store, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        release = ctypes.WINFUNCTYPE(wintypes.ULONG, ctypes.c_void_p)(table[2])
        get = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.POINTER(PropertyKey),
                                  ctypes.POINTER(PropVariant))(table[5])
        put = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.POINTER(PropertyKey),
                                  ctypes.POINTER(PropVariant))(table[6])
        try:
            # Set the icon and relaunch details before the ID triggers a shell refresh.
            for number, expected in self.properties.items():
                key = PropertyKey(GUID.make(PROPERTY_FORMAT), number)
                value = PropVariant()
                try:
                    checked(get(store, ctypes.byref(key), ctypes.byref(value)))
                    same = value.vt == 31 and value.value.string == expected
                finally:
                    self.clear(ctypes.byref(value))
                if same:
                    continue
                value = PropVariant()
                value.vt = 31  # VT_LPWSTR; SetValue copies this caller-owned string.
                value.value.string = expected
                checked(put(store, ctypes.byref(key), ctypes.byref(value)))
        finally:
            release(store)

    def set_window_icons(self, hwnd):
        dpi = self.dpi(hwnd) or 96
        for kind, x, y in ((0, 49, 50), (1, 11, 12)):
            size = self.metrics(x, dpi), self.metrics(y, dpi)
            icon = self.icons.get(size)
            if not icon:
                icon = self.load_icon(None, str(self.app / "ui/foundry.ico"), 1, *size, 0x10)
                if not icon:
                    continue
                self.icons[size] = icon
            previous = ctypes.c_size_t()
            if self.send(hwnd, 0x007f, kind, 0, 2, 200, ctypes.byref(previous)) and previous.value != icon:
                self.send(hwnd, 0x0080, kind, icon, 2, 200, ctypes.byref(previous))

    def run(self, port, stop):
        checked(self.initialize(None, 2))
        try:
            while not stop.is_set():
                for hwnd in self.find_windows(window_titles(port)):
                    try:
                        self.store_properties(hwnd)
                        self.set_window_icons(hwnd)
                    except OSError:
                        # The browser may be closing or temporarily busy.
                        continue
                stop.wait(1)
        finally:
            self.uninitialize()


def watch(app, port, stop):
    try:
        Taskbar(app).run(port, stop)
    except (OSError, AttributeError):
        # Chromium's unchanged app-mode icon remains available if Windows rejects an API.
        pass
