# -*- coding: utf-8 -*-
"""Rev K 第二步：板载 MC33063 反相降压，+15V -> -12V / 100mA
   放在原 -15V 泄放块腾出的位置（x 15~105, y 205~262）

元件
  U2  MC33063AP (DIP-8)   反相开关稳压
  R54 1Ω/0.5W             峰值限流取样（Ipk≈300mA）
  C18 100µF/35V           +15V 输入储能
  C17 470pF               Ct（f≈70kHz，避开 50kHz 及其 2 次谐波）
  C19 100nF               Vcc 退耦（VIN_A 到 /-12V）
  D19 1N5819              续流肖特基
  L2  1mH/0.3A            储能电感
  R52 1.2k / R53 10k      反馈分压 -> |Vout| = 1.25(1+10/1.2) = 11.7V
"""
import sys, re, uuid, copy
sys.path.insert(0, 'tools')
import kisch

SRC = 'PowerAmp_150V.kicad_sch'
t = open(SRC, encoding='utf-8').read()


def scan_children(text, start):
    depth = 0; i = start; out = []
    while i < len(text):
        c = text[i]
        if c == '"':
            i += 1
            while i < len(text) and text[i] != '"':
                if text[i] == '\\':
                    i += 1
                i += 1
            i += 1; continue
        if c == '(':
            if depth == 1:
                cs = i
            depth += 1
        elif c == ')':
            depth -= 1
            if depth == 1:
                out.append((cs, i + 1))
            if depth == 0:
                break
        i += 1
    return out


def children():
    return scan_children(t, t.index('(kicad_sch'))


def find_block(marker, kind='symbol'):
    for s, e in children():
        blk = t[s:e]
        if blk.startswith('(' + kind) and marker in blk:
            return s, e
    return None, None


def find_ref(ref):
    return find_block('(property "Reference" "%s"' % ref)


def nu():
    return str(uuid.uuid4())


def clone_block(src_ref, newref, value, at, ang, dx=0, dy=0, lib_id=None,
                footprint=None, drop_mirror=True):
    global t
    s, e = find_ref(src_ref)
    assert s is not None, src_ref + ' 未找到'
    blk = t[s:e]
    blk = re.sub(r'\(uuid "[0-9a-f\-]+"\)', lambda m: '(uuid "%s")' % nu(), blk)
    blk = re.sub(r'\(at [\-\d\.]+ [\-\d\.]+ \d+\)', '(at %.2f %.2f %d)' % (at[0], at[1], ang), blk, count=1)
    blk = re.sub(r'\(property "Reference" "[^"]+"', '(property "Reference" "%s"' % newref, blk, count=1)
    blk = re.sub(r'\(property "Value" "[^"]+"', '(property "Value" "%s"' % value, blk, count=1)
    if lib_id:
        blk = re.sub(r'\(lib_id "[^"]+"\)', '(lib_id "%s")' % lib_id, blk, count=1)
    if footprint:
        blk = re.sub(r'(\(property "Footprint" )"[^"]+"', r'\1"%s"' % footprint, blk, count=1)
    if drop_mirror:
        blk = re.sub(r'\n\t\t\(mirror [xy]\)', '', blk)
    blk = blk.replace('(reference "%s")' % src_ref, '(reference "%s")' % newref)

    def mv(prop):
        nonlocal blk
        m = re.search(r'(\(property "%s" "[^"]*"\n\s*\(at )([\-\d\.]+) ([\-\d\.]+)( \d+\))' % prop, blk)
        if not m:
            return
        blk = blk[:m.start()] + '%s%.2f %.2f%s' % (m.group(1), float(m.group(2)) + dx,
                                                   float(m.group(3)) + dy, m.group(4)) + blk[m.end():]
    mv('Reference')
    mv('Value')
    e2 = find_ref(src_ref)[1]
    t = t[:e2] + '\n\t' + blk + t[e2:]
    print('  新增 %-5s %-22s @(%.2f,%.2f,%d)' % (newref, value, at[0], at[1], ang))


def set_field(ref, prop, x, y, ang=0):
    global t
    s, e = find_ref(ref)
    assert s is not None, ref
    blk = t[s:e]
    m = re.search(r'(\(property "%s" "[^"]*"\n\s*\(at )([\-\d\.]+) ([\-\d\.]+)( \d+\))' % prop, blk)
    assert m, (ref, prop)
    blk = blk[:m.start()] + '%s%.2f %.2f %d)' % (m.group(1), x, y, ang) + blk[m.end():]
    t = t[:s] + blk + t[e:]


