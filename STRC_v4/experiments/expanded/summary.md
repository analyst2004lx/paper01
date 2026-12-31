# Expanded STRC matrix

## E1 miss

| instance | n | C1 pass | mean Cl | mean seeds |
|---|---:|---:|---:|---:|
| `example_3x3x2` | 10 | 10/10 | 15.1 | 5.8 |
| `congested_8x4x4` | 10 | 10/10 | 57.3 | 18.6 |
| `S8x4x4_high` | 10 | 10/10 | 92.5 | 14.7 |
| `S8x4x4_funnel` | 10 | 10/10 | 91.7 | 14.8 |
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
| `congested_8x4x4` | 0.10 | 100% | 6.7 | 126.0 | 320× |
| `congested_8x4x4` | 0.25 | 100% | 8.0 | 144.0 | 272× |
| `congested_8x4x4` | 0.50 | 100% | 8.8 | 152.6 | 252× |
| `congested_8x4x4` | 0.75 | 100% | 9.9 | 157.7 | 225× |
| `congested_8x4x4` | 1.00 | 100% | 11.0 | 168.6 | 199× |
| `example_3x3x2` | 0.10 | 100% | 1.5 | 44.8 | 1539× |
| `example_3x3x2` | 0.25 | 100% | 1.8 | 46.9 | 1109× |
| `example_3x3x2` | 0.50 | 100% | 2.0 | 47.9 | 996× |
| `example_3x3x2` | 0.75 | 100% | 2.2 | 49.6 | 946× |
| `example_3x3x2` | 1.00 | 100% | 2.2 | 50.8 | 930× |

## E5 budgets

| instance | budget | R0 Cmax | R2 Cmax | R2 ms |
|---|---:|---:|---:|---:|
| `congested_8x4x4` | 0.2 | 179.2 | 209.6 | 8.0 |
| `congested_8x4x4` | 1 | 166.9 | 209.6 | 8.0 |
| `congested_8x4x4` | 2 | 155.8 | 209.6 | 8.0 |
| `example_3x3x2` | 0.2 | 53.2 | 71.5 | 2.2 |
| `example_3x3x2` | 1 | 53.2 | 71.5 | 2.2 |
| `example_3x3x2` | 2 | 53.2 | 71.5 | 2.2 |

## E6 disturbance type x boundary

| type | class | n | R1 empty | mean T_impact | mean |R1| | mean |Cl| | mean Cl/alive | R2 covers R1 |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `corridor_block` | B | 50 | 50/50 | 0.0 | 0.0 | 69.2 | 0.909 | 50/50 |
  repair `corridor_block`: R2 feas 50/50
| `corridor_slowdown` | B | 50 | 50/50 | 0.0 | 0.0 | 66.8 | 0.875 | 50/50 |
  repair `corridor_slowdown`: R2 feas 50/50
| `agv_breakdown` | A | 50 | 0/50 | 10.8 | 44.9 | 66.0 | 0.875 | 50/50 |
  repair `agv_breakdown`: R2 feas 50/50
| `ra_failure` | A | 50 | 0/50 | 13.8 | 51.7 | 69.9 | 0.930 | 50/50 |
  repair `ra_failure`: R2 feas 50/50
