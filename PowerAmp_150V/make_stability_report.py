# -*- coding: utf-8 -*-
"""生成《Rev Q 环路稳定性核查报告》：解析模型 + 波特图 + 参数扫描。"""
import math, json, importlib.util, os, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location('ls', os.path.join(HERE, 'loop_stability.py'))
M = importlib.util.module_from_spec(spec); spec.loader.exec_module(M)

R5, R6 = 10e3, 300e3
BETA0, G2, GBW = M.BETA0, M.G2, M.GBW
BASE = M.BASE


def curves(p):
    polys, fz = M.pole_list(p)
    def mag(f):
        v = M.A0 * G2 * BETA0 * math.sqrt(1 + (f / fz) ** 2)
        for _, fp in polys: v /= math.sqrt(1 + (f / fp) ** 2)
        return 20 * math.log10(v)
    def ph(f):
        v = math.degrees(math.atan(f / fz)) - 360 * f * p['td']
        for _, fp in polys: v -= math.degrees(math.atan(f / fp))
        return v
    return mag, ph


def metrics(p):
    mag, ph = curves(p)
    fs = [1.0 * (1e10) ** (i / 5000) for i in range(5001)]
    fc = f180 = None
    for i in range(1, len(fs)):
        if fc is None and mag(fs[i-1]) > 0 >= mag(fs[i]): fc = math.sqrt(fs[i-1] * fs[i])
        if f180 is None and ph(fs[i-1]) > -180 >= ph(fs[i]): f180 = math.sqrt(fs[i-1] * fs[i])
    return dict(fc=fc, PM=180 + ph(fc) if fc else None,
                f180=f180, GM=-mag(f180) if f180 else None,
                mag=mag, ph=ph)


SCEN = [
    ('乐观', '后级极点很高 / 低阻栅驱动 / 10nF 轻载 / 20ns 延迟',
     dict(BASE, c_load=10e-9, td=20e-9, f_vas=15e6, f_drv=30e6, rg_drv=2.0, f_hf=100e6)),
    ('名义', 'Rev Q 现状：20nF 假负载 / 40ns / VAS 6MHz / 驱动 12MHz / Rg 4.7Ω',
     dict(BASE)),
    ('保守', '36.6nF 上限负载 / 80ns / VAS 2MHz / 驱动 5MHz / Rg 6.2Ω',
     dict(BASE, c_load=36.6e-9, td=80e-9, f_vas=2e6, f_drv=5e6, rg_drv=6.2, f_hf=45e6)),
]
BOUND = [
    ('后级完全理想（上界）', '所有后级极点 1GHz、驱动延迟 0、无负载电容',
     dict(BASE, f_vas=1e9, f_drv=1e9, rg_drv=0.01, f_hf=1e9, c_load=1e-12, td=0)),
    ('后级极快（工程极限）', 'VAS/驱动 100MHz、Rg 1Ω、10nF、10ns',
     dict(BASE, f_vas=1e8, f_drv=1e8, rg_drv=1.0, c_load=10e-9, td=10e-9, f_hf=200e6)),
    ('名义但驱动延迟 = 0', 'td=0，其余名义（验证延迟是否决定性）',
     dict(BASE, td=0)),
    ('去掉 C5 超前', 'C5=0.1pF，其余名义',
     dict(BASE, c5=0.1e-12)),
    ('C13 回调 2.2nF', '带宽换稳定，其余名义',
     dict(BASE, c13=2.2e-9)),
]

RES_S, RES_B = [], []
for name, desc, p in SCEN: RES_S.append((name, desc, p, metrics(p)))
for name, desc, p in BOUND: RES_B.append((name, desc, p, metrics(p)))

# ---------------- 相位预算（名义后级）----------------
_, _, _, NOM = RES_S[1]
PHBUD = [(f, NOM['ph'](f), 180 + NOM['ph'](f))
         for f in [100e3, 200e3, 300e3, 500e3, 800e3, 1e6, 1.4e6, 2e6, 3e6, 5e6]]

