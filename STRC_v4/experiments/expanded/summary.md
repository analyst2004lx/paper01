# Expanded STRC matrix

## E1 miss

| instance | n | C1 pass | mean Cl | mean seeds |
|---|---:|---:|---:|---:|
| `example_3x3x2` | 10 | 10/10 | 15.1 | 5.8 |
| `congested_8x4x4` | 10 | 10/10 | 57.0 | 18.6 |
| `S8x4x4_high` | 10 | 10/10 | 92.1 | 14.7 |
| `S8x4x4_funnel` | 10 | 10/10 | 91.3 | 14.8 |
| `S8x4x4_mid` | 10 | 10/10 | 89.6 | 14.5 |

## E2 containment

| instance | E2a | E2b | feas |
|---|---:|---:|---:|
| `example_3x3x2` | 10/10 | 10/10 | 10/10 |
| `congested_8x4x4` | 10/10 | 10/10 | 10/10 |
| `S8x4x4_high` | 10/10 | 10/10 | 10/10 |
| `S8x4x4_funnel` | 10/10 | 10/10 | 10/10 |
| `S8x4x4_mid` | 10/10 | 10/10 | 10/10 |

## E3 boundary (no expand)

| instance | miss_B | R2 win | R1 feas | R2 feas |
|---|---:|---:|---:|---:|
| `example_3x3x2` | 10/10 | 10/10 | 0/10 | 10/10 |
| `congested_8x4x4` | 10/10 | 10/10 | 0/10 | 10/10 |
| `S8x4x4_high` | 10/10 | 10/10 | 0/10 | 10/10 |
| `S8x4x4_funnel` | 10/10 | 10/10 | 0/10 | 10/10 |
| `S8x4x4_mid` | 10/10 | 10/10 | 0/10 | 10/10 |

## Scale (STRC vs R0+)

| instance | φ | STRC feas | STRC ms | R0 Cmax | speedup |
|---|---:|---:|---:|---:|---:|
| `congested_8x4x4` | 0.10 | 100% | 7.0 | 126.0 | 309× |
| `congested_8x4x4` | 0.25 | 100% | 7.7 | 144.0 | 280× |
| `congested_8x4x4` | 0.50 | 100% | 8.6 | 152.6 | 254× |
| `congested_8x4x4` | 0.75 | 100% | 9.9 | 157.7 | 225× |
| `congested_8x4x4` | 1.00 | 100% | 11.4 | 168.6 | 193× |
| `example_3x3x2` | 0.10 | 100% | 1.5 | 44.8 | 1507× |
| `example_3x3x2` | 0.25 | 100% | 2.0 | 46.9 | 1038× |
| `example_3x3x2` | 0.50 | 100% | 2.1 | 47.9 | 978× |
| `example_3x3x2` | 0.75 | 100% | 2.1 | 49.6 | 948× |
| `example_3x3x2` | 1.00 | 100% | 2.3 | 50.8 | 892× |

## E5 budgets

| instance | budget | R0 Cmax | R2 Cmax | R2 ms |
|---|---:|---:|---:|---:|
| `congested_8x4x4` | 0.2 | 186.7 | 214.3 | 7.8 |
| `congested_8x4x4` | 1 | 175.3 | 214.3 | 7.8 |
| `congested_8x4x4` | 2 | 165.7 | 214.3 | 7.8 |
| `example_3x3x2` | 0.2 | 52.0 | 75.3 | 2.6 |
| `example_3x3x2` | 1 | 52.0 | 75.3 | 2.6 |
| `example_3x3x2` | 2 | 52.0 | 75.3 | 2.6 |

## E6 disturbance type x boundary

| type | class | n | R1 empty | mean T_impact | mean |R1| | mean |Cl| | mean Cl/alive | R2 covers R1 |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `corridor_block` | B | 50 | 50/50 | 0.0 | 0.0 | 69.0 | 0.907 | 50/50 |
  repair `corridor_block`: R2 feas 50/50
| `corridor_slowdown` | B | 50 | 50/50 | 0.0 | 0.0 | 66.4 | 0.870 | 50/50 |
  repair `corridor_slowdown`: R2 feas 50/50
| `agv_breakdown` | A | 50 | 0/50 | 6.9 | 33.7 | 65.0 | 0.859 | 50/50 |
  repair `agv_breakdown`: R2 feas 50/50
| `ra_failure` | A | 50 | 0/50 | 12.3 | 45.9 | 69.7 | 0.928 | 50/50 |
  repair `ra_failure`: R2 feas 50/50
