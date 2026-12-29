import { expect, test } from "@playwright/test";

test("opens the real personal project and retains its scope in the URL", async ({
	page,
}) => {
	await page.goto("/");
	await expect(
		page.getByRole("heading", { name: "Project overview" }),
	).toBeVisible();
	await expect(page).toHaveURL(/\/projects\/[^/]+\/environments\/[^/]+/);
	await page.keyboard.press("Tab");
	await expect(
		page.getByRole("link", { name: "Skip to content" }),
	).toBeFocused();
});

test("shows loading and recovers from a failed identity request", async ({
	page,
}) => {
	let release!: () => void;
	const pending = new Promise<void>((resolve) => {
		release = resolve;
	});
	let requests = 0;
	await page.route("**/evidence/traces?*", (route) =>
		route.fulfill({ json: [] }),
	);
	await page.route("**/identity/me", async (route) => {
		requests += 1;
		if (requests === 1) {
			await pending;
			await route.fulfill({ status: 503, body: "" });
		} else
			await route.fulfill({
				json: {
					actor_id: "actor",
					project_id: "project",
					environment_id: "environment",
				},
			});
	});
	await page.goto("/");
	await expect(
		page.getByRole("heading", { name: "Loading your workspace" }),
	).toBeVisible();
	release();
	await expect(
		page.getByRole("heading", { name: "Workspace unavailable" }),
	).toBeVisible();
	await page.getByRole("button", { name: "Try again" }).click();
	await expect(
		page.getByRole("heading", { name: "A place to begin" }),
	).toBeVisible();
	await expect(page).toHaveURL(
		/\/projects\/project\/environments\/environment/,
	);
});

test("signs in and selects an authorized shared environment", async ({
	page,
}) => {
	let signedIn = false;
	await page.route("**/evidence/traces?*", (route) =>
		route.fulfill({ json: [] }),
	);
	await page.route("**/identity/me", async (route) => {
		if (!signedIn)
			await route.fulfill({
				status: 401,
				json: { detail: "Authentication required" },
			});
		else
			await route.fulfill({
				json: { actor_id: "reviewer", csrf_token: "csrf" },
			});
	});
	await page.route("**/identity/login", async (route) => {
		signedIn = true;
		await route.fulfill({ json: { csrf_token: "csrf" } });
	});
	await page.route("**/identity/logout", async (route) => {
		expect(route.request().headers()["x-csrf-token"]).toBe("csrf");
		signedIn = false;
		await route.fulfill({ json: { status: "logged out" } });
	});
	await page.route("**/identity/projects", async (route) => {
		await route.fulfill({
			json: [
				{
					id: "one",
					name: "First",
					environments: [{ id: "dev", name: "Development" }],
				},
				{
					id: "two",
					name: "Second",
					environments: [{ id: "test", name: "Test" }],
				},
			],
		});
	});
	await page.goto("/");
	await expect(
		page.getByRole("heading", { name: "Sign in to your workspace" }),
	).toBeVisible();
	await page.getByLabel("Username").fill("reviewer");
	await page.getByLabel("Password").fill("correct password");
	await page.getByRole("button", { name: "Sign in", exact: true }).click();
	await expect(
		page.getByRole("heading", { name: "Choose a project and environment" }),
	).toBeVisible();
	await page.getByRole("button", { name: "Second / Test" }).click();
	await expect(page).toHaveURL(/\/projects\/two\/environments\/test/);
	await expect(
		page.getByRole("heading", { name: "A place to begin" }),
	).toBeVisible();
	await page
		.getByRole("button", { name: "Change project or environment" })
		.click();
	await expect(
		page.getByRole("button", { name: "First / Development" }),
	).toBeVisible();
	await page.getByRole("button", { name: "Sign out" }).click();
	await expect(
		page.getByRole("heading", { name: "Sign in to your workspace" }),
	).toBeVisible();
});

test("explains when a shared user has no accessible environments", async ({
	page,
}) => {
	await page.route("**/identity/me", (route) =>
		route.fulfill({ json: { actor_id: "reviewer", csrf_token: "csrf" } }),
	);
	await page.route("**/identity/projects", (route) =>
		route.fulfill({ json: [] }),
	);
	await page.goto("/");
	await expect(
		page.getByText(
			"No accessible project environments are available. Contact your workspace owner.",
		),
	).toBeVisible();
});

test("switches without reloading, remembers trace selection and persists appearance", async ({
	page,
}) => {
	let documents = 0;
	page.on("request", (r) => {
		if (r.resourceType() === "document") documents++;
	});
	await page.route("**/identity/me", (r) =>
		r.fulfill({
			json: { actor_id: "local", project_id: "example", environment_id: "dev" },
		}),
	);
	await page.route("**/api/v1/**", (r) =>
		r.fulfill({
			json: r.request().url().includes("/traces?")
				? [{ id: "001", outcome: "failed" }]
				: r.request().url().includes("/traces/001?")
					? { id: "001", outcome: "failed" }
					: [],
		}),
	);
	await page.goto("/");
	const nav = page.getByRole("navigation");
	await nav.getByText("Explore").click();
	await page.getByRole("link", { name: "001", exact: true }).click();
	await expect(page).toHaveURL(/trace=001/);
	await nav.getByText("Analyze").click();
	await expect(
		page.getByText("No studies yet. Start one below."),
	).toBeVisible();
	await nav.getByText("Explore").click();
	await expect(page).toHaveURL(/trace=001/);
	expect(documents).toBe(1);
	await page.keyboard.press("Control+k");
	await page.getByText("Settings · Appearance").click();
	await page.getByRole("button", { name: "Paper" }).click();
	await page.reload();
	await expect(page.locator("html")).toHaveAttribute("data-theme", "Paper");
	await expect(
		page.getByRole("region", { name: "Trace details" }).getByText("001"),
	).toBeVisible();
});
