# Statistical contracts and verification strategy

> Target behavior; exact estimators, resampling strategy and interval policy need implementation review.

Binary judge validation uses positive = Pass. On independent human-authoritative labels: TPR = TP/(TP+FN); TNR = TN/(TN+FP). Keep both class counts and confusion matrix. Undefined denominators are unavailable, never zero or perfect. For observed judge-pass fraction q, a calibrated population estimate is `(q + TNR - 1) / (TPR + TNR - 1)` only when identifiability, applicability, representativeness and transport assumptions are supported. Flag non-discriminating or unstable denominators and out-of-range estimates; never silently clip. Propagate uncertainty in judge rates and measured proportion, respecting paired cases, strata and clustered sessions where appropriate. Do not treat repeated correlated trials as independent.

Original illustrative known-answer fixture: TP=80, FN=20, TN=90, FP=10 gives TPR=.8, TNR=.9. With q=.59, the correction is .7. If TPR+TNR=1, the correction is undefined. This fixture is synthetic, not a benchmark or a general quality claim.

Agreement: compute raw agreement and criterion-appropriate Cohen's kappa/weighted kappa for two reviewers; consider Fleiss/alpha for appropriate multi-reviewer settings. Expose class imbalance, missing labels and undefined cases. Consensus labels do not count as independent judgments. Retrieval: compute precision/recall/hit/MRR/NDCG at explicit k and relevance conventions; distinguish incomplete pools, unjudged items, duplicate equivalence and no-answer expectations. Cost and latency: distinguish per-attempt and per-success; account for repeated trials, cache, errors and retries without double counting nested usage.

Test known-answer examples and degenerate inputs, stable numerical behavior, reproducible seeds, interval coverage simulations where appropriate, property tests (permutation/order invariance where applicable), cross-checks against trusted implementations, and representative versus targeted sampling separation. No single score combines unrelated criteria by default.

See [validation](measurement-validity.md), [datasets](../product/datasets.md), [retrieval](../product/retrieval.md), [monitoring](../product/monitoring.md), [quality](../development/quality.md).
