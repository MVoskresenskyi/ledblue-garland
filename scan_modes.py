"""Автоперегляд кодів режимів з великим номером на екрані. py scan_modes.py"""
import asyncio, threading, tkinter as tk
from bleak import BleakClient, BleakScanner

ADDR = "18:93:D7:30:17:E9"
U = lambda s: f"0000{s}-0000-1000-8000-00805f9b34fb"
CODES = list(range(0x00, 0x25)) + list(range(0x39, 0x51))
DWELL = 5

root = tk.Tk(); root.title("Перегляд режимів"); root.attributes("-topmost", True)
lbl = tk.Label(root, text="підключаюсь…", font=("Segoe UI", 64, "bold"), width=8); lbl.pack(padx=20, pady=10)
sub = tk.Label(root, text="", font=("Segoe UI", 14)); sub.pack()
paused = threading.Event()
idx = [0]
def toggle():
    if paused.is_set(): paused.clear(); btn.config(text="ПАУЗА")
    else: paused.set(); btn.config(text="ДАЛІ")
def jump(d):
    idx[0] = max(0, min(len(CODES) - 1, idx[0] + d)); wake.set()
fr = tk.Frame(root); fr.pack(pady=10)
tk.Button(fr, text="◀", font=("Segoe UI", 16), command=lambda: jump(-1)).pack(side="left", padx=5)
btn = tk.Button(fr, text="ПАУЗА", font=("Segoe UI", 16), width=8, command=toggle); btn.pack(side="left", padx=5)
tk.Button(fr, text="▶", font=("Segoe UI", 16), command=lambda: jump(1)).pack(side="left", padx=5)
wake = threading.Event()

async def worker():
    dev = await BleakScanner.find_device_by_address(ADDR, timeout=20)
    if not dev:
        root.after(0, lbl.config, {"text": "не знайдено"}); return
    async with BleakClient(dev, timeout=30) as c:
        shown = None
        while idx[0] < len(CODES):
            m = CODES[idx[0]]
            if m != shown:
                await c.write_gatt_char(U("ffe9"), bytes.fromhex(f"bb{m:02x}ff44"), response=False)
                shown = m
                root.after(0, lbl.config, {"text": f"0x{m:02X}"})
                root.after(0, sub.config, {"text": f"{idx[0] + 1} з {len(CODES)}"})
            wake.clear()
            await asyncio.get_running_loop().run_in_executor(None, wake.wait, DWELL)
            if not paused.is_set() and not wake.is_set():
                idx[0] += 1
        await c.write_gatt_char(U("ffe9"), bytes.fromhex("bb2bff44"), response=False)
        root.after(0, lbl.config, {"text": "кінець"})

threading.Thread(target=lambda: asyncio.run(worker()), daemon=True).start()
root.mainloop()
