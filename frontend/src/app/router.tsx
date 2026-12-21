import {
	createRootRoute,
	createRoute,
	createRouter,
} from "@tanstack/react-router";
import { WorkbenchShell } from "@/components/layout/workbench-shell";
import { Explore } from "@/features/explore/explore";
import { ProjectOverview } from "@/features/workbench/project-overview";

const rootRoute = createRootRoute({ component: WorkbenchShell });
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
	component: Explore,
});
export const router = createRouter({
	routeTree: rootRoute.addChildren([indexRoute, scopeRoute, exploreRoute]),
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
