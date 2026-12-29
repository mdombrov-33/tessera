import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useParams } from "@tanstack/react-router";
import { type FormEvent, useContext, useState } from "react";
import type { components } from "@/api/schema";
import { LocalLink, Navigation, useDesktopPreview } from "@/app/navigation";
import { CaptureMark, StudyMark } from "@/components/layout/marks";
import { Pending } from "@/components/ui/pending";
import { api, headers } from "./api";
import { Review } from "./review";

type SelectionMethod = components["schemas"]["CreateCohort"]["method"];
type Cohort = components["schemas"]["CohortResult"];

function samplingNote(cohort: Cohort) {
	if (cohort.selection.method === "manual") {
		return "Hand-picked traces have unknown inclusion probabilities.";
	}
	if (cohort.selection.method === "targeted") {
		return "All matches for this outcome were captured.";
	}
	if (cohort.additions?.length) {
		return "Only the initial sample was random. Exclude manual additions when using its probabilities.";
	}
	return cohort.selection.method === "stratified"
		? "Random within each outcome. Use the group probabilities in Selection details."
		: "Each matching retained trace had the same chance of selection.";
}

const input =
	"w-full rounded-sm border border-rule bg-inset px-3 py-2.5 text-sm focus-visible:outline-2 focus-visible:outline-focus";
const button =
	"rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground hover:text-primary-foreground hover:opacity-90 disabled:opacity-50 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus";

