# -*- coding: utf-8 -*-
"""Rev J：由 ±120V 双极性改为单极性 +145V / -15V，面向星光 SG1024/GS1025 压电喷头
   指标：0 ~ +130V 单极性正向脉冲，峰值 2.5A，最高 50kHz

改动清单
  A 电源
   1) 电源符号 +120V -> +145V（11 个）、-120V -> -15V（12 个，与运放 -15V 并为同一网络）
   2) 删除 -120V 串联辅助电源 Q2/D2/R40/R41（-15V 由 J3 第 3 脚直接供入）
   3) C9 10uF/450V -> 22uF/450V（+145V 脉冲电流）
      C10 10uF/450V -> 470uF/35V（-15V 吸收容性回馈电荷）
      C12 100nF/630V -> 100nF/100V
   4) 新增 C16 470uF/35V（-15V 储能）
   5) 新增 Q13(IRF450)+D18(1N4744A)+R51(10k)：-15V 轨有源泄放/钳位（吸收回馈电荷，防泵升）
  B 升压级（差分对）
   6) R46/R47 20k -> 3.3k：Q4 集电极负载在 -15V 轨下的工作点（避免 Q4 集电极顶到 250V+）
  C 输出级 / 保护
   7) R30/R31 0.05Ω -> 0.2Ω：限流阈值 14A -> 3.5A（匹配 2.5A 峰值）
   8) F1 5A -> 4A
   9) 新增 D16(SF38 3A/600V)：输出对地反压钳位（防喷头承受负压）
  D 标注
  10) J1 "IN ±4.5V" -> "IN 0~+4.3V"；J3 -> "HV IN +145V/-15V"
  11) 全部说明文字、标题栏、Rev -> J
"""
import sys, re, uuid
sys.path.insert(0, 'tools')

SRC = 'PowerAmp_150V.kicad_sch'
t = open(SRC, encoding='utf-8').read()


# ---------- 基础工具 ----------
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


def set_value(ref, old, new):
    global t
    s, e = find_ref(ref)
    assert s is not None, ref + ' 未找到'
    blk = t[s:e]
    needle = '(property "Value" "%s"' % old
    assert blk.count(needle) == 1, '%s 值串不唯一(%d): %s' % (ref, blk.count(needle), old)
    t = t[:s] + blk.replace(needle, '(property "Value" "%s"' % new, 1) + t[e:]
    print('  %-5s %-20s -> %s' % (ref, old, new))


def new_uuid():
    return str(uuid.uuid4())


def del_block(marker, kind='symbol'):
    global t
    s, e = find_block(marker, kind)
    assert s is not None, '待删块未找到: %s' % marker
    # 连同前面的换行/制表一起删
    st = s
    while st > 0 and t[st - 1] in '\n\t':
        st -= 1
    t = t[:st] + t[e:]
    print('  删除 %-28s（%d 字符）' % (marker[:28], e - st))


def clone_block(src_ref, newref, value, at, ang, dx=0, dy=0):
    """克隆 2 引脚符号实例块"""
    global t
    s, e = find_ref(src_ref)
    assert s is not None, src_ref + ' 未找到'
    blk = t[s:e]
    blk = re.sub(r'\(uuid "[0-9a-f\-]+"\)', lambda m: '(uuid "%s")' % new_uuid(), blk)
    blk = re.sub(r'\(at [\-\d\.]+ [\-\d\.]+ \d+\)', '(at %.2f %.2f %d)' % (at[0], at[1], ang), blk, count=1)
    blk = re.sub(r'\(property "Reference" "[^"]+"', '(property "Reference" "%s"' % newref, blk, count=1)
    blk = re.sub(r'\(property "Value" "[^"]+"', '(property "Value" "%s"' % value, blk, count=1)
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
    print('  新增 %-5s %-24s @(%.2f,%.2f,%d)' % (newref, value, at[0], at[1], ang))


def add_wire(x1, y1, x2, y2):
    global t
    blk = ('\n\t(wire\n\t\t(pts\n\t\t\t(xy %.2f %.2f) (xy %.2f %.2f)\n\t\t)\n'
           '\t\t(stroke\n\t\t\t(width 0)\n\t\t\t(type default)\n\t\t)\n'
           '\t\t(uuid "%s")\n\t)' % (x1, y1, x2, y2, new_uuid()))
    idx = t.rindex('\n\t(sheet_instances')
    t = t[:idx] + blk + t[idx:]


def add_junction(x, y):
    global t
    blk = ('\n\t(junction\n\t\t(at %.2f %.2f)\n\t\t(diameter 0)\n\t\t(color 0 0 0 0)\n'
           '\t\t(uuid "%s")\n\t)' % (x, y, new_uuid()))
    idx = t.rindex('\n\t(sheet_instances')
    t = t[:idx] + blk + t[idx:]


def add_label(name, x, y, ang):
    global t
    blk = ('\n\t(label "%s"\n\t\t(at %.2f %.2f %d)\n\t\t(effects\n\t\t\t(font\n'
           '\t\t\t\t(size 1.27 1.27)\n\t\t\t)\n\t\t\t(justify left bottom)\n\t\t)\n'
           '\t\t(uuid "%s")\n\t)' % (name, x, y, ang, new_uuid()))
    idx = t.rindex('\n\t(sheet_instances')
    t = t[:idx] + blk + t[idx:]


