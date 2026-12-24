# -*- coding: utf-8 -*-
"""Minimal KiCad 9/10 .kicad_sch generator (s-expression based)."""
import os, re, uuid, math

LIBDIR = r"D:/Program Files/KiCad/10.0/share/kicad/symbols"

# ---------------- s-expression parser ----------------
def tokenize(s):
    i, n = 0, len(s)
    while i < n:
        c = s[i]
        if c in ' \t\r\n':
            i += 1
        elif c in '()':
            yield c; i += 1
        elif c == '"':
            j = i + 1; buf = []
            while j < n:
                if s[j] == '\\':
                    buf.append(s[j:j+2]); j += 2; continue
                if s[j] == '"':
                    break
                buf.append(s[j]); j += 1
            yield '"' + ''.join(buf) + '"'
            i = j + 1
        else:
            j = i
            while j < n and s[j] not in ' \t\r\n()"':
                j += 1
            yield s[i:j]; i = j

def parse(s):
    stack = [[]]
    for t in tokenize(s):
        if t == '(':
            stack.append([])
        elif t == ')':
            top = stack.pop(); stack[-1].append(top)
        else:
            stack[-1].append(t)
    return stack[0][0]

def dump(node, indent=0):
    pad = '\t' * indent
    if isinstance(node, list):
        if not node:
            return pad + '()'
        # single line if all atoms and short
        if all(not isinstance(x, list) for x in node) and sum(len(str(x)) for x in node) < 70:
            return pad + '(' + ' '.join(str(x) for x in node) + ')'
        out = [pad + '(' + str(node[0])]
        for x in node[1:]:
            out.append(dump(x, indent + 1))
        out.append(pad + ')')
        return '\n'.join(out)
    return pad + str(node)

# ---------------- library symbol access ----------------
_libcache = {}
def load_lib(name):
    if name in _libcache:
        return _libcache[name]
    path = os.path.join(LIBDIR, name + '.kicad_sym')
    root = parse(open(path, encoding='utf-8').read())
    d = {}
    for node in root[1:]:
        if isinstance(node, list) and node and node[0] == 'symbol':
            d[node[1].strip('"')] = node
    _libcache[name] = d
    return d

def flatten(node, libname, depth=0):
    """Resolve (extends "BASE") by copying the base symbol's geometry."""
    import copy
    ext = [x for x in node if isinstance(x, list) and x[0] == 'extends']
    if not ext or depth > 5:
        return [x for x in node if not (isinstance(x, list) and x[0] == 'extends')]
    base_name = ext[0][1].strip('"')
    base = copy.deepcopy(load_lib(libname)[base_name])
    base = flatten(base, libname, depth + 1)
    newname = node[1].strip('"')
    base[1] = '"%s"' % newname
    for x in base:
        if isinstance(x, list) and x[0] == 'symbol':
            old = x[1].strip('"')
            suffix = old.split('_', 1)[1] if '_' in old else '1_1'
            x[1] = '"%s_%s"' % (newname, suffix)
    propmap = {x[1]: x for x in node if isinstance(x, list) and x[0] == 'property'}
    out = []
    for x in base:
        if isinstance(x, list) and x[0] == 'property' and x[1] in propmap:
            out.append(propmap[x[1]])
        else:
            out.append(x)
    have = {x[1] for x in base if isinstance(x, list) and x[0] == 'property'}
    for k, v in propmap.items():
        if k not in have:
            out.append(v)
    return out


def get_symbol(libname, symname):
    lib = load_lib(libname)
    key = symname
    if key not in lib:
        cands = [k for k in lib if k.startswith(symname + '_')]
        if not cands:
            raise KeyError(f'{libname}:{symname} not found. e.g. {list(lib)[:8]}')
        key = cands[0]
    return key, flatten(lib[key], libname)

