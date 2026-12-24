# -*- coding: utf-8 -*-
"""PowerAmp_150V Rev H 器件 BOM 清单生成脚本（openpyxl 直写）"""
import sys, os

try:
    import openpyxl
except ImportError:
    import subprocess
    subprocess.check_call([sys.executable, "-m", "pip", "install", "--quiet", "openpyxl>=3.1.0"])
    import openpyxl

from openpyxl.styles import Font, PatternFill, Alignment, Side, Border
from openpyxl.utils import get_column_letter

# ---------- 1. 从 Rev H 原理图提取器件 ----------
PROJ = "E:/WorkBuddy-file/PowerAmp_150V"
sys.path.insert(0, os.path.join(PROJ, "tools"))
import kisch

t = open(os.path.join(PROJ, "PowerAmp_150V.kicad_sch"), encoding="utf-8").read()
tree = kisch.parse(t)

def props(n):
    d = {}
    for c in n[1:]:
        if isinstance(c, list) and c[0] == "property":
            d[c[1].strip('"')] = c[2].strip('"')
    return d

items = []   # (ref, value, lib_id, footprint)
for n in tree[1:]:
    if isinstance(n, list) and n[0] == "symbol":
        p = props(n)
        r = p.get("Reference", "")
        if r.startswith("#") or not r:
            continue
        lib = [c[1].strip('"') for c in n[1:] if isinstance(c, list) and c[0] == "lib_id"][0]
        items.append((r, p.get("Value", ""), lib, p.get("Footprint", "")))

assert len(items) == 93, "器件数异常: %d" % len(items)

# ---------- 2. 按规格聚合 ----------
def refkey(ref):
    import re
    m = re.match(r"([A-Z]+)(\d+)$", ref)
    return (m.group(1), int(m.group(2))) if m else (ref, 0)

groups = {}
for ref, val, lib, fp in items:
    key = (val, fp)
    groups.setdefault(key, []).append(ref)

# ---------- 3. 厂家 / 名称 / 类别 / 备注映射（key = Value 字段） ----------
V = "国巨 (YAGEO)"       # 金属膜常规
V2 = "风华高科"           # 瓷片
VW = "威世 (Vishay)"      # 精密
VT = "德键电子 (Token)"    # 无感功率
CAT_MAP = {
    "半导体": ("OPA604AU", "IRFP450", "IXTH16P50", "MJE340", "MJE350",
              "MPSA42", "MPSA92", "1N4744A 15V/1W", "1N4148/100V"),
    "电容": ("100uF/35V", "10uF/450V", "100nF/630V", "10nF/630V", "220nF/100V",
             "22pF/500V", "22pF/100V", "100nF/50V", "2.2uF/63V"),
    "电阻": tuple(val for (val, fp) in groups if val.startswith(("0.22", "0.1/", "22/", "680", "1.1k", "1k", "15k",
                                                      "330", "10k", "300k", "3.3k", "68/", "4.7k",
                                                      "100k", "7.5k", "9.1k", "20k", "5.1/"))),
    "电感/电位器": ("2.2uH/8A", "1k/0.5W"),
    "连接器": ("IN ±4.5V", "OUT", "HV IN ±150V", "温控开关"),
    "机械件": ("MountingHole_M4",),
}

def cat_of(val):
    for cat, vals in CAT_MAP.items():
        if val in vals:
            return cat
    return "其他"

