# -*- coding: utf-8 -*-
"""Rev M：修复上管驱动致命缺陷——Q4 由 PNP 恒流源改为 NPN 射随器上拉

背景（Rev L 审查结论）：
  /G1 需要摆到 +144.9V 才能关断 M4，但 Q4(PNP) 基极钳在 /VB5=+130V，
  集电极最高只能到 ~130.7V（BC 结正偏钳位）→ M4 的 Vgs 永远 ≤ −4V，常通。

改动：
  删除：Q4(PNP MJE350)、R11 24k、D6 1N4744A、/VB5 网全部（3 标签+3 电源符号+7 导线）
  新增/重置：
    Q4 → MJE340 NPN 射随器 @ (469.9,97.79) rot=0
         C(472.44,92.71) → +145V 电源符号
         E(472.44,102.87) → /G1 标签
         B(464.82,97.79)  → R10 2.2k → +145V；D7 1N4148 A→B、K→/G1
    R10 → 2.2k/0.5W/350V @ (464.82,92.71) rot=90（pin1 上接 +145V，pin2 下接 B）
    D7  → 1N4148/100V   @ (464.82,102.87) rot=270（A 上接 B 节点，K 下接 /G1）
    导线 (464.82,96.52)-(464.82,99.06)：R10.2 → D7.A（穿过 Q4.B 引脚）
  文字：标题 Rev L→M；注释 5 改写；title_block rev→M
"""
import sys, re, uuid
sys.path.insert(0, 'tools')
import kisch

SRC = 'PowerAmp_150V.kicad_sch'
t = open(SRC, encoding='utf-8').read()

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

def nu():
    return str(uuid.uuid4())

def find_ref(ref):
    i = t.find('(property "Reference" "%s"' % ref)
    if i < 0:
        return None, None
    st = t.rfind('\n\t(symbol', 0, i)
    return st, blk_span(t, st + 2) + 1

def sym_pos(st, en):
    m = re.search(r'\n\t\t\(at ([\-\d\.]+) ([\-\d\.]+)(?: (\d+))?\)', t[st:en])
    return float(m.group(1)), float(m.group(2)), int(m.group(3) or 0)

sch = kisch.Sch('.')

def pins_of(ref):
    st, en = find_ref(ref)
    b = t[st:en]
    lib = re.search(r'\(lib_id "([^"]+)"', b).group(1)
    if lib.startswith('power:'):
        x, y, a = sym_pos(st, en)
        return {1: (round(x, 2), round(y, 2))}
    ang = sym_pos(st, en)[2]
    mir = 'y' if '(mirror y)' in b else ('x' if '(mirror x)' in b else None)
    ln, sn = lib.split(':')
    node = sch._reg(lib, ln, sn)
    ps = kisch.sym_pins(node)
    x, y, a = sym_pos(st, en)
    out = {}
    for num, p in ps.items():
        ax, ay = kisch.pin_abs(x, y, ang, mir, p[0], p[1])
        out[num] = (round(ax, 2), round(ay, 2))
    return out

# ============ 1) 删除 ============
dels = []   # (st, en) 收集后一次性倒序删

# 1.1 符号：Q4 / R10 / R11 / D6
for ref in ('Q4', 'R10', 'R11', 'D6'):
    st, en = find_ref(ref)
    assert st is not None, ref
    dels.append((st, en))
    print('删符号', ref)

# 1.2 电源符号：#PWR314 / #PWR303 / #PWR317
for pwr_ref in ('#PWR314', '#PWR303', '#PWR317'):
    i = t.find('(property "Reference" "%s"' % pwr_ref)
    assert i >= 0, pwr_ref
    st = t.rfind('\n\t(symbol', 0, i)
    en = blk_span(t, st + 2) + 1
    dels.append((st, en))
    print('删电源符号', pwr_ref)

