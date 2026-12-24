/* ============================================================================
 * can_mcp2515.c —— 软件模拟 SPI 驱动 MCP2515 CAN 控制器（500 kbit/s @ 8 MHz）
 * ----------------------------------------------------------------------------
 * 【为什么用软件 SPI】
 *   FU6832 没有硬件 CAN 控制器，SPI 资源也被复用得比较紧张，
 *   因此用 4 根普通 IO 模拟 SPI 时序去操作 MCP2515（SPI 模式 0,0）。
 *   MCP2515 负责 CAN 协议（位定时、验收滤波、缓冲），
 *   SN65HVD1050D 负责把 TX/RX 转换成 CANH/CANL 差分电平。
 *
 * 【引脚分配】
 *   SPI_SCK=P3.3, SPI_MOSI=P3.4, SPI_MISO=P4.2, SPI_CS=P4.5
 *   CAN_INT=P1.1（MCP2515 的 INT 输出，低有效）, CAN_RST=P0.3
 *   P4 口方向由 P4_OE 配置，P3 口需通过 P3_AN 切为数字功能。
 *
 * 【通信约定（与整机网络对接时可按此改）】
 *   每 1 秒发送 ID 0x100：2 字节转速(int16, RPM) + 4 字节位置(int32, 计数)
 *   收到 ID 0x101 且长度≥2：前 2 字节作为转速给定（int16），直接下给电机。
 *   这两个动作都在 CAN_Tick1s() 里，由 Timer0 的 1000 ms 分频触发。
 * ============================================================================ */
#include <REG51.H>
#include <intrins.h>
#include "config.h"
#include "fu6832_reg.h"
#include "can_mcp2515.h"
#include "motor_ctrl.h"

/* P4 / P4_OE 已在 fu6832_reg.h 里声明，此处只定义位变量 */
sbit SPI_SCK  = P3^3;
sbit SPI_MOSI = P3^4;
sbit SPI_MISO = P4^2;
sbit SPI_CS   = P4^5;
sbit CAN_INT  = P1^1;
sbit CAN_RST  = P0^3;

/* ---- MCP2515 指令与寄存器地址（见 MCP2515 数据手册） ---- */
#define MCP_RESET   0xC0     /* 复位指令（单字节） */
#define MCP_WRITE   0x02     /* 写寄存器指令 */
#define MCP_READ    0x03     /* 读寄存器指令 */
#define MCP_BITMOD  0x05     /* 位修改指令（本工程未用到） */
#define MCP_TXB0SIDH 0x31    /* 发送缓冲 0 的 ID 高字节，其后依次是 SIDL/EID8/EID0/DLC */
#define MCP_TXB0D0   0x36    /* 发送缓冲 0 数据区首地址（8 字节） */
#define MCP_TXB0CTRL 0x30    /* 发送缓冲 0 控制寄存器，bit3=TXREQ */
#define MCP_RXB0SIDH 0x61    /* 接收缓冲 0 的 ID 高字节 */
#define MCP_RXB0D0   0x66    /* 接收缓冲 0 数据区首地址 */
#define MCP_RXB0CTRL 0x60    /* 接收缓冲 0 控制寄存器 */
#define MCP_CANCTRL  0x0F    /* CAN 控制寄存器：bit7:5 请求工作模式 */
#define MCP_CNF1     0x29    /* 位定时配置 1（三个寄存器地址连续） */
#define MCP_CNF2     0x29+1  /* 位定时配置 2 */
#define MCP_CNF3     0x29+2  /* 位定时配置 3 */
#define MCP_CANINTE  0x2B    /* 中断使能寄存器 */
#define MCP_CANINTF  0x2C    /* 中断标志寄存器，bit0=RX0IF */

/* ----------------------------------------------------------------------------
 * spi_byte：软件 SPI 发送一个字节（MSB 先出，模式 0）
 *   每个 bit：先拉低 SCK → 把最高位放到 MOSI → 两个 _nop_() 给建立时间
 *   → 拉高 SCK（MCP2515 在上升沿采样）→ 数据左移准备下一位。
 * ---------------------------------------------------------------------------- */