def add_wire(x1, y1, x2, y2):
    global t
    blk = ('\n\t(wire\n\t\t(pts\n\t\t\t(xy %.2f %.2f) (xy %.2f %.2f)\n\t\t)\n'
           '\t\t(stroke\n\t\t\t(width 0)\n\t\t\t(type default)\n\t\t)\n'
           '\t\t(uuid "%s")\n\t)' % (x1, y1, x2, y2, nu()))
    idx = t.rindex('\n\t(sheet_instances')
    t = t[:idx] + blk + t[idx:]


def add_junction(x, y):
    global t
    blk = ('\n\t(junction\n\t\t(at %.2f %.2f)\n\t\t(diameter 0)\n\t\t(color 0 0 0 0)\n'
           '\t\t(uuid "%s")\n\t)' % (x, y, nu()))
    idx = t.rindex('\n\t(sheet_instances')
    t = t[:idx] + blk + t[idx:]


def add_label(name, x, y, ang=0):
    global t
    blk = ('\n\t(label "%s"\n\t\t(at %.2f %.2f %d)\n\t\t(effects\n\t\t\t(font\n'
           '\t\t\t\t(size 1.27 1.27)\n\t\t\t)\n\t\t\t(justify left bottom)\n\t\t)\n'
           '\t\t(uuid "%s")\n\t)' % (name, x, y, ang, nu()))
    idx = t.rindex('\n\t(sheet_instances')
    t = t[:idx] + blk + t[idx:]


# ---------- 0 注册新增的库符号 ----------
print('== 0) 注册 lib_symbols ==')
libblk_s, libblk_e = find_block('(lib_symbols', 'lib_symbols')
assert libblk_s is not None
for libname, symname in (('Regulator_Switching', 'MC33063AP'), ('Device', 'L')):
    lib_id = '%s:%s' % (libname, symname)
    if ('"%s"' % lib_id) in t[libblk_s:libblk_e]:
        print('  %s 已存在' % lib_id)
        continue
    lib = kisch.load_lib(libname)
    node = kisch.flatten(lib[symname], libname)
    node = copy.deepcopy(node)
    node[1] = '"%s"' % lib_id
    txt = kisch.dump(node, indent=2)
    # 插入到 lib_symbols 结束括号之前
    t = t[:libblk_e - 1] + txt + t[libblk_e - 1:]
    libblk_e += len(txt)
    print('  注册 %s（%d 字符）' % (lib_id, len(txt)))

# ---------- 1 U2 ----------
print('== 1) U2 MC33063AP ==')
clone_block('U1', 'U2', 'MC33063AP', (62.23, 232.41), 0,
            dx=-172.72, dy=154.94,
            lib_id='Regulator_Switching:MC33063AP',
            footprint='Package_DIP:DIP-8_W7.62mm')
s, e = find_ref('U2')
blk = t[s:e]
blk = re.sub(r'(\(property "Datasheet" )"[^"]*"',
             r'\1"https://www.onsemi.com/download/data-sheet/pdf/mc34063a-d.pdf"', blk, count=1)
blk = re.sub(r'(\(property "Description" )"[^"]*"',
             r'\1"1.5A inverting switching regulator, 3-40V, DIP-8"', blk, count=1)
t = t[:s] + blk + t[e:]
set_field('U2', 'Reference', 62.23, 220.98, 0)
set_field('U2', 'Value', 62.23, 223.52, 0)
set_field('U2', 'Footprint', 62.23, 232.41, 0)
set_field('U2', 'Datasheet', 62.23, 232.41, 0)
set_field('U2', 'Description', 62.23, 232.41, 0)

# ---------- 2 电阻 / 电容 / 二极管 / 电感 ----------
print('== 2) 外围元件 ==')
clone_block('R50', 'R54', '1/0.5W', (77.47, 226.06), 0, dx=-1.9, dy=0)
clone_block('R50', 'R52', '1.2k', (78.74, 256.54), 0, dx=-1.9, dy=0)
clone_block('R50', 'R53', '10k', (91.44, 256.54), 0, dx=-1.9, dy=0)
clone_block('C4', 'C17', '470pF/100V', (46.99, 241.30), 0, dx=-1.9, dy=0)
clone_block('C4', 'C19', '100nF/100V', (85.09, 214.63), 0, dx=-1.9, dy=0)
clone_block('C3', 'C18', '100uF/35V', (27.94, 214.63), 0, dx=-1.9, dy=0)
clone_block('D1', 'D19', '1N5819', (85.09, 241.30), 270, dx=-1.9, dy=1.2)
clone_block('R50', 'L2', '1mH/0.3A', (95.25, 241.30), 0, dx=-1.9, dy=0,
            lib_id='Device:L')

