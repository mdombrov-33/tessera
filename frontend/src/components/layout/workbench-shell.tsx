import {
	CheckIcon,
	CopyIcon,
	GearSixIcon,
	MagnifyingGlassIcon,
	SidebarSimpleIcon,
} from "@phosphor-icons/react";
import { useQueryClient } from "@tanstack/react-query";
import { Outlet, useRouter, useRouterState } from "@tanstack/react-router";
import { Command } from "cmdk";
import { type ReactNode, useEffect, useState } from "react";
import { LocalLink, Navigation } from "@/app/navigation";
import {
	Dialog,
	DialogContent,
	DialogDescription,
	DialogTitle,
} from "@/components/ui/dialog";
import { Kbd } from "@/components/ui/kbd";
import { OverviewMark, StudyMark, TraceMark } from "./marks";
import { Preferences } from "./preferences";

const sections = [
	["Overview", "", OverviewMark],
	["Explore", "/explore", TraceMark],
	["Analyze", "/analyze", StudyMark],
] as const;
type Scope = {
	project: string;
	environment: string;
	projectName?: string;
	environmentName?: string;
};
function Identifier({
	label,
	id,
	name,
}: {
	label: string;
	id: string;
	name?: string;
}) {
	const [state, set] = useState("");
	return (
		<button
			className="flex min-w-0 items-center gap-1.5 group"
			type="button"
			title={`${label} · ${id} · Copy ID`}
			aria-label={`Copy ${label} ID ${id}`}
			onClick={async () => {
				try {
					await navigator.clipboard.writeText(id);
					set("Copied");
				} catch {
					set("Copy failed");
				}
				setTimeout(() => set(""), 1800);
			}}
		>
			<span className="text-xs text-body-muted capitalize hidden md:inline">
				{label}
			</span>
			<span className="truncate">
				{state || name || (id.length > 14 ? `${id.slice(0, 8)}…` : id)}
			</span>
			{state === "Copied" ? (
				<CheckIcon />
			) : (
				<CopyIcon className="hidden sm:block opacity-40 group-hover:opacity-100" />
			)}
		</button>
	);
}
export function Frame({
	scope,
	children,
	account,
}: {
	scope?: Scope;
	children: ReactNode;
	account: ReactNode;
}) {
	const router = useRouter();
	const client = useQueryClient();
	const { pathname, searchStr } = useRouterState({ select: (s) => s.location });
	const [history, remember] = useState<Record<string, string>>({});
	const [collapsed, collapse] = useState(false);
	const [panel, open] = useState<"settings" | "commands" | null>(null);
	useEffect(() => {
		const keys = (e: KeyboardEvent) => {
			if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
				e.preventDefault();
				open("commands");
			}
		};
		window.addEventListener("keydown", keys);
		return () => window.removeEventListener("keydown", keys);
	}, []);
	const base = scope
		? "/projects/" +
			encodeURIComponent(scope.project) +
			"/environments/" +
			encodeURIComponent(scope.environment)
		: "/";
	const links = sections
		.slice(0, scope ? 3 : 1)
		.map(([label, suffix, Icon]) => ({ label, path: base + suffix, Icon }));
	useEffect(() => {
		if (pathname) open(null);
	}, [pathname]);
	const active = links.some((l) => l.path === pathname);
	useEffect(() => {
		if (active) remember((prev) => ({ ...prev, [pathname]: searchStr }));
	}, [active, pathname, searchStr]);
	function go(path: string) {
		router.history.push(path);
		open(null);
	}
	const actions = [
		...links.map(({ label, path, Icon }) => ({
			label,
			Icon,
			run: () => go(path + (history[path] ?? "")),
		})),
		{
			label: "Settings · Appearance",
			Icon: GearSixIcon,
			run: () => open("settings" as const),
		},
		{
			label: collapsed ? "Expand sidebar" : "Collapse sidebar",
			Icon: SidebarSimpleIcon,
			run: () => {
				collapse(!collapsed);
				open(null);
			},
		},
	];
	const resources =
		scope && panel === "commands"
			? [
					...(
						client.getQueryData<{ id: string; name: string }[]>([
							"studies",
							scope.project,
							undefined,
						]) ?? []
					).map((s) => ({
						label: s.name,
						path: `${base}/analyze?study=${encodeURIComponent(s.id)}`,
						kind: "Study",
						Icon: StudyMark,
					})),
					...(
						client.getQueryData<{ id: string }[]>([
							"overview",
							scope.project,
							scope.environment,
						]) ??
						client.getQueryData<{ id: string }[]>([
							"traces",
							scope.project,
							scope.environment,
							false,
							null,
							null,
							"",
							"",
						]) ??
						[]
					).map((t) => ({
						label: t.id,
						path: `${base}/explore?trace=${encodeURIComponent(t.id)}`,
						kind: "Trace",
						Icon: TraceMark,
					})),
				]
			: [];
	const recent = links.flatMap(({ path }) => {
		const params = new URLSearchParams(history[path]);
		const study = params.get("study");
		const studies = client.getQueryData<{ id: string; name: string }[]>([
			"studies",
			scope?.project,
			params.get("studiesAfter") ?? undefined,
		]);
		const id =
			params.get("trace") ||
			studies?.find((s) => s.id === study)?.name ||
			study;
		return id ? [{ id, path: path + history[path] }] : [];
	});
	return (
		<Navigation.Provider
			value={{
				search: searchStr,
				go,
				replace: (path) => router.history.replace(path),
			}}
		>
			<div className="flex h-dvh overflow-hidden max-[761px]:flex-col">
				<a
					className="fixed -top-16 left-2 z-50 bg-paper p-3 focus:top-2"
					href="#main-content"
				>
					Skip to content
				</a>
				<aside
					aria-label="Workbench navigation"
					data-small={collapsed}
					className="group/nav flex shrink-0 border-rule bg-inset p-2 min-[762px]:flex-col min-[762px]:w-49 min-[762px]:data-[small=true]:w-15 min-[762px]:border-r min-[762px]:overflow-y-auto max-[761px]:items-center max-[761px]:border-b"
				>
					<div className="flex h-10 items-center gap-2 px-3 text-lg tracking-tight font-semibold min-[762px]:mb-6 max-sm:px-1">
						<span
							className="grid grid-cols-2 gap-0.5 text-primary"
							aria-hidden="true"
						>
							{[1, 2, 3, 4].map((n) => (
								<i
									key={n}
									className="size-2 bg-current even:-translate-y-0.5 last:opacity-60"
								/>
							))}
						</span>
						<span className="max-[761px]:hidden group-data-[small=true]/nav:hidden">
							Tessera
						</span>
					</div>
					<nav
						aria-label="Workspaces"
						className="flex min-[762px]:flex-col gap-1"
					>
						{links.map(({ label, path, Icon }) => (
							<LocalLink
								className="rail-item max-sm:px-2"
								key={path}
								href={path + (history[path] ?? "")}
								aria-current={pathname === path ? "page" : undefined}
								aria-label={label}
								title={label}
							>
								<Icon
									size={19}
									weight={pathname === path ? "fill" : "regular"}
									className="max-sm:hidden"
								/>
								<span className="min-[762px]:group-data-[small=true]/nav:hidden">
									{label}
								</span>
							</LocalLink>
						))}
					</nav>
					{recent.length > 0 && (
						<div className="mt-8 px-3 max-[761px]:hidden group-data-[small=true]/nav:hidden">
							<p className="mb-2 text-xs text-body-muted">Recent</p>
							{recent.map((item) => (
								<LocalLink
									key={item.path}
									title={item.id}
									aria-label={`Resume ${item.id}`}
									href={item.path}
									className="block truncate py-1 text-xs text-body-muted"
								>
									{item.id}
								</LocalLink>
							))}
						</div>
					)}
					<div className="min-[762px]:mt-auto max-[761px]:ml-auto">
						<div className="max-[761px]:hidden group-data-[small=true]/nav:hidden">
							{account}
						</div>
						<button
							type="button"
							className="rail-item w-full"
							title="Settings"
							aria-label="Settings"
							onClick={() => open("settings")}
						>
							<GearSixIcon size={19} />
							<span className="max-[761px]:hidden group-data-[small=true]/nav:hidden">
								Settings
							</span>
						</button>
					</div>
				</aside>
				<div className="flex flex-1 min-h-0 min-w-0 flex-col">
					<header className="flex h-13 shrink-0 items-center gap-3 px-4 border-b border-rule text-[13px] max-sm:gap-2">
						<button
							type="button"
							aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
							onClick={() => collapse(!collapsed)}
							className="max-[761px]:hidden mr-1 text-body-muted"
						>
							<SidebarSimpleIcon size={19} />
						</button>
						{scope ? (
							<>
								<Identifier
									label="project"
									id={scope.project}
									name={scope.projectName}
								/>
								<span className="text-body-muted">/</span>
								<Identifier
									label="environment"
									id={scope.environment}
									name={scope.environmentName}
								/>
							</>
						) : (
							<span>Tessera</span>
						)}
						{import.meta.env.VITE_TESSERA_DEMO === "1" && (
							<span
								title="Fictional traces in a separate local database"
								className="rounded bg-selection px-2 py-0.5 text-xs text-primary"
							>
								Demo
							</span>
						)}
						<button
							className="ml-auto flex items-center gap-2 text-body-muted rounded-md sm:border border-rule sm:px-2 py-1"
							type="button"
							aria-label="Commands"
							onClick={() => open("commands")}
						>
							<MagnifyingGlassIcon size={17} />
							<span className="max-sm:hidden">Commands</span>
							<Kbd className="max-sm:hidden">
								{navigator.platform.includes("Mac") ? "⌘ K" : "Ctrl K"}
							</Kbd>
						</button>
					</header>
					<div className="flex flex-col min-h-0 flex-1 overflow-auto">
						{scope ? <Outlet /> : children}
					</div>
				</div>
			</div>
			<Dialog
				open={!!panel}
				onOpenChange={(v) => {
					if (!v) open(null);
				}}
			>
				<DialogContent className="sm:max-w-lg max-h-[90dvh] overflow-y-auto p-6 shadow-xl">
					<DialogTitle>
						{panel === "settings" ? "Appearance" : "Commands"}
					</DialogTitle>
					<DialogDescription className={panel === "settings" ? "" : "sr-only"}>
						{panel === "settings"
							? "Preferences apply to this browser."
							: "Jump to a workspace or recent selection."}
					</DialogDescription>
					{panel === "settings" ? (
						<>
							<Preferences />
							<div className={collapsed ? "" : "min-[762px]:hidden"}>
								{account}
							</div>
						</>
					) : (
						<Command>
							<Command.Input
								autoFocus
								className="w-full rounded-md border border-rule p-3"
								placeholder="Search workspaces and loaded items…"
							/>
							<Command.List className="mt-2 max-h-[50dvh] overflow-y-auto">
								<Command.Empty className="p-3">
									No matching commands
								</Command.Empty>
								{actions.map(({ label, Icon, run }) => (
									<Command.Item
										className="rail-item cursor-pointer"
										key={label}
										onSelect={run}
									>
										<Icon size={18} />
										{label}
									</Command.Item>
								))}
								{recent.map(({ id, path }) => (
									<Command.Item
										className="rail-item cursor-pointer"
										value={`${id} ${path}`}
										key={path}
										onSelect={() => go(path)}
									>
										{id}
									</Command.Item>
								))}
								{resources
									.filter((r) => !recent.some((item) => item.path === r.path))
									.map(({ label, path, kind, Icon }) => (
										<Command.Item
											className="rail-item cursor-pointer"
											key={path}
											value={`${kind} ${label} ${path}`}
											onSelect={() => go(path)}
										>
											<Icon size={17} />
											<span className="truncate">{label}</span>
											<span className="ml-auto text-xs">{kind}</span>
										</Command.Item>
									))}
							</Command.List>
						</Command>
					)}
				</DialogContent>
			</Dialog>
		</Navigation.Provider>
	);
}
