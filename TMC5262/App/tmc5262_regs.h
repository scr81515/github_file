/**
  ******************************************************************************
  * @file    tmc5262_regs.h
  * @brief   TMC5262 register map and field definitions.
  *
  * The TMC5262 follows the Trinamic 2-phase closed-loop stepper architecture
  * (TMC5160 / TMC5272 register family).  All register addresses and bit fields
  * are centralised here so that, if the final TMC5262 datasheet differs in a
  * few addresses, only this header needs to be edited.
  *
  * SPI datagram (40 bits, MSB first):
  *   byte0 = address, bit7 = 1 (write) / 0 (read)
  *   byte1..byte4 = 32-bit data, MSB first
  * For a read, the 32-bit result is returned in the last 4 bytes of the
  * same transaction.
  ******************************************************************************
  */
#ifndef __TMC5262_REGS_H
#define __TMC5262_REGS_H

/* ============================ Register addresses ========================== */
#define TMC_REG_GCONF          0x00U
#define TMC_REG_GSTAT          0x01U
#define TMC_REG_IOIN           0x04U
#define TMC_REG_X_COMPARE      0x05U
#define TMC_REG_DRV_CONF       0x0AU
#define TMC_REG_GLOBAL_SCALER  0x0BU
#define TMC_REG_IHOLD_IRUN     0x10U
#define TMC_REG_TPOWERDOWN     0x11U
#define TMC_REG_TSTEP          0x12U
#define TMC_REG_TPWMTHRS       0x13U
#define TMC_REG_TCOOLTHRS      0x14U
#define TMC_REG_THIGH          0x15U
#define TMC_REG_RAMPMODE       0x20U
#define TMC_REG_XACTUAL        0x21U
#define TMC_REG_VACTUAL        0x22U
#define TMC_REG_VSTART         0x23U
#define TMC_REG_A1             0x24U
#define TMC_REG_V1             0x25U
#define TMC_REG_AMAX           0x26U
#define TMC_REG_VMAX           0x27U
#define TMC_REG_DMAX           0x28U
#define TMC_REG_D1             0x2AU
#define TMC_REG_VSTOP          0x2BU
#define TMC_REG_TZEROWAIT      0x2CU
#define TMC_REG_XTARGET        0x2DU
#define TMC_REG_VDCMIN         0x33U
#define TMC_REG_SW_MODE        0x34U
#define TMC_REG_RAMP_STAT      0x35U
#define TMC_REG_XLATCH         0x36U
#define TMC_REG_ENCMODE        0x38U
#define TMC_REG_X_ENC          0x39U
#define TMC_REG_ENC_CONST      0x3AU
#define TMC_REG_ENC_STATUS     0x3BU
#define TMC_REG_ENC_LATCH      0x3CU
#define TMC_REG_ENC_DEVIATION  0x3DU
#define TMC_REG_MSLUT0         0x60U
#define TMC_REG_MSLUT1         0x61U
#define TMC_REG_MSLUT2         0x62U
#define TMC_REG_MSLUT3         0x63U
#define TMC_REG_MSLUTSEL       0x68U
#define TMC_REG_MSLUTSTART     0x69U
#define TMC_REG_MSCNT          0x6AU
#define TMC_REG_MSCURACT       0x6BU
#define TMC_REG_CHOPCONF       0x6CU
#define TMC_REG_COOLCONF       0x6DU
#define TMC_REG_DCCTRL         0x6EU
#define TMC_REG_DRV_STATUS     0x6FU
#define TMC_REG_PWMCONF        0x70U
#define TMC_REG_PWM_SCALE      0x71U
#define TMC_REG_PWM_AUTO       0x72U

/* ============================= GCONF (0x00) =============================== */
#define TMC_GCONF_I_SCALE_ANALOG      (1UL << 0)
#define TMC_GCONF_INTERNAL_RSENSE     (1UL << 1)
#define TMC_GCONF_EN_PWM_MODE         (1UL << 2)   /* StealthChop voltage PWM */
#define TMC_GCONF_ENC_COMMUTATION     (1UL << 3)   /* commutate from encoder  */
#define TMC_GCONF_SHAFT               (1UL << 4)   /* invert direction        */
#define TMC_GCONF_DIAG0_ERROR         (1UL << 5)
#define TMC_GCONF_DIAG0_OTPW          (1UL << 6)
#define TMC_GCONF_DIAG0_STALL         (1UL << 7)
#define TMC_GCONF_DIAG1_STALL         (1UL << 8)
#define TMC_GCONF_DIAG1_INDEX         (1UL << 9)
#define TMC_GCONF_DIAG1_ONSTATE       (1UL << 10)
#define TMC_GCONF_DIAG1_STEPS_SKIPPED (1UL << 11)
#define TMC_GCONF_DIAG0_INT_PUSHPULL  (1UL << 12)
#define TMC_GCONF_DIAG1_POSCOMP_PUSHPULL (1UL << 13)
#define TMC_GCONF_SMALL_HYSTERESIS    (1UL << 14)
#define TMC_GCONF_STOP_ENABLE         (1UL << 15)
#define TMC_GCONF_DIRECT_MODE         (1UL << 16)

