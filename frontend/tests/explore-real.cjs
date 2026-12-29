const { chromium, expect } = require("@playwright/test");

(async () => {
  const [origin, project, environment, token] = process.argv.slice(2);
  const browser = await chromium.launch({ channel: "chrome", headless: true });
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  try {
    await page.goto(`${origin}/projects/${project}/environments/${environment}/explore`);
    expect(await page.evaluate(() => document.documentElement.scrollHeight <= window.innerHeight)).toBe(true);
    const tracePane = page.getByRole("region", { name: "Traces", exact: true }).locator("..");
    expect(await tracePane.evaluate((node) => getComputedStyle(node).overflowY)).toBe("auto");
    await expect(page.getByRole("link", { name: "recorded", exact: true })).toBeVisible();
    const width = page.getByLabel("Trace panel width");
    await width.focus();
    const initialWidth = Number(await width.inputValue());
    await page.keyboard.press("ArrowRight");
    await expect(width).toHaveValue(String(initialWidth + 1));
    await page.reload();
    await expect(width).toHaveValue(String(initialWidth + 1));
    await page.getByRole("button", { name: "Reset layout" }).click();
    await expect(width).toHaveValue(String(initialWidth));
    if (await page.getByText("Filter or find a trace").locator("..").getAttribute("open") === null) await page.getByText("Filter or find a trace").click();
    await page.getByLabel("Trace ID starts with").fill("no-such-trace");
    await page.getByRole("button", { name: "Apply filters" }).click();
    await expect(page.getByText("No matching traces in the selected scope.")).toBeVisible();
    await page.goBack();
    if (await page.getByText("Filter or find a trace").locator("..").getAttribute("open") === null) await page.getByText("Filter or find a trace").click();
    await page.getByLabel("Trace ID starts with").fill("trace-054");
    await page.getByLabel("Execution status").selectOption("unknown");
    await page.getByRole("button", { name: "Apply filters" }).click();
    await expect(page).toHaveURL(/prefix=trace-054/);
    await expect(page.getByRole("link", { name: "trace-054" })).toBeVisible();
    await expect(page.getByRole("link", { name: "trace-000" })).toHaveCount(0);
    await page.goBack();
    await expect(page.getByRole("link", { name: "Next sessions" })).toBeVisible();
    await page.getByRole("link", { name: "Next sessions" }).click();
    await expect(page.getByRole("link", { name: "First sessions" })).toBeVisible();
    await page.getByRole("link", { name: "First sessions" }).click();
    await page.getByRole("link", { name: "Next page", exact: true }).click();
    await expect(page.getByRole("link", { name: "trace-054" })).toBeVisible();
    await page.getByRole("link", { name: "First page" }).click();
    await page.getByRole("link", { name: "recorded", exact: true }).click();
    await expect(page).toHaveURL(/session=recorded/);
    await expect(page.getByRole("link", { name: "trace-001" })).toBeVisible();
    await page.getByRole("link", { name: "trace-000" }).click();
    await expect(page.getByText("work", { exact: true }).first()).toBeVisible();
    await page.getByRole("button", { name: "Create stable link" }).click();
    await expect(page).toHaveURL(/capture=/);
    const response = await page.request.post(`${origin}/api/v1/projects/${project}/evidence/ingest`, {
      headers: { Authorization: `Bearer ${token}` },
      data: { spans: [{ id: "later", trace_id: "trace-000", name: "later work" }] },
    });
    expect(response.status()).toBe(200);
    await page.reload();
    await expect(page.getByText("work", { exact: true }).first()).toBeVisible();
    await expect(page.getByText("later work", { exact: true })).toHaveCount(0);
    await page.screenshot({ path: "/private/tmp/tessera-50-desktop.png", fullPage: true });
    await page.getByRole("link", { name: "Show current evidence" }).click();
    await expect(page.getByText("later work", { exact: true }).first()).toBeVisible();
    await page.goBack();
    await expect(page).toHaveURL(/capture=/);
    await page.goto(`${origin}/projects/${project}/environments/${environment}/explore?session=wrong&trace=trace-000`);
    await expect(page.getByRole("alert")).toContainText("unavailable in the selected session");
    await page.getByRole("link", { name: "Show unscoped evidence" }).click();
    await expect(page.getByText("Inspecting unscoped evidence: its environment is unknown.")).toBeVisible();
    await expect(page.getByRole("link", { name: "old", exact: true })).toBeVisible();
    await page.getByRole("link", { name: "old", exact: true }).click();
    await expect(page.getByText("No recorded session").first()).toBeVisible();
    await page.setViewportSize({ width: 390, height: 844 });
    await page.getByRole("button", { name: "Trace details", exact: true }).click();
    await expect(page.getByRole("region", { name: "Trace details" })).toBeVisible();
    await expect(page.getByRole("region", { name: "Traces", exact: true })).toBeHidden();
    await page.getByRole("button", { name: "Traces", exact: true }).click();
    await expect(page.getByRole("region", { name: "Traces", exact: true })).toBeVisible();
    await expect(page.getByRole("region", { name: "Trace details" })).toBeHidden();
    await page.screenshot({ path: "/private/tmp/tessera-50-mobile.png" });
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
    await page.route("**/evidence/traces?*", (route) => route.fulfill({ status: 503, contentType: "application/json", body: JSON.stringify({ detail: "Unavailable" }) }));
    await page.reload();
    await page.getByRole("button", { name: "Traces", exact: true }).click();
    await expect(page.getByRole("alert").first()).toBeVisible({ timeout: 15000 });
  } finally {
    await browser.close();
  }
})().catch((error) => { console.error(error); process.exitCode = 1; });