# ---------------- C13 × C5 扫描 ----------------
C13S = [100e-12, 150e-12, 220e-12, 330e-12, 470e-12, 1e-9, 2.2e-9, 4.7e-9, 10e-9]
C5S = [0.5e-12, 1e-12, 2.2e-12, 4.7e-12, 10e-12, 22e-12, 47e-12]
GRID, FEASIBLE = [], []
for c13 in C13S:
    row = []
    for c5 in C5S:
        p = dict(BASE, c13=c13, c5=c5)
        mag, ph = curves(p)
        fs = [10 * (1e9 / 10) ** (i / 900) for i in range(901)]
        fc = f180 = None
        for i in range(1, len(fs)):
            if fc is None and mag(fs[i-1]) > 0 >= mag(fs[i]): fc = math.sqrt(fs[i-1] * fs[i])
            if f180 is None and ph(fs[i-1]) > -180 >= ph(fs[i]): f180 = math.sqrt(fs[i-1] * fs[i])
        pm = 180 + ph(fc) if fc else None
        gm = -mag(f180) if f180 else None
        row.append((pm, gm))
        if pm is not None and pm >= 45 and gm is not None and gm >= 10:
            FEASIBLE.append((c13, c5, pm, gm))
    GRID.append(row)

# ---------------- 极零点预算表 ----------------
polys_nom, fz_nom = M.pole_list(BASE)
POLES = [('零点', 'C5 × R6 超前零点', fz_nom, '原理图确定')] + \
        [('极点', n, fp, '原理图+手册' if i < 3 else '需假设/待实测')
         for i, (n, fp) in enumerate(polys_nom)]
POLES = [(k, n, f, s) for k, n, f, s in POLES]