# ---------- 3 电源符号 ----------
print('== 3) 电源符号 ==')
src_15 = None
for s, e in children():
    blk = t[s:e]
    if blk.startswith('(symbol') and '(lib_id "power:+15V")' in blk:
        src_15 = re.search(r'\(property "Reference" "([^"]+)"', blk).group(1)
        break
assert src_15, '+15V 实例未找到'
print('  +15V 模板 =', src_15)


def add_power(src_ref, val_at, ang, value=None, lib_id=None):
    global t
    s, e = find_ref(src_ref)
    blk = t[s:e]
    at = re.search(r'\n\t\t\(at ([\-\d\.]+) ([\-\d\.]+)', blk)
    dx = val_at[0] - float(at.group(1))
    dy = val_at[1] - float(at.group(2))
    m = re.search(r'\(property "Reference" "([^"]+)"', blk).group(1)
    n = int(re.search(r'#PWR(\d+)', m).group(1)) + 100
    newref = '#PWR%03d' % n
    while find_ref(newref)[0] is not None:
        n += 1
        newref = '#PWR%03d' % n
    clone_block(src_ref, newref, value or re.search(r'\(property "Value" "([^"]*)"', blk).group(1),
                val_at, ang, dx=0, dy=0, lib_id=lib_id, drop_mirror=False)
    return newref


add_power(src_15, (20.32, 210.82), 0)
for pos in ((27.94, 218.44), (95.25, 245.11), (91.44, 260.35)):
    add_power('#PWR018', pos, 0)
for pos in ((46.99, 248.92), (62.23, 248.92), (85.09, 218.44),
            (85.09, 245.11), (78.74, 260.35)):
    add_power('#PWR013', pos, 0)

# ---------- 4 导线 / 结点 / 标签 ----------
print('== 4) 连线 ==')
wires = [
    (20.32, 210.82, 27.94, 210.82),   # +15V 母线 1
    (27.94, 210.82, 46.99, 210.82),   # 2
    (46.99, 210.82, 74.93, 210.82),   # 3
    (74.93, 210.82, 77.47, 210.82),   # 4
    (77.47, 210.82, 85.09, 210.82),   # 5 到 C19
    (46.99, 210.82, 46.99, 227.33),   # p6 支路
    (46.99, 227.33, 52.07, 227.33),
    (74.93, 210.82, 74.93, 227.33),   # p7 支路
    (74.93, 227.33, 72.39, 227.33),
    (77.47, 210.82, 77.47, 222.25),   # R54 pin1
    (72.39, 229.87, 77.47, 229.87),   # p8 -> R54 pin2
    (72.39, 232.41, 77.47, 232.41),   # p1
    (77.47, 232.41, 77.47, 229.87),
    (72.39, 237.49, 85.09, 237.49),   # p2 -> D19 K
    (85.09, 237.49, 95.25, 237.49),   # -> L2
    (72.39, 240.03, 78.74, 240.03),   # p5
    (78.74, 240.03, 78.74, 252.73),
    (78.74, 252.73, 91.44, 252.73),   # -> R52/R53
    (52.07, 237.49, 46.99, 237.49),   # p3 -> C17
    (46.99, 245.11, 46.99, 248.92),   # C17 -> -12V
    (62.23, 245.11, 62.23, 248.92),   # p4 -> -12V
]
for w in wires:
    add_wire(*w)
print('  导线 %d 条' % len(wires))

for j in ((27.94, 210.82), (46.99, 210.82), (74.93, 210.82), (77.47, 210.82),
          (77.47, 229.87), (85.09, 237.49), (78.74, 252.73)):
    add_junction(*j)
print('  结点 7 个')

add_label('SW2', 81.28, 237.49)
print('  标签 1 个')

open(SRC, 'w', encoding='utf-8', newline='').write(t)
print('已写入 %s（%d 字符）' % (SRC, len(t)))
