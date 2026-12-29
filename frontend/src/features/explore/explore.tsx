import { useQuery } from "@tanstack/react-query";
import { useParams } from "@tanstack/react-router";
import createClient from "openapi-fetch";
import type { paths } from "@/api/schema";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { getIdentity } from "@/features/identity/identity-api";
import { ExplorerLayout } from "./layout";
import { SpanDiagnostics } from "./span-diagnostics";
import { SpanTimeline } from "./span-timeline";
import { SpanTree } from "./span-tree";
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
	const url = new URL(window.location.href);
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
			window.alert("Could not capture this trace.");
			return;
		}
		window.location.href = link({ capture: data.id, spanAfter: null });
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
		: currentSpan.data;
	const shownTrace = captureId ? capture.data?.trace : currentTrace.data;
	const shownSpans = captureId ? capture.data?.spans : spans.data;
	const sessionMismatch =
		!!sessionId && !!shownTrace && shownTrace.session_id !== sessionId;
	return (
		<main
			id="main-content"
			tabIndex={-1}
			className="p-5 min-[601px]:p-7 min-[901px]:flex min-[901px]:h-full min-[901px]:min-h-0 min-[901px]:flex-col"
		>
			<header className="shrink-0 border-b border-rule pb-4">
				<p className="text-sm text-body-muted">Workspace / Explore</p>
				<h1 className="mt-2 font-editorial text-3xl font-bold">
					Explore traces
				</h1>
				<p className="mt-2 text-sm text-body-muted">
					{unscoped
						? "Inspecting unscoped evidence: its environment is unknown."
						: "Inspect evidence captured in this environment."}
				</p>
				<p className="mt-1 text-xs text-body-muted">
					Older evidence without an environment is available separately as
					unscoped evidence.
				</p>
				<a
					className="mt-2 inline-block text-xs text-body-muted underline underline-offset-2 hover:text-ink"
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
				</a>
			</header>
			<ExplorerLayout
				hasSelection={!!traceId}
				traces={
					<section aria-label="Traces">
						<details open className="border-b border-rule pb-3">
							<summary className="cursor-pointer text-sm font-semibold">
								Sessions {sessions.data ? `(${sessions.data.length})` : ""}
							</summary>
							{sessions.isPending && <p role="status">Loading sessions…</p>}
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
								{sessions.data?.map((id) => (
									<li key={id}>
										<a
											className="inline-block rounded-sm bg-[#e9e9dd] px-2.5 py-1 text-xs font-medium break-all text-[#3f4b28] hover:bg-[#dce3bc] focus-visible:outline-2 focus-visible:outline-focus"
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
										</a>
									</li>
								))}
							</ul>
							{sessions.data?.length === 50 && (
								<a
									className="underline mr-4"
									href={link({ sessionAfter: sessions.data[49] })}
								>
									Next sessions
								</a>
							)}
							{sessionAfter && (
								<a className="underline" href={link({ sessionAfter: null })}>
									First sessions
								</a>
							)}
							{sessionId && (
								<p className="mt-2 text-sm">
									Session: {sessionId} ·{" "}
									<a
										className="underline"
										href={link({ session: null, after: null })}
									>
										Show all traces
									</a>
								</p>
							)}
						</details>
						<h2 className="mt-4 font-editorial text-xl font-bold">Traces</h2>
						<details className="mt-2 border-b border-rule pb-3">
							<summary className="cursor-pointer text-xs font-semibold text-body-muted">
								Filter or find a trace
							</summary>
							<form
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
										className="mt-1.5 h-9 rounded-sm bg-white"
										name="prefix"
										defaultValue={prefix}
									/>
								</label>
								<label className="block text-xs font-medium text-body-muted">
									Execution status{" "}
									<select
										className="mt-1.5 block h-9 w-full rounded-sm border border-rule bg-white px-2 text-sm text-ink focus-visible:outline-2 focus-visible:outline-focus"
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
									window.location.href = link({
										trace: id,
										session: null,
										capture: null,
										span: null,
										spanAfter: null,
									});
								}}
							/>
						</details>
						{traces.isPending && <p role="status">Loading traces…</p>}
						{traces.isError && <p role="alert">{traces.error.message}</p>}
						{traces.data?.length === 0 && (
							<p className="mt-4 text-sm">
								{sessionId
									? "No matching traces. This session may be unavailable in the selected scope."
									: "No matching traces in the selected scope."}
							</p>
						)}
						<ul className="mt-2">
							{traces.data?.map((trace) => (
								<li
									key={trace.id}
									className={`border-b border-rule px-2 py-3 ${traceId === trace.id ? "border-l-2 border-l-[#677732] bg-[#e9edcf]" : "hover:bg-[#efeee6]"}`}
								>
									<a
										className="font-mono text-sm font-semibold break-all text-ink underline-offset-4 hover:underline focus-visible:outline-2 focus-visible:outline-focus"
										href={link({
											trace: trace.id,
											capture: null,
											span: null,
											spanAfter: null,
										})}
									>
										{trace.id}
									</a>
									<p className="mt-1.5 text-xs text-body-muted">
										<span
											className={`mr-2 inline-block rounded-sm px-1.5 py-0.5 font-semibold ${trace.outcome === "failed" ? "bg-[#f2dfd9] text-[#803d2c]" : trace.outcome === "succeeded" ? "bg-[#e5eada] text-[#435533]" : "bg-[#e8e7df] text-[#55554d]"}`}
										>
											Execution: {trace.outcome}
										</span>
										{trace.session_id
											? `Session: ${trace.session_id}`
											: "No recorded session"}
									</p>
								</li>
							))}
						</ul>
						{traces.data?.length === 50 && (
							<a
								className="mt-4 inline-block underline"
								href={link({
									after: traces.data[49].id,
									trace: null,
									span: null,
								})}
							>
								Next page
							</a>
						)}
						{after && (
							<a
								className="mt-4 ml-4 inline-block underline"
								href={link({ after: null, trace: null, span: null })}
							>
								First page
							</a>
						)}
					</section>
				}
				details={
					<section aria-label="Trace details">
						<h2 className="font-editorial text-xl font-bold">Trace details</h2>
						{!traceId && (
							<p className="mt-4 text-sm">
								Select a trace to inspect its operations.
							</p>
						)}
						{traceId && (
							<>
								<p className="mt-3 font-mono text-xs break-all">{traceId}</p>
								{!captureId && currentTrace.isPending && (
									<p role="status">Loading trace…</p>
								)}
								{!captureId && currentTrace.isError && (
									<p role="alert">{currentTrace.error.message}</p>
								)}
								{sessionMismatch && (
									<p role="alert">
										This trace is unavailable in the selected session.
									</p>
								)}
								{shownTrace && !sessionMismatch && (
									<dl className="mt-5 grid grid-cols-[auto_minmax(0,1fr)] gap-x-5 gap-y-2 border-y border-rule py-4 text-sm [&_dt]:text-body-muted [&_dd]:min-w-0 [&_dd]:break-words">
										<dt>Execution</dt>
										<dd>{shownTrace.outcome}</dd>
										<dt>Session</dt>
										<dd>
											{shownTrace.session_id ? (
												<a
													className="underline break-all"
													href={link({
														session: shownTrace.session_id,
														after: null,
													})}
												>
													{shownTrace.session_id}
												</a>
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
								<p className="mt-2 text-xs text-body-muted">
									{captureId
										? "Showing captured evidence."
										: "Showing current evidence."}
								</p>
								{!captureId && !sessionMismatch && (
									<button
										type="button"
										className="underline"
										onClick={createCapture}
									>
										Create stable link
									</button>
								)}
								{captureId && (
									<a className="underline" href={link({ capture: null })}>
										Show current evidence
									</a>
								)}
								{captureId && capture.isPending && (
									<p role="status">Loading capture…</p>
								)}
								{captureId && capture.isError && (
									<p role="alert">{capture.error.message}</p>
								)}
								{!captureId && spans.isPending && (
									<p role="status">Loading spans…</p>
								)}
								{!captureId && spans.isError && (
									<p role="alert">{spans.error.message}</p>
								)}
								{shownSpans && shownTrace && !sessionMismatch && (
									<>
										<h3 className="mt-5 font-bold">Operations</h3>
										<SpanTree
											spans={shownSpans}
											selectedId={spanId ?? undefined}
											onSelect={(id) => {
												window.location.href = link({ span: id });
											}}
										/>
										<SpanTimeline
											spans={shownSpans}
											selectedId={spanId ?? undefined}
											onSelect={(id) => {
												window.location.href = link({ span: id });
											}}
										/>
										{shownSpans?.length === 50 && (
											<p className="text-sm">
												Some operations may have parents on another page.
											</p>
										)}
										{shownSpans?.length === 50 && (
											<a
												className="mr-4 underline"
												href={link({
													spanAfter: shownSpans[49].id,
													span: null,
												})}
											>
												Next operations
											</a>
										)}
										{spanAfter && (
											<a
												className="underline"
												href={link({ spanAfter: null, span: null })}
											>
												First operations
											</a>
										)}
										{!captureId && spanId && currentSpan.isPending && (
											<p role="status">Loading selected span…</p>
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
											<section className="mt-6 border-t border-rule pt-4">
												<h3 className="font-bold">Selected operation</h3>
												<dl className="mt-3 text-sm">
													<dt>Name</dt>
													<dd>{selected.name}</dd>
													<dt className="mt-2">Identifier</dt>
													<dd className="font-mono break-all">{selected.id}</dd>
													<dt className="mt-2">Type</dt>
													<dd>{selected.semantic_type ?? "Unavailable"}</dd>
													<dt className="mt-2">Started</dt>
													<dd>{selected.started_at ?? "Unavailable"}</dd>
													<dt className="mt-2">Ended</dt>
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
