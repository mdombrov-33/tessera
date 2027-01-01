const { chromium, expect } = require("@playwright/test");

(async () => {
	const [origin, project, environment] = process.argv.slice(2);
	const browser = await chromium.launch({ channel: "chrome", headless: true });
	const context = await browser.newContext({
		viewport: { width: 1440, height: 900 },
	});
	const page = await context.newPage();
	try {
		await page.goto(
			`${origin}/projects/${project}/environments/${environment}/analyze`,
		);
		await expect(
			page.getByText("No studies yet. Start one below."),
		).toBeVisible();
		await page
			.getByLabel("Name", { exact: true })
			.fill("Checkout investigation");
		await page
			.getByLabel("Purpose", { exact: true })
			.fill("Understand failures");
		await page.getByRole("button", { name: "Create study" }).click();
		await expect(page.getByText("No cohorts in this study yet.")).toBeVisible();
		await page
			.getByLabel("Purpose", { exact: true })
			.last()
			.fill("Selected execution");
		await page
			.getByLabel("Trace IDs, separated by commas or lines")
			.fill("browser-trace");
		await page.getByRole("button", { name: "Create cohort" }).click();
		await expect(
			page.getByRole("link", { name: "browser-trace" }),
		).toBeVisible();
		await page.getByText("New cohort", { exact: true }).click();
		await page.getByLabel("Selection method").focus();
		await expect(page.getByLabel("Selection method")).toBeFocused();
		await page.getByLabel("Selection method").selectOption("random");
		await page.getByLabel("Purpose of selection").selectOption("measurement");
		await expect(page.getByLabel("Sample size")).toBeVisible();
		await page
			.getByLabel("Purpose", { exact: true })
			.last()
			.fill("Random sample");
		await page.getByLabel("Sample size").fill("1");
		await page.locator('select[name="outcome"]').selectOption("unknown");
		await page.getByRole("button", { name: "Create cohort" }).click();
		await expect(
			page.getByRole("heading", { name: "Random sample", exact: true }),
		).toBeVisible();
		const sample = page
			.getByRole("heading", { name: "Random sample", exact: true })
			.locator("..");
		await expect(sample.getByText(/measurement · random/)).toBeVisible();
		await expect(sample.getByText(/same chance of selection/)).toBeVisible();
		await sample.getByText("Selection details", { exact: true }).click();
		await expect(sample.getByText("Outcome: unknown")).toBeVisible();
		await expect(
			sample.getByText(/inclusion probability.*50.00%/),
		).toBeVisible();
		const manual = page
			.getByRole("heading", { name: "Selected execution", exact: true })
			.locator("..");
		await expect(manual.getByText(/Hand-picked traces/)).toBeVisible();
		await manual.getByText("Add traces", { exact: true }).click();
		await manual.getByLabel("Reason for adding").fill("Follow up");
		await manual
			.getByLabel("Trace IDs to add, separated by commas or lines")
			.fill("browser-trace, browser-trace-2");
		await manual.getByRole("button", { name: "Add to cohort" }).click();
		await expect(
			manual.getByText(/Added browser-trace-2 · Follow up/),
		).toBeVisible();
		await expect(
			manual.getByRole("link", { name: "browser-trace-2", exact: true }),
		).toBeVisible();
		await page.screenshot({
			path: "/private/tmp/tessera-analysis-desktop.png",
			fullPage: true,
		});
		await manual
			.getByRole("button", { name: "Review", exact: true })
			.first()
			.press("Enter");
		await expect(page.getByText(/This trace is unassessed/)).toBeVisible();
		await page.getByRole("button", { name: "Next operations" }).click();
		await page.getByRole("button", { name: "Operation 50" }).press("Enter");
		await expect(
			page.getByText("<script>literal</script>", { exact: true }),
		).toBeVisible();
		await expect(page.getByText("Pay invoice", { exact: true })).toBeVisible();
		await page.getByRole("button", { name: "Use selected operation" }).click();
		const note = page.getByRole("textbox", {
			name: "Observation",
			exact: true,
		});
		await note.fill("Retry started after payment");
		await page.route("**/observations?*", (route) =>
			route.request().method() === "POST"
				? route.fulfill({ status: 503 })
				: route.continue(),
		);
		await page.getByRole("button", { name: "Save draft" }).click();
		await expect(page.getByText(/Could not save/)).toBeVisible();
		await expect(note).toHaveValue("Retry started after payment");
		await page.unroute("**/observations?*");
		await page
			.getByRole("checkbox", { name: "First meaningful failure" })
			.check();
		await page.getByRole("button", { name: "Save draft" }).click();
		await expect(page.getByText("Private draft saved")).toBeVisible();
		await page.reload();
		await page.getByRole("button", { name: "Resume draft" }).click();
		await expect(note).toHaveValue("Retry started after payment");
		await page.getByRole("button", { name: "Submit observation" }).click();
		await page.getByRole("button", { name: "Revise" }).click();
		await note.fill("Retry started after authorization");
		await page.getByRole("button", { name: "Submit observation" }).click();
		await page.getByText("Revision 2", { exact: true }).click();
		await page.getByRole("button", { name: "Open op-50" }).last().click();
		await expect(
			page.getByRole("heading", { name: "Selected operation" }),
		).toBeVisible();
		await expect(
			page.getByText("<script>literal</script>", { exact: true }),
		).toBeVisible();
		await page.screenshot({ path: "/private/tmp/tessera-review.png" });
		await page.setViewportSize({ width: 390, height: 844 });
		await page.getByRole("button", { name: "Published observations" }).click();
		await expect(
			page.getByText("Retry started after authorization"),
		).toBeVisible();
		expect(
			await page.evaluate(
				() => document.documentElement.scrollWidth <= window.innerWidth,
			),
		).toBeTruthy();
		await page.screenshot({ path: "/private/tmp/tessera-review-mobile.png" });
		await page.getByRole("button", { name: "Independent review" }).click();
		await page.getByRole("button", { name: "Revise" }).click();
		await note.fill("My pending correction");
		const other = await page.context().newPage();
		await other.goto(page.url());
		await other.getByRole("button", { name: "Revise" }).click();
		await other
			.getByRole("textbox", { name: "Observation", exact: true })
			.fill("Correction from another tab");
		await other.getByRole("button", { name: "Submit observation" }).click();
		await expect(other.getByText("Observation submitted")).toBeVisible();
		await other.close();
		await page.getByRole("button", { name: "Submit observation" }).click();
		await expect(page.getByText(/Another edit was saved/)).toBeVisible();
		await expect(note).toHaveValue("My pending correction");
		await expect(page.getByText("Correction from another tab")).toBeVisible();
		await page.getByRole("button", { name: /Keep my edits/ }).click();
		await page.getByRole("button", { name: "Submit observation" }).click();
		await expect(page.getByText("Observation submitted")).toBeVisible();
		await page.getByRole("button", { name: "← Cohort" }).click();
		await page.setViewportSize({ width: 1440, height: 900 });
		const cohortUrl = page.url();
		await page.getByRole("link", { name: "browser-trace" }).first().click();
		await expect(page).toHaveURL(/capture=/);
		await expect(page.getByText("browser-trace").first()).toBeVisible();
		await expect(page.getByText("Pay invoice", { exact: true })).toBeVisible();
		await page.getByRole("link", { name: "Next operations" }).click();
		await page.getByRole("button", { name: "Operation 50" }).click();
		await expect(
			page.getByText("<script>literal</script>", { exact: true }),
		).toBeVisible();
		await page.goto(cohortUrl);
		await page.setViewportSize({ width: 390, height: 844 });
		await expect(
			page.getByRole("heading", { name: "Checkout investigation" }),
		).toBeVisible();
		await page.getByRole("button", { name: "← Studies" }).click();
		await page.getByRole("button", { name: /Checkout investigation/ }).click();
		await expect(
			page.getByRole("link", { name: "browser-trace" }).first(),
		).toBeVisible();
		await page.getByText("New cohort", { exact: true }).click();
		await page
			.getByLabel("Purpose", { exact: true })
			.last()
			.fill("Checkout outcomes");
		await page.getByLabel("Purpose of selection").selectOption("measurement");
		await page.getByLabel("Selection method").selectOption("targeted");
		await expect(page.getByLabel("Purpose of selection")).toBeDisabled();
		await expect(page.getByLabel("Purpose of selection")).toHaveValue(
			"discovery",
		);
		await page.getByLabel("Session ID (optional)").fill("checkout");
		const outcome = page.locator('select[name="outcome"]');
		await outcome.selectOption("failed");
		await page.getByRole("button", { name: "Create cohort" }).click();
		await expect(page.getByRole("alert")).toContainText("No retained traces");
		await expect(page.getByRole("alert")).toBeInViewport({ ratio: 1 });
		await page.screenshot({ path: "/private/tmp/tessera-target-form.png" });
		await outcome.selectOption("unknown");
		await page.getByRole("button", { name: "Create cohort" }).click();
		const targeted = page
			.getByRole("heading", { name: "Checkout outcomes" })
			.locator("..");
		await expect(targeted.getByText(/targeted · unknown/)).toBeVisible();
		await expect(
			targeted.getByText(/All matches for this outcome/),
		).toBeVisible();
		await expect(targeted.getByRole("link")).toHaveCount(1);
		await expect(targeted.getByRole("link")).toHaveText(/browser-trace-2/);
		await targeted.getByText("Selection details", { exact: true }).click();
		await expect(targeted.getByText("Session: checkout")).toBeVisible();
		await targeted.scrollIntoViewIfNeeded();
		expect(
			await page.evaluate(
				() => document.documentElement.scrollWidth <= window.innerWidth,
			),
		).toBeTruthy();
		await page.screenshot({
			path: "/private/tmp/tessera-analysis-mobile.png",
			fullPage: true,
		});
		await page.reload();
		await page.getByText("New cohort", { exact: true }).click();
		await page
			.getByLabel("Purpose", { exact: true })
			.last()
			.fill("Across outcomes");
		await page.getByLabel("Selection method").selectOption("stratified");
		await page.getByLabel("Purpose of selection").selectOption("measurement");
		await expect(outcome).toHaveCount(0);
		await page.getByLabel("Maximum traces per outcome").fill("1");
		await page.getByRole("button", { name: "Create cohort" }).click();
		const groups = page
			.getByRole("heading", { name: "Across outcomes" })
			.locator("..");
		await expect(groups.getByText(/Random within each outcome/)).toBeVisible();
		await groups.getByText("Selection details", { exact: true }).click();
		const table = groups.getByRole("table");
		await expect(table.getByRole("row", { name: /failed/i })).toContainText(
			"100.00%",
		);
		await expect(table.getByRole("row", { name: /unknown/i })).toContainText(
			"50.00%",
		);
		await expect(groups.getByRole("link")).toHaveCount(2);
		await groups.getByText("Add traces", { exact: true }).click();
		await groups
			.getByLabel("Reason for adding")
			.fill("Review both checkout traces");
		await groups
			.getByLabel("Trace IDs to add, separated by commas or lines")
			.fill("browser-trace, browser-trace-2");
		await groups.getByRole("button", { name: "Add to cohort" }).click();
		await expect(groups.getByText(/Exclude manual additions/)).toBeVisible();
		await expect(groups.getByRole("link")).toHaveCount(3);
		await expect(table.getByRole("row", { name: /unknown/i })).toContainText(
			"50.00%",
		);
		for (const width of [390, 1440]) {
			await page.setViewportSize({ width, height: 900 });
			await table.scrollIntoViewIfNeeded();
			expect(
				await table.evaluate(
					(el) => el.scrollWidth <= el.parentElement.clientWidth,
				),
			).toBeTruthy();
			await page.screenshot({
				path: `/private/tmp/tessera-strata-${width}.png`,
			});
		}
	} finally {
		await browser.close();
	}
})().catch((error) => {
	console.error(error);
	process.exit(1);
});
