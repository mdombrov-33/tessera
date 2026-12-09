# Product scope and principles

> Target specification. This describes intended behavior, not currently shipped functionality.

Target product, audience, boundary and human authority.

## Hybrid product experience

Provide guided, opinionated workflows for the Analyze–Measure–Improve lifecycle, alongside independently accessible professional workspaces. New users can follow an initial path from instrumentation through analysis, labeling, evaluator creation, validation and monitoring. Experienced users can skip guidance and work directly with the same underlying resources. Guidance must not create a separate data model or lock users into a mandatory sequence.

## Complete evaluation and improvement platform

Own the evaluation lifecycle, not the application lifecycle. Support tracing, error analysis, labeling, datasets, automated evaluation, experiments, monitoring and improvement workflows, including prompt/model comparisons, simulation and retrieval experiments where integration permits. Existing applications remain externally owned and deployed. A general-purpose model gateway, agent/workflow builder, mandatory prompt registry or application hosting platform is outside the agreed product direction. Active experiments must distinguish between evaluating recorded outputs and executing the application again; execution contracts will be designed later.

## Individual developers through professional teams

Both individual engineers and professional teams are first-class users. An individual should not have to configure organizational bureaucracy to begin using the platform. Teams should be able to share evaluation resources, collaborate with domain experts and operate ongoing production evaluation. The architecture must accommodate collaboration, permissions and project isolation from the beginning. Enterprise-specific identity, compliance and organizational hierarchy requirements must not dominate initial development; their exact scope remains undecided.

## Fully open-source and self-hosted

All platform functionality should be available for self-hosting without mandatory external accounts, proprietary feature restrictions or reliance on project-operated infrastructure. Users control their evaluation data and choose their model providers, including local providers where supported. External integrations are optional. No commitment to an official hosted service. Exact open-source license, packaging, offline behavior, secrets management and deployment topology remain open. Self-hosting does not by itself imply that no data leaves the deployment: calls to a user-configured external model provider may transmit selected evaluation inputs, subject to explicit configuration and later privacy controls.

## Progressive evaluator trust model

Permit experimentation with unvalidated evaluators while making their validation status explicit. Distinguish exploratory scores from validated measurements. Support validation against appropriate human-labeled reference data, separate development and held-out test examples, TPR/TNR and uncertainty reporting where applicable, and revalidation when a relevant judge configuration or criteria change. Teams can configure eligibility policies for production evaluation and regression gates. Deterministic checks need testing appropriate to their semantics rather than necessarily the same validation procedure as LLM judges. The exact trust-state machine, statistical thresholds, leakage controls and gate policies remain open. Do not present a universal preset's output as proof of business-specific correctness.

## First-class graphical and programmatic interfaces

Non-programmers should be able to complete human review and other relevant evaluation workflows without writing code. Engineers should have APIs, SDKs, CLI and version-controllable configurations for automation and custom evaluation. Both interfaces operate on common resources and execution semantics; neither is merely a limited viewer for the other. Provide visual configuration and focused editors rather than inventing an elaborate visual programming language by default. Exact parity, configuration import/export semantics, SDK languages, code isolation and execution boundaries remain open.

## Composable capability packs

Use one evaluation platform with additive, non-exclusive, independently configurable capability packs, not mutually exclusive application types. Modern applications can simultaneously enable four, five or more packs. For example, a customer support application can combine conversational, RAG, tool-use, multi-agent and structured-output capabilities in one project. All packs share core trace, dataset, annotation and evaluator infrastructure. Packs can supply specialized views, relevant evaluator templates, recommended workflows, data mappings and review tools. Packs should be applicable at application and component level, configurable over time, and not require creating separate projects. Automatic suggestions based on observed trace capabilities are a candidate UX mechanism, not an obligation to infer unsupported semantics. Resolve pack composition, prerequisites, conflicts, versioning and scope during implementation design.

## Contextual AI assistance

Integrate AI assistance into actual evaluation workflows: identifying candidate failure patterns, proposing codes and taxonomies, drafting rubrics and evaluators, suggesting labels, analyzing judge disagreement, generating test cases and perturbations, and explaining experiment or monitoring findings. Humans retain authority over criteria, ground truth, evaluator promotion and application changes. AI-generated labels and suggestions must retain distinguishable provenance and must not be silently treated as independent human reference labels. Generated evaluators follow the same progressive trust model. Do not make an autonomous evaluation agent or a generic chat interface a product prerequisite. Specific AI capabilities, provider configuration, approval semantics and cost controls remain to be designed.
