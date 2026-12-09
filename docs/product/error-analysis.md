# Error analysis and failure taxonomies

> Target specification. This describes intended behavior, not currently shipped functionality.

Evidence-led discovery, coding, failure modes and prevalence.

## Dedicated, iterative analysis workspace

An Analysis Study is a persistent investigation scoped to an application, component, environment or relevant combination. Support cohort selection, open coding, axial coding, taxonomy development, structured labeling, prevalence analysis and iterative refinement without imposing a mandatory linear wizard. Studies reference shared executions, annotations and project resources rather than duplicate data. Support simultaneous investigations (initial assessment, production review, retrieval diagnosis, migration or tool-use investigation). Human-led open coding is the default; AI organizes existing evidence in axial coding. Straightforward specification failures can be fixed without creating automated evaluators. Study state, sharing and resource boundaries remain open.

## Configurable cohort builder

Support manual selection, filtered random and stratified sampling, semantic diversity, targeted discovery signals (negative feedback, tool errors, unusual or underrepresented inputs, known failures), existing datasets and synthetic executions. Prefer real production data when available. Around 100 initial traces is a suggested starting point, not a quota; support incremental additions and a saturation signal based on newly discovered modes across reviewed cases. Do not treat a flat discovery curve as proof of exhaustive coverage. Preserve original membership, selection criteria, provenance, inclusion probabilities when known, and subsequent expansions; handle overlapping signals and deduplication. Separate exploratory cohorts from statistically representative measurement cohorts ([Configurable collection and sampling policies](execution-evidence.md#configurable-collection-and-sampling-policies)). Exact sampling algorithms, clustering and saturation computation remain open.

## Hybrid observation workspace

Provide rapid spreadsheet-style and detailed execution review using shared semantic content renderers. Capture free-form observations, optional holistic binary judgment, skip reasons, multiple independent observations, evidence anchors (messages, spans, retrieved documents, specific output portions), optional first meaningful failure marker, personal drafts, authorship, revision history, bulk editing and keyboard navigation. Do not require categories during open coding. First-failure review is a speed-oriented discovery strategy, not an exhaustive labeling result. Avoid default AI-generated judgments during independent discovery; reference policies, instructions and known failure lenses may be available without judging the trace. Annotation evidence anchoring and concurrency contracts remain open.

## Interactive, AI-assisted axial coding

Support manual grouping, embedding-assisted clustering and LLM-assisted synthesis based on actual human observations, with inspectable source evidence, proposed names and definitions, representative examples, unassigned observations, merge/split/rename/reassign/reject/manual creation and explicit human approval. Preserve original notes and allow multiple memberships. Do not invent unsupported categories, discard rare severe failures or equate semantic similarity with shared root cause. Small studies may use direct synthesis without complex clustering. AI outputs retain provenance and proposal status until approved. Clustering algorithms and provider configuration remain open.

## Independent failure modes with optional grouping

Failure modes are individually identifiable, versioned, non-exclusive and independently measurable domain entities. Include clear definitions, applicability and scope, severity, representative failure examples and counterexamples, source observations, related executions, optional groups and relationships, associated evaluators and revision history. Support merging, splitting, retirement and refinement without losing historical interpretation. Groups organize related modes rather than impose a rigid tree; overlapping rates must not be blindly summed. Distinguish severity from frequency. Narrow definitions should support actionable diagnosis and binary checks where appropriate. Exact lifecycle, identifiers, grouping semantics and version migration rules remain open.

## Configurable labeling campaigns

A campaign defines target executions, selected failure criteria, taxonomy/rubric versions, strategy, completion rules and provenance. Support first-failure, selective, exhaustive, reannotation, blind review and optional AI-assisted assignments with human verification. Keep Present, Absent, Unassessed, Not Applicable and Undetermined distinct; missing labels cannot be interpreted as absence. Assess every relevant instance of a tracked failure mode when measuring its prevalence rather than extrapolating first-failure discovery labels. Display assessed/applicable denominators and coverage; distinguish observed cohort prevalence from population estimates. Preserve reviewer identity and original judgments. AI-assisted judgments must not be counted as independent human alignment evidence (Chapter 4). Reviewer allocation, consensus and agreement are defined in the human-review specification.

## Evidence-driven prioritization

Provide failure prevalence with numerator, denominator and coverage; segmentation by model, version, component, conversation length and relevant attributes; co-occurrence analysis; evidence drill-down; historical comparisons; severity/impact assessment and optional prioritization assistance. Teams set remediation priorities; a rare critical failure may outrank a frequent minor failure. Distinguish sampling limitations and statistical uncertainty. Treat the Three Gulfs (comprehension, specification, generalization) as diagnostic hypotheses, not automatically verified causal labels. Correlations are not causal conclusions. Avoid an opaque universal quality score combining unrelated failure rates and severity. Exact statistical comparison, severity rubric and analytics implementation remain open.

## Lightweight improvement lifecycle

Maintain a persistent chain from observation to failure mode, diagnostic hypothesis, intervention, verification and monitoring. Support flexible investigation states (discovered, investigating, intervention proposed, verifying, monitoring, deferred, reopened), linked evidence, evaluators, experiment runs, regression results, accepted limitations and external issue references rather than building a general-purpose issue tracker. Interventions may involve prompt/model changes, retrieval, tool definitions, application logic, training data exports or guardrails; Tessera verifies outcomes without owning external application deployment. Not every failure warrants a judge; deterministic tests and simple fixes are supported. Failed verification reopens investigation; changes in definitions must be distinguished from improvements in behavior. Verification requires comparable versions, suitable datasets, adequate evidence and relevant statistical analysis, not merely a favorable point estimate. Exact state transitions, external integrations and verification policies remain open.
