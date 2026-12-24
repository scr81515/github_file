# -*- coding: utf-8 -*-
"""PowerAmp_150V Rev L 器件 BOM 清单生成脚本（openpyxl 直写）
Rev L：+145V 彻底单电源，全共源单管对（M4 PMOS 上拉 / M1 NMOS 下拉）"""
import sys, os

try:
    import openpyxl
except ImportError:
    import subprocess
    subprocess.check_call([sys.executable, "-m", "pip", "install", "--quiet", "openpyxl>=3.1.0"])
    import openpyxl

from openpyxl.styles import Font, PatternFill, Alignment, Side, Border

# ---------- 1. 器件清单（来自 _revl.net，2026-11-12 ERC 0 违规快照） ----------
# (ref, value, footprint)
ITEMS = [
    ("C1",  "100uF/35V",   "Capacitor_THT:CP_Radial_D10.0mm_P5.00mm"),
    ("C2",  "100nF/50V",   "Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm"),
    ("C5",  "4.7pF/500V/C0G", "Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm"),
    ("C6",  "100nF/50V",   "Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm"),
    ("C9",  "22uF/450V",   "Capacitor_THT:CP_Radial_D16.0mm_P7.50mm"),
    ("C11", "100nF/630V",  "Capacitor_THT:C_Rect_L13.0mm_W5.0mm_P10.00mm_FKS3_FKP3_MKS4"),
    ("C13", "1nF/100V",    "Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm"),
    ("C15", "10nF/630V",   "Capacitor_THT:C_Rect_L13.0mm_W5.0mm_P10.00mm_FKS3_FKP3_MKS4"),
    ("D1",  "1N4744A 15V/1W",  "Diode_THT:D_DO-41_SOD81_P10.16mm_Horizontal"),
    ("D3",  "1N4148/100V", "Diode_THT:D_DO-35_SOD27_P7.62mm_Horizontal"),
    ("D4",  "1N4148/100V", "Diode_THT:D_DO-35_SOD27_P7.62mm_Horizontal"),
    ("D5",  "1N4744A 15V/1W",  "Diode_THT:D_DO-41_SOD81_P10.16mm_Horizontal"),
    ("D6",  "1N4744A 15V/1W",  "Diode_THT:D_DO-41_SOD81_P10.16mm_Horizontal"),
    ("D16", "SF38 3A/600V",    "Diode_THT:D_DO-35_SOD27_P7.62mm_Horizontal"),
    ("F1",  "4A/250V 快断",    "Fuse:Fuseholder_Clip-5x20mm_Littelfuse_111_Inline_P20.00x5.00mm_D1.05mm_Horizontal"),
    ("J1",  "IN 0~+4.3V",  "Connector_Coaxial:BNC_Amphenol_031-5539_Vertical"),
    ("J2",  "OUT",         "TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2_1x02_P5.00mm_Horizontal"),
    ("J3",  "HV IN +145V/GND", "TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2_1x02_P5.00mm_Horizontal"),
    ("M1",  "IRFP450",     "Package_TO_SOT_THT:TO-247-3_Vertical"),
    ("M4",  "IXTH16P50",   "Package_TO_SOT_THT:TO-247-3_Vertical"),
    ("MH1", "MountingHole_M4", "MountingHole:MountingHole_4.3mm_M4"),
    ("MH2", "MountingHole_M4", "MountingHole:MountingHole_4.3mm_M4"),
    ("MH3", "MountingHole_M4", "MountingHole:MountingHole_4.3mm_M4"),
    ("MH4", "MountingHole_M4", "MountingHole:MountingHole_4.3mm_M4"),
    ("Q1",  "MJE340", "Package_TO_SOT_THT:TO-126-3_Vertical"),
    ("Q2",  "MJE340", "Package_TO_SOT_THT:TO-126-3_Vertical"),
    ("Q3",  "MJE340", "Package_TO_SOT_THT:TO-126-3_Vertical"),
    ("Q4",  "MJE350", "Package_TO_SOT_THT:TO-126-3_Vertical"),
    ("Q5",  "MJE340", "Package_TO_SOT_THT:TO-126-3_Vertical"),
    ("Q6",  "MJE340", "Package_TO_SOT_THT:TO-126-3_Vertical"),
    ("Q7",  "MJE350", "Package_TO_SOT_THT:TO-126-3_Vertical"),
    ("Q8",  "MJE340", "Package_TO_SOT_THT:TO-126-3_Vertical"),
    ("R3",  "330/0.25W/350V",  "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal"),
    ("R4",  "10k/0.25W/350V",  "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal"),
    ("R5",  "10k/0.1%/0.25W/350V", "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal"),
    ("R6",  "300k/0.1%/0.5W/350V", "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal"),
    ("R7",  "3.3k/0.25W/350V", "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal"),
    ("R9",  "1.2k/0.5W/350V",  "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal"),
    ("R10", "680/1W/350V",     "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal"),
    ("R11", "24k/2W/350V",     "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal"),
    ("R13", "68/0.25W/350V",   "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal"),
    ("R14", "68/0.25W/350V",   "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal"),
    ("R15", "100k/0.5W/350V",  "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal"),
    ("R16", "47/0.25W/350V",   "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal"),
    ("R17", "100k/0.25W/350V", "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal"),
    ("R18", "47/0.25W/350V",   "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal"),
    ("R30", "0.2/10W 无感",    "Resistor_THT:R_Axial_Power_L20.0mm_W6.4mm_P22.40mm"),
    ("R31", "0.2/10W 无感",    "Resistor_THT:R_Axial_Power_L20.0mm_W6.4mm_P22.40mm"),
    ("R38", "5.1k/2W/350V",    "Resistor_THT:R_Axial_DIN0516_L15.5mm_D5.0mm_P20.32mm_Horizontal"),
    ("R39", "5.1k/2W/350V",    "Resistor_THT:R_Axial_DIN0516_L15.5mm_D5.0mm_P20.32mm_Horizontal"),
    ("R48", "5.1/2W/350V",     "Resistor_THT:R_Axial_DIN0516_L15.5mm_D5.0mm_P20.32mm_Horizontal"),
    ("R49", "5.1/2W/350V",     "Resistor_THT:R_Axial_DIN0516_L15.5mm_D5.0mm_P20.32mm_Horizontal"),
    ("R50", "0R/2W/350V",      "Resistor_THT:R_Axial_DIN0516_L15.5mm_D5.0mm_P20.32mm_Horizontal"),
    ("U1",  "OPA192IDR",   "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm"),
]
assert len(ITEMS) == 54, "器件数异常: %d" % len(ITEMS)