def sym_pins(node, unit=0):
    """Return {pinnum: (x, y, angle, name, etype)} for a library symbol node or sub-symbol."""
    pins = {}
    def walk(n):
        if isinstance(n, list) and n:
            if n[0] == 'pin':
                at = next(x for x in n if isinstance(x, list) and x[0] == 'at')
                num = next((x[1].strip('"') for x in n if isinstance(x, list) and x[0] == 'number'), None)
                nm = next((x[1].strip('"') for x in n if isinstance(x, list) and x[0] == 'name'), '')
                if num is not None:
                    pins[num] = (float(at[1]), float(at[2]), float(at[3]), nm, n[1])
            for x in n:
                walk(x)
    walk(node)
    return pins

def unit_of(node):
    """Return list of (unit, style) from sub-symbol names like NAME_1_1."""
    out = []
    for x in node:
        if isinstance(x, list) and x[0] == 'symbol':
            m = re.search(r'_(\d+)_(\d+)$', x[1].strip('"'))
            if m:
                out.append((int(m.group(1)), int(m.group(2))))
    return out

def sub_symbols(node):
    """{(unit,style): node}"""
    d = {}
    for x in node:
        if isinstance(x, list) and x[0] == 'symbol':
            m = re.search(r'_(\d+)_(\d+)$', x[1].strip('"'))
            if m:
                d[(int(m.group(1)), int(m.group(2)))] = x
    return d

def _norm_pinpos(px, py, ang, mirror):
    x, y = px, py
    if mirror == 'x':
        y = -y
    elif mirror == 'y':
        x = -x
    a = int(ang) % 360
    if a == 0: rx, ry = x, y
    elif a == 90: rx, ry = -y, x
    elif a == 180: rx, ry = -x, -y
    elif a == 270: rx, ry = y, -x
    else: rx, ry = x, y
    return rx, ry

def pin_abs(X, Y, ang, mirror, px, py):
    rx, ry = _norm_pinpos(px, py, ang, mirror)
    return (round(X + rx, 3), round(Y - ry, 3))

def dir_abs(ang, mirror, dx, dy):
    rx, ry = _norm_pinpos(dx, dy, ang, mirror)
    return (rx, -ry)


def sym_geom_points(node, unit=1):
    """All graphic+pin points of a symbol unit, in local coords (Y up)."""
    subs = sub_symbols(node)
    keep = [(u, s) for (u, s) in subs if u in (0, unit)]
    pts = []

    def add(n):
        if not isinstance(n, list) or not n:
            return
        t = n[0]
        if t == 'rectangle':
            for tag in ('start', 'end'):
                q = [c for c in n if isinstance(c, list) and c[0] == tag]
                if q:
                    pts.append((float(q[0][1]), float(q[0][2])))
        elif t == 'polyline':
            q = [c for c in n if isinstance(c, list) and c[0] == 'pts']
            if q:
                for c in q[0]:
                    if isinstance(c, list) and c[0] == 'xy':
                        pts.append((float(c[1]), float(c[2])))
        elif t == 'circle':
            q = [c for c in n if isinstance(c, list) and c[0] == 'center']
            r = [c for c in n if isinstance(c, list) and c[0] == 'radius']
            if q and r:
                cx, cy, rr = float(q[0][1]), float(q[0][2]), float(r[0][1])
                pts.extend([(cx - rr, cy - rr), (cx + rr, cy + rr)])
        elif t == 'arc':
            for tag in ('start', 'mid', 'end'):
                q = [c for c in n if isinstance(c, list) and c[0] == tag]
                if q:
                    pts.append((float(q[0][1]), float(q[0][2])))
        elif t == 'pin':
            at = [c for c in n if isinstance(c, list) and c[0] == 'at']
            ln = [c for c in n if isinstance(c, list) and c[0] == 'length']
            if at:
                px, py, pa = float(at[0][1]), float(at[0][2]), float(at[0][3])
                pts.append((px, py))
                if ln:
                    L = float(ln[0][1])
                    pts.append((px + L * math.cos(math.radians(pa)),
                                py + L * math.sin(math.radians(pa))))
        for c in n:
            if isinstance(c, list):
                add(c)

    for (u, s) in keep:
        add(subs[(u, s)])
    return pts


