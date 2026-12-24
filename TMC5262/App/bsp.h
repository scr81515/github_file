/**
  ******************************************************************************
  * @file    bsp.h
  * @brief   STM32F407 + TMC5262 应用的板级支持包。
  *
  * 引脚映射（如与你的板子不符，请到 bsp.c 修改）：
  *   PA0  : 编码器 A          （TIM2_CH1，正交解码）
  *   PA1  : 编码器 B          （TIM2_CH2，正交解码）
  *   PA4  : TMC5262 /CS       （GPIO 输出）
  *   PA5  : SPI1 SCK
  *   PA6  : SPI1 MISO
  *   PA7  : SPI1 MOSI
  *   PC6  : 外部 STEP 输入    （TIM3_CH1，外部时钟模式）
  *   PC7  : 外部 DIR 输入     （GPIO 输入）
  *   PC8  : TMC5262 DRV_EN    （GPIO 输出，可选）
  *   PA2  : 调试串口 TX       （USART2，115200）
  *   PA3  : 调试串口 RX       （USART2，115200）
  ******************************************************************************
  */
#ifndef __BSP_H
#define __BSP_H

#include "stm32f4xx.h"
#include <stdint.h>

void     BSP_Init(void);          /* 板级初始化 */
void     BSP_DelayMs(uint32_t ms);
uint32_t BSP_GetTickMs(void);     /* 读取毫秒计时 */

void SysTick_Handler(void);       /* 毫秒计时中断 */

/* SPI（SPI1，模式 3，软件片选） */
void BSP_SPI_CS_Low(void);
void BSP_SPI_CS_High(void);
void BSP_SPI_Transfer(uint8_t *tx, uint8_t *rx, uint16_t len);

/* 编码器（TIM2 正交解码，32 位） */
int32_t  BSP_Encoder_GetPosition(void);
void     BSP_Encoder_SetPosition(int32_t pos);

/* 外部 Step/Dir（TIM3 外部时钟 + GPIO 方向） */
uint32_t BSP_Step_GetRaw(void);
void     BSP_Step_Reset(void);
int      BSP_Dir_Get(void);

/* 驱动使能引脚（高有效） */
void BSP_DriverEnable(uint8_t en);

/* 调试串口（USART2） */
void BSP_Debug_Print(const char *s);
void BSP_Debug_PrintHex(uint32_t v);
void BSP_Debug_PrintInt(int32_t v);
int     BSP_UartRxAvailable(void);   /* 是否有待接收字节 */
uint8_t BSP_UartGetChar(void);       /* 读取一个接收字节 */

#endif /* __BSP_H */
