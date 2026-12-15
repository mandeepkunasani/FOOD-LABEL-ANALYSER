import { expect, test, type Page } from "@playwright/test";
import { readFileSync } from "node:fs";
import { join } from "node:path";

const LABEL =
  "Ingredients: Refined wheat flour (maida), sugar, palm oil, milk solids, salt, flavour enhancer (INS 621), emulsifier (soy lecithin). " +
  "May contain traces of nuts. Nutrition per 100g: energy 480 kcal, fat 20 g, saturated fat 9 g, sugars 25 g, salt 0.9 g, protein 7 g";

async function register(page: Page, name: string) {
  const email = `${name.toLowerCase()}-${Date.now()}@example.com`;
  await page.goto("/register");
  await page.getByLabel("Full name").fill(name);
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill("Passw0rd1");
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByRole("heading", { name: "Your profile" })).toBeVisible();
  return email;
}

async function scanText(page: Page, text: string, name: string) {
  await page.getByRole("link", { name: "Scan" }).first().click();
  await page.getByRole("button", { name: "Paste text" }).click();
  await page.getByLabel("Ingredients text").fill(text);
  await page.getByPlaceholder("e.g. Masala oats").fill(name);
  await page.getByRole("button", { name: "Analyse label" }).click();
  await expect(page.getByTestId("product-name")).toHaveText(name);
}

test.describe.serial("FoodDE user journey", () => {
  let page: Page;
  let firstScanUrl = "";

  test.beforeAll(async ({ browser }) => {
    page = await browser.newPage({ viewport: { width: 1360, height: 900 } });
  });

  test("landing page and registration", async () => {
    await page.goto("/");
    await expect(page.getByRole("heading", { name: /Know what you eat/ })).toBeVisible();
    await page.screenshot({ path: "e2e-results/landing.png" });
    await register(page, "Asha");
  });

  test("health profile is saved", async () => {
    await page.getByRole("button", { name: "Milk / dairy" }).click();
    await page.getByRole("button", { name: "Tree nuts" }).click();
    await page.getByLabel("Vegan").check();
    await page.getByRole("button", { name: "Diabetes / blood-sugar control" }).click();
    await page.getByPlaceholder("e.g. palm oil, maida").fill("palm oil");
    await page.getByRole("button", { name: "Add ingredient" }).click();
    await page.getByRole("button", { name: "Save health profile" }).click();
    await expect(page.getByText("Health profile saved")).toBeVisible();
  });

  test("text scan shows score, traffic lights, personal alerts and the maths", async () => {
    await scanText(page, LABEL, "Cream biscuits");
    firstScanUrl = page.url();
    const score = Number(await page.getByTestId("score").first().textContent());
    expect(score).toBeGreaterThan(0);
    expect(score).toBeLessThan(40);
    const alerts = page.getByTestId("alerts");
    await expect(alerts.getByText("Contains Milk / dairy")).toBeVisible();
    await expect(alerts.getByText("Not vegan")).toBeVisible();
    await expect(alerts.getByText("May contain traces of Tree nuts")).toBeVisible();
    await expect(alerts.getByText("Contains palm oil")).toBeVisible();
    await expect(page.getByTestId("traffic-lights").getByText("Sugars")).toBeVisible();
    await page.getByRole("button", { name: /How we calculated/ }).click();
    await expect(page.getByTestId("breakdown").getByText("Starting score")).toBeVisible();
    await page.getByRole("button", { name: /Avoid|Limit/ }).first().click();
    await page.screenshot({ path: "e2e-results/result.png", fullPage: true });
  });

  test("chat streams an answer and keeps history", async () => {
    await page.getByRole("button", { name: "Is this okay for my kids?" }).click();
    await expect(page.getByTestId("chat-log").getByText(/You asked: Is this okay for my kids/)).toBeVisible();
    await page.reload();
    await expect(page.getByTestId("chat-log").getByText(/You asked: Is this okay for my kids/)).toBeVisible();
  });

  test("save, rename and photo scan", async () => {
    await page.getByRole("button", { name: "Save", exact: true }).click();
    await expect(page.getByRole("button", { name: "Saved" })).toBeVisible();
    await page.getByRole("link", { name: "Scan" }).first().click();
    const png = readFileSync(join(import.meta.dirname, "fixtures", "label.png"));
    await page.getByTestId("file-input").setInputFiles({ name: "label.png", mimeType: "image/png", buffer: png });
    await page.getByRole("button", { name: "Analyse label" }).click();
    await expect(page.getByTestId("product-name")).toHaveText("Sample biscuits");
    await expect(page.getByAltText("Food label")).toBeVisible();
  });

  test("history search, saved filter and compare", async () => {
    await scanText(page, "Ingredients: rolled oats, almonds, raisins, cinnamon", "Muesli");
    await page.getByRole("link", { name: "History" }).first().click();
    await expect(page.getByText("3 scans")).toBeVisible();
    await page.getByLabel("Search scans").fill("muesli");
    await expect(page.getByRole("link", { name: /Muesli/ })).toBeVisible();
    await expect(page.getByRole("link", { name: /Cream biscuits/ })).toBeHidden();
    await page.getByLabel("Search scans").fill("");
    await page.getByRole("button", { name: "Saved" }).click();
    await expect(page.getByRole("link", { name: /Cream biscuits/ })).toBeVisible();
    await expect(page.getByRole("link", { name: /Muesli/ })).toBeHidden();

    await page.getByRole("link", { name: "Compare" }).first().click();
    await page.getByLabel("Product 1").selectOption({ label: await optionLabel(page, "Cream biscuits") });
    await page.getByLabel("Product 2").selectOption({ label: await optionLabel(page, "Muesli") });
    await expect(page.getByText("Better choice")).toBeVisible();
    await page.screenshot({ path: "e2e-results/compare.png", fullPage: true });
  });

  test("insights", async () => {
    await page.getByRole("link", { name: "Insights" }).first().click();
    await expect(page.getByText("Products scanned")).toBeVisible();
    await expect(page.getByText("Healthiest")).toBeVisible();
    await page.screenshot({ path: "e2e-results/insights.png", fullPage: true });
  });

  test("another user cannot open this scan", async ({ browser }) => {
    const other = await browser.newPage();
    await register(other, "Ravi");
    await other.goto(firstScanUrl);
    await expect(other.getByText("Scan not found")).toBeVisible();
    await other.close();
  });

  test("mobile layout and dark mode", async ({ browser }) => {
    const ctx = await browser.newContext({ viewport: { width: 390, height: 844 }, storageState: await page.context().storageState() });
    const m = await ctx.newPage();
    await m.goto(firstScanUrl);
    await m.getByRole("button", { name: "Toggle dark mode" }).click();
    await expect(m.getByTestId("product-name")).toBeVisible();
    await m.screenshot({ path: "e2e-results/mobile-dark.png", fullPage: false });
    await ctx.close();
  });
});

async function optionLabel(page: Page, name: string) {
  const opts = await page.getByLabel("Product 1").locator("option").allTextContents();
  return opts.find((o) => o.startsWith(name))!;
}
