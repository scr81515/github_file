# -*- coding: utf-8 -*-
"""Rev K 第四步：清理残留 junction（孤立点 + 失去分支的多余点）"""
import re

SRC = 'PowerAmp_150V.kicad_sch'
s = open(SRC, encoding='utf-8').read()

def blk_span(text, st):
    """st 必须指向 '('；返回配对闭括号位置 j（含）"""
    j = st; d = 0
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
                return j
        j += 1

wires = []
for m in re.finditer(r'\n\t\(wire\n\t\t\(pts\n\t\t\t\(xy ([\-\d\.]+) ([\-\d\.]+)\) \(xy ([\-\d\.]+) ([\-\d\.]+)\)', s):
    wires.append(tuple(float(x) for x in m.groups()))

def on_wire(x, y):
    for x1, y1, x2, y2 in wires:
        if (min(x1, x2)-0.01 <= x <= max(x1, x2)+0.01 and min(y1, y2)-0.01 <= y <= max(y1, y2)+0.01
                and abs((x2-x1)*(y-y1)-(y2-y1)*(x-x1)) < 0.05 and (abs(x2-x1)+abs(y2-y1)) > 0.01):
            return True
    return False

def branch_count(x, y):
    n = 0
    for x1, y1, x2, y2 in wires:
        ep = (abs(x1-x) < 0.01 and abs(y1-y) < 0.01) or (abs(x2-x) < 0.01 and abs(y2-y) < 0.01)
        if ep:
            n += 1
        else:
            if (min(x1, x2)-0.01 <= x <= max(x1, x2)+0.01 and min(y1, y2)-0.01 <= y <= max(y1, y2)+0.01
                    and abs((x2-x1)*(y-y1)-(y2-y1)*(x-x1)) < 0.05 and (abs(x2-x1)+abs(y2-y1)) > 0.01):
                n += 1
    return n

dead = []
for m in re.finditer(r'\n\t\(junction\n\t\t\(at ([\-\d\.]+) ([\-\d\.]+)\)', s):
    x, y = float(m.group(1)), float(m.group(2))
    if not on_wire(x, y) or branch_count(x, y) < 2:
        dead.append((x, y, m.start()))
        print('  待删 junction (%.2f,%.2f) 在线上=%s 分支=%d' % (x, y, on_wire(x, y), branch_count(x, y)))

for x, y, mstart in sorted(dead, key=lambda t: -t[2]):
    st = mstart + 2          # '(' 位置
    j = blk_span(s, st)      # 块闭括号
    k = st
    while k > 0 and s[k-1] in '\n\t':
        k -= 1               # 回退到 '\n'
    s = s[:k] + s[j+1:]
    print('  删除 (%.2f,%.2f)' % (x, y))

open(SRC, 'w', encoding='utf-8', newline='').write(s)
print('已写入')
