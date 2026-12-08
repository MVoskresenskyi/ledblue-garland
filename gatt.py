"""List GATT services: py gatt.py <ADDR>"""
import asyncio, sys
from bleak import BleakClient, BleakScanner

ADDR = sys.argv[1] if len(sys.argv) > 1 else "18:93:D7:30:17:E9"

async def main():
    dev = await BleakScanner.find_device_by_address(ADDR, timeout=20)
    if not dev:
        print("не знайдено — підійди ближче / перевір живлення"); return
    async with BleakClient(dev, timeout=30) as c:
        print("connected", c.is_connected)
        for s in c.services:
            print("SVC", s.uuid, s.description)
            for ch in s.characteristics:
                val = ""
                if "read" in ch.properties:
                    try:
                        b = await c.read_gatt_char(ch)
                        val = f" = {b.hex()} {b!r}"
                    except Exception as e:
                        val = f" read err {e}"
                print("   CH", ch.uuid, ch.properties, ch.description, val)

asyncio.run(main())
