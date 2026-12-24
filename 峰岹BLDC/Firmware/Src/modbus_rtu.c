/* ============================================================================
 * modbus_rtu.c —— Modbus RTU 从站协议栈（8N1，功能码 03 / 06 / 10）
 * ----------------------------------------------------------------------------
 * 【协议要点】
 *   RTU 帧之间靠"静默时间"分隔：至少 3.5 个字符的空闲表示一帧结束。
 *   9600 bps 下 3.5 字符约 4 ms，本工程用 Timer0 的 1 ms 节拍做超时判定。
 *   帧格式： [从站地址][功能码][数据...][CRC_L][CRC_H]（CRC 低字节在前）
 *
 * 【本文件的数据结构】
 *   g_rx[] 接收缓冲，由 UART1 中断逐字节填入；
 *   g_gap_ms 静默倒计时，每收一个字节重置为 FRAME_GAP，递减到 0 且帧长
 *             ≥8（最短合法帧）时置 g_frame_ready，通知主循环处理；
 *   g_tx[] 应答缓冲，组帧完成后交给 UART1_SendBuf 一次发出。
 *
 * 【前后台分工】
 *   中断里只做"存字节 + 打拍子"，CRC 校验、寄存器读写、组帧都在主循环
 *   的 Modbus_Poll() 里完成。g_busy 标志防止处理过程中新字节覆盖缓冲。
 *
 * 【支持的功能码】
 *   0x03 读多个保持寄存器
 *   0x06 写单个保持寄存器（原样回显请求作为应答）
 *   0x10 写多个保持寄存器（应答回显地址+数量）
 *   其他功能码 / 非法数据 → 返回异常码（功能码 | 0x80 + 异常码）
 * ============================================================================ */
#include <REG51.H>
#include <string.h>
#include "config.h"
#include "uart1.h"
#include "modbus_rtu.h"
#include "motor_ctrl.h"

#define RX_MAX      256                 /* 收发缓冲区大小 */
#define FRAME_GAP   4                   /* 3.5 字符 @9600 ≈ 4 ms，即帧结束判定阈值 */

static u8  xdata g_rx[RX_MAX];          /* 接收缓冲（放 xdata，避免占用紧张的片内 RAM） */
static u8  xdata g_tx[RX_MAX];          /* 发送/应答缓冲 */
static u8  xdata g_rx_len;              /* 当前已收字节数 */
static u8  xdata g_busy;                /* 1=正在处理帧，暂停接收新字节 */
static u16 xdata g_gap_ms;              /* 帧间隔倒计时（ms） */
static bit g_frame_ready;               /* 1=已收到完整帧，等待主循环处理 */
static u8  xdata g_slave_addr = MODBUS_SLAVE_ADDR; /* 从站地址，可通过 0x000A 修改 */

/* 注意：Keil C51 的 bit 变量只能放在片内位寻址区，不能加 xdata 修饰；
 * 曾经写成 "static bit xdata" 会直接编译报错。 */

/* ----------------------------------------------------------------------------
 * CRC16：标准 Modbus CRC（多项式 0xA001，初值 0xFFFF）
 *   逐字节异或进 CRC，再右移 8 次；移出位为 1 时与 0xA001 异或。
 *   这是纯软件位运算，放在主循环执行，不占用中断时间。
 * ---------------------------------------------------------------------------- */
static u16 CRC16(u8 *buf, u16 len)
{
    u16 crc = 0xFFFF;
    u16 i, j;
    for (i = 0; i < len; i++) {
        crc ^= buf[i];
        for (j = 0; j < 8; j++) {
            if (crc & 1) crc = (crc >> 1) ^ 0xA001;
            else         crc >>= 1;
        }
    }
    return crc;
}

/* ----------------------------------------------------------------------------
 * Modbus_ByteIn：由 UART1 接收中断调用，缓存一个字节并重置帧间隔计时
 *   溢出保护：g_rx_len 是 u8，永远达不到 256，因此必须在 255 处拦截，
 *   否则回绕为 0 会导致缓冲区越界写——这里写成 RX_MAX-1 才正确。
 * ---------------------------------------------------------------------------- */
void Modbus_ByteIn(u8 b)
{
    if (g_busy) return;
    if (g_rx_len >= RX_MAX - 1) { g_rx_len = 0; return; }  /* u8 cannot reach RX_MAX(256); guard at 255 */
    g_rx[g_rx_len++] = b;
    g_gap_ms = FRAME_GAP;               /* 收到字节就重新计时 4 ms */
}

/* ----------------------------------------------------------------------------
 * Modbus_1msTick：由 Timer0 的 1 ms 中断调用
 *   静默倒计时归零且帧长≥8 时，认为一帧接收完毕，置位 g_frame_ready。
 *   只置标志，不做解析，保证中断快进快出。
 * ---------------------------------------------------------------------------- */