# ---------------- 波特图 SVG ----------------
def bode_svg():
    W, H = 1000, 590
    x0, x1 = 70, 965
    f_lo, f_hi = 1e3, 1e8
    def X(f): return x0 + (math.log10(f / f_lo) / math.log10(f_hi / f_lo)) * (x1 - x0)
    YG = lambda db: 32 + (120 - db) / 180 * 218
    YP = lambda ph: 312 + (0 - ph) / 400 * 218
    def path(fn, yfun, f_lo=1e3, f_hi=1e8, n=420):
        pts = []
        for i in range(n + 1):
            f = f_lo * (f_hi / f_lo) ** (i / n)
            v = max(-400, min(130, yfun(fn(f))))
            pts.append('%.1f,%.1f' % (X(f), v))
        return 'M' + ' L'.join(pts)
    o = ['<svg viewBox="0 0 %d %d" width="100%%" xmlns="http://www.w3.org/2000/svg" role="img">' % (W, H)]
    o.append('<title>Rev Q 环路增益与相位波特图</title><desc>名义模型与理想后级上界的环路增益和相位曲线，标注穿越频率、-180 度频率、相位裕度与增益裕度。</desc>')
    o.append('<rect width="%d" height="%d" fill="#ffffff"/>' % (W, H))
    # 网格
    for d in range(1, 9):
        f = 10 ** d
        if f_lo <= f <= f_hi:
            x = X(f)
            o.append('<line x1="%.1f" y1="26" x2="%.1f" y2="530" stroke="#e8e8e4" stroke-width="1"/>' % (x, x))
            lab = ['1k','10k','100k','1M','10M','100M'][d-3] if 3 <= d <= 8 else ''
            if lab: o.append('<text x="%.1f" y="550" font-size="12" fill="#6b6b66" text-anchor="middle">%sHz</text>' % (x, lab))
    for db in [120, 90, 60, 30, 0, -30, -60]:
        y = YG(db)
        o.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="#e8e8e4" stroke-width="1"/>' % (x0, y, x1, y))
        o.append('<text x="62" y="%.1f" font-size="11" fill="#6b6b66" text-anchor="end">%d</text>' % (y + 4, db))
    for ph in [0, -90, -180, -270, -360]:
        y = YP(ph)
        o.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="#e8e8e4" stroke-width="1"/>' % (x0, y, x1, y))
        o.append('<text x="62" y="%.1f" font-size="11" fill="#6b6b66" text-anchor="end">%d°</text>' % (y + 4, ph))
    # 参考线
    o.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="#185FA5" stroke-width="1" stroke-dasharray="4 4" opacity="0.6"/>' % (x0, YG(0), x1, YG(0)))
    o.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="#BA7517" stroke-width="1" stroke-dasharray="4 4" opacity="0.6"/>' % (x0, YP(-180), x1, YP(-180)))
    o.append('<text x="%d" y="20" font-size="13" font-weight="500" fill="#2C2C2A">环路增益 |L| (dB)</text>' % x0)
    o.append('<text x="%d" y="302" font-size="13" font-weight="500" fill="#2C2C2A">环路相位 ∠L (°)</text>' % x0)
    # 曲线：理想后级（虚线）、名义（实线）
    ideal = RES_B[0][3]; nom = NOM
    for magf, phf, col, dash, wid in [
        (ideal['mag'], ideal['ph'], '#8ab4e8', '5 4', 1.6),
        (nom['mag'], nom['ph'], '#185FA5', 'none', 2.2)]:
        o.append('<path d="%s" fill="none" stroke="%s" stroke-width="%s" stroke-dasharray="%s"/>' %
                 (path(magf, YG), col, wid, dash))
        o.append('<path d="%s" fill="none" stroke="%s" stroke-width="%s" stroke-dasharray="%s" opacity="0.85"/>' %
                 (path(phf, YP), '#D08A2C' if dash == 'none' else '#e0be8c', wid, dash))
    # 标注 fc / f180
    for lab, f, col, txt in [
        ('fc', nom['fc'], '#A32D2D', 'fc = %.2f MHz' % (nom['fc'] / 1e6)),
        ('f180', nom['f180'], '#993C1D', 'f180 = %.2f MHz' % (nom['f180'] / 1e6))]:
        x = X(f)
        o.append('<line x1="%.1f" y1="26" x2="%.1f" y2="530" stroke="%s" stroke-width="1.2" stroke-dasharray="3 3" opacity="0.75"/>' % (x, x, col))
        o.append('<text x="%.1f" y="44" font-size="11" fill="%s" text-anchor="middle">%s</text>' % (x, col, txt))
    # PM / GM 注解
    o.append('<rect x="700" y="60" width="255" height="76" rx="8" fill="#FCEBEB" stroke="#A32D2D" stroke-width="0.6"/>')
    o.append('<text x="714" y="82" font-size="12" font-weight="500" fill="#501313">名义模型（Rev Q 现状）</text>')
    o.append('<text x="714" y="101" font-size="12" fill="#791F1F">PM = %.1f°  (要求 ≥45°)</text>' % nom['PM'])
    o.append('<text x="714" y="120" font-size="12" fill="#791F1F">GM = %.1f dB  (要求 ≥10 dB)</text>' % nom['GM'])
    o.append('<rect x="700" y="150" width="255" height="58" rx="8" fill="#E6F1FB" stroke="#185FA5" stroke-width="0.6"/>')
    o.append('<text x="714" y="171" font-size="12" font-weight="500" fill="#0C447C">虚线 = 后级完全理想（上界）</text>')
    o.append('<text x="714" y="191" font-size="12" fill="#185FA5">PM = %.1f°、GM = %.1f dB，仍不达标</text>' % (ideal['PM'], ideal['GM']))
    o.append('<text x="%d" y="578" font-size="11" fill="#6b6b66">蓝/橙实线 = 名义模型增益/相位；浅色虚线 = 理想后级上界。蓝/橙水平虚线为 0 dB 与 −180° 判据，红色竖线为 fc / f180；相位低于 −400° 截断显示。</text>' % x0)
    o.append('</svg>')
    return '\n'.join(o)


def fmt(v, unit, nd=1):
    return ('%.*f %s' % (nd, v, unit)) if v is not None else 'N/A'


def rows_table(data, kind='scen'):
    out = []
    for name, desc, p, r in data:
        cls = 'bad' if (r['PM'] is None or r['PM'] < 45 or r['GM'] is None or r['GM'] < 10) else 'good'
        out.append('<tr class="%s"><td><b>%s</b><div class="sub">%s</div></td>'
                   '<td class="num">%s</td><td class="num">%s</td><td class="num">%s</td><td class="num">%s</td></tr>' %
                   (cls, name, desc,
                    fmt(r['fc'] / 1e6 if r['fc'] else None, 'MHz', 2),
                    fmt(r['PM'], '°'), fmt(r['f180'] / 1e6 if r['f180'] else None, 'MHz', 2),
                    fmt(r['GM'], 'dB')))
    return '\n'.join(out)


