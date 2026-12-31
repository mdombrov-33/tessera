// @vitest-environment jsdom
// @vitest-environment-options {"url":"https://localhost:9443/"}

import { expect, it, vi } from "vitest";

it("exchanges the fragment once and confirms Explore without sending the grant again", async () => {
	const token = "a".repeat(64);
	window.history.replaceState(
		{},
		"",
		"/projects/a/environments/b/explore#tessera-login=" + token,
	);
	const fetch = vi.fn(async (request: Request) =>
		request.url.endsWith("/identity/explore")
			? new Response(null, { status: 204 })
			: Response.json({ actor_id: "owner", csrf_token: "csrf" }),
	);
	vi.stubGlobal("fetch", fetch);
	const digest = vi.fn(async () => new Uint8Array([0, 15, 255]).buffer);
	vi.stubGlobal("crypto", { subtle: { digest } });
	try {
		const identity = await import("./identity-api");
		expect(window.location.hash).toBe("");
		await identity.getIdentity();
		expect(fetch).toHaveBeenCalledTimes(2);
		expect(digest).toHaveBeenCalledWith(
			"SHA-256",
			new TextEncoder().encode(token),
		);
		await identity.confirmExplore("a", "b");
		await identity.confirmExplore("a", "b");
		expect(fetch).toHaveBeenCalledTimes(3);
		const request = fetch.mock.calls[2][0];
		expect(request.url).toMatch(/\/identity\/explore$/);
		expect(request.headers.get("X-CSRF-Token")).toBe("csrf");
		expect(await request.json()).toEqual({
			project_id: "a",
			environment_id: "b",
			attempt: "000fff",
		});
	} finally {
		vi.unstubAllGlobals();
	}
});
