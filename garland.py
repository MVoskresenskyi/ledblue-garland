"""Керування гірляндою LEDBlue-D73017E9 (протокол Triones). Запуск: py garland.py"""
import asyncio, json, threading, pathlib, time, tkinter as tk
from tkinter import ttk, simpledialog
from bleak import BleakClient, BleakScanner

ADDR = "18:93:D7:30:17:E9"
U = lambda s: f"0000{s}-0000-1000-8000-00805f9b34fb"
WRITE, NOTIFY = U("ffe9"), U("ffe4")
MODES = list(range(0x25, 0x39))
LABELS_FILE = pathlib.Path(__file__).with_name("modes.json")


class Garland:
    """BLE-з'єднання у фоновому asyncio-потоці, з автоперепідключенням."""

    def __init__(self, on_state, on_status):
        self.on_state, self.on_status = on_state, on_status
        self.client = None
        self.loop = asyncio.new_event_loop()
        threading.Thread(target=self.loop.run_forever, daemon=True).start()
        self.lock = asyncio.Lock()

    def run(self, coro):
        asyncio.run_coroutine_threadsafe(coro, self.loop)

    async def _ensure(self):
        if self.client and self.client.is_connected:
            return self.client
        self.on_status("шукаю гірлянду…")
        dev = await BleakScanner.find_device_by_address(ADDR, timeout=20)
        if not dev:
            self.on_status("не знайдено: перевір живлення і відстань")
            return None
        self.client = BleakClient(dev, timeout=30, disconnected_callback=lambda _: self.on_status("з'єднання втрачено"))
        await self.client.connect()
        await self.client.start_notify(NOTIFY, lambda _, d: self.on_state(bytes(d)))
        self.on_status("підключено")
        return self.client

    async def _send(self, *hexes):
        async with self.lock:
            try:
                c = await self._ensure()
                if not c:
                    return
                for h in hexes:
                    await c.write_gatt_char(WRITE, bytes.fromhex(h), response=False)
                    await asyncio.sleep(0.15)
                await c.write_gatt_char(WRITE, bytes.fromhex("ef0177"), response=False)
            except Exception as e:
                self.client = None
                self.on_status(f"помилка: {e}")

    def send(self, *hexes):
        self.run(self._send(*hexes))

    def power(self, on):
        self.send("cc2333" if on else "cc2433")

    def mode(self, m, speed):
        self.send(f"bb{m:02x}{speed:02x}44")

    def query(self):
        self.send()


