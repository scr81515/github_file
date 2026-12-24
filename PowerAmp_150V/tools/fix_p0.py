# -*- coding: utf-8 -*-
"""PowerAmp_150V Rev C -> Rev D : 修复 4 项 P0 问题

1) 12 只 BJT 符号引脚编号与封装不符：
   TO-126 (MJE340/MJE350) 实际 E-C-B  -> 用 Q_*_ECB
   TO-92  (MPSA42/MPSA92) 实际 E-B-C  -> 用 Q_*_EBC
2) C3 / C10 电解电容极性接反（+ 极在负电源轨）-> 垂直翻转 (mirror x)
3) R36 220Ω 过温支路会把 Q12 基极电流推到 0.6A -> 改 100k
4) R15 与 RV1 误并联在 SP-B9 -> 改为串联（SP-R15-RV1-B9）
"""
import re
import sys
import uuid

SRC = 'PowerAmp_150V.kicad_sch'

REFMAP = {
    'Q1': ('Q_NPN_BCE', 'Q_NPN_ECB'),
    'Q5': ('Q_NPN_BCE', 'Q_NPN_ECB'),
    'Q7': ('Q_NPN_BCE', 'Q_NPN_ECB'),
    'Q2': ('Q_PNP_BCE', 'Q_PNP_ECB'),
    'Q3': ('Q_PNP_BCE', 'Q_PNP_ECB'),
    'Q4': ('Q_PNP_BCE', 'Q_PNP_ECB'),
    'Q9': ('Q_PNP_BCE', 'Q_PNP_ECB'),
    'Q6': ('Q_NPN_BCE', 'Q_NPN_EBC'),
    'Q10': ('Q_NPN_BCE', 'Q_NPN_EBC'),
    'Q8': ('Q_PNP_BCE', 'Q_PNP_EBC'),
    'Q11': ('Q_PNP_BCE', 'Q_PNP_EBC'),
    'Q12': ('Q_PNP_BCE', 'Q_PNP_EBC'),
}
NUM_ECB = {'E': '1', 'C': '2', 'B': '3'}
NUM_EBC = {'E': '1', 'B': '2', 'C': '3'}
OLD_NUM_NAME = {'1': 'B', '2': 'C', '3': 'E'}

DROP_WIRES = [
    ((422.91, 105.41), (422.91, 106.68)),
    ((422.91, 106.68), (439.42, 106.68)),
    ((435.61, 113.03), (433.07, 113.03)),
    ((433.07, 113.03), (433.07, 120.65)),
    ((433.07, 120.65), (412.75, 120.65)),
    ((412.75, 120.65), (412.75, 95.25)),
    ((412.75, 95.25), (422.91, 95.25)),
]
DROP_LABELS = [('B9', 422.91, 106.68, 270), ('SP', 433.07, 113.03, 180)]
NEW_WIRES = [((422.91, 105.41), (422.91, 113.03)),
             ((422.91, 113.03), (435.61, 113.03))]


def scan_children(text, start):
    i, depth, in_str, items, cur = start + 1, 1, False, [], None
    while i < len(text):
        c = text[i]
        if in_str:
            if c == '\\':
                i += 2
                continue
            if c == '"':
                in_str = False
            i += 1
            continue
        if c == '"':
            in_str = True
        elif c == '(':
            if depth == 1:
                cur = i
            depth += 1
        elif c == ')':
            depth -= 1
            if depth == 1 and cur is not None:
                items.append((cur, i + 1))
                cur = None
            if depth == 0:
                return items
        i += 1
    return items


def remap_lib_pins(txt, nummap):
    i = 0
    while True:
        j = txt.find('(name "', i)
        if j < 0:
            return txt
        nm = txt[j + 7:j + 8]
        if nm in nummap:
            k = txt.find('(number "', j)
            if 0 <= k - j < 600:
                txt = txt[:k + 9] + nummap[nm] + txt[k + 10:]
        i = j + 1


def wire_item(p1, p2):
    return ('\t(wire\n\t\t(pts\n\t\t\t(xy %.2f %.2f) (xy %.2f %.2f)\n\t\t)\n'
            '\t\t(stroke\n\t\t\t(width 0)\n\t\t\t(type default)\n\t\t)\n'
            '\t\t(uuid "%s")\n\t)' % (p1[0], p1[1], p2[0], p2[1], uuid.uuid4()))


