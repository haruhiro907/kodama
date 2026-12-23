"""
KODAMA desktop-icon spike (Sprint 0 / Day 1-2 proof, Windows)
=============================================================
Prove that we can read desktop icon positions, move one icon,
and restore it exactly (save/restore is mandatory for the real app).

How: the desktop icons live in Explorer's SysListView32 ("FolderView").
We talk to it with ListView messages. Reading positions/text needs a
small buffer allocated inside Explorer's process (VirtualAllocEx).

Usage:
  py icon_spike.py list            # list icons (index, name, x, y)
  py icon_spike.py move [index]    # back up all positions, move one icon
                                   # right by 120px, wait 3s, restore it
  py icon_spike.py restore         # restore all positions from backup

Safety:
  - positions are backed up to icon_backup.json before any move
  - move restores automatically after 3 seconds
  - if desktop "auto arrange icons" is ON, Explorer will snap icons
    back; turn it off for the test (right-click desktop > View)
"""

import ctypes
import json
import os
import sys
import time
from ctypes import wintypes

if sys.platform != "win32":
    print("This spike is for Windows only.")
    raise SystemExit(1)

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

LVM_FIRST = 0x1000
LVM_GETITEMCOUNT = LVM_FIRST + 4
LVM_GETITEMPOSITION = LVM_FIRST + 16
LVM_SETITEMPOSITION = LVM_FIRST + 15
LVM_GETITEMTEXTW = LVM_FIRST + 115
LVIF_TEXT = 0x0001

PROCESS_VM_OPERATION = 0x0008
PROCESS_VM_READ = 0x0010
PROCESS_VM_WRITE = 0x0020
PROCESS_QUERY_INFORMATION = 0x0400
MEM_COMMIT = 0x1000
MEM_RESERVE = 0x2000
MEM_RELEASE = 0x8000
PAGE_READWRITE = 0x04

BACKUP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icon_backup.json")


def find_desktop_listview():
    """Progman -> SHELLDLL_DefView -> SysListView32 (FolderView)."""
    progman = user32.FindWindowW("Progman", None)
    defview = user32.FindWindowExW(progman, None, "SHELLDLL_DefView", None)
    if not defview:
        # Some setups host the desktop under a WorkerW window instead.
        workerw = None
        while True:
            workerw = user32.FindWindowExW(None, workerw, "WorkerW", None)
            if not workerw:
                break
            defview = user32.FindWindowExW(workerw, None, "SHELLDLL_DefView", None)
            if defview:
                break
    if not defview:
        raise RuntimeError("SHELLDLL_DefView not found")
    listview = user32.FindWindowExW(defview, None, "SysListView32", "FolderView")
    if not listview:
        raise RuntimeError("SysListView32 (FolderView) not found")
    return listview


class RemoteBuffer:
    """Small scratch buffer inside Explorer's process."""

    def __init__(self, hwnd, size=4096):
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        access = (PROCESS_VM_OPERATION | PROCESS_VM_READ |
                  PROCESS_VM_WRITE | PROCESS_QUERY_INFORMATION)
        self.process = kernel32.OpenProcess(access, False, pid.value)
        if not self.process:
            raise RuntimeError(f"OpenProcess failed (err={ctypes.get_last_error()})")
        self.addr = kernel32.VirtualAllocEx(
            self.process, None, size, MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE)
        if not self.addr:
            raise RuntimeError(f"VirtualAllocEx failed (err={ctypes.get_last_error()})")
        self.size = size

    def write(self, offset, data: bytes):
        written = ctypes.c_size_t()
        ok = kernel32.WriteProcessMemory(
            self.process, self.addr + offset, data, len(data), ctypes.byref(written))
        if not ok:
            raise RuntimeError(f"WriteProcessMemory failed (err={ctypes.get_last_error()})")

    def read(self, offset, size):
        buf = ctypes.create_string_buffer(size)
        read = ctypes.c_size_t()
        ok = kernel32.ReadProcessMemory(
            self.process, self.addr + offset, buf, size, ctypes.byref(read))
        if not ok:
            raise RuntimeError(f"ReadProcessMemory failed (err={ctypes.get_last_error()})")
        return buf.raw

    def close(self):
        if self.addr:
            kernel32.VirtualFreeEx(self.process, self.addr, 0, MEM_RELEASE)
        if self.process:
            kernel32.CloseHandle(self.process)


