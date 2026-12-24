# -*- coding: utf-8 -*-
"""Rev H：R1/R2/R9/R12/R13/R37 改为 2 只 2W 金属膜串联（常规可购件）"""
import re, uuid as ul

SRC = 'PowerAmp_150V.kicad_sch'
FP_OLD = 'Resistor_THT:R_Axial_Power_L20.0mm_W6.4mm_P22.40mm'
FP_NEW = 'Resistor_THT:R_Axial_DIN0516_L15.5mm_D5.0mm_P20.32mm_Horizontal'

def scan_children(text, start):
    depth = 0; i = start; out = []
    while i < len(text):
        c = text[i]
        if c == '"':
            i += 1
            while i < len(text) and text[i] != '"':
                if text[i] == '\\': i += 1
                i += 1
            i += 1; continue
        if c == '(':
            if depth == 1: cs = i
            depth += 1
        elif c == ')':
            depth -= 1
            if depth == 1: out.append((cs, i + 1))
            if depth == 0: break
        i += 1
    return out

def fmt(x):
    s = '%.2f' % x
    return s[:-1] if s.endswith('0') else s

# (位号, 旧值, 新子值, B中心坐标, 电源符号lib:旧坐标->新坐标, 待删导线点集, 待删标签)
SPECS = [
    ('R1',  '15k/5W/500V', '7.5k/2W/350V', (36.83, 59.69),
     ('PowerAmp:+150V', (38.10, 59.69), (33.02, 59.69)),
     [{(40.64, 59.69), (38.10, 59.69)}], []),
    ('R2',  '15k/5W/500V', '7.5k/2W/350V', (36.83, 171.45),
     ('PowerAmp:-150V', (38.10, 171.45), (33.02, 171.45)),
     [{(40.64, 171.45), (38.10, 171.45)}], []),
    ('R9',  '18k/2W/500V', '9.1k/2W/350V', (320.04, 87.63),
     ('PowerAmp:+150V', (323.85, 87.63), (316.23, 87.63)),
     [], []),
    ('R12', '39k/1W/500V', '20k/2W/350V', (373.38, 45.72),
     ('PowerAmp:-150V', (373.38, 46.99), (373.38, 41.91)),
     [{(373.38, 49.53), (373.38, 46.99)}], []),
    ('R13', '39k/1W/500V', '20k/2W/350V', (374.65, 148.59),
     ('PowerAmp:-150V', (374.65, 147.32), (374.65, 152.40)),
     [{(374.65, 144.78), (374.65, 147.32)}], []),
    ('R37', '10/2W/500V',  '5.1/2W/350V', (784.86, 146.05),
     None,
     [{(784.86, 142.24), (784.86, 149.86)}],
     [('OUT_T', (784.86, 147.32))]),
]

