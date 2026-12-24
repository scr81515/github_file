# -*- coding: utf-8 -*-
"""Rev L 第二步：重建功率级（全共源单管对 + 双 VAS + 跟随器 + 限流）

  上半（PMOS M4 共源，源极 +145V）：
    Q3 MJE340 VAS：B=/NI（R7←U1 输出），E=68Ω→GND，C=/G1
    Q4 MJE350 恒流源：E—680Ω—+145V，B=/VB5（D6 15V 稳压 + R11 24k），C=/G1
    R15 100k /G1→+145V 栅极泄放；D5 15V 稳压 /G1—+145V（|Vgs|≤15V）
  下半（NMOS M1 共源，源极 R31 0.2Ω→GND）：
    Q2 MJE340 VAS：B=/NI，E=68Ω→GND，C=/V2；R9 1.2k /V2→+15V
    Q6/Q7 互补射随：B=/V2，E=/Y；Q6.C=+15V，Q7.C=GND
    R17 100k /Y→GND 泄放
  限流（0.7V/0.2Ω≈3.5A）：
    Q5 MJE340：B=/KUP（M4.D），E=/OUT，C=/NI（上管过流→关 M4、开 M1→输出归零）
    Q8 MJE340：B=/KDN（M1.S），E=GND，C=/Y（下管过流→关 M1）
  取样：R30 0.2Ω M4.D→/OUT；R31 0.2Ω M1.S→GND
  补偿：C13 1nF /NI→GND（主极点 ~48kHz）+ 前端 C5 4.7pF 超前
  U1=OPA192（RRIO），V−=GND；D4 负向钳位改接 GND
"""
import sys, re, uuid, copy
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

def pins_of(ref):
    """返回 {pinnum: (x,y)}（绝对坐标）"""
    st, en = find_ref(ref)
    assert st is not None, ref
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

sch = kisch.Sch('.')

def clone(src_ref, newref, value, at, ang, lib_id=None):
    global t
    st, en = find_ref(src_ref)
    assert st is not None, src_ref
    sx, sy, sang = sym_pos(st, en)
    blk = t[st:en]
    blk = re.sub(r'\(uuid "[0-9a-f\-]+"\)', lambda m: '(uuid "%s")' % nu(), blk)
    blk = re.sub(r'\n\t\t\(at [\-\d\.]+ [\-\d\.]+ \d+\)', '\n\t\t(at %.2f %.2f %d)' % (at[0], at[1], ang), blk, count=1)
    blk = re.sub(r'\(property "Reference" "[^"]+"', '(property "Reference" "%s"' % newref, blk, count=1)
    blk = re.sub(r'\(property "Value" "[^"]*"', '(property "Value" "%s"' % value, blk, count=1)
    if lib_id:
        blk = re.sub(r'\(lib_id "[^"]+"\)', '(lib_id "%s")' % lib_id, blk, count=1)
    blk = blk.replace('(reference "%s")' % src_ref, '(reference "%s")' % newref)
    dx, dy = at[0] - sx, at[1] - sy
    for prop in ('Reference', 'Value', 'Footprint', 'Datasheet', 'Description'):
        m = re.search(r'(\(property "%s" "[^"]*"\n\s*\(at )([\-\d\.]+) ([\-\d\.]+)( \d+\))' % prop, blk)
        if m:
            blk = blk[:m.start()] + '%s%.2f %.2f%s' % (m.group(1), float(m.group(2)) + dx,
                                                        float(m.group(3)) + dy, m.group(4)) + blk[m.end():]
    e2 = find_ref(src_ref)[1]
    t = t[:e2] + '\n\t' + blk + t[e2:]
    print('  新增 %-6s %-16s @(%7.2f,%7.2f) a%d' % (newref, value, at[0], at[1], ang))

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