def set_text(prefix, new):
    """按内容前缀替换整段 text 内容"""
    global t
    for s, e in children():
        blk = t[s:e]
        if not blk.startswith('(text '):
            continue
        m = re.match(r'\(text "((?:[^"\\]|\\.)*)"', blk)
        if not m:
            continue
        if m.group(1).startswith(prefix):
            nb = blk[:m.start(1)] + new + blk[m.end(1):]
            t = t[:s] + nb + t[e:]
            print('  文本 %-28s -> %s' % (prefix[:28], new[:40]))
            return
    raise AssertionError('文本未找到: ' + prefix)


print('== A1) 电源符号改名 ==')
rails = []
for s, e in children():
    blk = t[s:e]
    if not blk.startswith('(symbol'):
        continue
    m = re.search(r'\(lib_id "(PowerAmp:[+\-]150V)"\)', blk)
    if not m:
        continue
    r = re.search(r'\(property "Reference" "([^"]+)"', blk).group(1)
    rails.append((r, '+150V' if '+150V' in m.group(1) else '-150V'))
for r, old in rails:
    set_value(r, '+120V' if old == '+150V' else '-120V', '+145V' if old == '+150V' else '-15V')
print('  合计 %d 个电源符号' % len(rails))

print('== A2) 删除 -15V 串联辅助电源（Q2/D2/R40/R41 + 导线/标签/电源符号）==')
for w in ((62.23, 186.69, 62.23, 189.23), (31.75, 171.45, 33.02, 171.45),
          (62.23, 166.37, 62.23, 171.45), (49.53, 171.45, 62.23, 171.45),
          (57.15, 158.75, 54.61, 158.75), (62.23, 171.45, 62.23, 179.07),
          (41.91, 171.45, 40.64, 171.45), (67.31, 158.75, 72.39, 158.75)):
    for s, e in children():
        blk = t[s:e]
        if not blk.startswith('(wire'):
            continue
        pts = [(float(a), float(b)) for a, b in re.findall(r'\(xy ([\-\d\.]+) ([\-\d\.]+)\)', blk)]
        if len(pts) == 2 and (abs(pts[0][0] - w[0]) < 0.01 and abs(pts[0][1] - w[1]) < 0.01
                              and abs(pts[1][0] - w[2]) < 0.01 and abs(pts[1][1] - w[3]) < 0.01):
            st = s
            while st > 0 and t[st - 1] in '\n\t':
                st -= 1
            t = t[:st] + t[e:]
            print('  删除导线 (%.2f,%.2f)-(%.2f,%.2f)' % w)
            break
    else:
        print('  ! 导线未找到 (%.2f,%.2f)-(%.2f,%.2f)' % w)

for lab, pos in (('N2', (62.23, 176.53)), ('N2', (62.23, 168.91)), ('N2', (50.80, 171.45))):
    for s, e in children():
        blk = t[s:e]
        if not blk.startswith('(label "%s"' % lab):
            continue
        at = re.search(r'\(at ([\-\d\.]+) ([\-\d\.]+)', blk)
        if abs(float(at.group(1)) - pos[0]) < 0.01 and abs(float(at.group(2)) - pos[1]) < 0.01:
            st = s
            while st > 0 and t[st - 1] in '\n\t':
                st -= 1
            t = t[:st] + t[e:]
            print('  删除标签 %s @(%.2f,%.2f)' % (lab, pos[0], pos[1]))
            break

for ref in ('Q2', 'D2', 'R40', 'R41', '#PWR010', '#PWR011', '#PWR012'):
    del_block('(property "Reference" "%s"' % ref)

print('== A3/A4/A5) 母线电容与 -15V 泄放 ==')
set_value('C9', '10uF/450V', '22uF/450V')
set_value('C10', '10uF/450V', '470uF/35V')
set_value('C12', '100nF/630V', '100nF/100V')
clone_block('C3', 'C16', '470uF/35V', (33.02, 170.18), 0, dx=-1.9, dy=0)
clone_block('M1', 'Q13', 'IRF450', (48.26, 172.72), 180, dx=1.9, dy=1.2)
clone_block('R50', 'R51', '10k/0.25W/350V', (58.42, 165.10), 0, dx=1.9, dy=0)
clone_block('D1', 'D18', '1N4744A 15V/1W', (58.42, 176.53), 90, dx=-1.9, dy=1.2)

print('== B6) 差分对负载 R46/R47 -> 3.3k ==')
for r in ('R46', 'R47'):
    set_value(r, '20k/2W/350V', '3.3k/2W/350V')

print('== C7/C8/C9) 限流取样 / 保险丝 / 反压钳位 ==')
set_value('R30', '0.05/10W 无感', '0.2/10W 无感')
set_value('R31', '0.05/10W 无感', '0.2/10W 无感')
set_value('F1', '5A/250V 快断', '4A/250V 快断')
clone_block('D3', 'D16', 'SF38 3A/600V', (754.38, 177.80), 90, dx=1.9, dy=1.2)

