#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Link the SDCC-translated firmware into a HEX as an end-to-end sanity check."""
import os, subprocess
TMP = r"C:\Users\scr81\sdcc\verify_src"
OUT = r"C:\Users\scr81\sdcc\verify_out"
SDCC = r"C:\Users\scr81\sdcc\bin\sdcc.exe"
env = dict(os.environ)
env["PATH"] = r"C:\Users\scr81\sdcc\bin;" + env.get("PATH", "")
rel = [os.path.join(OUT, f) for f in ("main.rel", "uart1.rel", "modbus_rtu.rel", "motor_ctrl.rel", "can_mcp2515.rel")]
cmd = [SDCC, "-mmcs51", "--model-large", "--xram-loc", "0x0000", "--xram-size", "0x1000",
       "--code-loc", "0x0000", "--code-size", "0x8000", "-o", os.path.join(OUT, "FU6832_Modbus.ihx")] + rel
r = subprocess.run(cmd, capture_output=True, text=True, env=env)
print("LINK rc=", r.returncode)
for ln in (r.stdout + r.stderr).splitlines():
    if any(k in ln.lower() for k in ("error", "warning", "overflow", "not found")):
        print(ln)
ihx = os.path.join(OUT, "FU6832_Modbus.ihx")
if os.path.exists(ihx):
    data = open(ihx, encoding="utf-8", errors="replace").read().splitlines()
    # count data bytes
    total = 0
    for ln in data:
        if ln.startswith(":"):
            n = int(ln[1:3], 16)
            total += n
    print("HEX_OK bytes=%d lines=%d" % (total, len(data)))
else:
    print("NO_HEX")
