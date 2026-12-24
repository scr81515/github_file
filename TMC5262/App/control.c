/**
  ******************************************************************************
  * @file    control.c
  * @brief   闭环控制器实现（位置环 / 速度环 / FOC dq 电流环）。
  *
  * 级联控制结构（最内环在最下）：
  *
  *   Step/Dir 输入 或 移动规划器 ---> 位置给定
  *         |                              |
  *         v                              v
  *     编码器(TIM2)                  [位置环 PI]  -> 速度给定
  *                                            |
  *                                            v
  *                                     [速度环 PI]  -> 转矩给定 Iq_ref
  *                                            |
  *                                            v
  *   线圈电流(DRV_STATUS)         [FOC dq 电流环 PI] -> 电流幅值命令
  *                                            |
  *                                            v
  *                          TMC5262_SetRunCurrent()（芯片内部 chopper 电流环）
  *
  * 说明：
  *  - TMC5262 的 chopper/PWM 调节器是最终一级“电流环”；软件 FOC 则利用编码器
  *    得到的转子电角度和实测线圈电流，在 dq 坐标系里闭环转矩（Iq）环。
  *  - 对于两相步进电机，Park 变换退化为经典的两相 alpha/beta -> dq 投影
  *    （A 相为 alpha，B 相为 beta）。
  ******************************************************************************
  */
#include "control.h"
#include "tmc5262.h"
#include "bsp.h"
#include <math.h>

#ifndef M_PI
#define M_PI 3.14159265358979323846f
#endif

static CONTROL_Config_t g_cfg;        /* 控制器配置（增益/限幅/周期） */

static PI_t g_pi_pos;                 /* 位置环 PI */
static PI_t g_pi_vel;                 /* 速度环 PI */
static PI_t g_pi_id;                  /* FOC d 轴电流环 PI */
static PI_t g_pi_iq;                  /* FOC q 轴（转矩）电流环 PI */

static float   g_pos_cmd    = 0.0f;   /* 当前位置命令（计数） */
static float   g_enc_prev   = 0.0f;   /* 上一次编码器位置     */
static float   g_vel_est    = 0.0f;   /* 速度估计值           */

static int32_t g_move_speed = 20000;  /* 用户设定的移动速度（脉冲/秒，即微步/秒） */
static float   g_step_to_enc = 0.0f;  /* 微步 -> 编码器计数 换算系数 */

/* 梯形速度规划状态。 */
typedef struct
{
    float   target;   /* 目标位置（计数）      */
    float   vmax;     /* 最大速度（计数/秒）   */
    float   accel;    /* 加速度（计数/秒^2）   */
    float   pos;      /* 当前规划位置          */
    float   vel;      /* 当前规划速度（有符号） */
    uint8_t active;   /* 1 = 正在运动          */
} MotionProfile_t;

static MotionProfile_t g_prof;

/* ------------------------------- PI --------------------------------------- */
/* 初始化 PI 控制器：设置比例/积分增益和输出限幅。 */
void PI_Init(PI_t *pi, float kp, float ki, float min, float max)
{
    pi->kp = kp;
    pi->ki = ki;
    pi->integral = 0.0f;
    pi->out_min = min;
    pi->out_max = max;
    pi->out = 0.0f;
}

/* 执行一次 PI 运算，返回输出值（带积分抗饱和）。 */
float PI_Update(PI_t *pi, float err, float dt)
{
    float p_term = pi->kp * err;           /* 比例项 */
    pi->integral += pi->ki * err * dt;     /* 积分项 */

    /* 积分限幅（抗饱和）。 */
    if (pi->integral >  pi->out_max) pi->integral = pi->out_max;
    if (pi->integral <  pi->out_min) pi->integral = pi->out_min;

    pi->out = p_term + pi->integral;
    if (pi->out > pi->out_max) pi->out = pi->out_max;
    if (pi->out < pi->out_min) pi->out = pi->out_min;

    return pi->out;
}

/* ------------------------- 梯形速度规划 ------------------------------------ */
/* 启动一次梯形规划：从 start 运动到 target，最高速度 vmax，加速度 accel。 */
static void MotionProfile_Start(MotionProfile_t *p, float start, float target,
                                float vmax, float accel)
{
    p->pos    = start;
    p->target = target;
    p->vmax   = vmax;
    p->accel  = accel;
    p->vel    = 0.0f;
    p->active = 1;
}