def sym_bbox_local(node, unit=1):
    pts = sym_geom_points(node, unit)
    if not pts:
        return (0.0, 0.0, 0.0, 0.0)
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


def snap(v, g=1.27):
    return round(round(v / g) * g, 3)


# ---------------- schematic builder ----------------
def U():
    return str(uuid.uuid4())

PAPER = {"A4": (297, 210), "A3": (420, 297), "A2": (594, 420), "A1": (841, 594), "A0": (1189, 841)}

class Sch:
    STUB = True
    # nets rendered with power symbols instead of text labels
    POWER_NETS = set()
    # project-local library name for custom power rails (e.g. "+150V")
    CUSTOM_LIB = "PowerAmp"
    # native body direction (schematic coords, y down) of the power templates
    # GND: bar below pin; +/-V (cloned from +15V/-15V): arrow above pin
    _PW_BODY = {'GND': (0, 1)}

    def __init__(self, project, paper="A3", title="", rev="A", company="", comments=()):
        self.project = project
        self.uuid = U()
        self.paper = paper
        self.title = title
        self.rev = rev
        self.company = company
        self.comments = list(comments)
        self.libsyms = {}     # lib_id -> node
        self.items = []
        self.pinmap = {}      # (ref, pinnum) -> (x,y)
        self.refs = []
        self._labels = []
        self.instances = []   # placed symbol records (for bbox / router)
        self.netpins = {}     # net -> [(ref, pinnum, (x,y))]
        self.bom = {}         # ref -> BOM record
        self.pwrcnt = 0       # auto number for #PWR refs
        self.custom_power = {}  # name -> plain-named node for the project lib

    def _custom_power_node(self, name):
        """Clone an official power template into a custom rail symbol (+150V ...)."""
        import copy
        if name in self.custom_power:
            return self.custom_power[name]
        base = ('+15V' if name.startswith('+')
                else '-15V' if name.startswith('-') else 'GND')
        node = copy.deepcopy(flatten(load_lib('power')[base], 'power'))
        node[1] = '"%s"' % name
        for x in node:
            if isinstance(x, list) and x[0] == 'symbol':
                old = x[1].strip('"')
                suffix = old.split('_', 1)[1] if '_' in old else '0_1'
                x[1] = '"%s_%s"' % (name, suffix)
            if isinstance(x, list) and x[0] == 'property' and x[1] == '"Value"':
                x[2] = '"%s"' % name
            if isinstance(x, list) and x[0] == 'property' and x[1] == '"Description"':
                x[2] = '"Power symbol creates a global label with name \\"%s\\""' % name
        self.custom_power[name] = node
        return node

    def _plib(self, net):
        """Library name hosting a given power rail."""
        return 'power' if net in load_lib('power') else self.CUSTOM_LIB

    def _reg(self, lib_id, libname, symname, extra_props=None):
        if lib_id in self.libsyms:
            return self.libsyms[lib_id]
        import copy
        if libname == self.CUSTOM_LIB:
            # custom power rail cloned from an official template
            node = copy.deepcopy(self._custom_power_node(symname))
            node[1] = '"%s"' % lib_id
            self.libsyms[lib_id] = node
            return node
        lib = load_lib(libname)
        if symname in lib:
            node = flatten(lib[symname], libname)
        else:
            key, node = get_symbol(libname, symname)
        node = copy.deepcopy(node)
        node[1] = '"%s"' % lib_id
        self.libsyms[lib_id] = node
        return node

    def sym(self, ref, value, x, y, libname, symname, angle=0, mirror=None,
            unit=1, footprint="", nets=None, fields=None, hide_value=False,
            ref_at=None, val_at=None, extra_props=None, dnp=False, stub=None,
            hide_ref=False, val_justify=None):
        lib_id = f"{libname}:{symname}"
        if stub is None:
            stub = Sch.STUB
        x, y = snap(x), snap(y)
        node = self._reg(lib_id, libname, symname)
        pins = sym_pins(node)
        # filter pins by unit
        subs = sub_symbols(node)
        keep = set()
        for (u, s) in subs:
            if u == 0 or u == unit:
                keep.add((u, s))
        # recompute pins for this unit only
        pins_u = {}
        for (u, s) in keep:
            pins_u.update(sym_pins(subs[(u, s)]))
        if not pins_u:
            pins_u = pins

        self.refs.append(ref)
        lines = []
        lines.append('\t(symbol')
        lines.append(f'\t\t(lib_id "{lib_id}")')
        at = f'\t\t(at {x:g} {y:g} {angle})'
        lines.append(at)
        if mirror:
            lines.append(f'\t\t(mirror {mirror})')
        lines.append(f'\t\t(unit {unit})')
        lines.append('\t\t(exclude_from_sim no)')
        # honour the library symbol's BOM/board flags (e.g. MountingHole: in_bom no)
        lib_inbom = next((x[1].strip('"') for x in node
                          if isinstance(x, list) and x[0] == 'in_bom'), 'yes')
        lib_onboard = next((x[1].strip('"') for x in node
                            if isinstance(x, list) and x[0] == 'on_board'), 'yes')
        lines.append(f'\t\t(in_bom {lib_inbom})')
        lines.append(f'\t\t(on_board {lib_onboard})')
        lines.append(f'\t\t(dnp {"yes" if dnp else "no"})')
        lines.append(f'\t\t(uuid "{U()}")')
        # properties
        rx, ry = ref_at if ref_at else (x + 2.54, y - 2.54)
        vx, vy = val_at if val_at else (x + 2.54, y + 2.54)
        props = [("Reference", ref, rx, ry, hide_ref),
                 ("Value", value, vx, vy, hide_value),
                 ("Footprint", footprint, x, y, True),
                 ("Datasheet", "~", x, y, True),
                 ("Description", "", x, y, True)]
        if fields:
            for k, v in fields.items():
                props.append((k, v, x, y, True))
        # field text renders at (symbol angle + field angle): compensate so
        # Reference/Value always stay horizontal regardless of symbol rotation
        text_ang = (-int(angle)) % 360
        for name, val, px_, py_, hide in props:
            lines.append(f'\t\t(property "{name}" "{val}"')
            lines.append(f'\t\t\t(at {px_:g} {py_:g} {text_ang})')
            lines.append('\t\t\t(effects')
            lines.append('\t\t\t\t(font (size 1.27 1.27))')
            if hide:
                lines.append('\t\t\t\t(hide yes)')
            elif name == 'Value' and val_justify:
                lines.append(f'\t\t\t\t(justify {val_justify})')
            lines.append('\t\t\t)')
            lines.append('\t\t)')
        for num in sorted(pins_u, key=lambda s: (len(s), s)):
            lines.append(f'\t\t(pin "{num}" (uuid "{U()}"))')
        lines.append('\t\t(instances')
        lines.append(f'\t\t\t(project "{self.project}"')
        lines.append(f'\t\t\t\t(path "/{self.uuid}"')
        lines.append(f'\t\t\t\t\t(reference "{ref}")')
        lines.append(f'\t\t\t\t\t(unit {unit})')
        lines.append('\t\t\t\t)')
        lines.append('\t\t\t)')
        lines.append('\t\t)')
        lines.append('\t)')
        self.items.append('\n'.join(lines))

        pos = {}
        alias = {}
        for num, (px, py, pang, nm, et) in pins_u.items():
            pos[num] = pin_abs(x, y, angle, mirror, px, py)
            if nm:
                alias[nm] = num
                alias[nm.upper()] = num
        for num, p in pos.items():
            self.pinmap[(ref, num)] = p
        self.instances.append(dict(ref=ref, lib_id=lib_id, node=node, x=x, y=y,
                                   angle=angle, mirror=mirror, unit=unit))
        if nets:
            for key, net in nets.items():
                num = key if key in pos else alias.get(key) or alias.get(str(key).upper())
                if num is None or num not in pos:
                    raise KeyError(f'{ref}: pin {key} not found, pins={sorted(pos)}')
                if net:
                    flag = str(net).endswith('!')
                    if flag:
                        net = str(net)[:-1]
                    self.netpins.setdefault(net, []).append((ref, num, pos[num]))
                    if stub:
                        if flag:
                            self.pwr_flag(pos[num], angle, mirror, pins_u[num][2], net)
                        elif net in self.POWER_NETS:
                            self.power_stub(pos[num], angle, mirror, pins_u[num][2], net)
                        else:
                            self.stub_label(pos[num], angle, mirror, pins_u[num][2], net)
        return pos

    def bbox(self, inst):
        """Absolute bounding box (x1,y1,x2,y2) of a placed symbol incl. pins."""
        x1, y1, x2, y2 = sym_bbox_local(inst['node'], inst['unit'])
        corners = [(x1, y1), (x1, y2), (x2, y1), (x2, y2)]
        P = [pin_abs(inst['x'], inst['y'], inst['angle'], inst['mirror'], px, py)
             for (px, py) in corners]
        xs = [p[0] for p in P]
        ys = [p[1] for p in P]
        return min(xs), min(ys), max(xs), max(ys)

    def power_stub(self, pt, ang, mirror, pinang, net, length=2.54):
        """Stub from a component pin ending in a power symbol (GND / +V / -V).

        The symbol's pin (at its origin) lands exactly on the stub end and its
        body extends away from the component pin along the stub direction.
        """
        a = int(pinang) % 360
        dx, dy = {0: (1, 0), 90: (0, 1), 180: (-1, 0), 270: (0, -1)}[a]
        ddx, ddy = dir_abs(ang, mirror, -dx, -dy)
        ddx, ddy = int(round(ddx)), int(round(ddy))
        x2 = round(pt[0] + ddx * length, 3)
        y2 = round(pt[1] + ddy * length, 3)
        self.wire(pt[0], pt[1], x2, y2)
        # rotation so the body points along the stub:
        #   GND bar hangs below the pin (native down)
        #   +/-V arrow points up (native up)
        native = self._PW_BODY.get(net, (0, -1))
        if native == (0, 1):      # GND
            rot = {(0, 1): 0, (1, 0): 90, (0, -1): 180, (-1, 0): 270}[(ddx, ddy)]
        else:                     # +/-V arrow
            rot = {(0, -1): 0, (-1, 0): 90, (0, 1): 180, (1, 0): 270}[(ddx, ddy)]
        self.pwrcnt += 1
        ref = f"#PWR{self.pwrcnt:03d}"
        vx, vy, vj = self._pw_text(x2, y2, ddx, ddy)
        self.sym(ref, net, x2, y2, self._plib(net), net, angle=rot,
                 hide_ref=True, stub=False,
                 ref_at=(x2 - ddx * 2.54, y2 - ddy * 2.54),
                 val_at=(vx, vy), val_justify=vj)

    @staticmethod
    def _pw_text(x2, y2, ddx, ddy):
        """Value text position + justification for a power symbol at (x2,y2)."""
        if ddx:                                  # horizontal stub
            if ddx > 0:
                return round(x2 + 3.81, 3), y2, None
            return round(x2 - 3.81, 3), y2, 'right'
        if ddy < 0:                              # stub up: text above arrow
            return x2, round(y2 - 3.81, 3), None
        return x2, round(y2 + 3.81, 3), None     # stub down: text below

    def pwr_flag(self, pt, ang, mirror, pinang, net, length=5.08):
        """Stub from a component pin: power symbol at the end + PWR_FLAG beside it.

        Both pins land exactly on the wire's far endpoint (KiCad only connects
        pins at wire endpoints, not mid-segment). The PWR_FLAG (power_out pin)
        satisfies ERC's "power input not driven" check for the whole net.
        """
        a = int(pinang) % 360
        dx, dy = {0: (1, 0), 90: (0, 1), 180: (-1, 0), 270: (0, -1)}[a]
        ddx, ddy = dir_abs(ang, mirror, -dx, -dy)
        ddx, ddy = int(round(ddx)), int(round(ddy))
        x2 = round(pt[0] + ddx * length, 3)
        y2 = round(pt[1] + ddy * length, 3)
        self.wire(pt[0], pt[1], x2, y2)
        # power symbol at the stub end
        native = self._PW_BODY.get(net, (0, -1))
        if native == (0, 1):      # GND
            rot = {(0, 1): 0, (1, 0): 90, (0, -1): 180, (-1, 0): 270}[(ddx, ddy)]
        else:                     # +/-V arrow
            rot = {(0, -1): 0, (-1, 0): 90, (0, 1): 180, (1, 0): 270}[(ddx, ddy)]
        self.pwrcnt += 1
        ref = f"#PWR{self.pwrcnt:03d}"
        vx, vy, vj = self._pw_text(x2, y2, ddx, ddy)
        self.sym(ref, net, x2, y2, self._plib(net), net, angle=rot,
                 hide_ref=True, stub=False,
                 ref_at=(x2 - ddx * 2.54, y2 - ddy * 2.54),
                 val_at=(vx, vy), val_justify=vj)
        # PWR_FLAG pin coincident with the wire endpoint, graphic perpendicular;
        # its value text is hidden (the flag graphic itself marks the declaration)
        if ddx:                    # horizontal wire -> flag up
            frot = 0
        else:                      # vertical wire -> flag to the right
            frot = 270
        self.pwrcnt += 1
        fref = f"#FLG{self.pwrcnt:03d}"
        self.sym(fref, "PWR_FLAG", x2, y2, "power", "PWR_FLAG", angle=frot,
                 hide_ref=True, hide_value=True, stub=False,
                 ref_at=(x2, round(y2 - 2.54, 3)), val_at=(x2, round(y2 - 3.81, 3)))

    def stub_label(self, pt, ang, mirror, pinang, net, length=2.54):
        # direction pin points (into body) -> stub goes opposite
        import math
        a = int(pinang) % 360
        dx, dy = {0: (1, 0), 90: (0, 1), 180: (-1, 0), 270: (0, -1)}[a]
        ddx, ddy = dir_abs(ang, mirror, -dx, -dy)
        x2 = round(pt[0] + ddx * length, 3)
        y2 = round(pt[1] + ddy * length, 3)
        self.wire(pt[0], pt[1], x2, y2)
        if abs(ddx) > 0.5:
            if ddx > 0:
                self.label(net, x2, y2, 0, 'left')
            else:
                self.label(net, x2, y2, 180, 'right')
        else:
            if ddy > 0:
                self.label(net, x2, y2, 270, 'left')
            else:
                self.label(net, x2, y2, 90, 'left')

    def wire(self, x1, y1, x2, y2):
        self.items.append(
            f'\t(wire\n\t\t(pts\n\t\t\t(xy {x1:g} {y1:g}) (xy {x2:g} {y2:g})\n\t\t)\n'
            f'\t\t(stroke\n\t\t\t(width 0)\n\t\t\t(type default)\n\t\t)\n\t\t(uuid "{U()}")\n\t)')

    def polywire(self, pts):
        for i in range(len(pts) - 1):
            self.wire(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1])

    def junction(self, x, y):
        self.items.append(f'\t(junction\n\t\t(at {x:g} {y:g})\n\t\t(diameter 0)\n'
                          f'\t\t(color 0 0 0 0)\n\t\t(uuid "{U()}")\n\t)')

    def no_connect(self, x, y):
        self.items.append(f'\t(no_connect\n\t\t(at {snap(x):g} {snap(y):g})\n'
                          f'\t\t(uuid "{U()}")\n\t)')

    def label(self, name, x, y, ang=0, justify='left'):
        self.items.append(
            f'\t(label "{name}"\n\t\t(at {x:g} {y:g} {ang})\n\t\t(effects\n'
            f'\t\t\t(font (size 1.27 1.27)) (justify {justify} bottom)\n\t\t)\n'
            f'\t\t(uuid "{U()}")\n\t)')
        self._labels.append((name, round(x, 3), round(y, 3)))

    def check(self):
        seen = {}
        bad = []
        for name, x, y in self._labels:
            k = (x, y)
            if k in seen and seen[k] != name:
                bad.append((k, seen[k], name))
            seen[k] = name
        return bad

    def text(self, s, x, y, size=2.0, bold=False, color=None, justify='left'):
        s = s.replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n')
        b = '\n\t\t\t\t(bold yes)' if bold else ''
        self.items.append(
            f'\t(text "{s}"\n\t\t(exclude_from_sim no)\n\t\t(at {x:g} {y:g} 0)\n\t\t(effects\n'
            f'\t\t\t(font (size {size:g} {size:g}){b}) (justify {justify} bottom)\n\t\t)\n'
            f'\t\t(uuid "{U()}")\n\t)')

    def rect(self, x1, y1, x2, y2, color=(120, 120, 120)):
        self.items.append(
            f'\t(rectangle\n\t\t(start {x1:g} {y1:g})\n\t\t(end {x2:g} {y2:g})\n'
            f'\t\t(stroke (width 0.254) (type dash) (color {color[0]} {color[1]} {color[2]} 1))\n'
            f'\t\t(fill (type none))\n\t\t(uuid "{U()}")\n\t)')

    def render(self):
        out = []
        out.append('(kicad_sch')
        out.append('\t(version 20250114)')
        out.append('\t(generator "eeschema")')
        out.append('\t(generator_version "9.0")')
        out.append(f'\t(uuid "{self.uuid}")')
        out.append(f'\t(paper "{self.paper}")')
        out.append('\t(title_block')
        out.append(f'\t\t(title "{self.title}")')
        out.append('\t\t(date "2026-11-09")')
        out.append(f'\t\t(rev "{self.rev}")')
        if self.company:
            out.append(f'\t\t(company "{self.company}")')
        for i, c in enumerate(self.comments, 1):
            out.append(f'\t\t(comment {i} "{c}")')
        out.append('\t)')
        out.append('\t(lib_symbols')
        for lib_id in sorted(self.libsyms):
            out.append(dump(self.libsyms[lib_id], 2))
        out.append('\t)')
        out.extend(self.items)
        out.append('\t(sheet_instances\n\t\t(path "/"\n\t\t\t(page "1")\n\t\t)\n\t)')
        out.append('\t(embedded_fonts no)')
        out.append(')')
        return '\n'.join(out) + '\n'

    def save(self, path):
        with open(path, 'w', encoding='utf-8') as f:
            f.write(self.render())
        # project-local symbol library for custom power rails (+150V ...)
        if self.custom_power:
            d = os.path.dirname(os.path.abspath(path))
            out = ['(kicad_symbol_lib',
                   '\t(version 20251024)',
                   '\t(generator "kicad_symbol_editor")',
                   '\t(generator_version "10.0")']
            for name in sorted(self.custom_power):
                out.append(dump(self.custom_power[name], 1))
            out.append(')')
            with open(os.path.join(d, self.CUSTOM_LIB + '.kicad_sym'),
                      'w', encoding='utf-8') as f:
                f.write('\n'.join(out) + '\n')
            tbl = ('(sym_lib_table\n\t(version 7)\n'
                   f'\t(lib (name "{self.CUSTOM_LIB}") (type "KiCad") '
                   f'(uri "${{KIPRJMOD}}/{self.CUSTOM_LIB}.kicad_sym") (options "") '
                   '(descr "项目自定义电源符号 (+150V/-150V)"))\n)\n')
            with open(os.path.join(d, 'sym-lib-table'), 'w', encoding='utf-8') as f:
                f.write(tbl)