class LVITEMW(ctypes.Structure):
    _fields_ = [
        ("mask", wintypes.UINT),
        ("iItem", ctypes.c_int),
        ("iSubItem", ctypes.c_int),
        ("state", wintypes.UINT),
        ("stateMask", wintypes.UINT),
        ("pszText", ctypes.c_void_p),
        ("cchTextMax", ctypes.c_int),
        ("iImage", ctypes.c_int),
        ("lParam", ctypes.c_void_p),
        ("iIndent", ctypes.c_int),
        ("iGroupId", ctypes.c_int),
        ("cColumns", wintypes.UINT),
        ("puColumns", ctypes.c_void_p),
        ("piColFmt", ctypes.c_void_p),
        ("iGroup", ctypes.c_int),
    ]


def get_icons(hwnd, remote):
    count = user32.SendMessageW(hwnd, LVM_GETITEMCOUNT, 0, 0)
    icons = []
    for i in range(count):
        # position: POINT written into remote buffer at offset 0
        user32.SendMessageW(hwnd, LVM_GETITEMPOSITION, i, remote.addr)
        raw = remote.read(0, 8)
        x = int.from_bytes(raw[0:4], "little", signed=True)
        y = int.from_bytes(raw[4:8], "little", signed=True)

        # text: LVITEMW at offset 64, text buffer at offset 512
        item = LVITEMW()
        item.mask = LVIF_TEXT
        item.iItem = i
        item.iSubItem = 0
        item.pszText = remote.addr + 512
        item.cchTextMax = 260
        remote.write(64, bytes(item))
        user32.SendMessageW(hwnd, LVM_GETITEMTEXTW, i, remote.addr + 64)
        raw_text = remote.read(512, 520)
        name = raw_text.decode("utf-16-le", errors="replace").split("\x00")[0]
        icons.append({"index": i, "name": name, "x": x, "y": y})
    return icons


def set_position(hwnd, index, x, y):
    lparam = (y << 16) | (x & 0xFFFF)
    user32.SendMessageW(hwnd, LVM_SETITEMPOSITION, index, lparam)


def save_backup(icons):
    with open(BACKUP, "w", encoding="utf-8") as f:
        json.dump(icons, f, ensure_ascii=False, indent=2)
    print(f"backup saved: {BACKUP} ({len(icons)} icons)")


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "list"
    hwnd = find_desktop_listview()
    remote = RemoteBuffer(hwnd)
    try:
        icons = get_icons(hwnd, remote)
        if cmd == "list":
            for ic in icons:
                print(f"[{ic['index']:2d}] ({ic['x']:5d},{ic['y']:5d})  {ic['name']}")
            print(f"total: {len(icons)} icons")

        elif cmd == "move":
            if not icons:
                print("no icons found")
                return
            index = int(sys.argv[2]) if len(sys.argv) > 2 else 0
            target = icons[index]
            save_backup(icons)
            print(f"moving [{index}] {target['name']} "
                  f"({target['x']},{target['y']}) -> ({target['x'] + 120},{target['y']})")
            # animate in small steps, like the creature carrying it
            for step in range(1, 13):
                set_position(hwnd, index, target["x"] + step * 10, target["y"])
                time.sleep(0.05)
            time.sleep(3)
            print("restoring...")
            set_position(hwnd, index, target["x"], target["y"])
            after = get_icons(hwnd, remote)[index]
            ok = (after["x"], after["y"]) == (target["x"], target["y"])
            print(f"restored position: ({after['x']},{after['y']})  "
                  f"{'OK' if ok else 'MISMATCH (auto-arrange may be ON)'}")

        elif cmd == "restore":
            with open(BACKUP, encoding="utf-8") as f:
                saved = json.load(f)
            for ic in saved:
                set_position(hwnd, ic["index"], ic["x"], ic["y"])
            print(f"restored {len(saved)} icons from backup")

        else:
            print(__doc__)
    finally:
        remote.close()


if __name__ == "__main__":
    main()
