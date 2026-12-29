import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useParams } from "@tanstack/react-router";
import createClient from "openapi-fetch";
import { type FormEvent, useState } from "react";
import type { paths } from "@/api/schema";
import { getIdentity } from "@/features/identity/identity-api";

const api = createClient<paths>({
	baseUrl: window.location.origin,
	fetch: (request) => globalThis.fetch(request),
});
const input =
	"w-full rounded-sm border border-rule bg-[#f9f8f4] px-3 py-2.5 text-sm focus-visible:outline-2 focus-visible:outline-focus";
const button =
	"border border-ink bg-ink px-4 py-2 text-sm font-bold text-white disabled:opacity-50 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus";

async function headers() {
	const identity = await getIdentity();
	const csrf = "csrf_token" in identity ? identity.csrf_token : undefined;
	return csrf ? { "X-CSRF-Token": csrf } : {};
}

export function Analyze() {
	const { projectId, environmentId } = useParams({ strict: false }) as {
		projectId: string;
		environmentId: string;
	};
	const [selected, setSelected] = useState("");
	const [studyAfter, setStudyAfter] = useState<string | undefined>();
	const [cohortAfter, setCohortAfter] = useState<string | undefined>();
	const [method, setMethod] = useState<"manual" | "random">("manual");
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
			setSelected(data.id);
			setCohortAfter(undefined);
			void queryClient.invalidateQueries({ queryKey: ["studies", projectId] });
		},
	});
	const createCohort = useMutation({
		mutationFn: async (form: FormData) => {
			const outcome = String(form.get("outcome") || "");
			const { data, response } = await api.POST(
				"/api/v1/projects/{project_id}/analysis/studies/{study_id}/cohorts",
				{
					params: { path: cohortPath },
					headers: await headers(),
					body: {
						purpose: String(form.get("purpose") || ""),
						kind: String(form.get("kind")) as "discovery" | "measurement",
						environment_id: environmentId,
						unscoped: false,
						method,
						trace_ids:
							method === "manual"
								? String(form.get("trace_ids") || "")
										.split(/\s*,\s*|\s*\n\s*/)
										.filter(Boolean)
								: [],
						sample_size:
							method === "random" ? Number(form.get("sample_size")) : null,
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
	return (
		<main
			id="main-content"
			className="mx-auto max-w-6xl px-5 py-8 min-[601px]:px-8"
		>
			<p className="text-sm text-body-muted">Workspace / Analyze</p>
			<h1 className="mt-2 font-editorial text-4xl font-bold">
				Analysis studies
			</h1>
			<p className="mt-3 max-w-2xl text-sm text-body-muted">
				Collect evidence for an investigation. A cohort keeps the selected trace
				versions and how they were chosen.
			</p>
			<div className="mt-8 grid gap-8 min-[901px]:grid-cols-[minmax(220px,0.8fr)_minmax(0,1.6fr)]">
				<section
					aria-labelledby="studies-heading"
					className="border border-rule bg-[#f7f5ef] p-5"
				>
					<h2
						id="studies-heading"
						className="font-editorial text-2xl font-bold"
					>
						Studies
					</h2>
					{studies.isPending && (
						<p className="mt-4 text-sm">Loading studies…</p>
					)}
					{studies.isError && (
						<p role="alert" className="mt-4 text-sm">
							Could not load studies.
						</p>
					)}
					{studies.data?.length === 0 && (
						<p className="mt-4 text-sm text-body-muted">
							No studies yet. Start one below.
						</p>
					)}
					<ul className="mt-4 divide-y divide-rule">
						{studies.data?.map((study) => (
							<li key={study.id}>
								<button
									type="button"
									onClick={() => {
										setSelected(study.id);
										setCohortAfter(undefined);
									}}
									aria-pressed={selected === study.id}
									className={`w-full px-3 py-3 text-left text-sm ${selected === study.id ? "bg-selection font-bold" : "hover:bg-white/50"}`}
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
					<form
						onSubmit={submitStudy}
						className="mt-6 space-y-3 border-t border-rule pt-5"
					>
						<h3 className="font-bold">New study</h3>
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
				</section>
				<section
					aria-labelledby="cohorts-heading"
					className="min-h-60 border border-rule bg-[#f7f5ef] p-5"
				>
					<h2
						id="cohorts-heading"
						className="font-editorial text-2xl font-bold"
					>
						Cohorts
					</h2>
					{!selected && (
						<p className="mt-4 text-sm text-body-muted">
							Select a study to view or create a cohort.
						</p>
					)}
					{selected && (
						<>
							<p className="mt-2 text-sm text-body-muted">
								Selection is limited to this environment and retained traces. It
								does not establish population representativeness.
							</p>
							{cohorts.isPending && (
								<p className="mt-4 text-sm">Loading cohorts…</p>
							)}
							{cohorts.isError && (
								<p role="alert" className="mt-4 text-sm">
									Could not load cohorts.
								</p>
							)}
							{cohorts.data?.length === 0 && (
								<p className="mt-4 text-sm text-body-muted">
									No cohorts in this study yet.
								</p>
							)}
							<ul className="mt-4 divide-y divide-rule">
								{cohorts.data?.map((cohort) => (
									<li key={cohort.id} className="py-4">
										<h3 className="font-bold">{cohort.purpose}</h3>
										<p className="mt-1 text-sm text-body-muted">
											{cohort.selection.kind} · {cohort.selection.method} ·{" "}
											{cohort.members.length} traces · initial frame of{" "}
											{cohort.frame_size} matching retained traces ·{" "}
											{cohort.selection.unscoped
												? "unscoped"
												: `environment ${cohort.selection.environment_id}`}
										</p>
										<details className="mt-3 text-sm">
											<summary className="cursor-pointer font-bold">
												Selection details
											</summary>
											<div className="mt-2 grid gap-1 text-body-muted">
												<div>
													Created {new Date(cohort.created_at).toLocaleString()}{" "}
													by {cohort.created_by}
												</div>
												<div>
													Session: {cohort.selection.session_id || "Any"}
												</div>
												<div>
													Trace ID prefix: {cohort.selection.id_prefix || "Any"}
												</div>
												<div>Outcome: {cohort.selection.outcome || "Any"}</div>
												<div>
													Initial selection inclusion probability within the
													matching retained traces:{" "}
													{cohort.inclusion_probability === null
														? "Unknown"
														: `${(cohort.inclusion_probability * 100).toFixed(2)}%`}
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
										<ul className="mt-2 space-y-1">
											{cohort.members.map((member) => (
												<li key={member.trace_id}>
													<a
														className="font-mono text-sm underline"
														href={`/projects/${encodeURIComponent(projectId)}/environments/${encodeURIComponent(cohort.selection.environment_id ?? environmentId)}/explore?trace=${encodeURIComponent(member.trace_id)}&capture=${encodeURIComponent(member.capture_id)}${cohort.selection.unscoped ? "&scope=unscoped" : ""}`}
													>
														{member.trace_id}
													</a>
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
							<form
								onSubmit={(event) => {
									event.preventDefault();
									createCohort.mutate(new FormData(event.currentTarget));
								}}
								className="mt-6 space-y-3 border-t border-rule pt-5"
							>
								<h3 className="font-bold">New cohort</h3>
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
										<select className={`${input} mt-1`} name="kind">
											<option value="discovery">Discovery</option>
											<option value="measurement">Measurement</option>
										</select>
									</label>
									<label className="block text-sm">
										Selection method
										<select
											className={`${input} mt-1`}
											value={method}
											onChange={(event) =>
												setMethod(event.target.value as "manual" | "random")
											}
										>
											<option value="manual">Manual</option>
											<option value="random">Random sample</option>
										</select>
									</label>
								</div>
								{method === "manual" ? (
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
									<label className="block text-sm">
										Outcome
										<select className={`${input} mt-1`} name="outcome">
											<option value="">Any</option>
											<option value="unknown">Unknown</option>
											<option value="running">Running</option>
											<option value="succeeded">Succeeded</option>
											<option value="failed">Failed</option>
											<option value="cancelled">Cancelled</option>
										</select>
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
									<p role="alert" className="text-sm">
										{createCohort.error.message}
									</p>
								)}
							</form>
						</>
					)}
				</section>
			</div>
		</main>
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
					additions are not part of the initial random sample.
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
