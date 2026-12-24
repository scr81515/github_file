/**
  ******************************************************************************
  * @file    stm32f4xx.h
  * @brief   Compact STM32F407 device header.
  *          Only the peripherals used by this project are defined
  *          (RCC, GPIO, SPI1, TIM2/TIM3, USART2, EXTI, SYSCFG, FLASH, NVIC).
  *          This keeps the project self-contained (no STM32F4xx CMSIS pack
  *          is required to compile). Register offsets follow RM0090.
  ******************************************************************************
  */
#ifndef __STM32F4XX_H
#define __STM32F4XX_H

#include "core.h"

#ifdef __cplusplus
extern "C" {
#endif

/* --------------------------- Base addresses ------------------------------- */
#define PERIPH_BASE           0x40000000UL
#define APB1PERIPH_BASE       PERIPH_BASE
#define APB2PERIPH_BASE       (PERIPH_BASE + 0x00010000UL)
#define AHB1PERIPH_BASE       (PERIPH_BASE + 0x00020000UL)

#define GPIOA_BASE            (AHB1PERIPH_BASE + 0x0000UL)
#define GPIOB_BASE            (AHB1PERIPH_BASE + 0x0400UL)
#define GPIOC_BASE            (AHB1PERIPH_BASE + 0x0800UL)
#define GPIOD_BASE            (AHB1PERIPH_BASE + 0x0C00UL)
#define GPIOE_BASE            (AHB1PERIPH_BASE + 0x1000UL)
#define RCC_BASE              (AHB1PERIPH_BASE + 0x3800UL)
#define FLASH_R_BASE          (AHB1PERIPH_BASE + 0x3C00UL)
#define SYSCFG_BASE           (APB2PERIPH_BASE + 0x3800UL)
#define EXTI_BASE             (APB2PERIPH_BASE + 0x3C00UL)

#define TIM2_BASE             (APB1PERIPH_BASE + 0x0000UL)
#define TIM3_BASE             (APB1PERIPH_BASE + 0x0400UL)
#define TIM4_BASE             (APB1PERIPH_BASE + 0x0800UL)
#define USART2_BASE           (APB1PERIPH_BASE + 0x4400UL)
#define SPI1_BASE             (APB2PERIPH_BASE + 0x3000UL)

/* ------------------------------ GPIO -------------------------------------- */
typedef struct
{
    volatile uint32_t MODER;    /* 0x00 */
    volatile uint32_t OTYPER;   /* 0x04 */
    volatile uint32_t OSPEEDR;  /* 0x08 */
    volatile uint32_t PUPDR;    /* 0x0C */
    volatile uint32_t IDR;      /* 0x10 */
    volatile uint32_t ODR;      /* 0x14 */
    volatile uint32_t BSRR;     /* 0x18 */
    volatile uint32_t LCKR;     /* 0x1C */
    volatile uint32_t AFRL;     /* 0x20 */
    volatile uint32_t AFRH;     /* 0x24 */
} GPIO_TypeDef;

#define GPIOA   ((GPIO_TypeDef *)GPIOA_BASE)
#define GPIOB   ((GPIO_TypeDef *)GPIOB_BASE)
#define GPIOC   ((GPIO_TypeDef *)GPIOC_BASE)
#define GPIOD   ((GPIO_TypeDef *)GPIOD_BASE)
#define GPIOE   ((GPIO_TypeDef *)GPIOE_BASE)

/* GPIO MODER values */
#define GPIO_MODE_IN        0x00U
#define GPIO_MODE_OUT       0x01U
#define GPIO_MODE_AF        0x02U
#define GPIO_MODE_ANALOG    0x03U
/* GPIO OSPEEDR */
#define GPIO_SPEED_LOW      0x00U
#define GPIO_SPEED_MED      0x01U
#define GPIO_SPEED_HIGH     0x02U
#define GPIO_SPEED_VHIGH    0x03U
/* GPIO PUPDR */
#define GPIO_NOPULL         0x00U
#define GPIO_PULLUP         0x01U
#define GPIO_PULLDOWN       0x02U

/* ------------------------------ RCC --------------------------------------- */
typedef struct
{
    volatile uint32_t CR;         /* 0x00 */
    volatile uint32_t PLLCFGR;    /* 0x04 */
    volatile uint32_t CFGR;       /* 0x08 */
    volatile uint32_t CIR;        /* 0x0C */
    volatile uint32_t AHB1RSTR;   /* 0x10 */
    volatile uint32_t AHB2RSTR;   /* 0x14 */
    volatile uint32_t AHB3RSTR;   /* 0x18 */
    uint32_t          RESERVED0;  /* 0x1C */
    volatile uint32_t APB1RSTR;   /* 0x20 */
    volatile uint32_t APB2RSTR;   /* 0x24 */
    uint32_t          RESERVED1[2];
    volatile uint32_t AHB1ENR;    /* 0x30 */
    volatile uint32_t AHB2ENR;    /* 0x34 */
    volatile uint32_t AHB3ENR;    /* 0x38 */
    uint32_t          RESERVED2;  /* 0x3C */
    volatile uint32_t APB1ENR;    /* 0x40 */
    volatile uint32_t APB2ENR;    /* 0x44 */
} RCC_TypeDef;

#define RCC     ((RCC_TypeDef *)RCC_BASE)

/* RCC CR */
#define RCC_CR_HSION          (1UL << 0)
#define RCC_CR_HSIRDY         (1UL << 1)
#define RCC_CR_HSEON          (1UL << 16)
#define RCC_CR_HSERDY         (1UL << 17)
#define RCC_CR_PLLON          (1UL << 24)
#define RCC_CR_PLLRDY         (1UL << 25)
/* RCC CFGR */
#define RCC_CFGR_SW_PLL       0x02U
#define RCC_CFGR_SWS_PLL      (0x02U << 2)
#define RCC_CFGR_HPRE_DIV1    0x00U
#define RCC_CFGR_PPRE1_DIV4   (0x05U << 10)
#define RCC_CFGR_PPRE2_DIV2   (0x04U << 13)
/* RCC PLLCFGR */
#define RCC_PLLCFGR_PLLSRC_HSI 0x00U
/* AHB1ENR */
#define RCC_AHB1ENR_GPIOAEN   (1UL << 0)
#define RCC_AHB1ENR_GPIOBEN   (1UL << 1)
#define RCC_AHB1ENR_GPIOCEN   (1UL << 2)
#define RCC_AHB1ENR_GPIODEN   (1UL << 3)
#define RCC_AHB1ENR_GPIOEEN   (1UL << 4)
/* APB1ENR */
#define RCC_APB1ENR_TIM2EN    (1UL << 0)
#define RCC_APB1ENR_TIM3EN    (1UL << 1)
#define RCC_APB1ENR_TIM4EN    (1UL << 2)
#define RCC_APB1ENR_USART2EN  (1UL << 17)
/* APB2ENR */
#define RCC_APB2ENR_SPI1EN    (1UL << 12)
#define RCC_APB2ENR_SYSCFGEN  (1UL << 14)

/* ------------------------------ FLASH -------------------------------------- */
typedef struct
{
    volatile uint32_t ACR;      /* 0x00 */
    volatile uint32_t KEYR;     /* 0x04 */
    volatile uint32_t OPTKEYR;  /* 0x08 */
    volatile uint32_t SR;       /* 0x0C */
    volatile uint32_t CR;       /* 0x10 */
    volatile uint32_t OPTCR;    /* 0x14 */
} FLASH_TypeDef;

#define FLASH   ((FLASH_TypeDef *)FLASH_R_BASE)

#define FLASH_ACR_LATENCY_5WS  (0x05U << 0)
#define FLASH_ACR_PRFTEN       (1UL << 8)
#define FLASH_ACR_ICEN         (1UL << 9)
#define FLASH_ACR_DCEN         (1UL << 10)

/* ------------------------------ SPI ---------------------------------------- */
typedef struct
{
    volatile uint32_t CR1;      /* 0x00 */
    volatile uint32_t CR2;      /* 0x04 */
    volatile uint32_t SR;       /* 0x08 */
    volatile uint32_t DR;       /* 0x0C */
    volatile uint32_t CRCPR;    /* 0x10 */
    volatile uint32_t RXCRCR;   /* 0x14 */
    volatile uint32_t TXCRCR;   /* 0x18 */
    volatile uint32_t I2SCFGR;  /* 0x1C */
    volatile uint32_t I2SPR;    /* 0x20 */
} SPI_TypeDef;

#define SPI1    ((SPI_TypeDef *)SPI1_BASE)

#define SPI_CR1_CPHA          (1UL << 0)
#define SPI_CR1_CPOL          (1UL << 1)
#define SPI_CR1_MSTR          (1UL << 2)
#define SPI_CR1_BR_DIV32      (0x04U << 3)
#define SPI_CR1_SPE           (1UL << 6)
#define SPI_CR1_SSI           (1UL << 8)
#define SPI_CR1_SSM           (1UL << 9)

#define SPI_SR_TXE            (1UL << 1)
#define SPI_SR_RXNE           (1UL << 0)

/* ------------------------------ TIM ---------------------------------------- */
typedef struct
{
    volatile uint32_t CR1;      /* 0x00 */
    volatile uint32_t CR2;      /* 0x04 */
    volatile uint32_t SMCR;     /* 0x08 */
    volatile uint32_t DIER;     /* 0x0C */
    volatile uint32_t SR;       /* 0x10 */
    volatile uint32_t EGR;      /* 0x14 */
    volatile uint32_t CCMR1;    /* 0x18 */
    volatile uint32_t CCMR2;    /* 0x1C */
    volatile uint32_t CCER;     /* 0x20 */
    volatile uint32_t CNT;      /* 0x24 */
    volatile uint32_t PSC;      /* 0x28 */
    volatile uint32_t ARR;      /* 0x2C */
    volatile uint32_t RCR;      /* 0x30 */
    volatile uint32_t CCR1;     /* 0x34 */
    volatile uint32_t CCR2;     /* 0x38 */
    volatile uint32_t CCR3;     /* 0x3C */
    volatile uint32_t CCR4;     /* 0x40 */
    volatile uint32_t BDTR;     /* 0x44 */
    volatile uint32_t DCR;      /* 0x48 */
    volatile uint32_t DMAR;     /* 0x4C */
    volatile uint32_t OR;       /* 0x50 */
} TIM_TypeDef;

#define TIM2    ((TIM_TypeDef *)TIM2_BASE)
#define TIM3    ((TIM_TypeDef *)TIM3_BASE)
#define TIM4    ((TIM_TypeDef *)TIM4_BASE)

#define TIM_CR1_CEN           (1UL << 0)

/* SMCR */
#define TIM_SMCR_SMS_ENC3     (0x03U << 0)  /* encoder mode 3 (both edges)  */
#define TIM_SMCR_SMS_EXTCLK   (0x07U << 0)  /* external clock mode 1        */
#define TIM_SMCR_TS_TI1FP1    (0x05U << 4)

/* CCMR1 (input mode) */
#define TIM_CCMR1_CC1S_TI1    (0x01U << 0)
#define TIM_CCMR1_CC2S_TI2    (0x01U << 8)
#define TIM_CCMR1_IC1F_DTS32  (0x03U << 4)

/* ------------------------------ USART -------------------------------------- */
typedef struct
{
    volatile uint32_t SR;       /* 0x00 */
    volatile uint32_t DR;       /* 0x04 */
    volatile uint32_t BRR;      /* 0x08 */
    volatile uint32_t CR1;      /* 0x0C */
    volatile uint32_t CR2;      /* 0x10 */
    volatile uint32_t CR3;      /* 0x14 */
    volatile uint32_t GTPR;     /* 0x18 */
} USART_TypeDef;

#define USART2  ((USART_TypeDef *)USART2_BASE)

#define USART_CR1_RE          (1UL << 2)
#define USART_CR1_TE          (1UL << 3)
#define USART_CR1_UE          (1UL << 13)
#define USART_SR_RXNE         (1UL << 5)
#define USART_SR_TXE          (1UL << 7)

/* ------------------------------ EXTI --------------------------------------- */
typedef struct
{
    volatile uint32_t IMR;      /* 0x00 */
    volatile uint32_t EMR;      /* 0x04 */
    volatile uint32_t RTSR;     /* 0x08 */
    volatile uint32_t FTSR;     /* 0x0C */
    volatile uint32_t SWIER;    /* 0x10 */
    volatile uint32_t PR;       /* 0x14 */
} EXTI_TypeDef;

#define EXTI    ((EXTI_TypeDef *)EXTI_BASE)

/* ------------------------------ SYSCFG ------------------------------------- */
typedef struct
{
    volatile uint32_t MEMRMP;   /* 0x00 */
    volatile uint32_t PMC;      /* 0x04 */
    volatile uint32_t EXTICR1;  /* 0x08 */
    volatile uint32_t EXTICR2;  /* 0x0C */
    volatile uint32_t EXTICR3;  /* 0x10 */
    volatile uint32_t EXTICR4;  /* 0x14 */
    uint32_t          RESERVED[2];
    volatile uint32_t CMPCR;    /* 0x20 */
} SYSCFG_TypeDef;

#define SYSCFG  ((SYSCFG_TypeDef *)SYSCFG_BASE)

/* ------------------------------ IRQ numbers -------------------------------- */
#define EXTI0_IRQn        6
#define TIM2_IRQn         28
#define TIM3_IRQn         29
#define TIM4_IRQn         30
#define SPI1_IRQn         35
#define USART2_IRQn       38

void SystemInit(void);

#ifdef __cplusplus
}
#endif

#endif /* __STM32F4XX_H */
