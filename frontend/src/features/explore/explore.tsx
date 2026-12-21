import { useQuery } from "@tanstack/react-query";
import { useParams } from "@tanstack/react-router";
import createClient from "openapi-fetch";
import type { paths } from "@/api/schema";
import { ExplorerLayout } from "./layout";
import { SpanDiagnostics } from "./span-diagnostics";
import { SpanTimeline } from "./span-timeline";
import { SpanTree } from "./span-tree";
import { TraceLookup } from "./trace-lookup";

const api = createClient<paths>({ baseUrl: window.location.origin });

export function Explore() {
	const { projectId, environmentId } = useParams({ strict: false }) as {
		projectId: string;
		environmentId: string;
	};
	const url = new URL(window.location.href);
	const traceId = url.searchParams.get("trace");
	const spanId = url.searchParams.get("span");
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
		enabled: !!traceId,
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
		enabled: !!traceId,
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
		enabled: !!traceId && !!spanId,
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
	function link(changes: Record<string, string | null>) {
		const next = new URLSearchParams(url.search);
		for (const [key, value] of Object.entries(changes))
			value === null ? next.delete(key) : next.set(key, value);
		const search = next.toString();
		return `${url.pathname}${search ? `?${search}` : ""}`;
	}
	const selected = currentSpan.data;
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
								{currentTrace.isPending && <p role="status">Loading trace…</p>}
								{currentTrace.isError && (
									<p role="alert">{currentTrace.error.message}</p>
								)}
								{currentTrace.data && (
									<dl className="mt-3 text-sm">
										<dt>Execution</dt>
										<dd>{currentTrace.data.outcome}</dd>
										<dt>Started</dt>
										<dd>{currentTrace.data.started_at ?? "Unavailable"}</dd>
										<dt>Ended</dt>
										<dd>{currentTrace.data.ended_at ?? "Unavailable"}</dd>
									</dl>
								)}
								<p className="mt-2 text-xs text-body-muted">
									Showing current spans. A revision-specific span view is not
									available yet.
								</p>
								{spans.isPending && <p role="status">Loading spans…</p>}
								{spans.isError && <p role="alert">{spans.error.message}</p>}
								{spans.data && (
									<>
										<h3 className="mt-5 font-bold">Operations</h3>
										<SpanTree
											spans={spans.data}
											selectedId={spanId ?? undefined}
											onSelect={(id) => {
												window.location.href = link({ span: id });
											}}
										/>
										<SpanTimeline
											spans={spans.data}
											selectedId={spanId ?? undefined}
											onSelect={(id) => {
												window.location.href = link({ span: id });
											}}
										/>
										{spans.data.length === 50 && (
											<p className="text-sm">
												Some operations may have parents on another page.
											</p>
										)}
										{spans.data.length === 50 && (
											<a
												className="mr-4 underline"
												href={link({
													spanAfter: spans.data[49].id,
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
										{spanId && currentSpan.isPending && (
											<p role="status">Loading selected span…</p>
										)}
										{spanId && currentSpan.isError && (
											<p role="status">{currentSpan.error.message}</p>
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
