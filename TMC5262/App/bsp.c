/**
  ******************************************************************************
  * @file    bsp.c
  * @brief   板级支持：时钟由 SystemInit 准备好，这里初始化 GPIO 与外设、
  *          SysTick 毫秒计时、SPI、编码器、Step/Dir 以及一个精简的调试串口。
  ******************************************************************************
  */
#include "bsp.h"

/* --------------------------- 引脚定义 -------------------------------------- */
#define TMC_CS_PORT     GPIOA
#define TMC_CS_PIN      4        /* TMC5262 片选 CS */

#define EN_PORT         GPIOC
#define EN_PIN          8        /* 驱动使能 DRV_EN */

#define DIR_PORT        GPIOC
#define DIR_PIN         7        /* 外部方向 DIR */

/* --------------------------- SysTick 计时 ----------------------------------- */
static volatile uint32_t g_tick_ms = 0;

/* SysTick 中断：每 1 ms 加一。 */
void SysTick_Handler(void)
{
    g_tick_ms++;
}

uint32_t BSP_GetTickMs(void)
{
    return g_tick_ms;
}

static void BSP_SysTickInit(void)
{
    SYSTICK_LOAD = (SystemCoreClock / 1000U) - 1U;
    SYSTICK_VAL  = 0U;
    SYSTICK_CTRL = SYSTICK_ENABLE | SYSTICK_TICKINT | SYSTICK_CLKSOURCE;
}

void BSP_DelayMs(uint32_t ms)
{
    uint32_t start = g_tick_ms;
    while ((g_tick_ms - start) < ms) { }
}

/* --------------------------- 调试串口 -------------------------------------- */
static void BSP_UartInit(void)
{
    RCC->APB1ENR |= RCC_APB1ENR_USART2EN;    /* 打开 USART2 时钟 */

    /* PA2 -> USART2_TX, PA3 -> USART2_RX，复用功能 AF7 */
    GPIOA->MODER  &= ~((0x3U << (2U * 2U)) | (0x3U << (3U * 2U)));
    GPIOA->MODER  |=  ((GPIO_MODE_AF << (2U * 2U)) | (GPIO_MODE_AF << (3U * 2U)));
    GPIOA->AFRL   &= ~((0xFU << (4U * 2U)) | (0xFU << (4U * 3U)));
    GPIOA->AFRL   |=  ((0x07U << (4U * 2U)) | (0x07U << (4U * 3U)));

    /* 42 MHz APB1 / 115200 = 364.58 -> BRR 整数 364，小数 9 */
    USART2->BRR = (364U << 4) | 9U;
    USART2->CR1 = USART_CR1_UE | USART_CR1_TE | USART_CR1_RE;   /* 使能 + 收发 */
}

static void BSP_UartSend(uint8_t c)
{
    while ((USART2->SR & USART_SR_TXE) == 0U) { }   /* 等待发送缓冲为空 */
    USART2->DR = c;
}

/* 串口是否有待接收字节。 */
int BSP_UartRxAvailable(void)
{
    return ((USART2->SR & USART_SR_RXNE) != 0U) ? 1 : 0;
}

/* 读取一个接收字节（调用前需确认有数据）。 */
uint8_t BSP_UartGetChar(void)
{
    return (uint8_t)(USART2->DR & 0xFFU);
}

void BSP_Debug_Print(const char *s)
{
    while (*s) { BSP_UartSend((uint8_t)*s++); }
}

static void BSP_UartSendHex(uint8_t nibble)
{
    nibble &= 0x0F;
    if (nibble < 10) { BSP_UartSend((uint8_t)('0' + nibble)); }
    else             { BSP_UartSend((uint8_t)('A' + nibble - 10)); }
}

void BSP_Debug_PrintHex(uint32_t v)
{
    int i;
    BSP_UartSend('0');
    BSP_UartSend('x');
    for (i = 7; i >= 0; i--) { BSP_UartSendHex((uint8_t)(v >> (i * 4))); }
}

