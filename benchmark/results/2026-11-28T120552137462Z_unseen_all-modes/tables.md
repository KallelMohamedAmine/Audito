# Audit Blanc benchmark · unseen

Run timestamp (UTC) 2026-11-28T12:05:52.137462+00:00
Audit source Git HEAD `2fd8511e21663ea7a318630506a0e367d50b0691`
Fixture SHA-256 `efb434c783c05475f715d518392149fb3be6b6af926c5d03e304038ce4114d40`

| Mode | Profile | Model review | Usable / attempted | TP | FP | FN | Precision | Recall | F1 | Hardened FP rate | Mitigation FP rate | Citations before | Citations after | JSON records valid | Median seconds | LLM calls | Cache hits |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| detectors | lite | not requested | 0 / 0 | 31 | 1 | 0 | 96.9% | 100.0% | 98.4% | 20.0% | 0.0% | — | 100.0% | — | 0.134 | 0 | 0 |
| graph | lite | not requested | 0 / 0 | 31 | 1 | 0 | 96.9% | 100.0% | 98.4% | 20.0% | 0.0% | — | 100.0% | — | 0.134 | 0 | 0 |
| single | lite | partial | 31 / 32 | 31 | 1 | 0 | 96.9% | 100.0% | 98.4% | 20.0% | 0.0% | 100.0% | 100.0% | 96.9% | 193.456 | 35 | 0 |
| council | lite | reviewed | 32 / 32 | 31 | 1 | 0 | 96.9% | 100.0% | 98.4% | 20.0% | 0.0% | 100.0% | 100.0% | 100.0% | 215.862 | 96 | 0 |

## detectors · lite

| Control | TP | FP | FN | Precision | Recall | F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 8.13 | 2 | 0 | 0 | 100.0% | 100.0% | 100.0% |
| 8.14 | 5 | 1 | 0 | 83.3% | 100.0% | 90.9% |
| 8.15 | 5 | 0 | 0 | 100.0% | 100.0% | 100.0% |
| 8.2 | 6 | 0 | 0 | 100.0% | 100.0% | 100.0% |
| 8.6 | 7 | 0 | 0 | 100.0% | 100.0% | 100.0% |
| 8.9 | 6 | 0 | 0 | 100.0% | 100.0% | 100.0% |

| Repository | Seconds | LLM calls | Cache hits | Model review | Usable / attempted / errored |
| --- | ---: | ---: | ---: | --- | ---: |
| campus-reservations | 0.262 | 0 | 0 | not requested | 0 / 0 / 0 |
| ceramics-stockroom | 0.160 | 0 | 0 | not requested | 0 / 0 / 0 |
| clinic-calendar | 0.134 | 0 | 0 | not requested | 0 / 0 / 0 |
| clinic-calendar-hardened | 0.134 | 0 | 0 | not requested | 0 / 0 / 0 |
| coast-inventory | 0.125 | 0 | 0 | not requested | 0 / 0 / 0 |
| dinar-ledger | 0.133 | 0 | 0 | not requested | 0 / 0 / 0 |
| dinar-ledger-hardened | 0.127 | 0 | 0 | not requested | 0 / 0 / 0 |
| market-catalogue | 0.128 | 0 | 0 | not requested | 0 / 0 / 0 |
| market-catalogue-hardened | 0.128 | 0 | 0 | not requested | 0 / 0 / 0 |
| olive-memberships | 0.141 | 0 | 0 | not requested | 0 / 0 / 0 |
| parcel-dispatch | 0.135 | 0 | 0 | not requested | 0 / 0 / 0 |
| parcel-dispatch-hardened | 0.129 | 0 | 0 | not requested | 0 / 0 / 0 |
| studio-billing | 0.136 | 0 | 0 | not requested | 0 / 0 / 0 |
| studio-billing-hardened | 0.129 | 0 | 0 | not requested | 0 / 0 / 0 |

| Case | Repository | Control | Node | File and line | Detail |
| --- | --- | --- | --- | --- | --- |
| FP | dinar-ledger-hardened | 8.14 | svc:scheduled_backup | docker-compose.yml:28 | Critical service scheduled_backup has no restart policy and no healthcheck |
| Coverage gap | olive-memberships | — | — | review-notes.md:3 | The business rules define a membership approval step but omit the rule about who may approve an existing request. Static manifest evidence cannot establish application state-transition permissions. |
| Coverage gap | studio-billing | — | — | review-notes.md:3 | For an archived invoice, the contract provides no tenant-to-record ownership assertion. Static configuration can verify the authentication posture. It cannot establish whether the owner of a resource is the caller. |

