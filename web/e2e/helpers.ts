import { expect, type Page } from "@playwright/test";

export const PASSWORD = "correct horse battery";

export async function fillIn(page: Page, email: string, password: string, button: string) {
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: button }).click();
}

export async function register(page: Page, email: string) {
  await page.goto("/register");
  await fillIn(page, email, PASSWORD, "Create account");
  await expect(page.getByRole("heading", { name: "Start your first chat" })).toBeVisible();
}
