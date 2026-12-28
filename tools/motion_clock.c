// Copyright (C) MMVIII - MMXXVI Execute Software. All rights reserved.
#define _POSIX_C_SOURCE 200809L
#include <stdint.h>
#include <time.h>

// Host scalar ABI for a Linux-only measurement process.
int64_t motion_clock_ns(int64_t cpu) {
    struct timespec t;
    if (clock_gettime(cpu ? CLOCK_THREAD_CPUTIME_ID : CLOCK_MONOTONIC_RAW, &t)) return -1;
    return (int64_t)t.tv_sec * INT64_C(1000000000) + t.tv_nsec;
}

int64_t motion_batch_pairs(void) {
    return MOTION_PAIRS;
}
