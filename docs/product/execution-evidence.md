# Execution evidence and exploration

> Target specification. This describes intended behavior, not currently shipped functionality.

Canonical domain, instrumentation, trace explorer and capture lifecycle.

## Projects containing applications and components

Fixed hierarchy: workspace (membership and organizational boundary) → project (shared evaluation context and resources) → application (independently identifiable system) → logical component (recurring meaningful subsystem). Environments belong to projects and provide operational context for application deployments. A project may contain independently evaluable services and applications; a component is not every function or span. Support project-, application- and component-level evaluation and authorized sharing of evaluation resources. Automatically create default workspace, project, application and environment for individual users. Exact identity, cross-application relationship and authorization contracts remain open.

## Hierarchical tracing with graph relationships

Preserve session, trace and nested span semantics compatible with conventional tracing. A session groups related requests or tasks; a trace records an execution; a span represents an operation; an event is a timestamped occurrence; a link records an explicit relationship; an artifact is associated content such as a document, image or structured output. Support cross-span and cross-trace links, typed events, parallel operations and explicit causal dependencies where available. Do not infer causation from timestamps. A simple LLM call and a distributed multi-agent workflow share the same model. Multiple visualizations derive from these records rather than independent trace stores. Detailed graph constraints remain open.

Each trace belongs to one project and optionally to one session in that project; a session can group many traces. Spans can identify the applications or components involved when known. Preserve source identifiers alongside Tessera's project-scoped identities. A missing parent is not a root: retain the reference and indicate that the parent is unavailable. Preserve explicit links without treating proximity or timestamps as evidence of causation. Unknown semantic span types fall back to a generic representation without discarding supplied data, subject to capture and protection policies.

## Extensible semantic span types

Built-in semantic types provide specialized data fields, renderers and applicable evaluation capabilities, with generic fallback, custom types and incomplete instrumentation support. Candidate catalogue: generation, embedding, retrieval, reranking, tool call, agent, handoff, routing, guardrail, human interaction, workflow and generic/custom. Examples of semantic data include messages and model usage, ranked documents, tool arguments/results, routing candidates, transferred context and approval decisions. Align with OpenTelemetry semantic conventions where practical; exact versions and mappings remain open. Recognized type alone does not establish evaluator eligibility: check required fields and reference data (e.g. recall requires relevant-document ground truth). User-defined semantic types must not require modifying Tessera source; registration and extension contracts remain open.

## Unified engine with explicit evaluation scopes

Support artifact, span, trace/turn, session and collection evaluation using shared execution infrastructure. Separate target identity from required and available context: a tool-call span evaluator can receive the original request, tool definitions and preceding history. Evaluator definitions declare supported scope and input requirements. Collection-level statistical aggregation and comparisons are not assumed to be LLM judges. Default methodological guidance is overall task/session success first, with finer evaluation for specific diagnostic purposes. Scope resolution, context selection, eligibility and aggregate contracts remain open.

## Versioned provenance with configurable capture

Capture automatically available metadata (model identity, parameters, release, Git commit, flags), immutable references to relevant versioned resources (prompts, tools, datasets, evaluators) and content snapshots (messages, retrieved content, tool results, relevant state) according to capture policy. Preserve missing provenance explicitly. Deduplicate repeated content where practical and permitted. Display configuration changes between runs without implying causation; controlled experiments establish individual effects. Complete provenance does not guarantee exact replay because of nondeterminism, provider changes and mutable external dependencies. Respect content redaction, retention and deletion policies. Exact capture formats, identifiers and deduplication security remain open.

## Configurable collection and sampling policies

Trace collection, content capture, retention, automated evaluation sampling and human-review selection are independently configurable. Support full capture, random and stratified samples, conditional and error-priority collection, feedback-driven and uncertainty-driven selection where applicable. Preserve selection reason and probabilities when available; distinguish representative measurement cohorts from deliberately biased discovery cohorts. Do not report unweighted failure prevalence as representative when sampling does not support it. Preserve sufficient trace/session context for relevant evaluators rather than indiscriminately discarding individual spans or turns. Actual sampling implementation, inclusion-probability handling, late feedback, source versus collector decisions and resource budgets remain open.

## Unified explorer with contextual views

Use one trace explorer with interchangeable timeline, nested tree, dependency graph, conversation, retrieval, structured-data and raw-payload inspection views as applicable. Share selection/navigation state and semantic content renderers; show dependencies only where supported by captured data. Include searchable/filterable trace lists, saved filters, deep links to spans, side-by-side comparison, keyboard navigation and contextual annotations and results. Enable transition from inspection into dataset creation, review tasks and failure investigations. Dedicated human review UX should reuse renderers without requiring reviewers to understand low-level tracing. Exact layout, interaction patterns and performance requirements remain open.

## Live ingestion with versioned evaluation snapshots

Expose live and incomplete executions for inspection; reconcile out-of-order and delayed data, deduplicate repeated deliveries idempotently, preserve orphan spans with missing-context indicators, and retain interrupted executions. Separate execution outcome, instrumentation completeness and evaluation verdict. Evaluators use stable versioned inputs; late spans or resumed sessions do not silently mutate previous evaluation inputs. Determine readiness by target and evaluator requirements; missing required information is unavailable rather than a quality failure. Preserve failed traces as evidence. Authorized retention and deletion apply to snapshots too; immutable references do not justify keeping sensitive content indefinitely. Exact lifecycle states, finalization/timeouts, consistency, idempotency keys, revision policy and deletion behavior remain open.

An evaluation snapshot identifies its target and the selected evidence versions, rather than implicitly including an entire session. Preserve supplied provenance and represent absent provenance as unknown. Evidence availability may include a known reason such as not captured, redacted or deleted; do not invent a reason. Snapshots remain subject to authorized erasure. The initial contract and implementation boundary are specified in [TRC-001](../../harness/plans/completed/TRC-001.md).

![Conceptual domain model](../diagrams/domain-model.svg)
