# -*- coding: utf-8 -*-
"""Rev L 第一步（v2）：彻底单电源 + 单管对（M1 NMOS 下拉 + M4 PMOS 上拉，全共源）
删除：M2/M3/M5/M6、Q3~Q12 全部驱动/限流/温控管、U2(MC33063) 整块、−12V 全部器件、
      RV1/C13/C14/C8/R8（偏置与补偿，重建）、死网标签
保留：U1 前级（改 OPA192 RRIO）、Q1(+15V)、M1(IRFP450)、M4(IXTH16P50)、
      R30/R31(0.2Ω 取样)、D5/D6(15V 稳压)、R33/R36/J4/D15(输出温度监视)、
      R48/R49/R50/C15(Zobel)、F1/D16/J2(输出网络)、D4(输入钳位，改接 GND)
随后按锚点迭代清理悬空导线/结点/标签/电源符号
"""
import re, sys

SRC = 'PowerAmp_150V.kicad_sch'
s = open(SRC, encoding='utf-8').read()

def blk_span(text, st):
    j = st; d = 0
    while True:
        c = text[j]
        if c == '"':
            j += 1
            while text[j] != '"': j += 1
        elif c == '(': d += 1
        elif c == ')':
            d -= 1
            if d == 0: return j
        j += 1

def del_span(text, st, en):
    k = st
    while k > 0 and text[k-1] in '\n\t': k -= 1
    return text[:k] + text[en:]

# ---------- 1) 删除符号 ----------
DELETE_REFS = ['M2','M3','M5','M6',
               'Q3','Q4','Q5','Q6','Q7','Q8','Q9','Q10','Q11','Q12',
               'RV1','C13','C14','C8','R8',
               'C3','C4','C7','C10','C12','C16','C17','C18','C19',
               'U2','L2','D19','R52','R53','R54','#FLG063',
               'R10','R11','R14','R15','R16','R17','R18','R19','R20',
               'R21','R22','R23','R24','R25','R26','R27','R28','R29',
               'R32','R34','R35','R42','R43','R44','R45','R46','R47',
               'R33','R36','J4','D15']

spans = []
for m in re.finditer(r'\n\t\(symbol\b', s):
    st = m.start() + 2
    en = blk_span(s, st) + 1
    b = s[st:en]
    ref = re.search(r'\(property "Reference" "([^"]+)"', b)
    val = re.search(r'\(property "Value" "([^"]*)"', b)
    lib = re.search(r'\(lib_id "([^"]+)"', b)
    if not (ref and lib):
        continue
    r = ref.group(1)
    if r in DELETE_REFS:
        spans.append((st, en, 'ref ' + r))
        continue
    # -12V 电源符号
    if '(lib_id "power:' in b or '(lib_id "PowerAmp:' in b:
        if val and val.group(1).strip() == '-12V':
            spans.append((st, en, 'pwr -12V ' + r))

for st, en, why in sorted(spans, key=lambda t: -t[0]):
    s = del_span(s, st, en)
print('删除符号 %d 个' % len(spans))

# ---------- 2) 删除死网标签 ----------
DEAD_LABELS = {'SP','B9','D8','D9','CL1','CL2','E3','E4','TAIL',
               'LB1','LB2','SW2','SU','SL','S1','S2','S3','S4','S5','S6',
               'G1','G1A','G1B','G1C','G2','G2A','G2B','G2C','NZ','VIN_A'}
lspans = []
for kind in ('label', 'global_label'):
    for m in re.finditer(r'\n\t\((%s) "' % kind, s):
        st = m.start() + 2
        en = blk_span(s, st) + 1
        b = s[st:en]
        nm = re.match(r'\((?:label|global_label) "([^"]*)"', b)
        if nm and nm.group(1) in DEAD_LABELS:
            lspans.append((st, en))
for st, en in sorted(lspans, key=lambda t: -t[0]):
    s = del_span(s, st, en)
print('删除标签 %d 个' % len(lspans))

# ---------- 3) 删除舞台区陈旧说明文字 + 全部区域导线/结点/标签/电源符号 ----------
# 功率级区域（全部重画）与 U2 区域
REG = (296, 850, 55, 215)   # x0,x1,y0,y1
REG2 = (8, 115, 198, 272)
def in_reg(x, y):
    return (REG[0] <= x <= REG[1] and REG[2] <= y <= REG[3]) or \
           (REG2[0] <= x <= REG2[1] and REG2[2] <= y <= REG2[3])

