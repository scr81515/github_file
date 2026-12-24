# -*- coding: utf-8 -*-
"""Rev I：±150V -> ±120V；按 GS1024 整头容性负载（100V/5us）重定参数；落实 P1/P2。

改动清单
  1) 电源符号 +150V/-150V -> +120V/-120V（全部实例，23 个）
  2) L1(2.2uH/8A) -> R50(0R/2W)    去电感，斩断与压电电容的 LC 谐振（P0）
  3) C5 22pF -> 4.7pF/500V/C0G     闭环极点 24kHz -> 113kHz，支撑 5us 边沿（P0）
  4) 栅极电阻 R18/20/22/24/26/28 22Ω -> 47Ω（P2，3 并防振荡）
  5) 采样电阻 R30/R31 0.1Ω -> 0.05Ω（限流阈值 6.5A -> ~13A，6A 充电尖峰不误触发）
  6) ±15V 降压 R38/R39/R40/R41 7.5k -> 5.1k（120V 轨下恢复稳压余量）
  7) 新增 D15(1N4007)：串在 J4 温控开关对地回路，阻断输出负半周时 Q12 的 E-B 反偏（P1）
  8) 新增 F1(5A/250V 快断)：输出串联保险丝，输出管击穿时保护喷头（P0）
  9) Rev H -> Rev I
"""
import sys, re, uuid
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


def find_block(ref):
    for s, e in children():
        blk = t[s:e]
        if blk.startswith('(symbol') and ('(property "Reference" "%s"' % ref) in blk:
            return s, e
    return None, None


def set_value(ref, old, new):
    global t
    s, e = find_block(ref)
    assert s is not None, ref + ' 未找到'
    blk = t[s:e]
    needle = '(property "Value" "%s"' % old
    assert blk.count(needle) == 1, '%s 值串不唯一(%d): %s' % (ref, blk.count(needle), old)
    t = t[:s] + blk.replace(needle, '(property "Value" "%s"' % new, 1) + t[e:]
    print('  %-5s %-18s -> %s' % (ref, old, new))


def shift_block(ref, dx, dy):
    """整体平移一个符号块（含字段坐标）"""
    global t
    s, e = find_block(ref)
    assert s is not None, ref + ' 未找到'
    blk = t[s:e]

    def rep(m):
        return '(at %.2f %.2f' % (float(m.group(1)) + dx, float(m.group(2)) + dy)
    nb = re.sub(r'\(at ([\-\d\.]+) ([\-\d\.]+)', rep, blk)
    t = t[:s] + nb + t[e:]
    print('  平移 %-6s (%+.2f,%+.2f)' % (ref, dx, dy))


def new_uuid():
    return str(uuid.uuid4())


def clone_block(ref, newref, value, footprint, at, ang, dx=0, dy=0):
    """克隆一个 2 引脚符号实例块"""
    global t
    s, e = find_block(ref)
    assert s is not None, ref + ' 未找到'
    blk = t[s:e]
    # 全部 uuid 换新
    blk = re.sub(r'\(uuid "[0-9a-f\-]+"\)', lambda m: '(uuid "%s")' % new_uuid(), blk)
    # 位置
    blk = re.sub(r'\(at [\-\d\.]+ [\-\d\.]+ \d+\)', '(at %.2f %.2f %d)' % (at[0], at[1], ang), blk, count=1)
    # 位号/值/封装
    blk = re.sub(r'\(property "Reference" "[^"]+"', '(property "Reference" "%s"' % newref, blk, count=1)
    blk = re.sub(r'\(property "Value" "[^"]+"', '(property "Value" "%s"' % value, blk, count=1)
    blk = re.sub(r'\(property "Footprint" "[^"]*"', '(property "Footprint" "%s"' % footprint, blk, count=1)
    blk = blk.replace('(reference "%s")' % ref, '(reference "%s")' % newref)
    # 挪开字段文字，避免压住符号
    def mv(prop):
        nonlocal blk
        m = re.search(r'(\(property "%s" "[^"]+"\n\s*\(at )([\-\d\.]+) ([\-\d\.]+)( \d+\))' % prop, blk)
        assert m, '%s 字段坐标没匹配到' % prop
        blk = blk[:m.start()] + '%s%.2f %.2f%s' % (m.group(1), float(m.group(2)) + dx,
                                                   float(m.group(3)) + dy, m.group(4)) + blk[m.end():]
    mv('Reference')
    mv('Value')
    # 插在源块之后
    e2 = find_block(ref)[1]
    t = t[:e2] + '\n\t' + blk + t[e2:]
    print('  新增 %-5s %-16s @(%.2f,%.2f,%d)' % (newref, value, at[0], at[1], ang))


print('== 1) 轨压 ±150V -> ±120V ==')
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
    set_value(r, old, '+120V' if old == '+150V' else '-120V')
print('  合计 %d 个电源符号' % len(rails))

