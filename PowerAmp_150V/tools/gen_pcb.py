# -*- coding: utf-8 -*-
"""Build the PCB: outline, mounting holes, footprint placement, GND pours."""
import sys, os, re, json
import pcbnew

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FPDIR = r"D:/Program Files/KiCad/10.0/share/kicad/footprints"
PROJ = os.path.join(ROOT, "PowerAmp_150V")

# ---------------- nets from netlist ----------------
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kisch import parse as sexp_parse

def parse_netlist(path):
    root = sexp_parse(open(path, encoding="utf-8").read())
    pinnet = {}
    def walk(n):
        if isinstance(n, list) and n and n[0] == 'net':
            name = None; nodes = []
            for x in n[1:]:
                if isinstance(x, list) and x[0] == 'name':
                    name = x[1].strip('"')
                if isinstance(x, list) and x[0] == 'node':
                    d = {c[0]: c[1].strip('"') for c in x[1:] if isinstance(c, list)}
                    nodes.append((d.get('ref'), d.get('pin')))
            if name:
                for r, p in nodes:
                    # keep the leading '/': KiCad names root-sheet label nets that way,
                    # and the schematic-parity checker compares names literally
                    pinnet[(r, p)] = name
        elif isinstance(n, list):
            for x in n:
                walk(x)
    walk(root)
    return pinnet

pinnet = parse_netlist(os.path.join(ROOT, "net.txt"))
print("nets parsed:", len(pinnet))

parts = json.load(open(os.path.join(ROOT, "tools", "parts.json"), encoding="utf-8"))

# ---------------- placement (mm) ----------------
W, H = 360.0, 240.0
PL = {
    # output stage (top edge, heatsink)
    "M1": (70, 25), "M2": (110, 25), "M3": (150, 25),
    "M4": (200, 25), "M5": (240, 25), "M6": (280, 25),
    "R18": (70, 52), "R20": (110, 52), "R22": (150, 52),
    "R24": (200, 52), "R26": (240, 52), "R28": (280, 52),
    "R19": (70, 70), "R21": (110, 70), "R23": (150, 70),
    "R25": (200, 70), "R27": (240, 70), "R29": (280, 70),
    "R30": (35, 72), "R31": (322, 72), "R32": (35, 52), "R33": (322, 52),
    "Q6": (18, 48), "Q7": (18, 76), "R16": (18, 100),
    "Q8": (342, 48), "Q9": (342, 76), "R17": (342, 100),
    # bias / spreader
    "Q5": (60, 105), "R14": (90, 100), "R15": (118, 100), "RV1": (145, 100),
    "C10": (180, 100),
    # booster diff pair
    "Q3": (60, 140), "Q4": (95, 140), "R9": (130, 140), "R10": (155, 140),
    "R11": (60, 178), "R12": (185, 140), "R13": (212, 140), "C9": (238, 140),
    # error amp
    "U1": (270, 140), "R5": (300, 135), "R6": (300, 160), "C5": (325, 160),
    "C6": (245, 175), "C7": (270, 175),
    # compensation
    "R7": (298, 195), "C8": (322, 195), "R8": (346, 195),
    # input
    "J1": (20, 158), "R3": (55, 196), "R4": (80, 196), "D3": (105, 190), "D4": (105, 208),
    # aux supplies
    "R1": (130, 210), "R2": (162, 210), "D1": (200, 205), "D2": (222, 205),
    "Q1": (248, 205), "Q2": (248, 225),
    "C1": (285, 205), "C3": (310, 205), "C2": (285, 225), "C4": (310, 225),
    # HV rail decoupling
    "C11": (130, 30), "C12": (130, 52), "C13": (160, 30), "C14": (160, 52),
    # protection
    "Q10": (315, 25), "Q11": (315, 45), "Q12": (315, 65), "R34": (340, 30),
    "R35": (340, 52), "R36": (340, 74),
    # output network / connectors
    "L1": (330, 120), "R37": (330, 145), "C15": (330, 170),
    "J2": (60, 232), "J3": (25, 232), "J4": (190, 232),
}

board = pcbnew.CreateEmptyBoard()
board.SetFileName(PROJ + ".kicad_pcb")

# ---- board outline ----
def edge(x1, y1, x2, y2):
    seg = pcbnew.PCB_SHAPE(board)
    seg.SetShape(pcbnew.SHAPE_T_SEGMENT)
    seg.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(x1), pcbnew.FromMM(y1)))
    seg.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(x2), pcbnew.FromMM(y2)))
    seg.SetLayer(pcbnew.Edge_Cuts)
    seg.SetWidth(pcbnew.FromMM(0.1))
    board.Add(seg)

edge(0, 0, W, 0); edge(W, 0, W, H); edge(W, H, 0, H); edge(0, H, 0, 0)

# mounting holes come from the schematic (MH1..MH4, NPTH) - nothing to do here

# ---- nets ----
nets = {}
for nm in set(pinnet.values()):
    n = pcbnew.NETINFO_ITEM(board, nm)
    board.Add(n)
    nets[nm] = n.GetNetCode()