# 1.3 导线（无序端点对匹配）
DEL_WIRES = [
    ((467.36, 105.41), (467.36, 102.87)),   # 旧 Q4.C → G1 标签
    ((467.36, 92.71),  (467.36, 90.17)),    # 旧 Q4.E → R10.2
    ((467.36, 81.28),  (467.36, 82.55)),    # R10.1 → +145V(#PWR314)
    ((474.98, 97.79),  (483.87, 97.79)),    # Q4.B → R11.1
    ((492.76, 97.79),  (491.49, 97.79)),    # R11.2 → GND(#PWR303)
    ((637.54, 76.20),  (641.35, 76.20)),    # D6.2 → VB5 标签
    ((648.97, 76.20),  (652.78, 76.20)),    # D6.1 → +145V(#PWR317)
]
nw = 0
for m in re.finditer(r'\n\t\(wire\b', t):
    st = m.start() + 2; en = blk_span(t, st) + 1
    pts = re.findall(r'\(xy ([\-\d\.]+) ([\-\d\.]+)\)', t[st:en])
    if len(pts) != 2:
        continue
    a = (round(float(pts[0][0]), 2), round(float(pts[0][1]), 2))
    b = (round(float(pts[1][0]), 2), round(float(pts[1][1]), 2))
    if (a, b) in DEL_WIRES or (b, a) in DEL_WIRES:
        dels.append((st, en)); nw += 1
assert nw == len(DEL_WIRES), '导线匹配 %d/%d' % (nw, len(DEL_WIRES))
print('删导线', nw, '段')

# 1.4 标签：VB5 ×3 + 旧 G1
DEL_LABELS = [('VB5', 478.79, 97.79), ('VB5', 482.60, 97.79),
              ('VB5', 637.54, 76.20), ('G1', 467.36, 105.41)]
nl = 0
for m in re.finditer(r'\n\t\(label "([^"]+)"\n\t\t\(at ([\-\d\.]+) ([\-\d\.]+)', t):
    nm = m.group(1); x = round(float(m.group(2)), 2); y = round(float(m.group(3)), 2)
    if (nm, x, y) in DEL_LABELS:
        st = m.start() + 2; en = blk_span(t, st) + 1
        dels.append((st, en)); nl += 1
assert nl == len(DEL_LABELS), '标签匹配 %d/%d' % (nl, len(DEL_LABELS))
print('删标签', nl, '个')

# 一次性倒序删除
for st, en in sorted(set(dels), key=lambda p: -p[0]):
    t = del_span(t, st, en)
print('删除完成，共 %d 块' % len(set(dels)))

# ============ 2) 新增 ============
def clone(src_ref, newref, value, at, ang, lib_id=None):
    global t
    st, en = find_ref(src_ref)
    assert st is not None, src_ref
    sx, sy, sang = sym_pos(st, en)
    blk = t[st:en]
    blk = re.sub(r'\(uuid "[0-9a-f\-]+"\)', lambda m: '(uuid "%s")' % nu(), blk)
    blk = re.sub(r'\n\t\t\(at [\-\d\.]+ [\-\d\.]+ \d+\)',
                 '\n\t\t(at %.2f %.2f %d)' % (at[0], at[1], ang), blk, count=1)
    blk = re.sub(r'\(property "Reference" "[^"]+"',
                 '(property "Reference" "%s"' % newref, blk, count=1)
    blk = re.sub(r'\(property "Value" "[^"]*"',
                 '(property "Value" "%s"' % value, blk, count=1)
    if lib_id:
        blk = re.sub(r'\(lib_id "[^"]+"\)', '(lib_id "%s")' % lib_id, blk, count=1)
    blk = blk.replace('(reference "%s")' % src_ref, '(reference "%s")' % newref)
    dx, dy = at[0] - sx, at[1] - sy
    for prop in ('Reference', 'Value', 'Footprint', 'Datasheet', 'Description'):
        m2 = re.search(r'(\(property "%s" "[^"]*"\n\s*\(at )([\-\d\.]+) ([\-\d\.]+)( \d+\))' % prop, blk)
        if m2:
            blk = blk[:m2.start()] + '%s%.2f %.2f%s' % (
                m2.group(1), float(m2.group(2)) + dx, float(m2.group(3)) + dy, m2.group(4)) + blk[m2.end():]
    e2 = find_ref(src_ref)[1]
    t = t[:e2] + '\n\t' + blk + t[e2:]
    print('  新增 %-6s %-14s @(%7.2f,%7.2f) a%d' % (newref, value, at[0], at[1], ang))

def add_wire(x1, y1, x2, y2):
    global t
    blk = ('\n\t(wire\n\t\t(pts\n\t\t\t(xy %.2f %.2f) (xy %.2f %.2f)\n\t\t)\n'
           '\t\t(stroke\n\t\t\t(width 0)\n\t\t\t(type default)\n\t\t)\n'
           '\t\t(uuid "%s")\n\t)' % (x1, y1, x2, y2, nu()))
    idx = t.rindex('\n\t(sheet_instances')
    t = t[:idx] + blk + t[idx:]