print('== 2) L1 -> R50 0Ω 跳线 ==')
s, e = find_block('L1')
blk = t[s:e]
blk = blk.replace('(lib_id "Device:L")', '(lib_id "Device:R")', 1)
blk = blk.replace('(property "Reference" "L1"', '(property "Reference" "R50"', 1)
blk = blk.replace('(property "Value" "2.2uH/8A"', '(property "Value" "0R/2W/350V"', 1)
blk = blk.replace('(property "Footprint" "Inductor_THT:L_Radial_D10.0mm_P5.00mm_Fastron_07M"',
                  '(property "Footprint" "Resistor_THT:R_Axial_DIN0516_L15.5mm_D5.0mm_P20.32mm_Horizontal"', 1)
blk = blk.replace('(reference "L1")', '(reference "R50")', 1)
t = t[:s] + blk + t[e:]
print('  L1 -> R50 (Device:R, 0R/2W/350V)，引脚几何一致，无需改线')

print('== 3) C5 22pF -> 4.7pF/500V ==')
set_value('C5', '22pF/100V', '4.7pF/500V/C0G')

print('== 4) 栅极电阻 22Ω -> 47Ω ==')
for r in ('R18', 'R20', 'R22', 'R24', 'R26', 'R28'):
    set_value(r, '22/0.25W/350V', '47/0.25W/350V')

print('== 5) 采样电阻 R30/R31 0.1Ω -> 0.05Ω ==')
for r in ('R30', 'R31'):
    set_value(r, '0.1/10W 无感', '0.05/10W 无感')

print('== 6) ±15V 降压电阻 7.5k -> 5.1k ==')
for r in ('R38', 'R39', 'R40', 'R41'):
    set_value(r, '7.5k/2W/350V', '5.1k/2W/350V')

print('== 7) D15 隔离二极管 + GND 下移 ==')
shift_block('#PWR063', 0, 7.62)          # (525.78,114.30) -> (525.78,121.92)
clone_block('D3', 'D15', '1N4007/1000V',
            'Diode_THT:D_DO-41_SOD81_P10.16mm_Horizontal',
            (525.78, 118.11), 90, dx=-1.27, dy=0)
# 清掉克隆块里多余的 Description 文本由库决定，无需处理

print('== 8) F1 输出保险丝 ==')
# 8a 缓存库补 Device:Fuse
sch = kisch.Sch('.')
node = sch._reg('Device:Fuse', 'Device', 'Fuse')
ftxt = kisch.dump(node, 2)
assert ftxt.lstrip().startswith('(symbol')
for s, e in children():
    if t[s:s + 12] == '(lib_symbols':
        idx = t.rfind('\n\t)', s, e)
        assert idx > 0
        t = t[:idx] + '\n' + ftxt + t[idx:]
        print('  lib_symbols 增加 Device:Fuse（%d 字符）' % len(ftxt))
        break
else:
    raise AssertionError('lib_symbols 未找到')

# 8b 拆线 (784.86 142.24)-(808.99 142.24) -> 两段，中间放 F1
target = {(784.86, 142.24), (808.99, 142.24)}
hit = None
for s, e in children():
    blk = t[s:e]
    if not blk.startswith('(wire'):
        continue
    pts = set((float(a), float(b)) for a, b in re.findall(r'\(xy ([\-\d\.]+) ([\-\d\.]+)\)', blk))
    if pts == target:
        hit = (s, e, blk)
        break
assert hit, '输出走线未找到'
s, e, blk = hit
left = re.sub(r'\(xy 808\.99 142\.24\)', '(xy 793.75 142.24)', blk, count=1)
right = re.sub(r'\(xy 784\.86 142\.24\)', '(xy 801.37 142.24)', blk, count=1)
right = re.sub(r'\(uuid "[0-9a-f\-]+"\)', '(uuid "%s")' % new_uuid(), right)
t = t[:s] + left + '\n\t' + right + t[e:]
print('  输出走线在 793.75 / 801.37 处断开')

clone_block('D3', 'F1', '5A/250V 快断',
            'Fuse:Fuseholder_Clip-5x20mm_Littelfuse_111_Inline_P20.00x5.00mm_D1.05mm_Horizontal',
            (797.56, 142.24), 90, dx=-2.27, dy=-3.81)
# F1 需要换成 Fuse 库符号
s, e = find_block('F1')
blk = t[s:e]
blk = blk.replace('(lib_id "Device:D")', '(lib_id "Device:Fuse")', 1)
t = t[:s] + blk + t[e:]

print('== 9) 版本 ==')
t = re.sub(r'\(rev "[^"]*"\)', '(rev "I")', t, count=1)
t = re.sub(r'\(date "[^"]*"\)', '(date "2026-11-12")', t, count=1)

open(SRC, 'w', encoding='utf-8', newline='').write(t)
print('\n写入完成，%d 字节' % len(t))
