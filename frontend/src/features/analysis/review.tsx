import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import type { components } from "@/api/schema";
import { Button } from "@/components/ui/button";
import { Pending } from "@/components/ui/pending";
import {
	Operation,
	TraceExchange,
	useCapture,
} from "@/features/explore/captured-evidence";
import { SpanTimeline } from "@/features/explore/span-timeline";
import { api, headers } from "./api";

type Revision = components["schemas"]["ObservationRevision"];
type Draft = components["schemas"]["SaveObservation"];
const blank: Draft = {
	expected_revision: 0,
	text: "",
	first_failure: false,
	submitted: false,
};
const endpoint =
	"/api/v1/projects/{project_id}/analysis/studies/{study_id}/cohorts/{cohort_id}/members/{capture_id}/observations";

function History({
	rows,
	open,
	edit,
}: {
	rows: Revision[];
	open: (id: string | null) => void;
	edit?: (row: Revision) => void;
}) {
	const groups = new Map<string, Revision[]>();
	for (const row of rows) {
		const versions = groups.get(row.observation_id) ?? [];
		versions.push(row);
		groups.set(row.observation_id, versions);
	}
	return (
		<div className="divide-y divide-rule">
			{Array.from(groups, ([id, versions]) => (
				<article className="py-4 space-y-2" key={id}>
					{versions.map((row, index) => {
						const details = (
							<div key={row.revision} className="space-y-2 py-2">
								<p className="text-xs text-body-muted">
									Revision {row.revision} ·{" "}
									{row.submitted ? "Submitted" : "Private draft"} ·{" "}
									{new Date(row.saved_at).toLocaleString()} · {row.actor}
								</p>
								<p className="whitespace-pre-wrap">{row.text}</p>
								{row.first_failure && (
									<p className="font-medium">First meaningful failure</p>
								)}
								<button
									type="button"
									className="text-primary underline"
									onClick={() => open(row.span_id)}
								>
									Open {row.span_id ?? "whole trace"}
								</button>
							</div>
						);
						return index === 0 ? (
							<div key={row.revision}>
								{details}
								{edit && (
									<Button variant="outline" onClick={() => edit(row)}>
										{row.submitted ? "Revise" : "Resume draft"}
									</Button>
								)}
							</div>
						) : (
							<details key={row.revision}>
								<summary className="cursor-pointer text-body-muted">
									Revision {row.revision}
								</summary>
								{details}
							</details>
						);
					})}
				</article>
			))}
		</div>
	);
}