void Modbus_1msTick(void)
{
    if (g_gap_ms) {
        if (--g_gap_ms == 0 && g_rx_len >= 8) {
            g_frame_ready = 1;
        }
    }
}

/* ----------------------------------------------------------------------------
 * send_exception：回复 Modbus 异常帧
 *   格式：[地址][功能码|0x80][异常码][CRC_L][CRC_H] 共 5 字节。
 *   0x01=非法功能码，0x03=非法数据值。
 *   注意：函数名原为 exception，会与 C51 内部符号 _exception 冲突，
 *   参数名也不能用 code/data（Keil C51 的存储类关键字），已分别改名。
 * ---------------------------------------------------------------------------- */
static void send_exception(u8 func, u8 errcode)
{
    u16 crc;
    g_tx[0] = g_slave_addr;
    g_tx[1] = func | 0x80;
    g_tx[2] = errcode;
    crc = CRC16(g_tx, 3);
    g_tx[3] = (u8)(crc & 0xFF);         /* CRC 低字节先发 */
    g_tx[4] = (u8)(crc >> 8);
    UART1_SendBuf(g_tx, 5);
}

/* ----------------------------------------------------------------------------
 * Modbus_ReadReg：把"保持寄存器地址"映射到电机控制模块的实际状态
 *   这是协议层与电机控制层之间的桥：上位机读 0x0004 就得到实际转速。
 *   int32 位置要拆成高/低两个 16 位寄存器（Modbus 大端：高字在前）。
 * ---------------------------------------------------------------------------- */
u16 Modbus_ReadReg(u16 addr)
{
    u16 ret = 0;
    switch (addr) {
        case REG_CONTROL:    ret = Motor_GetControlWord(); break;
        case REG_SPEED_SET:  ret = (u16)Motor_GetSpeedSet(); break;
        case REG_POS_H:      ret = (u16)(Motor_GetPosSet() >> 16); break;
        case REG_POS_L:      ret = (u16)(Motor_GetPosSet() & 0xFFFF); break;
        case REG_SPEED_ACT:  ret = (u16)Motor_GetSpeedAct(); break;
        case REG_POS_ACT_H:  ret = (u16)(Motor_GetPosAct() >> 16); break;
        case REG_POS_ACT_L:  ret = (u16)(Motor_GetPosAct() & 0xFFFF); break;
        case REG_BUS_VOLT:   ret = Motor_GetBusVoltage01V(); break;
        case REG_CURRENT:    ret = Motor_GetCurrent01A(); break;
        case REG_FAULT:      ret = Motor_GetFault(); break;
        case REG_SLAVE_ADDR: ret = g_slave_addr; break;
        case REG_BAUD_IDX:   ret = 0; break;   /* 0=9600,1=19200,2=115200 */
        case REG_KP_SPEED:   ret = Motor_GetKpSpeed(); break;
        case REG_KI_SPEED:   ret = Motor_GetKiSpeed(); break;
        case REG_KP_POS:     ret = Motor_GetKpPos(); break;
        case REG_KI_POS:     ret = Motor_GetKiPos(); break;
        default:             ret = 0; break;   /* 未定义地址返回 0 */
    }
    return ret;
}

/* ----------------------------------------------------------------------------
 * Modbus_WriteReg：把上位机写来的值映射到电机控制命令
 *   控制字里的"故障复位"和"设零点"是动作位，需单独调用函数再保存控制字。
 *   从站地址限定 1~247（Modbus 规约），PI 参数可在线整定而无需重新烧录。
 * ---------------------------------------------------------------------------- */
void Modbus_WriteReg(u16 addr, u16 val)
{
    switch (addr) {
        case REG_CONTROL:
            if (val & CTRL_FAULT_RESET) Motor_FaultReset();
            if (val & CTRL_HOME_SET)    Motor_Home();
            Motor_SetControlWord(val);
            break;
        case REG_SPEED_SET:  Motor_SetSpeedSet((s16)val); break;
        case REG_POS_H:      Motor_SetPosSetH(val); break;
        case REG_POS_L:      Motor_SetPosSetL(val); break;
        case REG_SLAVE_ADDR: if (val >= 1 && val <= 247) g_slave_addr = (u8)val; break;
        case REG_KP_SPEED:   Motor_SetKpSpeed(val); break;
        case REG_KI_SPEED:   Motor_SetKiSpeed(val); break;
        case REG_KP_POS:     Motor_SetKpPos(val); break;
        case REG_KI_POS:     Motor_SetKiPos(val); break;
        default: break;                       /* 只读或保留地址，忽略写入 */
    }
}