class App:
    def __init__(self, root):
        self.root = root
        root.title("Гірлянда")
        self.labels = json.loads(LABELS_FILE.read_text("utf-8")) if LABELS_FILE.exists() else {}
        self.cur_mode = None
        self.src, self.src_t, self.freeze_ms = None, 0.0, None  # for re-freezing with new brightness

        top = ttk.Frame(root, padding=8); top.pack(fill="x")
        ttk.Button(top, text="УВІМКНУТИ", command=lambda: self.g.power(True)).pack(side="left", padx=4)
        ttk.Button(top, text="ВИМКНУТИ", command=lambda: self.g.power(False)).pack(side="left", padx=4)
        ttk.Button(top, text="Оновити стан", command=lambda: self.g.query()).pack(side="left", padx=4)
        big = ttk.Frame(root, padding=(8, 0, 8, 8)); big.pack(fill="x")
        for txt, m in (("БІЛЕ", 0x26), ("КОЛЬОРОВЕ", 0x27), ("БІЛЕ ↔ КОЛЬОРОВЕ", 0x2B), ("НАПІВКОЛЬОРОВЕ", 0x38), ("⏸ СТОП-КАДР", -1)):
            tk.Button(big, text=txt, font=("Segoe UI", 14, "bold"), width=16, height=2,
                      command=lambda m=m: self.half() if m == 0x38 else self.set_mode(0x38 if m < 0 else m)).pack(side="left", padx=4)

        sp = ttk.Frame(root, padding=(8, 0)); sp.pack(fill="x")
        ttk.Label(sp, text="Яскравість (тьмяно … яскраво)").pack(side="left")
        self.speed = tk.IntVar(value=255)
        sc = ttk.Scale(sp, from_=1, to=255, variable=self.speed, orient="horizontal", length=260,
                       command=lambda v: self.speed.set(round(float(v))))
        sc.pack(side="left", padx=6)
        sc.bind("<ButtonRelease-1>", lambda _: self.apply_speed())
        ttk.Label(sp, textvariable=self.speed, width=3).pack(side="left")
        nav = ttk.Frame(root, padding=(8, 8, 8, 0)); nav.pack(fill="x")
        ttk.Label(nav, text="Будь-який код:").pack(side="left")
        ttk.Button(nav, text="◀", width=3, command=lambda: self.step(-1)).pack(side="left", padx=4)
        self.code_var = tk.StringVar(value="—")
        ttk.Label(nav, textvariable=self.code_var, width=24).pack(side="left")
        ttk.Button(nav, text="▶", width=3, command=lambda: self.step(1)).pack(side="left", padx=4)
        ttk.Button(nav, text="Підписати", command=lambda: self.cur_mode is not None and self.rename(self.cur_mode)).pack(side="left", padx=4)

        ttk.Label(root, text="Режими (правий клік по кнопці = підписати)", padding=(8, 6, 8, 0)).pack(anchor="w")
        grid = ttk.Frame(root, padding=8); grid.pack()
        self.btns = {}
        for i, m in enumerate(MODES):
            b = ttk.Button(grid, width=22, command=lambda m=m: self.set_mode(m))
            b.grid(row=i // 4, column=i % 4, padx=3, pady=3)
            b.bind("<Button-3>", lambda e, m=m: self.rename(m))
            self.btns[m] = b
            self.refresh_label(m)

        self.state_var = tk.StringVar(value="стан: —")
        self.status_var = tk.StringVar(value="старт…")
        ttk.Label(root, textvariable=self.state_var, padding=(8, 0)).pack(anchor="w")
        ttk.Label(root, textvariable=self.status_var, padding=(8, 0, 8, 8), foreground="gray").pack(anchor="w")

        self.g = Garland(lambda d: root.after(0, self.show_state, d),
                         lambda s: root.after(0, self.status_var.set, s))
        self.g.query()

    def refresh_label(self, m):
        name = self.labels.get(f"{m:02x}", "")
        if m in self.btns:
            self.btns[m].config(text=f"0x{m:02X} {name}".strip())
        if m == self.cur_mode:
            self.code_var.set(f"0x{m:02X} ({m}) {name}".strip())

    def step(self, d):
        m = ((self.cur_mode if self.cur_mode is not None else 0) + d) % 256
        if m == 0x41:
            m = (m + d) % 256
        self.set_mode(m)
        self.refresh_label(m)

    def rename(self, m):
        name = simpledialog.askstring("Підпис режиму", f"Що робить режим 0x{m:02X}?",
                                      initialvalue=self.labels.get(f"{m:02x}", ""), parent=self.root)
        if name is None:
            return
        self.labels[f"{m:02x}"] = name.strip()
        LABELS_FILE.write_text(json.dumps(self.labels, ensure_ascii=False, indent=1), "utf-8")
        self.refresh_label(m)

    HALF_MS = 1500  # 0x2E breathing reaches half-colour after this long

    def half(self):
        self.src, self.freeze_ms = 0x2E, self.HALF_MS
        self.replay_freeze()

    def replay_freeze(self):
        """0x38 freezes the running mode; replay its source mode and freeze after the same delay."""
        b = int(self.speed.get())
        self.cur_mode = 0x38
        self.g.mode(self.src, b)
        self.root.after(self.freeze_ms, lambda: self.g.mode(0x38, b))

    def set_mode(self, m):
        if m == 0x38:
            if self.src is not None and self.freeze_ms is None:
                self.freeze_ms = min(int((time.monotonic() - self.src_t) * 1000), 30000)
        else:
            self.src, self.src_t, self.freeze_ms = m, time.monotonic(), None
        self.cur_mode = m
        self.g.mode(m, int(self.speed.get()))

    def apply_speed(self):
        if self.cur_mode == 0x38 and self.src is not None and self.freeze_ms is not None:
            self.replay_freeze()
        elif self.cur_mode is not None:
            self.g.mode(self.cur_mode, int(self.speed.get()))

    def show_state(self, d):
        # 66 TT PP MM RR SS R G B W VV 99: PP 23=увімк/24=вимк, MM режим, SS швидкість
        if len(d) >= 12 and d[0] == 0x66:
            on = {0x23: "увімкнена", 0x24: "вимкнена"}.get(d[2], f"?{d[2]:02x}")
            self.cur_mode = d[3]
            self.refresh_label(d[3])
            self.speed.set(max(1, d[5]))
            name = self.labels.get(f"{d[3]:02x}", "")
            self.state_var.set(f"стан: {on}, режим 0x{d[3]:02X} {name}, яскравість {d[5]}")
        else:
            self.state_var.set(f"відповідь: {d.hex(' ')}")


if __name__ == "__main__":
    root = tk.Tk()
    App(root)
    root.mainloop()
