# -*- coding: utf-8 -*-
"""Generate a KiCad 10 schematic for the FU6832 12-48V BLDC driver."""
import os, re, uuid, json

OUT_DIR = os.path.dirname(os.path.abspath(__file__))
SCH_PATH = os.path.join(OUT_DIR, "FU6832_BLDC_Driver.kicad_sch")
PRO_PATH = os.path.join(OUT_DIR, "FU6832_BLDC_Driver.kicad_pro")
SYM_BASE = r"D:/Program Files/KiCad/10.0/share/kicad/symbols"

ROOT_UUID = str(uuid.uuid4())
PROJ_UUID = str(uuid.uuid4())
SHEET_PATH = "/" + PROJ_UUID + "/" + ROOT_UUID

def u():
    return str(uuid.uuid4())

def snap(v):
    return round(float(v) / 1.27) * 1.27

def extract_symbol(filename, name, libname):
    path = os.path.join(SYM_BASE, filename)
    s = open(path, encoding="utf-8").read()
    key = '(symbol "%s"' % name
    i = s.find(key)
    if i < 0:
        raise RuntimeError("symbol not found: %s:%s" % (filename, name))
    d = 0
    j = i
    while True:
        c = s[j]
        if c == '(':
            d += 1
        elif c == ')':
            d -= 1
            if d == 0:
                break
        j += 1
    txt = s[i:j+1]
    txt = txt.replace('(symbol "%s"' % name, '(symbol "%s:%s"' % (libname, name), 1)
    return txt

def parse_pins(sym_text):
    pins = []
    pat = re.compile(r'\(pin\s+(\w+)\s+(\w+)\s*\(at\s+([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)\)(.*?)\(number\s+"([^"]+)"', re.S)
    for m in pat.finditer(sym_text):
        etype, shape, x, y, ang, rest, num = m.groups()
        nm = re.search(r'\(name\s+"([^"]*)"', rest, re.S)
        pins.append({"num": num, "name": nm.group(1) if nm else "", "x": float(x), "y": float(y), "ang": float(ang)})
    return pins

def custom_symbol(name, libname, ref_prefix, pins, rect=(-12, -8, 12, 8), desc=""):
    pins = [p if isinstance(p, dict) else {"num": p[0], "name": p[1], "x": p[2], "y": p[3], "ang": p[4]} for p in pins]
    for p in pins:
        p["x"] = snap(p["x"])
        p["y"] = snap(p["y"])
    x1, y1, x2, y2 = rect
    parts = []
    parts.append('(symbol "%s:%s"' % (libname, name))
    parts.append('\t(pin_numbers (hide no))')
    parts.append('\t(pin_names (offset 0.508))')
    parts.append('\t(exclude_from_sim no)')
    parts.append('\t(in_bom yes)')
    parts.append('\t(on_board yes)')
    parts.append('\t(property "Reference" "%s" (at 0 %.2f 0) (effects (font (size 1.27 1.27))))' % (ref_prefix, y2 + 2.54))
    parts.append('\t(property "Value" "%s" (at 0 %.2f 0) (effects (font (size 1.27 1.27))))' % (name, y2 + 5.08))
    parts.append('\t(property "Footprint" "" (at 0 %.2f 0) (hide yes) (effects (font (size 1.27 1.27))))' % (y1 - 2.54))
    parts.append('\t(property "Datasheet" "" (at 0 0 0) (hide yes) (effects (font (size 1.27 1.27))))')
    parts.append('\t(property "Description" "%s" (at 0 0 0) (hide yes) (effects (font (size 1.27 1.27))))' % desc)
    parts.append('\t(symbol "%s_0_1"' % name)
    parts.append('\t\t(rectangle (start %.2f %.2f) (end %.2f %.2f) (stroke (width 0.254) (type default)) (fill (type none)))' % (x1, y1, x2, y2))
    parts.append('\t)')
    parts.append('\t(symbol "%s_1_1"' % name)
    for p in pins:
        num, nm, x, y, ang = p["num"], p["name"], p["x"], p["y"], p["ang"]
        parts.append('\t\t(pin passive line (at %.2f %.2f %.0f) (length 2.54) (name "%s" (effects (font (size 1.27 1.27)))) (number "%s" (effects (font (size 1.27 1.27)))))' % (x, y, ang, nm, num))
    parts.append('\t)')
    parts.append(')')
    text = "\n".join(parts)
    return text, parse_pins(text)

