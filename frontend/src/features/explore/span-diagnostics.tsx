import { useQuery } from "@tanstack/react-query";
import createClient from "openapi-fetch";
import type { paths } from "@/api/schema";

const api = createClient<paths>({ baseUrl: window.location.origin });

export function SpanDiagnostics({
	projectId,
	environmentId,
	unscoped = false,
	traceId,
	spanId,
}: {
	projectId: string;
	environmentId: string;
	unscoped?: boolean;
	traceId: string;
	spanId: string;
}) {
	const query = useQuery({
		queryKey: [
			"span-diagnostics",
			projectId,
			environmentId,
			unscoped,
			traceId,
			spanId,
		],
		retry: false,
		queryFn: async () => {
			const { data, response } = await api.GET(
				"/api/v1/projects/{project_id}/evidence/traces/{trace_id}/spans/{span_id}/diagnostics",
				{
					params: {
						path: { project_id: projectId, trace_id: traceId, span_id: spanId },
						query: unscoped
							? { unscoped: true }
							: { environment_id: environmentId },
					},
				},
			);
			if (response.status === 404) return null;
			if (!response.ok || !data)
				throw new Error("Could not load capture diagnostics.");
			return data;
		},
	});
	return (
		<section className="mt-4" aria-label="Capture diagnostics">
			<h4 className="font-bold">Capture diagnostics</h4>
			{query.isPending && <p role="status">Loading diagnostics…</p>}
			{query.isError && <p role="alert">{query.error.message}</p>}
			{query.isSuccess && query.data === null && (
				<p>Diagnostics unavailable.</p>
			)}
			{query.data && (
				<dl>
					<dt>Mapping version</dt>
					<dd>{query.data.mapping_version}</dd>
					<dt>Observed capabilities</dt>
					<dd>
						{query.data.observed_capabilities.join(", ") || "None reported"}
					</dd>
					<dt>Unobserved capabilities</dt>
					<dd>
						{query.data.unobserved_capabilities.join(", ") || "None reported"}
					</dd>
				</dl>
			)}
		</section>
	);
}