POLE_ROWS = '\n'.join(
    '<tr><td><span class="tag %s">%s</span></td><td>%s</td><td class="num">%s</td><td class="sub">%s</td></tr>' %
    ('zero' if k == '零点' else 'pole', k, n,
     ('%.2f MHz' % (f / 1e6)) if f >= 1e6 else ('%.1f kHz' % (f / 1e3)) if f >= 1e3 else ('%.0f Hz' % f),
     s) for k, n, f, s in POLES)

PHBUD_ROWS = '\n'.join(
    '<tr class="%s"><td class="num">%.2f MHz</td><td class="num">%.1f°</td><td class="num"><b>%.1f°</b></td></tr>' %
    ('good' if 180 + ph >= 45 else 'bad', f / 1e6, ph, 180 + ph)
    for f, ph, _ in PHBUD)

GRID_HEAD = '<tr><th>C13 \\ C5</th>' + ''.join('<th>%.1f pF</th>' % (c * 1e12) for c in C5S) + '<th>对应压摆率</th></tr>'
GRID_BODY = []
for i, c13 in enumerate(C13S):
    sr = 0.8 * 130 / (2.2 * 3.3e3 * c13) / 1e6   # V/us 近似
    cells = []
    for pm, gm in GRID[i]:
        if pm is None: cells.append('<td class="g-na">n/a</td>'); continue
        cls = 'g-ok' if (pm >= 45 and gm is not None and gm >= 10) else ('g-mid' if pm >= 0 else 'g-bad')
        cells.append('<td class="%s">%.0f°</td>' % (cls, pm))
    GRID_BODY.append('<tr><td><b>%.0f pF</b></td>%s<td class="num">%.1f V/µs</td></tr>' %
                     (c13 * 1e12, ''.join(cells), sr))
GRID_BODY = '\n'.join(GRID_BODY)

PLAT_ROWS = '\n'.join(
    '<tr><td class="num">%.1f pF</td><td class="num">%.1f kHz</td><td class="num">%.1f dB</td></tr>' %
    (c * 1e12, 1 / (2 * math.pi * R6 * c) / 1e3,
     20 * math.log10(GBW / (1 / (2 * math.pi * R6 * c)) * G2 * BETA0))
    for c in C5S[:5])