print('== 新增 GND 符号 ==')
gnd = 0
for tag, (x, y) in (('C16', (33.02, 176.53)), ('Q13', (45.72, 180.34)),
                    ('D18', (58.42, 182.88)), ('D16', (754.38, 184.15))):
    gnd += 1
    clone_block('#PWR018', '#PWR%d' % (100 + gnd), 'GND', (x, y), 0, dx=0, dy=3.0)

print('== 新增导线 / 结点 / 标签 ==')
add_wire(30.48, 158.75, 72.39, 158.75)      # -15V 母线向左延伸
add_wire(33.02, 158.75, 33.02, 166.37)      # C16 上
add_wire(33.02, 173.99, 33.02, 176.53)      # C16 下 -> GND
add_wire(45.72, 158.75, 45.72, 167.64)      # Q13 S -> -15V
add_wire(45.72, 177.80, 45.72, 180.34)      # Q13 D -> GND
add_wire(53.34, 172.72, 58.42, 172.72)      # Q13 G -> 栅极结点
add_wire(58.42, 158.75, 58.42, 161.29)      # R51 上 -> -15V
add_wire(58.42, 168.91, 58.42, 172.72)      # R51 下 -> 栅极结点
add_wire(58.42, 180.34, 58.42, 182.88)      # D18 K -> GND
add_wire(754.38, 173.99, 754.38, 171.45)    # D16 A -> OUT 标签
add_wire(754.38, 181.61, 754.38, 184.15)    # D16 K -> GND
for p in ((33.02, 158.75), (45.72, 158.75), (58.42, 158.75), (58.42, 172.72), (72.39, 158.75)):
    add_junction(p[0], p[1])
add_label('OUT', 754.38, 171.45, 90)
print('  导线 11 段、结点 5 个、标签 1 个')

print('== D10) 连接器与文字 ==')
set_value('J1', 'IN ±4.5V', 'IN 0~+4.3V')
set_value('J3', 'HV IN ±150V', 'HV IN +145V/-15V')

set_text('±120V / 6A  功率放大器', '+145V / 2.5A 单极性喷头激励放大器')
set_text('OPA604AU 前级 + ±120V→±15V', 'OPA604AU 前级 + +145V/−15V 单极性 + 分立高压推挽级   |   Rev J    |   2026-11')
set_text('1.  +15V 辅助电源', '1.  +15V 辅助电源（+145V 串联降压，供 OPA604）')
set_text('2.  −15V 辅助电源', '2.  −15V 轨：储能 / 回馈电荷吸收（J3 直接供入）')
set_text('10.  ±120V 母线退耦', '10.  +145V / −15V 母线退耦')
set_text('电源转换：±120V 经', '电源转换：+145V 经 2×5.1k/2W 串联 + 15V 稳压管 + 射极跟随器降为 +15V，专供 OPA604AU（极限 ±24V）；−15V 由 J3 直接供入，C10/C16 吸收容性回馈电荷，Q13 有源钳位防泵升。')
set_text('增益：Av = 1 + R6/R5', '增益：Av = 1 + R6/R5 = +31.0，0~+4.2V 输入 -> 0~+130V 输出；单极性正向，输出级为源极跟随。')
set_text('保护：R18/R19 0.1Ω', '保护：R30/R31 0.2Ω 取样限流 ~3.5A；Q12+J4 温控开关（80°C 常开）过温关断；D5/D6 栅源 15V 钳位；D16 输出反压钳位（保护喷头）。')
set_text('8.  保护：限流 ~7A', '8.  保护：限流 3.5A / 过温 / 栅压钳位 / 反压钳位')

print('== 标题栏 / 版本 ==')
t = t.replace('(title "±150V / 6A 功率放大器（OPA604AU 前级）")',
              '(title "+145V / 2.5A 单极性功率放大器（星光 SG1024/GS1025 激励）")', 1)
t = t.replace('(rev "I")', '(rev "J")', 1)
t = re.sub(r'\(date "[^"]*"\)', '(date "2026-11-12")', t, count=1)
t = t.replace('(comment 1 "运放 OPA604AU + ±150V→±15V 辅助电源 + 分立高压推挽级")',
              '(comment 1 "运放 OPA604AU + +145V→+15V 辅助电源 + 分立高压推挽级")', 1)
t = t.replace('(comment 2 "Gain = +30 (±4.5V 输入 -> ±135V 输出), 50kHz, ±150V / 峰值 6A")',
              '(comment 2 "单极性 0~+130V，Gain = +31 (0~4.2V 输入), 50kHz, 峰值 2.5A")', 1)
t = t.replace('(comment 3 "连接采用网络标签；±150V / ±15V / GND 采用电源符号；电阻标注功率/耐压，电容标注耐压")',
              '(comment 3 "连接采用网络标签；+145V / -15V / GND 采用电源符号；电阻标注功率/耐压，电容标注耐压")', 1)

open(SRC, 'w', encoding='utf-8', newline='').write(t)
print('\n写入完成，%d 字节' % len(t))
