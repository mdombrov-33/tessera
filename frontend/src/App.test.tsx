// @vitest-environment jsdom

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import App from "./App";

afterEach(() => {
	cleanup();
	vi.unstubAllGlobals();
	window.history.replaceState({}, "", "/");
});
function renderApp() {
	window.scrollTo = vi.fn();
	render(
		<QueryClientProvider
			client={
				new QueryClient({ defaultOptions: { queries: { retry: false } } })
			}
		>
			<App />
		</QueryClientProvider>,
	);
}
describe("workbench", () => {
	it("opens the personal project and shows the honest empty state", async () => {
		vi.stubGlobal(
			"fetch",
			vi.fn(async (request: Request) =>
				request.url.endsWith("/identity/me")
					? new Response(
							JSON.stringify({
								actor_id: "actor-1",
								project_id: "project-1",
								environment_id: "env-1",
							}),
							{ status: 200, headers: { "Content-Type": "application/json" } },
						)
					: Response.json([]),
			),
		);
		renderApp();
		expect(
			await screen.findByRole("heading", { name: "A place to begin" }),
		).toBeTruthy();
		await waitFor(() =>
			expect(window.location.pathname).toBe(
				"/projects/project-1/environments/env-1",
			),
		);
		expect(screen.getByText("project-1")).toBeTruthy();
		expect(screen.getByText("env-1")).toBeTruthy();
	});
	it("offers recovery when identity cannot be loaded", async () => {
		vi.stubGlobal(
			"fetch",
			vi.fn().mockResolvedValue(new Response(null, { status: 503 })),
		);
		renderApp();
		expect(
			await screen.findByRole("heading", { name: "Workspace unavailable" }),
		).toBeTruthy();
		expect(screen.getByRole("button", { name: "Try again" })).toBeTruthy();
	});
});