def add_junction(x, y):
    global t
    blk = ('\n\t(junction\n\t\t(at %.2f %.2f)\n\t\t(diameter 0)\n\t\t(color 0 0 0 0)\n'
           '\t\t(uuid "%s")\n\t)' % (x, y, nu()))
    idx = t.rindex('\n\t(sheet_instances')
    t = t[:idx] + blk + t[idx:]

# ---------- 0) 注册 Q_PNP_ECB ----------
print('== 0) 注册 lib_symbols ==')
i = t.index('(lib_symbols')
j = t.index('\n\t)', i)
lib_sec = t[i:j]
if '"Transistor_BJT:Q_PNP_ECB"' not in lib_sec:
    lib = kisch.load_lib('Transistor_BJT')
    node = kisch.flatten(lib['Q_PNP_ECB'], 'Transistor_BJT')
    node = copy.deepcopy(node)
    node[1] = '"Transistor_BJT:Q_PNP_ECB"'
    txt = kisch.dump(node, indent=2)
    k = t.rindex('\n)', i)   # lib_symbols 结束前
    t = t[:k] + '\n\t' + txt.replace('\n', '\n\t') + t[k:]
    print('  Q_PNP_ECB 已注册')
else:
    print('  Q_PNP_ECB 已存在')

# Q1 的封装（TO-126）给 PNP 用
st, en = find_ref('Q1')
q1_fp = re.search(r'\(property "Footprint" "([^"]*)"', t[st:en]).group(1)
print('  Q1 封装:', q1_fp)

print('== 1) 引脚坐标侦察 ==')
for r in ('Q1', 'M1', 'M4', 'R30', 'R31', 'D5', 'D6', 'D4', 'U1', 'R7'):
    p = pins_of(r)
    print('  %-4s %s' % (r, ' '.join('%s=(%.2f,%.2f)' % (n, x, y) for n, (x, y) in sorted(p.items()))))

# ---------- 2) 放置 BJT ----------
print('== 2) 放置晶体管 ==')
clone('Q1', 'Q2', 'MJE340', (355.60, 160.02), 0)
clone('Q1', 'Q3', 'MJE340', (355.60, 92.71), 0)
clone('Q1', 'Q4', 'MJE350', (457.20, 92.71), 0, lib_id='Transistor_BJT:Q_PNP_ECB')
clone('Q1', 'Q5', 'MJE340', (480.06, 139.70), 0)
clone('Q1', 'Q6', 'MJE340', (457.20, 160.02), 0)
clone('Q1', 'Q7', 'MJE350', (508.00, 160.02), 0, lib_id='Transistor_BJT:Q_PNP_ECB')
clone('Q1', 'Q8', 'MJE340', (560.07, 119.38), 0)

# ---------- 3) 放置电阻/电容 ----------
print('== 3) 放置无源件 ==')
q2e = pins_of('Q2')['1']; q3e = pins_of('Q3')['1']; q4e = pins_of('Q4')['1']
clone('R7', 'R13', '68/0.25W/350V', (q3e[0], q3e[1] + 3.81), 0)   # Q3.E 下方
clone('R7', 'R14', '68/0.25W/350V', (q2e[0], q2e[1] + 3.81), 0)   # Q2.E 下方
clone('R7', 'R10', '680/1W/350V',   (q4e[0], q4e[1] - 3.81), 0)   # Q4.E 上方
clone('R7', 'R9',  '1.2k/0.5W/350V', (302.26, 149.86), 0)
clone('R7', 'R11', '24k/2W/350V',    (401.32, 109.22), 0)
clone('R7', 'R15', '100k/0.5W/350V', (574.04, 170.18), 0)
clone('R7', 'R16', '47/0.25W/350V',  (604.52, 177.80), 90)
clone('R7', 'R17', '100k/0.25W/350V', (574.04, 106.68), 0)
clone('R7', 'R18', '47/0.25W/350V',  (604.52, 102.87), 90)
clone('C6', 'C13', '1nF/100V',       (312.42, 104.14), 0)