dspans = []
for m in re.finditer(r'\n\t\(text "', s):
    st = m.start() + 2
    en = blk_span(s, st) + 1
    at = re.search(r'\(at ([\-\d\.]+) ([\-\d\.]+)', s[st:en])
    if not at:
        continue
    x, y = float(at.group(1)), float(at.group(2))
    if in_reg(x, y):
        dspans.append((st, en))
for kind in ('wire', 'junction', 'label', 'global_label', 'no_connect'):
    for m in re.finditer(r'\n\t\((%s)\b' % kind, s):
        st = m.start() + 2
        en = blk_span(s, st) + 1
        b = s[st:en]
        pts = [(float(a), float(b2)) for a, b2 in re.findall(r'\(xy ([\-\d\.]+) ([\-\d\.]+)\)', b)]
        at = re.search(r'\(at ([\-\d\.]+) ([\-\d\.]+)', b)
        if at:
            pts.append((float(at.group(1)), float(at.group(2))))
        if pts and all(in_reg(x, y) for x, y in pts):
            dspans.append((st, en))
# 区域内电源符号
for m in re.finditer(r'\n\t\(symbol\b', s):
    st = m.start() + 2
    en = blk_span(s, st) + 1
    b = s[st:en]
    if '(lib_id "power:' not in b:
        continue
    at = re.search(r'\n\t\t\(at ([\-\d\.]+) ([\-\d\.]+)', b)
    if at and in_reg(float(at.group(1)), float(at.group(2))):
        dspans.append((st, en))
for st, en in sorted(set(dspans), key=lambda t: -t[0]):
    s = del_span(s, st, en)
print('删除区域元素 %d 个（含导线/结点/标签/文字/电源符号）' % len(set(dspans)))

# ---------- 4) 锚点迭代清理 ----------
sys.path.insert(0, 'tools')
import kisch
sch = kisch.Sch('.')

def parse():
    syms, wires, juncs, labs = [], [], [], []
    for m in re.finditer(r'\n\t\(symbol\b', s):
        st = m.start() + 2; en = blk_span(s, st) + 1
        syms.append((st, en, s[st:en]))
    for m in re.finditer(r'\n\t\(wire\b', s):
        st = m.start() + 2; en = blk_span(s, st) + 1
        pts = re.findall(r'\(xy ([\-\d\.]+) ([\-\d\.]+)\)', s[st:en])
        if len(pts) == 2:
            wires.append((st, en, (float(pts[0][0]), float(pts[0][1])),
                          (float(pts[1][0]), float(pts[1][1]))))
    for m in re.finditer(r'\n\t\(junction\b', s):
        st = m.start() + 2; en = blk_span(s, st) + 1
        at = re.search(r'\(at ([\-\d\.]+) ([\-\d\.]+)\)', s[st:en])
        if at:
            juncs.append((st, en, (float(at.group(1)), float(at.group(2)))))
    for kind in ('label', 'global_label'):
        for m in re.finditer(r'\n\t\((%s) "' % kind, s):
            st = m.start() + 2; en = blk_span(s, st) + 1
            at = re.search(r'\(at ([\-\d\.]+) ([\-\d\.]+)', s[st:en])
            nm = re.match(r'\((?:label|global_label) "([^"]*)"', s[st:en])
            if at and nm:
                labs.append((st, en, nm.group(1), (float(at.group(1)), float(at.group(2)))))
    return syms, wires, juncs, labs

def sym_pins_of(b):
    if '(lib_id "power:' in b or '(lib_id "PowerAmp:' in b:
        at = re.search(r'\n\t\t\(at ([\-\d\.]+) ([\-\d\.]+)', b)
        return [(float(at.group(1)), float(at.group(2)))] if at else []
    lib = re.search(r'\(lib_id "([^"]+)"', b)
    at = re.search(r'\n\t\t\(at ([\-\d\.]+) ([\-\d\.]+)(?: (\d+))?\)', b)
    if not lib or not at:
        return []
    ang = int(at.group(3) or 0)
    mir = 'y' if '(mirror y)' in b else ('x' if '(mirror x)' in b else None)
    ln, sn = lib.group(1).split(':')
    try:
        node = sch._reg(lib.group(1), ln, sn)
        pins = kisch.sym_pins(node)
    except Exception:
        return []
    out = []
    for num, p in pins.items():
        ax, ay = kisch.pin_abs(float(at.group(1)), float(at.group(2)), ang, mir, p[0], p[1])
        out.append((round(ax, 2), round(ay, 2)))
    return out