/* 前进一个控制周期 dt 秒（加速 -> 匀速 -> 减速的梯形轮廓）。 */
static void MotionProfile_Step(MotionProfile_t *p, float dt)
{
    float remain, dir, dv, decel_dist, v_abs;

    if (!p->active) { return; }

    remain = p->target - p->pos;
    /* 已到达目标且速度接近 0：锁定到目标并停止。 */
    if ((fabsf(remain) < 1.0f) && (fabsf(p->vel) < 1.0f))
    {
        p->pos    = p->target;
        p->vel    = 0.0f;
        p->active = 0;
        return;
    }

    dir    = (remain >= 0.0f) ? 1.0f : -1.0f;    /* 运动方向 */
    v_abs  = fabsf(p->vel);
    decel_dist = (v_abs * v_abs) / (2.0f * p->accel);  /* 当前速度刹停所需距离 */

    if (fabsf(remain) <= decel_dist)
    {
        /* 进入减速段，保证正好停在目标点。 */
        dv = p->accel * dt;
        v_abs -= dv;
        if (v_abs < 0.0f) { v_abs = 0.0f; }
        p->vel = dir * v_abs;
    }
    else if (v_abs < p->vmax)
    {
        /* 加速段：向最高速度逼近。 */
        dv = p->accel * dt;
        v_abs += dv;
        if (v_abs > p->vmax) { v_abs = p->vmax; }
        p->vel = dir * v_abs;
    }
    else
    {
        p->vel = dir * p->vmax;   /* 匀速段 */
    }

    p->pos += p->vel * dt;   /* 积分出位置 */
}

/* ----------------------------- 默认参数 ------------------------------------ */
void CONTROL_GetDefaultConfig(CONTROL_Config_t *cfg)
{
    cfg->pole_pairs         = 50;      /* 1.8° 电机：200 整步 / 4 */
    cfg->encoder_cpr        = 10000;   /* 编码器每圈 10000 计数    */
    cfg->microsteps_per_rev = 12800;   /* 1.8° 电机：200 整步 × 64 细分 */

    cfg->pos_kp = 8.0f;          /* 位置环比例增益 */
    cfg->pos_ki = 0.5f;          /* 位置环积分增益 */
    cfg->vel_kp = 0.05f;         /* 速度环比例增益 */
    cfg->vel_ki = 0.002f;        /* 速度环积分增益 */
    cfg->id_kp  = 0.3f;          /* d 轴电流环比例增益 */
    cfg->id_ki  = 0.02f;         /* d 轴电流环积分增益 */
    cfg->iq_kp  = 0.3f;          /* q 轴电流环比例增益 */
    cfg->iq_ki  = 0.02f;         /* q 轴电流环积分增益 */

    cfg->max_vel   = 50000.0f;   /* 速度上限（计数/秒）   */
    cfg->max_accel = 200000.0f;  /* 移动加速度（计数/秒^2） */
    cfg->max_iq    = 24.0f;      /* 转矩上限（IRUN 0..31） */
    cfg->cur_scale = 0.05f;      /* DRV_STATUS 计数 -> 安培 */
    cfg->dt        = 0.001f;     /* 控制周期 1 kHz          */
}

void CONTROL_Init(const CONTROL_Config_t *cfg)
{
    int32_t enc_pos;

    /* 载入配置，未提供则用默认值。 */
    if (cfg != 0) { g_cfg = *cfg; }
    else          { CONTROL_GetDefaultConfig(&g_cfg); }

    /* 初始化各级 PI（含输出限幅）。 */
    PI_Init(&g_pi_pos, g_cfg.pos_kp, g_cfg.pos_ki, -g_cfg.max_vel, g_cfg.max_vel);
    PI_Init(&g_pi_vel, g_cfg.vel_kp, g_cfg.vel_ki, -g_cfg.max_iq,  g_cfg.max_iq);
    PI_Init(&g_pi_id,  g_cfg.id_kp,  g_cfg.id_ki,  -31.0f, 31.0f);
    PI_Init(&g_pi_iq,  g_cfg.iq_kp,  g_cfg.iq_ki,  -31.0f, 31.0f);

    /* 以上电时的编码器位置作为初始命令/反馈，避免上电瞬间突变。 */
    enc_pos = BSP_Encoder_GetPosition();
    g_enc_prev = (float)enc_pos;
    g_pos_cmd  = (float)enc_pos;

    /* 微步 -> 编码器计数 换算系数（两者每圈单位不同）。 */
    g_step_to_enc = (float)g_cfg.encoder_cpr / (float)g_cfg.microsteps_per_rev;

    g_move_speed = 20000;
    g_prof.active = 0;
}

/* --------------------------- 运动接口 -------------------------------------- */
/* 设置移动速度（脉冲/秒，即微步/秒，取绝对值）。 */
void CONTROL_SetSpeed(int32_t speed_pulses_per_sec)
{
    if (speed_pulses_per_sec < 0) { speed_pulses_per_sec = -speed_pulses_per_sec; }
    g_move_speed = speed_pulses_per_sec;
}

/* 读取当前设定的移动速度。 */
int32_t CONTROL_GetSpeed(void)
{
    return g_move_speed;
}

/* 相对当前位置移动 pulses 个脉冲（微步，符号决定方向）。 */
void CONTROL_MoveRelative(int32_t pulses)
{
    float start = (float)BSP_Encoder_GetPosition();
    float vmax  = (float)g_move_speed * g_step_to_enc;
    MotionProfile_Start(&g_prof, start, start + (float)pulses * g_step_to_enc,
                        vmax, g_cfg.max_accel);
    g_pos_cmd = start;
}

