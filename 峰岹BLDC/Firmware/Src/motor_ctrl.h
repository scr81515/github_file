/* ============================================================================
 * motor_ctrl.h —— 电机控制层的对外接口
 * ----------------------------------------------------------------------------
 * 这一层负责：初始化 FU6832 的 FOC 硬件、读编码器算角度、
 * 跑速度环/位置环 PI、把转矩指令写进 FOC_IQREF，并提供状态查询接口
 * 给 Modbus 层和 CAN 层调用。
 * 命名规律：Motor_GetXXX() 读状态，Motor_SetXXX() 下命令。
 * ============================================================================ */
#ifndef MOTOR_CTRL_H
#define MOTOR_CTRL_H
#include "fu6832_reg.h"

/* ---- 生命周期 ---- */
void  Motor_Init(void);                 /* 配置 TIM2(QEP)、DRV(PWM/死区)、FOC(ME 引擎) */
void  Motor_Tick1ms(void);              /* 1ms 节拍：更新角度/位置，内部 10ms 跑一次控制环 */

/* ---- 控制字与给定值 ---- */
u16   Motor_GetControlWord(void);
void  Motor_SetControlWord(u16 v);      /* 解析 CTRL_RUN / DIR_REV / POS_MODE 位 */
s16   Motor_GetSpeedSet(void);
void  Motor_SetSpeedSet(s16 rpm);       /* 转速给定，内部按 MAX_SPEED_RPM 钳位 */
s32   Motor_GetPosSet(void);
void  Motor_SetPosSetH(u16 v);          /* 分两次写 int32 位置给定的高/低字 */
void  Motor_SetPosSetL(u16 v);

/* ---- 实际状态（供 Modbus 读、CAN 上报） ---- */
s16   Motor_GetSpeedAct(void);          /* 实际转速 RPM */
s32   Motor_GetPosAct(void);            /* 实际位置，编码器累计计数 */
u16   Motor_GetBusVoltage01V(void);     /* 母线电压，单位 0.1 V */
u16   Motor_GetCurrent01A(void);        /* 相电流，单位 0.01 A */
u16   Motor_GetFault(void);             /* 故障字 */

/* ---- 动作 ---- */
void  Motor_FaultReset(void);           /* 清故障并复位 PI 积分项 */
void  Motor_Home(void);                 /* 把当前位置设为零点 */

/* ---- PI 参数在线整定（Modbus 0x0010~0x0013） ---- */
u16   Motor_GetKpSpeed(void); void Motor_SetKpSpeed(u16 v);
u16   Motor_GetKiSpeed(void); void Motor_SetKiSpeed(u16 v);
u16   Motor_GetKpPos(void);   void Motor_SetKpPos(u16 v);
u16   Motor_GetKiPos(void);   void Motor_SetKiPos(u16 v);

#endif