# ---------- custom symbols ----------
fu_pins = []
# left side 1..12
for i in range(12):
    num = i + 1
    fu_pins.append((str(num), "P%d" % num, -30.0, 30.0 - i * 5.2, 0))
# right side 13..24
for i in range(12):
    num = i + 13
    fu_pins.append((str(num), "P%d" % num, 30.0, 30.0 - i * 5.2, 180))
# bottom 25..36
for i in range(12):
    num = i + 25
    fu_pins.append((str(num), "P%d" % num, -27.5 + i * 5.0, -35.0, 90))
# top 37..48
for i in range(12):
    num = i + 37
    fu_pins.append((str(num), "P%d" % num, -27.5 + i * 5.0, 35.0, 270))
FU6832_TEXT, FU6832_PINS = custom_symbol("FU6832L", "Fortior", "U", [(n, nm, x, y, a) for (n, nm, x, y, a) in fu_pins], (-33, -38, 33, 38), "Fortior FU6832L LQFP48 motor control MCU")

max485_pins = [("1","RO",-10.16,5.08,0),("2","/RE",-10.16,0,0),("3","DE",-10.16,-5.08,0),("4","DI",-10.16,-10.16,0),("5","GND",0,-15.24,90),("6","A",10.16,-5.08,180),("7","B",10.16,5.08,180),("8","VCC",10.16,12.7,180)]
MAX485_TEXT, MAX485_PINS = custom_symbol("MAX485", "Custom", "U", max485_pins, (-12.7,-17.78,12.7,15.24), "Half-duplex RS485 transceiver")

hc14_pins = [("1","1A",-12.7,10.16,0),("2","1Y",12.7,10.16,180),("3","2A",-12.7,5.08,0),("4","2Y",12.7,5.08,180),("5","3A",-12.7,0,0),("6","3Y",12.7,0,180),("7","GND",0,-17.78,90),("8","4Y",12.7,-5.08,180),("9","4A",-12.7,-5.08,0),("10","5Y",12.7,-10.16,180),("11","5A",-12.7,-10.16,0),("12","6Y",12.7,-15.24,180),("13","6A",-12.7,-15.24,0),("14","VCC",0,15.24,270)]
HC14_TEXT, HC14_PINS = custom_symbol("HC14", "Custom", "U", hc14_pins, (-15.24,-19.05,15.24,17.78), "Hex inverting Schmitt trigger")

def connector_symbol(n):
    pins = []
    for i in range(n):
        y = ((n - 1) / 2.0 - i) * 2.54
        pins.append((str(i+1), str(i+1), -5.08, y, 0))
    return custom_symbol("Conn_01x%02d" % n, "Custom", "J", pins, (-2.54, -((n-1)*2.54/2.0+2.54), 7.62, ((n-1)*2.54/2.0+2.54)), "Connector 1x%02d" % n)

lib_symbols = []
pin_db = {}
for name, text, pins in [
    ("Fortior:FU6832L", FU6832_TEXT, FU6832_PINS),
    ("Custom:MAX485", MAX485_TEXT, MAX485_PINS),
    ("Custom:HC14", HC14_TEXT, HC14_PINS),
]:
    lib_symbols.append(text)
    pin_db[name] = pins

for n in (2,3,5,6):
    text, pins = connector_symbol(n)
    lib_symbols.append(text)
    pin_db["Custom:Conn_01x%02d" % n] = pins

