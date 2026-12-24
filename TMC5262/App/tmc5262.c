/**
  ******************************************************************************
  * @file    tmc5262.c
  * @brief   TMC5262 驱动实现。
  *
  * SPI 采用 40 位数据报（8 位地址/RW + 32 位数据），模式 3，MSB 在前，
  * 软件片选在 PA4。
  ******************************************************************************
  */
#include "tmc5262.h"
#include "tmc5262_regs.h"
#include "bsp.h"

/* ------------------------ 底层 SPI 数据报 ---------------------------------- */
/* 写寄存器：第 1 字节 = 地址 | bit7(写)，后 4 字节 = 32 位数据（MSB 在前）。 */
void TMC5262_WriteReg(uint8_t addr, uint32_t val)
{
    uint8_t tx[5];
    tx[0] = (uint8_t)(0x80U | (addr & 0x7FU));
    tx[1] = (uint8_t)(val >> 24);
    tx[2] = (uint8_t)(val >> 16);
    tx[3] = (uint8_t)(val >> 8);
    tx[4] = (uint8_t)(val);

    BSP_SPI_CS_Low();
    BSP_SPI_Transfer(tx, 0, 5);
    BSP_SPI_CS_High();
}

/* 读寄存器：第 1 字节 = 地址（bit7=0），后 4 字节在同一事务中返回数据。 */
uint32_t TMC5262_ReadReg(uint8_t addr)
{
    uint8_t tx[5], rx[5];
    tx[0] = (uint8_t)(addr & 0x7FU);
    tx[1] = tx[2] = tx[3] = tx[4] = 0U;

    BSP_SPI_CS_Low();
    BSP_SPI_Transfer(tx, rx, 5);
    BSP_SPI_CS_High();

    return ((uint32_t)rx[1] << 24) | ((uint32_t)rx[2] << 16) |
           ((uint32_t)rx[3] << 8)  |  (uint32_t)rx[4];
}

/* ------------------------------ 默认配置 ----------------------------------- */
void TMC5262_GetDefaultConfig(TMC5262_Config_t *cfg)
{
    cfg->mres          = TMC_MRES_64;      /* 64 微步（1.8° 电机：200×64=12800 步/圈） */
    cfg->intpol        = 0;                /* 关闭插值，保持精确 64 微步 */
    cfg->toff          = 4;                /* chopper 开启，关断时间 4 个时钟 */
    cfg->hstrt         = 5;
    cfg->hend          = 0;
    cfg->tbl           = 2;

    cfg->ihold         = 8;                /* 保持电流约 25% */
    cfg->irun          = 16;               /* 运行电流约 50% */
    cfg->iholddelay    = 6;
    cfg->global_scaler = 128;              /* 满量程电流的 50% */
    cfg->tpowerdown    = 10;

    cfg->en_pwm_mode   = 1;                /* StealthChop（无共振） */
    cfg->tpwmthrs      = 0;                /* 始终使用 StealthChop */
    cfg->pwm_autoscale = 1;                /* 开启电流调节器 */
    cfg->pwm_autograd  = 1;
    cfg->pwm_grad      = 14;
    cfg->pwm_ofs       = 30;
    cfg->pwm_freq      = 1;
    cfg->pwm_reg       = 8;
    cfg->pwm_lim       = 12;
    cfg->freewheel     = 0;

    cfg->enc_const     = 10000;            /* 编码器每圈 10000 计数 */
    cfg->shaft         = 0;
    cfg->use_ramp      = 0;                /* 默认使用外部 Step/Dir */
    cfg->vmax          = 200000;
    cfg->amax          = 100000;
    cfg->dmax          = 100000;
}