# ---------- 4) 电源符号 ----------
print('== 4) 电源符号 ==')
def find_pwr(value):
    for m in re.finditer(r'\n\t\(symbol\b', t):
        st = m.start() + 2; en = blk_span(t, st) + 1
        b = t[st:en]
        v = re.search(r'\(property "Value" "([^"]*)"', b)
        lib = re.search(r'\(lib_id "([^"]+)"', b)
        if v and lib and v.group(1).strip() == value and (lib.group(1).startswith('power:') or 'PowerAmp' in lib.group(1)):
            r = re.search(r'\(property "Reference" "([^"]*)"', b).group(1)
            return r
    return None

gnd_ref = find_pwr('GND'); p145_ref = find_pwr('+145V'); p15_ref = find_pwr('+15V')
print('  源符号: GND=%s +145V=%s +15V=%s' % (gnd_ref, p145_ref, p15_ref))
pwr_seq = [300]
def add_pwr(value, src_ref, x, y):
    global t
    pwr_seq[0] += 1
    newref = '#PWR%03d' % pwr_seq[0]
    clone(src_ref, newref, value, (x, y), 0)
    return newref

def pwr_at(value, src_ref, ref_pin, pin, dx=0.0, dy=0.0):
    """把电源符号放到指定引脚（可加偏移），必要时先连一小段导线"""
    p = pins_of(ref_pin)[pin]
    x, y = round(p[0] + dx, 2), round(p[1] + dy, 2)
    if dx or dy:
        add_wire(p[0], p[1], x, y)
    add_pwr(value, src_ref, x, y)

# ---------- 5) 接线与标签 ----------
print('== 5) 接线与标签 ==')
# 5.1 /NI：R7.2 标签 + Q2/Q3 基极 + 补偿电容
r7p = pins_of('R7')
add_wire(r7p['2'][0], r7p['2'][1], r7p['2'][0] + 1.27, r7p['2'][1])
add_label('NI', r7p['2'][0] + 1.27, r7p['2'][1], 0)
# BJT 引脚映射（Q_NPN_ECB / Q_PNP_ECB：1=E, 2=C, 3=B）
def lbl_at(ref, pin, name, ang=0):
    p = pins_of(ref)[pin]
    add_label(name, p[0], p[1], ang)

lbl_at('Q2', '3', 'NI'); lbl_at('Q3', '3', 'NI')
lbl_at('Q5', '2', 'NI')      # Q5 集电极 -> /NI
# 5.2 /V2、/Y
lbl_at('Q2', '2', 'V2')
lbl_at('Q6', '3', 'V2'); lbl_at('Q7', '3', 'V2')
lbl_at('Q6', '1', 'Y');  lbl_at('Q7', '1', 'Y')
lbl_at('Q8', '2', 'Y')
# 5.3 /G1、/VB5
lbl_at('Q3', '2', 'G1'); lbl_at('Q4', '2', 'G1')
lbl_at('Q4', '3', 'VB5')
# 5.4 取样节点
lbl_at('M4', '2', 'KUP'); lbl_at('R30', '1', 'KUP'); lbl_at('Q5', '3', 'KUP')
lbl_at('M1', '3', 'KDN'); lbl_at('R31', '2', 'KDN'); lbl_at('Q8', '3', 'KDN')
# 5.5 输出节点
lbl_at('M1', '2', 'OUT'); lbl_at('R30', '2', 'OUT'); lbl_at('R50', '1', 'OUT')
lbl_at('D16', '2', 'OUT')
lbl_at('Q5', '1', 'OUT')   # Q5.E = /OUT（引脚 1）
lbl_at('R50', '2', 'OUT_T')
# 5.6 电阻节点
lbl_at('R9', '2', 'V2'); lbl_at('R11', '1', 'VB5')
lbl_at('R15', '2', 'G1'); lbl_at('R17', '1', 'Y')
lbl_at('R16', '1', 'G1'); lbl_at('R18', '1', 'Y')
lbl_at('C13', '1', 'NI')

