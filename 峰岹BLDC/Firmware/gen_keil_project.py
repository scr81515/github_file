#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Generate a correct Keil C51 (MCS-51) uvproj for the FU6832 BLDC firmware.

The previous project was accidentally configured with the ARM-ADS toolset,
which cannot compile 8051 C51 source (sfr/sbit/bit/xdata/interrupt). This
script rebuilds the project with the MCS-51 toolset based on a known-good
Keil C51 project template.
"""
import os

TPL = r"E:\WorkBuddy-file\峰岹BLDC\tools\c51_ref.uvproj"
OUT = r"E:\WorkBuddy-file\峰岹BLDC\Firmware\FU6832_Modbus.uvproj"
UVOPT_OUT = r"E:\WorkBuddy-file\峰岹BLDC\Firmware\FU6832_Modbus.uvopt"

s = open(TPL, encoding="utf-8").read()

# --- Target identity: generic 8051 (FU6832 is not in Keil's device DB) ---
s = s.replace("<TargetName>Target 1</TargetName>", "<TargetName>FU6832_Modbus</TargetName>")
s = s.replace("<Device>C8051F320</Device>", "<Device>80C51</Device>")
s = s.replace("<Vendor>Cygnal Integrated Products</Vendor>", "<Vendor>Generic</Vendor>")
s = s.replace(
    "<Cpu>IRAM(0-0xFF) XRAM(0-0x7FF) IROM(0-0x3FFF) CLOCK(25000000)</Cpu>",
    "<Cpu>IRAM(0-0xFF) XRAM(0-0xFFF) IROM(0-0x7FFF) CLOCK(24000000)</Cpu>",
)
s = s.replace("<RegisterFile>C8051F320.H</RegisterFile>", "<RegisterFile>REG51.H</RegisterFile>")
s = s.replace("<StartupFile>\"LIB\\STARTUP.A51\" (\"Standard 8051 Startup Code\")</StartupFile>",
              "<StartupFile></StartupFile>")

# --- Simulator / target DLL: plain 8051, no vendor debugger DLL ---
s = s.replace("<SimDlgDll>DCYG.DLL</SimDlgDll>", "<SimDlgDll></SimDlgDll>")
s = s.replace("<SimDlgDllArguments>-pCYGF320</SimDlgDllArguments>", "<SimDlgDllArguments></SimDlgDllArguments>")
s = s.replace("<TargetDlgDll>TCYG.DLL</TargetDlgDll>", "<TargetDlgDll></TargetDlgDll>")
s = s.replace("<TargetDlgDllArguments>-pCYGF320</TargetDlgDllArguments>", "<TargetDlgDllArguments></TargetDlgDllArguments>")
s = s.replace("<Driver>BIN\\SiC8051F.dll</Driver>", "<Driver></Driver>")
s = s.replace("<Flash2>BIN\\SiC8051F.dll</Flash2>", "<Flash2></Flash2>")
s = s.replace("<UseSimulator>0</UseSimulator>", "<UseSimulator>1</UseSimulator>")
s = s.replace("<UseTarget>1</UseTarget>", "<UseTarget>0</UseTarget>")

# --- Memory model: LARGE (variables in xdata), 32 KB code ---
s = s.replace("<MemoryModel>0</MemoryModel>", "<MemoryModel>3</MemoryModel>")  # 3 = LARGE
s = s.replace("<RomSize>2</RomSize>", "<RomSize>5</RomSize>")  # >32K code
# Code / IRAM / XRAM sizes in OnChipMemories
s = s.replace("<StartAddress>0x0</StartAddress>\n                <Size>0x4000</Size>",
              "<StartAddress>0x0</StartAddress>\n                <Size>0x8000</Size>")  # IRO code 32K
s = s.replace("<StartAddress>0x0</StartAddress>\n                <Size>0x800</Size>",
              "<StartAddress>0x0</StartAddress>\n                <Size>0x1000</Size>")  # XRA 4K

# --- C51 include path: Src directory ---
s = s.replace("<IncludePath>..\\include</IncludePath>", "<IncludePath>.\\Src</IncludePath>")

# --- Generate file groups ---
groups = """      <Groups>
        <Group>
          <GroupName>Source</GroupName>
          <Files>
__SRC_FILES__
          </Files>
        </Group>
        <Group>
          <GroupName>Headers</GroupName>
          <Files>
__HDR_FILES__
          </Files>
        </Group>
      </Groups>"""

src_files = ["main.c", "uart1.c", "modbus_rtu.c", "motor_ctrl.c", "can_mcp2515.c"]
hdr_files = ["config.h", "fu6832_reg.h", "uart1.h", "modbus_rtu.h", "motor_ctrl.h", "can_mcp2515.h"]

def file_entry(name, ftype, path):
    return ("            <File>\n"
            "              <FileName>%s</FileName>\n"
            "              <FileType>%d</FileType>\n"
            "              <FilePath>%s</FilePath>\n"
            "            </File>" % (name, ftype, path))

src_xml = "\n".join(file_entry(f, 1, ".\\Src\\" + f) for f in src_files)
hdr_xml = "\n".join(file_entry(f, 5, ".\\Src\\" + f) for f in hdr_files)
groups = groups.replace("__SRC_FILES__", src_xml).replace("__HDR_FILES__", hdr_xml)

import re
s = re.sub(r"      <Groups>.*?</Groups>", lambda m: groups, s, flags=re.S)

open(OUT, "w", encoding="utf-8").write(s)
print("WROTE", OUT, len(s), "bytes")

# Minimal uvopt: target selected, use simulator, no stale ARM tool settings.
uvopt = """<?xml version="1.0" encoding="UTF-8" standalone="no" ?>
<ProjectOpt xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:noNamespaceSchemaLocation="project_opt.xsd">
  <SchemaVersion>1.0</SchemaVersion>
  <Header>### uVision Project, (C) Keil Software</Header>
  <Targets>
    <Target>
      <TargetName>FU6832_Modbus</TargetName>
      <ToolsetNumber>0x0</ToolsetNumber>
      <ToolsetName>MCS-51</ToolsetName>
      <uAC6>0</uAC6>
      <TargetOption>
        <DebugOption>
          <SimDllName>S8051.DLL</SimDllName>
          <SimDlgDll></SimDlgDll>
          <TargetDllName>S8051.DLL</TargetDllName>
          <TargetDlgDll></TargetDlgDll>
        </DebugOption>
      </TargetOption>
      <Groups>
        <Group>
          <GroupName>Source</GroupName>
          <Files>
__OPT_SRC__
          </Files>
        </Group>
        <Group>
          <GroupName>Headers</GroupName>
          <Files>
__OPT_HDR__
          </Files>
        </Group>
      </Groups>
    </Target>
  </Targets>
</ProjectOpt>
"""
def opt_entry(name):
    return ("            <File>\n"
            "              <FileName>%s</FileName>\n"
            "              <FileType>%d</FileType>\n"
            "              <FilePath>.\\Src\\%s</FilePath>\n"
            "            </File>" % (name[0], name[1], name[0]))
opt_src = "\n".join(opt_entry((f,1)) for f in src_files)
opt_hdr = "\n".join(opt_entry((f,5)) for f in hdr_files)
uvopt = uvopt.replace("__OPT_SRC__", opt_src).replace("__OPT_HDR__", opt_hdr)
open(UVOPT_OUT, "w", encoding="utf-8").write(uvopt)
print("WROTE", UVOPT_OUT, len(uvopt), "bytes")
