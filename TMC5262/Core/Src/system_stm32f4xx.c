/**
  ******************************************************************************
  * @file    system_stm32f4xx.c
  * @brief   Minimal system init for STM32F407.
  *          Runs from the internal HSI (16 MHz), PLL'd up to 168 MHz, so the
  *          project works on any board without depending on the exact HSE
  *          crystal value.  Switch to HSE by editing PLLSRC / PLLM below.
  *
  *          Clock tree:
  *            HSI 16 MHz / 16 (PLLM) * 336 (PLLN) / 2 (PLLP) = 168 MHz SYSCLK
  *            AHB  = 168 MHz
  *            APB1 = 42  MHz (timer clock = 84 MHz)
  *            APB2 = 84  MHz (timer clock = 84 MHz)
  ******************************************************************************
  */
#include "stm32f4xx.h"

uint32_t SystemCoreClock = 168000000U;

/**
  * @brief  Setup the microcontroller system (called from Reset_Handler before
  *         __main).  Configures FPU, vector table, flash wait states and PLL.
  */
void SystemInit(void)
{
    /* Enable FPU (full access to CP10/CP11). */
    SCB_CPACR |= (SCB_CPACR_CP10_FULL | SCB_CPACR_CP11_FULL);
    core_dsb();
    core_isb();

    /* Vector table located in flash. */
    SCB_VTOR = 0x08000000UL;

    /* Reset clock configuration register. */
    RCC->CFGR = 0x00000000U;

    /* Flash: 5 wait states @ 168 MHz, prefetch + instruction/data caches on. */
    FLASH->ACR = FLASH_ACR_LATENCY_5WS | FLASH_ACR_PRFTEN |
                 FLASH_ACR_ICEN | FLASH_ACR_DCEN;

    /* Enable HSI. */
    RCC->CR |= RCC_CR_HSION;
    while ((RCC->CR & RCC_CR_HSIRDY) == 0U) { }

    /* Configure PLL: HSI / 16 * 336 / 2 = 168 MHz. */
    RCC->PLLCFGR = (16U  << 0) |   /* PLLM = 16    */
                   (336U << 6) |   /* PLLN = 336   */
                   (0U   << 16) |  /* PLLP = /2    */
                   (7U   << 24) |  /* PLLQ = 48 MHz for USB */
                   RCC_PLLCFGR_PLLSRC_HSI;

    /* Enable PLL and wait for lock. */
    RCC->CR |= RCC_CR_PLLON;
    while ((RCC->CR & RCC_CR_PLLRDY) == 0U) { }

    /* Set AHB / APB prescalers before switching to PLL:
     *   HPRE  = /1  (168 MHz)
     *   PPRE1 = /4  (42 MHz) -> APB1 timers run at 84 MHz
     *   PPRE2 = /2  (84 MHz)
     */
    RCC->CFGR = RCC_CFGR_HPRE_DIV1 | RCC_CFGR_PPRE1_DIV4 | RCC_CFGR_PPRE2_DIV2;

    /* Select PLL as system clock. */
    RCC->CFGR |= RCC_CFGR_SW_PLL;
    while ((RCC->CFGR & RCC_CFGR_SWS_PLL) != RCC_CFGR_SWS_PLL) { }
}