# ---------- 6) 电源符号落位 ----------
print('== 6) 电源符号 ==')
pwr_at('GND', gnd_ref, 'R13', '2')      # Q3 发射极电阻下端
pwr_at('GND', gnd_ref, 'R14', '2')      # Q2 发射极电阻下端
pwr_at('GND', gnd_ref, 'R11', '2')      # 稳压偏置下端
pwr_at('GND', gnd_ref, 'R17', '2')
pwr_at('GND', gnd_ref, 'C13', '2')
pwr_at('GND', gnd_ref, 'Q7', '2')       # Q7 集电极 -> GND
pwr_at('GND', gnd_ref, 'Q8', '1')       # Q8 发射极 -> GND
pwr_at('GND', gnd_ref, 'R31', '1')
pwr_at('GND', gnd_ref, 'D16', '1', dy=2.54)
pwr_at('GND', gnd_ref, 'C15', '2', dy=2.54)
pwr_at('GND', gnd_ref, 'J2', '2', dy=2.54)
pwr_at('GND', gnd_ref, 'U1', '4', dy=2.54)
d4p = pins_of('D4')
d4a = d4p['2']
add_wire(d4a[0], d4a[1], d4a[0], d4a[1] + 2.54)
add_pwr('GND', gnd_ref, d4a[0], d4a[1] + 2.54)
pwr_at('+145V', p145_ref, 'R10', '1')
pwr_at('+145V', p145_ref, 'R15', '1')
pwr_at('+145V', p145_ref, 'D5', '1', dx=-2.54)
pwr_at('+145V', p145_ref, 'D6', '1', dx=2.54)
pwr_at('+145V', p145_ref, 'M4', '3')
pwr_at('+15V', p15_ref, 'R9', '1')
pwr_at('+15V', p15_ref, 'Q6', '2')      # Q6 集电极 -> +15V
lbl_at('D5', '2', 'G1')                 # D5.A（稳压）-> /G1
lbl_at('D6', '2', 'VB5')                # D6.A -> /VB5

# ---------- 7) 直接连线 ----------
print('== 7) 直连导线 ==')
# R16 右端 -> M4.G
r16p = pins_of('R16'); m4p = pins_of('M4')
add_wire(r16p['2'][0], r16p['2'][1], m4p['1'][0], m4p['1'][1])
# R18 右端 -> M1.G
r18p = pins_of('R18'); m1p = pins_of('M1')
add_wire(r18p['2'][0], r18p['2'][1], m1p['1'][0], m1p['1'][1])
# R49-R48-C15 Zobel 链
r49p = pins_of('R49'); r48p = pins_of('R48'); c15p = pins_of('C15')
add_wire(r49p['2'][0], r49p['2'][1], r48p['1'][0], r48p['1'][1])
add_wire(r48p['2'][0], r48p['2'][1], c15p['1'][0], c15p['1'][1])
# R50.p2 -> R49.p1 -> F1.1（OUT_T 总线）
r50p = pins_of('R50'); f1p = pins_of('F1')
add_wire(r50p['2'][0], r50p['2'][1], 784.86, 142.24)
add_wire(784.86, 142.24, r49p['1'][0], r49p['1'][1])
add_wire(784.86, 142.24, f1p['1'][0], f1p['1'][1])
add_junction(784.86, 142.24)
add_label('OUT_T', 778.51, 142.24, 0)
# F1.2 -> J2.1
j2p = pins_of('J2')
add_wire(f1p['2'][0], f1p['2'][1], j2p['1'][0], j2p['1'][1])
add_label('OUT_J', (f1p['2'][0] + j2p['1'][0]) / 2, f1p['2'][1], 0)

open(SRC, 'w', encoding='utf-8', newline='').write(t)
print('已写入', SRC, len(t), '字符')