# ---------- 2. 按规格聚合 ----------
import re
def refkey(ref):
    m = re.match(r"([A-Z]+)(\d+)$", ref)
    return (m.group(1), int(m.group(2))) if m else (ref, 0)

groups = {}
for ref, val, fp in ITEMS:
    groups.setdefault((val, fp), []).append(ref)

# ---------- 3. 名称 / 厂家 / 类别 / 备注映射 ----------
CAT_MAP = {
    "半导体": ("OPA192IDR", "IRFP450", "IXTH16P50", "MJE340", "MJE350",
              "SF38 3A/600V", "1N4744A 15V/1W", "1N4148/100V"),
    "电容": ("100uF/35V", "22uF/450V", "100nF/630V", "10nF/630V", "1nF/100V",
             "4.7pF/500V/C0G", "100nF/50V"),
    "保护": ("4A/250V 快断",),
    "连接器": ("IN 0~+4.3V", "OUT", "HV IN +145V/GND"),
    "机械件": ("MountingHole_M4",),
}

def cat_of(val):
    for cat, vals in CAT_MAP.items():
        if val in vals:
            return cat
    return "电阻"

MFR = {  # Value -> (名称/型号, 厂家, 备注)
    "OPA192IDR": ("运放 OPA192IDR（RRIO，36V，10MHz GBW）", "德州仪器 (TI)",
                  "单电源：V+ = +15V，V− = GND；输入共模含 0V"),
    "IRFP450":   ("MOSFET IRFP450（N 沟道 500V/14A）", "英飞凌 (Infineon, 原IR)",
                  "M1 下管共源：D→OUT，S→R31→GND"),
    "IXTH16P50": ("MOSFET IXTH16P50（P 沟道 -500V/-16A）", "艾赛斯 (IXYS)",
                  "M4 上管共源：S→+145V，D→R30→OUT"),
    "MJE340":    ("三极管 MJE340（NPN 300V/0.5A）", "安森美 (onsemi)",
                  "Q1=+15V 稳压射随；Q2/Q3=双 VAS；Q5=上管限流；Q6=M1 栅极驱动；Q8=下管限流"),
    "MJE350":    ("三极管 MJE350（PNP -300V/-0.5A）", "安森美 (onsemi)",
                  "Q4=Q3 集电极恒流源(≈21mA)；Q7=M1 栅极驱动下半"),
    "SF38 3A/600V": ("快恢复二极管 SF38（3A/600V）", "江苏长电/扬杰", "输出电感负载续流保护"),
    "1N4744A 15V/1W": ("稳压二极管 1N4744A（15V/1W）", "安森美 (onsemi)",
                  "D1/D3=+15V 基准；D5=M4 Vgs 钳位；D6=Q4 偏置基准"),
    "1N4148/100V":   ("开关二极管 1N4148（100V/150mA）", "安森美 (onsemi)",
                  "D3=+15V 温补；D4=输入负向钳位到 GND"),
    "100uF/35V": ("电解电容 100µF/35V（+15V 退耦）", "艾华集团 (Aihua)", ""),
    "22uF/450V": ("电解电容 22µF/450V（+145V 母线退耦）", "江海电容 (Jianghai)",
                  "正端接 +145V，负端接 GND"),
    "100nF/630V": ("薄膜电容 100nF/630V（MKS/FKP）", "维玛 (WIMA) MKS4/FKP2", "+145V 母线高频退耦"),
    "10nF/630V":  ("薄膜电容 10nF/630V", "维玛 (WIMA) MKP10", "Zobel 网络（与 R48/R49 串联）"),
    "1nF/100V":   ("瓷片电容 1nF/100V（NP0/C0G）", "风华高科",
                  "C13 主极点补偿 /NI→GND，交叉频率≈48kHz"),
    "4.7pF/500V/C0G": ("瓷片电容 4.7pF/500V（C0G）", "风华高科", "C5 超前补偿，带宽不足时改 10pF"),
    "100nF/50V":  ("瓷片电容 100nF/50V", "风华高科", "+15V 本地退耦"),
    "4A/250V 快断": ("保险丝 4A/250V 快断 + 5x20 座", "力特 (Littelfuse) 111 系列", "+145V 入线过流保护"),
    "IN 0~+4.3V": ("BNC 同轴插座（50Ω）", "安费诺 (Amphenol) 031-5539", "信号输入 0~+4.2V"),
    "OUT":        ("接线端子 2 位 5.0mm（MKDS-1.5-2）", "菲尼克斯 (Phoenix Contact)", "功率输出 0~+130V/2.5A"),
    "HV IN +145V/GND": ("接线端子 2 位 5.0mm（MKDS-1.5-2）", "菲尼克斯 (Phoenix Contact)",
                  "外部仅两线：+145V 与 GND（负轨已删除）"),
    "MountingHole_M4": ("安装孔 M4（PCB 加工成型）", "—（无需采购）", "散热器/机壳安装孔"),
    "10k/0.1%/0.25W/350V":  ("精密金属膜电阻 10kΩ ±0.1%", "威世 (Vishay) PTF56", "增益网络 R5"),
    "300k/0.1%/0.5W/350V":  ("精密金属膜电阻 300kΩ ±0.1%", "威世 (Vishay) PTF56", "增益网络 R6（反馈上臂）"),
    "0.2/10W 无感": ("无感采样电阻 0.2Ω/10W（合金/无感线绕）", "德键电子 (Token)",
                  "R30/R31 限流采样，阈值 0.7V/0.2Ω≈3.5A；禁止普通绕线型"),
    "1.2k/0.5W/350V": ("金属膜电阻 1.2kΩ 0.5W", "国巨 (YAGEO)", "R9：/V2 上拉到 +15V，静态≈2V"),
    "680/1W/350V":   ("金属膜电阻 680Ω 1W", "国巨 (YAGEO)", "R10：Q4 恒流源发射极电阻"),
    "24k/2W/350V":   ("金属膜电阻 24kΩ 2W", "国巨 (YAGEO)", "R11：+145V→/VB5 偏置分压，承压约 130V"),
    "68/0.25W/350V": ("金属膜电阻 68Ω 1/4W", "国巨 (YAGEO)", "R13/R14：Q2/Q3 发射极退化，限流≈34mA"),
    "100k/0.5W/350V":  ("金属膜电阻 100kΩ 0.5W", "国巨 (YAGEO)", "R15：/G1→GND 下拉（M4 关断通路）"),
    "100k/0.25W/350V": ("金属膜电阻 100kΩ 1/4W", "国巨 (YAGEO)", "R17：/Y→GND 下拉（M1 关断通路）"),
    "47/0.25W/350V":   ("金属膜电阻 47Ω 1/4W", "国巨 (YAGEO)", "R16/R18：栅极串联防寄生振荡"),
    "5.1k/2W/350V": ("金属膜电阻 5.1kΩ 2W", "国巨 (YAGEO)",
                  "R38/R39：+145V→+15V 串联泄放（每只承压约 65V）"),
    "5.1/2W/350V": ("金属膜电阻 5.1Ω 2W", "国巨 (YAGEO)", "R48/R49：Zobel 串联电阻（两只并联 2.55Ω）"),
    "0R/2W/350V":  ("零欧电阻 0Ω 2W", "国巨 (YAGEO)", "R50：输出测量/断开跳线"),
}

