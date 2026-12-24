# -*- coding: utf-8 -*-
"""Rev K 第一步：功率负轨彻底取消，−15V 降级为板载 −12V 辅助轨
   目标：外部 J3 只剩 +145V / GND 两根线

改动
  A 电源符号
   1) 9 个 -15V 电源符号 -> -12V（运放 V-、差分对负载、Q9/Q8 集电极等）
   2) M4/M5/M6 漏极的 3 个 -15V 符号 -> GND（下拉管漏极直接回地，回馈电流不再灌负轨）
   3) J3 第 3 脚 -15V 符号删除
  B 删除 -15V 泵升泄放
   4) 删 Q13(IRF450)/D18(1N4744A)/R51(10k) 及 #PWR102/#PWR103 与 6 段导线
  C 接口
   5) J3 Conn_01x03 -> Conn_01x02（+145V / GND），删第 3 脚导线与 PWR_FLAG
  D 文字
   6) 电源说明/标题/注释 -15V -> -12V
"""
import sys, re, uuid
sys.path.insert(0, 'tools')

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


def del_block(marker, kind='symbol'):
    global t
    s, e = find_block(marker, kind)
    assert s is not None, '待删块未找到: %s' % marker
    st = s
    while st > 0 and t[st - 1] in '\n\t':
        st -= 1
    t = t[:st] + t[e:]
    print('  删除 %-30s' % marker[:30])


def new_uuid():
    return str(uuid.uuid4())


def clone_block(src_ref, newref, value, at, ang, dx=0, dy=0, footprint=None):
    global t
    s, e = find_ref(src_ref)
    assert s is not None, src_ref + ' 未找到'
    blk = t[s:e]
    blk = re.sub(r'\(uuid "[0-9a-f\-]+"\)', lambda m: '(uuid "%s")' % new_uuid(), blk)
    blk = re.sub(r'\(at [\-\d\.]+ [\-\d\.]+ \d+\)', '(at %.2f %.2f %d)' % (at[0], at[1], ang), blk, count=1)
    blk = re.sub(r'\(property "Reference" "[^"]+"', '(property "Reference" "%s"' % newref, blk, count=1)
    blk = re.sub(r'\(property "Value" "[^"]+"', '(property "Value" "%s"' % value, blk, count=1)
    if footprint:
        blk = re.sub(r'(\(property "Footprint" )"[^"]+"', r'\1"%s"' % footprint, blk, count=1)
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


def del_wire(w):
    global t
    for s, e in children():
        blk = t[s:e]
        if not blk.startswith('(wire'):
            continue
        pts = [(float(a), float(b)) for a, b in re.findall(r'\(xy ([\-\d\.]+) ([\-\d\.]+)\)', blk)]
        if len(pts) == 2 and all(abs(pts[i][0] - w[i * 2]) < 0.01 and abs(pts[i][1] - w[i * 2 + 1]) < 0.01
                                 for i in (0, 1)):
            st = s
            while st > 0 and t[st - 1] in '\n\t':
                st -= 1
            t = t[:st] + t[e:]
            print('  删除导线 (%.2f,%.2f)-(%.2f,%.2f)' % w)
            return True
    print('  ! 导线未找到 (%.2f,%.2f)-(%.2f,%.2f)' % w)
    return False


def patch_text(old_prefix, new):
    global t
    for s, e in children():
        blk = t[s:e]
        if not blk.startswith('(text '):
            continue
        m = re.match(r'\(text "((?:[^"\\]|\\.)*)"', blk)
        if m and m.group(1).startswith(old_prefix):
            nb = blk[:m.start(1)] + new + blk[m.end(1):]
            t = t[:s] + nb + t[e:]
            print('  文本 %-24s -> %s' % (old_prefix[:24], new[:44]))
            return
    raise AssertionError('文本未找到: ' + old_prefix)


print('== A1) 9 个 -15V 电源符号 -> -12V ==')
rails = ['#PWR046', '#PWR022', '#PWR041', '#PWR047', '#PWR013',
         '#PWR024', '#PWR033', '#PWR037', '#PWR042']
for r in rails:
    s, e = find_ref(r)
    assert s is not None, r
    blk = t[s:e]
    assert '(property "Value" "-15V"' in blk, r
    t = t[:s] + blk.replace('(property "Value" "-15V"', '(property "Value" "-12V"', 1) + t[e:]