MFR = {  # Value -> (名称/型号, 厂家, 备注)
    "OPA604AU":      ("运放 OPA604AU（高保真音频 FET 输入）", "德州仪器 (TI)", "±15V 供电由板上辅助电源产生"),
    "IRFP450":       ("MOSFET IRFP450（N 沟道 500V/14A）", "英飞凌 (Infineon, 原IR)", "3 只并联，须装同一散热器；线性区 SOA 有限"),
    "IXTH16P50":     ("MOSFET IXTH16P50（P 沟道 -500V/-16A）", "艾赛斯 (IXYS)", "3 只并联，与 IRFP450 对称"),
    "MJE340":        ("三极管 MJE340（NPN 300V/0.5A）", "安森美 (onsemi)", "Q5 须热耦合到输出管散热器"),
    "MJE350":        ("三极管 MJE350（PNP -300V/-0.5A）", "安森美 (onsemi)", ""),
    "MPSA42":        ("三极管 MPSA42（NPN 300V/0.5A）", "安森美 (onsemi)", ""),
    "MPSA92":        ("三极管 MPSA92（PNP -300V/-0.5A）", "安森美 (onsemi)", "Q12 用于过温关断"),
    "1N4744A 15V/1W":("稳压二极管 1N4744A（15V/1W）", "安森美 (onsemi)", "D5/D6 为栅源 15V 钳位"),
    "1N4148/100V":   ("开关二极管 1N4148（100V/150mA）", "安森美 (onsemi)", "输入钳位"),
    "100uF/35V":     ("电解电容 100µF/35V（±15V 退耦）", "艾华集团 (Aihua)", ""),
    "10uF/450V":     ("电解电容 10µF/450V（±150V 母线退耦）", "江海电容 (Jianghai)", "极性：+ 端接 GND / +150V，负端接负轨"),
    "100nF/630V":    ("薄膜电容 100nF/630V（MKS/FKP）", "维玛 (WIMA) MKS4/FKP2", "±150V 母线高频退耦"),
    "10nF/630V":     ("薄膜电容 10nF/630V", "维玛 (WIMA) MKP10", "Zobel 网络（与 R48/R49 串联）"),
    "220nF/100V":    ("薄膜电容 220nF/100V", "维玛 (WIMA) MKS2", "偏置旁路"),
    "22pF/500V":     ("瓷片电容 22pF/500V（NP0）", "风华高科", "高频补偿（C13）"),
    "22pF/100V":     ("瓷片电容 22pF/100V（NP0）", "风华高科", "环路补偿（C5），带宽不足时改 10pF"),
    "100nF/50V":     ("瓷片电容 100nF/50V", "风华高科", ""),
    "2.2uF/63V":     ("电解电容 2.2µF/63V", "艾华集团 (Aihua)", "环路补偿"),
    "2.2uH/8A":      ("功率电感 2.2µH/8A", "Fastron 07M 系列", "输出隔离电感"),
    "1k/0.5W":       ("电位器 1kΩ（3296W，建议换 3590S 多圈）", "伯恩斯 (Bourns) 3296W", "静态偏置整定：从 1k 端向下调，盯 R30 压降 10~30mV"),
    "0.22/5W 无感":  ("无感采样电阻 0.22Ω/5W（合金/无感线绕）", "德键电子 (Token)", "MOSFET 源极均流，禁止普通绕线型"),
    "0.1/10W 无感":  ("无感采样电阻 0.1Ω/10W（合金/无感线绕）", "德键电子 (Token)", "输出汇流检测，禁止普通绕线型"),
    "IN ±4.5V":      ("BNC 同轴插座（50Ω）", "安费诺 (Amphenol) 031-5539", "信号输入"),
    "OUT":           ("接线端子 2 位 5.0mm（MKDS-1.5-2）", "菲尼克斯 (Phoenix Contact)", "功率输出"),
    "HV IN ±150V":   ("接线端子 3 位 5.0mm（MKDS-1.5-3）", "菲尼克斯 (Phoenix Contact)", "+150V/GND/-150V 输入"),
    "温控开关":       ("排针 1×2 2.54mm", "长江连接器 (CJT)", "配外接常开型 80°C 温控开关（如 KSD9700 80°C 常开）"),
    "MountingHole_M4": ("安装孔 M4（PCB 加工成型）", "—（无需采购）", "散热器/机壳安装孔"),
    "10k/0.1%/0.25W/350V":  ("精密金属膜电阻 10kΩ ±0.1%", "威世 (Vishay) PTF56", "增益网络"),
    "300k/0.1%/0.5W/350V":  ("精密金属膜电阻 300kΩ ±0.1%", "威世 (Vishay) PTF56", "增益网络"),
}

