/**
  ******************************************************************************
  * @file    main.c
  * @brief   STM32F407 + TMC5262 闭环步进驱动例程主程序。
  *
  * 程序功能说明：
  *  1. 通过 SPI1 配置 TMC5262（电流环、微步、StealthChop 共振抑制、PWM 调制、
  *     编码器 A/B 接口）。
  *  2. TIM2 对编码器 A/B 做正交解码（4 倍频），得到电机实际位置。
  *  3. TIM3 对外部 Step 脉冲计数，PC7 读取 Dir 方向信号。
  *  4. 以 1 kHz 固定周期运行“位置环 → 速度环 → FOC dq 电流环”级联闭环，
  *     并把算出的电流幅值写入 TMC5262 的 IRUN（芯片内部 chopper 电流环）。
  *  5. 串口可实时设置“运行速度”和“脉冲个数”：
  *        V<pps>   设置速度（脉冲/秒），例如 V20000
  *        P<+/-n>  按当前速度相对移动 n 个脉冲，例如 P1000 / P-1000
  *        A<pos>   移动到绝对位置（脉冲）
  *        X        停止当前运动
  *        ?        显示帮助
  *   注：脉冲 = 微步，64 细分下 1 圈 = 12800 脉冲。
  *
  * 串口参数：USART2，115200-8-N-1（PA2 = TX，PA3 = RX）。
  ******************************************************************************
  */
#include "bsp.h"
#include "tmc5262.h"
#include "control.h"

/* 串口命令行接收缓冲区（一条命令最长 31 个字符） */
static char    rx_line[32];
static uint8_t rx_idx = 0;

/* 极简“字符串转有符号整数”，避免引入 <stdio.h>。 */
static long Atoi(const char *s)
{
    long v = 0;
    int  neg = 0;

    while (*s == ' ' || *s == '\t') { s++; }   /* 跳过前导空白 */
    if (*s == '-') { neg = 1; s++; }           /* 负数 */
    else if (*s == '+') { s++; }               /* 正号 */
    while (*s >= '0' && *s <= '9') { v = v * 10 + (long)(*s - '0'); s++; }
    return neg ? -v : v;
}

/* 解析并执行一条串口命令。 */
static void Cmd_Handle(char *line)
{
    char c = line[0];

    switch (c)
    {
    case 'V':
    case 'v':
    case 'S':
    case 's':
        /* 设置运行速度（脉冲/秒） */
        CONTROL_SetSpeed((int32_t)Atoi(line + 1));
        BSP_Debug_Print("speed=");
        BSP_Debug_PrintInt(CONTROL_GetSpeed());
        BSP_Debug_Print(" pps\r\n");
        break;

    case 'P':
    case 'p':
        /* 相对当前位置移动 N 个脉冲（符号决定方向） */
        CONTROL_MoveRelative((int32_t)Atoi(line + 1));
        BSP_Debug_Print("move started\r\n");
        break;

    case 'A':
    case 'a':
        /* 移动到绝对编码器位置 */
        CONTROL_MoveAbsolute((int32_t)Atoi(line + 1));
        BSP_Debug_Print("absolute move started\r\n");
        break;

    case 'X':
    case 'x':
        /* 停止当前运动（保持位置） */
        CONTROL_Stop();
        BSP_Debug_Print("stopped\r\n");
        break;

    case '?':
    case 'h':
    case 'H':
    default:
        /* 打印帮助 */
        BSP_Debug_Print("V<pps> speed | P<+/-pulses> move | A<pos> abs | X stop | ? help (12800 pulses/rev)\r\n");
        break;
    }
}

/* 轮询串口接收，凑满一行（以回车/换行结尾）后交给 Cmd_Handle。 */
static void Cmd_Poll(void)
{
    uint8_t ch;

    while (BSP_UartRxAvailable())
    {
        ch = BSP_UartGetChar();
        if (ch == '\r' || ch == '\n')
        {
            if (rx_idx > 0)
            {
                rx_line[rx_idx] = '\0';
                Cmd_Handle(rx_line);
                rx_idx = 0;
            }
        }
        else if (rx_idx < (uint8_t)(sizeof(rx_line) - 1U))
        {
            rx_line[rx_idx++] = (char)ch;
        }
    }
}

int main(void)
{
    CONTROL_Config_t ccfg;
    uint32_t last;

    /* 初始化板级外设（GPIO/SPI/编码器/Step-Dir/串口/SysTick）。 */
    BSP_Init();

    BSP_Debug_Print("\r\n--- TMC5262 F407 closed-loop driver ---\r\n");
    BSP_Debug_Print("V<pps> speed | P<+/-pulses> move | A<pos> abs | X stop | ? help\r\n");
    BSP_Debug_Print("(pulse = microstep, 12800 pulses = 1 rev)\r\n");

    /* 配置并使能 TMC5262 驱动芯片。 */
    TMC5262_Init(0);          /* 使用默认配置（见 tmc5262.c） */
    TMC5262_Enable(1);        /* toff = 4，使能输出 */
    BSP_DriverEnable(1);      /* 硬件使能（PC8，高有效） */

    /* 初始化闭环控制器（位置/速度/FOC 电流环）。 */
    CONTROL_GetDefaultConfig(&ccfg);
    CONTROL_Init(&ccfg);

    last = BSP_GetTickMs();

    /* 主循环：1 kHz 控制环 + 串口命令解析。 */
    while (1)
    {
        if ((BSP_GetTickMs() - last) >= 1U)
        {
            last = BSP_GetTickMs();
            CONTROL_Run();    /* 执行一次闭环控制 */
        }
        Cmd_Poll();           /* 处理串口命令 */
    }
}