void BSP_Debug_PrintInt(int32_t v)
{
    char buf[12];
    int  i = 0, j;
    uint32_t u;

    if (v < 0) { BSP_UartSend('-'); u = (uint32_t)(-v); }
    else       { u = (uint32_t)v; }

    do { buf[i++] = (char)('0' + (u % 10)); u /= 10; } while (u && (i < 11));
    for (j = i - 1; j >= 0; j--) { BSP_UartSend((uint8_t)buf[j]); }
}

/* --------------------------- SPI ------------------------------------------- */
/* 片选拉低/拉高（软件片选）。 */
void BSP_SPI_CS_Low(void)  { TMC_CS_PORT->BSRR = (1UL << (TMC_CS_PIN + 16)); }
void BSP_SPI_CS_High(void) { TMC_CS_PORT->BSRR = (1UL <<  TMC_CS_PIN); }

static void BSP_SpiInit(void)
{
    RCC->APB2ENR |= RCC_APB2ENR_SPI1EN;    /* 打开 SPI1 时钟 */

    /* PA5=SCK, PA6=MISO, PA7=MOSI -> AF5，高速 */
    GPIOA->MODER   &= ~((0x3U << (5U * 2U)) | (0x3U << (6U * 2U)) | (0x3U << (7U * 2U)));
    GPIOA->MODER   |=  ((GPIO_MODE_AF << (5U * 2U)) | (GPIO_MODE_AF << (6U * 2U)) | (GPIO_MODE_AF << (7U * 2U)));
    GPIOA->AFRL    &= ~((0xFU << (4U * 5U)) | (0xFU << (4U * 6U)) | (0xFU << (4U * 7U)));
    GPIOA->AFRL    |=  ((0x05U << (4U * 5U)) | (0x05U << (4U * 6U)) | (0x05U << (4U * 7U)));
    GPIOA->OSPEEDR |=  ((GPIO_SPEED_VHIGH << (5U * 2U)) | (GPIO_SPEED_VHIGH << (6U * 2U)) | (GPIO_SPEED_VHIGH << (7U * 2U)));

    /* CS(PA4) 推挽输出，空闲高电平 */
    TMC_CS_PORT->MODER   |= (GPIO_MODE_OUT << (TMC_CS_PIN * 2U));
    TMC_CS_PORT->OSPEEDR |= (GPIO_SPEED_VHIGH << (TMC_CS_PIN * 2U));
    BSP_SPI_CS_High();

    /* 主机、模式 3（CPOL=1,CPHA=1）、8 位、/32 -> 2.625 MHz、软件从机管理 */
    SPI1->CR1 = SPI_CR1_MSTR | SPI_CR1_CPOL | SPI_CR1_CPHA | SPI_CR1_BR_DIV32 | SPI_CR1_SSM | SPI_CR1_SSI;
    SPI1->CR1 |= SPI_CR1_SPE;
}

/* 全双工 SPI 传输 len 字节（tx 可为空，rx 可为空）。 */
void BSP_SPI_Transfer(uint8_t *tx, uint8_t *rx, uint16_t len)
{
    uint16_t i;
    uint8_t d;

    for (i = 0; i < len; i++)
    {
        while ((SPI1->SR & SPI_SR_TXE) == 0U) { }          /* 等待发送空 */
        SPI1->DR = (tx != 0) ? tx[i] : 0xFFU;              /* 发一字节 */

        while ((SPI1->SR & SPI_SR_RXNE) == 0U) { }         /* 等待接收满 */
        d = (uint8_t)SPI1->DR;                              /* 读一字节 */
        if (rx != 0) { rx[i] = d; }
    }
}