export function Analyze() {
	const { projectId, environmentId } = useParams({ strict: false }) as {
		projectId: string;
		environmentId: string;
	};
	const { search, go } = useContext(Navigation);
	const params = new URLSearchParams(search);
	const selected = params.get("study") ?? "";
	const studyAfter = params.get("studiesAfter") ?? undefined;
	const cohortAfter = params.get("cohortsAfter") ?? undefined;
	function change(study: string, studiesAfter?: string, cohortsAfter?: string) {
		const next = new URLSearchParams();
		if (study) next.set("study", study);
		if (studiesAfter) next.set("studiesAfter", studiesAfter);
		if (cohortsAfter) next.set("cohortsAfter", cohortsAfter);
		go(window.location.pathname + (next.size ? `?${next}` : ""));
	}
	function setCohortAfter(after?: string) {
		change(selected, studyAfter, after);
	}
	function setStudyAfter(after?: string) {
		change("", after);
	}
	const [method, setMethod] = useState<SelectionMethod>("manual");
	const queryClient = useQueryClient();
	const path = { project_id: projectId };
	const studies = useQuery({
		queryKey: ["studies", projectId, studyAfter],
		retry: false,
		queryFn: async () => {
			const { data, response } = await api.GET(
				"/api/v1/projects/{project_id}/analysis/studies",
				{ params: { path, query: { after: studyAfter } } },
			);
			if (!response.ok || !data) throw new Error("Could not load studies.");
			return data;
		},
	});
	useDesktopPreview("study", studies.data?.[0]?.id);
	const cohortPath = { project_id: projectId, study_id: selected };
	const cohorts = useQuery({
		queryKey: ["cohorts", projectId, selected, cohortAfter],
		enabled: !!selected,
		retry: false,
		queryFn: async () => {
			const { data, response } = await api.GET(
				"/api/v1/projects/{project_id}/analysis/studies/{study_id}/cohorts",
				{ params: { path: cohortPath, query: { after: cohortAfter } } },
			);
			if (!response.ok || !data) throw new Error("Could not load cohorts.");
			return data;
		},
	});
	const createStudy = useMutation({
		mutationFn: async (body: { name: string; purpose: string }) => {
			const { data, response } = await api.POST(
				"/api/v1/projects/{project_id}/analysis/studies",
				{ params: { path }, body, headers: await headers() },
			);
			if (!response.ok || !data) throw new Error("Could not create the study.");
			return data;
		},
		onSuccess: (data) => {
			change(data.id, studyAfter);
			void queryClient.invalidateQueries({ queryKey: ["studies", projectId] });
		},
	});
	const createCohort = useMutation({
		mutationFn: async (form: FormData) => {
			const outcome = String(form.get("outcome") || "");
			const { data, response, error } = await api.POST(
				"/api/v1/projects/{project_id}/analysis/studies/{study_id}/cohorts",
				{
					params: { path: cohortPath },
					headers: await headers(),
					body: {
						purpose: String(form.get("purpose") || ""),
						kind:
							method === "targeted"
								? "discovery"
								: (String(form.get("kind")) as "discovery" | "measurement"),
						environment_id: environmentId,
						unscoped: false,
						method,
						trace_ids:
							method === "manual"
								? String(form.get("trace_ids") || "")
										.split(/\s*,\s*|\s*\n\s*/)
										.filter(Boolean)
								: [],
						per_outcome:
							method === "stratified" ? Number(form.get("per_outcome")) : null,
						sample_size:
							method === "random" ? Number(form.get("sample_size")) : null,
						session_id: String(form.get("session_id") || "") || null,
						id_prefix: String(form.get("id_prefix") || "") || null,
						outcome: (outcome || null) as
							| "unknown"
							| "running"
							| "succeeded"
							| "failed"
							| "cancelled"
							| null,
					},
				},
			);
			if (
				response.status === 422 &&
				error &&
				"detail" in error &&
				typeof error.detail === "string"
			) {
				throw new Error(error.detail);
			}
			if (!response.ok || !data)
				throw new Error(
					"Could not create the cohort. Check the trace IDs, filters and sample size.",
				);
			return data;
		},
		onSuccess: () => {
			void queryClient.invalidateQueries({
				queryKey: ["cohorts", projectId, selected],
			});
		},
	});
	function submitStudy(event: FormEvent<HTMLFormElement>) {
		event.preventDefault();
		const form = new FormData(event.currentTarget);
		createStudy.mutate({
			name: String(form.get("name") || ""),
			purpose: String(form.get("purpose") || ""),
		});
	}
	const review = params.get("review");
	if (review) {
		const cohort = cohorts.data?.find((c) => c.id === params.get("cohort"));
		const member = cohort?.members.find((m) => m.capture_id === review);
		params.delete("review");
		params.delete("cohort");
		const back = () => go(`${window.location.pathname}?${params}`);
		if (cohort && member)
			return (
				<Review
					key={projectId + cohort.id + review}
					projectId={projectId}
					environmentId={environmentId}
					cohort={cohort}
					member={member}
					study={studies.data?.find((s) => s.id === selected)?.name ?? selected}
					back={back}
				/>
			);
		return (
			<main className="p-5">
				<button type="button" onClick={back}>
					← Cohorts
				</button>
				{cohorts.isPending ? (
					<Pending label="Loading review…" />
				) : (
					<p role="alert">Cohort member unavailable.</p>
				)}
			</main>
		);
	}
	return (
		<main
			id="main-content"
			tabIndex={-1}
			className="flex min-h-0 h-full flex-col"
		>
			<h1 className="border-b border-rule px-5 min-h-12 flex items-center font-semibold text-base">
				Analysis studies
			</h1>
			<div className="grid grid-rows-[minmax(0,1fr)] min-h-0 flex-1 min-[901px]:grid-cols-[minmax(260px,30%)_minmax(0,1fr)]">
				<section
					aria-labelledby="studies-heading"
					className={`overflow-y-auto p-5 border-r border-rule ${selected ? "max-[900px]:hidden" : ""}`}
				>
					<h2 id="studies-heading" className="text-base font-semibold">
						Studies
					</h2>
					{studies.isPending && <Pending label="Loading studies…" />}
					{studies.isError && (
						<p role="alert" className="mt-4 text-sm">
							Could not load studies.{" "}
							<button type="button" onClick={() => studies.refetch()}>
								Retry
							</button>
						</p>
					)}
					{studies.data?.length === 0 && (
						<p className="mt-4 text-sm text-body-muted">
							No studies yet. Start one below.
						</p>
					)}
					<ul className="mt-4 divide-y divide-rule">
						{!studies.isError &&
							studies.data?.map((study) => (
								<li key={study.id}>
									<button
										type="button"
										onClick={() => {
											change(study.id, studyAfter);
										}}
										aria-pressed={selected === study.id}
										className={`w-full px-3 py-[var(--row)] text-left text-sm ${selected === study.id ? "bg-selection font-bold" : "hover:bg-muted"}`}
									>
										<span className="block">{study.name}</span>
										<span className="block font-normal text-body-muted">
											{study.purpose}
										</span>
									</button>
								</li>
							))}
					</ul>
					<div className="mt-3 flex gap-4 text-sm underline">
						{studyAfter && (
							<button type="button" onClick={() => setStudyAfter(undefined)}>
								First studies
							</button>
						)}
						{studies.data?.length === 100 && (
							<button
								type="button"
								onClick={() => setStudyAfter(studies.data?.at(-1)?.id)}
							>
								Next studies
							</button>
						)}
					</div>
					<details
						open={studies.data?.length === 0}
						className="mt-5 border-t border-rule pt-4 max-w-xl"
					>
						<summary className="text-primary font-medium">New study</summary>
						<form onSubmit={submitStudy} className="mt-4 space-y-3">
							<label className="block text-sm">
								Name
								<input
									className={`${input} mt-1`}
									name="name"
									maxLength={255}
									required
								/>
							</label>
							<label className="block text-sm">
								Purpose
								<input
									className={`${input} mt-1`}
									name="purpose"
									maxLength={2000}
									required
								/>
							</label>
							<button
								type="submit"
								className={button}
								disabled={createStudy.isPending}
							>
								Create study
							</button>
							{createStudy.isError && (
								<p role="alert" className="text-sm">
									Could not create the study.
								</p>
							)}
						</form>
					</details>
				</section>
				<section
					aria-labelledby="cohorts-heading"
					key={selected}
					className={`overflow-y-auto p-5 min-[901px]:px-8 ${selected ? "" : "max-[900px]:hidden"}`}
				>
					{selected && (
						<>
							<button
								type="button"
								className="min-[901px]:hidden mb-4 text-primary"
								onClick={() => change("", studyAfter)}
							>
								← Studies
							</button>
							<h2 className="text-2xl font-editorial font-semibold">
								{studies.data?.find((s) => s.id === selected)?.name ?? selected}
							</h2>
							<p className="mt-1 mb-6 text-body-muted">
								{studies.data?.find((s) => s.id === selected)?.purpose}
							</p>
						</>
					)}
					<h2 id="cohorts-heading" className="text-base font-semibold">
						Cohorts
					</h2>
					{!selected && (
						<p className="mt-4 text-sm text-body-muted">
							<StudyMark size={36} className="text-primary mb-4" />
							Select a study to view or create a cohort. A cohort keeps trace
							versions together with how they were chosen.
						</p>
					)}
					{selected && (
						<>
							<p className="mt-2 text-sm text-body-muted">
								New cohorts use retained traces from this environment. Sampling
								probabilities apply only to the matching retained traces.
							</p>
							{cohorts.isPending && <Pending label="Loading cohorts…" />}
							{cohorts.isError && (
								<p role="alert" className="mt-4 text-sm">
									Could not load cohorts.{" "}
									<button type="button" onClick={() => cohorts.refetch()}>
										Retry
									</button>
								</p>
							)}
							{cohorts.data?.length === 0 && (
								<p className="mt-4 text-sm text-body-muted">
									No cohorts in this study yet.
								</p>
							)}
							<ul className="mt-4 divide-y divide-rule">
								{!cohorts.isError &&
									cohorts.data?.map((cohort) => (
										<li key={cohort.id} className="py-5">
											<h3 className="font-semibold text-base">
												{cohort.purpose}
											</h3>
											<p className="mt-1 text-sm text-body-muted">
												{cohort.selection.kind} ·{" "}
												{cohort.selection.method === "targeted"
													? `targeted · ${cohort.selection.outcome}`
													: cohort.selection.method}{" "}
												· {cohort.members.length}{" "}
												{cohort.members.length === 1 ? "trace" : "traces"} ·{" "}
												{cohort.frame_size}{" "}
												{cohort.frame_size === 1 ? "match" : "matches"} at
												creation ·{" "}
												{cohort.selection.unscoped
													? "unscoped"
													: cohort.selection.environment_id === environmentId
														? "this environment"
														: `environment ${cohort.selection.environment_id}`}
											</p>
											<p className="mt-1 text-sm text-body-muted">
												{samplingNote(cohort)}
											</p>
											<details className="mt-3 text-sm">
												<summary className="cursor-pointer font-bold">
													Selection details
												</summary>
												<div className="mt-2 grid gap-1 text-body-muted">
													<div>
														Environment:{" "}
														{cohort.selection.environment_id ?? "Unscoped"}
													</div>
													<div>
														Created{" "}
														{new Date(cohort.created_at).toLocaleString()} by{" "}
														{cohort.created_by}
													</div>
													<div>
														Session: {cohort.selection.session_id || "Any"}
													</div>
													<div>
														Trace ID prefix:{" "}
														{cohort.selection.id_prefix || "Any"}
													</div>
													<div>
														Outcome: {cohort.selection.outcome || "Any"}
													</div>
													<div>
														{cohort.selection.method === "stratified" ? (
															<OutcomeBreakdown cohort={cohort} />
														) : cohort.selection.method === "targeted" ? (
															"Targeted discovery cannot estimate population rates."
														) : (
															<>
																Initial selection inclusion probability within
																the matching retained traces:{" "}
																{cohort.inclusion_probability === null
																	? "Unknown"
																	: `${(cohort.inclusion_probability * 100).toFixed(2)}%`}
															</>
														)}
													</div>
												</div>
											</details>
											{cohort.additions?.map((addition) => (
												<p
													key={addition.id}
													className="mt-2 text-sm text-body-muted"
												>
													Added {addition.trace_ids.join(", ")} ·{" "}
													{addition.reason} ·{" "}
													{new Date(addition.created_at).toLocaleString()} by{" "}
													{addition.created_by}. Inclusion probability unknown.
												</p>
											))}
											<ul className="mt-4 divide-y divide-rule border-y border-rule">
												{cohort.members.map((member) => (
													<li
														className="flex flex-wrap items-center justify-between gap-2 py-2"
														key={member.trace_id}
													>
														<LocalLink
															className="flex gap-2 items-center font-mono text-[13px] text-primary hover:underline"
															href={`/projects/${encodeURIComponent(projectId)}/environments/${encodeURIComponent(cohort.selection.environment_id ?? environmentId)}/explore?trace=${encodeURIComponent(member.trace_id)}&capture=${encodeURIComponent(member.capture_id)}${cohort.selection.unscoped ? "&scope=unscoped" : ""}`}
														>
															<CaptureMark size={15} />
															{member.trace_id}
														</LocalLink>
														<button
															type="button"
															className="text-sm text-primary hover:underline"
															onClick={() => {
																params.set("cohort", cohort.id);
																params.set("review", member.capture_id);
																go(`${window.location.pathname}?${params}`);
															}}
														>
															Review
														</button>
														<span className="text-xs text-body-muted">
															{cohort.additions?.some((a) =>
																a.trace_ids.includes(member.trace_id),
															)
																? "Targeted addition"
																: (cohort.strata?.find((group) =>
																		group.trace_ids.includes(member.trace_id),
																	)?.outcome ?? "Initial selection")}
														</span>
													</li>
												))}
											</ul>
											<AddMembers
												projectId={projectId}
												studyId={selected}
												cohortId={cohort.id}
											/>
										</li>
									))}
							</ul>
							<div className="mt-3 flex gap-4 text-sm underline">
								{cohortAfter && (
									<button
										type="button"
										onClick={() => setCohortAfter(undefined)}
									>
										First cohorts
									</button>
								)}
								{cohorts.data?.length === 100 && (
									<button
										type="button"
										onClick={() => setCohortAfter(cohorts.data?.at(-1)?.id)}
									>
										Next cohorts
									</button>
								)}
							</div>
							<details
								open={cohorts.data?.length === 0}
								className="mt-5 border-t border-rule pt-4 max-w-xl"
							>
								<summary className="text-primary font-medium">
									New cohort
								</summary>
								<form
									onSubmit={(event) => {
										event.preventDefault();
										createCohort.mutate(new FormData(event.currentTarget));
									}}
									className="mt-4 space-y-3"
								>
									<label className="block text-sm">
										Purpose
										<input
											className={`${input} mt-1`}
											name="purpose"
											maxLength={2000}
											required
										/>
									</label>
									<div className="grid gap-3 min-[601px]:grid-cols-2">
										<label className="block text-sm">
											Purpose of selection
											<select
												className={`${input} mt-1`}
												name="kind"
												key={method === "targeted" ? "discovery" : "choose"}
												disabled={method === "targeted"}
											>
												<option value="discovery">Discovery</option>
												<option value="measurement">Measurement</option>
											</select>
										</label>
										<label className="block text-sm">
											Selection method
											<select
												className={`${input} mt-1`}
												value={method}
												onChange={(event) => {
													createCohort.reset();
													setMethod(event.target.value as SelectionMethod);
												}}
											>
												<option value="manual">Manual</option>
												<option value="random">Random sample</option>
												<option value="stratified">
													Stratified by outcome
												</option>
												<option value="targeted">Target by outcome</option>
											</select>
										</label>
									</div>
									{method === "stratified" ? (
										<div className="space-y-2">
											<label className="block text-sm">
												Maximum traces per outcome
												<input
													className={`${input} mt-1`}
													type="number"
													name="per_outcome"
													defaultValue="5"
													min="1"
													max="20"
													required
													aria-describedby="stratified-help"
												/>
											</label>
											<p
												id="stratified-help"
												className="text-sm text-body-muted"
											>
												Choose 1–20. Each outcome gets a random sample up to
												this limit. Smaller groups include every match. Rare
												outcomes may be overrepresented.
											</p>
										</div>
									) : method === "targeted" ? (
										<p className="text-sm text-body-muted">
											Capture all retained traces with the selected execution
											outcome, up to 100. Larger matches require narrower
											filters. Use this selection for discovery only.
										</p>
									) : method === "manual" ? (
										<label className="block text-sm">
											Trace IDs, separated by commas or lines
											<textarea
												className={`${input} mt-1`}
												name="trace_ids"
												required
												rows={3}
											/>
										</label>
									) : (
										<label className="block text-sm">
											Sample size
											<input
												className={`${input} mt-1`}
												name="sample_size"
												type="number"
												min="1"
												max="100"
												defaultValue="10"
												required
											/>
										</label>
									)}
									<div className="grid gap-3 min-[601px]:grid-cols-2">
										<label className="block text-sm">
											Trace ID prefix (optional)
											<input className={`${input} mt-1`} name="id_prefix" />
										</label>
										{method !== "stratified" && (
											<label className="block text-sm">
												Outcome
												<select
													className={`${input} mt-1`}
													name="outcome"
													required={method === "targeted"}
												>
													<option value="">
														{method === "targeted"
															? "Choose an outcome"
															: "Any"}
													</option>
													<option value="unknown">Unknown</option>
													<option value="running">Running</option>
													<option value="succeeded">Succeeded</option>
													<option value="failed">Failed</option>
													<option value="cancelled">Cancelled</option>
												</select>
											</label>
										)}
										<label className="block text-sm">
											Session ID (optional)
											<input className={`${input} mt-1`} name="session_id" />
										</label>
									</div>
									<button
										type="submit"
										className={button}
										disabled={createCohort.isPending}
									>
										Create cohort
									</button>
									{createCohort.isError && (
										<p
											role="alert"
											ref={(element) =>
												element?.scrollIntoView({ block: "nearest" })
											}
											className="text-sm text-destructive scroll-mb-4"
										>
											{createCohort.error.message}
										</p>
									)}
								</form>
							</details>
						</>
					)}
				</section>
			</div>
		</main>
	);
}

