"""BLE scan: py scan.py [out.json]"""
import asyncio, json, sys
from bleak import BleakScanner

async def main():
    found = await BleakScanner.discover(timeout=20.0, return_adv=True)
    res = {}
    for dev, adv in sorted(found.values(), key=lambda x: -x[1].rssi):
        name = adv.local_name or dev.name or "-"
        md = {hex(k): v.hex() for k, v in adv.manufacturer_data.items()}
        sd = {k: v.hex() for k, v in adv.service_data.items()}
        res[dev.address] = dict(name=name, rssi=adv.rssi, svc=adv.service_uuids, mfr=md, sd=sd)
        mark = "  <== кандидат" if any(u[4:8] in ("ffe5", "ffe0", "fff0") for u in adv.service_uuids) else ""
        print(f"{dev.address} rssi={adv.rssi:4} name={name!r} svc={adv.service_uuids} mfr={md}{mark}")
    if len(sys.argv) > 1:
        json.dump(res, open(sys.argv[1], "w"), indent=1)

asyncio.run(main())