static void spi_byte(u8 d)
{
    u8 i;
    for (i = 0; i < 8; i++) {
        SPI_SCK = 0;
        SPI_MOSI = (bit)(d & 0x80);
        _nop_(); _nop_();
        SPI_SCK = 1;
        d <<= 1;
    }
    SPI_SCK = 0;
}

/* ----------------------------------------------------------------------------
 * spi_read：软件 SPI 读一个字节（MSB 先入）
 *   拉低 SCK 后读 MISO 电平并左移拼装；_nop_() 保证采样前的稳定时间。
 * ---------------------------------------------------------------------------- */
static u8 spi_read(void)
{
    u8 i, d = 0;
    for (i = 0; i < 8; i++) {
        SPI_SCK = 0;
        _nop_();
        d = (u8)((d << 1) | (SPI_MISO ? 1 : 0));
        SPI_SCK = 1;
    }
    SPI_SCK = 0;
    return d;
}

/* 写 MCP2515 寄存器：CS 拉低 → [WRITE 指令][地址][数据] → CS 拉高 */
static void mcp_write(u8 addr, u8 val)
{
    SPI_CS = 0;
    spi_byte(MCP_WRITE); spi_byte(addr); spi_byte(val);
    SPI_CS = 1;
}

/* 读 MCP2515 寄存器：CS 拉低 → [READ 指令][地址] → 读回一个字节 → CS 拉高 */
static u8 mcp_read(u8 addr)
{
    u8 v;
    SPI_CS = 0;
    spi_byte(MCP_READ); spi_byte(addr);
    v = spi_read();
    SPI_CS = 1;
    return v;
}

/* 复位 MCP2515：发单字节 RESET 指令后需等待约 10 us 才能继续访问 */
static void mcp_reset(void)
{
    u8 i;
    SPI_CS = 0;
    spi_byte(MCP_RESET);
    SPI_CS = 1;
    /* MCP2515 requires ~10 us after reset; use 50 NOPs @24 MHz (~2 us each cycle) */
    for (i = 0; i < 60; i++) _nop_();
}

/* ----------------------------------------------------------------------------
 * CAN_Init：IO 方向配置 + MCP2515 初始化
 *   P3_AN 的 bit3/bit4 清零 → P3.3/P3.4 作数字 IO；
 *   P4_OE：P4.5 输出(CS)、P4.2 输入(MISO)；P4_PU 打开相应上拉。
 *   进入配置模式（CANCTRL=0x80）后才能改位定时寄存器 CNF1/2/3；
 *   500 kbps @ 8 MHz 对应 CNF1=0x03, CNF2=0x90, CNF3=0x02，
 *   实际总线务必用示波器/分析仪核对采样点。
 *   RXB0CTRL=0x60：允许滚存、接收所有有效帧（不做验收滤波）；
 *   CANINTE=0x01：只使能 RX0IE（收到帧产生中断）；最后切回正常模式。
 * ---------------------------------------------------------------------------- */
void CAN_Init(void)
{
    /* P3.3/P3.4 数字，P4.2 输入，P4.5 输出 */
    XRAM8(P3_AN) &= ~0x18;
    P4_OE |= 0x20;
    P4_OE &= ~0x04;
    XRAM8(P4_PU) |= 0x24;

    SPI_CS = 1;                        /* 片选空闲为高 */
    SPI_SCK = 0;
    CAN_RST = 1;                       /* 释放外部复位脚 */
    mcp_reset();                       /* 用 SPI 指令做软复位 */

    mcp_write(MCP_CANCTRL, 0x80);      /* 请求配置模式 */
    mcp_write(MCP_CNF1, 0x03);         /* 500 kbps @ 8 MHz，需按实际晶振核对 */
    mcp_write(MCP_CNF2, 0x90);
    mcp_write(MCP_CNF3, 0x02);
    mcp_write(MCP_RXB0CTRL, 0x60);     /* 滚存 + 接收所有有效帧 */
    mcp_write(MCP_CANINTE, 0x01);      /* 使能 RXB0 满中断 */
    mcp_write(MCP_CANCTRL, 0x00);      /* 回到正常工作模式 */
}