std = [
    ("Device.kicad_sym", "R", "Device", "Device:R"),
    ("Device.kicad_sym", "C", "Device", "Device:C"),
    ("Device.kicad_sym", "D", "Device", "Device:D"),
    ("Device.kicad_sym", "D_Schottky", "Device", "Device:D_Schottky"),
    ("Device.kicad_sym", "L", "Device", "Device:L"),
    ("Device.kicad_sym", "Fuse", "Device", "Device:Fuse"),
    ("Device.kicad_sym", "Crystal", "Device", "Device:Crystal"),
    ("74xx.kicad_sym", "74HC14", "74xx", "74xx:74HC14"),
    ("Driver_FET.kicad_sym", "IR2104", "Driver_FET", "Driver_FET:IR2104"),
    ("Interface_CAN_LIN.kicad_sym", "MCP2515-xSO", "Interface_CAN_LIN", "Interface_CAN_LIN:MCP2515-xSO"),
    ("Interface_CAN_LIN.kicad_sym", "SN65HVD1050D", "Interface_CAN_LIN", "Interface_CAN_LIN:SN65HVD1050D"),
    ("Regulator_Switching.kicad_sym", "LM2596S-12", "Regulator_Switching", "Regulator_Switching:LM2596S-12"),
    ("Transistor_FET.kicad_sym", "IRF540N", "Transistor_FET", "Transistor_FET:IRF540N"),
]
for fn, nm, lib, libid in std:
    txt = extract_symbol(fn, nm, lib)
    lib_symbols.append(txt)
    pin_db[libid] = parse_pins(txt)

# ---------- schematic body ----------
wires = []
labels = []
symbols = []
used_refs = {}

def outward(lx, ly):
    if abs(lx) > abs(ly) + 0.01:
        return (1.0, 0.0) if lx > 0 else (-1.0, 0.0)
    if ly > 0.01:
        return (0.0, -1.0)
    if ly < -0.01:
        return (0.0, 1.0)
    return (1.0, 0.0)

def add_component(libid, ref, value, x, y, nets, footprint="", dnp=False):
    x, y = snap(x), snap(y)
    if ref in used_refs:
        raise RuntimeError("duplicate ref " + ref)
    used_refs[ref] = True
    pins = pin_db[libid]
    pin_objs = []
    for p in pins:
        num = p["num"]
        net = nets.get(num, "NC_" + ref + "_" + num)
        if net.startswith("NC_"):
            pin_objs.append('\t\t(pin "%s" (uuid "%s"))' % (num, u()))
            continue
        ax = x + p["x"]
        ay = y - p["y"]
        dx, dy = outward(p["x"], p["y"])
        ex = ax + dx * 1.27
        ey = ay + dy * 1.27
        wires.append((ax, ay, ex, ey))
        labels.append((net, ex, ey))
        pin_objs.append('\t\t(pin "%s" (uuid "%s"))' % (num, u()))
    props = []
    props.append('\t\t(property "Reference" "%s" (at %.2f %.2f 0) (effects (font (size 1.27 1.27))))' % (ref, x, y - 6.0))
    props.append('\t\t(property "Value" "%s" (at %.2f %.2f 0) (effects (font (size 1.27 1.27))))' % (value, x, y + 6.0))
    props.append('\t\t(property "Footprint" "" (at %.2f %.2f 0) (hide yes) (effects (font (size 1.27 1.27))))' % (x, y))
    props.append('\t\t(property "FP_Suggestion" "%s" (at %.2f %.2f 0) (hide yes) (effects (font (size 1.27 1.27))))' % (footprint, x, y))
    props.append('\t\t(property "Datasheet" "" (at %.2f %.2f 0) (hide yes) (effects (font (size 1.27 1.27))))' % (x, y))
    props.append('\t\t(property "Description" "" (at %.2f %.2f 0) (hide yes) (effects (font (size 1.27 1.27))))' % (x, y))
    inst = '\n'.join([
        '\t(symbol',
        '\t\t(lib_id "%s")' % libid,
        '\t\t(at %.2f %.2f 0)' % (x, y),
        '\t\t(unit 1)',
        '\t\t(exclude_from_sim no)',
        '\t\t(in_bom yes)',
        '\t\t(on_board yes)',
        '\t\t(dnp %s)' % ("yes" if dnp else "no"),
        '\t\t(uuid "%s")' % u(),
        *props,
        *pin_objs,
        '\t\t(instances',
        '\t\t\t(project "FU6832_BLDC_Driver"',
        '\t\t\t\t(path "%s"' % SHEET_PATH,
        '\t\t\t\t\t(reference "%s")' % ref,
        '\t\t\t\t\t(unit 1)',
        '\t\t\t\t)',
        '\t\t\t)',
        '\t\t)',
        '\t)',
    ])
    symbols.append(inst)

