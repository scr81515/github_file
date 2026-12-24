import io, re
s = io.open('E:/WorkBuddy-file/PowerAmp_150V/PowerAmp_ADHV4702-1-0-135V.kicad_sch', encoding='utf-8').read()

x0,x1,y0,y1 = 283,308,20,50
def inbox(x,y): return x0<=x<=x1 and y0<=y<=y1

print('=== WIRES ===')
for m in re.finditer(r'\(wire\s*\(pts\s*\(xy ([-\d.]+) ([-\d.]+)\)\s*\(xy ([-\d.]+) ([-\d.]+)\)\)', s):
    x1_,y1_,x2_,y2_ = map(float, m.groups())
    if inbox(x1_,y1_) or inbox(x2_,y2_):
        print('  W', (x1_,y1_),'->',(x2_,y2_))
print('=== JUNCTIONS ===')
for m in re.finditer(r'\(junction\s*\(at ([-\d.]+) ([-\d.]+)\)', s):
    x,y = float(m.group(1)), float(m.group(2))
    if inbox(x,y): print('  J',(x,y))
print('=== LABELS ===')
for m in re.finditer(r'\(label "([^"]+)"\s*\(at ([-\d.]+) ([-\d.]+)', s):
    n,x,y = m.group(1), float(m.group(2)), float(m.group(3))
    if inbox(x,y): print('  L',n,(x,y))
print('=== SYMBOLS ===')
for m in re.finditer(r'\(lib_id "([^"]+)"\)\s*\(at ([-\d.]+) ([-\d.]+) ([-\d.]+)\)', s):
    lib,x,y,rot = m.group(1),float(m.group(2)),float(m.group(3)),m.group(4)
    if inbox(x,y):
        seg=s[m.start():m.start()+1200]
        ref=re.search(r'\(property "Reference" "([^"]+)"',seg)
        print('  S', ref.group(1) if ref else '?', lib, (x,y), 'rot', rot)
