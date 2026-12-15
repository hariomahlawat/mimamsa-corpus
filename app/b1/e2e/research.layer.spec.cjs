// V3 integration item 7 journeys with the research layer switched ON (project "research"; separate service and database,
// synthetic inputs from research_fixture.cjs). Admin and User see the same page: research states with their
// qualifications (never legal validation), the C2 treatment feed as HELD (no item), manual renditions by locator only.
const { test, expect } = require("playwright/test");
const { login } = require("./helpers.cjs");
const { CANARY } = require("./research_fixture.cjs");

for (const user of ["reader", "admin"]) {
  test(`RL-01 ${user}: research layer page shows qualified research leads, a held feed and locators only`, async ({ page }) => {
    await login(page, user);
    const link = page.locator("#workspaces a", { hasText: "Research layer" });
    await expect(link).toBeVisible();
    await link.click();
    await expect(page).toHaveURL(/\/research-layer$/);
    await expect(page.locator("#rl-notice")).toContainText("not legal authority");
    await expect(page.locator("section.research-layer")).toContainText("Research candidate, not legally validated");
    const inst = page.locator("#rl-instruments");
    await expect(inst.locator("tr[data-doc=syn-s-act]")).toContainText("Derived against the copy served here");
    await expect(inst.locator("tr[data-doc=syn-s-rule]")).toContainText("Derived against a different copy");

    await inst.locator("tr[data-doc=syn-s-act] a").click();
    await expect(page).toHaveURL(/\/research-layer\/syn-s-act$/);
    const rows = page.locator("#rl-provision-table tbody tr");
    await expect(rows).toHaveCount(5);
    for (let i = 0; i < 5; i++) await expect(rows.nth(i).locator("li[data-code=NOT_LEGALLY_REVIEWED]")).toHaveText(/Not legally reviewed/);
    const missing = page.locator("#rl-provision-table tr[data-provision='s.2']");
    await expect(missing).toContainText("Not verifiable: record missing");
    await expect(missing).toContainText("Insufficient information");
    await expect(page.locator("#rl-provision-table")).not.toContainText("ESTABLISHED");

    await expect(page.locator("#rl-treatments")).toContainText("Held");
    await expect(page.locator("#rl-treatments-notice")).toContainText("No treatment item is available");
    await expect(page.locator("#rl-treatments table")).toHaveCount(0);

    const miml = page.locator("#rl-miml-table tbody tr");
    await expect(miml).toHaveCount(8);
    for (let i = 0; i < 8; i++) await expect(miml.nth(i)).toContainText("Not available");
    await expect(page.locator("#rl-miml-table")).toContainText("APP_TEXT_PATH_NOT_ENABLED");   // even a TEXT_ALL_USERS record shows no text

    const text = await page.locator("body").innerText();
    expect(text).not.toContain(CANARY.split(" ")[0]);
    expect(text).not.toContain("private-miml-store");
  });
}

test("RL-02 the research layer needs a session", async ({ page }) => {
  await page.goto("/research-layer");
  await expect(page.locator("#username")).toBeVisible();
  expect((await page.request.get("/api/research/status")).status()).toBe(401);
});
