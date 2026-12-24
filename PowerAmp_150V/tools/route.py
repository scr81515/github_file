# -*- coding: utf-8 -*-
"""Orthogonal wire router for generated KiCad schematics.

Grid: 1.27 mm (all placed pins are snapped onto this lattice).
Rules that keep the resulting netlist identical to the intended one:
  * every cell inside a symbol body is a hard obstacle (except its own pins);
  * a pin cell of a *foreign* net is a hard obstacle;
  * collinear overlap with an already routed wire is forbidden (it would short);
  * perpendicular crossing is allowed but costs extra (visually neutral);
  * an endpoint of a foreign wire is a hard obstacle (a wire ending on it would short).
"""
import heapq
from collections import defaultdict

G = 1.27
DIRS = ((1, 0), (0, 1), (-1, 0), (0, -1))
AXIS = (0, 1, 0, 1)          # 0 = horizontal run, 1 = vertical run


def cell_of(pt):
    return (int(round(pt[0] / G)), int(round(pt[1] / G)))


class Router:
    def __init__(self, sch, cross=18.0, turn=3.0, limit=400000):
        self.sch = sch
        self.cross = cross
        self.turn = turn
        self.limit = limit
        self.pin = {}          # cell -> [net, ...]
        self.pt = {}           # cell -> exact (x, y) of a pin
        self.hard = set()      # cells covered by symbol bodies
        self.near = set()      # cells hugging a symbol body (aesthetic penalty)
        self.occ = {}          # cell -> {net: {axis, ...}}
        self.wend = {}         # cell -> {net, ...}
        self.segs = defaultdict(list)     # net -> [((i,j),(i,j)), ...]
        self.tree = defaultdict(set)
        self.failed = []
        self._build()

    # ---------------------------------------------------------------- build
    def _build(self):
        s = self.sch
        for net, plist in s.netpins.items():
            for (ref, num, pt) in plist:
                c = cell_of(pt)
                self.pin.setdefault(c, []).append(net)
                self.pt[c] = pt
        for inst in s.instances:
            x1, y1, x2, y2 = s.bbox(inst)
            i1, i2 = cell_of((x1, 0))[0], cell_of((x2, 0))[0]
            j1, j2 = cell_of((0, y1))[1], cell_of((0, y2))[1]
            for i in range(i1, i2 + 1):
                for j in range(j1, j2 + 1):
                    self.hard.add((i, j))
        for (i, j) in list(self.hard):
            for dx, dy in DIRS:
                n = (i + dx, j + dy)
                if n not in self.hard:
                    self.near.add(n)

    # ------------------------------------------------------------- geometry
    def xy(self, c):
        if c in self.pt:
            return self.pt[c]
        return (round(c[0] * G, 3), round(c[1] * G, 3))

    # ------------------------------------------------------------ obstacles
    def _cost(self, c, net, nd):
        ax = AXIS[nd]
        pn = self.pin.get(c)
        if pn is not None and any(o != net for o in pn):
            return None
        if c in self.hard and pn is None:
            return None
        w = self.wend.get(c)
        if w is not None and net not in w:
            return None
        extra = 0.0
        if c in self.near:
            extra += 0.6                     # keep wires off symbol bodies
        o = self.occ.get(c)
        if o:
            for on, axes in o.items():
                if on == net:
                    continue
                if ax in axes:          # would overlap collinearly -> short
                    return None
                extra += self.cross
        # spread: discourage running glued to foreign wires
        for dx, dy in DIRS:
            no = self.occ.get((c[0] + dx, c[1] + dy))
            if no and any(k != net for k in no):
                extra += 0.3
        return extra

    # ------------------------------------------------------------------ a*
    def _astar(self, net, sources, target):
        t = target
        gsc = {}
        par = {}
        pq = []
        for c in sources:
            h = abs(c[0] - t[0]) + abs(c[1] - t[1])
            for d in range(4):
                k = (c, d)
                if k in gsc:
                    continue
                gsc[k] = 0.0
                par[k] = None
                heapq.heappush(pq, (h, 0.0, c, d))
        n = 0
        while pq:
            f, g, c, d = heapq.heappop(pq)
            if g > gsc.get((c, d), 1e18):
                continue
            if c == t:
                path = [c]
                k = (c, d)
                while par[k] is not None:
                    k = par[k]
                    path.append(k[0])
                path.reverse()
                return path
            n += 1
            if n > self.limit:
                return None
            for nd in range(4):
                if nd == (d + 2) % 4:
                    continue
                nc = (c[0] + DIRS[nd][0], c[1] + DIRS[nd][1])
                step = self._cost(nc, net, nd)
                if step is None:
                    continue
                ng = g + 1.0 + step + (self.turn if nd != d else 0.0)
                if ng >= gsc.get((nc, nd), 1e18):
                    continue
                gsc[(nc, nd)] = ng
                par[(nc, nd)] = (c, d)
                h = abs(nc[0] - t[0]) + abs(nc[1] - t[1])
                heapq.heappush(pq, (ng + h, ng, nc, nd))
        return None

    # ---------------------------------------------------------------- commit
    def _commit(self, net, path):
        i = 0
        while i < len(path) - 1:
            dx = path[i + 1][0] - path[i][0]
            dy = path[i + 1][1] - path[i][1]
            j = i + 1
            while j + 1 < len(path):
                if (path[j + 1][0] - path[j][0], path[j + 1][1] - path[j][1]) != (dx, dy):
                    break
                j += 1
            a, b = path[i], path[j]
            self.segs[net].append((a, b))
            ax = 0 if a[1] == b[1] else 1
            if ax == 0:
                lo, hi = sorted((a[0], b[0]))
                cells = [(x, a[1]) for x in range(lo, hi + 1)]
            else:
                lo, hi = sorted((a[1], b[1]))
                cells = [(a[0], y) for y in range(lo, hi + 1)]
            for c in cells:
                self.occ.setdefault(c, {}).setdefault(net, set()).add(ax)
            self.tree[net].update(cells)
            i = j
        for c in (path[0], path[-1]):
            self.wend.setdefault(c, set()).add(net)

    # ----------------------------------------------------------------- route
    def route(self, net_order=None, passes=3):
        nets = list(self.sch.netpins)
        if net_order is None:
            # short / local nets get first pick of the corridors, long power
            # trunks weave around them afterwards (crossings are electrically safe)
            def span(n):
                cs = [cell_of(p) for (_, _, p) in self.sch.netpins[n]]
                xs = [c[0] for c in cs]
                ys = [c[1] for c in cs]
                return (max(xs) - min(xs)) + (max(ys) - min(ys))
            nets = sorted(nets, key=lambda n: (span(n), len(self.sch.netpins[n])))
        else:
            nets = net_order

        pending = list(nets)
        for attempt in range(passes):
            still = []
            for net in pending:
                pts = []
                for (ref, num, pt) in self.sch.netpins[net]:
                    c = cell_of(pt)
                    if c not in pts:
                        pts.append(c)
                if len(pts) < 2:
                    continue
                tree = set(self.tree.get(net, set())) or {pts[0]}
                self.tree[net] |= tree
                todo = [c for c in pts[1:] if c not in tree]
                while todo:
                    best, bd = None, None
                    for c in todo:
                        d = min(abs(c[0] - t[0]) + abs(c[1] - t[1]) for t in tree)
                        if bd is None or d < bd:
                            best, bd = c, d
                    if best in tree:
                        todo.remove(best)
                        continue
                    if attempt:
                        self.limit = 400000 * (attempt + 1)
                    path = self._astar(net, tree, best)
                    if path is None:
                        still.append((net, best))
                        todo.remove(best)
                        continue
                    self._commit(net, path)
                    tree.update(path)
                    todo.remove(best)
            if not still:
                break
            pending = []
            seen = set()
            for (net, c) in still:
                if net not in seen:
                    seen.add(net)
                    pending.append(net)
            self.failed = still
        return self.failed

    # ------------------------------------------------------------------ emit
    def junctions(self):
        out = []
        for net, segs in self.segs.items():
            deg = defaultdict(int)
            for (a, b) in segs:
                deg[a] += 1
                deg[b] += 1
            js = set(p for p, d in deg.items() if d >= 3)
            for (a, b) in segs:
                ax = 0 if a[1] == b[1] else 1
                lo = (min(a[0], b[0]), min(a[1], b[1]))
                hi = (max(a[0], b[0]), max(a[1], b[1]))
                for p in deg:
                    if p in (a, b):
                        continue
                    if ax == 0 and p[1] == a[1] and lo[0] < p[0] < hi[0]:
                        js.add(p)
                    elif ax == 1 and p[0] == a[0] and lo[1] < p[1] < hi[1]:
                        js.add(p)
            out.extend((net, p) for p in js)
        return out

    def emit(self):
        for net, segs in self.segs.items():
            for (a, b) in segs:
                x1, y1 = self.xy(a)
                x2, y2 = self.xy(b)
                self.sch.wire(x1, y1, x2, y2)
        for net, p in self.junctions():
            x, y = self.xy(p)
            self.sch.junction(x, y)
