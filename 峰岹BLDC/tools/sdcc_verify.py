#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Syntax-verify the Keil C51 firmware with SDCC by producing a translated
copy. The delivered firmware stays pure Keil C51; this script only rewrites
Keil-specific syntax into SDCC equivalents in a temp dir and compiles it.
"""
import os, re, subprocess, shutil

SRC = r"E:\WorkBuddy-file\峰岹BLDC\Firmware\Src"
SHIM = r"E:\WorkBuddy-file\峰岹BLDC\tools\sdcc_shim"
TMP = r"C:\Users\scr81\sdcc\verify_src"
OUT = r"C:\Users\scr81\sdcc\verify_out"
SDCC = r"C:\Users\scr81\sdcc\bin\sdcc.exe"

os.makedirs(TMP, exist_ok=True)
os.makedirs(OUT, exist_ok=True)
for f in os.listdir(TMP):
    os.remove(os.path.join(TMP, f))
for f in os.listdir(OUT):
    os.remove(os.path.join(OUT, f))

redeclared = {
    "u8": r"unsigned char", "u16": r"unsigned int", "u32": r"unsigned long",
    "s16": r"signed int", "s32": r"signed long",
}
files = ["main.c", "uart1.c", "modbus_rtu.c", "motor_ctrl.c", "can_mcp2515.c",
         "fu6832_reg.h", "config.h", "uart1.h", "modbus_rtu.h", "motor_ctrl.h", "can_mcp2515.h"]

for name in files:
    s = open(os.path.join(SRC, name), encoding="utf-8").read()
    # fu6832_reg.h has a #if defined(__SDCC) branch already in SDCC syntax;
    # strip the Keil #else branch so the generic sfr/sbit conversion is clean.
    if name == "fu6832_reg.h":
        s = re.sub(r"#else\s*\n.*?#endif", "#endif", s, flags=re.S)
    # Keil "u8 xdata g;" -> SDCC "u8 __xdata g;" (type first, __xdata middle).
    # Do NOT touch bare 'data': it is also the CanFrame field name.
    s = re.sub(r"\bxdata\b", "__xdata", s)
    # Keil 'sfr NAME = 0xNN;' -> SDCC '__sfr __at (0xNN) NAME;'
    s = re.sub(r"\bsfr\s+(\w+)\s*=\s*(0x[0-9A-Fa-f]+)\s*;", r"__sfr __at (\2) \1;", s)
    # Keil 'sbit NAME = Pn^m;' -> SDCC '__sbit __at (base+bit) NAME;'
    port_base = {"P0": 0x80, "P1": 0x90, "P2": 0xA0, "P3": 0xB0, "P4": 0xE8}
    def sbit_conv(m):
        name, port, bit = m.group(1), m.group(2), int(m.group(3))
        return "__sbit __at (0x%02X) %s;" % (port_base[port] + bit, name)
    s = re.sub(r"\bsbit\s+(\w+)\s*=\s*(P\d)\s*\^\s*(\d)\s*;", sbit_conv, s)
    # Keil 'bit' type -> SDCC '__bit'; 'interrupt n' -> '__interrupt(n)'
    s = re.sub(r"\bbit\b", "__bit", s)
    s = re.sub(r"\binterrupt\s+(\d+)", r"__interrupt(\1)", s)
    open(os.path.join(TMP, name), "w", encoding="utf-8").write(s)

# Copy shim headers
for h in os.listdir(SHIM):
    shutil.copy(os.path.join(SHIM, h), os.path.join(TMP, h))

env = dict(os.environ)
env["PATH"] = r"C:\Users\scr81\sdcc\bin;" + env.get("PATH", "")

any_error = False
for c in files:
    if not c.endswith(".c"):
        continue
    cmd = [SDCC, "-mmcs51", "--model-large", "-I" + TMP, "-c",
           os.path.join(TMP, c), "-o", os.path.join(OUT, c[:-2] + ".rel")]
    r = subprocess.run(cmd, capture_output=True, text=True, env=env)
    combined = r.stdout + r.stderr
    errs = [ln for ln in combined.splitlines() if "error" in ln.lower()]
    print("=" * 12, c, "rc=%d" % r.returncode, "=" * 12)
    for ln in combined.splitlines():
        if ("error" in ln.lower() or "warning" in ln.lower()):
            print(ln)
    if errs:
        any_error = True

print("\nRESULT:", "HAS_ERRORS" if any_error else "ALL_CLEAN")