/* --------------------------- 编码器（TIM2） -------------------------------- */
static void BSP_EncoderInit(void)
{
    RCC->APB1ENR |= RCC_APB1ENR_TIM2EN;    /* 打开 TIM2 时钟 */

    /* PA0/PA1 -> TIM2_CH1/CH2，AF1，上拉 */
    GPIOA->MODER &= ~((0x3U << (0U * 2U)) | (0x3U << (1U * 2U)));
    GPIOA->MODER |=  ((GPIO_MODE_AF << (0U * 2U)) | (GPIO_MODE_AF << (1U * 2U)));
    GPIOA->AFRL  &= ~((0xFU << (4U * 0U)) | (0xFU << (4U * 1U)));
    GPIOA->AFRL  |=  ((0x01U << (4U * 0U)) | (0x01U << (4U * 1U)));
    GPIOA->PUPDR |=  ((GPIO_PULLUP << (0U * 2U)) | (GPIO_PULLUP << (1U * 2U)));

    TIM2->PSC   = 0;
    TIM2->ARR   = 0xFFFFFFFFU;               /* 32 位位置计数器 */
    TIM2->CCMR1 = TIM_CCMR1_CC1S_TI1 | TIM_CCMR1_CC2S_TI2;
    TIM2->CCER  = 0;                         /* 两通道不反相 */
    TIM2->SMCR  = TIM_SMCR_SMS_ENC3;         /* 编码器模式 3（4 倍频） */
    TIM2->CR1   = TIM_CR1_CEN;               /* 启动计数 */
}

int32_t BSP_Encoder_GetPosition(void)
{
    return (int32_t)TIM2->CNT;
}

void BSP_Encoder_SetPosition(int32_t pos)
{
    TIM2->CNT = (uint32_t)pos;
}

/* --------------------------- Step/Dir（TIM3） ------------------------------- */
static void BSP_StepDirInit(void)
{
    RCC->APB1ENR |= RCC_APB1ENR_TIM3EN;    /* 打开 TIM3 时钟 */

    /* PC6 -> TIM3_CH1（STEP），AF2，上拉 */
    GPIOC->MODER &= ~(0x3U << (6U * 2U));
    GPIOC->MODER |=  (GPIO_MODE_AF << (6U * 2U));
    GPIOC->AFRL  &= ~(0xFU << (4U * 6U));
    GPIOC->AFRL  |=  (0x02U << (4U * 6U));
    GPIOC->PUPDR |=  (GPIO_PULLUP << (6U * 2U));

    /* PC7 -> DIR，普通输入，上拉 */
    GPIOC->MODER &= ~(0x3U << (DIR_PIN * 2U));
    GPIOC->PUPDR |=  (GPIO_PULLUP << (DIR_PIN * 2U));

    /* 对 TI1 上升沿计数（外部时钟模式 1）。 */
    TIM3->PSC   = 0;
    TIM3->ARR   = 0xFFFFU;
    TIM3->CCMR1 = TIM_CCMR1_CC1S_TI1 | TIM_CCMR1_IC1F_DTS32;   /* 滤波 */
    TIM3->CCER  = 0;                                            /* 上升沿 */
    TIM3->SMCR  = TIM_SMCR_SMS_EXTCLK | TIM_SMCR_TS_TI1FP1;
    TIM3->CR1   = TIM_CR1_CEN;
}

uint32_t BSP_Step_GetRaw(void)
{
    return (uint32_t)TIM3->CNT;
}

void BSP_Step_Reset(void)
{
    TIM3->CNT = 0U;
}

int BSP_Dir_Get(void)
{
    return ((DIR_PORT->IDR & (1UL << DIR_PIN)) != 0U) ? 1 : 0;
}

/* --------------------------- 驱动使能 -------------------------------------- */
void BSP_DriverEnable(uint8_t en)
{
    if (en) { EN_PORT->BSRR = (1UL << EN_PIN); }        /* 高电平使能 */
    else    { EN_PORT->BSRR = (1UL << (EN_PIN + 16)); } /* 低电平关闭 */
}

/* --------------------------- 初始化 ---------------------------------------- */
void BSP_Init(void)
{
    /* 打开 GPIOA / GPIOC 时钟 */
    RCC->AHB1ENR |= RCC_AHB1ENR_GPIOAEN | RCC_AHB1ENR_GPIOCEN;

    /* EN(PC8) 输出，默认关闭驱动 */
    EN_PORT->MODER |= (GPIO_MODE_OUT << (EN_PIN * 2U));
    BSP_DriverEnable(0);

    BSP_SysTickInit();
    BSP_UartInit();
    BSP_SpiInit();
    BSP_EncoderInit();
    BSP_StepDirInit();
}
