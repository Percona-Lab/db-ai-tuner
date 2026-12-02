# Page-fault calibration, zbench-v2 vs tuner-canary (2026-12-02)

zbench-v2: AMD EPYC 4245P (Zen 5), Ubuntu 26.04.1, kernel 7.0.0-44, Samsung PM9A3 NVMe. Canary: Xeon E3-1270 v6,
kernel 6.8, SATA SSD. Same method (`bench/v2/pfcal.c`, 2 GB of real sysbench-compressible pct-10 InnoDB pages,
random order, one access per page, page-cluster 0); means over rounds 2-3, mean / p99 in us.

| Fault served from | canary | zbench | faster |
|---|---|---|---|
| first touch (zero-fill minor fault) | 1.54 / 2.7 | 0.62 / 1.5 | 2.5x |
| resident page, cache miss (no fault) | 0.10 / 0.4 | 0.13 / 0.4 | - |
| zram lz4 | 5.24 / 44.0 | 2.39 / 4.2 | 2.2x (p99 10x) |
| zswap lz4 (shrinker off) | 5.70 / 7.3 | 2.50 / 4.5 | 2.3x |
| zram zstd | 10.96 / 49.3 | 4.95 / 7.2 | 2.2x |
| zswap zstd | 11.38 / 13.9 | 5.26 / 7.5 | 2.2x |
| disk: 4K random read QD1 (fio, idle) | 189 / 367 (SATA) | 73 / 80 (NVMe) | 2.6x |

On kernel 7.0 the zswap `zpool` parameter no longer exists (zsmalloc only); the script's write to it fails harmlessly.
