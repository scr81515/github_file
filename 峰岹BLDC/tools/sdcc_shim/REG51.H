/* REG51.H shim for SDCC verification only.
 * The translated copy already uses __sfr/__sbit/__bit syntax. This just
 * exposes the standard 8051 SFRs (P0-P3, TMOD, TCON, IE, SCON, ...) that the
 * firmware expects from Keil's REG51.H.
 */
#ifndef REG51_H
#define REG51_H
#include <8051.h>
#endif
