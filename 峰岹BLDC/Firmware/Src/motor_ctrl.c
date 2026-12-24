/* ============================================================================
 * motor_ctrl.c —— FU6832 有感 FOC 电机控制核心
 * ----------------------------------------------------------------------------
 * 【控制方案概览】
 *   角度来源：光编 ABZ → TIM2 的 QEP 硬件计数 → 软件换算成电角度写 FOC__THETA，
 *             即"有感强拉角度模式"；霍尔仅用于合法性校验与故障检测。
 *   控制结构：位置模式时 位置环 PI → 目标转速；速度环 PI → 转矩电流 IQREF；
 *             IQREF 交给 ME 引擎的硬件电流环，最终由 SVPWM 输出三相 PWM。
 *            （电流环、Park/Clarke 变换、SVPWM 全由 FU6832 硬件完成，
 *              8051 只负责 10 ms 一次的外环运算，这是"硬件 FOC"的价值。）
 *
 * 【三路反馈信号】
 *   QEP 计数  → 角度、位置、速度（主力）
 *   HAL0/1/2  → 120° 霍尔状态，非法组合 000/111 视为故障
 *   FOC 观测寄存器 → 母线电压 UDCFLT、A 相电流 __IA（只读）
 *
 * 【时序】
 *   Motor_Tick1ms() 每 1 ms 被 Timer0 中断调用：
 *     每 1 ms  读 QEP、累计位置、把机械角换算成电角度写入 FOC__THETA；
 *     每 10 ms 计算实际转速 + 霍尔检查 + 跑 PI 环 + 写 IQREF + 更新角度增量。
 * ============================================================================ */
#include <REG51.H>
#include <math.h>
#include "config.h"
#include "fu6832_reg.h"
#include "modbus_rtu.h"   /* 需要 CTRL_RUN / CTRL_DIR_REV / CTRL_POS_MODE 位定义 */
#include "motor_ctrl.h"

/* ---- 模块内部状态 ----
 * bit 型变量必须放片内位寻址区（不能加 xdata），其余大数组/变量放 xdata。 */
static bit  g_run;          /* 运行标志 */
static bit  g_pos_mode;     /* 1=位置模式，0=速度模式 */
static bit  g_rev;          /* 反转标志 */
static u16  xdata g_ctrl;           /* 最近一次写入的控制字 */
static s16  xdata g_speed_set;      /* 转速给定 RPM */
static s32  xdata g_pos_set;        /* 位置给定（编码器计数） */
static s32  xdata g_pos_act;        /* 实际位置（累计计数） */
static s16  xdata g_speed_act;      /* 实际转速 RPM */
static u16  xdata g_fault;          /* 故障字 */
static u16  xdata g_kp_spd = SPEED_KP;  /* 速度环 PI，可在运行时由 Modbus 改写 */
static u16  xdata g_ki_spd = SPEED_KI;
static u16  xdata g_kp_pos = POS_KP;    /* 位置环 PI */
static u16  xdata g_ki_pos = POS_KI;
static s16  xdata g_prev_cnt;       /* 上次 QEP 计数值，用于求增量 */
static s32  xdata g_i_integral;     /* 速度环积分累加 */
static s32  xdata g_p_integral;     /* 位置环积分累加 */
static u8   xdata g_tick10ms;       /* 1ms→10ms 分频计数 */
static s16  xdata g_iqref;          /* 当前转矩电流给定，便于只读回看 */

/* ---- 传感器 / 指示灯引脚（与原理图一致） ----
 * 霍尔 120°：HAL0=P0.2, HAL1=P3.7, HAL2=P3.6
 * 光编 QEP：QEPA=P0.7, QEPB=P1.0, Z=P2.0(INT1)
 * 状态灯：P0.4 */
sbit HAL0 = P0^2;
sbit HAL1 = P3^7;
sbit HAL2 = P3^6;
sbit LED_STATUS = P0^4;

/* ----------------------------------------------------------------------------
 * read_qep：读 TIM2 的 QEP 计数值（16 位有符号）
 *   先读高字节会同时锁存低字节，保证两次读到的是同一时刻的计数值，
 *   避免计数器在两次读之间变化造成高低字节错配。
 * ---------------------------------------------------------------------------- */
static s16 read_qep(void)
{
    u16 h = xsfr_r8(TIM2_CNTR_H);      /* high byte first latches low byte */
    u16 l = xsfr_r8(TIM2_CNTR_L);
    return (s16)((h << 8) | l);
}

