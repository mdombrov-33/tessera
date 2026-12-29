import { useQuery } from "@tanstack/react-query";
import { useParams } from "@tanstack/react-router";
import createClient from "openapi-fetch";
import { useContext, useState } from "react";
import type { paths } from "@/api/schema";
import { LocalLink, Navigation, useDesktopPreview } from "@/app/navigation";
import { CaptureMark, TraceMark } from "@/components/layout/marks";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Pending } from "@/components/ui/pending";
import { getIdentity } from "@/features/identity/identity-api";
import { ExplorerLayout, ShowTrace } from "./layout";
import { SpanDiagnostics } from "./span-diagnostics";
import { SpanTimeline } from "./span-timeline";

import { TraceLookup } from "./trace-lookup";

const api = createClient<paths>({
	baseUrl: window.location.origin,
	fetch: (request) => globalThis.fetch(request),
});

export function Explore() {
	const { projectId, environmentId } = useParams({ strict: false }) as {
		projectId: string;
		environmentId: string;
	};
	const { go, search } = useContext(Navigation);
	const url = new URL(window.location.href);
	if (search !== undefined) url.search = search;
	const [saving, save] = useState(false);
	const [failed, fail] = useState<string>();
	const traceId = url.searchParams.get("trace");
	const spanId = url.searchParams.get("span");
	const captureId = url.searchParams.get("capture");
	const after = url.searchParams.get("after");
	const spanAfter = url.searchParams.get("spanAfter");
	const unscoped = url.searchParams.get("scope") === "unscoped";
	const sessionId = url.searchParams.get("session");
	const sessionAfter = url.searchParams.get("sessionAfter");
	const prefix = url.searchParams.get("prefix") ?? "";
	const outcome = url.searchParams.get("outcome") ?? "";
	const scope = unscoped
		? { unscoped: true }
		: { environment_id: environmentId };
	const query = {
		...scope,
		limit: 50,
		after,
		session_id: sessionId,
		id_prefix: prefix || undefined,
		outcome: (outcome || undefined) as
			| "unknown"
			| "running"
			| "succeeded"
			| "failed"
			| "cancelled"
			| undefined,
	};
	const sessions = useQuery({
		queryKey: ["sessions", projectId, environmentId, unscoped, sessionAfter],
		retry: false,
		queryFn: async () => {
			const { data, response } = await api.GET(
				"/api/v1/projects/{project_id}/evidence/sessions",
				{
					params: {
						path: { project_id: projectId },
						query: { ...scope, limit: 50, after: sessionAfter },
					},
				},
			);
			if (!response.ok || !data) throw new Error("Could not load sessions.");
			return data;
		},
	});
	const traces = useQuery({
		queryKey: [
			"traces",
			projectId,
			environmentId,
			unscoped,
			after,
			sessionId,
			prefix,
			outcome,
		],
		retry: false,
		queryFn: async () => {
			const { data, response } = await api.GET(
				"/api/v1/projects/{project_id}/evidence/traces",
				{ params: { path: { project_id: projectId }, query } },
			);
			if (!response.ok || !data)
				throw new Error(
					response.status === 403
						? "You do not have access to this evidence."
						: "Could not load traces.",
				);
			return data;
		},
	});
	useDesktopPreview("trace", traces.data?.[0]?.id);
	const spans = useQuery({
		queryKey: ["spans", projectId, environmentId, unscoped, traceId, spanAfter],
		enabled: !!traceId && !captureId,
		retry: false,
		queryFn: async () => {
			const { data, response } = await api.GET(
				"/api/v1/projects/{project_id}/evidence/traces/{trace_id}/spans",
				{
					params: {
						path: { project_id: projectId, trace_id: traceId ?? "" },
						query: { ...query, after: spanAfter },
					},
				},
			);
			if (!response.ok || !data)
				throw new Error(
					response.status === 404
						? "This trace is unavailable in this environment."
						: "Could not load spans.",
				);
			return data;
		},
	});
	const currentTrace = useQuery({
		queryKey: ["trace", projectId, environmentId, unscoped, traceId],
		enabled: !!traceId && !captureId,
		retry: false,
		queryFn: async () => {
			const { data, response } = await api.GET(
				"/api/v1/projects/{project_id}/evidence/traces/{trace_id}",
				{
					params: {
						path: { project_id: projectId, trace_id: traceId ?? "" },
						query: scope,
					},
				},
			);
			if (!response.ok || !data)
				throw new Error(
					response.status === 404
						? "This trace is unavailable in this environment."
						: response.status === 403
							? "You do not have access to this evidence."
							: "Could not load trace.",
				);
			return data;
		},
	});
	const currentSpan = useQuery({
		queryKey: ["span", projectId, environmentId, unscoped, traceId, spanId],
		enabled: !!traceId && !!spanId && !captureId,
		retry: false,
		queryFn: async () => {
			const { data, response } = await api.GET(
				"/api/v1/projects/{project_id}/evidence/traces/{trace_id}/spans/{span_id}",
				{
					params: {
						path: {
							project_id: projectId,
							trace_id: traceId ?? "",
							span_id: spanId ?? "",
						},
						query: scope,
					},
				},
			);
			if (!response.ok || !data)
				throw new Error(
					response.status === 404
						? "The selected span is unavailable in this environment."
						: response.status === 403
							? "You do not have access to this evidence."
							: "Could not load selected span.",
				);
			return data;
		},
	});
	const capture = useQuery({
		queryKey: [
			"capture",
			projectId,
			environmentId,
			unscoped,
			traceId,
			captureId,
			spanAfter,
			spanId,
		],
		enabled: !!traceId && !!captureId,
		retry: false,
		queryFn: async () => {
			const { data, response } = await api
				.GET(
					"/api/v1/projects/{project_id}/evidence/traces/{trace_id}/captures/{capture_id}",
					{
						params: {
							path: {
								project_id: projectId,
								trace_id: traceId ?? "",
								capture_id: captureId ?? "",
							},
							query: {
								...scope,
								after: spanAfter ?? undefined,
								selected: spanId ?? undefined,
							},
						},
					},
				)
				.catch(() => {
					throw new Error("Could not load capture.");
				});
			if (!response.ok || !data)
				throw new Error(
					response.status === 403
						? "You do not have access to this capture."
						: response.status === 404
							? "This capture is unavailable in this environment."
							: "Could not load capture.",
				);
			return data;
		},
	});
	async function createCapture() {
		const origin = window.location.href;
		save(true);
		fail(undefined);
		try {
			const identity = await getIdentity();
			const csrf = "csrf_token" in identity ? identity.csrf_token : undefined;
			const { data, response } = await api.POST(
				"/api/v1/projects/{project_id}/evidence/traces/{trace_id}/captures",
				{
					params: { path: { project_id: projectId, trace_id: traceId ?? "" } },
					body: { ...scope, unscoped },
					headers: csrf ? { "X-CSRF-Token": csrf } : {},
				},
			);
			if (!response.ok || !data) {
				fail(origin);
				return;
			}
			if (origin === window.location.href)
				go(link({ capture: data.id, spanAfter: null }));
		} catch {
			fail(origin);
		} finally {
			save(false);
		}
	}
	function link(changes: Record<string, string | null>) {
		const next = new URLSearchParams(url.search);
		for (const [key, value] of Object.entries(changes))
			value === null ? next.delete(key) : next.set(key, value);
		const search = next.toString();
		return `${url.pathname}${search ? `?${search}` : ""}`;
	}
	const selected = captureId
		? (capture.data?.selected_span ??
			capture.data?.spans.find((span) => span.id === spanId))
		: currentSpan.isError
			? undefined
			: currentSpan.data;
	const shownTrace = captureId
		? capture.isError
			? undefined
			: capture.data?.trace
		: currentTrace.isError
			? undefined
			: currentTrace.data;
	const shownSpans = captureId
		? capture.data?.spans
		: spans.isError
			? undefined
			: spans.data;
	const sessionMismatch =
		!!sessionId && !!shownTrace && shownTrace.session_id !== sessionId;
	return (
		<main
			id="main-content"
			tabIndex={-1}
			className="relative flex flex-col min-h-0 h-full"
		>
			<header className="flex shrink-0 items-center gap-3 border-b border-rule px-5 min-h-12 py-2 text-xs">
				<h1 className="text-base font-semibold">Explore traces</h1>
				<span className={unscoped ? "text-body-muted" : "sr-only"}>
					{unscoped
						? "Inspecting unscoped evidence: its environment is unknown."
						: "Older evidence without an environment is available separately as unscoped evidence."}
				</span>
				<LocalLink
					title="Older evidence without an environment is listed separately."
					className="ml-auto text-body-muted mr-0 min-[901px]:mr-24"
					href={link({
						scope: unscoped ? null : "unscoped",
						trace: null,
						span: null,
						capture: null,
						after: null,
						spanAfter: null,
						session: null,
						sessionAfter: null,
					})}
				>
					{unscoped ? "Show this environment" : "Show unscoped evidence"}
				</LocalLink>
			</header>
			<ExplorerLayout
				hasSelection={!!traceId}
				selection={traceId}
				traces={
					<section aria-label="Traces">
						<h2 className="sr-only">Traces</h2>
						<details
							open={!!sessionId || !!sessionAfter}
							className="border-b border-rule pb-3"
						>
							<summary className="cursor-pointer text-sm font-medium">
								Sessions {sessions.data ? `(${sessions.data.length})` : ""}
							</summary>
							{sessions.isPending && <Pending label="Loading sessions…" />}
							{sessions.isError && <p role="alert">{sessions.error.message}</p>}
							{sessions.data?.length === 0 && (
								<p className="mt-2 text-sm text-body-muted">
									No recorded sessions on this page.
								</p>
							)}
							<ul
								className="mt-3 flex max-h-32 flex-wrap gap-2 overflow-y-auto text-sm"
								aria-label="Recorded sessions"
							>
								{!sessions.isError &&
									sessions.data?.map((id) => (
										<li key={id}>
											<LocalLink
												className="inline-block rounded-sm bg-muted px-2.5 py-1 text-xs font-medium break-all text-ink hover:bg-selection focus-visible:outline-2 focus-visible:outline-focus"
												href={link({
													session: id,
													after: null,
													trace: null,
													span: null,
													capture: null,
													spanAfter: null,
												})}
											>
												{id}
											</LocalLink>
										</li>
									))}
							</ul>
							{sessions.data?.length === 50 && (
								<LocalLink
									className="underline mr-4"
									href={link({ sessionAfter: sessions.data[49] })}
								>
									Next sessions
								</LocalLink>
							)}
							{sessionAfter && (
								<LocalLink
									className="underline"
									href={link({ sessionAfter: null })}
								>
									First sessions
								</LocalLink>
							)}
							{sessionId && (
								<p className="mt-2 text-sm">
									Session: {sessionId} ·{" "}
									<LocalLink
										className="underline"
										href={link({ session: null, after: null })}
									>
										Show all traces
									</LocalLink>
								</p>
							)}
						</details>

						<details className="mt-3 border-b border-rule pb-3">
							<summary className="cursor-pointer text-sm font-medium">
								Filter or find a trace
							</summary>
							<form
								key={`${prefix}:${outcome}`}
								onSubmit={(event) => {
									event.preventDefault();
									const form = new FormData(event.currentTarget);
									go(
										link({
											prefix: String(form.get("prefix")) || null,
											outcome: String(form.get("outcome")) || null,
											trace: null,
											capture: null,
											span: null,
											after: null,
											spanAfter: null,
										}),
									);
								}}
								action={url.pathname}
								method="get"
								className="mt-3 grid grid-cols-2 items-end gap-2"
							>
								{unscoped && (
									<input type="hidden" name="scope" value="unscoped" />
								)}
								{sessionId && (
									<input type="hidden" name="session" value={sessionId} />
								)}
								<label
									htmlFor="trace-prefix"
									className="block text-xs font-medium text-body-muted"
								>
									Trace ID starts with{" "}
									<Input
										id="trace-prefix"
										className="mt-1.5 h-9 rounded-sm bg-inset"
										name="prefix"
										defaultValue={prefix}
									/>
								</label>
								<label className="block text-xs font-medium text-body-muted">
									Execution status{" "}
									<select
										className="mt-1.5 block h-9 w-full rounded-sm border border-rule bg-inset px-2 text-sm text-ink focus-visible:outline-2 focus-visible:outline-focus"
										name="outcome"
										defaultValue={outcome}
									>
										<option value="">Any</option>
										<option value="unknown">Unknown</option>
										<option value="running">Running</option>
										<option value="succeeded">Succeeded</option>
										<option value="failed">Failed</option>
										<option value="cancelled">Cancelled</option>
									</select>
								</label>
								<Button
									className="col-span-2 justify-self-start rounded-sm"
									variant="secondary"
									type="submit"
								>
									Apply filters
								</Button>
							</form>
							<TraceLookup
								onOpen={(id) => {
									go(
										link({
											trace: id,
											session: null,
											capture: null,
											span: null,
											spanAfter: null,
										}),
									);
								}}
							/>
						</details>
						{traces.isPending && <Pending label="Loading traces…" />}
						{traces.isError && (
							<p role="alert">
								{traces.error.message}{" "}
								<button type="button" onClick={() => traces.refetch()}>
									Retry
								</button>
							</p>
						)}
						{traces.data?.length === 0 && (
							<p className="mt-4 text-sm">
								{sessionId
									? "No matching traces. This session may be unavailable in the selected scope."
									: "No matching traces in the selected scope."}
							</p>
						)}
						{(prefix || outcome) && (
							<LocalLink
								className="mt-3 block text-xs text-primary"
								href={link({ prefix: null, outcome: null, after: null })}
							>
								Clear filters · {prefix} {outcome}
							</LocalLink>
						)}
						<ul className="mt-2 -mx-4">
							{!traces.isError &&
								traces.data?.map((trace) => (
									<li key={trace.id}>
										<TraceRow
											className="evidence-row"
											aria-label={trace.id}
											aria-current={traceId === trace.id}
											href={link({
												trace: trace.id,
												capture: null,
												span: null,
												spanAfter: null,
											})}
										>
											<span className="font-mono text-[13px] font-medium">
												{trace.id}
											</span>
											<span className="flex gap-2 justify-between mt-1 text-xs text-body-muted">
												<span data-outcome={trace.outcome}>
													<span className="sr-only">Execution: </span>
													{trace.outcome}
												</span>
												<span>{trace.session_id ?? "No recorded session"}</span>
											</span>
										</TraceRow>
									</li>
								))}
						</ul>
						{traces.data?.length === 50 && (
							<LocalLink
								className="mt-4 inline-block underline"
								href={link({
									after: traces.data[49].id,
									capture: null,
									spanAfter: null,
									trace: null,
									span: null,
								})}
							>
								Next page
							</LocalLink>
						)}
						{after && (
							<LocalLink
								className="mt-4 ml-4 inline-block underline"
								href={link({
									after: null,
									trace: null,
									span: null,
									capture: null,
									spanAfter: null,
								})}
							>
								First page
							</LocalLink>
						)}
					</section>
				}
				details={
					<section aria-label="Trace details">
						<h2 className="sr-only">Trace details</h2>
						{!traceId && (
							<div className="grid justify-items-center text-center gap-2 mt-[18vh]">
								<TraceMark size={40} className="text-primary" />
								<h3 className="text-lg font-medium">Inspect a trace</h3>
								<p className="text-body-muted">
									Select a trace to inspect its operations.
								</p>
								{traces.data?.[0] && (
									<LocalLink
										className="mt-2 text-primary"
										href={link({
											trace: traces.data[0].id,
											span: null,
											capture: null,
											spanAfter: null,
										})}
									>
										Open first trace →
									</LocalLink>
								)}
							</div>
						)}
						{traceId && (
							<>
								<p className="font-mono font-medium text-base break-all">
									{traceId}
								</p>
								{!captureId && currentTrace.isPending && (
									<Pending label="Loading trace…" />
								)}
								{!captureId && currentTrace.isError && (
									<div>
										<p role="alert">{currentTrace.error.message}</p>
										<button
											type="button"
											onClick={() => currentTrace.refetch()}
										>
											Retry
										</button>
									</div>
								)}
								{sessionMismatch && (
									<p role="alert">
										This trace is unavailable in the selected session.
									</p>
								)}
								{shownTrace && !sessionMismatch && (
									<dl className="mt-4 grid grid-cols-[auto_minmax(0,1fr)] gap-x-5 gap-y-1.5 border-y border-rule py-3 text-[13px] [&_dt]:text-body-muted [&_dd]:min-w-0 [&_dd]:break-words">
										<dt>Execution</dt>
										<dd data-outcome={shownTrace.outcome}>
											{shownTrace.outcome}
										</dd>
										<dt>Session</dt>
										<dd>
											{shownTrace.session_id ? (
												<LocalLink
													className="underline break-all"
													href={link({
														session: shownTrace.session_id,
														after: null,
													})}
												>
													{shownTrace.session_id}
												</LocalLink>
											) : (
												"No recorded session"
											)}
										</dd>
										<dt>Started</dt>
										<dd>{shownTrace.started_at ?? "Unavailable"}</dd>
										<dt>Ended</dt>
										<dd>{shownTrace.ended_at ?? "Unavailable"}</dd>
									</dl>
								)}
								<div className="my-3 flex justify-between gap-2 items-center">
									<p className="text-xs text-body-muted">
										{captureId
											? "Showing captured evidence."
											: "Showing current evidence."}
									</p>
									{!captureId && shownTrace && !sessionMismatch && (
										<button
											type="button"
											className="flex gap-1.5 items-center rounded-md border border-rule px-3 py-1.5 hover:bg-muted text-xs font-medium"
											disabled={saving}
											onClick={createCapture}
										>
											<CaptureMark size={15} />
											{saving ? "Creating…" : "Create stable link"}
										</button>
									)}
									{captureId && (
										<LocalLink
											className="flex gap-1.5 items-center rounded-md border border-rule px-3 py-1.5 hover:bg-muted text-xs font-medium"
											href={link({ capture: null })}
										>
											Show current evidence
										</LocalLink>
									)}
								</div>
								{failed === window.location.href && (
									<p role="alert">Could not capture this trace. Try again.</p>
								)}
								{captureId && capture.isPending && (
									<Pending label="Loading capture…" />
								)}
								{captureId && capture.isError && (
									<p role="alert">{capture.error.message}</p>
								)}
								{!captureId && spans.isPending && (
									<Pending label="Loading spans…" />
								)}
								{!captureId && spans.isError && (
									<p role="alert">{spans.error.message}</p>
								)}
								{shownSpans && shownTrace && !sessionMismatch && (
									<>
										<h3 className="mt-6 font-semibold">Operations</h3>
										<SpanTimeline
											spans={shownSpans}
											selectedId={spanId ?? undefined}
											onSelect={(id) => {
												go(link({ span: id }));
											}}
										/>
										{shownSpans?.length === 50 && (
											<p className="text-sm">
												Some operations may have parents on another page.
											</p>
										)}
										{shownSpans?.length === 50 && (
											<LocalLink
												className="mr-4 underline"
												href={link({
													spanAfter: shownSpans[49].id,
													span: null,
												})}
											>
												Next operations
											</LocalLink>
										)}
										{spanAfter && (
											<LocalLink
												className="underline"
												href={link({ spanAfter: null, span: null })}
											>
												First operations
											</LocalLink>
										)}
										{!captureId && spanId && currentSpan.isPending && (
											<Pending label="Loading selected span…" />
										)}
										{!captureId && spanId && currentSpan.isError && (
											<p role="status">{currentSpan.error.message}</p>
										)}
										{captureId && spanId && capture.data && !selected && (
											<p role="status">
												The selected span is unavailable in this capture.
											</p>
										)}
										{selected && (
											<section
												key={selected.id}
												className="inspect mt-6 border-t border-rule pt-4"
											>
												<h3 className="font-bold">Selected operation</h3>
												<dl className="mt-3 grid grid-cols-[auto_1fr] gap-x-5 gap-y-2 text-sm [&_dt]:text-body-muted">
													<dt>Name</dt>
													<dd>{selected.name}</dd>
													<dt>Identifier</dt>
													<dd className="font-mono break-all">{selected.id}</dd>
													<dt>Type</dt>
													<dd>{selected.semantic_type ?? "Unavailable"}</dd>
													<dt>Started</dt>
													<dd>{selected.started_at ?? "Unavailable"}</dd>
													<dt>Ended</dt>
													<dd>{selected.ended_at ?? "Unavailable"}</dd>
												</dl>
												<SpanDiagnostics
													projectId={projectId}
													environmentId={environmentId}
													unscoped={unscoped}
													traceId={traceId}
													spanId={selected.id}
												/>
											</section>
										)}
									</>
								)}
							</>
						)}
					</section>
				}
			/>
		</main>
	);
}

function TraceRow(props: React.ComponentProps<typeof LocalLink>) {
	const show = useContext(ShowTrace);
	return (
		<LocalLink
			{...props}
			onClick={(e) => {
				if (!e.metaKey && !e.ctrlKey && !e.shiftKey && !e.altKey) show();
			}}
		/>
	);
}
