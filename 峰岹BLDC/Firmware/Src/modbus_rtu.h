/* ============================================================================
 * modbus_rtu.h —— Modbus RTU 从站的寄存器地址表与对外接口
 * ----------------------------------------------------------------------------
 * 【这个工程怎么被控制】
 *   上位机通过 RS485 发 Modbus RTU 命令，读写下面的"保持寄存器"。
 *   写 0x0000 控制字决定启停/方向/速度或位置模式；
 *   写 0x0001 设定转速（RPM），或写 0x0002~0x0003 设定目标位置；
 *   读 0x0004~0x0009 可监控实际转速、位置、母线电压、电流和故障。
 *
 * 【寄存器地址（Modbus 协议地址，从 0 开始）】
 *   R = 只读，R/W = 可读写。多字数据（int32）一律高字在前（Modbus 大端）。
 * ============================================================================ */
#ifndef MODBUS_RTU_H
#define MODBUS_RTU_H
#include "fu6832_reg.h"

/* ---- 保持寄存器地址定义 ---- */
#define REG_CONTROL       0x0000   /* 控制字（R/W）：见下方 CTRL_* 位定义 */
#define REG_SPEED_SET     0x0001   /* 速度给定（R/W），有符号 int16，单位 RPM */
#define REG_POS_H         0x0002   /* 位置给定高 16 位（R/W） */
#define REG_POS_L         0x0003   /* 位置给定低 16 位（R/W），与上一地址组成 int32 */
#define REG_SPEED_ACT     0x0004   /* 实际转速（R），int16，RPM */
#define REG_POS_ACT_H     0x0005   /* 实际位置高 16 位（R） */
#define REG_POS_ACT_L     0x0006   /* 实际位置低 16 位（R） */
#define REG_BUS_VOLT      0x0007   /* 母线电压（R），单位 0.1 V */
#define REG_CURRENT       0x0008   /* A 相电流（R），单位 0.01 A */
#define REG_FAULT         0x0009   /* 故障字（R）：bit1=霍尔非法状态等 */
#define REG_SLAVE_ADDR    0x000A   /* 从站地址（R/W），1~247 */
#define REG_BAUD_IDX      0x000B   /* 波特率索引（R），0=9600,1=19200,2=115200 */
#define REG_KP_SPEED      0x0010   /* 速度环 Kp（R/W），可在线整定 */
#define REG_KI_SPEED      0x0011   /* 速度环 Ki（R/W） */
#define REG_KP_POS        0x0012   /* 位置环 Kp（R/W） */
#define REG_KI_POS        0x0013   /* 位置环 Ki（R/W） */

/* ---- 控制字 REG_CONTROL 的位定义 ----
 * 写 0x0001 = 启动正转；写 0x0005 = 启动 + 位置模式；
 * 写 0x0008 = 清故障；写 0x0000 = 停机。 */
#define CTRL_RUN          0x0001   /* bit0：1=运行，0=停机 */
#define CTRL_DIR_REV      0x0002   /* bit1：1=反转（影响 DRV_CR 方向位） */
#define CTRL_POS_MODE     0x0004   /* bit2：1=位置模式，0=速度模式 */
#define CTRL_FAULT_RESET  0x0008   /* bit3：写 1 清除故障并复位积分项 */
#define CTRL_HOME_SET     0x0010   /* bit4：写 1 把当前位置清零（设零点） */

/* ---- 对外函数 ---- */
void Modbus_ByteIn(u8 b);                  /* 由串口中断调用：收一个字节 */
void Modbus_Poll(void);                    /* 主循环调用：有完整帧则解析并应答 */
void Modbus_1msTick(void);                 /* 1ms 中断调用：帧间隔计时 */
u16  Modbus_ReadReg(u16 addr);             /* 读一个保持寄存器（映射到电机状态） */
void Modbus_WriteReg(u16 addr, u16 val);   /* 写一个保持寄存器（映射到电机命令） */

#endif
