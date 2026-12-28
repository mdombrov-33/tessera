// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen } from "@testing-library/react";
import { expect, test, vi } from "vitest";

vi.mock("@tanstack/react-router", () => ({
	useParams: () => ({ projectId: "project", environmentId: "env" }),
}));

test("a server failure loading a selected trace is not reported as missing evidence", async () => {
	window.history.replaceState({}, "", "/explore?trace=abc");
	vi.stubGlobal(
		"fetch",
		vi.fn(async (request: Request) => {
			const url = new URL(request.url);
			if (url.pathname.endsWith("/traces/abc"))
				return new Response(null, { status: 500 });
			return new Response(JSON.stringify([]), {
				status: 200,
				headers: { "content-type": "application/json" },
			});
		}),
	);
	const { Explore } = await import("./explore");
	const client = new QueryClient({
		defaultOptions: { queries: { retry: false } },
	});
	render(
		<QueryClientProvider client={client}>
			<Explore />
		</QueryClientProvider>,
	);
	expect(await screen.findByText("Could not load trace.")).toBeTruthy();
	expect(
		screen.queryByText("This trace is unavailable in this environment."),
	).toBeNull();
	vi.unstubAllGlobals();
});

test("explains where to find older evidence without an environment", async () => {
	cleanup();
	window.history.replaceState({}, "", "/explore");
	vi.stubGlobal(
		"fetch",
		vi.fn(
			async () =>
				new Response(JSON.stringify([]), {
					status: 200,
					headers: { "content-type": "application/json" },
				}),
		),
	);
	const { Explore } = await import("./explore");
	const view = render(
		<QueryClientProvider client={new QueryClient()}>
			<Explore />
		</QueryClientProvider>,
	);
	expect(
		view.getByText(/available separately as unscoped evidence/),
	).toBeTruthy();
	vi.unstubAllGlobals();
});

test.each([
	[403, "You do not have access to this capture."],
	[404, "This capture is unavailable in this environment."],
	[500, "Could not load capture."],
])("capture status %i has an accurate message", async (status, message) => {
	cleanup();
	window.history.replaceState({}, "", "/explore?trace=abc&capture=xyz");
	vi.stubGlobal(
		"fetch",
		vi.fn(async () => new Response(null, { status })),
	);
	const { Explore } = await import("./explore");
	render(
		<QueryClientProvider
			client={
				new QueryClient({ defaultOptions: { queries: { retry: false } } })
			}
		>
			<Explore />
		</QueryClientProvider>,
	);
	expect(await screen.findByText(message)).toBeTruthy();
	vi.unstubAllGlobals();
});

test("capture network failure is reported as a load error", async () => {
	cleanup();
	window.history.replaceState({}, "", "/explore?trace=abc&capture=xyz");
	vi.stubGlobal(
		"fetch",
		vi.fn(async () => {
			throw new TypeError("network failed");
		}),
	);
	const { Explore } = await import("./explore");
	render(
		<QueryClientProvider
			client={
				new QueryClient({ defaultOptions: { queries: { retry: false } } })
			}
		>
			<Explore />
		</QueryClientProvider>,
	);
	expect(await screen.findByText("Could not load capture.")).toBeTruthy();
	vi.unstubAllGlobals();
});