def mfr_of(val):
    if val in MFR:
        return MFR[val]
    # 常规电阻/电容
    if val.startswith(("0.22", "0.1/")):
        return ("无感采样电阻（合金/无感线绕）", "德键电子 (Token)", "")
    if "0.1%" in val:
        return ("精密金属膜电阻 ±0.1%", "威世 (Vishay) PTF56", "")
    if val.endswith("2W/350V") or "/2W" in val:
        return ("金属膜电阻 2W 350V", "国巨 (YAGEO)", "串联分压用，每只承压减半")
    return ("金属膜电阻 1/4W 350V", "国巨 (YAGEO)", "")

def spec_of(val):
    """把 Value 拆成规格描述"""
    if "/" in val and any(k in val for k in ("W/",)):
        return val
    return val

# 行数据：(类别, 名称, 厂家, 规格, 封装, 位号, 数量, 备注)
FP_NAME = {
    "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal": "轴向 1/4W (DIN0207)",
    "Resistor_THT:R_Axial_DIN0516_L15.5mm_D5.0mm_P20.32mm_Horizontal": "轴向 2W (DIN0516)",
    "Resistor_THT:R_Axial_Power_L20.0mm_W6.4mm_P22.40mm": "功率电阻 L20/P22.4",
    "Potentiometer_THT:Potentiometer_Bourns_3296W_Vertical": "3296W 立式",
    "Package_TO_SOT_THT:TO-247-3_Vertical": "TO-247-3",
    "Package_TO_SOT_THT:TO-126-3_Vertical": "TO-126-3",
    "Package_TO_SOT_THT:TO-92_Inline": "TO-92",
    "Diode_THT:D_DO-41_SOD81_P10.16mm_Horizontal": "DO-41",
    "Diode_THT:D_DO-35_SOD27_P7.62mm_Horizontal": "DO-35",
    "Capacitor_THT:CP_Radial_D10.0mm_P5.00mm": "径向 D10/P5",
    "Capacitor_THT:CP_Radial_D16.0mm_P7.50mm": "径向 D16/P7.5",
    "Capacitor_THT:C_Rect_L13.0mm_W5.0mm_P10.00mm_FKS3_FKP3_MKS4": "薄膜 L13/P10",
    "Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm": "瓷片 D5/P5",
    "Inductor_THT:L_Radial_D10.0mm_P5.00mm_Fastron_07M": "径向 D10/P5",
    "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm": "SOIC-8",
    "Connector_Coaxial:BNC_Amphenol_031-5539_Vertical": "BNC 立式",
    "TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2_1x02_P5.00mm_Horizontal": "端子 5.0mm",
    "TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-3_1x03_P5.00mm_Horizontal": "端子 5.0mm",
    "Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical": "排针 2.54mm",
    "MountingHole:MountingHole_4.3mm_M4": "M4 孔",
}

CAT_ORDER = ["半导体", "电容", "电阻", "电感/电位器", "连接器", "机械件"]
rows = []
for cat in CAT_ORDER:
    cat_rows = []
    for (val, fp), refs in groups.items():
        if cat_of(val) != cat:
            continue
        name, mfr, note = mfr_of(val)
        refs_sorted = sorted(refs, key=refkey)
        cat_rows.append((cat, name, mfr, spec_of(val), FP_NAME.get(fp, fp),
                         ", ".join(refs_sorted), len(refs), note))
    # 类内按位号排序
    cat_rows.sort(key=lambda x: refkey(x[5].split(",")[0]))
    rows.extend(cat_rows)

total_qty = sum(r[6] for r in rows)
assert total_qty == 93, "数量合计异常: %d" % total_qty

# ---------- 4. 写工作簿 ----------
wb = openpyxl.Workbook()
ws = wb.active
ws.title = "BOM"

