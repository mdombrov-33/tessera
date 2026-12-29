import {
	QueryClient,
	QueryClientProvider,
	useMutation,
	useQuery,
	useQueryClient,
} from "@tanstack/react-query";
import { useNavigate, useParams } from "@tanstack/react-router";
import { type ReactNode, useEffect, useState } from "react";
import { Frame } from "@/components/layout/workbench-shell";
import { Button } from "@/components/ui/button";
import { Pending } from "@/components/ui/pending";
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
const stateText = "m-0 max-w-[55ch] text-sm leading-[1.65] text-body-muted";

// A new signed-in actor gets a separate cache, even when the URL is unchanged.
function ActorCache({
	children,
	active,
}: {
	children: ReactNode;
	active: boolean;
}) {
	const [client] = useState(() => new QueryClient());
	if (!active) return children;
	return <QueryClientProvider client={client}>{children}</QueryClientProvider>;
}
export function Workspace() {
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
			queryClient.clear();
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
		if (
			window.location.pathname === "/" &&
			!params.projectId &&
			project &&
			environment
		)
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
	const ready =
		!!params.projectId &&
		!!project &&
		!!environment &&
		!mismatch &&
		!query.isError &&
		!projects.isError;
	return (
		<ActorCache active={ready} key={identity?.actor_id}>
			<Frame
				scope={
					ready
						? {
								project: project,
								environment: environment,
								projectName: selected?.projectName,
								environmentName: selected?.environmentName,
							}
						: undefined
				}
				account={
					<>
						{shared && scopes.length > 1 && params.projectId && (
							<button
								type="button"
								className="rail-item"
								onClick={() => void navigate({ to: "/" })}
							>
								Change project or environment
							</button>
						)}
						{shared && csrf && (
							<button
								type="button"
								className="rail-item"
								disabled={logout.isPending}
								onClick={() => logout.mutate(csrf)}
							>
								Sign out
							</button>
						)}
						{logout.isError && <p role="alert">{logout.error.message}</p>}
					</>
				}
			>
				<main
					id="main-content"
					tabIndex={-1}
					className="w-full max-w-lg mx-auto my-auto p-6"
				>
					{query.isPending ? (
						<section className="pending" role="status">
							<h2 className={stateTitle}>Loading your workspace</h2>
							<p className={stateText}>Getting your project and environment.</p>
							<Pending label="Loading project" />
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
								className="mt-[22px] "
								onClick={() =>
									void (query.isError ? query.refetch() : projects.refetch())
								}
							>
								Try again
							</Button>
						</section>
					) : shared && projects.isPending ? (
						<section className="pending" role="status">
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
											<span className="block text-xs font-normal text-body-muted">
												{scope.projectId.slice(0, 8)} ·{" "}
												{scope.environmentId.slice(0, 8)}
											</span>
										</button>
									</li>
								))}
							</ul>
						</section>
					) : !project || !environment ? (
						<section className={state}>
							<h2 className={stateTitle}>Project context unavailable</h2>
							<p className={stateText}>
								Your identity is available, but project and environment
								discovery is not available in this deployment yet.
							</p>
						</section>
					) : mismatch ? (
						<section className={state} role="alert">
							<h2 className={stateTitle}>Project context unavailable</h2>
							<p className={stateText}>
								This link does not match your available project and environment.
							</p>
							<Button
								className="mt-[22px] "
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
						<Pending label="Opening project" />
					)}
				</main>
			</Frame>
		</ActorCache>
	);
}