/* 移动到绝对位置（单位：脉冲/微步）。 */
void CONTROL_MoveAbsolute(int32_t target_pulses)
{
    float start = (float)BSP_Encoder_GetPosition();
    float vmax  = (float)g_move_speed * g_step_to_enc;
    MotionProfile_Start(&g_prof, start, (float)target_pulses * g_step_to_enc,
                        vmax, g_cfg.max_accel);
    g_pos_cmd = start;
}

/* 停止当前运动（保持当前位置）。 */
void CONTROL_Stop(void)
{
    g_prof.active = 0;
    g_prof.vel    = 0.0f;
}

/* 是否正在运动中。 */
uint8_t CONTROL_IsMoving(void)
{
    return g_prof.active;
}

/* 当前位置命令（运动中为规划器输出，否则为累计的 Step/Dir 命令）。 */
int32_t CONTROL_GetCommandPos(void)
{
    return (int32_t)g_pos_cmd;
}

/* ------------------------------ 主循环 ------------------------------------- */
/* 执行一次闭环控制。 */
void CONTROL_Run(void)
{
    float enc, pos_err, vel_ref, vel_err, iq_ref, vel_ff, vlim;
    float theta, s, c, ia, ib, id, iq, vd, vq, va, vb, i_amp;
    float elec_period, enc_mod;
    int32_t ia_raw, ib_raw, enc_pos;
    uint32_t step_raw;
    uint8_t irun;

    /* --- 1) 反馈 + 位置命令 --------------------------------------------- */
    enc_pos = BSP_Encoder_GetPosition();
    enc = (float)enc_pos;

    if (g_prof.active)
    {
        /* 运动规划器输出位置命令，并给出速度前馈。 */
        MotionProfile_Step(&g_prof, g_cfg.dt);
        g_pos_cmd = g_prof.pos;
        vel_ff    = g_prof.vel;
    }
    else
    {
        /* 外部 Step/Dir 脉冲（微步）按换算系数累计为位置命令（编码器计数）。 */
        step_raw = BSP_Step_GetRaw();
        BSP_Step_Reset();
        if (BSP_Dir_Get()) { g_pos_cmd += (float)step_raw * g_step_to_enc; }
        else               { g_pos_cmd -= (float)step_raw * g_step_to_enc; }
        vel_ff = 0.0f;
    }

    /* --- 2) 位置环 -> 速度给定 ------------------------------------------ */
    pos_err = g_pos_cmd - enc;
    vel_ref = PI_Update(&g_pi_pos, pos_err, g_cfg.dt) + vel_ff;

    /* 运动时按用户设定速度（换算为编码器计数/秒）限幅，否则按 max_vel 限幅。 */
    vlim = (g_prof.active != 0) ? ((float)g_move_speed * g_step_to_enc) : g_cfg.max_vel;
    if (vel_ref >  vlim) { vel_ref = vlim; }
    if (vel_ref < -vlim) { vel_ref = -vlim; }

    /* --- 3) 速度环 -> 转矩给定（Iq_ref） -------------------------------- */
    g_vel_est = (enc - g_enc_prev) / g_cfg.dt;   /* 用编码器差分估计速度 */
    g_enc_prev = enc;

    vel_err = vel_ref - g_vel_est;
    iq_ref  = PI_Update(&g_pi_vel, vel_err, g_cfg.dt);

    /* --- 4) FOC dq 电流环 ----------------------------------------------- */
    /* 由编码器位置换算转子电角度。多圈运行时先按电周期取模，避免累计
     * 多圈后浮点角度过大导致 sinf/cosf 精度下降。 */
    elec_period = (float)g_cfg.encoder_cpr / (float)g_cfg.pole_pairs;
    enc_mod     = fmodf(enc, elec_period);
    theta       = (enc_mod / elec_period) * 2.0f * (float)M_PI;
    s = sinf(theta);
    c = cosf(theta);

    /* 从驱动芯片读取线圈电流。 */
    TMC5262_GetCoilCurrents(&ia_raw, &ib_raw);
    ia = (float)ia_raw * g_cfg.cur_scale;
    ib = (float)ib_raw * g_cfg.cur_scale;

    /* Park 变换（A 相 = alpha，B 相 = beta）。 */
    id =  ia * c + ib * s;
    iq = -ia * s + ib * c;

    /* d 轴电流环（目标 Id=0）与 q 轴转矩环（目标 Iq=iq_ref）。 */
    vd = PI_Update(&g_pi_id, 0.0f - id, g_cfg.dt);
    vq = PI_Update(&g_pi_iq, iq_ref - iq, g_cfg.dt);

    /* 逆 Park 变换 -> 期望的两相电流幅值。 */
    va = vd * c - vq * s;
    vb = vd * s + vq * c;
    i_amp = sqrtf(va * va + vb * vb);

    /* --- 5) 下发电流命令给驱动芯片 -------------------------------------- */
    if (i_amp > g_cfg.max_iq) i_amp = g_cfg.max_iq;
    if (i_amp < 0.0f)         i_amp = 0.0f;
    irun = (uint8_t)(i_amp + 0.5f);

    TMC5262_SetRunCurrent(irun);
}
