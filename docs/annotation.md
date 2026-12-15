# Single-intent policy and separation of data

Before writing new tests we operationalized the six definitions in docs/prompt.txt. Select the customer's requested action. Ignore explicitly declined topics and incidental context. If multiple actions remain, prefer the action explicitly requested over background. For equally explicit unresolved requests, use support, pricing, business hours, sales, then information. The weighted router approximates this policy, with that priority breaking score ties.

| Label | Positive evidence | Boundary |
|---|---|---|
| support | Restore access, reset credentials, solve a technical fault, failed transaction or follow up a case | Product compatibility or a general policy question goes to information |
| pricing | Ask about the amount payable, a quote, a charge or discount | A request to buy goes to sales |
| business_hours | Ask when staff or premises are available | A product's time-related feature goes to information |
| sales | Arrange a purchase, demo, commercial contact or contract | Declining a call is not a purchase request |
| information | Ask about features, requirements, company facts or data handling | An actual personal access problem goes to support |
| fallback | Unrelated, insufficient context or no remaining request | A malformed response from a system is an operational error |

Copy the first standalone ASCII REF token followed by exactly four ASCII digits, canonicalizing case. A reference identifies a case in the text only. Assign language by the dominant grammar. Keep ambiguous examples labeled by the policy even if an alternative is plausible.

The four review examples in R01–R04 are development decisions. Restoring access and resetting a password request direct help. Data retention asks about product policy. The last speaker declines a sales contact and asks for product information. These are reasoned interpretations, without official annotation or independent arbitration.

## Boundaries

* Development only: the inherited English smoke sample (10), multilingual development set (36), contrasts (18), reviewer cases and new paraphrases in routing.csv. Use these and unit tests for changes. The inherited smoke sample partly predates this policy.
* Historical evaluation (108) was inspected before the previous revisions. Exposure to its vocabulary, metrics and errors creates leakage. The 36 challenge messages were written after that earlier freeze by the same reviewer and later inspected. Both files stay byte-identical. Re-scoring them measures regression only. The v1 sample directory also contains intentional legacy copies.
* The final holdout is a separate AI-authored synthetic diagnostic written after freezing the classifier, covering all 18 language and label combinations. The author knew the method. No external annotators or customer traffic were involved. Only exploratory interpretation is defensible. Freeze the file and classifier hashes before scoring. Log every miss and never adjust the rules or labels after looking at outcomes in this study.
* For further changes, move discoveries to a new development cycle. First arrange separately authored, adjudicated, consented examples with disjoint paraphrase families. Predeclare the split, hypothesis, thresholds, sample size and comparisons. Lock the resulting systems and use an unseen panel exactly once.
