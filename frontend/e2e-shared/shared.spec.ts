import { expect, test } from "@playwright/test";

test("shared HTTPS sign-in, scope selection and sign-out", async ({
	page,
	context,
}) => {
	const errors: string[] = [];
	page.on("pageerror", (error) => errors.push(error.message));
	await page.goto("/");
	await expect(
		page.getByRole("heading", { name: "Sign in to your workspace" }),
	).toBeVisible();
	await page.getByLabel("Username").fill("reviewer@example.test");
	await page.getByLabel("Password").fill("test reviewer password");
	await page.getByRole("button", { name: "Sign in", exact: true }).click();
	await expect(
		page.getByRole("heading", { name: "Choose a project and environment" }),
	).toBeVisible();
	await expect(
		page.getByRole("button", { name: "Private / Secret" }),
	).toHaveCount(0);
	const cookie = (await context.cookies()).find(
		(item) => item.name === "__Host-tessera_session",
	);
	expect(cookie).toMatchObject({
		secure: true,
		httpOnly: true,
		sameSite: "Strict",
	});
	const privateProject = process.env.TESSERA_E2E_PRIVATE_PROJECT;
	expect(privateProject).toBeTruthy();
	expect((await page.request.get(`/projects/${privateProject}`)).status()).toBe(
		404,
	);
	await page.getByRole("button", { name: "Second / Test" }).click();
	await expect(page).toHaveURL(
		new RegExp(
			`/projects/${process.env.TESSERA_E2E_PROJECT}/environments/${process.env.TESSERA_E2E_ENVIRONMENT}$`,
		),
	);
	await expect(
		page.getByRole("heading", { name: "A place to begin" }),
	).toBeVisible();
	await page.reload();
	await expect(
		page.getByRole("heading", { name: "A place to begin" }),
	).toBeVisible();
	await page.getByRole("button", { name: "Sign out" }).click();
	await expect(
		page.getByRole("heading", { name: "Sign in to your workspace" }),
	).toBeVisible();
	expect((await page.request.get("/identity/me")).status()).toBe(401);
	expect(
		(await context.cookies()).some(
			(item) => item.name === "__Host-tessera_session",
		),
	).toBe(false);
	expect(errors).toEqual([]);
});