# Power input and 12V buck
add_component("Custom:Conn_01x02", "J1", "VIN_12-48V", 30.48, 40.64, {"1":"VIN","2":"GND"}, "TerminalBlock")
add_component("Device:Fuse", "F1", "FUSE_10A", 50.8, 40.64, {"1":"VIN","2":"VIN_F"}, "Fuse")
add_component("Device:D", "D1", "SMAJ58A", 66.04, 40.64, {"1":"VIN_F","2":"GND"}, "SMA")
add_component("Device:C", "C1", "470uF/100V", 66.04, 53.34, {"1":"VIN_F","2":"GND"}, "CP_Elec")
add_component("Device:C", "C2", "100nF/100V", 81.28, 53.34, {"1":"VIN_F","2":"GND"}, "C_0805")
add_component("Regulator_Switching:LM2596S-12", "U1", "LM2596HV-12", 104.14, 45.72, {"1":"VIN_F","2":"SW_NODE","3":"GND","4":"FB_12V","5":"VIN_F"}, "TO263-5")
add_component("Device:L", "L1", "100uH/3A", 127.0, 40.64, {"1":"SW_NODE","2":"+12V"}, "Inductor")
add_component("Device:D_Schottky", "D2", "MBR3100", 127.0, 55.88, {"1":"GND","2":"SW_NODE"}, "SMB")
add_component("Device:C", "C3", "470uF/25V", 144.78, 45.72, {"1":"+12V","2":"GND"}, "CP_Elec")
add_component("Device:C", "C4", "100nF", 160.02, 45.72, {"1":"+12V","2":"GND"}, "C_0805")
add_component("Device:R", "R1", "10k", 160.02, 60.96, {"1":"+12V","2":"FB_12V"}, "R_0805")

# FU6832 MCU
mcu_nets = {
    "1":"NC_FU_1","2":"DRV_RST","3":"VBUS_SENSE","4":"FAULT_IN","5":"NC_FU_5","6":"CURRENT_SENSE_OUT",
    "7":"AMP0_INN","8":"AMP0_INP","9":"VHALF_CAP","10":"SPI_SCK","11":"SPI_MOSI","12":"VREF_CAP",
    "13":"NC_FU_13","14":"SPI_CS","15":"HAL2","16":"HAL1","17":"NC_FU_17","18":"NC_FU_18",
    "19":"HAL0","20":"CAN_RST","21":"LED_STATUS","22":"UART1_TX","23":"UART1_RX","24":"ENC_A",
    "25":"ENC_B","26":"CAN_INT","27":"SPI_MISO","28":"H_PU","29":"H_PV","30":"H_PW",
    "31":"L_U","32":"L_V","33":"L_W","34":"NC_FU_34","35":"+12V","36":"GND","37":"+5V",
    "38":"NC_FU_38","39":"RSTN","40":"VDD18_CAP","41":"FICE_DATA","42":"HBIAS","43":"NC_FU_43",
    "44":"NC_FU_44","45":"NC_FU_45","46":"NC_FU_46","47":"ENC_Z","48":"NC_FU_48","43":"RS485_DE"
}
add_component("Fortior:FU6832L", "U2", "FU6832L", 120.65, 130.81, mcu_nets, "LQFP-48")
add_component("Device:C", "C5", "10uF", 86.36, 104.14, {"1":"+12V","2":"GND"}, "C_0805")
add_component("Device:C", "C6", "4.7uF", 86.36, 116.84, {"1":"+5V","2":"GND"}, "C_0805")
add_component("Device:C", "C7", "1uF", 86.36, 129.54, {"1":"VDD18_CAP","2":"GND"}, "C_0603")
add_component("Device:C", "C8", "1uF", 86.36, 142.24, {"1":"VREF_CAP","2":"GND"}, "C_0603")
add_component("Device:C", "C9", "1uF", 86.36, 154.94, {"1":"VHALF_CAP","2":"GND"}, "C_0603")
add_component("Device:R", "R2", "10k", 71.12, 130.81, {"1":"+5V","2":"RSTN"}, "R_0603")
add_component("Device:C", "C10", "100nF", 71.12, 143.51, {"1":"RSTN","2":"GND"}, "C_0603")
add_component("Device:R", "R3", "100R", 71.12, 167.64, {"1":"HBIAS","2":"HALL_5V"}, "R_0603")

