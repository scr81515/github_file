/**
  ******************************************************************************
  * @file    control.h
  * @brief   TMC5262 闭环控制：位置环/速度环外环 + FOC(dq) 电流内环。
  *
  * 位置命令有两个来源：
  *   1. 外部 Step/Dir 脉冲（默认）——TIM3 步进计数器 + DIR 引脚累加为位置给定；
  *   2. 软件梯形速度规划——由 CONTROL_MoveRelative()/CONTROL_MoveAbsolute()
  *      启动，速度由 CONTROL_SetSpeed() 设定。
  ******************************************************************************
  */
#ifndef __CONTROL_H
#define __CONTROL_H

#include <stdint.h>

/* 通用 PI 控制器 */
typedef struct
{
    float kp;        /* 比例增益 */
    float ki;        /* 积分增益 */
    float integral;  /* 积分累加值 */
    float out_min;   /* 输出下限 */
    float out_max;   /* 输出上限 */
    float out;       /* 上次输出 */
} PI_t;

void  PI_Init(PI_t *pi, float kp, float ki, float min, float max);
float PI_Update(PI_t *pi, float err, float dt);

typedef struct
{
    int32_t pole_pairs;         /* 电机极对数（1.8° 电机 = 50）      */
    int32_t encoder_cpr;        /* 编码器每圈计数（10000）           */
    int32_t microsteps_per_rev; /* 每圈微步数（200 × 细分，64 细分 = 12800） */

    float   pos_kp, pos_ki;  /* 位置环增益 */
    float   vel_kp, vel_ki;  /* 速度环增益 */
    float   id_kp, id_ki;    /* FOC d 轴电流环增益 */
    float   iq_kp, iq_ki;    /* FOC q 轴（转矩）电流环增益 */

    float   max_vel;         /* 速度上限（计数/秒）     */
    float   max_accel;       /* 移动加速度（计数/秒^2） */
    float   max_iq;          /* 转矩上限（IRUN 0..31）  */
    float   cur_scale;       /* DRV_STATUS 计数 -> 安培 */
    float   dt;              /* 控制周期（秒）          */
} CONTROL_Config_t;

void CONTROL_GetDefaultConfig(CONTROL_Config_t *cfg);
void CONTROL_Init(const CONTROL_Config_t *cfg);

/* 执行一次控制循环：读取编码器与位置命令，闭环位置/速度/FOC 电流，
 * 并下发 TMC5262 电流命令。需按固定周期调用。 */
void CONTROL_Run(void);

/* --- 可设置的运动参数 ------------------------------------------------------ */

/* 设置移动速度（脉冲/秒，即微步/秒）。供下一次 MoveRelative/MoveAbsolute 使用。 */
void     CONTROL_SetSpeed(int32_t speed_pulses_per_sec);
int32_t  CONTROL_GetSpeed(void);

/* 以设定速度，相对当前位置做一次梯形移动 pulses 个脉冲（微步，符号决定方向）。 */
void     CONTROL_MoveRelative(int32_t pulses);

/* 以设定速度，梯形移动到绝对位置（单位：脉冲/微步）。 */
void     CONTROL_MoveAbsolute(int32_t target_pulses);

/* 停止当前运动（保持位置）。 */
void     CONTROL_Stop(void);
uint8_t  CONTROL_IsMoving(void);

/* 当前位置命令（计数）：运动中为规划器输出，否则为累计的 Step/Dir 命令。 */
int32_t  CONTROL_GetCommandPos(void);

#endif /* __CONTROL_H */