def mfr_of(val):
    if val in MFR:
        return MFR[val]
    if "0.1%" in val:
        return ("精密金属膜电阻 ±0.1%", "威世 (Vishay) PTF56", "")
    if "1W" in val:
        return ("金属膜电阻 1W 350V", "国巨 (YAGEO)", "")
    if "2W" in val or "/2W" in val:
        return ("金属膜电阻 2W 350V", "国巨 (YAGEO)", "串联分压用，每只承压减半")
    return ("金属膜电阻 1/4W 350V", "国巨 (YAGEO)", "")

FP_NAME = {
    "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal": "轴向 1/4W (DIN0207)",
    "Resistor_THT:R_Axial_DIN0516_L15.5mm_D5.0mm_P20.32mm_Horizontal": "轴向 2W (DIN0516)",
    "Resistor_THT:R_Axial_Power_L20.0mm_W6.4mm_P22.40mm": "功率电阻 L20/P22.4",
    "Package_TO_SOT_THT:TO-247-3_Vertical": "TO-247-3",
    "Package_TO_SOT_THT:TO-126-3_Vertical": "TO-126-3",
    "Diode_THT:D_DO-41_SOD81_P10.16mm_Horizontal": "DO-41",
    "Diode_THT:D_DO-35_SOD27_P7.62mm_Horizontal": "DO-35",
    "Capacitor_THT:CP_Radial_D10.0mm_P5.00mm": "径向 D10/P5",
    "Capacitor_THT:CP_Radial_D16.0mm_P7.50mm": "径向 D16/P7.5",
    "Capacitor_THT:C_Rect_L13.0mm_W5.0mm_P10.00mm_FKS3_FKP3_MKS4": "薄膜 L13/P10",
    "Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm": "瓷片 D5/P5",
    "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm": "SOIC-8",
    "Connector_Coaxial:BNC_Amphenol_031-5539_Vertical": "BNC 立式",
    "TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2_1x02_P5.00mm_Horizontal": "端子 5.0mm",
    "MountingHole:MountingHole_4.3mm_M4": "M4 孔",
    "Fuse:Fuseholder_Clip-5x20mm_Littelfuse_111_Inline_P20.00x5.00mm_D1.05mm_Horizontal": "保险丝座 5x20",
}

