#!/usr/bin/env python3
"""Gibt die UDID eines Simulators mit genau diesem Gerätenamen aus (z. B. „iPad Air 11-inch (M3)“).

Nimmt die neueste iOS-Runtime (oder PM_SIM_RUNTIME, z. B. 26.2). Fehlt das Gerät, wird es aus dem passenden
Gerätetyp neu angelegt. Nur für Wegwerf-Simulatoren auf CI-Runnern.
"""
import json
import os
import subprocess
import sys


def simctl(*args: str) -> str:
    return subprocess.check_output(["xcrun", "simctl", *args], text=True)


def main() -> int:
    name = sys.argv[1]
    wanted = os.environ.get("PM_SIM_RUNTIME", "").replace(".", "-")
    runtimes = [r for r in json.loads(simctl("list", "runtimes", "available", "-j"))["runtimes"]
                if r.get("platform") == "iOS" or r["identifier"].split(".")[-1].startswith("iOS-")]
    if wanted:
        runtimes = [r for r in runtimes if r["identifier"].endswith("iOS-" + wanted)]
    if not runtimes:
        sys.exit(f"Keine iOS-Runtime gefunden ({wanted or 'neueste'})")
    runtime = max(runtimes, key=lambda r: tuple(int(x) for x in r["version"].split(".")))
    devices = json.loads(simctl("list", "devices", "available", "-j"))["devices"].get(runtime["identifier"], [])
    device = next((d for d in devices if d["name"] == name), None)
    if device is None:
        types = json.loads(simctl("list", "devicetypes", "-j"))["devicetypes"]
        kind = next((t for t in types if t["name"] == name), None)
        if kind is None:
            sys.exit(f"Gerätetyp „{name}“ ist in diesem Xcode nicht vorhanden")
        udid = simctl("create", f"Review {name}", kind["identifier"], runtime["identifier"]).strip()
    else:
        udid = device["udid"]
    print(f"{name} · iOS {runtime['version']} · {udid}", file=sys.stderr)
    print(udid)
    return 0


if __name__ == "__main__":
    sys.exit(main())
