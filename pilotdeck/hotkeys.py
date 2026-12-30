"""Hotkeys globaux (Windows : RegisterHotKey ; ailleurs : sans effet)."""

from __future__ import annotations

import os
import threading
from typing import Callable, Optional

VK_CODES = {
    "F1": 0x70, "F2": 0x71, "F3": 0x72, "F4": 0x73, "F5": 0x74, "F6": 0x75,
    "F7": 0x76, "F8": 0x77, "F9": 0x78, "F10": 0x79, "F11": 0x7A, "F12": 0x7B,
    "INSERT": 0x2D, "DELETE": 0x2E, "HOME": 0x24, "END": 0x23, "PAGEUP": 0x21,
    "PAGEDOWN": 0x22, "SCROLLLOCK": 0x91, "PAUSE": 0x13,
}


class HotkeyListener(threading.Thread):
    """Enregistre des raccourcis globaux (sans modificateur) et appelle le callback."""

    WM_HOTKEY = 0x0312
    WM_QUIT = 0x0012
    MOD_NOREPEAT = 0x4000

    def __init__(self, bindings: dict[str, str], callback: Callable[[str], None]):
        super().__init__(daemon=True, name="PilotDeckHotkeys")
        self._bindings = dict(bindings)   # action -> touche ("F9")
        self._callback = callback
        self._thread_id: Optional[int] = None
        self._stop = False

    @staticmethod
    def available() -> bool:
        return os.name == "nt"

    def run(self) -> None:  # pragma: no cover - Windows uniquement
        if os.name != "nt":
            return
        import ctypes
        from ctypes import wintypes

        user32 = ctypes.WinDLL("user32", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        self._thread_id = kernel32.GetCurrentThreadId()

        registered: list[tuple[int, str]] = []
        hid = 1
        for action, key in self._bindings.items():
            vk = VK_CODES.get(str(key).upper())
            if vk is None:
                continue
            if user32.RegisterHotKey(None, hid, self.MOD_NOREPEAT, vk):
                registered.append((hid, action))
                hid += 1

        msg = wintypes.MSG()
        while not self._stop:
            res = user32.GetMessageW(ctypes.byref(msg), None, 0, 0)
            if res == 0 or res == -1:
                break
            if msg.message == self.WM_HOTKEY:
                for ident, action in registered:
                    if ident == msg.wParam:
                        try:
                            self._callback(action)
                        except Exception:
                            pass
                        break

        for ident, _ in registered:
            user32.UnregisterHotKey(None, ident)

    def stop(self) -> None:
        self._stop = True
        if os.name == "nt" and self._thread_id and self.is_alive():  # pragma: no cover
            import ctypes
            ctypes.WinDLL("user32").PostThreadMessageW(self._thread_id, self.WM_QUIT, 0, 0)


class HotkeyManager:
    """Possède le listener courant ; permet de rebinder à chaud (stop -> update -> start)."""

    def __init__(self, bindings: dict[str, str], callback: Callable[[str], None]):
        self.bindings = dict(bindings)
        self.callback = callback
        self._listener: Optional[HotkeyListener] = None

    def start(self) -> None:
        if os.name != "nt":
            return
        self.stop()
        self._listener = HotkeyListener(self.bindings, self.callback)
        self._listener.start()

    def stop(self) -> None:
        if self._listener is not None:
            try:
                self._listener.stop()
                self._listener.join(timeout=0.6)
            except Exception:
                pass
            self._listener = None

    def update(self, bindings: dict[str, str]) -> None:
        self.bindings = dict(bindings)
        self.start()


__all__ = ["HotkeyListener", "HotkeyManager", "VK_CODES"]
