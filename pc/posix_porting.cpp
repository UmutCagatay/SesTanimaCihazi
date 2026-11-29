// Edge Impulse SDK icin Linux (bilgisayar) "porting" katmani: yazdirma, bellek, zaman.
#include "edge-impulse-sdk/porting/ei_classifier_porting.h"
#include <stdio.h>
#include <stdarg.h>
#include <stdlib.h>
#include <time.h>
EI_IMPULSE_ERROR ei_run_impulse_check_canceled() { return EI_IMPULSE_OK; }
EI_IMPULSE_ERROR ei_sleep(int32_t) { return EI_IMPULSE_OK; }
static uint64_t simdi_us() { timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (uint64_t)t.tv_sec * 1000000ULL + t.tv_nsec / 1000; }
uint64_t ei_read_timer_ms() { return simdi_us() / 1000; }
uint64_t ei_read_timer_us() { return simdi_us(); }
void ei_serial_set_baudrate(int) {}
void ei_putchar(char c) { fputc(c, stdout); }
char ei_getchar() { return 0; }
void ei_printf(const char *format, ...) { va_list a; va_start(a, format); vprintf(format, a); va_end(a); }
void ei_printf_float(float f) { printf("%f", f); }
void *ei_malloc(size_t n) { return malloc(n); }
void *ei_calloc(size_t n, size_t s) { return calloc(n, s); }
void ei_free(void *p) { free(p); }
extern "C" void DebugLog(const char *s) { fputs(s, stderr); }
