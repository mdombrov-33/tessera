const { chromium, expect } = require("@playwright/test");

(async () => {
  const [origin, project, environment] = process.argv.slice(2);
  const browser = await chromium.launch({ channel: "chrome", headless: true });
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  try {
    await page.goto(`${origin}/projects/${project}/environments/${environment}/analyze`);
    await expect(page.getByText("No studies yet. Start one below.")).toBeVisible();
    await page.getByLabel("Name", { exact: true }).fill("Checkout investigation");
    await page.getByLabel("Purpose", { exact: true }).fill("Understand failures");
    await page.getByRole("button", { name: "Create study" }).click();
    await expect(page.getByText("No cohorts in this study yet.")).toBeVisible();
    await page.getByLabel("Purpose", { exact: true }).last().fill("Selected execution");
    await page.getByLabel("Trace IDs, separated by commas or lines").fill("browser-trace");
    await page.getByRole("button", { name: "Create cohort" }).click();
    await expect(page.getByRole("link", { name: "browser-trace" })).toBeVisible();
    await page.getByText("New cohort", {exact:true}).click();
    await page.getByLabel("Selection method").focus();
    await expect(page.getByLabel("Selection method")).toBeFocused();
    await page.getByLabel("Selection method").selectOption("random");
    await expect(page.getByLabel("Sample size")).toBeVisible();
    await page.getByLabel("Purpose", { exact: true }).last().fill("Random sample");
    await page.getByLabel("Sample size").fill("1");
    await page.locator('select[name="outcome"]').selectOption("unknown");
    await page.getByRole("button", { name: "Create cohort" }).click();
    await expect(page.getByRole("heading", { name: "Random sample", exact: true })).toBeVisible();
    const sample = page.getByRole("heading", { name: "Random sample", exact: true }).locator("..");
    await sample.getByText("Selection details").click();
    await expect(sample.getByText("Outcome: unknown")).toBeVisible();
    await expect(sample.getByText(/inclusion probability.*50.00%/)).toBeVisible();
    const manual = page.getByRole("heading", { name: "Selected execution", exact: true }).locator("..");
    await manual.getByText("Add traces", { exact: true }).click();
    await manual.getByLabel("Reason for adding").fill("Follow up");
    await manual.getByLabel("Trace IDs to add, separated by commas or lines").fill("browser-trace, browser-trace-2");
    await manual.getByRole("button", { name: "Add to cohort" }).click();
    await expect(manual.getByText(/Added browser-trace-2 · Follow up/)).toBeVisible();
    await expect(manual.getByRole("link", { name: "browser-trace-2", exact: true })).toBeVisible();
    await page.screenshot({ path: "/private/tmp/tessera-analysis-desktop.png", fullPage: true });
    await page.getByRole("link", { name: "browser-trace" }).first().click();
    await expect(page).toHaveURL(/capture=/);
    await expect(page.getByText("browser-trace").first()).toBeVisible();
    await page.goBack();
    await page.setViewportSize({ width: 390, height: 844 });
    await expect(page.getByRole("heading", {name:"Checkout investigation"})).toBeVisible();
    await page.getByRole("button",{name:"← Studies"}).click();
    await page.getByRole("button", { name: /Checkout investigation/ }).click();
    await expect(page.getByRole("link", { name: "browser-trace" }).first()).toBeVisible();
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBeTruthy();
    await page.screenshot({ path: "/private/tmp/tessera-analysis-mobile.png", fullPage: true });
  } finally {
    await browser.close();
  }
})().catch((error) => { console.error(error); process.exit(1); });