# Hall and encoder connectors + pullups
hall_nets = {"1":"HALL_5V","2":"HAL0","3":"HAL1","4":"HAL2","5":"GND"}
add_component("Custom:Conn_01x05", "J5", "HALL_120deg", 35.56, 190.5, hall_nets, "PinHeader")
for i, net in enumerate(["HAL0","HAL1","HAL2"], 4):
    add_component("Device:R", "R%d" % i, "10k", 60.96, 180.34 + (i-4)*12.7, {"1":"HALL_5V","2":net}, "R_0603")
enc_nets = {"1":"HALL_5V","2":"ENC_A","3":"ENC_B","4":"ENC_Z","5":"GND"}
add_component("Custom:Conn_01x05", "J6", "OPTICAL_ENC", 35.56, 251.46, enc_nets, "PinHeader")
for i, net in enumerate(["ENC_A","ENC_B","ENC_Z"], 7):
    add_component("Device:R", "R%d" % i, "10k", 60.96, 241.3 + (i-7)*12.7, {"1":"HALL_5V","2":net}, "R_0603")

# Current sensing and bus sensing
add_component("Device:R", "R10", "0.01R/3W", 165.1, 177.8, {"1":"PGND","2":"GND"}, "Shunt_2512")
add_component("Device:R", "R11", "1k", 185.42, 172.72, {"1":"AMP0_INP","2":"PGND"}, "R_0603")
add_component("Device:R", "R12", "1k", 185.42, 185.42, {"1":"AMP0_INN","2":"GND"}, "R_0603")
add_component("Device:C", "C11", "100nF", 200.66, 177.8, {"1":"AMP0_INP","2":"AMP0_INN"}, "C_0603")
add_component("Device:R", "R13", "100k", 205.74, 205.74, {"1":"VIN_F","2":"VBUS_SENSE"}, "R_1206")
add_component("Device:R", "R14", "10k", 220.98, 205.74, {"1":"VBUS_SENSE","2":"GND"}, "R_0603")
add_component("Device:C", "C12", "100nF", 220.98, 218.44, {"1":"VBUS_SENSE","2":"GND"}, "C_0603")

# Level shifter: FU6832 3P3N high-side output -> divider -> 74HC14 inversion -> IR2104 IN.
# (IR2104 generates the complementary low-side drive itself.)
for i, (hu, hin) in enumerate([("H_PU","HIN_U"),("H_PV","HIN_V"),("H_PW","HIN_W")]):
    base = 236.0 + i * 6.0
    add_component("Device:R", "R%d" % (30+i*2), "20k", base, 76.2, {"1":hu,"2":"DIV_%s" % hin}, "R_0603")
    add_component("Device:R", "R%d" % (31+i*2), "10k", base, 88.9, {"1":"DIV_%s" % hin,"2":"GND"}, "R_0603")
add_component("Custom:HC14", "U3", "74HC14", 280.0, 80.0, {"1":"DIV_HIN_U","2":"HIN_U","3":"DIV_HIN_V","4":"HIN_V","5":"DIV_HIN_W","6":"HIN_W","7":"GND","14":"+5V"}, "SOIC-14")
# High-side divider outputs (DIV_HIN_*) feed the 74HC14 inputs via identical net labels.

