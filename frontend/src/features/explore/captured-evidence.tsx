import { useQuery } from "@tanstack/react-query";
import createClient from "openapi-fetch";
import { type ReactNode, useEffect, useRef } from "react";
import type { components, paths } from "@/api/schema";

const api = createClient<paths>({
	baseUrl: window.location.origin,
	fetch: (request) => globalThis.fetch(request),
});
export function useCapture(
	projectId: string,
	environmentId: string,
	unscoped: boolean,
	traceId: string | null,
	captureId: string | null,
	spanAfter: string | null,
	spanId: string | null,
) {
	const scope = unscoped
		? { unscoped: true }
		: { environment_id: environmentId };
	return useQuery({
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
}

type Trace = components["schemas"]["IngestTrace"];
type Span = components["schemas"]["IngestSpan"];

function Value({ label, value }: { label: string; value: unknown }) {
	return (
		<div className="min-w-0 space-y-1">
			<h4 className="text-xs font-medium text-body-muted">{label}</h4>
			{value === undefined || value === null ? (
				<p className="text-body-muted">Unavailable</p>
			) : value === "" ? (
				<p className="text-body-muted">Empty text</p>
			) : typeof value === "string" ? (
				<p className="whitespace-pre-wrap wrap-anywhere">{value}</p>
			) : (
				<details open>
					<summary className="cursor-pointer text-xs text-body-muted">
						Structured data
					</summary>
					<pre className="whitespace-pre-wrap wrap-anywhere text-xs font-mono bg-inset rounded p-3">
						{JSON.stringify(value, null, 2)}
					</pre>
				</details>
			)}
		</div>
	);
}

export function TraceExchange({ trace }: { trace: Trace }) {
	const content = trace.content;
	if (!content)
		return (
			<p className="mt-3 text-xs text-body-muted">
				No request or reply was captured.
			</p>
		);
	return (
		<section
			aria-label="Request and reply"
			className="grid gap-4 mt-4 border-l-2 border-rule pl-4 text-sm"
		>
			<Value label="Request" value={content.request} />
			<Value label="Application reply" value={content.reply} />
			{content.redacted && (
				<p className="text-body-muted">
					Some content was redacted at the source.
				</p>
			)}
		</section>
	);
}

function OperationEvidence({
	content,
	onSelect,
}: {
	content: NonNullable<Span["content"]>;
	onSelect: (id: string) => void;
}) {
	return (
		<div className="grid gap-4 my-4 text-sm wrap-anywhere">
			{content.status && (
				<p data-outcome={content.status}>Operation {content.status}</p>
			)}
			{content.error && <Value label="Error" value={content.error} />}
			{content.redacted && <p>Some content was redacted at the source.</p>}
			{content.kind === "generation" && (
				<>
					<div className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-body-muted">
						<span>{content.model ?? "Model unavailable"}</span>
						{content.input_tokens != null && (
							<span>{content.input_tokens} input tokens</span>
						)}
						{content.output_tokens != null && (
							<span>{content.output_tokens} output tokens</span>
						)}
						{content.finish_reason && (
							<span>Finish reason {content.finish_reason}</span>
						)}
					</div>
					<section aria-label="Model input">
						<h4 className="font-semibold mb-2">Model input</h4>
						{content.messages?.length ? (
							content.messages.map((message, index) => (
								<div
									className="border-l-2 border-rule pl-3 mb-3"
									// biome-ignore lint/suspicious/noArrayIndexKey: immutable evidence is ordered and may repeat.
									key={index}
								>
									<Value
										label={
											message.name
												? `${message.role} · ${message.name}`
												: message.role
										}
										value={message.text}
									/>
								</div>
							))
						) : (
							<p>{content.messages ? "No messages" : "Unavailable"}</p>
						)}
					</section>
					<Value label="Model output" value={content.output} />
					{content.parameters && (
						<Value label="Model parameters" value={content.parameters} />
					)}
				</>
			)}
			{content.kind === "tool" && (
				<>
					<p className="font-mono">{content.tool}</p>
					<Value label="Arguments" value={content.arguments} />
					<Value label="Tool result" value={content.result} />
				</>
			)}
			{content.kind === "retrieval" && (
				<>
					<Value label="Search query" value={content.query} />
					<h4 className="font-medium">Retrieved passages</h4>
					{content.passages?.length ? (
						content.passages.map((passage, index) => (
							<Value
								// biome-ignore lint/suspicious/noArrayIndexKey: immutable evidence is ordered and may repeat.
								key={index}
								label={passage.source ?? "Source unavailable"}
								value={passage.text}
							/>
						))
					) : (
						<p>{content.passages ? "No passages" : "Unavailable"}</p>
					)}
				</>
			)}
			{content.kind === "custom" && (
				<>
					<Value label="Input" value={content.input} />
					<Value label="Output" value={content.output} />
				</>
			)}
			{content.links.length > 0 && (
				<div className="flex flex-wrap gap-2">
					<span>Linked operations</span>
					{content.links.map((id) => (
						<button
							type="button"
							key={id}
							className="underline text-primary"
							onClick={() => onSelect(id)}
						>
							{id}
						</button>
					))}
				</div>
			)}
		</div>
	);
}

export function Operation({
	selected,
	children,
	onSelect,
}: {
	selected: Span;
	onSelect: (id: string) => void;
	children?: ReactNode;
}) {
	const metadata = (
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
	);
	const panel = useRef<HTMLElement>(null);
	useEffect(() => {
		if (selected.content) panel.current?.scrollIntoView?.({ block: "start" });
	}, [selected.content]);
	return (
		<section
			key={selected.id}
			ref={panel}
			className="inspect mt-6 border-t border-rule pt-4"
		>
			<h3 className="font-bold">Selected operation</h3>
			{selected.content && (
				<>
					<p className="mt-2 text-primary font-medium wrap-anywhere">
						{selected.name}
					</p>
					<OperationEvidence content={selected.content} onSelect={onSelect} />
					<details>
						<summary className="cursor-pointer text-sm text-body-muted">
							Operation metadata
						</summary>
						{metadata}
					</details>
				</>
			)}
			{!selected.content && (
				<>
					{metadata}
					<p className="text-sm mt-2 text-body-muted">
						No operation content was captured.
					</p>
					{children}
				</>
			)}
		</section>
	);
}