def add_label(name, x, y, ang=0):
    global t
    blk = ('\n\t(label "%s"\n\t\t(at %.2f %.2f %d)\n\t\t(effects\n\t\t\t(font\n'
           '\t\t\t\t(size 1.27 1.27)\n\t\t\t)\n\t\t\t(justify left bottom)\n\t\t)\n'
           '\t\t(uuid "%s")\n\t)' % (name, x, y, ang, nu()))
    idx = t.rindex('\n\t(sheet_instances')
    t = t[:idx] + blk + t[idx:]

# 2.1 Q4 → MJE340 NPN（从 Q3 克隆）
clone('Q3', 'Q4', 'MJE340', (469.90, 97.79), 0)
q4p = pins_of('Q4')
assert q4p['1'] == (472.44, 102.87) and q4p['2'] == (472.44, 92.71) and q4p['3'] == (464.82, 97.79), q4p

# 2.2 R10 → 2.2k（从 R7 克隆；Device:R 库符号引脚竖直，rot=0 → pin1 上 / pin2 下）
clone('R7', 'R10', '2.2k/0.5W/350V', (464.82, 92.71), 0)
r10p = pins_of('R10')
print('  R10 引脚:', r10p)
assert set(r10p.values()) == {(464.82, 88.90), (464.82, 96.52)}, r10p
# 2.3 D7 → 1N4148（从 D4 克隆；rot=90 → A(pin2) 上 / K(pin1) 下）
clone('D4', 'D7', '1N4148/100V', (464.82, 102.87), 90)
d7p = pins_of('D7')
print('  D7 引脚:', d7p)
assert d7p['2'] == (464.82, 99.06) and d7p['1'] == (464.82, 106.68), d7p

# 2.4 导线：R10.2 → D7.A（穿过 Q4.B 引脚 464.82,97.79）
add_wire(464.82, 96.52, 464.82, 99.06)

# 2.5 标签
add_label('G1', 472.44, 102.87, 0)    # Q4.E → /G1
add_label('G1', 464.82, 106.68, 0)    # D7.K → /G1

# 2.6 电源符号 +145V ×2（克隆现有 +145V）
def find_pwr(value):
    for m in re.finditer(r'\n\t\(symbol\b', t):
        st = m.start() + 2; en = blk_span(t, st) + 1
        b = t[st:en]
        v = re.search(r'\(property "Value" "([^"]*)"', b)
        lib = re.search(r'\(lib_id "([^"]+)"', b)
        if v and lib and v.group(1).strip() == value and \
           (lib.group(1).startswith('power:') or 'PowerAmp' in lib.group(1)):
            return re.search(r'\(property "Reference" "([^"]*)"', b).group(1)
    return None

p145 = find_pwr('+145V')
assert p145, '未找到 +145V 源符号'
pwr_seq = max(int(r) for r in re.findall(r'#PWR(\d+)', t))
def add_pwr(x, y):
    global t, pwr_seq
    pwr_seq += 1
    clone(p145, '#PWR%03d' % pwr_seq, '+145V', (x, y), 0)

add_pwr(472.44, 92.71)   # Q4.C → +145V
add_pwr(464.82, 88.90)   # R10.1 → +145V

# ============ 3) 文字与标题块 ============
# 3.1 标题文字 Rev L → Rev M
old_title = 'OPA192 前级 + +145V 单电源 + 全共源单管对（M4 PMOS 上拉 / M1 NMOS 下拉）   |   Rev L   |   2026-11'
new_title = 'OPA192 前级 + +145V 单电源 + 全共源单管对（M4 PMOS 上拉 / M1 NMOS 下拉）   |   Rev M   |   2026-11'
assert old_title in t
t = t.replace(old_title, new_title, 1)

# 3.2 注释 5 改写
old_n5 = '5.  双 VAS 驱动：Q3(上) / Q2(下)，恒流源 Q4(MJE350)+D6 基准，互补跟随器 Q6/Q7 驱动栅极'
new_n5 = '5.  双 VAS 驱动：Q3(上) / Q2(下)；/G1 由 Q3 拉低、NPN 射随器 Q4(MJE340)+R10 2.2k 拉高（D7 防护 BE 反偏）；/Y 由互补跟随器 Q6/Q7 驱动'
assert old_n5 in t
t = t.replace(old_n5, new_n5, 1)

# 3.3 title_block
t = t.replace('(rev "L")', '(rev "M")', 1)
t = t.replace('(date "2026-11-12")', '(date "2026-11-13")', 1)

open(SRC, 'w', encoding='utf-8', newline='').write(t)
print('已写入', SRC)