# IR2104 half-bridge drivers
ir_pinsets = [
    {"1":"+12V","2":"HIN_U","3":"DRV_RST","4":"GND","5":"LO_U","6":"PHASE_U","7":"HO_U","8":"VB_U"},
    {"1":"+12V","2":"HIN_V","3":"DRV_RST","4":"GND","5":"LO_V","6":"PHASE_V","7":"HO_V","8":"VB_V"},
    {"1":"+12V","2":"HIN_W","3":"DRV_RST","4":"GND","5":"LO_W","6":"PHASE_W","7":"HO_W","8":"VB_W"},
]
for i, nets in enumerate(ir_pinsets):
    add_component("Driver_FET:IR2104", "U%d" % (4+i), "IR2104S", 310.0, 50.0 + i*45.0, nets, "SOIC-8")

# Bootstrap diodes/caps and gate resistors
for i, ph in enumerate(["U","V","W"]):
    yy = 45.0 + i*45.0
    add_component("Device:D", "D%d" % (3+i), "UF4007", 340.0, yy, {"1":"+12V","2":"VB_%s" % ph}, "SOD-123")
    add_component("Device:C", "C%d" % (13+i), "10uF/25V", 340.0, yy+12.7, {"1":"VB_%s" % ph,"2":"PHASE_%s" % ph}, "C_1206")
    add_component("Device:R", "R%d" % (15+i*2), "10R", 355.6, yy+5.08, {"1":"HO_%s" % ph,"2":"G_H_%s" % ph}, "R_0603")
    add_component("Device:R", "R%d" % (16+i*2), "10R", 355.6, yy+17.78, {"1":"LO_%s" % ph,"2":"G_L_%s" % ph}, "R_0603")

# Six MOSFETs
mosfet_list = [
    ("Q1","G_H_U","PHASE_U","VIN_F","U_H"),
    ("Q2","G_L_U","PGND","PHASE_U","U_L"),
    ("Q3","G_H_V","PHASE_V","VIN_F","V_H"),
    ("Q4","G_L_V","PGND","PHASE_V","V_L"),
    ("Q5","G_H_W","PHASE_W","VIN_F","W_H"),
    ("Q6","G_L_W","PGND","PHASE_W","W_L"),
]
for i,(ref,g,s,d,tag) in enumerate(mosfet_list):
    # IRF540N pins: 1=G, 2=D, 3=S
    add_component("Transistor_FET:IRF540N", ref, "IRF540N", 380.0, 35.0 + i*35.0, {"1":g,"2":d,"3":s}, "TO-220")
add_component("Custom:Conn_01x03", "J2", "MOTOR_UVW", 405.0, 110.0, {"1":"PHASE_U","2":"PHASE_V","3":"PHASE_W"}, "TerminalBlock")

# RS485
add_component("Custom:MAX485", "U7", "MAX485", 150.0, 215.0, {"1":"UART1_RX","2":"RS485_DE","3":"RS485_DE","4":"UART1_TX","5":"GND","6":"RS485_B","7":"RS485_A","8":"+5V"}, "SOIC-8")
add_component("Device:R", "R21", "120R", 175.0, 215.0, {"1":"RS485_A","2":"RS485_B"}, "R_0805")
add_component("Custom:Conn_01x02", "J3", "RS485_AB", 80.0, 215.0, {"1":"RS485_A","2":"RS485_B"}, "TerminalBlock")

# CAN: MCP2515 + transceiver + crystal
mcp_nets = {"1":"CAN_TX","2":"CAN_RX","3":"NC_MCP_3","4":"NC_MCP_4","5":"NC_MCP_5","6":"NC_MCP_6","7":"OSC2","8":"OSC1","9":"GND","10":"NC_MCP_10","11":"NC_MCP_11","12":"CAN_INT","13":"SPI_SCK","14":"SPI_MOSI","15":"SPI_MISO","16":"SPI_CS","17":"CAN_RST","18":"+5V"}
add_component("Interface_CAN_LIN:MCP2515-xSO", "U8", "MCP2515", 245.0, 225.0, mcp_nets, "SOIC-18")
add_component("Interface_CAN_LIN:SN65HVD1050D", "U9", "SN65HVD1050D", 330.0, 225.0, {"1":"CAN_TX","2":"GND","3":"+5V","4":"CAN_RX","5":"GND","6":"CANL","7":"CANH","8":"GND"}, "SOIC-8")
add_component("Device:Crystal", "Y1", "8MHz", 210.0, 225.0, {"1":"OSC1","2":"OSC2"}, "Crystal_HC49")
add_component("Device:C", "C16", "22pF", 210.0, 240.0, {"1":"OSC1","2":"GND"}, "C_0603")
add_component("Device:C", "C17", "22pF", 210.0, 252.0, {"1":"OSC2","2":"GND"}, "C_0603")
add_component("Device:R", "R22", "120R", 365.0, 225.0, {"1":"CANH","2":"CANL"}, "R_0805")
add_component("Custom:Conn_01x02", "J4", "CAN_HL", 395.0, 225.0, {"1":"CANH","2":"CANL"}, "TerminalBlock")