CAT_ORDER = ["半导体", "电容", "电阻", "保护", "连接器", "机械件"]
rows = []
for cat in CAT_ORDER:
    cat_rows = []
    for (val, fp), refs in groups.items():
        if cat_of(val) != cat:
            continue
        name, mfr, note = mfr_of(val)
        refs_sorted = sorted(refs, key=refkey)
        cat_rows.append((cat, name, mfr, val, FP_NAME.get(fp, fp),
                         ", ".join(refs_sorted), len(refs), note))
    cat_rows.sort(key=lambda x: refkey(x[5].split(",")[0]))
    rows.extend(cat_rows)

total_qty = sum(r[6] for r in rows)
assert total_qty == 54, "数量合计异常: %d" % total_qty

# ---------- 4. 写工作簿 ----------
wb = openpyxl.Workbook()
ws = wb.active
ws.title = "BOM"

def xl_color(css_hex: str) -> str:
    return "FF" + css_hex.removeprefix("#").upper()

XL_HEADER_BG = xl_color("#4472C4")
XL_SUM_BG = xl_color("#2F5597")
XL_BORDER = xl_color("#BFBFBF")

thin_side = Side(style="thin", color=XL_BORDER)
border_all = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)

HDR = 2
DATA0 = 3
N = len(rows)
LAST = DATA0 + N - 1
SUMR = LAST + 1

ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=9)
ws["A1"] = "PowerAmp_150V 功率放大器 器件 BOM 清单（Rev L / 2026-11-12）"
ws["A1"].font = Font(bold=True, size=14, color="FF1F3864")
ws["A1"].alignment = Alignment(horizontal="center", vertical="center")
ws.row_dimensions[1].height = 26