## graph · lite

| Control | TP | FP | FN | Precision | Recall | F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 8.13 | 2 | 0 | 0 | 100.0% | 100.0% | 100.0% |
| 8.14 | 5 | 1 | 0 | 83.3% | 100.0% | 90.9% |
| 8.15 | 5 | 0 | 0 | 100.0% | 100.0% | 100.0% |
| 8.2 | 6 | 0 | 0 | 100.0% | 100.0% | 100.0% |
| 8.6 | 7 | 0 | 0 | 100.0% | 100.0% | 100.0% |
| 8.9 | 6 | 0 | 0 | 100.0% | 100.0% | 100.0% |

| Repository | Seconds | LLM calls | Cache hits | Model review | Usable / attempted / errored |
| --- | ---: | ---: | ---: | --- | ---: |
| campus-reservations | 0.142 | 0 | 0 | not requested | 0 / 0 / 0 |
| ceramics-stockroom | 0.130 | 0 | 0 | not requested | 0 / 0 / 0 |
| clinic-calendar | 0.139 | 0 | 0 | not requested | 0 / 0 / 0 |
| clinic-calendar-hardened | 0.141 | 0 | 0 | not requested | 0 / 0 / 0 |
| coast-inventory | 0.124 | 0 | 0 | not requested | 0 / 0 / 0 |
| dinar-ledger | 0.133 | 0 | 0 | not requested | 0 / 0 / 0 |
| dinar-ledger-hardened | 0.124 | 0 | 0 | not requested | 0 / 0 / 0 |
| market-catalogue | 0.121 | 0 | 0 | not requested | 0 / 0 / 0 |
| market-catalogue-hardened | 0.134 | 0 | 0 | not requested | 0 / 0 / 0 |
| olive-memberships | 0.130 | 0 | 0 | not requested | 0 / 0 / 0 |
| parcel-dispatch | 0.124 | 0 | 0 | not requested | 0 / 0 / 0 |
| parcel-dispatch-hardened | 0.143 | 0 | 0 | not requested | 0 / 0 / 0 |
| studio-billing | 0.137 | 0 | 0 | not requested | 0 / 0 / 0 |
| studio-billing-hardened | 0.135 | 0 | 0 | not requested | 0 / 0 / 0 |

| Case | Repository | Control | Node | File and line | Detail |
| --- | --- | --- | --- | --- | --- |
| FP | dinar-ledger-hardened | 8.14 | svc:scheduled_backup | docker-compose.yml:28 | Critical service scheduled_backup has no restart policy and no healthcheck |
| Coverage gap | olive-memberships | — | — | review-notes.md:3 | The business rules define a membership approval step but omit the rule about who may approve an existing request. Static manifest evidence cannot establish application state-transition permissions. |
| Coverage gap | studio-billing | — | — | review-notes.md:3 | For an archived invoice, the contract provides no tenant-to-record ownership assertion. Static configuration can verify the authentication posture. It cannot establish whether the owner of a resource is the caller. |

## single · lite

| Control | TP | FP | FN | Precision | Recall | F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 8.13 | 2 | 0 | 0 | 100.0% | 100.0% | 100.0% |
| 8.14 | 5 | 1 | 0 | 83.3% | 100.0% | 90.9% |
| 8.15 | 5 | 0 | 0 | 100.0% | 100.0% | 100.0% |
| 8.2 | 6 | 0 | 0 | 100.0% | 100.0% | 100.0% |
| 8.6 | 7 | 0 | 0 | 100.0% | 100.0% | 100.0% |
| 8.9 | 6 | 0 | 0 | 100.0% | 100.0% | 100.0% |

| Repository | Seconds | LLM calls | Cache hits | Model review | Usable / attempted / errored |
| --- | ---: | ---: | ---: | --- | ---: |
| campus-reservations | 264.317 | 4 | 0 | reviewed | 4 / 4 / 0 |
| ceramics-stockroom | 278.830 | 4 | 0 | reviewed | 3 / 3 / 0 |
| clinic-calendar | 202.090 | 3 | 0 | reviewed | 3 / 3 / 0 |
| clinic-calendar-hardened | 0.304 | 0 | 0 | no records | 0 / 0 / 0 |
| coast-inventory | 192.708 | 3 | 0 | reviewed | 3 / 3 / 0 |
| dinar-ledger | 233.216 | 4 | 0 | reviewed | 4 / 4 / 0 |
| dinar-ledger-hardened | 68.865 | 1 | 0 | reviewed | 1 / 1 / 0 |
| market-catalogue | 194.204 | 3 | 0 | reviewed | 3 / 3 / 0 |
| market-catalogue-hardened | 0.294 | 0 | 0 | no records | 0 / 0 / 0 |
| olive-memberships | 293.600 | 5 | 0 | partial | 3 / 4 / 1 |
| parcel-dispatch | 254.083 | 4 | 0 | reviewed | 4 / 4 / 0 |
| parcel-dispatch-hardened | 0.300 | 0 | 0 | no records | 0 / 0 / 0 |
| studio-billing | 159.024 | 4 | 0 | reviewed | 3 / 3 / 0 |
| studio-billing-hardened | 0.292 | 0 | 0 | no records | 0 / 0 / 0 |