/* ----------------------------------------------------------------------------
 * write_iqref：写 q 轴（转矩）电流给定到 FOC_IQREF
 *   先按 MAX_IQREF 限幅再写硬件寄存器；这里是软件最后一道过流防线。
 *   IQREF 是外环与硬件电流环之间的接口：正值正转力矩，负值反转力矩。
 * ---------------------------------------------------------------------------- */
static void write_iqref(s16 v)
{
    if (v > MAX_IQREF) v = MAX_IQREF;
    if (v < -MAX_IQREF) v = -MAX_IQREF;
    g_iqref = v;
    xsfr_w16(FOC_IQREF_H, FOC_IQREF_L, (u16)v);
}

/* ----------------------------------------------------------------------------
 * write_theta：把机械角（Q15）换算成电角度并写入 FOC__THETA
 *   电角度 = 机械角 × 极对数；Q15 表示 0~32768 对应 0~360° 电角度。
 *   取低 15 位（& 0x7FFF）实现自然的 360° 回绕。
 *   这一步是"有感 FOC"的关键：硬件电流环依赖正确的电角度做 Park 变换。
 * ---------------------------------------------------------------------------- */
static void write_theta(u16 mechanical_q15)
{
    u32 elec = (u32)mechanical_q15 * MOTOR_POLE_PAIRS;
    xsfr_w16(FOC__THETA_H, FOC__THETA_L, (u16)(elec & 0x7FFF));
}

/* ----------------------------------------------------------------------------
 * write_rthestep：设置"每个 PWM 周期电角度增量"（强拉/顺逆风启动用）
 *   物理含义：转速 → 每秒转过的电角度 → 除以载波频率得到每周期增量。
 *   公式：rpm × 极对数 × 65536 / (60 × PWM_FREQ)，结果按 Q 格式放大。
 *   同时清零小数累加器 RTHEACC，让角度积分从干净状态开始。
 * ---------------------------------------------------------------------------- */
static void write_rthestep(s16 rpm)
{
    u32 step;
    if (rpm < 0) rpm = -rpm;            /* 方向由 DRV_CR 单独控制，增量只取幅值 */
    step = (u32)rpm * MOTOR_POLE_PAIRS * 65536UL / (60UL * PWM_FREQ_HZ);
    if (step > 32767UL) step = 32767UL;
    xsfr_w16(FOC_RTHESTEP_H, FOC_RTHESTEP_L, (u16)step); /* angle increment word */
    xsfr_w16(FOC_RTHEACC_H, FOC_RTHEACC_L, 0x0000);      /* fractional accumulator */
}

/* ----------------------------------------------------------------------------
 * Motor_Init：一次性配置全部硬件模块，然后让电机处于安全停机状态
 *   顺序：引脚复用 → TIM2(QEP) → DRV(PWM/死区) → FOC(ME 引擎) → 变量清零。
 *   DRV_CR=0xAD 时关闭 PWM 计数输出；运行时才写 0xAD/0xED 打开，
 *   停机写 0x2D，保证上电瞬间不会误导通 MOSFET。
 * ---------------------------------------------------------------------------- */
