/* ============================================================================
 * fu6832_reg.h —— FU6832 寄存器定义头文件（Keil C51）
 * ----------------------------------------------------------------------------
 * 【这个文件干什么】
 *   把 FU6832 芯片内部的硬件寄存器映射成 C 语言里可以直接读写的"名字"，
 *   让上层代码不必记忆十六进制地址。属于整个工程的最底层（硬件抽象层）。
 *
 * 【背景知识：FU6832 的双核结构】
 *   FU6832 = 8051 CPU 内核 + ME 电机控制引擎（硬件 FOC 加速器）。
 *   8051 内核负责"发号施令"（配置参数、跑 Modbus、做速度/位置 PI），
 *   ME 引擎负责"实时苦力"（Clarke/Park 变换、电流环、SVPWM 全部硬件完成）。
 *   因此本工程里绝大部分 FOC 寄存器写一次即可，不需要 CPU 每个 PWM 周期干预。
 *
 * 【两类寄存器】
 *   1) SFR：标准 8051 特殊功能寄存器，地址 0x80~0xFF，用 Keil 关键字 sfr 声明。
 *      标准部分（P0~P3、TMOD、TL0、TH0、TCON、IE、SCON...）已在 <REG51.H> 里，
 *      本文件只补 FU6832 新增的 UART1 与 P4 口。切勿重复定义，否则 C51 报错。
 *   2) XSFR：FU6832 把 DRV/FOC/TIM2 等模块寄存器映射到 xdata 空间
 *      0x4000~0x40FF，称为"分页外部 SFR"。用 XRAM8(addr) 宏像访问
 *      外部 RAM 一样读写，这也是 FOC 硬件配置的主要入口。
 *
 * 【命名约定】
 *   xxx_H / xxx_L = 同一个 16 位寄存器的高字节 / 低字节地址。
 *   16 位寄存器必须"先写高字节、再写低字节"（见 xsfr_w16 说明），
 *   因为硬件在写低字节时才会把 16 位数据整体锁存进模块。
 * ============================================================================ */
#ifndef FU6832_REG_H
#define FU6832_REG_H

/* ---- 统一数据类型别名：8051 是 8 位机，明确位宽可避免溢出隐患 ---- */
typedef unsigned char  u8;    /* 无符号 8 位  */
typedef unsigned int   u16;   /* 无符号 16 位（Keil C51 的 int 就是 16 位） */
typedef unsigned long  u32;   /* 无符号 32 位 */
typedef signed int     s16;   /* 有符号 16 位 */
typedef signed long    s32;   /* 有符号 32 位 */

/* ----------------------------------------------------------------------------
 * FU6832 专有 SFR（标准 REG51.H 里没有的部分）
 *   UT_CR    : UART1 控制/状态寄存器（相当于标准 8051 的 SCON）
 *              bit0=RI 接收中断标志，bit1=TI 发送中断标志
 *   UT_DR    : UART1 数据缓冲（收/发共用，相当于 SBUF）
 *   UT_BAUDH/L : UART1 波特率分频器高/低字节
 *   P4       : 第 4 组 IO 口数据寄存器
 *   P4_OE    : P4 口输出使能（1=输出，0=输入）
 *
 * 兼容处理：Keil C51 用 sfr；SDCC 用 __sfr __at。用宏判断编译器，
 * 使同一份源码既能用 Keil 正式编译，也能用免费 SDCC 做语法检查。
 * ---------------------------------------------------------------------------- */
#if defined(__SDCC) || defined(__SDCC__)
__sfr __at (0x98) UT_CR;
__sfr __at (0x99) UT_DR;
__sfr __at (0x9A) UT_BAUDL;
__sfr __at (0x9B) UT_BAUDH;
__sfr __at (0xE8) P4;
__sfr __at (0xE9) P4_OE;
#define XRAM8(addr)  (*(unsigned char volatile __xdata *)(addr))
#else
sfr UT_CR    = 0x98;
sfr UT_DR    = 0x99;
sfr UT_BAUDL = 0x9A;
sfr UT_BAUDH = 0x9B;
sfr P4       = 0xE8;
sfr P4_OE    = 0xE9;

/* XSFR 访问宏：把地址强制转成"volatile xdata 指针"再解引用。
 * volatile 必不可少——告诉编译器该值会被硬件改动，禁止优化掉读写。 */
#define XRAM8(addr)  (*(unsigned char volatile xdata *)(addr))
#endif

/* ============================================================================
 * 引脚功能选择 / 驱动模块（DRV）寄存器
 * ============================================================================ */
#define PH_SEL          0x404C   /* 引脚复用选择；bit6=UART1EN 把 P0.5/P0.6 切为 TXD/RXD */
#define DRV_CR          0x4062   /* 驱动控制：PWM 计数使能、FOC 模式、预驱输出使能、方向 */
#define DRV_ARR_H       0x405E   /* PWM 载波周期高字节（与 DRV_ARR_L 组成 16 位） */
#define DRV_ARR_L       0x405F   /* PWM 载波周期低字节 */
#define DRV_DTR         0x4060   /* 死区时间设置码 */

/* ============================================================================
 * FOC / ME 电机控制引擎寄存器
 *   CR0/CR1/CR2 决定"怎么算"：采样方式、角度来源、SVPWM 等；
 *   CSO 是电流采样偏置；IDREF/IQREF 是 d/q 轴电流给定；
 *   DQKP/DQKI 是硬件电流环 PI 参数；DMAX/QMAX 等是输出限幅；
 *   __THETA 是电角度，RTHESTEP 是"每个载波周期角度增量"（强拉/估算角用）；
 *   带 "__" 前缀的是 ME 引擎的只读/双口观测寄存器（如 __IA 相电流、__EOME）。
 * ============================================================================ */
