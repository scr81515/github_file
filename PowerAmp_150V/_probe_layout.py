import io, re
p = 'E:/WorkBuddy-file/PowerAmp_150V/PowerAmp_ADHV4702-1-0-135V.kicad_sch'
s = io.open(p, encoding='utf-8').read()

# Rlim current symbol block
i = s.find('(property "Reference" "Rlim"')
st = s.rfind('\n\t(symbol', 0, i) + 2
j = s.find('\n\t(symbol', i + 10)
print('=== Rlim symbol block ===')
print(s[st:j])
print()

# Device:R lib pin geometry (local)
m = re.search(r'\(symbol "R"(.*?)(?=\n\t\t\(symbol "|\n\t\)', s, re.S)
print('=== Device:R lib pins ===')
if m:
    for pm in re.finditer(r'\(pin (\w+) \w+ \(at ([-\d.]+) ([-\d.]+) ([-\d.]+)\)', m.group(1)):
        print('  ', pm.group(1), pm.group(2), pm.group(3), 'rot', pm.group(4))
print()

# All wires with endpoints in a wide box around Qsrc/SRC_C region
print('=== WIRES in x[270,305] y[8,55] ===')
for m in re.finditer(r'\(wire\s*\(pts\s*\(xy ([-\d.]+) ([-\d.]+)\)\s*\(xy ([-\d.]+) ([-\d.]+)\)\)\s*\(stroke', s):
    x1, y1, x2, y2 = map(float, m.groups())
    if all(270 <= v <= 305 for v in (x1, x2)) and all(8 <= v <= 55 for v in (y1, y2)):
        print('  WIRE', (x1, y1), '->', (x2, y2))
print()
print('=== JUNCTIONS in x[270,305] y[8,55] ===')
for m in re.finditer(r'\(junction\s*\(at ([-\d.]+) ([-\d.]+)\)', s):
    x, y = float(m.group(1)), float(m.group(2))
    if 270 <= x <= 305 and 8 <= y <= 55:
        print('  JUNC', (x, y))
print()
print('=== LABELS in x[270,305] y[8,55] ===')
for m in re.finditer(r'\(label "([^"]+)"\s*\(at ([-\d.]+) ([-\d.]+)', s):
    n, x, y = m.group(1), float(m.group(2)), float(m.group(3))
    if 270 <= x <= 305 and 8 <= y <= 55:
        print('  LABEL', n, (x, y))
print()
print('=== SYMBOL placements in x[270,305] y[8,55] ===')
for m in re.finditer(r'\(lib_id "([^"]+)"\)\s*\(at ([-\d.]+) ([-\d.]+) ([-\d.]+)\)', s):
    lib, x, y, rot = m.group(1), float(m.group(2)), float(m.group(3)), m.group(4)
    if 270 <= x <= 305 and 8 <= y <= 55:
        # find nearby reference
        seg = s[m.start():m.start()+1200]
        ref = re.search(r'\(property "Reference" "([^"]+)"', seg)
        print('  SYM', ref.group(1) if ref else '?', lib, 'at', (x, y), 'rot', rot)