/* ------------------------------ 初始化 ------------------------------------- */
int TMC5262_Init(const TMC5262_Config_t *cfg)
{
    TMC5262_Config_t def;
    uint32_t gconf, chop, ihi, pwm, encmode, rampmode;

    if (cfg == 0)
    {
        TMC5262_GetDefaultConfig(&def);
        cfg = &def;
    }

    /* 1) 通用配置：使能 StealthChop PWM 模式 + 方向。 */
    gconf = 0;
    if (cfg->en_pwm_mode) { gconf |= TMC_GCONF_EN_PWM_MODE; }
    if (cfg->shaft)       { gconf |= TMC_GCONF_SHAFT; }
    TMC5262_WriteReg(TMC_REG_GCONF, gconf);

    /* 2) chopper + 微步配置。 */
    chop  = ((uint32_t)(cfg->toff  & TMC_TOFF_MASK)  << TMC_TOFF_SHIFT);
    chop |= ((uint32_t)(cfg->hstrt & 0x07U)          << TMC_HSTRT_SHIFT);
    chop |= ((uint32_t)(cfg->hend  & 0x0FU)          << TMC_HEND_SHIFT);
    chop |= ((uint32_t)(cfg->tbl   & 0x03U)          << TMC_TBL_SHIFT);
    chop |= ((uint32_t)(cfg->mres  & 0x0FU)          << TMC_MRES_SHIFT);
    if (cfg->intpol) { chop |= TMC_INTPOL; }
    TMC5262_WriteReg(TMC_REG_CHOPCONF, chop);

    /* 3) 电流环（转矩）设置。 */
    ihi = ((uint32_t)(cfg->ihold & TMC_IHOLD_MASK))
        | ((uint32_t)(cfg->irun  & TMC_IHOLD_MASK) << TMC_IRUN_SHIFT)
        | ((uint32_t)(cfg->iholddelay & 0x0FU)     << TMC_IHOLDDELAY_SHIFT);
    TMC5262_WriteReg(TMC_REG_IHOLD_IRUN, ihi);
    TMC5262_WriteReg(TMC_REG_GLOBAL_SCALER, cfg->global_scaler & 0xFFU);
    TMC5262_WriteReg(TMC_REG_TPOWERDOWN, (uint32_t)cfg->tpowerdown);

    /* 4) 调制 / 共振抑制（PWM/StealthChop）。 */
    pwm  = ((uint32_t)(cfg->pwm_ofs  & 0x0FU)        << TMC_PWM_OFS_SHIFT);
    pwm |= ((uint32_t)(cfg->pwm_grad & 0xFFU)        << TMC_PWM_GRAD_SHIFT);
    pwm |= ((uint32_t)(cfg->pwm_freq & 0x03U)        << TMC_PWM_FREQ_SHIFT);
    pwm |= ((uint32_t)(cfg->freewheel & 0x03U)       << TMC_FREEWHEEL_SHIFT);
    pwm |= ((uint32_t)(cfg->pwm_reg  & 0x0FU)        << TMC_PWM_REG_SHIFT);
    pwm |= ((uint32_t)(cfg->pwm_lim  & 0x03U)        << TMC_PWM_LIM_SHIFT);
    if (cfg->pwm_autoscale) { pwm |= TMC_PWM_AUTOSCALE; }
    if (cfg->pwm_autograd)  { pwm |= TMC_PWM_AUTOGRAD; }
    TMC5262_WriteReg(TMC_REG_PWMCONF, pwm);
    TMC5262_WriteReg(TMC_REG_TPWMTHRS, cfg->tpwmthrs);

    /* 5) 编码器（A/B）配置：正交、正常极性。 */
    encmode = 0;
    TMC5262_WriteReg(TMC_REG_ENCMODE, encmode);
    TMC5262_WriteReg(TMC_REG_ENC_CONST, cfg->enc_const);

    /* 6) 运动控制器：位置模式（或保持 Step/Dir）。 */
    if (cfg->use_ramp)
    {
        TMC5262_WriteReg(TMC_REG_VMAX, cfg->vmax);
        TMC5262_WriteReg(TMC_REG_AMAX, cfg->amax);
        TMC5262_WriteReg(TMC_REG_DMAX, cfg->dmax);
        rampmode = TMC_RAMPMODE_POSITION;
        TMC5262_WriteReg(TMC_REG_RAMPMODE, rampmode);
    }

    /* 7) 清除所有待处理状态标志。 */
    TMC5262_ClearStatus();

    return 0;
}

