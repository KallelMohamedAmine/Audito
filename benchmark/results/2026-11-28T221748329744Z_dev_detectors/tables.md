# Audit Blanc benchmark · dev

Run timestamp (UTC) 2026-11-28T22:17:48.329744+00:00
Audit source Git HEAD `39a7c82d4ae5d804a2195521be5465f86bc07951`
Fixture SHA-256 `ed78a34d3db23c3b849e6a13859fac3f20a66682505248884c844c11e672b661`

| Mode | Profile | Model review | Usable / attempted | TP | FP | FN | Precision | Recall | F1 | Hardened FP rate | Mitigation FP rate | Citations before | Citations after | JSON records valid | Median seconds | LLM calls | Cache hits |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| detectors | lite | not requested | 0 / 0 | 12 | 0 | 0 | 100.0% | 100.0% | 100.0% | 0.0% | 0.0% | — | 100.0% | — | 0.097 | 0 | 0 |

## detectors · lite

| Control | TP | FP | FN | Precision | Recall | F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 8.14 | 2 | 0 | 0 | 100.0% | 100.0% | 100.0% |
| 8.15 | 3 | 0 | 0 | 100.0% | 100.0% | 100.0% |
| 8.2 | 1 | 0 | 0 | 100.0% | 100.0% | 100.0% |
| 8.6 | 3 | 0 | 0 | 100.0% | 100.0% | 100.0% |
| 8.9 | 3 | 0 | 0 | 100.0% | 100.0% | 100.0% |

| Repository | Seconds | LLM calls | Cache hits | Model review | Usable / attempted / errored |
| --- | ---: | ---: | ---: | --- | ---: |
| clinic-sync | 0.231 | 0 | 0 | not requested | 0 / 0 / 0 |
| invoice-desk | 0.102 | 0 | 0 | not requested | 0 / 0 / 0 |
| invoice-desk-hardened | 0.071 | 0 | 0 | not requested | 0 / 0 / 0 |
| market-catalog | 0.091 | 0 | 0 | not requested | 0 / 0 / 0 |

| Case | Repository | Control | Node | File and line | Detail |
| --- | --- | --- | --- | --- | --- |

— means there was no measurement or the denominator was zero.
