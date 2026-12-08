"""Interactively try known LED protocols: py try_cmds.py <ADDR>"""
import asyncio, sys
from bleak import BleakClient, BleakScanner

ADDR = sys.argv[1] if len(sys.argv) > 1 else "18:93:D7:30:17:E9"
U = lambda s: f"0000{s}-0000-1000-8000-00805f9b34fb"

TESTS = [
    ("Triones: ВИМКНУТИ", "ffe9", "cc2433"),
    ("Triones: УВІМКНУТИ", "ffe9", "cc2333"),
    ("Triones: ЧЕРВОНИЙ", "ffe9", "56ff000000f0aa"),
    ("Triones: СИНІЙ", "ffe9", "560000ff00f0aa"),
    ("ELK-BLEDOM: ВИМКНУТИ", "fff3", "7e0004000000ff00ef"),
    ("ELK-BLEDOM: УВІМКНУТИ", "fff3", "7e0004f00001ff00ef"),
    ("ELK-BLEDOM: ЧЕРВОНИЙ", "fff3", "7e000503ff000000ef"),
    ("ELK-BLEDOM: СИНІЙ", "fff3", "7e00050300 00ff00ef".replace(" ", "")),
]

async def main():
    dev = await BleakScanner.find_device_by_address(ADDR, timeout=20)
    if not dev:
        print("не знайдено"); return
    async with BleakClient(dev, timeout=30) as c:
        chars = {ch.uuid[4:8]: ch for s in c.services for ch in s.characteristics}
        print("доступні характеристики:", sorted(chars))
        for label, cu, hx in TESTS:
            ch = chars.get(cu)
            if not ch:
                print(f"-- {label}: характеристики {cu} немає, пропускаю"); continue
            resp = "write" in ch.properties
            await c.write_gatt_char(ch, bytes.fromhex(hx), response=resp)
            ans = input(f">> {label} ({hx}) надіслано. Гірлянда зреагувала? [т/н] ")
            print("   ", label, "=>", ans)

asyncio.run(main())
