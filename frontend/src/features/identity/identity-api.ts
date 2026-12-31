import createClient from "openapi-fetch";
import type { paths } from "@/api/schema";

const api = createClient<paths>({
	baseUrl: window.location.origin,
	fetch: (request) => globalThis.fetch(request),
});

export class SignInRequired extends Error {}

// Consume the fragment before the router or the browser history can retain it.
let grant = /^#tessera-login=([a-f0-9]{64})$/.exec(window.location.hash)?.[1];
if (grant) {
	window.history.replaceState(
		null,
		"",
		window.location.pathname + window.location.search,
	);
}

let pendingExplore: { attempt: string; csrf: string } | undefined;

export async function getIdentity() {
	const localGrant = grant;
	if (grant) {
		const token = grant;
		grant = undefined;
		try {
			if (
				window.location.hostname !== "localhost" ||
				window.location.protocol !== "https:"
			) {
				throw new Error();
			}
			await signIn("tessera-local", token);
		} catch {
			throw new Error(
				"This sign-in link expired or was already used. Run tessera open in your project to get a new link.",
			);
		}
	}
	const { data, error, response } = await api.GET("/identity/me").catch(() => {
		throw new Error(
			"Could not load your workspace. Check that Tessera is running, then try again.",
		);
	});
	if (response.status === 401) throw new SignInRequired("Sign in is required.");
	if (!response.ok || error || !data || typeof data.actor_id !== "string") {
		throw new Error(
			response.status === 401
				? "Sign in is required to open this workspace."
				: "Could not load your workspace. Check that Tessera is running, then try again.",
		);
	}
	if (localGrant && "csrf_token" in data && crypto.subtle) {
		const digest = await crypto.subtle.digest(
			"SHA-256",
			new TextEncoder().encode(localGrant),
		);
		const attempt = Array.from(new Uint8Array(digest), (byte) =>
			byte.toString(16).padStart(2, "0"),
		).join("");
		pendingExplore = { attempt, csrf: data.csrf_token };
	}
	return data;
}

export async function confirmExplore(projectId: string, environmentId: string) {
	if (!pendingExplore) return;
	const { attempt, csrf } = pendingExplore;
	pendingExplore = undefined;
	await api
		.POST("/identity/explore", {
			body: { attempt, project_id: projectId, environment_id: environmentId },
			headers: { "X-CSRF-Token": csrf },
		})
		.catch(() => {
			// The CLI times out independently. Explore remains usable.
		});
}

export async function signIn(username: string, password: string) {
	const { response } = await api.POST("/identity/login", {
		body: { username, password },
	});
	if (!response.ok)
		throw new Error(
			"Sign in failed. Check your credentials or try again later.",
		);
}

export async function getProjects() {
	const { data, response } = await api.GET("/identity/projects");
	if (response.status === 401)
		throw new SignInRequired("Your session has expired.");
	if (!response.ok || !data)
		throw new Error("Could not load your projects. Try again.");
	return data;
}

export async function signOut(csrf: string) {
	const { response } = await api.POST("/identity/logout", {
		headers: { "X-CSRF-Token": csrf },
	});
	if (!response.ok) throw new Error("Could not sign out. Try again.");
}
