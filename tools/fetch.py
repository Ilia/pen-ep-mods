"""Download stock body firmware from OM Digital Solutions' updater catalog.

    python3 -I tools/fetch.py e-p3 e-pm2 ...     (names from BODIES)

Sends only the model code (no serial, no user data). Writes firmware/<maker's file name>
and checks it against the sha256 pinned below.
"""
import datetime, hashlib, lzma, sys, urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

# name: (catalog code, maker's file name, sha256 of the file as served on 2026-12-02)
BODIES = {
    "e-p1":  ("E068", "OLY_E_068_1402_0000_0000.BIN", "5d132d8482714294a8157f3dc857a93550fdd9a3c3e2cb42714daf4c2dcbe654"),
    "e-p2":  ("E070", "OLY_E_070_1302_0000_0000.BIN", "c2b0adb18a84a8e45d1c8b646d1b59b0a59479bd6202477a89ab7effc6c51df7"),
    "e-p3":  ("E085", "OLY_E_085_1600_0000_0000.BIN", "1fb43cbd58ba5d16672bcf304546c4787c279a29f6eb5c5e7626351a5a2a1e13"),
    "e-pl3": ("E086", "OLY_E_086_1600_0000_0000.BIN", "89b70dd65c6739de1cd762777205953ee15864df73369b84815df7ed8a0eb4b1"),
    "e-p5":  ("E108", "OLY_E_108_1800_0000_0000.BIN", "cc59a4e13b3bf6c46405bd396975cb9c93a7634b7a4a36822259b1fc498b5cfd"),
    "e-pl8": ("E126", "OLY_E_126_1100_0000_0000.BIN", "923aab3d8e761c3b4a3108bcc6059b10ff6a9055a0630e0aea8a4707c59daeeb"),
    "e-pm2": ("E101", "OLY_E_101_1600_0000_0000.BIN", "34d339ac3986ba8c10f494dbe2e4ae8f143ebf5bbfaa356e3ff9b7f40fc3e300"),
}
URL = "https://fw01.om-digitalsolutions.net/ww_inform/fcache.do"
REQ = ("<?xml version='1.0' encoding='utf-8'?><firmware_demand><revision>0001</revision>"
       "<mac_address>00-00-00-00-00-00</mac_address><time>{t}</time><language>ENU</language>"
       "<application>FWUT</application><type>0000</type><version>00005000</version><os>WIN</os>"
       "<country_code>0001</country_code><hardwares><firmup_mode>0</firmup_mode><hardware_info>"
       "<hard_code>OLY{code}000000000</hard_code><firmware_version>00001000</firmware_version>"
       "<serial_no>000000000</serial_no></hardware_info></hardwares></firmware_demand>")
UA = {"User-Agent": "Olympus"}
OUT = Path(__file__).resolve().parent.parent / "firmware"


def fetch(name: str) -> Path:
    code, file_name, sha = BODIES[name]
    dest = OUT / file_name
    if not dest.exists():
        t = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d%H%M%S")
        req = urllib.request.Request(URL, data=REQ.format(t=t, code=code).encode(),
                                     headers={**UA, "Content-Type": "text/xml; Charset=UTF-8"})
        info = ET.fromstring(urllib.request.urlopen(req, timeout=60).read()).find(".//firmware_info")
        if info is None or info.findtext("file_name") != file_name:
            sys.exit(f"{name}: catalog no longer offers {file_name}")
        data = urllib.request.urlopen(urllib.request.Request(info.findtext("url"), headers=UA), timeout=600).read()
        if data[:3] == b"\x5d\x00\x00":
            data = lzma.decompress(data)
        dest.write_bytes(data)
    got = hashlib.sha256(dest.read_bytes()).hexdigest()
    if got != sha:
        sys.exit(f"{name}: {dest.name} sha256 {got} != pinned {sha}")
    return dest


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    for n in sys.argv[1:] or BODIES:
        print(n, fetch(n))