def main():
    text = open(SRC, encoding='utf-8').read()
    items = scan_children(text, text.index('(kicad_sch'))
    edits, report = [], []

    # ---- 1a) 在 lib_symbols 内补 4 个新符号定义 ----
    lib = next((s for s, e in items if text[s:].startswith('(lib_symbols')), None)
    if lib is None:
        sys.exit('未找到 lib_symbols')
    npn = pnp = None
    npn_end = None
    for cs, ce in scan_children(text, lib):
        head = text[cs:cs + 60]
        if 'Transistor_BJT:Q_NPN_BCE' in head:
            npn, npn_end = text[cs:ce], ce
        elif 'Transistor_BJT:Q_PNP_BCE' in head:
            pnp = text[cs:ce]
    if not npn or not pnp:
        sys.exit('未找到 Q_NPN_BCE / Q_PNP_BCE 缓存定义')

    def variant(block, old, new, nummap, sp):
        s = block.replace(old, new)
        s = remap_lib_pins(s, nummap)
        return re.sub(r'\(property "Sim\.Pins" "[^"]*"',
                      '(property "Sim.Pins" "%s"' % sp, s)

    newdefs = [
        variant(npn, 'Q_NPN_BCE', 'Q_NPN_ECB', NUM_ECB, '1=E 2=C 3=B'),
        variant(npn, 'Q_NPN_BCE', 'Q_NPN_EBC', NUM_EBC, '1=E 2=B 3=C'),
        variant(pnp, 'Q_PNP_BCE', 'Q_PNP_ECB', NUM_ECB, '1=E 2=C 3=B'),
        variant(pnp, 'Q_PNP_BCE', 'Q_PNP_EBC', NUM_EBC, '1=E 2=B 3=C'),
    ]
    edits.append((npn_end, npn_end, '\n' + '\n'.join(newdefs)))
    report.append('  lib_symbols 新增 Q_NPN_ECB / Q_NPN_EBC / Q_PNP_ECB / Q_PNP_EBC')

    # ---- 1b) 实例换名 + 引脚重编号 ----
    done = set()
    for s, e in items:
        blk = text[s:e]
        if not blk.lstrip().startswith('(symbol'):
            continue
        m = re.search(r'\(lib_id "Transistor_BJT:(Q_(?:NPN|PNP)_BCE)"\)', blk)
        r = re.search(r'\(property "Reference" "([^"]+)"', blk)
        if not m or not r or r.group(1) not in REFMAP:
            continue
        ref = r.group(1)
        old, new = REFMAP[ref]
        nummap = NUM_ECB if new.endswith('ECB') else NUM_EBC
        nb = blk.replace('(lib_id "Transistor_BJT:%s")' % old,
                         '(lib_id "Transistor_BJT:%s")' % new)
        nb = re.sub(r'\(pin "([123])"(\s*\n\s*\(uuid )',
                    lambda mm: '(pin "%s"%s' % (nummap[OLD_NUM_NAME[mm.group(1)]], mm.group(2)),
                    nb)
        edits.append((s, e, nb))
        done.add(ref)
    missing = set(REFMAP) - done
    if missing:
        sys.exit('未处理的三极管: %s' % missing)
    report.append('  12 只 BJT 换符号并按封装重排引脚编号')

    # ---- 2) C3 / C10 垂直翻转 ----
    for s, e in items:
        blk = text[s:e]
        if not blk.lstrip().startswith('(symbol'):
            continue
        r = re.search(r'\(property "Reference" "(C3|C10)"', blk)
        if not r:
            continue
        nb = re.sub(r'(\n\t\t\(at [\d\.\-]+ [\d\.\-]+ \d+\)\n)',
                    '\\1\t\t(mirror x)\n', blk, count=1)
        if nb == blk:
            sys.exit('C%s 翻转失败' % r.group(1))
        edits.append((s, e, nb))
        report.append('  %-4s 加 (mirror x)：+ 极翻到 GND 侧' % r.group(1))

    # ---- 3) R36 -> 100k ----
    hit = False
    for s, e in items:
        blk = text[s:e]
        if blk.lstrip().startswith('(symbol') and '(property "Reference" "R36"' in blk:
            nb = blk.replace('(property "Value" "220/0.25W/350V"',
                             '(property "Value" "100k/0.25W/350V"')
            edits.append((s, e, nb))
            hit = True
            report.append('  R36  220/0.25W/350V -> 100k/0.25W/350V')
    if not hit:
        sys.exit('未找到 R36')

    # ---- 4) R15 / RV1 改串联 ----
    drop = {tuple(sorted(p)) for p in DROP_WIRES}
    for s, e in items:
        blk = text[s:e]
        head = blk.lstrip()
        if head.startswith('(wire'):
            pts = tuple((float(a), float(b)) for a, b in
                        re.findall(r'\(xy ([\d\.\-]+) ([\d\.\-]+)\)', blk))
            if len(pts) == 2 and tuple(sorted(pts)) in drop:
                edits.append((s, e, ''))
                drop.discard(tuple(sorted(pts)))
        elif head.startswith('(label'):
            for nm, x, y, ang in DROP_LABELS:
                if '(label "%s"' % nm in blk and '(at %.2f %.2f %d)' % (x, y, ang) in blk:
                    edits.append((s, e, ''))
    if drop:
        sys.exit('有导线未匹配: %s' % drop)
    report.append('  删除 7 段旧导线 + 2 个标签（SP→RV1.1 与 R15.2→B9 的两条并联支路）')

    anchor = next(s for s, e in items if text[s:e].lstrip().startswith('(wire'))
    edits.append((anchor, anchor, '\n'.join(wire_item(a, b) for a, b in NEW_WIRES) + '\n'))
    report.append('  新增 R15.2 → RV1.1 两段导线，形成 SP-R15-RV1-B9 串联')

    # ---- 应用 ----
    edits.sort(key=lambda t: t[0], reverse=True)
    out = text
    for s, e, rep in edits:
        out = out[:s] + rep + out[e:]
    open(SRC, 'w', encoding='utf-8', newline='').write(out)
    print('已修改 %d 组：' % len(report))
    print('\n'.join(report))


if __name__ == '__main__':
    main()