print('  完成 %d 个' % len(rails))

print('== A2) M4/M5/M6 漏极电源符号 -> GND ==')
for r in ('#PWR049', '#PWR051', '#PWR053'):
    s, e = find_ref(r)
    assert s is not None, r
    blk = t[s:e]
    assert '(property "Value" "-15V"' in blk, r
    blk = re.sub(r'\(lib_id "[^"]*"\)', '(lib_id "power:GND")', blk, count=1)
    blk = blk.replace('(property "Value" "-15V"', '(property "Value" "GND"', 1)
    t = t[:s] + blk + t[e:]
    print('  %s -> GND' % r)

print('== A3) J3 第 3 脚 -15V ==')
del_wire((260.35, 532.13, 255.27, 532.13))
for r in ('#PWR061', '#FLG062'):
    del_block('(property "Reference" "%s"' % r)

print('== B4) 删除 Q13/D18/R51 与泄放网络 ==')
for w in ((45.72, 158.75, 45.72, 167.64), (45.72, 177.80, 45.72, 180.34),
          (53.34, 172.72, 58.42, 172.72), (58.42, 158.75, 58.42, 161.29),
          (58.42, 168.91, 58.42, 172.72), (58.42, 180.34, 58.42, 182.88)):
    del_wire(w)
for r in ('Q13', 'D18', 'R51', '#PWR102', '#PWR103'):
    del_block('(property "Reference" "%s"' % r)

print('== C5) J3 改 2 芯 ==')
del_block('(property "Reference" "J3"')
clone_block('J2', 'J3', 'HV IN +145V/GND', (265.43, 527.05), 0, dx=-548.64, dy=384.81,
            footprint='TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2_1x02_P5.00mm_Horizontal')

print('== C6) -12V 网络 PWR_FLAG ==')
clone_block('#FLG058', '#FLG063', 'PWR_FLAG', (113.03, 153.67), 0, dx=-142.24, dy=-373.38)
w = ('\n\t(wire\n\t\t(pts\n\t\t\t(xy 113.03 153.67) (xy 113.03 158.75)\n\t\t)\n'
     '\t\t(stroke\n\t\t\t(width 0)\n\t\t\t(type default)\n\t\t)\n\t\t(uuid "%s")\n\t)' % new_uuid())
idx = t.rindex('\n\t(sheet_instances')
t = t[:idx] + w + t[idx:]

print('== D6) 说明文字 ==')
patch_text('2.  −15V 轨', '2.  −12V 辅助轨：板载 U2(MC33063) 反相降压生成，供 OPA604 V- / G2 下拉 / 差分对负载（约 30mA）')
patch_text('电源转换：+145V 经', '电源转换：+145V 经 2×5.1k/2W 串联 + 15V 稳压管 + 射极跟随器降为 +15V，专供 OPA604AU；−12V 由板载 U2(MC33063) 从 +15V 反相降压生成（≤100mA），外部 J3 只需 +145V/GND 两根线。M4~M6 漏极直接接地，容性回馈电流经下拉管回地，不再需要负轨泄放。')
patch_text('10.  +145V / −15V', '10.  +145V / −12V 母线退耦')
patch_text('OPA604AU 前级 + +145V/−15V', 'OPA604AU 前级 + +145V/−12V 单极性 + 分立高压推挽级   |   Rev K    |   2026-11')

# 标题栏 comment
t = t.replace('(comment 1 "运放 OPA604AU + +145V→+15V 辅助电源 + 分立高压推挽级")',
              '(comment 1 "运放 OPA604AU + +145V→+15V / 板载−12V 辅助电源 + 分立高压推挽级")', 1)
t = t.replace('(comment 3 "连接采用网络标签；+145V / -15V / GND 采用电源符号；电阻标注功率/耐压，电容标注耐压")',
              '(comment 3 "连接采用网络标签；+145V / -12V / GND 采用电源符号；电阻标注功率/耐压，电容标注耐压")', 1)

open(SRC, 'w', encoding='utf-8', newline='').write(t)
print('已写入 %s（%d 字符）' % (SRC, len(t)))
