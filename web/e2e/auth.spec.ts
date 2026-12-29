import { expect, test, type Page } from "@playwright/test";

const PASSWORD = "correct horse battery";

async function fillIn(page: Page, email: string, password: string, button: string) {
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: button }).click();
}

test("register, log out, and log back in", async ({ page }) => {
  const email = "e2e-0@example.com";
  await page.goto("/");
  await expect(page).toHaveURL("/login");

  await page.getByRole("link", { name: "Create an account" }).click();
  await fillIn(page, email, PASSWORD, "Create account");
  await expect(page.getByRole("heading", { name: "You're signed in" })).toBeVisible();
  await expect(page.getByText(email)).toBeVisible();

  await page.goto("/login");
  await expect(page).toHaveURL("/");

  await page.getByRole("button", { name: "Log out" }).click();
  await expect(page).toHaveURL("/login");
  await page.goto("/");
  await expect(page).toHaveURL("/login");

  await fillIn(page, email, "not the password", "Log in");
  await expect(page.getByText("Wrong email or password")).toBeVisible();
  await fillIn(page, email, PASSWORD, "Log in");
  await expect(page.getByRole("heading", { name: "You're signed in" })).toBeVisible();
});

test("an email that isn't on the allowlist is refused", async ({ page }) => {
  await page.goto("/register");
  await fillIn(page, "stranger@example.com", PASSWORD, "Create account");
  await expect(page.getByText("This email can't be registered.")).toBeVisible();
});

test("a session that ended elsewhere returns to login", async ({ page, context }) => {
  await context.addCookies([
    { name: "wilbur_session", value: "expired", url: "http://localhost:3011" },
  ]);
  await page.goto("/");
  await expect(page).toHaveURL("/login");
});

test("page scripts cannot read the session cookie", async ({ page }) => {
  await page.goto("/register");
  await fillIn(page, "e2e-1@example.com", PASSWORD, "Create account");
  await expect(page.getByRole("heading", { name: "You're signed in" })).toBeVisible();
  expect(await page.evaluate(() => document.cookie)).toBe("");
});