headers = ["序号", "类别", "名称/型号", "厂家", "规格", "封装", "位号", "数量", "备注"]
for i, h in enumerate(headers, 1):
    c = ws.cell(row=HDR, column=i, value=h)
    c.font = Font(bold=True, color="FFFFFFFF")
    c.fill = PatternFill("solid", fgColor=XL_HEADER_BG)
    c.alignment = Alignment(horizontal="center", vertical="center")
    c.border = border_all

for j, (cat, name, mfr, spec, fp, refs, qty, note) in enumerate(rows):
    r = DATA0 + j
    vals = [j + 1, cat, name, mfr, spec, fp, refs, qty, note]
    for i, v in enumerate(vals, 1):
        c = ws.cell(row=r, column=i, value=v)
        c.border = border_all
        c.font = Font(size=10)
        if i in (1, 8):
            c.alignment = Alignment(horizontal="center", vertical="center")
            if i == 8:
                c.number_format = "0"
        else:
            c.alignment = Alignment(horizontal="left", vertical="center", wrap_text=(i == 9))
    if j % 2 == 1:
        for i in range(1, 10):
            ws.cell(row=r, column=i).fill = PatternFill("solid", fgColor=xl_color("#F5F8FC"))

ws.cell(row=SUMR, column=1, value="合计")
ws.merge_cells(start_row=SUMR, start_column=1, end_row=SUMR, end_column=2)
ws.cell(row=SUMR, column=7, value="共 %d 个条目 / 54 个器件位" % N)
ws.cell(row=SUMR, column=8, value=total_qty)
ws.cell(row=SUMR, column=9, value="Rev L：彻底单电源，全共源单管对（M4 PMOS + M1 NMOS），负轨删除")
for i in range(1, 10):
    c = ws.cell(row=SUMR, column=i)
    c.font = Font(bold=True, color="FFFFFFFF")
    c.fill = PatternFill("solid", fgColor=XL_SUM_BG)
    c.alignment = Alignment(horizontal="center" if i in (1, 2, 8) else "left", vertical="center")
    c.border = Border(left=thin_side, right=thin_side, top=Side(style="medium", color=XL_SUM_BG), bottom=thin_side)
ws.cell(row=SUMR, column=8).number_format = "0"

ws.auto_filter.ref = "A%d:I%d" % (HDR, LAST)
ws.freeze_panes = "A%d" % DATA0

widths = {"A": 6, "B": 10, "C": 36, "D": 24, "E": 20, "F": 20, "G": 20, "H": 7, "I": 44}
for col, w in widths.items():
    ws.column_dimensions[col].width = w

ws.page_setup.orientation = "landscape"
ws.page_setup.fitToWidth = 1
ws.page_setup.fitToHeight = 0
ws.sheet_properties.pageSetUpPr.fitToPage = True

wb.properties.title = "PowerAmp_150V BOM清单 Rev L"
OUT = "E:/WorkBuddy-file/PowerAmp_150V/PowerAmp_150V_BOM清单_RevL.xlsx"
wb.save(OUT)
print("已生成:", OUT, " 条目:", N, " 器件总数:", total_qty)