/* ============================= GSTAT (0x01) =============================== */
#define TMC_GSTAT_RESET     (1UL << 0)
#define TMC_GSTAT_DRV_ERR   (1UL << 1)
#define TMC_GSTAT_UV_CP     (1UL << 2)

/* =========================== IHOLD_IRUN (0x10) ============================ */
#define TMC_IHOLD_SHIFT      0
#define TMC_IHOLD_MASK       0x1FU
#define TMC_IRUN_SHIFT       8
#define TMC_IRUN_MASK        (0x1FU << 8)
#define TMC_IHOLDDELAY_SHIFT 16
#define TMC_IHOLDDELAY_MASK  (0x0FU << 16)

/* =========================== CHOPCONF (0x6C) ============================== */
#define TMC_TOFF_SHIFT       0
#define TMC_TOFF_MASK        0x0FU
#define TMC_HSTRT_SHIFT      4
#define TMC_HSTRT_MASK       (0x07U << 4)
#define TMC_HEND_SHIFT       7
#define TMC_HEND_MASK        (0x0FU << 7)
#define TMC_TBL_SHIFT        15
#define TMC_TBL_MASK         (0x03U << 15)
#define TMC_VSENSE            (1UL << 20)
#define TMC_MRES_SHIFT       24
#define TMC_MRES_MASK        (0x0FU << 24)
#define TMC_INTPOL            (1UL << 28)
#define TMC_DEDGE             (1UL << 29)
#define TMC_DISS2G            (1UL << 30)
#define TMC_DISS2VS           (1UL << 31)

/* Microstep resolution encoding (MRES): */
#define TMC_MRES_256         0
#define TMC_MRES_128         1
#define TMC_MRES_64          2
#define TMC_MRES_32          3
#define TMC_MRES_16          4
#define TMC_MRES_8           5
#define TMC_MRES_4           6
#define TMC_MRES_2           7
#define TMC_MRES_FULL        8

/* =========================== PWMCONF (0x70) =============================== */
#define TMC_PWM_OFS_SHIFT     0
#define TMC_PWM_OFS_MASK      (0x0FU << 0)
#define TMC_PWM_GRAD_SHIFT    4
#define TMC_PWM_GRAD_MASK     (0xFFU << 4)
#define TMC_PWM_FREQ_SHIFT    16
#define TMC_PWM_FREQ_MASK     (0x03U << 16)
#define TMC_PWM_AUTOSCALE     (1UL << 20)
#define TMC_PWM_AUTOGRAD      (1UL << 21)
#define TMC_FREEWHEEL_SHIFT   22
#define TMC_FREEWHEEL_MASK    (0x03U << 22)
#define TMC_PWM_REG_SHIFT     24
#define TMC_PWM_REG_MASK      (0x0FU << 24)
#define TMC_PWM_LIM_SHIFT     28
#define TMC_PWM_LIM_MASK      (0x03U << 28)

/* =========================== ENCMODE (0x38) =============================== */
#define TMC_ENC_POL_A         (0x03U << 0)
#define TMC_ENC_POL_B         (0x03U << 2)
#define TMC_ENC_POL_N         (0x03U << 4)
#define TMC_ENC_IGNORE_AB     (1UL << 6)
#define TMC_ENC_CLR_CONT      (1UL << 7)
#define TMC_ENC_CLR_ONCE      (1UL << 8)
#define TMC_ENC_POS_EDGE      (1UL << 9)
#define TMC_ENC_NEG_EDGE      (1UL << 10)
#define TMC_ENC_CLR_ENC_X     (1UL << 11)
#define TMC_ENC_LATCH_X_ACT   (1UL << 12)
#define TMC_ENC_SEL_DECIMAL   (1UL << 13)

/* =========================== RAMPMODE (0x20) ============================== */
#define TMC_RAMPMODE_POSITION  0U
#define TMC_RAMPMODE_VEL_POS   1U
#define TMC_RAMPMODE_VEL_NEG   2U
#define TMC_RAMPMODE_HOLD      3U

/* =========================== SW_MODE (0x34) =============================== */
#define TMC_SW_ENABLE_SOFTSTOP  (1UL << 0)
#define TMC_SW_SOFT_STOP        (1UL << 1)

/* ========================= DRV_STATUS (0x6F) ============================== */
#define TMC_CUR_A_MASK        (0x1FFUL << 0)
#define TMC_CUR_A_SIGN        (0x100UL << 0)
#define TMC_SG_RESULT_MASK    (0xFFUL << 8)
#define TMC_FS_ACTIVE         (1UL << 15)
#define TMC_CUR_B_MASK        (0x1FFUL << 16)
#define TMC_CUR_B_SIGN        (0x100UL << 16)
#define TMC_OLA               (1UL << 25)
#define TMC_OLB               (1UL << 26)
#define TMC_S2GA              (1UL << 27)
#define TMC_S2GB              (1UL << 28)
#define TMC_OTPW              (1UL << 29)
#define TMC_OT                (1UL << 30)
#define TMC_STALLGUARD        (1UL << 31)

#endif /* __TMC5262_REGS_H */
