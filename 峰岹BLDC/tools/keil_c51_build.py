#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build the FU6832 firmware with the extracted Keil C51 V9.60 toolchain."""
import os, subprocess

ROOT = r"C:\Users\scr81\keil_c51_extract\C51"
BIN = os.path.join(ROOT, "BIN")
INC = os.path.join(ROOT, "INC")
SRC_ORIG = r"E:\WorkBuddy-file\峰岹BLDC\Firmware\Src"
OUT = r"C:\Users\scr81\keil_c51_extract\obj"
# Keil C51 cannot handle non-ASCII paths; copy sources to an ASCII path.
SRC = r"C:\Users\scr81\keil_c51_extract\src"
os.makedirs(SRC, exist_ok=True)
os.makedirs(OUT, exist_ok=True)
import shutil
for fn in os.listdir(SRC_ORIG):
    shutil.copy(os.path.join(SRC_ORIG, fn), os.path.join(SRC, fn))

env = dict(os.environ)
env["PATH"] = BIN + ";" + env.get("PATH", "")

srcs = ["main", "uart1", "modbus_rtu", "motor_ctrl", "can_mcp2515"]
print("=== C51 compile ===")
ok = True
for name in srcs:
    obj = os.path.join(OUT, name + ".obj")
    lst = os.path.join(OUT, name + ".lst")
    args = [os.path.join(BIN, "C51.exe"),
            os.path.join(SRC, name + ".c"),
            "LARGE", "NOEXTEND",
            'OBJECT(%s)' % obj,
            'INCLUDE(%s;%s)' % (INC, SRC),
            'PRINT(%s)' % lst]
    r = subprocess.run(args, capture_output=True, text=True, env=env, cwd=OUT)
    out = r.stdout + r.stderr
    errs = [l for l in out.splitlines() if "ERROR" in l.upper()]
    print("[%s] rc=%d %s" % (name, r.returncode, "OK" if not errs else "FAIL"))
    for l in out.splitlines():
        if ("ERROR" in l.upper() or "WARNING" in l.upper()
                or "COMPILING" in l.upper() or "CODE" in l.upper()):
            print("   ", l.strip())
    if errs:
        ok = False
print("COMPILE:", "OK" if ok else "FAILED")

if ok:
    print("\n=== BL51 link ===")
    objs = " ".join(os.path.join(OUT, n + ".obj") for n in srcs)
    abs_file = os.path.join(OUT, "FU6832_Modbus.abs")
    hex_file = os.path.join(OUT, "FU6832_Modbus.hex")
    rsp = os.path.join(OUT, "link.rsp")
    with open(rsp, "w", encoding="ascii") as fh:
        fh.write(objs + "\n")
        fh.write('TOFILE("%s")\n' % abs_file)
        fh.write("RAMSIZE(256)\n")
    r = subprocess.run([os.path.join(BIN, "BL51.exe"), "@" + rsp],
                       capture_output=True, text=True, env=env, cwd=OUT)
    out = r.stdout + r.stderr
    print("BL51 rc=%d" % r.returncode)
    for l in out.splitlines():
        if any(k in l.upper() for k in ("ERROR", "WARNING", "LINKING", "CODE", "XDATA")):
            print("   ", l.strip())
    if os.path.exists(abs_file):
        # OH51: ABS -> Intel HEX
        r2 = subprocess.run([os.path.join(BIN, "OH51.exe"), abs_file,
                             "HEXFILE(%s)" % hex_file],
                            capture_output=True, text=True, env=env, cwd=OUT)
        print("OH51 rc=%d" % r2.returncode, (r2.stdout + r2.stderr).strip()[:200])
        if os.path.exists(hex_file):
            print("HEX_OK", os.path.getsize(hex_file), "bytes")
