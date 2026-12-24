# -*- coding: utf-8 -*-
"""
PowerAmp_150V Rev Q 环路稳定性解析模型（小信号复数环路增益）
不依赖 SPICE 器件模型；每个极点/零点均由原理图元件值或数据手册参数显式给出。
输出：穿越频率 fc、相位裕度 PM、-180° 频率 f180、增益裕度 GM，以及参数扫描。
"""
import math, json

# ---------------------------------------------------------------- 固定参数（原理图 / 网表）
R5, R6, C5 = 10e3, 300e3, 4.7e-12
R7, C13 = 3.3e3, 150e-12
BETA0 = R5 / (R5 + R6)              # 1/31
FZ0 = 1 / (2 * math.pi * R6 * C5)   # C5 超前零点
FPB0 = 1 / (2 * math.pi * (R5 * R6 / (R5 + R6)) * C5)  # 反馈网络高频极点
AOL_DB, GBW = 120.0, 45e6          # TI OPA828: 45MHz / 150V/us；AOL 典型 120dB
A0 = 10 ** (AOL_DB / 20)
FP1 = GBW / A0                      # 运放开环主极点
G2 = 130.0 / 14.0                   # VAS+输出级 DC 电压增益（U1 ±14V -> 130V）

# MOS 有效输入电容：Ciss + (1+Av)*Crss（共源密勒）
AV_CS = 9.3
CISS_N, CRSS_N = 2600e-12, 340e-12   # Vishay IRFP450 (91233)
CISS_P, CRSS_P = 4700e-12, 300e-12   # IXYS IXTH16P50（同系列 10P50P=4700pF / 20P50P=5120pF）
CEFF_N = CISS_N + (1 + AV_CS) * CRSS_N
CEFF_P = CISS_P + (1 + AV_CS) * CRSS_P
ROUT_STAGE = 0.3                     # 0.2R 源极电阻 + 1/gfs(9.3S)≈0.11R


def pole_list(p):
    """返回 (名称, 频率) 列表"""
    rg = p['rg_drv']
    fgN = 1 / (2 * math.pi * rg * CEFF_N)
    fgP = 1 / (2 * math.pi * rg * CEFF_P)
    fout = 1 / (2 * math.pi * ROUT_STAGE * p['c_load'])
    fp13 = 1 / (2 * math.pi * R7 * p['c13'])
    fz = 1 / (2 * math.pi * R6 * p['c5'])
    fpb = 1 / (2 * math.pi * (R5 * R6 / (R5 + R6)) * p['c5'])
    return ([('U1 开环主极点', FP1),
             ('R7·C13 主极点', fp13),
             ('β 网络高频极点', fpb),
             ('VAS 极点', p['f_vas']),
             ('栅驱动极点', p['f_drv']),
             ('M1 栅极点(密勒)', fgN),
             ('M4 栅极点(密勒)', fgP),
             ('输出极点', fout),
             ('U1 高频极点', p['f_hf'])], fz)


def mag_db(f, polys, fz):
    m = A0 * G2 * BETA0 * math.sqrt(1 + (f / fz) ** 2)
    for _, fp in polys:
        m /= math.sqrt(1 + (f / fp) ** 2)
    return 20 * math.log10(m)


def phase_deg(f, polys, fz, td):
    """连续相位（逐因子累加，天然展开，避免 wrap）"""
    ph = math.degrees(math.atan(f / fz))       # β 零点：+90°
    for _, fp in polys:
        ph -= math.degrees(math.atan(f / fp))
    ph -= 360.0 * f * td                       # 纯延迟
    return ph


def crossing(polys, fz, td, lo=1.0, hi=1e9):
    """找 |L|=1 的第一个交叉（从低频向高频扫）"""
    n = 3000
    fs = [lo * (hi / lo) ** (i / n) for i in range(n + 1)]
    prev_f, prev_m = fs[0], mag_db(fs[0], polys, fz)
    for f in fs[1:]:
        m = mag_db(f, polys, fz)
        if prev_m > 0 >= m:
            a, b = prev_f, f
            for _ in range(80):
                mid = math.sqrt(a * b)
                if mag_db(mid, polys, fz) > 0: a = mid
                else: b = mid
            return math.sqrt(a * b)
        prev_f, prev_m = f, m
    return None


