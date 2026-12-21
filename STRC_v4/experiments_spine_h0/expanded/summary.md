# Expanded STRC matrix

## E1 miss

| instance | n | C1 pass | mean Cl | mean seeds |
|---|---:|---:|---:|---:|
| `example_3x3x2` | 10 | 10/10 | 19.1 | 5.9 |
| `congested_8x4x4` | 10 | 10/10 | 82.4 | 20.1 |
| `S8x4x4_high` | 10 | 10/10 | 118.9 | 16.3 |
| `S8x4x4_funnel` | 10 | 10/10 | 118.0 | 16.3 |
| `S8x4x4_mid` | 10 | 10/10 | 116.1 | 16.1 |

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
| `congested_8x4x4` | 0.10 | 100% | 9.4 | 132.7 | 234× |
| `congested_8x4x4` | 0.25 | 90% | 13.3 | 143.6 | 193× |
| `congested_8x4x4` | 0.50 | 90% | 15.4 | 153.0 | 166× |
| `congested_8x4x4` | 0.75 | 80% | 18.9 | 161.8 | 140× |
| `congested_8x4x4` | 1.00 | 80% | 21.3 | 168.1 | 131× |
| `example_3x3x2` | 0.10 | 100% | 1.6 | 45.8 | 1363× |
| `example_3x3x2` | 0.25 | 100% | 2.1 | 47.9 | 957× |
| `example_3x3x2` | 0.50 | 100% | 2.2 | 49.0 | 934× |
| `example_3x3x2` | 0.75 | 100% | 2.4 | 50.0 | 854× |
| `example_3x3x2` | 1.00 | 100% | 2.5 | 51.5 | 819× |

## E5 budgets

| instance | budget | R0 Cmax | R2 Cmax | R2 ms |
|---|---:|---:|---:|---:|
| `congested_8x4x4` | 0.2 | 190.3 | 216.0 | 10.3 |
| `congested_8x4x4` | 1 | 185.0 | 216.0 | 10.3 |
| `congested_8x4x4` | 2 | 173.7 | 216.0 | 10.3 |
| `example_3x3x2` | 0.2 | 53.7 | 77.7 | 2.4 |
| `example_3x3x2` | 1 | 53.7 | 77.7 | 2.4 |
| `example_3x3x2` | 2 | 53.7 | 77.7 | 2.4 |

## E6 disturbance type x boundary

| type | class | n | R1 empty | mean T_impact | mean |R1| | mean |Cl| | mean Cl/alive | R2 covers R1 |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `corridor_block` | B | 50 | 50/50 | 0.0 | 0.0 | 90.9 | 0.917 | 50/50 |
  repair `corridor_block`: R2 feas 50/50
| `corridor_slowdown` | B | 50 | 50/50 | 0.0 | 0.0 | 89.3 | 0.898 | 50/50 |
  repair `corridor_slowdown`: R2 feas 50/50
| `agv_breakdown` | A | 50 | 0/50 | 7.0 | 45.2 | 90.1 | 0.908 | 50/50 |
  repair `agv_breakdown`: R2 feas 50/50
| `ra_failure` | A | 50 | 0/50 | 12.3 | 60.0 | 93.3 | 0.950 | 50/50 |
  repair `ra_failure`: R2 feas 50/50