#define FOC_CR0         0x409F   /* FOC 控制 0：电流采样方式、母线采样源 */
#define FOC_CR1         0x40A0   /* FOC 控制 1：角度来源（编码器强拉/估算器）、SVPWM */
#define FOC_CR2         0x40A1   /* FOC 控制 2：速度估算/角度补偿等 */
#define FOC_TSMIN       0x40A2   /* 最小采样时间窗口 */
#define FOC_TRGDLY      0x40A5   /* ADC 触发延时 */
#define FOC_CSO_H       0x40A6   /* 电流采样零偏（CSO）高字节 */
#define FOC_CSO_L       0x40A7   /* 电流采样零偏低字节 */
#define FOC_RTHESTEP_H  0x40A8   /* 角度增量高字节：每个 PWM 周期电角度前进量（Q15） */
#define FOC_RTHESTEP_L  0x40A9   /* 角度增量低字节：小数累加部分 */
#define FOC_RTHEACC_H   0x40AA   /* 角度累加器高字节 */
#define FOC_RTHEACC_L   0x40AB   /* 角度累加器低字节 */
#define FOC_RTHECNT     0x40AC   /* 角度增量计数/分频 */
#define FOC_THECOR      0x40AD   /* 角度补偿值 */
#define FOC_DMAX_H      0x40B0   /* d 轴电流环输出上限高字节 */
#define FOC_DMAX_L      0x40B1   /* d 轴电流环输出上限低字节 */
#define FOC_DMIN_H      0x40B2   /* d 轴电流环输出下限高字节 */
#define FOC_DMIN_L      0x40B3   /* d 轴电流环输出下限低字节 */
#define FOC_QMAX_H      0x40B4   /* q 轴电流环输出上限高字节 */
#define FOC_QMAX_L      0x40B5   /* q 轴电流环输出上限低字节 */
#define FOC_QMIN_H      0x40B6   /* q 轴电流环输出下限高字节 */
#define FOC_QMIN_L      0x40B7   /* q 轴电流环输出下限低字节 */
#define FOC_IDREF_H     0x4090   /* d 轴（励磁）电流给定高字节，一般写 0 */
#define FOC_IDREF_L     0x4091   /* d 轴电流给定低字节 */
#define FOC_IQREF_H     0x4092   /* q 轴（转矩）电流给定高字节 —— 速度环最终输出到这里 */
#define FOC_IQREF_L     0x4093   /* q 轴电流给定低字节 */
#define FOC_DQKP_H      0x4094   /* 硬件电流环比例系数 Kp 高字节 */
#define FOC_DQKP_L      0x4095   /* 硬件电流环 Kp 低字节 */
#define FOC_DQKI_H      0x4096   /* 硬件电流环积分系数 Ki 高字节 */
#define FOC_DQKI_L      0x4097   /* 硬件电流环 Ki 低字节 */
#define FOC_UDCFLT_H    0x4098   /* 母线电压滤波值高字节（只读观测） */
#define FOC_UDCFLT_L    0x4099   /* 母线电压滤波值低字节 */
#define FOC__THETA_H    0x40CC   /* 当前电角度高字节（软件写角度时的入口） */
#define FOC__THETA_L    0x40CD   /* 当前电角度低字节 */
#define FOC__EOME_H     0x40D4   /* 估算反电势/角度观测高字节 */
#define FOC__EOME_L     0x40D5   /* 估算反电势/角度观测低字节 */
#define FOC__IA_H       0x40CA   /* A 相电流观测值高字节（只读） */
#define FOC__IA_L       0x40CB   /* A 相电流观测值低字节 */

/* ============================================================================
 * TIM2 / IO 模拟配置寄存器
 *   TIM2 在本工程被配置为 QEP（正交编码器）计数器，
 *   硬件自动对 P0.7(QEPA)/P1.0(QEPB) 的 AB 相四倍频计数，
 *   Z 相（P2.0/INT1）到来时自动清零计数器。
 * ============================================================================ */
#define TIM2_CR0        0xA1     /* TIM2 控制 0：工作模式选择（QEP 模式） */
#define TIM2_CR1        0xA9     /* TIM2 控制 1：计数方向/使能等 */
#define TIM2_CNTR_H     0xAA     /* TIM2 计数值高字节（先读高字节会锁存低字节） */
#define TIM2_CNTR_L     0xAB     /* TIM2 计数值低字节 */
#define P3_AN           0x4052   /* P3 口模拟/数字功能选择（1=模拟，0=数字） */
#define P4_PU           0x4057   /* P4 口上拉电阻使能 */

/* ----------------------------------------------------------------------------
 * XSFR 读写辅助函数（static 内联小函数，避免函数调用开销）
 * 注意：全部 16 位寄存器必须"先高后低"，写低字节时硬件才锁存；
 *       读 16 位时则先读高字节（同时锁存低字节），再读低字节，保证数据一致。
 * ---------------------------------------------------------------------------- */
static void xsfr_w8(u16 a, u8 v) { XRAM8(a) = v; }                 /* 写 8 位寄存器 */
static u8  xsfr_r8(u16 a) { return XRAM8(a); }                     /* 读 8 位寄存器 */
static void xsfr_w16(u16 hi, u16 lo, u16 v) { XRAM8(hi) = (u8)(v >> 8); XRAM8(lo) = (u8)(v & 0xFF); }
static u16 xsfr_r16(u16 hi, u16 lo) { u16 v = XRAM8(hi); return (u16)((v << 8) | XRAM8(lo)); }

#endif