def f180(polys, fz, td, lo=1.0, hi=1e9):
    """找相位第一次达到 -180° 的频率"""
    n = 4000
    fs = [lo * (hi / lo) ** (i / n) for i in range(n + 1)]
    prev_f, prev_p = fs[0], phase_deg(fs[0], polys, fz, td)
    for f in fs[1:]:
        ph = phase_deg(f, polys, fz, td)
        if prev_p > -180 >= ph:
            a, b = prev_f, f
            for _ in range(80):
                mid = math.sqrt(a * b)
                if phase_deg(mid, polys, fz, td) > -180: a = mid
                else: b = mid
            return math.sqrt(a * b)
        prev_f, prev_p = f, ph
    return None


def analyze(p):
    polys, fz = pole_list(p)
    fc = crossing(polys, fz, p['td'])
    f180v = f180(polys, fz, p['td'])
    out = dict(c13_pF=p['c13'] * 1e12, c5_pF=p['c5'] * 1e12,
               c_load_nF=p['c_load'] * 1e9, td_ns=p['td'] * 1e9)
    out['fz_kHz'] = fz / 1e3
    out['fp13_kHz'] = 1 / (2 * math.pi * R7 * p['c13']) / 1e3
    if fc:
        out['fc_MHz'] = fc / 1e6
        out['PM_deg'] = 180 + phase_deg(fc, polys, fz, p['td'])
        out['phase_at_fc'] = phase_deg(fc, polys, fz, p['td'])
    else:
        out['fc_MHz'], out['PM_deg'] = None, None
    if f180v:
        out['f180_MHz'] = f180v / 1e6
        out['GM_dB'] = -mag_db(f180v, polys, fz)
    else:
        out['f180_MHz'], out['GM_dB'] = None, None
    out['poles'] = [(n, fp / 1e6) for n, fp in polys]
    return out


BASE = dict(c13=150e-12, c5=4.7e-12, c_load=20e-9, td=40e-9,
            f_vas=6e6, f_drv=12e6, rg_drv=4.7, f_hf=60e6)

SCENARIOS = {
    '乐观（后级极点很高 / 驱动延迟小 / 轻载）': dict(BASE, c_load=10e-9, td=20e-9,
        f_vas=15e6, f_drv=30e6, rg_drv=2.0, f_hf=100e6),
    '名义（Rev Q 现状，20nF 假负载）': dict(BASE),
    '保守（VAS/驱动较慢 / 上限负载 36.6nF / 延迟 80ns）': dict(BASE,
        c_load=36.6e-9, td=80e-9, f_vas=2e6, f_drv=5e6, rg_drv=6.2, f_hf=45e6),
}

if __name__ == '__main__':
    print('=' * 78)
    print('可确定极零点（原理图 + 数据手册）')
    print('  β0=1/%.1f  fz=%.1f kHz  fpβ=%.2f MHz  fp13=%.1f kHz  fp1=%.0f Hz'
          % (1 / BETA0, FZ0 / 1e3, FPB0 / 1e6, 1 / (2 * math.pi * R7 * C13) / 1e3, FP1))
    print('  Ceff(N)=%.2f nF  Ceff(P)=%.2f nF  A0=%.0f  G2=%.2f'
          % (CEFF_N / 1e-9, CEFF_P / 1e-9, A0, G2))
    results = {}
    for name, p in SCENARIOS.items():
        r = analyze(p)
        results[name] = r
        print('\n--- %s ---' % name)
        print('  fc   = %s MHz    PM = %s °' % (
            '%.3f' % r['fc_MHz'] if r['fc_MHz'] else 'N/A',
            '%.1f' % r['PM_deg'] if r['PM_deg'] is not None else 'N/A'))
        print('  f180 = %s MHz    GM = %s dB' % (
            '%.3f' % r['f180_MHz'] if r['f180_MHz'] else 'N/A',
            '%.1f' % r['GM_dB'] if r['GM_dB'] is not None else 'N/A'))
        print('  极点(MHz): ' + ', '.join('%s %.2f' % (n, f) for n, f in r['poles'][1:]))
    json.dump(results, open('loop_results.json', 'w', encoding='utf-8'),
              ensure_ascii=False, indent=2)
    print('\n已写 loop_results.json')
