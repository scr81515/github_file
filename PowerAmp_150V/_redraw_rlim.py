import io, uuid

p = 'E:/WorkBuddy-file/PowerAmp_150V/PowerAmp_ADHV4702-1-0-135V.kicad_sch'
s = io.open(p, 'r', encoding='utf-8', newline='').read()
nl = '\r\n' if '\r\n' in s else '\n'

# 1) Locate current Rlim symbol block and replace with horizontal placement at (271.78, 29.21) rot90
i = s.find('(property "Reference" "Rlim"')
st = s.rfind('\n\t(symbol', 0, i) + 2
j = s.find('\n\t(symbol', i + 10)
assert st > 0 and j > st
old_sym = s[st:j]

# reuse existing pin uuids to keep stable
u1 = re_p1 = None
import re
mp1 = re.search(r'\(pin "1"\s*\(uuid "([^"]+)"\)', old_sym)
mp2 = re.search(r'\(pin "2"\s*\(uuid "([^"]+)"\)', old_sym)
up1 = mp1.group(1) if mp1 else str(uuid.uuid4())
up2 = mp2.group(1) if mp2 else str(uuid.uuid4())
usym = re.search(r'\(uuid "([^"]+)"\)', old_sym).group(1)

new_sym = f'''(symbol
\t\t(lib_id "R")
\t\t(at 271.78 29.21 90)
\t\t(unit 1)
\t\t(body_style 1)
\t\t(exclude_from_sim no)
\t\t(in_bom yes)
\t\t(on_board yes)
\t\t(in_pos_files yes)
\t\t(dnp no)
\t\t(uuid "{usym}")
\t\t(property "Reference" "Rlim"
\t\t\t(at 271.78 26.67 0)
\t\t\t(show_name no)
\t\t\t(do_not_autoplace no)
\t\t\t(effects
\t\t\t\t(font
\t\t\t\t\t(size 1.27 1.27)
\t\t\t\t)
\t\t\t)
\t\t)
\t\t(property "Value" "22k/0.5W/50V (Qsrc->SRC_C)"
\t\t\t(at 271.78 32.385 0)
\t\t\t(show_name no)
\t\t\t(do_not_autoplace no)
\t\t\t(effects
\t\t\t\t(font
\t\t\t\t\t(size 1.27 1.27)
\t\t\t\t)
\t\t\t)
\t\t)
\t\t(property "Footprint" ""
\t\t\t(at 271.78 29.21 0)
\t\t\t(hide yes)
\t\t\t(show_name no)
\t\t\t(do_not_autoplace no)
\t\t\t(effects
\t\t\t\t(font
\t\t\t\t\t(size 1.27 1.27)
\t\t\t\t)
\t\t\t)
\t\t)
\t\t(property "Datasheet" ""
\t\t\t(at 271.78 29.21 0)
\t\t\t(hide yes)
\t\t\t(show_name no)
\t\t\t(do_not_autoplace no)
\t\t\t(effects
\t\t\t\t(font
\t\t\t\t\t(size 1.27 1.27)
\t\t\t\t)
\t\t\t)
\t\t)
\t\t(property "Description" ""
\t\t\t(at 271.78 29.21 0)
\t\t\t(hide yes)
\t\t\t(show_name no)
\t\t\t(do_not_autoplace no)
\t\t\t(effects
\t\t\t\t(font
\t\t\t\t\t(size 1.27 1.27)
\t\t\t\t)
\t\t\t)
\t\t)
\t\t(pin "1"
\t\t\t(uuid "{up1}")
\t\t)
\t\t(pin "2"
\t\t\t(uuid "{up2}")
\t\t)
\t\t(instances
\t\t\t(project "PowerAmp_ADHV4702-1-0-135V"
\t\t\t\t(path "/a7d3e8f1-6b24-4c9a-9f10-ad47021a0001"
\t\t\t\t\t(reference "Rlim")
\t\t\t\t\t(unit 1)
\t\t\t\t)
\t\t\t)
\t\t)
\t)'''.replace('\n', nl)

s = s[:st] + new_sym + s[j:]
print('Rlim moved to horizontal (271.78,29.21) rot90')

# 2) Remove the redundant junction at (288.29,36.83)
mj = re.search(r'\(junction\s*\(at 288\.29 36\.83\)\s*\(diameter 0\)\s*\(color 0 0 0 0\)\s*\(uuid "[^"]+"\)\s*\)' + nl, s)
assert mj, 'redundant junction not found'
s = s[:mj.start()] + s[mj.end():]
print('removed redundant junction at (288.29,36.83)')

# 3) Add wires:
#    Rlim pin2 (275.59,29.21) -> Qsrc.C (288.29,29.21)
#    Rlim pin1 (267.97,29.21) -> (267.97,35.56) -> main junction (288.29,35.56)
def wire(x1,y1,x2,y2):
    return f'''(wire
\t\t(pts
\t\t\t(xy {x1} {y1}) (xy {x2} {y2})
\t\t)
\t\t(stroke
\t\t\t(width 0)
\t\t\t(type default)
\t\t)
\t\t(uuid "{uuid.uuid4()}")
\t)'''.replace('\n', nl)

wires = (
    wire('275.59','29.21','288.29','29.21') + nl +
    wire('267.97','29.21','267.97','35.56') + nl +
    wire('267.97','35.56','288.29','35.56')
)
# insert right after Rlim symbol block
ins = st + len(new_sym)
s = s[:ins] + nl + wires + s[ins:]
print('added 3 wires: pin2->Qsrc.C, pin1->down->main junction')

io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('saved')
