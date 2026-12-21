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
| `congested_8x4x4` | 0.10 | 100% | 6.7 | 126.0 | 309× |
| `congested_8x4x4` | 0.25 | 100% | 7.6 | 144.0 | 287× |
| `congested_8x4x4` | 0.50 | 100% | 8.5 | 152.6 | 258× |
| `congested_8x4x4` | 0.75 | 100% | 9.8 | 156.5 | 233× |
| `congested_8x4x4` | 1.00 | 100% | 10.4 | 168.4 | 211× |
| `example_3x3x2` | 0.10 | 100% | 1.4 | 44.8 | 1514× |
| `example_3x3x2` | 0.25 | 100% | 1.9 | 46.9 | 1055× |
| `example_3x3x2` | 0.50 | 100% | 2.0 | 47.9 | 1025× |
| `example_3x3x2` | 0.75 | 100% | 2.2 | 49.6 | 941× |
| `example_3x3x2` | 1.00 | 100% | 2.2 | 50.8 | 938× |

## E5 budgets

| instance | budget | R0 Cmax | R2 Cmax | R2 ms |
|---|---:|---:|---:|---:|
| `congested_8x4x4` | 0.2 | 186.7 | 214.3 | 8.3 |
| `congested_8x4x4` | 1 | 175.3 | 214.3 | 8.3 |
| `congested_8x4x4` | 2 | 166.7 | 214.3 | 8.3 |
| `example_3x3x2` | 0.2 | 52.0 | 75.3 | 2.4 |
| `example_3x3x2` | 1 | 52.0 | 75.3 | 2.4 |
| `example_3x3x2` | 2 | 52.0 | 75.3 | 2.4 |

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
