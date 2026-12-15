# Academic changelog · final v2 revision

* Reproduced the incoming 28 tests, the 106/108 score on familiar examples and the 18/36 challenge score before editing. Preserved prior logs, tables, labels and the original Java implementation.
* Recorded a single-intent annotation policy. Added development-only examples for account recovery, data practices, indirect requests and declined topics. The router now exposes the matching evidence and weight for each decision.
* Froze the classifier before authoring a separate 72-message trilingual panel and recorded SHA-256 checksums before evaluation. The AI-authored panel is exploratory and has no independent human adjudication.
* Measured the two Python routers and real local Qwen on identical requests. On 216 primary attempts the multilingual rules classified 135 correctly, Qwen 84 and legacy rules 36. The 98.15% score on previously inspected questions remains a regression result.
* Preserved request identities through barrier failures, excluded unmeasured durations from timing and kept all failures in the accuracy denominator. Source comparison now defaults to strict validation. Archive analysis identifies source drift explicitly.
* Exported errors, confusion matrices, paired query intervals and Holm-adjusted exact tests. Kept measurements of extraction separate from database persistence. No general superiority or deployment claim follows from this diagnostic.
