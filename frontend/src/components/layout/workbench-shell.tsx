import { Outlet, useParams, useRouterState } from "@tanstack/react-router";
import {
	Activity,
	Blocks,
	BookOpen,
	ChartNoAxesCombined,
	FlaskConical,
	Layers,
	LayoutGrid,
	Search,
} from "lucide-react";

const sections = [
	["Overview", LayoutGrid],
	["Explore", Search],
	["Analyze", FlaskConical],
	["Datasets", Layers],
	["Evaluate", BookOpen],
	["Experiments", Blocks],
	["Monitor", Activity],
	["Improve", ChartNoAxesCombined],
] as const;

function Brand() {
	return (
		<div className="flex items-center gap-3 px-[9px] pb-3.5 text-[23px] font-bold tracking-[-0.03em] min-[601px]:pb-11">
			<span className="grid grid-cols-2 gap-0.5" aria-hidden="true">
				<i className="size-2 bg-selection" />
				<i className="size-2 bg-[#9ba85f]" />
				<i className="size-2 bg-selection" />
				<i className="size-2 bg-selection" />
			</span>
			<span>Tessera</span>
		</div>
	);
}
export function WorkbenchShell() {
	const { projectId, environmentId } = useParams({ strict: false }) as {
		projectId?: string;
		environmentId?: string;
	};
	const exploring = useRouterState({
		select: (state) => state.location.pathname.endsWith("/explore"),
	});
	const analyzing = useRouterState({
		select: (state) => state.location.pathname.endsWith("/analyze"),
	});
	const base =
		projectId && environmentId
			? `/projects/${encodeURIComponent(projectId)}/environments/${encodeURIComponent(environmentId)}`
			: "/";
	return (
		<div className="min-h-screen min-[601px]:flex min-[901px]:h-dvh min-[901px]:min-h-0 min-[901px]:overflow-hidden">
			<a
				className="fixed -top-15 left-2 z-10 bg-white p-3 text-ink focus:top-2 focus-visible:outline-3 focus-visible:outline-offset-3 focus-visible:outline-focus"
				href="#main-content"
			>
				Skip to content
			</a>
			<aside
				className="flex w-full flex-none flex-col bg-ink px-4 py-4 text-[#f4f1e9] min-[601px]:w-[190px] min-[601px]:px-3.5 min-[601px]:pt-[25px] min-[901px]:w-[220px] min-[901px]:overflow-y-auto"
				aria-label="Workbench navigation"
			>
				<Brand />
				<div className="hidden px-2.5 pb-3 text-[11px] font-bold tracking-[0.12em] text-sidebar-muted min-[601px]:block">
					WORKBENCH
				</div>
				<nav aria-label="Workspaces">
					<ul className="flex min-[601px]:block">
						{sections.map(([label, Icon], index) => (
							<li
								key={label}
								className={
									index > 2
										? "hidden min-[601px]:my-0.5 min-[601px]:block"
										: "min-[601px]:my-0.5"
								}
							>
								{index === 1 && projectId && environmentId ? (
									<a
										href={`${base}/explore`}
										aria-current={exploring ? "page" : undefined}
										className={`flex items-center gap-3 rounded-[3px] px-3 py-[11px] text-sm ${exploring ? "bg-selection font-bold text-[#222719]" : "text-sidebar-muted"}`}
									>
										<Icon size={18} aria-hidden="true" />
										Explore
									</a>
								) : index === 2 && projectId && environmentId ? (
									<a
										href={`${base}/analyze`}
										aria-current={analyzing ? "page" : undefined}
										className={`flex items-center gap-3 rounded-[3px] px-3 py-[11px] text-sm ${analyzing ? "bg-selection font-bold text-[#222719]" : "text-sidebar-muted"}`}
									>
										<Icon size={18} aria-hidden="true" /> Analyze
									</a>
								) : index === 0 && (exploring || analyzing) ? (
									<a
										href={base}
										className="flex items-center gap-3 px-3 py-[11px] text-sm text-sidebar-muted"
									>
										<Icon size={18} aria-hidden="true" />
										Overview
									</a>
								) : index === 0 ? (
									<span
										className="flex items-center gap-3 rounded-[3px] bg-selection px-3 py-[11px] text-sm font-bold text-[#222719]"
										aria-current="page"
									>
										<Icon size={18} aria-hidden="true" />
										{label}
									</span>
								) : (
									<span className="flex items-center gap-3 rounded-[3px] px-3 py-[11px] text-sm text-sidebar-muted">
										<Icon size={18} aria-hidden="true" />
										{label}
										<span className="ml-auto text-[10px]">Soon</span>
									</span>
								)}
							</li>
						))}
					</ul>
				</nav>
				<p className="mx-2.5 mt-3 text-xs text-sidebar-muted min-[601px]:hidden">
					Other workspaces coming soon
				</p>
				<div className="mt-auto hidden border-t border-[#5a5c50] px-2.5 pt-[18px] text-xs leading-[1.7] text-[#e1e1d6] min-[601px]:block">
					<span className="mr-1.5 inline-block size-[7px] rounded-full bg-selection" />
					Evaluation workbench{" "}
					<span className="block pl-3.5 text-sidebar-muted">Foundation</span>
				</div>
			</aside>
			<div className="min-w-0 flex-1 min-[901px]:flex min-[901px]:min-h-0 min-[901px]:flex-col">
				{import.meta.env.VITE_TESSERA_DEMO === "1" && (
					<div className="border-b border-[#b7bf78] bg-[#e6ebbd] px-5 py-2 text-xs font-medium text-[#303920] min-[601px]:px-8">
						Demo workspace · fictional traces in a separate local database
					</div>
				)}
				<header className="flex h-12 items-center justify-between border-b border-rule px-5 text-[13px] font-bold min-[601px]:h-[65px] min-[601px]:px-8">
					<span>Evaluation workbench</span>
					<span className="font-normal text-[#69685e]">
						{exploring ? "Explore" : analyzing ? "Analyze" : "Project overview"}
					</span>
				</header>
				<div className="min-[901px]:min-h-0 min-[901px]:flex-1 min-[901px]:overflow-y-auto">
					<Outlet />
				</div>
			</div>
		</div>
	);
}