NOM = NOM
IDEAL = RES_B[0][3]
HTML = '''<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>PowerAmp_150V Rev Q · 环路稳定性核查（相位裕度 / 增益裕度）</title>
<style>
:root{--bg:#faf9f6;--card:#fff;--ink:#2C2C2A;--mut:#6b6b66;--line:#e5e3dc;--blue:#185FA5;--blueBg:#E6F1FB;--red:#A32D2D;--redBg:#FCEBEB;--amber:#BA7517;--amberBg:#FAEEDA;--green:#0F6E56;--greenBg:#E1F5EE}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:14px/1.7 -apple-system,"Segoe UI","Microsoft YaHei",sans-serif}
.wrap{max-width:1120px;margin:0 auto;padding:32px 28px 80px}
h1{font-size:23px;font-weight:600;margin:0 0 6px}h2{font-size:17px;font-weight:600;margin:36px 0 12px;padding-bottom:8px;border-bottom:1px solid var(--line)}
h3{font-size:15px;font-weight:600;margin:22px 0 8px}p{margin:9px 0}
.meta{color:var(--mut);font-size:12.5px;margin-bottom:20px}
.verdict{background:var(--redBg);border:1px solid #E24B4A;border-left:5px solid var(--red);border-radius:10px;padding:18px 20px;margin:18px 0}
.verdict h2{border:0;margin:0 0 8px;font-size:18px;color:#501313;padding:0}
.verdict p{margin:6px 0;color:#5f1f1f}
.big{display:flex;gap:14px;flex-wrap:wrap;margin:18px 0}
.kpi{flex:1;min-width:200px;background:var(--card);border:1px solid var(--line);border-radius:10px;padding:16px 18px}
.kpi .l{font-size:12px;color:var(--mut)}.kpi .v{font-size:26px;font-weight:600;line-height:1.25;margin:4px 0}
.kpi .n{font-size:12px;color:var(--mut)}.kpi.bad .v{color:var(--red)}.kpi.good .v{color:var(--green)}
table{width:100%;border-collapse:collapse;background:var(--card);border:1px solid var(--line);border-radius:8px;overflow:hidden;font-size:13px;margin:12px 0}
th{background:#f2f0ea;text-align:left;padding:9px 11px;font-weight:600;font-size:12.5px;border-bottom:1px solid var(--line)}
td{padding:9px 11px;border-bottom:1px solid #f0eee8;vertical-align:top}tr:last-child td{border-bottom:0}
td.num{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.sub{font-size:11.5px;color:var(--mut);font-weight:400;margin-top:2px}
tr.bad{background:#fffafa}tr.bad td.num:nth-child(3),tr.bad td.num:nth-child(5){color:var(--red);font-weight:600}
tr.good td.num:nth-child(3),tr.good td.num:nth-child(5){color:var(--green);font-weight:600}
.tag{display:inline-block;padding:1px 7px;border-radius:4px;font-size:11px}
.tag.pole{background:var(--amberBg);color:#633806}.tag.zero{background:var(--blueBg);color:#0C447C}
.g-bad{background:#FCEBEB;color:#A32D2D;text-align:center;font-weight:600}
.g-mid{background:#FAEEDA;color:#854F0B;text-align:center}
.g-ok{background:#E1F5EE;color:#0F6E56;text-align:center;font-weight:600}
.g-na{text-align:center;color:var(--mut)}
.note{background:var(--blueBg);border:1px solid #85B7EB;border-radius:8px;padding:14px 17px;margin:14px 0;font-size:13px}
.warn{background:var(--amberBg);border:1px solid #EF9F27;border-radius:8px;padding:14px 17px;margin:14px 0;font-size:13px}
.chart{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px;margin:14px 0;overflow-x:auto}
code{background:#f2f0ea;padding:1px 5px;border-radius:4px;font-size:12.5px;color:#3C3489}
ul{margin:8px 0;padding-left:22px}li{margin:5px 0}
.foot{margin-top:36px;padding-top:14px;border-top:1px solid var(--line);color:var(--mut);font-size:12px}
</style></head><body><div class="wrap">
<h1>PowerAmp_150V · Rev Q 环路稳定性核查</h1>
<div class="meta">相位裕度 ≥45° / 增益裕度 ≥10 dB 判定　·　对象：<code>PowerAmp_150V.kicad_sch (rev "Q")</code>　·　方法：解析小信号复数环路增益模型（非器件级 SPICE）　·　__DATE__</div>

<div class="verdict"><h2>结论：两项均不满足，且当前补偿架构下无解</h2>
<p><b>相位裕度：</b>名义工况 <b>__PM__°</b>（要求 ≥45°）；<b>即使把后级所有极点推到 1 GHz、驱动延迟设为 0，理论上限也只有 __IDEALPM__°</b> —— 说明这不是「后级不够快」，而是补偿架构本身把环路穿越频率推得过高。</p>
<p><b>增益裕度：</b>名义工况 <b>__GM__ dB</b>（要求 ≥10 dB，负值表示在相位到达 −180° 时环路增益仍大于 1，必然自激）；理想后级上界 __IDEALGM__ dB 虽达标，但任何实际后级都会把它拉成负值。</p>
<p><b>扫描结论：</b>在 C13 = 100 pF~10 nF、C5 = 0.5~47 pF 共 63 组组合中，<b>满足 PM≥45° 且 GM≥10 dB 的组合数为 __NFEAS__</b>。加大 C13 换取稳定会把压摆率压到几 V/µs，直接丢失 50 kHz / 45 V/µs 的驱动能力。</p></div>

<div class="big">
<div class="kpi bad"><div class="l">名义相位裕度 PM</div><div class="v">__PM__°</div><div class="n">要求 ≥45°，缺口 __PMGAP__°</div></div>
<div class="kpi bad"><div class="l">名义增益裕度 GM</div><div class="v">__GM__ dB</div><div class="n">要求 ≥10 dB，缺口 __GMGAP__ dB</div></div>
<div class="kpi bad"><div class="l">名义穿越频率 fc</div><div class="v">__FC__ MHz</div><div class="n">稳定所需 fc ≤ __FCMAX__ MHz</div></div>
<div class="kpi"><div class="l">−180° 相位频率 f180</div><div class="v">__F180__ MHz</div><div class="n">fc 比 f180 高 __RATIO__ 倍</div></div>
</div>

<h2>一、方法、模型与边界</h2>
<p>把整机看成电压串联负反馈复合放大器，环路增益 <code>L(s) = A_U1(s) · G_VAS · G_DRV · G_OUT · β(s) · e^(−s·td)</code>。相位用逐因子累加（连续展开，不做 wrap），因此能正确识别多次 −180° 穿越。判据：<code>fc = |L|=1</code>，<code>PM = 180° + ∠L(fc)</code>；<code>f180 = ∠L 首次 = −180°</code>，<code>GM = −20log|L(f180)|</code>。</p>
<div class="note"><b>关于 PM 出现大幅负值：</b>这不是计算错误。相位采用连续展开，名义模型在 <code>f180 = __F180__ MHz</code> 首次越过 −180°，到 <code>fc = __FC__ MHz</code> 时已累积到约 <b>__PHASEFC__°</b>，即奈奎斯特曲线多次包围 −1 点。工程上应读作「<b>深度不稳定、必然自激</b>」，而不是 0~180° 区间的常规相位裕度。常规写法也可简报为「PM &lt; 0°、GM &lt; 0 dB」。</div>
<table><tr><th>类型</th><th>来源</th><th>频率</th><th>确定性</th></tr>__POLEROWS__</table>
<div class="warn"><b>模型边界（必须读）：</b>这是<b>解析极点预算</b>，不是器件级 SPICE。原因是工程中仍有四类参数未定义：① <code>U6/U7</code> 是「1A 栅驱动」功能框，无具体型号、输出阻抗与传播延迟；② VAS 级 Q2/Q3/Q5 的偏置电流与输入阻抗无标注（<code>/NI</code> 节点阻抗未知，直接影响 R7·C13 极点）；③ 输出 MOS 无 SPICE 模型，<code>IXTH16P50</code> 的 Ciss 用同系列 4700 pF 估计；④ 喷头 <code>C_total</code> 未知（本报告用 20 nF 假负载）。<br>因此数值不是「实测值」，但下面的边界情形表明<b>结论方向对这些不确定性不敏感</b>。</div>

<h2>二、环路增益 / 相位波特图</h2>
<div class="chart">__BODE__</div>

<h2>三、三种工况的判定结果</h2>
<table><tr><th>工况</th><th class="num">fc</th><th class="num">PM</th><th class="num">f180</th><th class="num">GM</th></tr>__SCENROWS__</table>
<p>三种工况覆盖从乐观到保守的参数区间，<b>没有一种满足 PM≥45°，也没有一种满足 GM≥10 dB</b>。</p>

<h3>边界情形（验证结论稳健性）</h3>
<table><tr><th>情形</th><th class="num">fc</th><th class="num">PM</th><th class="num">f180</th><th class="num">GM</th></tr>__BOUNDROWS__</table>
<div class="note"><b>最关键的一行是「后级完全理想」：</b>把所有后级极点设成 1 GHz、驱动延迟设成 0、去掉负载电容后，PM 仍只有 <b>__IDEALPM__°</b>。此时相位损失只剩 U1 开环主极点（−90°）、R7·C13 极点、β 网络高频极点，而 fc 高达 <b>__IDEALFC__ MHz</b>。也就是说，<b>只要 U1 以 45 MHz 全开环增益参与环路、且 R7·C13 作为前馈极点存在，PM 上限就不到 45°</b>。</div>

<h2>四、根因：穿越频率被推高了约一个数量级</h2>
<p>U1（OPA828，45 MHz / 150 V/µs）在本电路里<b>没有局部反馈</b>，以约 120 dB 开环增益工作；<code>R7 3.3k × C13 150pF</code> 是串在前馈通路上的第二个极点，<code>C5 4.7pF</code> 并联 <code>R6 300k</code> 提供 112.9 kHz 超前零点。零点把 U1 的 −20 dB/dec 抵消，形成一段几乎平坦的<b>中频环路增益平台</b>：</p>
<table><tr><th>C5</th><th class="num">超前零点 fz</th><th class="num">中频平台增益</th></tr>__PLATROWS__</table>
<p>平台高度 <code>= (GBW/fz) × G2 × β0</code>，<b>与运放开环增益 AOL 无关</b>（扫描 AOL 60~130 dB，fc 与 PM 完全不变）。当前 41.5 dB 的平台把 fc 推到 5.6 MHz，而 VAS 极点、栅驱动极点、两只功率 MOS 的密勒栅极点、β 网络高频极点和 40 ns 驱动延迟全部聚集在 1~30 MHz，相位在增益还很高时就已越过 −180°。</p>
<h3>名义后级的相位预算：PM≥45° 要求 fc ≤ __FCMAX__ MHz</h3>
<table><tr><th class="num">频率</th><th class="num">∠L</th><th class="num">若在此穿越可得 PM</th></tr>__PHBUDROWS__</table>
<p>实际 fc = __FC__ MHz，比稳定上限高约 <b>__RATIO2__ 倍</b>；需要把中频平台压低约 <b>__NEEDDB__ dB</b> 才能把 fc 降到 0.8 MHz 附近。</p>

<h2>五、C13 × C5 参数扫描：无可行域</h2>
<p>单元格为 PM（名义后级）。绿色 = 同时满足 PM≥45° 且 GM≥10 dB；橙色 = PM 0~45°；红色 = PM&lt;0°（必振荡）。最右列是对应 <code>0.8×130V/(2.2·R7·C13)</code> 的近似压摆率。</p>
<table>__GRIDHEAD____GRIDBODY__</table>
<p><b>共 __NFEAS__ 组满足双判据。</b>表中 PM 最好的格子（C13=10 nF、C5=2.2~4.7 pF，PM≈34~39°）对应主极点仅 4.8 kHz、压摆率约 <b>1.4 V/µs</b>，连最基本的 45 V/µs 都差 30 倍，工程上不可用。<b>结论：在当前「U1 全开环 + 前馈主极点」拓扑下，速度与稳定性不可兼得，改元件值无解。</b></p>

<h2>六、整改方向（按优先级）</h2>
<h3>P0 · 改补偿架构，让大环路只剩一个主导极点</h3>
<ul>
<li><b>把 U1 从「全开环误差放大器」改为带局部反馈的积分级（首选，需专项设计）</b>：给 U1 增加嵌套局部反馈，使 45 MHz 开环增益被局部环吞掉，大环路只保留一个可控主导极点；fc 可设计在 200~500 kHz，此时由上表可见 PM 可达 75~105°。<b>注意：不能简单把 C13 从 /NI 挪到 /ERR—/SUM</b> —— /SUM 同时是大环路反馈取样点，直接跨接会改变直流增益设定；具体接法需重新设计并先做仿真验证。</li>
<li>重新整定 <code>C5</code>：超前零点应放在<b>主极点与后级第一极点之间</b>（当前 112.9 kHz 远低于 321.5 kHz 主极点，反而抬高了中频增益平台）。</li>
<li>若保留现拓扑，必须把中频平台压低 <b>≥__NEEDDB__ dB</b>：降低有效 GBW 或提高 fz，但都会牺牲 50 kHz 梯形波保真度，不推荐。</li>
</ul>
<h3>P1 · 补齐后级可建模性</h3>
<ul>
<li>把 <code>U6/U7</code> 换成具体型号（带宽 ≥20 MHz、传播延迟 &lt;15 ns、输出阻抗 &lt;1 Ω），并把 <code>R16/R18 4.7Ω</code> 从驱动输入改到栅极串阻位置；BOM 中标注输出阻抗与延迟。</li>
<li>VAS 级标注偏置电流与 <code>/NI</code> 节点阻抗；补齐 MJE340/350 与两只功率 MOS 的 SPICE 模型，做器件级 AC 仿真复算。</li>
<li>确定 <code>C_total</code>（喷头 Product Manual 或实测），把输出极点纳入正式模型。</li>
</ul>
<h3>P2 · 实测闭环（不可跳过）</h3>
<ul>
<li>用 <code>TP1(/ERR) / TP2(/NI) / TP5(/OUT) / TP7(/OUT_T)</code> 与 <code>J9 CAL 注入 + R57 1M</code> 做环路注入，网络分析仪或信号源+双通道示波器测 |L| 与 ∠L；<code>C25</code> 是预留的 C5 扫描位（当前 DNP，2.2~10 pF）。</li>
<li>先在 <b>≤20 kHz / ≤60 V / 假负载 ≤20 nF</b> 降额条件下测振铃与阶跃过冲，再逐步加严；任何改版都必须重新测 PM/GM。</li>
</ul>
<div class="warn"><b>ERC 0 违规 / 网表 65 网只证明连线合法，与相位裕度无关。</b>本报告是解析模型判定，用来说明「按现有设计不能判定合格、且存在结构性自激风险」；最终放行必须以注入实测的波特图为准。线性甲乙类架构的 34.5 W 耗散、SOA/散热、<code>C_total ≤36.6 nF</code>、U4~U7/J4 选型等 Rev O/P 遗留项也全部保留。</div>

<div class="foot">计算脚本：<code>loop_stability.py</code>（参数化模型）、<code>make_stability_report.py</code>（本报告生成器），与本报告同目录；所有数值可重算。<br>
数据来源：原理图 Rev Q 网表元件值；TI OPA828 手册（GBW 45 MHz、SR 150 V/µs）；Vishay IRFP450 91233（Ciss 2600 pF / Crss 340 pF / gfs 9.3 S / Qgd 80 nC）；IXYS P 沟道同系列 Ciss ≈4700 pF。生成时间 __DATE__。</div>
</div></body></html>'''