gnd = nets["/GND"]

# ---- footprints ----
libcache = {}
placed = []
for p in parts:
    ref, fpname, lib = p["ref"], p["fp"].split(":")[1], p["fp"].split(":")[0]
    if ref in placed:
        continue
    placed.append(ref)
    if lib not in libcache:
        libcache[lib] = os.path.join(FPDIR, lib + ".pretty")
    fp = pcbnew.FootprintLoad(libcache[lib], fpname)
    if fp is None:
        print("!! footprint not found:", p["fp"]); continue
    # keep the full library-qualified FPID so schematic-parity sees a match
    try:
        fp.SetFPID(pcbnew.LIB_ID(lib, fpname))
    except Exception as e:
        print("  (SetFPID skipped:", e, ")")
    board.Add(fp)
    fp.SetReference(ref)
    fp.SetValue(p["value"])
    x, y = PL.get(ref, (200, 120))
    fp.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y)))
    if ref.startswith("MH"):
        # mounting holes: not in BOM, matching the pinless schematic symbol
        fp.SetAttributes(fp.GetAttributes() | pcbnew.FP_EXCLUDE_FROM_BOM)
    if ref in ("Q8", "Q9", "R17", "R31", "R33", "R34", "R35", "R36",
               "R13", "C5", "C7", "R6", "C15", "R37", "L1"):
        fp.SetOrientationDegrees(0)
    # assign pad nets
    for pad in fp.Pads():
        num = pad.GetNumber()
        nm = pinnet.get((ref, num))
        if nm:
            pad.SetNetCode(nets[nm])
        else:
            print("  no net for", ref, num)

# ---- GND pours ----
def pour(layer, name):
    z = pcbnew.PCB_ZONE(board)
    z.SetLayer(layer)
    z.SetNetCode(gnd)
    z.SetLocalClearance(pcbnew.FromMM(0.6))
    z.SetMinThickness(pcbnew.FromMM(0.3))
    z.SetThermalReliefGap(pcbnew.FromMM(0.6))
    z.SetThermalReliefSpokeWidth(pcbnew.FromMM(0.8))
    pts = pcbnew.SHAPE_POLY_SET()
    pts.NewOutline()
    for (px, py) in [(2, 2), (W - 2, 2), (W - 2, H - 2), (2, H - 2)]:
        pts.AppendCorner(pcbnew.VECTOR2I(pcbnew.FromMM(px), pcbnew.FromMM(py)), -1)
    z.SetOutline(pts)
    z.SetZoneName(name)
    board.Add(z)

pour(pcbnew.F_Cu, "GND_F")
pour(pcbnew.B_Cu, "GND_B")

pcbnew.SaveBoard(PROJ + ".kicad_pcb", board)
print("saved", PROJ + ".kicad_pcb", "footprints:", len(list(board.GetFootprints())))

# ---- restore project netclasses (SaveBoard resets .kicad_pro) ----
import json
HV_NETS = ["HV_P", "HV_N", "OUT", "OUT_T", "SU", "SL",
           "S1", "S2", "S3", "S4", "S5", "S6",
           "G1", "G1A", "G1B", "G1C", "G2", "G2A", "G2B", "G2C",
           "CL1", "CL2", "B9", "SP", "D8", "D9", "LB1", "LB2", "TH"]
pro = PROJ + ".kicad_pro"
cfg = json.load(open(pro, encoding="utf-8"))
ns = cfg.setdefault("net_settings", {})
classes = ns.setdefault("classes", [])
for c in classes:
    if c.get("name") == "Default":
        c["clearance"] = 0.5
        c["track_width"] = 0.6
        c["via_diameter"] = 0.8
        c["via_drill"] = 0.4
base = next((c for c in classes if c.get("name") == "Default"), None)
if base and not any(c.get("name") == "HV" for c in classes):
    hv = dict(base)
    hv.update(name="HV", clearance=2.5, track_width=4.0,
              via_diameter=3.0, via_drill=1.5, priority=0)
    classes.insert(0, hv)
ns["netclass_patterns"] = [{"netclass": "HV", "pattern": "/" + n} for n in HV_NETS]
json.dump(cfg, open(pro, "w", encoding="utf-8"), indent=2)
print("kicad_pro: HV netclass restored,", len(HV_NETS), "patterns")

# ---- overlap check ----
import itertools
def bbox(fp):
    bb = fp.GetBoundingBox()
    return (bb.GetLeft(), bb.GetTop(), bb.GetRight(), bb.GetBottom())
bad = []
for a, b in itertools.combinations(board.GetFootprints(), 2):
    ra, rb = bbox(a), bbox(b)
    if ra[0] < rb[2] and rb[0] < ra[2] and ra[1] < rb[3] and rb[1] < ra[3]:
        # ignore text-only bbox overlap: use courtyard check
        ca, cb = a.GetCourtyard(pcbnew.F_CrtYd), b.GetCourtyard(pcbnew.F_CrtYd)
        if ca.Collide(cb):
            bad.append((a.GetReference(), b.GetReference()))
print("courtyard overlaps:", len(bad), bad[:20])
