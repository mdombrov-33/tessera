import {
	createRootRoute,
	createRoute,
	createRouter,
	lazyRouteComponent,
} from "@tanstack/react-router";

import { ProjectOverview } from "@/features/workbench/project-overview";
import { Workspace } from "@/features/workbench/workspace";

const rootRoute = createRootRoute({ component: Workspace });
const indexRoute = createRoute({
	getParentRoute: () => rootRoute,
	path: "/",
	component: ProjectOverview,
});
const scopeRoute = createRoute({
	getParentRoute: () => rootRoute,
	path: "/projects/$projectId/environments/$environmentId",
	component: ProjectOverview,
});
const exploreRoute = createRoute({
	getParentRoute: () => rootRoute,
	path: "/projects/$projectId/environments/$environmentId/explore",
	component: lazyRouteComponent(
		() => import("@/features/explore/explore"),
		"Explore",
	),
});
const analyzeRoute = createRoute({
	getParentRoute: () => rootRoute,
	path: "/projects/$projectId/environments/$environmentId/analyze",
	component: lazyRouteComponent(
		() => import("@/features/analysis/analyze"),
		"Analyze",
	),
});
export const router = createRouter({
	scrollRestoration: true,
	parseSearch: (raw) => {
		const values: Record<string, string> = Object.create(null);
		new URLSearchParams(raw).forEach((value, key) => {
			values[key] = value;
		});
		return values;
	},
	stringifySearch: (values) => {
		const params = new URLSearchParams();
		for (const [key, value] of Object.entries(values))
			if (value != null) params.set(key, String(value));
		return params.size ? `?${params.toString()}` : "";
	},
	routeTree: rootRoute.addChildren([
		indexRoute,
		scopeRoute,
		exploreRoute,
		analyzeRoute,
	]),
	defaultNotFoundComponent: () => (
		<main id="main-content" className="p-10">
			<h1 className="font-editorial text-4xl font-bold">Page not found</h1>
			<a
				className="underline focus-visible:outline-3 focus-visible:outline-focus"
				href="/"
			>
				Return to overview
			</a>
		</main>
	),
});
declare module "@tanstack/react-router" {
	interface Register {
		router: typeof router;
	}
}