/* ----------------------------------------------------------------------------
 * handle_frame：解析一帧并给出应答（只在主循环执行）
 *   1. 地址过滤：不是本站地址且不是广播地址 0 → 直接丢弃；
 *   2. CRC 校验：帧尾两字节是 CRC_L/CRC_H，与本地计算结果比对；
 *   3. 按功能码分派，组好应答后一次性交给 UART1_SendBuf 发送；
 *   4. 收尾清 g_busy、g_rx_len，准备接收下一帧。
 * ---------------------------------------------------------------------------- */
static void handle_frame(void)
{
    u8  addr, func;
    u16 start, qty, crc, crc_calc;
    u16 i, byte_count;

    addr = g_rx[0];
    func = g_rx[1];
    if (addr != g_slave_addr && addr != 0) { g_rx_len = 0; return; }

    /* RTU 的 CRC 低字节在前，需拼成 u16 再比较 */
    crc = (u16)(g_rx[g_rx_len-2] | ((u16)g_rx[g_rx_len-1] << 8));
    crc_calc = CRC16(g_rx, g_rx_len - 2);
    if (crc != crc_calc) { g_rx_len = 0; return; }   /* 校验失败静默丢弃 */

    g_busy = 1;
    switch (func) {
        /* ---- 0x03 读多个保持寄存器 ----
         * 请求：[地址][03][起始地址H][L][数量H][L][CRC]
         * 应答：[地址][03][字节数][数据H][L]...[CRC]，数据高字节在前 */
        case 0x03:
            start = (u16)((g_rx[2] << 8) | g_rx[3]);
            qty   = (u16)((g_rx[4] << 8) | g_rx[5]);
            if (qty == 0 || qty > 125) { send_exception(func, 0x03); break; }
            byte_count = (u16)(qty * 2);
            g_tx[0] = g_slave_addr;
            g_tx[1] = 0x03;
            g_tx[2] = (u8)byte_count;
            for (i = 0; i < qty; i++) {
                u16 v = Modbus_ReadReg(start + i);
                g_tx[3 + i*2] = (u8)(v >> 8);
                g_tx[4 + i*2] = (u8)(v & 0xFF);
            }
            crc = CRC16(g_tx, 3 + byte_count);
            g_tx[3 + byte_count] = (u8)(crc & 0xFF);
            g_tx[4 + byte_count] = (u8)(crc >> 8);
            UART1_SendBuf(g_tx, 5 + byte_count);
            break;

        /* ---- 0x06 写单个保持寄存器 ----
         * Modbus 规约要求原样回显请求前 6 字节，再附上 CRC */
        case 0x06:
            start = (u16)((g_rx[2] << 8) | g_rx[3]);
            Modbus_WriteReg(start, (u16)((g_rx[4] << 8) | g_rx[5]));
            memcpy(g_tx, g_rx, 6);
            crc = CRC16(g_tx, 6);
            g_tx[6] = (u8)(crc & 0xFF);
            g_tx[7] = (u8)(crc >> 8);
            UART1_SendBuf(g_tx, 8);
            break;

        /* ---- 0x10 写多个保持寄存器 ----
         * 请求多一个字节计数字段 g_rx[6]，数据从 g_rx[7] 开始；
         * 应答只回显 [地址][10][起始地址][数量][CRC] 共 8 字节 */
        case 0x10:
            start = (u16)((g_rx[2] << 8) | g_rx[3]);
            qty   = (u16)((g_rx[4] << 8) | g_rx[5]);
            if (qty == 0 || qty > 123 || (g_rx[6] != (u8)(qty * 2))) {
                send_exception(func, 0x03); break;
            }
            for (i = 0; i < qty; i++) {
                u16 v = (u16)((g_rx[7 + i*2] << 8) | g_rx[8 + i*2]);
                Modbus_WriteReg(start + i, v);
            }
            g_tx[0] = g_slave_addr; g_tx[1] = 0x10;
            g_tx[2] = g_rx[2]; g_tx[3] = g_rx[3];
            g_tx[4] = g_rx[4]; g_tx[5] = g_rx[5];
            crc = CRC16(g_tx, 6);
            g_tx[6] = (u8)(crc & 0xFF); g_tx[7] = (u8)(crc >> 8);
            UART1_SendBuf(g_tx, 8);
            break;

        default:
            send_exception(func, 0x01);      /* 非法功能码 */
            break;
    }
    g_busy = 0;
    g_rx_len = 0;
}

/* ----------------------------------------------------------------------------
 * Modbus_Poll：主循环里唯一的后台任务
 *   看到 g_frame_ready 就取一帧来解析；没有帧时空转，CPU 其余时间被中断占用。
 * ---------------------------------------------------------------------------- */
void Modbus_Poll(void)
{
    if (g_frame_ready) {
        g_frame_ready = 0;
        handle_frame();
    }
}
