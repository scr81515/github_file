/* intrins.h shim for SDCC syntax verification only.
 * Keil _nop_() -> SDCC: define as empty (timing is not verified here). */
#ifndef INTRINS_H
#define INTRINS_H
#define _nop_()  ((void)0)
#endif
