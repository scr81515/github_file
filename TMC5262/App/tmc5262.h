/**
  ******************************************************************************
  * @file    tmc5262.h
  * @brief   TMC5262 两相步进驱动 API（SPI、闭环、编码器）。
  ******************************************************************************
  */
#ifndef __TMC5262_H
#define __TMC5262_H

#include <stdint.h>

typedef struct
{
    /* --- 微步 / chopper --- */
    uint8_t  mres;            /* 微步分辨率（TMC_MRES_*）     */
    uint8_t  intpol;          /* 是否插值到 256 微步          */
    uint8_t  toff;            /* chopper 关断时间 3..15，0=关 */
    uint8_t  hstrt;           /* 迟滞起始                    */
    uint8_t  hend;            /* 迟滞结束                    */
    uint8_t  tbl;             /* 消隐时间                    */

    /* --- 电流环（FOC 内环 / 转矩环） --- */
    uint8_t  ihold;           /* 静止保持电流 0..31          */
    uint8_t  irun;            /* 运行电流 0..31              */
    uint8_t  iholddelay;      /* 进入保持前的延时 0..15      */
    uint8_t  global_scaler;   /* 全局电流比例 0..255         */
    uint16_t tpowerdown;      /* 静止检测时间                */

    /* --- 共振抑制 / 调制（StealthChop PWM） --- */
    uint8_t  en_pwm_mode;     /* 1 = StealthChop 电压 PWM 模式 */
    uint32_t tpwmthrs;        /* StealthChop <-> SpreadCycle 阈值 */
    uint8_t  pwm_autoscale;   /* 1 = 使能电流调节器          */
    uint8_t  pwm_autograd;    /* 1 = 自动速度缩放            */
    uint8_t  pwm_grad;        /* PWM 梯度（速度缩放）        */
    uint8_t  pwm_ofs;         /* PWM 偏移（幅值）            */
    uint8_t  pwm_freq;        /* PWM 频率选择                */
    uint8_t  pwm_reg;         /* 调节器环路增益              */
    uint8_t  pwm_lim;         /* PWM 切换限制                */
    uint8_t  freewheel;       /* 续流模式                    */

    /* --- 编码器（A/B）闭环 --- */
    uint32_t enc_const;       /* 编码器每圈步数              */

    /* --- 运动 --- */
    uint8_t  shaft;           /* 反向                        */
    uint8_t  use_ramp;        /* 使用内部运动控制器          */
    uint32_t vmax;            /* 斜坡速度                    */
    uint32_t amax;            /* 斜坡加速度                  */
    uint32_t dmax;            /* 斜坡减速度                  */
} TMC5262_Config_t;

void     TMC5262_GetDefaultConfig(TMC5262_Config_t *cfg);
int      TMC5262_Init(const TMC5262_Config_t *cfg);   /* NULL -> 默认配置 */

/* 底层 SPI 寄存器读写 */
void     TMC5262_WriteReg(uint8_t addr, uint32_t val);
uint32_t TMC5262_ReadReg(uint8_t addr);

/* 运行时配置辅助 */
void     TMC5262_SetRunCurrent(uint8_t irun);         /* 电流环命令 */
void     TMC5262_SetHoldCurrent(uint8_t ihold);
void     TMC5262_SetGlobalScaler(uint8_t scaler);
void     TMC5262_SetMicrostep(uint8_t mres);
void     TMC5262_Enable(uint8_t en);                  /* 使能/关闭输出 */

/* 运动控制器（内部斜坡） */
void     TMC5262_SetTarget(int32_t pos);
void     TMC5262_SetVelocity(int32_t vel);            /* 有符号，配合 RAMPMODE */
int32_t  TMC5262_GetActual(void);

/* 编码器 + 状态 */
int32_t  TMC5262_GetEncoderPos(void);
void     TMC5262_GetCoilCurrents(int32_t *ia, int32_t *ib);
uint32_t TMC5262_GetDrvStatus(void);
void     TMC5262_ClearStatus(void);

#endif /* __TMC5262_H */
