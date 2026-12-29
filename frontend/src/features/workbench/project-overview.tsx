import { ArrowUpRightIcon, StackIcon } from "@phosphor-icons/react";
import { useQuery } from "@tanstack/react-query";
import { useParams } from "@tanstack/react-router";
import createClient from "openapi-fetch";
import type { paths } from "@/api/schema";
import { LocalLink } from "@/app/navigation";
import { Button } from "@/components/ui/button";
import { Pending } from "@/components/ui/pending";

const api = createClient<paths>({
	baseUrl: window.location.origin,
	fetch: (r) => globalThis.fetch(r),
});
export function ProjectOverview() {
	const { projectId, environmentId } = useParams({
		from: "/projects/$projectId/environments/$environmentId",
	});
	const base =
		"/projects/" +
		encodeURIComponent(projectId) +
		"/environments/" +
		encodeURIComponent(environmentId);
	const path = { project_id: projectId };
	const traces = useQuery({
		queryKey: ["overview", projectId, environmentId],
		retry: false,
		queryFn: async () => {
			const { data, response } = await api.GET(
				"/api/v1/projects/{project_id}/evidence/traces",
				{
					params: { path, query: { environment_id: environmentId, limit: 50 } },
				},
			);
			if (!response.ok || !Array.isArray(data))
				throw new Error(
					response.status === 403
						? "Evidence access denied."
						: "Could not load traces.",
				);
			return data.toSorted(
				(a, b) =>
					Date.parse(b.started_at ?? "1970") -
					Date.parse(a.started_at ?? "1970"),
			);
		},
	});
	const studies = useQuery({
		queryKey: ["studies", projectId, undefined],
		retry: false,
		queryFn: async () => {
			const { data, response } = await api.GET(
				"/api/v1/projects/{project_id}/analysis/studies",
				{ params: { path } },
			);
			if (!response.ok || !Array.isArray(data))
				throw new Error("Could not load studies.");
			return data;
		},
	});
	return (
		<main
			id="main-content"
			tabIndex={-1}
			className="mx-auto w-full max-w-6xl p-5 sm:p-9"
		>
			<h1 className="text-2xl font-semibold tracking-tight">
				Project overview
			</h1>
			<div className="mt-8 grid gap-8 min-[1050px]:grid-cols-[2fr_1fr]">
				<section className="min-w-0">
					<div className="flex justify-between items-center border-b border-rule pb-3">
						<h2 className="text-base font-medium">Trace activity</h2>
						<LocalLink
							className="flex items-center gap-1 text-primary text-xs"
							href={`${base}/explore`}
						>
							Explore traces <ArrowUpRightIcon />
						</LocalLink>
					</div>
					{traces.isPending ? (
						<Pending label="Loading traces" />
					) : traces.isError ? (
						<p role="alert">
							{traces.error.message}{" "}
							<button type="button" onClick={() => traces.refetch()}>
								Retry
							</button>
						</p>
					) : traces.data.length === 0 ? (
						<div className="py-6">
							<h3 className="font-medium">A place to begin</h3>
							<p className="mt-2 text-body-muted">
								Run your connected app and make a model request. Refresh this
								view to check for the first trace.
							</p>
							<Button
								variant="outline"
								className="mt-3"
								onClick={() => traces.refetch()}
							>
								Refresh traces
							</Button>
							<details className="mt-4 text-sm">
								<summary className="cursor-pointer">
									Connect an application
								</summary>
								<p className="mt-2">
									Run <code>tessera init</code> in your app directory and select
									this project and environment.
								</p>
								<code className="mt-3 block break-all text-xs">
									POST /api/v1/projects/{projectId}/evidence/ingest
								</code>
							</details>
						</div>
					) : (
						<>
							<p className="my-3 text-xs text-body-muted">
								By start time · first {traces.data.length} traces in ID order
							</p>
							<div className="flex gap-1 mb-5">
								{traces.data.map((t) => (
									<LocalLink
										key={t.id}
										className="grow rounded-xs bg-current h-5 opacity-75 hover:opacity-100"
										data-outcome={t.outcome}
										href={`${base}/explore?trace=${encodeURIComponent(t.id)}`}
										title={`${t.id} · Execution ${t.outcome}`}
										aria-label={`${t.id} · Execution ${t.outcome}`}
									/>
								))}
							</div>
							<div className="grid grid-cols-[1fr_6rem] sm:grid-cols-[1fr_6rem_7rem] px-3 pb-2 text-xs text-body-muted border-b border-rule">
								<span>Trace</span>
								<span>Execution</span>
								<span className="max-sm:hidden text-right">
									Started · local
								</span>
							</div>
							{traces.data.slice(0, 12).map((t) => (
								<LocalLink
									key={t.id}
									href={`${base}/explore?trace=${encodeURIComponent(t.id)}`}
									className="evidence-row"
								>
									<span className="grid grid-cols-[1fr_6rem] sm:grid-cols-[1fr_6rem_7rem] items-center text-[13px]">
										<span className="font-mono truncate pr-2">{t.id}</span>
										<span data-outcome={t.outcome}>{t.outcome}</span>
										<span
											className="max-sm:hidden text-xs text-body-muted text-right"
											title={t.started_at ?? undefined}
										>
											{t.started_at
												? new Date(t.started_at).toLocaleString(undefined, {
														month: "short",
														day: "numeric",
														hour: "2-digit",
														minute: "2-digit",
														hour12: false,
													})
												: "Unknown"}
										</span>
									</span>
								</LocalLink>
							))}
						</>
					)}
				</section>
				<section>
					<div className="flex justify-between items-center border-b border-rule pb-3">
						<h2 className="text-base font-medium">Studies</h2>
						<LocalLink
							href={`${base}/analyze`}
							className="text-primary flex items-center gap-1 text-xs"
						>
							Open analysis <ArrowUpRightIcon />
						</LocalLink>
					</div>
					{studies.isPending ? (
						<Pending label="Loading studies" />
					) : studies.isError ? (
						<p role="alert">
							Could not load studies.{" "}
							<button type="button" onClick={() => studies.refetch()}>
								Retry
							</button>
						</p>
					) : studies.data.length === 0 ? (
						<div className="py-6">
							<StackIcon size={24} className="text-body-muted mb-3" />
							<h3 className="font-medium">No studies yet</h3>
							<p className="mt-1 mb-4 text-body-muted">
								Group traces around a question and keep a record of how you
								chose them.
							</p>
							<LocalLink href={`${base}/analyze`} className="text-primary">
								Start a study →
							</LocalLink>
						</div>
					) : (
						studies.data.slice(0, 8).map((s) => (
							<LocalLink
								key={s.id}
								className="evidence-row font-medium"
								href={`${base}/analyze?study=${encodeURIComponent(s.id)}`}
							>
								{s.name}
								<span className="mt-1 block text-body-muted font-normal">
									{s.purpose}
								</span>
							</LocalLink>
						))
					)}
				</section>
			</div>
		</main>
	);
}
