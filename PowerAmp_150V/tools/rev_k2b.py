# -*- coding: utf-8 -*-
"""Rev K 第三步：字段定位与符号类型修正（在 k1+k2 之后运行）
   1) 8 个新元件 + 9 个新电源符号的字段放到正确位置
   2) D19 从 D_Zener 改为 Device:D（1N5819 是普通肖特基）
   3) D19/D16 的 Reference/Value 改 do_not_autoplace yes（否则旋转符号字段被自动重排成竖排）
"""
import re

SRC = 'PowerAmp_150V.kicad_sch'
s = open(SRC, encoding='utf-8').read()


def find_ref_block(text, ref):
    i = text.find('(property "Reference" "%s"' % ref)
    if i < 0:
        return None, None
    st = text.rfind('\n\t(symbol', 0, i)
    j = st + 2; d = 0
    while True:
        c = text[j]
        if c == '"':
            j += 1
            while text[j] != '"':
                j += 1
        elif c == '(':
            d += 1
        elif c == ')':
            d -= 1
            if d == 0:
                break
        j += 1
    return st, j + 1


def set_fields(ref, positions):
    global s
    st, en = find_ref_block(s, ref)
    assert st is not None, ref
    blk = s[st:en]
    for prop, p in positions.items():
        x, y = p[0], p[1]
        ang = p[2] if len(p) > 2 else 0
        m = re.search(r'(\(property "%s" "[^"]*"\n\s*\(at )([\-\d\.]+) ([\-\d\.]+)( \d+\))' % prop, blk)
        assert m, (ref, prop)
        blk = blk[:m.start()] + '%s%.2f %.2f %d)' % (m.group(1), x, y, ang) + blk[m.end():]
    s = s[:st] + blk + s[en:]
    print('  %-8s 字段已定位' % ref)


def sym_at(ref):
    st, en = find_ref_block(s, ref)
    b = s[st:en]
    at = re.search(r'\n\t\t\(at ([\-\d\.]+) ([\-\d\.]+)', b)
    return float(at.group(1)), float(at.group(2))


def set_autoplace(ref, props=('Reference', 'Value'), yes=True):
    """在 property 块内部安全替换 do_not_autoplace"""
    global s
    st, en = find_ref_block(s, ref)
    blk = s[st:en]
    out = blk; off = 0
    for p in props:
        while True:
            m = re.search(r'\(property "%s" "' % p, out[off:])
            if not m:
                break
            ps = off + m.start()
            # property 块配对
            j = ps + 1; d = 0
            while True:
                c = out[j]
                if c == '"':
                    j += 1
                    while out[j] != '"':
                        j += 1
                elif c == '(':
                    d += 1
                elif c == ')':
                    d -= 1
                    if d == 0:
                        break
                j += 1
            blk2 = out[ps:j + 1]
            old = '(do_not_autoplace %s)' % ('no' if yes else 'yes')
            if old in blk2:
                blk2 = blk2.replace(old, '(do_not_autoplace %s)' % ('yes' if yes else 'no'), 1)
                out = out[:ps] + blk2 + out[j + 1:]
                off = ps + len(blk2)
            else:
                off = j + 1
                continue
            break
    s = s[:st] + out + s[en:]
    print('  %-8s do_not_autoplace -> %s' % (ref, 'yes' if yes else 'no'))


print('== 1) 普通元件字段 ==')
pos = {
 'R54': {'Reference': (81.00, 223.50), 'Value': (81.00, 229.00)},
 'R52': {'Reference': (74.24, 255.04), 'Value': (74.24, 259.54)},
 'R53': {'Reference': (86.94, 255.04), 'Value': (86.94, 259.54)},
 'C17': {'Reference': (42.49, 239.80), 'Value': (42.49, 244.30)},
 'C18': {'Reference': (23.44, 213.13), 'Value': (23.44, 217.63)},
 'C19': {'Reference': (88.50, 213.00), 'Value': (88.50, 218.00)},
 'D19': {'Reference': (90.50, 241.30, 90), 'Value': (90.50, 245.50, 90)},
 'L2':  {'Reference': (99.75, 239.50), 'Value': (99.75, 244.50)},
}
for r, p in pos.items():
    set_fields(r, p)

print('== 2) 电源符号字段 ==')
for r in ('#PWR105', '#PWR118', '#PWR119', '#PWR120',
          '#PWR113', '#PWR114', '#PWR115', '#PWR116', '#PWR117'):
    x, y = sym_at(r)
    set_fields(r, {'Reference': (x, y - 2.54), 'Value': (x, y + 3.81)})

print('== 3) D19 -> Device:D ==')
st, en = find_ref_block(s, 'D19')
blk = s[st:en]
assert '(lib_id "Device:D_Zener")' in blk
blk = blk.replace('(lib_id "Device:D_Zener")', '(lib_id "Device:D")', 1)
s = s[:st] + blk + s[en:]
print('  D19 lib_id -> Device:D')

print('== 4) 字段手动放置（旋转符号）==')
for r in ('D19', 'D16'):
    set_autoplace(r)

open(SRC, 'w', encoding='utf-8', newline='').write(s)
print('已写入 %s（%d 字符）' % (SRC, len(s)))
