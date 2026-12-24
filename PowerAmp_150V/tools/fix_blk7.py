# -*- coding: utf-8 -*-
"""块7（功率输出级）修复：
1. R37(10Ω) 与 C15 由并联改为串联 Zobel：OUT_T -> R37 -> C15 -> GND
2. C15 100nF/250V -> 10nF/630V（100nF 在 50kHz 容抗仅 32Ω，串联后 R37 仍耗 93W）
3. R34/R35 100Ω -> 22Ω（收紧过流保护阈值）
4. 六只 0.22Ω 均流电阻 2W -> 5W
5. 标题栏 Rev D -> Rev E
"""
import re
import sys

SRC = 'PowerAmp_150V.kicad_sch'


def scan_children(text, start):
    depth = 0
    i = start
    out = []
    while i < len(text):
        c = text[i]
        if c == '"':
            i += 1
            while i < len(text) and text[i] != '"':
                if text[i] == '\\':
                    i += 1
                i += 1
            i += 1
            continue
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


def wire_pts(blk):
    m = re.search(r'\(pts\s*(.*?)\)\s*\)', blk, re.S)
    if not m:
        return []
    return [(float(a), float(b)) for a, b in re.findall(r'\(xy ([\-\d\.]+) ([\-\d\.]+)\)', m.group(1))]


def prop(blk, name):
    m = re.search(r'\(property "%s" "([^"]*)"' % re.escape(name), blk)
    return m.group(1) if m else None


