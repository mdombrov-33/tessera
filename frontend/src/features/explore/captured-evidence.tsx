import { useQuery } from "@tanstack/react-query";
import createClient from "openapi-fetch";
import type { ReactNode } from "react";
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

export function Operation({
	selected,
	children,
}: {
	selected: components["schemas"]["IngestSpan"];
	children?: ReactNode;
}) {
	return (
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
			{children}
		</section>
	);
}