export function Review({
	projectId,
	environmentId,
	cohort,
	member,
	study,
	back,
}: {
	projectId: string;
	environmentId: string;
	cohort: components["schemas"]["CohortResult"];
	member: components["schemas"]["CohortMemberResult"];
	study: string;
	back: () => void;
}) {
	const [evidenceVisible, showEvidence] = useState(true);
	const [published, showPublished] = useState(false);
	const [after, page] = useState<string | null>(null);
	const [span, select] = useState<string | null>(null);
	const [draft, setDraft] = useState(blank);
	const [dirty, setDirty] = useState(false);
	const [saving, setSaving] = useState(false);
	const [status, setStatus] = useState("");
	const [conflict, setConflict] = useState(false);
	const capture = useCapture(
		projectId,
		cohort.selection.environment_id ?? environmentId,
		cohort.selection.unscoped ?? false,
		member.trace_id,
		member.capture_id,
		after,
		span,
	);
	const selected = capture.data?.selected_span;
	const params = {
		path: {
			project_id: projectId,
			study_id: cohort.study_id,
			cohort_id: cohort.id,
			capture_id: member.capture_id,
		},
		query: { trace: member.trace_id, published },
	};
	const history = useQuery({
		queryKey: ["observations", params],
		retry: false,
		gcTime: 0,
		queryFn: async () => {
			const { data } = await api.GET(endpoint, { params });
			if (!data) throw new Error("Could not load observations.");
			return data;
		},
	});
	const latest = history.data?.find(
		(row) => row.observation_id === draft.observation_id,
	);
	function change(values: Partial<Draft>) {
		setDraft({ ...draft, ...values });
		setDirty(true);
		setStatus("");
	}
	function edit(row: Revision) {
		if (dirty && !window.confirm("Discard unsaved changes?")) return;
		setDraft({
			observation_id: row.observation_id,
			expected_revision: row.revision,
			text: row.text,
			span_id: row.span_id,
			first_failure: row.first_failure,
			submitted: false,
		});
		select(row.span_id);
		setConflict(false);
		setDirty(false);
		setStatus("");
		document.getElementById("observation")?.focus();
	}
	async function save(submitted: boolean) {
		setSaving(true);
		try {
			const { data, response } = await api.POST(endpoint, {
				params,
				headers: await headers(),
				body: { ...draft, submitted },
			});
			if (response.status === 409) {
				setConflict(true);
				setStatus(
					"Another edit was saved. Compare the latest version below with your text.",
				);
				await history.refetch();
				return;
			}
			if (!data) {
				setStatus(
					response.status === 404
						? "Evidence unavailable. Your text is still here."
						: "Could not save. Check your text and try again.",
				);
				return;
			}
			setDraft(blank);
			setDirty(false);
			setStatus(submitted ? "Observation submitted" : "Private draft saved");
			await history.refetch();
		} catch {
			setStatus("Could not confirm the save. Your text is still here.");
		} finally {
			setSaving(false);
		}
	}
	return (
		<main
			id="main-content"
			className="flex h-full min-h-0 flex-col text-sm wrap-anywhere"
		>
			<header className="border-b border-rule px-5 py-3 flex flex-wrap gap-3 items-center">
				<Button
					variant="ghost"
					disabled={saving}
					onClick={() => {
						if (!dirty || window.confirm("Discard unsaved changes?")) back();
					}}
				>
					← Cohort
				</Button>
				<h1 className="font-semibold">
					{study} · {cohort.purpose}
				</h1>
				<Button
					variant="outline"
					className="ml-auto"
					disabled={saving}
					onClick={() => {
						showPublished(!published);
						showEvidence(false);
					}}
				>
					{published ? "Independent review" : "Published observations"}
				</Button>
				<Button
					className="min-[901px]:hidden"
					variant="outline"
					onClick={() => showEvidence(!evidenceVisible)}
				>
					{evidenceVisible ? "Observations" : "Evidence"}
				</Button>
			</header>
			<div className="grid min-h-0 flex-1 overflow-y-auto min-[901px]:grid-cols-2 min-[901px]:grid-rows-[minmax(0,1fr)]">
				<section
					id="capture-panel"
					className={`min-w-0 p-5 border-r border-rule min-[901px]:overflow-y-auto ${evidenceVisible ? "" : "max-[900px]:hidden"}`}
				>
					<h2 className="font-semibold">Captured trace</h2>
					<p className="font-mono mt-2">{member.trace_id}</p>
					<p className="text-xs text-body-muted font-mono">
						Capture {member.capture_id}
					</p>
					{capture.isPending && <Pending label="Loading capture…" />}
					{capture.isError && (
						<p role="alert">
							{capture.error.message}{" "}
							<button type="button" onClick={() => capture.refetch()}>
								Retry
							</button>
						</p>
					)}
					{capture.data && (
						<>
							<p className="mt-2">
								Execution {capture.data.trace.outcome ?? "unknown"} · Revision{" "}
								{capture.data.trace.revision}
							</p>
							<TraceExchange trace={capture.data.trace} />
							{selected ? (
								<Operation selected={selected} onSelect={select} />
							) : (
								span && (
									<p role="alert">Operation unavailable in this capture.</p>
								)
							)}
							<h3 className="mt-5 font-semibold">Operations</h3>
							{!capture.data.spans.length && <p>No operations on this page.</p>}
							<SpanTimeline
								spans={capture.data.spans}
								selectedId={span ?? undefined}
								onSelect={(id) => {
									select(id);
									document.getElementById("capture-panel")?.scrollTo(0, 0);
								}}
							/>
							<div className="flex gap-2 mt-3">
								{after && (
									<Button variant="outline" onClick={() => page(null)}>
										First operations
									</Button>
								)}
								{capture.data.spans.length === 50 && (
									<Button
										variant="outline"
										onClick={() => page(capture.data.spans[49].id)}
									>
										Next operations
									</Button>
								)}
							</div>
						</>
					)}
				</section>
				<section
					className={`min-w-0 p-5 min-[901px]:overflow-y-auto ${evidenceVisible ? "max-[900px]:hidden" : ""}`}
				>
					<h2 className="font-semibold">
						{published ? "Published observations" : "Independent review"}
					</h2>
					{history.isPending && <Pending label="Loading observations…" />}
					{history.isError && (
						<p role="alert">
							Could not load observations.{" "}
							<button type="button" onClick={() => history.refetch()}>
								Retry
							</button>
						</p>
					)}
					{!published && (
						<fieldset disabled={saving} className="space-y-3 mt-4">
							<label className="block">
								Observation
								<textarea
									id="observation"
									className="block w-full mt-1 rounded-sm border border-rule bg-inset p-3 focus-visible:outline-2 focus-visible:outline-focus"
									rows={5}
									maxLength={20000}
									value={draft.text}
									onChange={(e) => change({ text: e.target.value })}
								/>
							</label>
							<div className="flex flex-wrap gap-2 items-center">
								<span>Anchor</span>
								<button
									type="button"
									className="underline"
									onClick={() => select(draft.span_id ?? null)}
								>
									{draft.span_id ?? "Whole trace"}
								</button>
								{draft.span_id && (
									<Button
										variant="outline"
										onClick={() => change({ span_id: null })}
									>
										Use whole trace
									</Button>
								)}
								{selected && selected.id !== draft.span_id && (
									<Button
										variant="outline"
										onClick={() => change({ span_id: selected.id })}
									>
										Use selected operation
									</Button>
								)}
							</div>
							<label className="flex gap-2 items-center">
								<input
									type="checkbox"
									checked={draft.first_failure}
									onChange={(e) => change({ first_failure: e.target.checked })}
								/>
								First meaningful failure
							</label>
							<div className="flex flex-wrap gap-2">
								<Button
									variant="outline"
									disabled={!history.data || !capture.data || conflict}
									onClick={() => save(false)}
								>
									Save draft
								</Button>
								<Button
									disabled={
										!history.data ||
										!capture.data ||
										conflict ||
										!draft.text.trim()
									}
									onClick={() => save(true)}
								>
									Submit observation
								</Button>
								{draft.observation_id && (
									<Button
										variant="ghost"
										onClick={() => {
											setDraft(blank);
											setDirty(false);
											setConflict(false);
											setStatus("");
										}}
									>
										New observation
									</Button>
								)}
							</div>
							<p role="status">
								{saving
									? "Saving…"
									: status || (dirty ? "Unsaved changes" : "")}
							</p>
							{conflict && latest && (
								<Button
									variant="outline"
									onClick={() => {
										change({ expected_revision: latest.revision });
										setConflict(false);
									}}
								>
									Keep my edits on revision {latest.revision}
								</Button>
							)}
						</fieldset>
					)}
					{history.data?.length === 0 && (
						<p className="mt-4 text-body-muted">
							{published
								? "No submissions yet."
								: "No observations yet. This trace is unassessed."}
						</p>
					)}
					{history.data && (
						<History
							rows={history.data}
							open={(id) => {
								select(id);
								showEvidence(true);
								document.getElementById("capture-panel")?.scrollTo(0, 0);
							}}
							edit={published || saving ? undefined : edit}
						/>
					)}
				</section>
			</div>
		</main>
	);
}
