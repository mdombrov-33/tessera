import createClient from "openapi-fetch";
import type { paths } from "@/api/schema";
import { getIdentity } from "@/features/identity/identity-api";
export const api = createClient<paths>({
	baseUrl: window.location.origin,
	fetch: (request) => globalThis.fetch(request),
});
export async function headers() {
	const identity = await getIdentity();
	const csrf = "csrf_token" in identity ? identity.csrf_token : undefined;
	return csrf ? { "X-CSRF-Token": csrf } : {};
}