void Motor_Init(void)
{
    /* 软件 SPI / CAN 相关 IO 在 can_mcp2515.c 的 CAN_Init 里配置 */
    XRAM8(PH_SEL) |= 0x40;              /* UART1 使能（与 uart1.c 一致，重复置位无害） */

    /* TIM2 配置为 QEP 正交编码计数：P0.7/QEPA、P1.0/QEPB；Z 相经 INT1 清零计数器 */
    xsfr_w8(TIM2_CR0, 0x00);
    xsfr_w8(TIM2_CR1, 0x00);
    xsfr_w16(TIM2_CNTR_H, TIM2_CNTR_L, 0);

    /* 驱动模块：20 kHz 载波（ARR=2400）、500 ns 死区、FOC 模式、预驱使能 */
    xsfr_w16(DRV_ARR_H, DRV_ARR_L, DRV_ARR_VALUE);
    xsfr_w8(DRV_DTR, DEADTIME_CODE);
    xsfr_w8(DRV_CR, 0xAD);

    /* FOC/ME 引擎配置：
     * 母线采样(ADC2) + 有感强拉角度 + 单电阻采样 + SVPWM；
     * CSO 为电流采样零偏(0x4000 表示中点)；
     * DQKP/DQKI 是硬件电流环 PI 参数；D/Q MAX/MIN 为输出限幅。 */
    xsfr_w8(FOC_CR0, 0x02);
    xsfr_w8(FOC_CR1, 0x01);
    xsfr_w8(FOC_CR2, 0x00);
    xsfr_w16(FOC_CSO_H, FOC_CSO_L, 0x4000);
    xsfr_w16(FOC_IDREF_H, FOC_IDREF_L, 0x0000);   /* 表贴式 PMSM 通常 Id=0 */
    xsfr_w16(FOC_IQREF_H, FOC_IQREF_L, 0x0000);   /* 转矩给定从 0 起步 */
    xsfr_w16(FOC_DQKP_H, FOC_DQKP_L, 0x2000);
    xsfr_w16(FOC_DQKI_H, FOC_DQKI_L, 0x0100);
    xsfr_w16(FOC_DMAX_H, FOC_DMAX_L, 0x7FFF);
    xsfr_w16(FOC_DMIN_H, FOC_DMIN_L, 0x8001);
    xsfr_w16(FOC_QMAX_H, FOC_QMAX_L, 0x7FFF);
    xsfr_w16(FOC_QMIN_H, FOC_QMIN_L, 0x8001);
    xsfr_w16(FOC_RTHEACC_H, FOC_RTHEACC_L, 0x0000);
    xsfr_w8(FOC_RTHECNT, 0x00);
    xsfr_w8(FOC_THECOR, 0x00);         /* 角度补偿，需按实际电机安装相位整定 */
    xsfr_w8(FOC_TRGDLY, 0x00);

    /* 软件状态复位到安全值 */
    g_run = 0;
    g_pos_mode = 0;
    g_rev = 0;
    g_ctrl = 0;
    g_speed_set = 0;
    g_pos_set = 0;
    g_pos_act = 0;
    g_speed_act = 0;
    g_fault = 0;
    g_prev_cnt = read_qep();            /* 记下初始计数，避免第一次算出巨大 delta */
    write_iqref(0);                     /* 转矩给定归零 */
}

/* ----------------------------------------------------------------------------
 * Motor_Tick1ms：1 ms 控制节拍（由 Timer0 中断调用）
 *   【1 ms 部分】
 *     读 QEP → 与上次值求差（s16 自然处理计数回绕）→ 累加到绝对位置；
 *     把 QEP 计数换算成 Q15 机械角：cnt/ENC_PPR × 32768 → 写电角度。
 *   【10 ms 部分】
 *     实际转速 = 10 ms 内计数差 × 6000 / ENC_PPR（RPM）；
 *     霍尔合法性检查：120° 霍尔不允许出现 000 或 111；
 *     若运行且无故障：
 *       位置模式 → 位置环 PI 得到目标转速（限幅）；
 *       速度模式 → 目标转速就是给定值；
 *       再跑速度环 PI → 得到 IQREF 写入硬件；
 *       按方向写 DRV_CR，更新角度增量 RTHESTEP，翻转状态灯。
 *     否则：转矩归零、关闭 PWM 计数（保留 FOC 配置）、灯常亮（灭灯表示运行闪烁）。
 * ---------------------------------------------------------------------------- */
void Motor_Tick1ms(void)
{
    s16 cnt, delta;
    u16 mech_q15;
    s16 target_rpm;

    cnt = read_qep();
    delta = (s16)(cnt - g_prev_cnt);
    g_prev_cnt = cnt;
    g_pos_act += delta;

    /* 机械角 → Q15；再在 write_theta 里乘极对数得到电角度 */
    mech_q15 = (u16)(((u32)(cnt & 0x7FFF) * 32768UL) / ENC_PPR);
    write_theta(mech_q15);

    if (++g_tick10ms >= 10) {
        g_tick10ms = 0;
        g_speed_act = (s16)(((s32)delta * 6000L) / ENC_PPR);  /* RPM，10 ms 窗口 */

        /* 霍尔合法性检查：120° 安装的霍尔必须落在 001~110 六种状态内 */
        {
            u8 h = (HAL0 ? 1 : 0) | (HAL1 ? 2 : 0) | (HAL2 ? 4 : 0);
            if (h == 0 || h == 7) g_fault |= 0x0002;          /* bit1 = 霍尔非法 */
        }

        if (g_run && !g_fault) {
            if (g_pos_mode) {
                /* 位置环：误差积分 + 比例项，输出限幅成"目标转速" */
                s32 err = g_pos_set - g_pos_act;
                g_p_integral += err;
                target_rpm = (s16)((err * g_kp_pos + g_p_integral * g_ki_pos) / 256L);
                if (target_rpm > MAX_SPEED_RPM) target_rpm = MAX_SPEED_RPM;
                if (target_rpm < -MAX_SPEED_RPM) target_rpm = -MAX_SPEED_RPM;
            } else {
                target_rpm = g_speed_set;
            }
            {
                /* 速度环：输出就是转矩电流给定 IQREF */
                s16 err = target_rpm - g_speed_act;
                g_i_integral += err;
                {
                    s32 iq = ((s32)err * g_kp_spd + g_i_integral * g_ki_spd) / 16L;
                    write_iqref((s16)iq);
                }
            }
            if (g_rev) xsfr_w8(DRV_CR, 0xED); else xsfr_w8(DRV_CR, 0xAD);  /* 方向位 */
            write_rthestep(target_rpm);
            LED_STATUS = !LED_STATUS;   /* 运行时每 10 ms 翻转，指示灯闪烁 */
        } else {
            write_iqref(0);
            xsfr_w8(DRV_CR, 0x2D);      /* 关 PWM 计数，但保留 FOC 配置，便于快速重启 */
            LED_STATUS = 1;
        }
    }
}

