import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate, useParams } from "@tanstack/react-router";
import { Sparkles } from "lucide-react";
import { useEffect } from "react";
import { Button } from "@/components/ui/button";
import {
	getIdentity,
	getProjects,
	SignInRequired,
	signOut,
} from "@/features/identity/identity-api";
import { SignIn } from "@/features/identity/sign-in";

const state =
	"flex min-h-[230px] flex-col items-start border-b border-rule py-[45px] min-[601px]:min-h-[290px] min-[601px]:py-[65px]";
const stateTitle = "mb-3 text-lg font-bold";
const stateText = "m-0 max-w-[55ch] text-sm leading-[1.65] text-[#5d5c53]";

export function ProjectOverview() {
	const navigate = useNavigate();
	const queryClient = useQueryClient();
	const params = useParams({ strict: false }) as {
		projectId?: string;
		environmentId?: string;
	};
	const query = useQuery({
		queryKey: ["identity"],
		queryFn: getIdentity,
		retry: false,
	});
	const logout = useMutation({
		mutationFn: signOut,
		onSuccess: async () => {
			queryClient.removeQueries({ queryKey: ["projects"] });
			await navigate({ to: "/" });
			await queryClient.resetQueries({ queryKey: ["identity"] });
		},
	});
	const identity = query.data;
	const personal = identity && "project_id" in identity ? identity : undefined;
	const csrf =
		identity && "csrf_token" in identity ? identity.csrf_token : undefined;
	const shared = !!identity && !personal;
	const projects = useQuery({
		queryKey: ["projects", query.data?.actor_id],
		queryFn: getProjects,
		enabled: shared,
		retry: false,
	});
	const scopes =
		projects.data?.flatMap((p) =>
			p.environments.map((e) => ({
				projectId: p.id,
				projectName: p.name,
				environmentId: e.id,
				environmentName: e.name,
			})),
		) ?? [];
	const selected = scopes.find(
		(s) =>
			s.projectId === params.projectId &&
			s.environmentId === params.environmentId,
	);
	const defaultScope = scopes.length === 1 ? scopes[0] : undefined;
	const project = shared
		? (selected?.projectId ??
			(!params.projectId ? defaultScope?.projectId : undefined))
		: personal?.project_id;
	const environment = shared
		? (selected?.environmentId ??
			(!params.projectId ? defaultScope?.environmentId : undefined))
		: personal?.environment_id;
	useEffect(() => {
		if (!params.projectId && project && environment)
			void navigate({
				to: "/projects/$projectId/environments/$environmentId",
				params: { projectId: project, environmentId: environment },
				replace: true,
			});
	}, [project, environment, params.projectId, navigate]);
	const mismatch = shared
		? !!params.projectId && !!projects.data && !selected
		: !!params.projectId &&
			!!project &&
			(params.projectId !== project || params.environmentId !== environment);
	return (
		<main
			id="main-content"
			className="grid min-h-[calc(100vh-65px)] min-[901px]:grid-cols-[minmax(0,1fr)_290px]"
			tabIndex={-1}
		>
			<div className="px-5 pt-[25px] pb-[70px] min-[601px]:px-[30px] min-[601px]:pt-[30px] min-[901px]:px-[38px] min-[901px]:pt-[35px]">
				<div className="flex justify-between border-b border-[#aaa598] pb-[31px]">
					<div>
						<div className="text-xs text-[#68675f]">
							Workspace <span className="px-[7px] text-[#99958a]">/</span>{" "}
							Overview
						</div>
						<h1 className="mt-[17px] mb-2 font-editorial text-[34px] leading-[1.12] font-bold tracking-[-0.025em] min-[601px]:text-[42px]">
							Project overview
						</h1>
						<p className="text-sm text-body-muted">
							Your starting point for evaluation work.
						</p>
					</div>
					<div
						className="hidden grid-cols-3 content-end gap-[3px] min-[601px]:grid"
						aria-hidden="true"
					>
						{[0, 1, 2, 3, 4, 5, 6, 7, 8].map((i) => (
							<i
								key={i}
								className={`size-3 ${i % 4 === 3 ? "bg-[#ddd9c9]" : i % 3 === 2 ? "bg-[#767e52]" : "bg-[#b5bd70]"}`}
							/>
						))}
					</div>
				</div>
				{query.isPending ? (
					<section className={state} role="status">
						<h2 className={stateTitle}>Loading your workspace</h2>
						<p className={stateText}>Getting your project and environment.</p>
						<div className="mt-[22px] h-[9px] w-3/5 bg-[#d6d2c6]" />
					</section>
				) : query.error instanceof SignInRequired ||
					projects.error instanceof SignInRequired ? (
					<SignIn />
				) : query.isError || projects.isError ? (
					<section className={state} role="alert">
						<h2 className={stateTitle}>Workspace unavailable</h2>
						<p className={stateText}>
							{query.error?.message ?? projects.error?.message}
						</p>
						<Button
							className="mt-[22px] h-auto rounded-none bg-ink px-[17px] py-[11px] text-white hover:bg-[#44483a]"
							onClick={() =>
								void (query.isError ? query.refetch() : projects.refetch())
							}
						>
							Try again
						</Button>
					</section>
				) : shared && projects.isPending ? (
					<section className={state} role="status">
						<h2 className={stateTitle}>Loading your projects</h2>
					</section>
				) : shared && !selected && (!defaultScope || params.projectId) ? (
					<section className={state}>
						<h2 className={stateTitle}>
							{params.projectId
								? "Project context unavailable"
								: "Choose a project and environment"}
						</h2>
						<p className={stateText}>
							{scopes.length
								? "Select an available environment to continue."
								: "No accessible project environments are available. Contact your workspace owner."}
						</p>
						<ul className="mt-5 w-full max-w-lg">
							{scopes.map((scope) => (
								<li
									key={`${scope.projectId}:${scope.environmentId}`}
									className="border-t border-rule py-3"
								>
									<button
										type="button"
										className="text-left text-sm font-bold underline underline-offset-4 focus-visible:outline-3 focus-visible:outline-focus"
										onClick={() =>
											void navigate({
												to: "/projects/$projectId/environments/$environmentId",
												params: {
													projectId: scope.projectId,
													environmentId: scope.environmentId,
												},
											})
										}
									>
										{scope.projectName} / {scope.environmentName}
									</button>
								</li>
							))}
						</ul>
					</section>
				) : !project || !environment ? (
					<section className={state}>
						<h2 className={stateTitle}>Project context unavailable</h2>
						<p className={stateText}>
							Your identity is available, but project and environment discovery
							is not available in this deployment yet.
						</p>
					</section>
				) : mismatch ? (
					<section className={state} role="alert">
						<h2 className={stateTitle}>Project context unavailable</h2>
						<p className={stateText}>
							This link does not match your available project and environment.
						</p>
						<Button
							className="mt-[22px] h-auto rounded-none bg-ink px-[17px] py-[11px] text-white hover:bg-[#44483a]"
							onClick={() =>
								void navigate({
									to: "/projects/$projectId/environments/$environmentId",
									params: { projectId: project, environmentId: environment },
								})
							}
						>
							Open your project
						</Button>
					</section>
				) : (
					<section className={`${state} flex-row gap-5`}>
						<div className="grid size-[43px] flex-none place-items-center bg-[#e0e3bf] text-[#4a5524]">
							<Sparkles size={22} aria-hidden="true" />
						</div>
						<div>
							<h2 className={stateTitle}>A place to begin</h2>
							<p className={stateText}>
								Evaluation work starts with evidence. Open Explore to inspect
								captured traces in this environment.
							</p>
							<div className="mt-6 flex flex-wrap gap-3">
								<a
									className="rounded-sm bg-ink px-4 py-2.5 text-sm font-medium text-white hover:bg-[#44483a] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus"
									href={`/projects/${encodeURIComponent(project)}/environments/${encodeURIComponent(environment)}/explore`}
								>
									Explore traces
								</a>
								<a
									className="rounded-sm border border-rule px-4 py-2.5 text-sm font-medium hover:bg-white/50 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus"
									href={`/projects/${encodeURIComponent(project)}/environments/${encodeURIComponent(environment)}/analyze`}
								>
									Open analysis
								</a>
							</div>
						</div>
					</section>
				)}
			</div>
			<aside
				className="border-t border-rule bg-inset px-5 py-[25px] min-[601px]:px-[26px] min-[601px]:py-[37px] min-[901px]:border-t-0 min-[901px]:border-l"
				aria-label="Current context"
			>
				<div className="flex items-baseline justify-between">
					<h2 className="mb-3 text-[15px] font-bold">Current context</h2>
					<span className="text-[11px] text-[#706e64]">Overview</span>
				</div>
				<p className="text-sm leading-normal text-body-muted">
					The scope for this workbench.
				</p>
				<dl className="mt-[35px]">
					{[
						["Project", project],
						["Environment", environment],
					].map(([label, value]) => (
						<div key={label} className="border-t border-[#c5c0b3] py-4">
							<dt className="mb-2 text-xs font-bold text-[#5d5c53]">{label}</dt>
							<dd className="font-mono text-xs leading-normal break-all">
								{query.isPending
									? "Loading…"
									: value && !mismatch
										? value
										: "Unavailable"}
							</dd>
						</div>
					))}
				</dl>
				<p className="border-t border-[#c5c0b3] pt-[18px] text-xs leading-normal text-body-muted">
					Projects and environments define where evaluation work belongs.
				</p>
				{shared && scopes.length > 1 && params.projectId && (
					<button
						type="button"
						className="mt-5 block text-sm underline underline-offset-4 focus-visible:outline-3 focus-visible:outline-focus"
						onClick={() => void navigate({ to: "/" })}
					>
						Change project or environment
					</button>
				)}
				{shared && csrf && (
					<button
						type="button"
						disabled={logout.isPending}
						className="mt-5 block text-sm underline underline-offset-4 focus-visible:outline-3 focus-visible:outline-focus"
						onClick={() => logout.mutate(csrf)}
					>
						{logout.isPending ? "Signing out…" : "Sign out"}
					</button>
				)}
				{logout.isError && (
					<p role="alert" className="mt-3 text-sm text-red-800">
						{logout.error.message}
					</p>
				)}
			</aside>
		</main>
	);
}
