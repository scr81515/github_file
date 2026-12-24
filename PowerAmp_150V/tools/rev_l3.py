# -*- coding: utf-8 -*-
"""Rev L 第三步：通用清理——删除悬空导线/孤立电源符号/悬空标签"""
import re, sys
sys.path.insert(0, 'tools')
import kisch

SRC = 'PowerAmp_150V.kicad_sch'
s = open(SRC, encoding='utf-8').read()
sch = kisch.Sch('.')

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

def parse():
    syms, wires, juncs, labs = [], [], [], []
    for m in re.finditer(r'\n\t\(symbol\b', s):
        st = m.start() + 2; en = blk_span(s, st) + 1
        syms.append((st, en, s[st:en]))
    for m in re.finditer(r'\n\t\(wire\b', s):
        st = m.start() + 2; en = blk_span(s, st) + 1
        pts = re.findall(r'\(xy ([\-\d\.]+) ([\-\d\.]+)\)', s[st:en])
        if len(pts) == 2:
            wires.append((st, en, (round(float(pts[0][0]),2), round(float(pts[0][1]),2)),
                          (round(float(pts[1][0]),2), round(float(pts[1][1]),2))))
    for m in re.finditer(r'\n\t\(junction\b', s):
        st = m.start() + 2; en = blk_span(s, st) + 1
        at = re.search(r'\(at ([\-\d\.]+) ([\-\d\.]+)\)', s[st:en])
        if at:
            juncs.append((st, en, (round(float(at.group(1)),2), round(float(at.group(2)),2))))
    for kind in ('label', 'global_label'):
        for m in re.finditer(r'\n\t\((%s) "' % kind, s):
            st = m.start() + 2; en = blk_span(s, st) + 1
            at = re.search(r'\(at ([\-\d\.]+) ([\-\d\.]+)', s[st:en])
            nm = re.match(r'\((?:label|global_label) "([^"]*)"', s[st:en])
            if at and nm:
                labs.append((st, en, nm.group(1), (round(float(at.group(1)),2), round(float(at.group(2)),2))))
    return syms, wires, juncs, labs

def sym_pins(b):
    lib = re.search(r'\(lib_id "([^"]+)"', b)
    at = re.search(r'\n\t\t\(at ([\-\d\.]+) ([\-\d\.]+)(?: (\d+))?\)', b)
    if not lib or not at:
        return []
    if lib.group(1).startswith('power:') or 'PowerAmp' in lib.group(1):
        return [(round(float(at.group(1)),2), round(float(at.group(2)),2))]
    ang = int(at.group(3) or 0)
    mir = 'y' if '(mirror y)' in b else ('x' if '(mirror x)' in b else None)
    ln, sn = lib.group(1).split(':')
    try:
        node = sch._reg(lib.group(1), ln, sn)
        pins = kisch.sym_pins(node)
    except Exception:
        return [(round(float(at.group(1)),2), round(float(at.group(2)),2))]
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

for ROUND in range(6):
    syms, wires, juncs, labs = parse()
    # 锚点：所有符号引脚 + 标签点 + 结点
    pin_pts = []
    for st, en, b in syms:
        pin_pts.extend(sym_pins(b))
    anchors = set(pin_pts) | set(pt for _, _, _, pt in labs) | set(pt for _, _, pt in juncs)
    # 悬空判定：导线某端不在任何锚点、也不在其他导线上（端点或中段）
    dels = []
    for i, (st, en, p1, p2) in enumerate(wires):
        for pt in (p1, p2):
            if pt in anchors:
                continue
            touch = False
            for j, (st2, en2, q1, q2) in enumerate(wires):
                if j == i:
                    continue
                if pt == q1 or pt == q2 or on_seg(pt, (q1, q2)):
                    touch = True
                    break
            if not touch:
                dels.append((st, en))
                break
    if not dels:
        break
    for st, en in sorted(set(dels), key=lambda t: -t[0]):
        s = del_span(s, st, en)
    print('第 %d 轮：删悬空导线 %d 段' % (ROUND + 1, len(set(dels))))

# 孤立电源符号（power:/PowerAmp:，引脚不落在任何导线/其它引脚/标签上）
syms, wires, juncs, labs = parse()
pts = set()
for st, en, b in syms:
    pts.update(sym_pins(b))
for st, en, nm, pt in labs:
    pts.add(pt)
dead_p = []
for st, en, b in syms:
    lib = re.search(r'\(lib_id "([^"]+)"', b)
    if not lib or not (lib.group(1).startswith('power:') or 'PowerAmp' in lib.group(1)):
        continue
    pins = sym_pins(b)
    ref = re.search(r'\(property "Reference" "([^"]+)"', b).group(1)
    ok = False
    for p in pins:
        if p in pts and pts is not None:
            # 引脚与其它符号引脚/标签重合（自身除外） -> 有效
            cnt = sum(1 for st2, en2, b2 in syms if st2 != st and p in sym_pins(b2))
            cnt += sum(1 for _, _, _, lp in labs if lp == p)
            if cnt:
                ok = True
        if not ok:
            for st2, en2, q1, q2 in wires:
                if p == q1 or p == q2 or on_seg(p, (q1, q2)):
                    ok = True
                    break
        if ok:
            break
    if not ok:
        dead_p.append((st, en, ref))
for st, en, ref in sorted(dead_p, key=lambda t: -t[0]):
    s = del_span(s, st, en)
print('删孤立电源符号 %d 个: %s' % (len(dead_p), ' '.join(r for _, _, r in dead_p)))

# 悬空标签（不在任何导线/引脚上）
syms, wires, juncs, labs = parse()
allpins = set()
for st, en, b in syms:
    allpins.update(sym_pins(b))
dead_l = []
for st, en, nm, pt in labs:
    hit = pt in allpins or any(pt == q1 or pt == q2 or on_seg(pt, (q1, q2)) for _, _, q1, q2 in wires)
    if not hit:
        dead_l.append((st, en, nm))
for st, en, nm in sorted(dead_l, key=lambda t: -t[0]):
    s = del_span(s, st, en)
print('删悬空标签 %d 个: %s' % (len(dead_l), ' '.join(n for _, _, n in dead_l)))

# 孤立结点
syms, wires, juncs, labs = parse()
live_segs = [(q1, q2) for _, _, q1, q2 in wires]
dead_j = []
for st, en, pt in juncs:
    n = 0
    for seg in live_segs:
        if on_seg(pt, seg):
            n += 1
        if pt == seg[0] or pt == seg[1]:
            n += 1
    if n < 3:  # 结点处至少 3 条线段相交才有意义
        dead_j.append((st, en))
for st, en in sorted(dead_j, key=lambda t: -t[0]):
    s = del_span(s, st, en)
print('删孤立结点 %d 个' % len(dead_j))

# U1.4 下方旧 5.08 悬空线
for m in re.finditer(r'\n\t\(wire\b', s):
    st = m.start() + 2; en = blk_span(s, st) + 1
    if '(xy 232.41 85.09) (xy 232.41 90.17)' in s[st:en]:
        s = del_span(s, st, en)
        print('删除 U1.4 旧悬空线')
        break

open(SRC, 'w', encoding='utf-8', newline='').write(s)
print('已写入', SRC)
