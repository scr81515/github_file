# -*- coding: utf-8 -*-
"""±150V / 6A power amplifier schematic — OPA604AU front end (A1 sheet).

Architecture:
  * U1 OPA604AU (FET input, ±15V aux rails) = error amplifier, gain +30
  * ±150V -> ±15V aux conversion (dropper + zener + follower) for U1
  * discrete high-voltage booster: PNP diff pair + collector loads
  * Vbe-multiplier bias + Darlington drivers
  * 3+3 parallel 500V MOSFET source-follower output stage
  * protection: current limit (~7A), thermal shutdown, gate zeners,
    input clamp diodes, Zobel output network
All resistors carry power + voltage ratings, all caps carry voltage ratings.
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kisch
from kisch import Sch

P = "PowerAmp_150V"
s = Sch(P, "A1", "±150V / 6A 功率放大器（OPA604AU 前级）", rev="C",
        company="PowerAmp-150V",
        comments=["运放 OPA604AU + ±150V→±15V 辅助电源 + 分立高压推挽级",
                  "Gain = +30 (±4.5V 输入 -> ±135V 输出), 50kHz, ±150V / 峰值 6A",
                  "连接采用网络标签；±150V / ±15V / GND 采用电源符号；电阻标注功率/耐压，电容标注耐压"])
# power nets rendered as KiCad power symbols (global nets, no "/" prefix)
s.POWER_NETS = {"GND", "+150V", "-150V", "+15V", "-15V"}

FP_R = "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal"
FP_RP = "Resistor_THT:R_Axial_Power_L20.0mm_W6.4mm_P22.40mm"
FP_C = "Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm"
FP_CF = "Capacitor_THT:C_Rect_L13.0mm_W5.0mm_P10.00mm_FKS3_FKP3_MKS4"
FP_CFB = "Capacitor_THT:C_Rect_L18.0mm_W7.0mm_P15.00mm_FKS3_FKP3"
FP_CP = "Capacitor_THT:CP_Radial_D10.0mm_P5.00mm"
FP_CP16 = "Capacitor_THT:CP_Radial_D16.0mm_P7.50mm"
FP_D = "Diode_THT:D_DO-41_SOD81_P10.16mm_Horizontal"
FP_D4148 = "Diode_THT:D_DO-35_SOD27_P7.62mm_Horizontal"
FP_TO126 = "Package_TO_SOT_THT:TO-126-3_Vertical"
FP_TO247 = "Package_TO_SOT_THT:TO-247-3_Vertical"
FP_TO92 = "Package_TO_SOT_THT:TO-92_Inline"
FP_SO8 = "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm"
FP_BNC = "Connector_Coaxial:BNC_Amphenol_031-5539_Vertical"
FP_TB2 = "TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2_1x02_P5.00mm_Horizontal"
FP_TB3 = "TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-3_1x03_P5.00mm_Horizontal"
FP_POT = "Potentiometer_THT:Potentiometer_Bourns_3296W_Vertical"
FP_L = "Inductor_THT:L_Radial_D10.0mm_P5.00mm_Fastron_07M"
FP_HDR2 = "Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical"

cnt = {}
def nr(p):
    cnt[p] = cnt.get(p, 0) + 1
    return f"{p}{cnt[p]}"


def R(val, x, y, n1, n2, power=False, ref=None, ang=90):
    r = ref or nr("R")
    s.sym(r, val, x, y, "Device", "R", angle=ang,
          footprint=FP_RP if power else FP_R,
          nets={"1": n1, "2": n2}, ref_at=(x, y - 5.2), val_at=(x, y + 5.2))
    return r


def C(val, x, y, n1, n2, polar=False, film=False, box=False, ref=None, ang=90):
    r = ref or nr("C")
    fp = FP_CP16 if box else (FP_CF if film else (FP_CP if polar else FP_C))
    s.sym(r, val, x, y, "Device", "C_Polarized" if polar else "C", angle=ang,
          footprint=fp,
          nets={"1": n1, "2": n2}, ref_at=(x, y - 5.2), val_at=(x, y + 5.2))
    return r


def D(val, x, y, k, a, zener=False, fast=False, ref=None, ang=0):
    r = ref or nr("D")
    s.sym(r, val, x, y, "Device", "D_Zener" if zener else "D", angle=ang,
          footprint=FP_D4148 if fast else FP_D, nets={"1": k, "2": a},
          ref_at=(x, y - 4.6), val_at=(x, y + 4.6))
    return r


def Q(val, x, y, sym, b, c, e, fp=FP_TO126, ref=None, ang=0, mirror=None):
    r = ref or nr("Q")
    s.sym(r, val, x, y, "Transistor_BJT", sym, angle=ang, mirror=mirror, footprint=fp,
          nets={"1": b, "2": c, "3": e},
          ref_at=(x + 3.0, y - 7.0), val_at=(x + 3.0, y + 7.0))
    return r


def blk(x1, y1, x2, y2, title, n):
    s.rect(x1, y1, x2, y2)
    s.text(f"{n}.  {title}", x1 + 2, y1 + 7, 3.0, bold=True)

# ================================================================ title
s.text("±150V / 6A  功率放大器", 20, 18, 5.0, bold=True)
s.text("OPA604AU 前级 + ±150V→±15V 电源转换 + 分立高压推挽级   |   Rev B   |   2026-11   |   增益 +30", 20, 26, 2.6)

# ================================================================ 1. AUX +15V
blk(20, 34, 210, 130, "+15V 辅助电源（+150V 串联降压，供 OPA604）", 1)
R("15k/5W/500V", 45, 60, "+150V", "N1", power=True)
D("1N4744A 15V/1W", 80, 74, "N1", "GND", zener=True)
Q("MJE340", 125, 62, "Q_NPN_BCE", "N1", "+150V", "+15V!")
C("100uF/35V", 165, 76, "+15V", "GND", polar=True)
C("100nF/50V", 190, 76, "+15V", "GND")

# ================================================================ 2. AUX -15V
blk(20, 140, 210, 236, "−15V 辅助电源（−150V 串联升压，供 OPA604）", 2)
R("15k/5W/500V", 45, 166, "-150V", "N2", power=True)
D("1N4744A 15V/1W", 80, 180, "GND", "N2", zener=True)
Q("MJE350", 125, 168, "Q_PNP_BCE", "N2", "-150V", "-15V!")
C("100uF/35V", 165, 184, "-15V", "GND", polar=True)
C("100nF/50V", 190, 184, "-15V", "GND")

# ================================================================ 3. INPUT / OPA604
blk(230, 34, 470, 236, "输入级 / OPA604AU 误差放大 / 增益设定", 3)
s.sym("J1", "IN ±4.5V", 250, 62, "Connector_Generic", "Conn_01x02", footprint=FP_BNC,
      nets={"1": "IN", "2": "GND"}, ref_at=(250, 50), val_at=(250, 74))
R("1k/0.25W/350V", 280, 62, "IN", "VP")
R("9.53k/0.25W/350V", 280, 92, "VP", "GND")
D("1N4148/100V", 312, 48, "+15V", "VP", fast=True)
D("1N4148/100V", 312, 70, "VP", "-15V", fast=True)

u1 = s.sym("U1", "OPA604AU", 370, 80, "Amplifier_Operational", "TL071",
           footprint=FP_SO8,
           nets={"2": "SUM", "3": "VP", "6": "ERR", "7": "+15V", "4": "-15V"},
           ref_at=(358, 62), val_at=(358, 100))
for nc_pin in ("1", "5", "8"):
    s.no_connect(*u1[nc_pin])
s.text("OPA604AU: SOIC-8, FET 输入, ±24V 极限; 由 ±15V 辅助轨供电", 352, 118, 2.0)

R("10.0k/0.1%/0.25W/350V", 435, 62, "SUM", "GND")
R("290k/0.1%/0.5W/350V", 435, 92, "SUM", "OUT_T")
C("22pF/100V", 460, 92, "SUM", "OUT_T")
C("100nF/50V", 250, 150, "+15V", "GND")
C("100nF/50V", 250, 172, "-15V", "GND")
s.text("增益 Av = 1 + R6/R5 = 1 + 290k/10k = +30.0", 340, 132, 2.2, bold=True)

# ================================================================ 4. COMP
blk(485, 34, 640, 150, "环路补偿网络（样机整定）", 4)
R("3.3k/0.25W/350V", 505, 62, "ERR", "NI")
C("2.2uF/63V", 535, 62, "NI", "NZ", film=True, box=True)
R("68/0.25W/350V", 535, 95, "NZ", "GND")

# ================================================================ 10. BUS DECUP
blk(655, 34, 800, 150, "±150V 母线退耦", 10)
C("10uF/450V", 675, 80, "+150V", "GND", polar=True, box=True)
C("10uF/450V", 705, 80, "-150V", "GND", polar=True, box=True)
C("100nF/630V", 735, 80, "+150V", "GND", film=True)
C("100nF/630V", 765, 80, "-150V", "GND", film=True)

# ================================================================ 5. BOOSTER
blk(20, 246, 330, 470, "高压差分对 + 集电极负载（升压级）", 5)
R("18k/2W/500V", 45, 322, "+150V", "TAIL", power=True)
R("680/0.25W/350V", 85, 300, "TAIL", "E3")
R("680/0.25W/350V", 85, 350, "TAIL", "E4")
Q("MJE350", 200, 300, "Q_PNP_BCE", "NI", "CL1", "E3")
Q("MJE350", 200, 395, "Q_PNP_BCE", "GND", "CL2", "E4")
R("39k/1W/500V", 255, 300, "CL1", "-150V", power=True)
R("39k/1W/500V", 255, 395, "CL2", "-150V", power=True)
C("22pF/500V", 255, 258, "CL1", "GND")

# ================================================================ 6. DRIVER
blk(345, 246, 560, 470, "偏置 / 达林顿驱动级", 6)
Q("MJE340", 370, 280, "Q_NPN_BCE", "SP", "CL1", "B9")
R("15k/0.25W/350V", 405, 268, "CL1", "SP")
R("680/0.25W/350V", 405, 292, "SP", "B9")
s.sym("RV1", "1k/0.5W", 405, 318, "Device", "R_Potentiometer", footprint=FP_POT,
      nets={"1": "SP", "2": "B9", "3": "B9"}, ref_at=(405, 306), val_at=(405, 330))
C("220nF/100V", 370, 320, "CL1", "B9", film=True)

Q("MPSA42", 455, 275, "Q_NPN_BCE", "CL1", "+150V", "D8", fp=FP_TO92)
Q("MJE340", 490, 275, "Q_NPN_BCE", "D8", "+150V", "G1")
R("1k/0.25W/350V", 455, 300, "D8", "G1")
Q("MPSA92", 455, 380, "Q_PNP_BCE", "B9", "-150V", "D9", fp=FP_TO92)
Q("MJE350", 490, 380, "Q_PNP_BCE", "D9", "-150V", "G2")
R("1k/0.25W/350V", 455, 355, "D9", "G2")

# ================================================================ 7. OUTPUT
blk(575, 246, 830, 470, "功率输出级：3+3 并联 500V MOSFET 源极输出", 7)
for i in range(3):
    x = 615 + i * 55
    R("22/0.25W/350V", x, 268, "G1", f"G1{'ABC'[i]}")
    s.sym(f"M{1+i}", "IRFP450", x, 305, "Transistor_FET", "Q_NMOS_GDS",
          footprint=FP_TO247, nets={"1": f"G1{'ABC'[i]}", "2": "+150V", "3": f"S{1+i}"},
          ref_at=(x + 3, 294), val_at=(x + 3, 318))
    R("0.22/2W 无感", x, 335, f"S{1+i}", "SU", power=True)
    R("22/0.25W/350V", x, 372, "G2", f"G2{'ABC'[i]}")
    s.sym(f"M{4+i}", "IXTH16P50", x, 408, "Transistor_FET", "Q_PMOS_GDS",
          footprint=FP_TO247, nets={"1": f"G2{'ABC'[i]}", "2": "-150V", "3": f"S{4+i}"},
          ref_at=(x + 3, 397), val_at=(x + 3, 421))
    R("0.22/2W 无感", x, 440, f"S{4+i}", "SL", power=True)

R("0.1/10W 无感", 795, 320, "SU", "OUT", power=True)
R("0.1/10W 无感", 795, 440, "SL", "OUT", power=True)
R("4.7k/0.25W/350V", 760, 268, "G1", "OUT")
R("4.7k/0.25W/350V", 760, 372, "G2", "OUT")

# ================================================================ 8. PROTECTION
blk(575, 486, 830, 572, "保护：限流 ~7A / 过温关断 / 栅压钳位", 8)
Q("MPSA42", 615, 518, "Q_NPN_BCE", "LB1", "G1", "OUT", fp=FP_TO92)
R("100/0.25W/350V", 595, 510, "SU", "LB1")
Q("MPSA92", 665, 518, "Q_PNP_BCE", "LB2", "G2", "OUT", fp=FP_TO92)
R("100/0.25W/350V", 645, 510, "SL", "LB2")
Q("MPSA92", 715, 518, "Q_PNP_BCE", "TH", "G1", "OUT", fp=FP_TO92)
R("220/0.25W/350V", 695, 510, "OUT", "TH")
D("1N4744A 15V/1W", 765, 505, "G1", "SU", zener=True)
D("1N4744A 15V/1W", 765, 545, "SL", "G2", zener=True)

# ================================================================ 9. OUTPUT NET
blk(20, 486, 560, 572, "输出网络 / 连接器", 9)
s.sym("L1", "2.2uH/8A", 60, 530, "Device", "L", angle=90, footprint=FP_L,
      nets={"1": "OUT", "2": "OUT_T"}, ref_at=(60, 516), val_at=(60, 546))
R("10/2W/500V", 110, 555, "OUT_T", "GND", power=True)
C("100nF/250V", 145, 555, "OUT_T", "GND", film=True)
s.sym("J2", "OUT", 190, 530, "Connector_Generic", "Conn_01x02", footprint=FP_TB2,
      nets={"1": "OUT_T", "2": "GND"}, ref_at=(190, 516), val_at=(190, 544))
s.sym("J3", "HV IN ±150V", 265, 530, "Connector_Generic", "Conn_01x03", footprint=FP_TB3,
      nets={"1": "+150V!", "2": "GND!", "3": "-150V!"}, ref_at=(265, 514), val_at=(265, 546))
s.sym("J4", "温控开关", 340, 530, "Connector_Generic", "Conn_01x02", footprint=FP_HDR2,
      nets={"1": "GND", "2": "TH"}, ref_at=(340, 516), val_at=(340, 544))

# ---------------------------------------------------------------- mounting holes
FP_MH = "MountingHole:MountingHole_4.3mm_M4"
for i, (mx, my) in enumerate([(818, 50), (818, 80), (818, 110), (818, 140)], 1):
    s.sym(f"MH{i}", "MountingHole_M4", mx, my, "Mechanical", "MountingHole",
          footprint=FP_MH, ref_at=(mx - 6, my - 6.4), val_at=(mx - 6, my + 6.4))

# ---------------------------------------------------------------- notes
s.text("电源转换：±150V 经 15k/5W + 15V 稳压管 + 射极跟随器降为 ±15V，专供 OPA604AU（其极限 ±24V）。", 20, 580, 2.4)
s.text("增益：Av = 1 + R6/R5 = +30.0，±4.5V 输入 -> ±135V 输出；输出级为源极跟随，牺牲摆幅换稳定与限流。", 20, 586, 2.4)
s.text("保护：R18/R19 0.1Ω 取样限流 ~7A；Q12+J4 温控开关（80°C 常开）过温关断；D13/D14 栅源 15V 钳位。", 20, 592, 2.4)

out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", f"{P}.kicad_sch")

s.save(out)
bad = s.check()
if bad:
    print("LABEL COLLISIONS:", len(bad))
    for b in bad[:20]:
        print("  ", b)
print("saved", out, "| refs:", len(s.refs), "| power syms:", s.pwrcnt,
      "| counters:", cnt)