def main():
    t = open(SRC, encoding='utf-8').read()
    items = scan_children(t, t.index('(kicad_sch'))

    delete_ranges = []
    replace_blocks = {}   # (s,e) -> new text
    log = []

    # ---------- 1. 删除三根导线 ----------
    kill_wires = [
        {(797.56, 142.24), (797.56, 151.13)},   # C15 上端 -> 主线
        {(797.56, 158.75), (797.56, 161.29)},   # C15 下端 -> GND
        {(784.86, 157.48), (784.86, 160.02)},   # R37 下端 -> GND
    ]
    for s, e in items:
        blk = t[s:e]
        if blk.startswith('(wire'):
            pts = set(wire_pts(blk))
            for kw in kill_wires:
                if pts == kw:
                    delete_ranges.append((s, e))
                    log.append('删除导线 %s' % sorted(pts))

    # ---------- 2. 删除 junction (797.56,142.24) ----------
    for s, e in items:
        blk = t[s:e]
        if blk.startswith('(junction'):
            m = re.search(r'\(at ([\-\d\.]+) ([\-\d\.]+)\)', blk)
            if m and abs(float(m.group(1)) - 797.56) < 0.01 and abs(float(m.group(2)) - 142.24) < 0.01:
                delete_ranges.append((s, e))
                log.append('删除 junction (797.56,142.24)')

    # ---------- 3. 删除悬空 label OUT_T @(797.56,148.59) ----------
    for s, e in items:
        blk = t[s:e]
        if blk.startswith('(label'):
            m = re.search(r'\(at ([\-\d\.]+) ([\-\d\.]+) ([\-\d\.]+)\)', blk)
            if m and abs(float(m.group(1)) - 797.56) < 0.01 and abs(float(m.group(2)) - 148.59) < 0.01:
                delete_ranges.append((s, e))
                log.append('删除 label OUT_T @(797.56,148.59)')

    # ---------- 4. 删除 GND #PWR055 ----------
    for s, e in items:
        blk = t[s:e]
        if blk.startswith('(symbol') and prop(blk, 'Reference') == '#PWR055':
            delete_ranges.append((s, e))
            log.append('删除多余 GND 符号 #PWR055')

    # ---------- 5. C15 移动 + 改值 ----------
    for s, e in items:
        blk = t[s:e]
        if blk.startswith('(symbol') and prop(blk, 'Reference') == 'C15':
            nb = blk
            nb = nb.replace('(at 797.56 154.94 0)', '(at 784.86 161.29 0)')
            nb = nb.replace('(at 797.56 154.94 270)', '(at 784.86 161.29 270)')
            nb = nb.replace('(at 800.354 152.654 0)', '(at 787.9 158.6 0)')
            nb = nb.replace('(at 798.068 157.734 0)', '(at 787.9 162.6 0)')
            nb = nb.replace('"100nF/250V"', '"10nF/630V"')
            # Reference / Value 改左对齐，避免压到本体
            nb = nb.replace(
                '''(property "Reference" "C15"
			(at 787.9 158.6 0)
			(show_name no)
			(do_not_autoplace no)
			(effects
				(font
					(size 1.27 1.27)
				)
			)''',
                '''(property "Reference" "C15"
			(at 787.9 158.6 0)
			(show_name no)
			(do_not_autoplace no)
			(effects
				(font
					(size 1.27 1.27)
				)
				(justify left)
			)''')
            nb = nb.replace(
                '''(property "Value" "10nF/630V"
			(at 787.9 162.6 0)
			(show_name no)
			(do_not_autoplace no)
			(effects
				(font
					(size 1.27 1.27)
				)
			)''',
                '''(property "Value" "10nF/630V"
			(at 787.9 162.6 0)
			(show_name no)
			(do_not_autoplace no)
			(effects
				(font
					(size 1.27 1.27)
				)
				(justify left)
			)''')
            replace_blocks[(s, e)] = nb
            log.append('C15 -> (784.86,161.29), 10nF/630V')

    # ---------- 6. R37 文字重排 ----------
    for s, e in items:
        blk = t[s:e]
        if blk.startswith('(symbol') and prop(blk, 'Reference') == 'R37':
            nb = blk
            nb = nb.replace('(at 787.908 152.4 0)', '(at 787.6 151.6 0)')
            nb = nb.replace('(at 783.844 158.242 0)', '(at 787.6 154.8 0)')
            nb = nb.replace(
                '''(property "Reference" "R37"
			(at 787.6 151.6 0)
			(show_name no)
			(do_not_autoplace no)
			(effects
				(font
					(size 1.27 1.27)
				)
			)''',
                '''(property "Reference" "R37"
			(at 787.6 151.6 0)
			(show_name no)
			(do_not_autoplace no)
			(effects
				(font
					(size 1.27 1.27)
				)
				(justify left)
			)''')
            nb = nb.replace(
                '''(property "Value" "10/2W/500V"
			(at 787.6 154.8 0)
			(show_name no)
			(do_not_autoplace no)
			(effects
				(font
					(size 1.27 1.27)
				)
			)''',
                '''(property "Value" "10/2W/500V"
			(at 787.6 154.8 0)
			(show_name no)
			(do_not_autoplace no)
			(effects
				(font
					(size 1.27 1.27)
				)
				(justify left)
			)''')
            replace_blocks[(s, e)] = nb
            log.append('R37 文字右置左对齐')

    # ---------- 7. GND #PWR054 下移到 C15 下端 ----------
    for s, e in items:
        blk = t[s:e]
        if blk.startswith('(symbol') and prop(blk, 'Reference') == '#PWR054':
            nb = blk
            nb = nb.replace('(at 784.86 160.02 0)', '(at 784.86 165.1 0)')
            nb = nb.replace('(at 784.86 157.48 270)', '(at 784.86 162.56 270)')
            nb = nb.replace('(at 784.86 163.83 270)', '(at 784.86 168.91 270)')
            nb = nb.replace('(at 784.86 160.02 270)', '(at 784.86 165.1 270)')
            replace_blocks[(s, e)] = nb
            log.append('GND #PWR054 -> (784.86,165.1)')

    # ---------- 8. R34 / R35 100Ω -> 22Ω ----------
    for s, e in items:
        blk = t[s:e]
        if blk.startswith('(symbol') and prop(blk, 'Reference') in ('R34', 'R35'):
            ref = prop(blk, 'Reference')
            nb = blk.replace('"100/0.25W/350V"', '"22/0.25W/350V"')
            replace_blocks[(s, e)] = nb
            log.append('%s 100Ω -> 22Ω' % ref)

    # ---------- 9. 均流电阻 2W -> 5W ----------
    for s, e in items:
        blk = t[s:e]
        if blk.startswith('(symbol') and prop(blk, 'Reference') in (
                'R19', 'R21', 'R23', 'R25', 'R27', 'R29'):
            ref = prop(blk, 'Reference')
            nb = blk.replace('"0.22/2W 无感"', '"0.22/5W 无感"')
            replace_blocks[(s, e)] = nb
            log.append('%s 0.22/2W -> 0.22/5W' % ref)

    # ---------- 应用 ----------
    edits = [(s, e, '') for s, e in delete_ranges]
    edits += [(s, e, txt) for (s, e), txt in replace_blocks.items()]
    # 同一位置若既删又替换，以替换为准（不会发生）
    edits.sort(key=lambda x: -x[0])
    for s, e, txt in edits:
        t = t[:s] + txt + t[e:]

    # 标题栏
    t = t.replace('(rev "D")', '(rev "E")', 1)
    t = t.replace('(date "2026-11-12")', '(date "2026-11-12")', 1)

    open(SRC, 'w', encoding='utf-8', newline='').write(t)
    print('\n'.join(log))
    print('OK, 文件已写入')


if __name__ == '__main__':
    main()