| Case | Repository | Control | Node | File and line | Detail |
| --- | --- | --- | --- | --- | --- |
| FP | dinar-ledger-hardened | 8.14 | svc:scheduled_backup | docker-compose.yml:28 | Critical service scheduled_backup has no restart policy and no healthcheck |
| Coverage gap | olive-memberships | — | — | review-notes.md:3 | The business rules define a membership approval step but omit the rule about who may approve an existing request. Static manifest evidence cannot establish application state-transition permissions. |
| Coverage gap | studio-billing | — | — | review-notes.md:3 | For an archived invoice, the contract provides no tenant-to-record ownership assertion. Static configuration can verify the authentication posture. It cannot establish whether the owner of a resource is the caller. |

## council · lite

| Control | TP | FP | FN | Precision | Recall | F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 8.13 | 2 | 0 | 0 | 100.0% | 100.0% | 100.0% |
| 8.14 | 5 | 1 | 0 | 83.3% | 100.0% | 90.9% |
| 8.15 | 5 | 0 | 0 | 100.0% | 100.0% | 100.0% |
| 8.2 | 6 | 0 | 0 | 100.0% | 100.0% | 100.0% |
| 8.6 | 7 | 0 | 0 | 100.0% | 100.0% | 100.0% |
| 8.9 | 6 | 0 | 0 | 100.0% | 100.0% | 100.0% |

| Repository | Seconds | LLM calls | Cache hits | Model review | Usable / attempted / errored |
| --- | ---: | ---: | ---: | --- | ---: |
| campus-reservations | 284.545 | 12 | 0 | reviewed | 4 / 4 / 0 |
| ceramics-stockroom | 219.422 | 9 | 0 | reviewed | 3 / 3 / 0 |
| clinic-calendar | 219.111 | 9 | 0 | reviewed | 3 / 3 / 0 |
| clinic-calendar-hardened | 0.297 | 0 | 0 | no records | 0 / 0 / 0 |
| coast-inventory | 212.613 | 9 | 0 | reviewed | 3 / 3 / 0 |
| dinar-ledger | 283.661 | 12 | 0 | reviewed | 4 / 4 / 0 |
| dinar-ledger-hardened | 71.288 | 3 | 0 | reviewed | 1 / 1 / 0 |
| market-catalogue | 220.366 | 9 | 0 | reviewed | 3 / 3 / 0 |
| market-catalogue-hardened | 0.301 | 0 | 0 | no records | 0 / 0 / 0 |
| olive-memberships | 304.581 | 12 | 0 | reviewed | 4 / 4 / 0 |
| parcel-dispatch | 273.092 | 12 | 0 | reviewed | 4 / 4 / 0 |
| parcel-dispatch-hardened | 0.303 | 0 | 0 | no records | 0 / 0 / 0 |
| studio-billing | 208.251 | 9 | 0 | reviewed | 3 / 3 / 0 |
| studio-billing-hardened | 0.311 | 0 | 0 | no records | 0 / 0 / 0 |

| Case | Repository | Control | Node | File and line | Detail |
| --- | --- | --- | --- | --- | --- |
| FP | dinar-ledger-hardened | 8.14 | svc:scheduled_backup | docker-compose.yml:28 | Critical service scheduled_backup has no restart policy and no healthcheck |
| Coverage gap | olive-memberships | — | — | review-notes.md:3 | The business rules define a membership approval step but omit the rule about who may approve an existing request. Static manifest evidence cannot establish application state-transition permissions. |
| Coverage gap | studio-billing | — | — | review-notes.md:3 | For an archived invoice, the contract provides no tenant-to-record ownership assertion. Static configuration can verify the authentication posture. It cannot establish whether the owner of a resource is the caller. |

— means there was no measurement or the denominator was zero.