/* ============================================================================
 * 以下为一组简单的 getter/setter：给 Modbus 与 CAN 层提供访问接口
 * ============================================================================ */
u16 Motor_GetControlWord(void) { return g_ctrl; }
void Motor_SetControlWord(u16 v)
{
    g_ctrl = v;
    g_run = (bit)(v & CTRL_RUN);
    g_rev = (bit)(v & CTRL_DIR_REV);
    g_pos_mode = (bit)(v & CTRL_POS_MODE);
}
s16 Motor_GetSpeedSet(void) { return g_speed_set; }
void Motor_SetSpeedSet(s16 rpm)
{
    if (rpm > MAX_SPEED_RPM) rpm = MAX_SPEED_RPM;   /* 转速钳位 */
    if (rpm < -MAX_SPEED_RPM) rpm = -MAX_SPEED_RPM;
    g_speed_set = rpm;
}
s32 Motor_GetPosSet(void) { return g_pos_set; }
/* int32 位置给定分两个 16 位寄存器写：先写高字或低字都不会影响另一半 */
void Motor_SetPosSetH(u16 v) { g_pos_set = (s32)(((s32)v << 16) | (u16)g_pos_set); }
void Motor_SetPosSetL(u16 v) { g_pos_set = (s32)((g_pos_set & 0xFFFF0000L) | v); }
s16 Motor_GetSpeedAct(void) { return g_speed_act; }
s32 Motor_GetPosAct(void) { return g_pos_act; }

/* 母线电压：FOC_UDCFLT 是 Q15 滤波值，按 330/32768 换算成 0.1 V 单位 */
u16 Motor_GetBusVoltage01V(void)
{
    u16 raw = xsfr_r16(FOC_UDCFLT_H, FOC_UDCFLT_L);
    return (u16)(((u32)raw * 330UL) / 32768UL);
}
/* A 相电流：取绝对值后按 1500/32768 换算成 0.01 A 单位 */
u16 Motor_GetCurrent01A(void)
{
    s16 raw = (s16)xsfr_r16(FOC__IA_H, FOC__IA_L);
    u32 a = raw < 0 ? (u32)(-raw) : (u32)raw;
    return (u16)((a * 1500UL) / 32768UL);
}
u16 Motor_GetFault(void) { return g_fault; }
void Motor_FaultReset(void) { g_fault = 0; g_i_integral = 0; g_p_integral = 0; }
void Motor_Home(void) { g_pos_act = 0; }   /* 把当前位置设为零点 */

/* PI 参数在线整定接口（Modbus 0x0010~0x0013 写这里） */
u16 Motor_GetKpSpeed(void){return g_kp_spd;} void Motor_SetKpSpeed(u16 v){g_kp_spd=v;}
u16 Motor_GetKiSpeed(void){return g_ki_spd;} void Motor_SetKiSpeed(u16 v){g_ki_spd=v;}
u16 Motor_GetKpPos(void){return g_kp_pos;}   void Motor_SetKpPos(u16 v){g_kp_pos=v;}
u16 Motor_GetKiPos(void){return g_ki_pos;}   void Motor_SetKiPos(u16 v){g_ki_pos=v;}