# Debug header
add_component("Custom:Conn_01x05", "J7", "DEBUG_FICE", 80.0, 270.0, {"1":"GND","2":"+5V","3":"RSTN","4":"FICE_DATA","5":"UART1_TX"}, "PinHeader")

# Status LED
add_component("Device:R", "R23", "1k", 180.0, 270.0, {"1":"LED_STATUS","2":"LED_A"}, "R_0603")
add_component("Device:D", "D6", "LED_GREEN", 195.0, 270.0, {"1":"LED_A","2":"GND"}, "LED_0805")

# remove placeholder wires
wires = [w for w in wires if w != (0,0,0,0)]

wire_text = []
for x1,y1,x2,y2 in wires:
    wire_text.append('\t(wire (pts (xy %.4f %.4f) (xy %.4f %.4f)) (stroke (width 0) (type default)) (uuid "%s"))' % (x1,y1,x2,y2,u()))
label_text = []
for net,x,y in labels:
    label_text.append('\t(label "%s" (at %.4f %.4f 0) (effects (font (size 1.27 1.27)) (justify left bottom)) (uuid "%s"))' % (net,x,y,u()))

sch = '\n'.join([
    '(kicad_sch',
    '\t(version 20250610)',
    '\t(generator "eeschema")',
    '\t(generator_version "10.0")',
    '\t(uuid "%s")' % ROOT_UUID,
    '\t(paper "A3")',
    '\t(title_block',
    '\t\t(title "FU6832 12-48V BLDC Driver")',
    '\t\t(date "2026-12-17")',
    '\t\t(rev "1.0")',
    '\t\t(company "WorkBuddy")',
    '\t\t(comment 1 "FU6832L + external IR2104 gate drivers; 12-48V, 8A")',
    '\t\t(comment 2 "RS485 Modbus RTU + CAN(MCP2515), Hall120 + optical encoder")',
    '\t)',
    '\t(lib_symbols',
    *["\t\t" + t.replace("\n", "\n\t\t") for t in lib_symbols],
    '\t)',
    *wire_text,
    *label_text,
    *symbols,
    ')'
])
open(SCH_PATH, "w", encoding="utf-8").write(sch)

pro = {
    "board": {"design_settings": {}},
    "boards": [],
    "cvpcb": {"equivalence_files": []},
    "erc": {"erc_exclusions": [], "meta": {"version": 0}, "pin_map": [], "rule_severities": {}},
    "libraries": {"pinned_footprint_libs": [], "pinned_symbol_libs": []},
    "meta": {"filename": "FU6832_BLDC_Driver.kicad_pro", "version": 1},
    "net_settings": {"classes": [{"name": "Default", "clearance": 0.2, "track_width": 0.25, "via_diameter": 0.6, "via_drill": 0.3}]},
    "pcbnew": {"last_paths": {}},
    "schematic": {"meta": {"version": 1}, "legacy_lib_dir": "", "legacy_lib_list": []},
    "sheets": [[ROOT_UUID, "Root"]],
    "text_variables": {}
}
open(PRO_PATH, "w", encoding="utf-8").write(json.dumps(pro, indent=2, ensure_ascii=False))
print("wrote", SCH_PATH)
print("wrote", PRO_PATH)
print("symbols", len(symbols), "wires", len(wires), "labels", len(labels))