def main():
    t = open(SRC, encoding='utf-8').read()
    items = scan_children(t, t.index('(kicad_sch'))
    edits = []  # (start, end, newtext)

    def sym_block(ref):
        for s, e in items:
            blk = t[s:e]
            if blk.startswith('(symbol') and ('(property "Reference" "%s"' % ref) in blk:
                return s, e, blk
        raise AssertionError(ref + ' 未找到')

    for aref, oldval, subval, bcenter, power, delw, dellbl in SPECS:
        s, e, blk = sym_block(aref)
        m = re.search(r'\(symbol\n\t\t\(lib_id "[^"]+"\)\n\t\t\(at ([\d\.]+) ([\d\.]+) (\d+)\)', blk)
        ax, ay, aang = float(m.group(1)), float(m.group(2)), m.group(3)
        # --- 修改 A：位号 +A、值、封装 ---
        a = blk.replace('(property "Reference" "%s"' % aref,
                        '(property "Reference" "%sA"' % aref, 1)
        a = a.replace('(reference "%s")' % aref, '(reference "%sA")' % aref, 1)
        assert a != blk or ('%sA' % aref) in a
        a = a.replace('"%s"' % oldval, '"%s"' % subval, 1)
        a = a.replace(FP_OLD, FP_NEW, 1)
        # --- 克隆 B ---
        b = a.replace('"%sA"' % aref, '"%sB"' % aref)
        b = b.replace('(at %s %s %s)' % (fmt(ax), fmt(ay), aang),
                      '(at %s %s %s)' % (fmt(bcenter[0]), fmt(bcenter[1]), aang), 1)
        # 可见字段（Reference/Value）随中心平移
        dx, dy = bcenter[0] - ax, bcenter[1] - ay
        for prop in ('Reference', 'Value'):
            mm = re.search(r'\(property "%s" "[^"]+"\n\t\t\t\(at ([\d\.]+) ([\d\.]+) (\d+)\)' % prop, b)
            fx, fy, fa = float(mm.group(1)), float(mm.group(2)), mm.group(3)
            b = b.replace('(at %s %s %s)' % (fmt(fx), fmt(fy), fa),
                         '(at %s %s %s)' % (fmt(fx + dx), fmt(fy + dy), fa), 1)
        # 隐藏字段（Footprint/Datasheet/Description）挪到 B 中心
        b = b.replace('(at %s %s 270)' % (fmt(ax), fmt(ay)),
                      '(at %s %s 270)' % (fmt(bcenter[0]), fmt(bcenter[1])))
        # 新 uuid
        b = re.sub(r'\(uuid "[0-9a-f\-]+"\)', '(uuid "%s")' % ul.uuid4(), b)
        edits.append((s, e, a + b))
        print('%-4s -> %-4s + %-4s  值=%s  B中心=(%.2f,%.2f)' % (aref, aref + 'A', aref + 'B', subval, bcenter[0], bcenter[1]))

    # --- 平移电源符号 ---
    for aref, oldval, subval, bcenter, power, delw, dellbl in SPECS:
        if not power:
            continue
        lib, (ox, oy), (nx, ny) = power
        found = False
        for s, e in items:
            blk = t[s:e]
            if blk.startswith('(symbol') and ('lib_id "%s"' % lib) in blk and \
               re.search(r'\(at %s %s ' % (fmt(ox), fmt(oy)), blk):
                nb = re.sub(r'\(at ([\d\.]+) ([\d\.]+)( \d+)?',
                            lambda m: '(at %s %s%s' % (fmt(float(m.group(1)) - ox + nx),
                                                       fmt(float(m.group(2)) - oy + ny),
                                                       m.group(3) or ''), blk)
                edits.append((s, e, nb)); found = True
                print('电源符号 %s (%.2f,%.2f) -> (%.2f,%.2f)' % (lib, ox, oy, nx, ny))
                break
        assert found, '电源符号 %s@%s 未找到' % (lib, (ox, oy))

    # --- 删除导线 ---
    for aref, oldval, subval, bcenter, power, delw, dellbl in SPECS:
        for kill in delw:
            hit = False
            for s, e in items:
                blk = t[s:e]
                if blk.startswith('(wire'):
                    pts = set((round(float(a), 2), round(float(c), 2))
                              for a, c in re.findall(r'\(xy ([\-\d\.]+) ([\-\d\.]+)\)', blk))
                    if pts == kill:
                        edits.append((s, e, '')); hit = True
                        print('删线', sorted(kill))
                        break
            assert hit, '导线 %s 未找到' % sorted(kill)

    # --- 删除标签 ---
    for aref, oldval, subval, bcenter, power, delw, dellbl in SPECS:
        for lname, (lx, ly) in dellbl:
            hit = False
            for s, e in items:
                blk = t[s:e]
                if blk.startswith('(label') and blk.split('"')[1] == lname:
                    mm = re.search(r'\(at ([\d\.]+) ([\d\.]+)', blk)
                    if abs(float(mm.group(1)) - lx) < 0.01 and abs(float(mm.group(2)) - ly) < 0.01:
                        edits.append((s, e, '')); hit = True
                        print('删标签', lname, (lx, ly))
                        break
            assert hit, '标签 %s@%s 未找到' % (lname, (lx, ly))

    # --- 应用（倒序） ---
    for s, e, nb in sorted(edits, key=lambda x: -x[0]):
        t = t[:s] + nb + t[e:]
    t = t.replace('(rev "G")', '(rev "H")', 1)
    open(SRC, 'w', encoding='utf-8', newline='').write(t)
    print('rev -> H，已写盘')

if __name__ == '__main__':
    main()