def on_seg(pt, seg):
    (x, y), (p1, p2) = pt, seg
    (x1, y1), (x2, y2) = p1, p2
    if abs(x2 - x1) < 1e-9 and abs(y2 - y1) < 1e-9:
        return False
    return (min(x1, x2) - 0.02 <= x <= max(x1, x2) + 0.02 and
            min(y1, y2) - 0.02 <= y <= max(y1, y2) + 0.02 and
            abs((x2 - x1) * (y - y1) - (y2 - y1) * (x - x1)) < 0.05)

for ROUND in range(3):
    syms, wires, juncs, labs = parse()
    anchors = set()
    for st, en, b in syms:
        for p in sym_pins_of(b):
            anchors.add(p)
    for st, en, nm, pt in labs:
        anchors.add(pt)

    live = [False] * len(wires)
    for it in range(8):
        changed = False
        for i, (st, en, p1, p2) in enumerate(wires):
            if live[i]:
                continue
            ok = (p1 in anchors and p2 in anchors) or \
                 any(on_seg(a, (p1, p2)) for a in anchors)
            if ok:
                live[i] = True
                changed = True
        newa = set()
        for i, (st, en, p1, p2) in enumerate(wires):
            if live[i]:
                newa.add(p1); newa.add(p2)
        for j, (st, en, q1, q2) in enumerate(wires):
            for q in (q1, q2):
                for i, (st, en, p1, p2) in enumerate(wires):
                    if live[i] and i != j and on_seg(q, (p1, p2)):
                        newa.add(q)
        if newa - anchors:
            anchors |= newa
            changed = True
        if not changed:
            break

    dead_w = [(st, en) for i, (st, en, p1, p2) in enumerate(wires) if not live[i]]
    live_segs = [(p1, p2) for i, (st, en, p1, p2) in enumerate(wires) if live[i]]
    dead_j = []
    for st, en, pt in juncs:
        n = sum(1 for seg in live_segs if on_seg(pt, seg))
        for seg in live_segs:
            if pt == seg[0] or pt == seg[1]:
                n += 1
        if n < 2:
            dead_j.append((st, en))
    dead_l = []
    for st, en, nm, pt in labs:
        hit = any(pt == p for p in anchors) or any(on_seg(pt, seg) for seg in live_segs)
        if not hit:
            dead_l.append((st, en))
    all_dead = dead_w + dead_j + dead_l
    for st, en in sorted(all_dead, key=lambda t: -t[0]):
        s = del_span(s, st, en)
    print('第 %d 轮：删导线 %d、结点 %d、标签 %d' % (ROUND + 1, len(dead_w), len(dead_j), len(dead_l)))

# ---------- 5) 孤立电源符号 ----------
syms, wires, juncs, labs = parse()
all_pts = set()
for st, en, b in syms:
    for p in sym_pins_of(b):
        all_pts.add(p)
for st, en, nm, pt in labs:
    all_pts.add(pt)
dead_p = []
for st, en, b in syms:
    if '(lib_id "power:' in b:
        pins = sym_pins_of(b)
        ref = re.search(r'\(property "Reference" "([^"]+)"', b).group(1)
        val = re.search(r'\(property "Value" "([^"]*)"', b).group(1)
        if pins and not any(any(on_seg(p, seg) for seg in [(p1, p2) for st2, en2, p1, p2 in wires]) or p in all_pts for p in pins):
            dead_p.append((st, en, ref + ' ' + val))
for st, en, why in sorted(dead_p, key=lambda t: -t[0]):
    s = del_span(s, st, en)
print('删除孤立电源符号 %d 个' % len(dead_p))

# ---------- 6) U1 改 OPA192（RRIO，单电源），值更新 ----------
i = s.find('(property "Reference" "U1"')
st = s.rfind('\n\t(symbol', 0, i)
en = blk_span(s, st + 2) + 1
blk = s[st:en]
nblk = blk.replace('(property "Value" "OPA604AU"', '(property "Value" "OPA192IDR"', 1)
assert nblk != blk
s = s[:st] + nblk + s[en:]
print('U1: OPA604AU -> OPA192IDR')

open(SRC, 'w', encoding='utf-8', newline='').write(s)
print('已写入', SRC, len(s), '字符')