function OutcomeBreakdown({
	cohort,
}: {
	cohort: components["schemas"]["CohortResult"];
}) {
	return (
		<div className="mt-2 space-y-2">
			<p>Initial sample · up to {cohort.selection.per_outcome} per outcome</p>
			<table className="w-full text-left text-xs tabular-nums">
				<caption className="sr-only">
					Initial selection by execution outcome
				</caption>
				<thead>
					<tr>
						<th scope="col">Outcome</th>
						<th scope="col" className="text-right">
							Selected
						</th>
						<th scope="col" className="text-right">
							Chance of inclusion
						</th>
					</tr>
				</thead>
				<tbody>
					{cohort.strata?.map((group) => (
						<tr key={group.outcome} className="border-t border-rule">
							<th
								scope="row"
								className="py-2 font-medium capitalize text-foreground"
							>
								{group.outcome}
							</th>
							<td className="text-right">
								{group.trace_ids.length} of {group.frame_size}
							</td>
							<td className="text-right">
								{(group.inclusion_probability * 100).toFixed(2)}%
							</td>
						</tr>
					))}
				</tbody>
			</table>
			<p>
				Chances apply within each group of retained traces. Raw sample
				proportions can overstate rare outcomes.
			</p>
		</div>
	);
}

function AddMembers({
	projectId,
	studyId,
	cohortId,
}: {
	projectId: string;
	studyId: string;
	cohortId: string;
}) {
	const queryClient = useQueryClient();
	const [reason, setReason] = useState("");
	const [traceIds, setTraceIds] = useState("");
	const addition = useMutation({
		mutationFn: async () => {
			const { response } = await api.POST(
				"/api/v1/projects/{project_id}/analysis/studies/{study_id}/cohorts/{cohort_id}/additions",
				{
					params: {
						path: {
							project_id: projectId,
							study_id: studyId,
							cohort_id: cohortId,
						},
					},
					headers: await headers(),
					body: {
						reason,
						trace_ids: traceIds.split(/\s*,\s*|\s*\n\s*/).filter(Boolean),
					},
				},
			);
			if (!response.ok)
				throw new Error(
					"Could not add traces. Check the IDs, scope and cohort limit; at least one trace must be new.",
				);
		},
		onSuccess: () => {
			setReason("");
			setTraceIds("");
			void queryClient.invalidateQueries({
				queryKey: ["cohorts", projectId, studyId],
			});
		},
	});
	return (
		<details className="mt-3 text-sm">
			<summary className="cursor-pointer font-bold">Add traces</summary>
			<form
				className="mt-3 space-y-3"
				onSubmit={(event) => {
					event.preventDefault();
					addition.mutate();
				}}
			>
				<p className="text-body-muted">
					Add specific traces from the same scope. Existing members are kept;
					additions are separate from the initial selection.
				</p>
				<label className="block">
					Reason for adding
					<input
						className={`${input} mt-1`}
						value={reason}
						onChange={(event) => setReason(event.target.value)}
						required
						maxLength={2000}
					/>
				</label>
				<label className="block">
					Trace IDs to add, separated by commas or lines
					<textarea
						className={`${input} mt-1`}
						value={traceIds}
						onChange={(event) => setTraceIds(event.target.value)}
						required
						rows={2}
					/>
				</label>
				<button type="submit" className={button} disabled={addition.isPending}>
					Add to cohort
				</button>
				{addition.isError && <p role="alert">{addition.error.message}</p>}
				{addition.isSuccess && <p role="status">Traces added to the cohort.</p>}
			</form>
		</details>
	);
}