pm_gap = 45 - NOM['PM']; gm_gap = 10 - NOM['GM']
fcmax = 0.8e6
ratio = NOM['fc'] / NOM['f180']
need_db = 20 * math.log10(NOM['fc'] / fcmax)
SUB = {
 '__DATE__': datetime.datetime.now().strftime('%Y-%m-%d %H:%M'),
 '__PM__': '%.1f' % NOM['PM'], '__GM__': '%.1f' % NOM['GM'],
 '__IDEALPM__': '%.1f' % IDEAL['PM'], '__IDEALGM__': '%.1f' % IDEAL['GM'],
 '__IDEALFC__': '%.2f' % (IDEAL['fc'] / 1e6),
 '__PMGAP__': '%.1f' % pm_gap, '__GMGAP__': '%.1f' % gm_gap,
 '__FC__': '%.2f' % (NOM['fc'] / 1e6), '__F180__': '%.2f' % (NOM['f180'] / 1e6),
 '__FCMAX__': '%.2f' % (fcmax / 1e6), '__RATIO__': '%.1f' % ratio,
 '__RATIO2__': '%.0f' % (NOM['fc'] / fcmax), '__NEEDDB__': '%.1f' % need_db,
 '__PHASEFC__': '%.1f' % (NOM['PM'] - 180),
 '__NFEAS__': str(len(FEASIBLE)),
 '__POLEROWS__': POLE_ROWS, '__SCENROWS__': rows_table(RES_S),
 '__BOUNDROWS__': rows_table(RES_B), '__PHBUDROWS__': PHBUD_ROWS,
 '__PLATROWS__': PLAT_ROWS, '__GRIDHEAD__': GRID_HEAD, '__GRIDBODY__': GRID_BODY,
 '__BODE__': bode_svg(),
}
for k, v in SUB.items(): HTML = HTML.replace(k, v)

R = r'E:/WorkBuddy-file/PowerAmp_150V/'
out = R + 'PowerAmp_150V_RevQ_环路稳定性核查_PM_GM.html'
open(out, 'w', encoding='utf-8').write(HTML)
print('报告已写:', out, len(HTML), '字节')
print('名义 PM=%.1f° GM=%.1f dB fc=%.3fMHz f180=%.3fMHz' %
      (NOM['PM'], NOM['GM'], NOM['fc'] / 1e6, NOM['f180'] / 1e6))
print('理想后级上界 PM=%.1f° GM=%.1f dB' % (IDEAL['PM'], IDEAL['GM']))
print('可行组合数', len(FEASIBLE), '需降低平台 %.1f dB' % need_db)
json.dump(dict(nominal=dict(PM=NOM['PM'], GM=NOM['GM'], fc=NOM['fc'], f180=NOM['f180']),
               ideal=dict(PM=IDEAL['PM'], GM=IDEAL['GM'], fc=IDEAL['fc']),
               feasible=len(FEASIBLE), need_db=need_db),
          open(os.path.join(HERE, 'stability_summary.json'), 'w', encoding='utf-8'), indent=2)