def xl_color(css_hex: str) -> str:
    v = css_hex.removeprefix("#").upper()
    if len(v) != 6:
        raise ValueError(css_hex)
    return "FF" + v

XL_PRIMARY = xl_color("#4472C4")
XL_HEADER_BG = xl_color("#4472C4")
XL_LIGHT = xl_color("#D9E2F3")
XL_SUM_BG = xl_color("#2F5597")
XL_BORDER = xl_color("#BFBFBF")

thin_side = Side(style="thin", color=XL_BORDER)
border_all = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)

# 锚点：第1行标题、第2行表头、第3行起数据、数据后一行合计
HDR = 2
DATA0 = 3
N = len(rows)
LAST = DATA0 + N - 1
SUMR = LAST + 1

# 标题
ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=9)
ws["A1"] = "PowerAmp_150V 功率放大器 器件 BOM 清单（Rev H / 2026-11-12）"
ws["A1"].font = Font(bold=True, size=14, color="FF1F3864")
ws["A1"].alignment = Alignment(horizontal="center", vertical="center")
ws.row_dimensions[1].height = 26

# 表头
headers = ["序号", "类别", "名称/型号", "厂家", "规格", "封装", "位号", "数量", "备注"]
for i, h in enumerate(headers, 1):
    c = ws.cell(row=HDR, column=i, value=h)
    c.font = Font(bold=True, color="FFFFFFFF")
    c.fill = PatternFill("solid", fgColor=XL_HEADER_BG)
    c.alignment = Alignment(horizontal="center", vertical="center")
    c.border = border_all

# 数据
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
        elif i == 7:
            c.alignment = Alignment(horizontal="left", vertical="center")
        else:
            c.alignment = Alignment(horizontal="left", vertical="center", wrap_text=(i == 9))
    # 类别列浅底区分
    if j % 2 == 1:
        for i in range(1, 10):
            ws.cell(row=r, column=i).fill = PatternFill("solid", fgColor=xl_color("#F5F8FC"))

# 合计行（数量为原理图静态快照，直接写值，保证任何预览器可见）
ws.cell(row=SUMR, column=1, value="合计")
ws.merge_cells(start_row=SUMR, start_column=1, end_row=SUMR, end_column=2)
ws.cell(row=SUMR, column=7, value="共 %d 个条目 / 93 个器件位" % N)
ws.cell(row=SUMR, column=8, value=total_qty)
ws.cell(row=SUMR, column=9, value="Rev H：高压电阻已串联化（R38~R49）")
for i in range(1, 10):
    c = ws.cell(row=SUMR, column=i)
    c.font = Font(bold=True, color="FFFFFFFF")
    c.fill = PatternFill("solid", fgColor=XL_SUM_BG)
    c.alignment = Alignment(horizontal="center" if i in (1, 2, 8) else "left", vertical="center")
    c.border = Border(left=thin_side, right=thin_side, top=Side(style="medium", color=XL_SUM_BG), bottom=thin_side)
ws.cell(row=SUMR, column=8).number_format = "0"

# 筛选 + 冻结
ws.auto_filter.ref = "A%d:I%d" % (HDR, LAST)
ws.freeze_panes = "A%d" % DATA0

# 列宽
widths = {"A": 6, "B": 10, "C": 34, "D": 22, "E": 20, "F": 20, "G": 36, "H": 7, "I": 34}
for col, w in widths.items():
    ws.column_dimensions[col].width = w

# 打印设置：横向
ws.page_setup.orientation = "landscape"
ws.page_setup.fitToWidth = 1
ws.page_setup.fitToHeight = 0
ws.sheet_properties.pageSetUpPr.fitToPage = True

wb.properties.title = "PowerAmp_150V BOM清单"
OUT = "E:/WorkBuddy-file/PowerAmp_150V/PowerAmp_150V_BOM清单.xlsx"
wb.save(OUT)
print("已生成:", OUT, " 条目:", N, " 器件总数:", total_qty)
