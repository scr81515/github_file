/**
  ******************************************************************************
  * @file    core.h
  * @brief   Minimal Cortex-M4 core register access (no CMSIS dependency).
  *          C90-safe: uses macros only (no `inline`, no mixed declarations).
  ******************************************************************************
  */
#ifndef __CORE_H
#define __CORE_H

#include <stdint.h>

/* ----------------------------- SysTick ------------------------------------ */
#define SYSTICK_CTRL   (*(volatile uint32_t *)(0xE000E010UL))
#define SYSTICK_LOAD   (*(volatile uint32_t *)(0xE000E014UL))
#define SYSTICK_VAL    (*(volatile uint32_t *)(0xE000E018UL))

#define SYSTICK_ENABLE       (1UL << 0)
#define SYSTICK_TICKINT      (1UL << 1)
#define SYSTICK_CLKSOURCE    (1UL << 2)   /* 1 = processor clock */
#define SYSTICK_COUNTFLAG    (1UL << 16)

/* ----------------------------- NVIC --------------------------------------- */
#define NVIC_ISER   ((volatile uint32_t *)(0xE000E100UL))
#define NVIC_ICER   ((volatile uint32_t *)(0xE000E180UL))
#define NVIC_IPR    ((volatile uint8_t  *)(0xE000E400UL))  /* byte-accessible */

#define nvic_enable_irq(irqn)   (NVIC_ISER[(irqn) >> 5] = (1UL << ((irqn) & 0x1FU)))
#define nvic_disable_irq(irqn)  (NVIC_ICER[(irqn) >> 5] = (1UL << ((irqn) & 0x1FU)))
#define nvic_set_priority(irqn, prio) (NVIC_IPR[(irqn)] = (uint8_t)((prio) << 4))

/* ----------------------------- SCB ---------------------------------------- */
#define SCB_VTOR    (*(volatile uint32_t *)(0xE000ED08UL))
#define SCB_CPACR   (*(volatile uint32_t *)(0xE000ED88UL))

#define SCB_CPACR_CP10_FULL   (3UL << 20)
#define SCB_CPACR_CP11_FULL   (3UL << 22)

/* ----------------------- Core / barrier intrinsics ------------------------- */
/* AC6 (armclang) supports GCC-style extended inline assembly. */
#define core_enable_irq()   __asm__ volatile ("cpsie i" ::: "memory")
#define core_disable_irq()  __asm__ volatile ("cpsid i" ::: "memory")
#define core_dsb()          __asm__ volatile ("dsb sy" ::: "memory")
#define core_isb()          __asm__ volatile ("isb sy" ::: "memory")
#define core_wfi()          __asm__ volatile ("wfi"     ::: "memory")
#define core_nop()          __asm__ volatile ("nop")

extern uint32_t SystemCoreClock;

#endif /* __CORE_H */