/* ----------------------------------------------------------------------------
 * CAN_SendFrame：用发送缓冲 TXB0 发送一帧标准 ID 数据帧
 *   先等 TXREQ(bit3) 清零，说明上次发送已完成；
 *   依次写 SIDH/SIDL/EID8/EID0/DLC 与数据区；
 *   最后写 TXB0CTRL=0x08(TXREQ)+0x05(最高优先级) 启动发送。
 *   ID 是 11 位标准帧：高 8 位进 SIDH，低 3 位放到 SIDL 的 bit7:5。
 * ---------------------------------------------------------------------------- */
void CAN_SendFrame(CanFrame *f)
{
    u8 i;
    while (mcp_read(MCP_TXB0CTRL) & 0x08) { ; }  /* 等待上一次 TXREQ 清除 */
    mcp_write(MCP_TXB0SIDH, (u8)(f->id >> 3));
    mcp_write(MCP_TXB0SIDH + 1, (u8)((f->id & 0x07) << 5));
    mcp_write(MCP_TXB0SIDH + 2, 0);
    mcp_write(MCP_TXB0SIDH + 3, f->len & 0x0F);  /* DLC：数据长度 */
    for (i = 0; i < f->len; i++) {
        mcp_write(MCP_TXB0D0 + i, f->d[i]);
    }
    mcp_write(MCP_TXB0CTRL, 0x0D);     /* TXREQ + 最高优先级 */
}

/* ----------------------------------------------------------------------------
 * CAN_GetFrame：查询接收缓冲 RXB0，有帧则读出并返回 1
 *   CAN_INT 低有效：为高说明无中断，可直接返回；
 *   再查 CANINTF 的 RX0IF；读 ID、DLC、数据后写 CANINTF=0xFE 清 RX0IF。
 * ---------------------------------------------------------------------------- */
bit CAN_GetFrame(CanFrame *f)
{
    u8 i;
    if (CAN_INT) return 0;             /* INT 低有效 */
    if (!(mcp_read(MCP_CANINTF) & 0x01)) return 0;
    f->id = (u16)(((u16)mcp_read(MCP_RXB0SIDH) << 3) | (mcp_read(MCP_RXB0SIDH + 1) >> 5));
    f->len = mcp_read(MCP_RXB0SIDH + 3) & 0x0F;
    for (i = 0; i < f->len && i < 8; i++) {
        f->d[i] = mcp_read(MCP_RXB0D0 + i);
    }
    mcp_write(MCP_CANINTF, 0xFE);      /* 清 RX0IF（写 0 清位，故写 0xFE） */
    return 1;
}

/* ----------------------------------------------------------------------------
 * CAN_Tick1s：每秒一次的 CAN 任务（由 Timer0 中断累计 1000 ms 触发）
 *   发送 ID 0x100 状态帧：d[0..1]=转速 int16，d[2..5]=位置 int32（大端）
 *   随后查询接收：ID 0x101 且长度≥2 时，把前两字节当作转速给定下给电机。
 *   注意 CAN 与 Modbus 都能改转速，后写者生效。
 * ---------------------------------------------------------------------------- */
void CAN_Tick1s(void)
{
    CanFrame f;
    s16 spd = Motor_GetSpeedAct();
    s32 pos = Motor_GetPosAct();
    f.id = 0x100;
    f.len = 6;
    f.d[0] = (u8)(spd >> 8);
    f.d[1] = (u8)spd;
    f.d[2] = (u8)(pos >> 24);
    f.d[3] = (u8)(pos >> 16);
    f.d[4] = (u8)(pos >> 8);
    f.d[5] = (u8)pos;
    CAN_SendFrame(&f);

    if (CAN_GetFrame(&f) && f.id == 0x101 && f.len >= 2) {
        Motor_SetSpeedSet((s16)((f.d[0] << 8) | f.d[1]));
    }
}
