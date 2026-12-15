// V3 integration item 7: with the research-layer switch OFF (the default "syn" service) the UI shows nothing of it.
const { test, expect } = require("playwright/test");
const { login } = require("./helpers.cjs");

test("RL-OFF-01 no research-layer link, page or route when the switch is off", async ({ page }) => {
  await login(page, "admin");
  await expect(page.locator("#workspaces a", { hasText: "Administration" })).toBeVisible();
  await expect(page.locator("#workspaces a", { hasText: "Research layer" })).toHaveCount(0);
  await page.goto("/research-layer");
  await expect(page.locator("#main h1")).toHaveText("Not found");
  await expect(page.locator("section.research-layer")).toHaveCount(0);
  expect((await page.request.get("/api/research/status")).status()).toBe(404);
});
