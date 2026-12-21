import { useQuery } from "@tanstack/react-query";
import { useParams } from "@tanstack/react-router";
import createClient from "openapi-fetch";
import type { paths } from "@/api/schema";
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
	const query = { environment_id: environmentId, limit: 50, after };
	const traces = useQuery({
		queryKey: ["traces", projectId, environmentId, after],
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
		queryKey: ["spans", projectId, environmentId, traceId, spanAfter],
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
		queryKey: ["trace", projectId, environmentId, traceId],
		enabled: !!traceId && !captureId,
		retry: false,
		queryFn: async () => {
			const { data, response } = await api.GET(
				"/api/v1/projects/{project_id}/evidence/traces/{trace_id}",
				{
					params: {
						path: { project_id: projectId, trace_id: traceId ?? "" },
						query: { environment_id: environmentId },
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
		queryKey: ["span", projectId, environmentId, traceId, spanId],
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
						query: { environment_id: environmentId },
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
								environment_id: environmentId,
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
				body: { environment_id: environmentId },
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
	return (
		<main id="main-content" tabIndex={-1} className="p-5 min-[601px]:p-9">
			<header className="border-b border-rule pb-6">
				<p className="text-sm text-body-muted">Workspace / Explore</p>
				<h1 className="mt-3 font-editorial text-4xl font-bold">
					Explore traces
				</h1>
				<p className="mt-2 text-sm text-body-muted">
					Inspect evidence captured in this environment.
				</p>
				<p className="mt-2 text-sm text-body-muted">
					Older evidence without an environment is not shown here and cannot yet
					be inspected in Explore.
				</p>
			</header>
			<ExplorerLayout
				hasSelection={!!traceId}
				traces={
					<section aria-label="Traces">
						<h2 className="font-bold">Traces</h2>
						<TraceLookup
							onOpen={(id) => {
								window.location.href = link({
									trace: id,
									capture: null,
									span: null,
									spanAfter: null,
								});
							}}
						/>
						{traces.isPending && <p role="status">Loading traces…</p>}
						{traces.isError && <p role="alert">{traces.error.message}</p>}
						{traces.data?.length === 0 && (
							<p className="mt-4 text-sm">No traces in this environment yet.</p>
						)}
						<ul>
							{traces.data?.map((trace) => (
								<li key={trace.id} className="border-b border-rule py-3">
									<a
										className="font-mono text-sm break-all underline"
										href={link({
											trace: trace.id,
											capture: null,
											span: null,
											spanAfter: null,
										})}
									>
										{trace.id}
									</a>
									<p className="text-xs text-body-muted">
										Execution: {trace.outcome}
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
						<h2 className="font-bold">Trace details</h2>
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
								{shownTrace && (
									<dl className="mt-3 text-sm">
										<dt>Execution</dt>
										<dd>{shownTrace.outcome}</dd>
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
								{!captureId && (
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
								{shownSpans && (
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