/* -------------------------- 运行时辅助 -------------------------------------- */
/* 设置运行电流（电流环命令）。 */
void TMC5262_SetRunCurrent(uint8_t irun)
{
    uint32_t v = TMC5262_ReadReg(TMC_REG_IHOLD_IRUN);
    v &= ~TMC_IRUN_MASK;
    v |= ((uint32_t)(irun & 0x1FU) << TMC_IRUN_SHIFT);
    TMC5262_WriteReg(TMC_REG_IHOLD_IRUN, v);
}

/* 设置保持电流。 */
void TMC5262_SetHoldCurrent(uint8_t ihold)
{
    uint32_t v = TMC5262_ReadReg(TMC_REG_IHOLD_IRUN);
    v &= ~TMC_IHOLD_MASK;
    v |= ((uint32_t)(ihold & 0x1FU) << TMC_IHOLD_SHIFT);
    TMC5262_WriteReg(TMC_REG_IHOLD_IRUN, v);
}

/* 设置全局电流比例（0..255）。 */
void TMC5262_SetGlobalScaler(uint8_t scaler)
{
    TMC5262_WriteReg(TMC_REG_GLOBAL_SCALER, (uint32_t)(scaler & 0xFFU));
}

/* 设置微步分辨率。 */
void TMC5262_SetMicrostep(uint8_t mres)
{
    uint32_t v = TMC5262_ReadReg(TMC_REG_CHOPCONF);
    v &= ~TMC_MRES_MASK;
    v |= ((uint32_t)(mres & 0x0FU) << TMC_MRES_SHIFT);
    TMC5262_WriteReg(TMC_REG_CHOPCONF, v);
}

/* 使能/关闭输出（toff=4 使能，toff=0 关闭输出）。 */
void TMC5262_Enable(uint8_t en)
{
    uint32_t v = TMC5262_ReadReg(TMC_REG_CHOPCONF);
    if (en) { v |= 0x04U; }             /* toff = 4 */
    else    { v &= ~TMC_TOFF_MASK; }    /* toff = 0 -> 输出关闭 */
    TMC5262_WriteReg(TMC_REG_CHOPCONF, v);
}

/* ---------------------------- 运动 ----------------------------------------- */
/* 设置目标位置（内部运动控制器）。 */
void TMC5262_SetTarget(int32_t pos)
{
    TMC5262_WriteReg(TMC_REG_XTARGET, (uint32_t)pos);
}

/* 设置速度（有符号，配合 RAMPMODE 使用）。 */
void TMC5262_SetVelocity(int32_t vel)
{
    TMC5262_WriteReg(TMC_REG_VACTUAL, (uint32_t)vel);
}

/* 读取实际位置。 */
int32_t TMC5262_GetActual(void)
{
    return (int32_t)TMC5262_ReadReg(TMC_REG_XACTUAL);
}

/* -------------------------- 编码器 / 状态 ---------------------------------- */
int32_t TMC5262_GetEncoderPos(void)
{
    return (int32_t)TMC5262_ReadReg(TMC_REG_X_ENC);
}

/* 从 DRV_STATUS 读取带符号的线圈电流（供 FOC 电流环使用）。 */
void TMC5262_GetCoilCurrents(int32_t *ia, int32_t *ib)
{
    uint32_t s;
    int32_t a, b;

    s = TMC5262_ReadReg(TMC_REG_DRV_STATUS);
    a = (int32_t)(s & TMC_CUR_A_MASK);
    b = (int32_t)((s >> 16) & 0x1FFU);

    if ((uint32_t)a & TMC_CUR_A_SIGN) { a -= 0x200; }   /* 还原符号位 */
    if (b & 0x100) { b -= 0x200; }

    if (ia) { *ia = a; }
    if (ib) { *ib = b; }
}

uint32_t TMC5262_GetDrvStatus(void)
{
    return TMC5262_ReadReg(TMC_REG_DRV_STATUS);
}

void TMC5262_ClearStatus(void)
{
    uint32_t s = TMC5262_ReadReg(TMC_REG_GSTAT);
    TMC5262_WriteReg(TMC_REG_GSTAT, s);   /* 写 1 清零 */
}
