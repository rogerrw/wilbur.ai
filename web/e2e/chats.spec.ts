import { expect, test, type Page } from "@playwright/test";

import { fillIn, PASSWORD, register } from "./helpers";

const CHAT_URL = /\/chats\/[0-9a-f-]{36}$/;

const chatLinks = (page: Page) =>
  page.getByRole("navigation", { name: "Chats" }).getByRole("listitem").getByRole("link");

async function startChat(page: Page) {
  const previous = page.url();
  await page
    .getByRole("navigation", { name: "Chats" })
    .getByRole("button", { name: "New chat", exact: true })
    .click();
  await page.waitForURL((url) => CHAT_URL.test(url.href) && url.href !== previous);
  return new URL(page.url()).pathname;
}

test("start, open and delete chats", async ({ page }) => {
  await register(page, "e2e-2@example.com");
  await expect(page.getByText("No chats yet")).toBeVisible();

  const first = await startChat(page);
  await expect(page.getByRole("heading", { name: "No messages yet" })).toBeVisible();
  await expect(page.getByRole("textbox", { name: "Message" })).toBeDisabled();
  await expect(page.getByText("You can't send messages yet.")).toBeVisible();

  const second = await startChat(page);
  await expect(chatLinks(page)).toHaveCount(2);
  await expect(chatLinks(page).nth(0)).toHaveAttribute("href", second);
  await expect(chatLinks(page).nth(1)).toHaveAttribute("href", first);

  await chatLinks(page).nth(1).click();
  await expect(page).toHaveURL(first);
  await page.reload();
  await expect(chatLinks(page).nth(1)).toHaveAttribute("aria-current", "page");
  await expect(chatLinks(page).nth(0)).not.toHaveAttribute("aria-current");

  await page.route(`**/api${first}`, (route) => route.fulfill({ status: 500 }));
  await page.getByRole("button", { name: "Delete New chat" }).nth(1).click();
  const confirm = page.getByRole("alertdialog").getByRole("button", { name: "Delete chat" });
  await confirm.click();
  await expect(page.getByText("Couldn't delete this chat.")).toBeVisible();
  await expect(page).toHaveURL(first);

  await page.unroute(`**/api${first}`);
  await confirm.click();
  await expect(page).toHaveURL("/");
  await expect(page.getByRole("alertdialog")).toBeHidden();
  await expect(chatLinks(page)).toHaveCount(1);
  await expect(chatLinks(page)).toHaveAttribute("href", second);

  await page.goBack();
  await expect(page).toHaveURL(first);
  await expect(page.getByRole("heading", { name: "Chat not found" })).toBeVisible();
});

test("chats that don't exist or belong to someone else are not found", async ({
  page,
  browser,
}) => {
  await register(page, "e2e-3@example.com");
  const path = await startChat(page);

  const other = await browser.newPage();
  await register(other, "e2e-4@example.com");
  for (const url of [path, "/chats/00000000-0000-4000-8000-000000000000", "/chats/nonsense"]) {
    await other.goto(url);
    await expect(other.getByRole("heading", { name: "Chat not found" })).toBeVisible();
  }
  await startChat(other);
  await expect(other.getByRole("heading", { name: "No messages yet" })).toBeVisible();
  await other.close();
});

test("the next person to log in never sees the last person's chats", async ({ page }) => {
  await register(page, "e2e-5@example.com");
  const path = await startChat(page);
  await page.getByRole("button", { name: "Log out" }).click();
  await expect(page).toHaveURL("/login");
  await page.goBack();
  await expect(page).toHaveURL("/login");
  await expect(page.locator(`a[href="${path}"]`)).toHaveCount(0);

  await register(page, "e2e-6@example.com");
  await expect(page.getByText("No chats yet")).toBeVisible();
  await expect(page.locator(`a[href="${path}"]`)).toHaveCount(0);
});

test("a session that ends while the app is open leads to a clean login", async ({
  page,
  context,
}) => {
  await register(page, "e2e-7@example.com");
  await startChat(page);
  const older = await startChat(page);
  await startChat(page);
  await page.evaluate(() => Object.assign(window, { kept: true }));
  await context.clearCookies();
  await page.locator(`a[href="${older}"]`).click();
  await expect(page).toHaveURL("/login");
  // A full page load, so nothing from the old session is left in memory.
  expect(await page.evaluate(() => "kept" in window)).toBe(false);
});

test.describe("on a phone", () => {
  test.use({ viewport: { width: 390, height: 844 }, hasTouch: true });

  test("the chat list opens from a menu and closes when a chat opens", async ({ page }) => {
    const email = "e2e-8@example.com";
    await register(page, email);
    const nav = page.getByRole("navigation", { name: "Chats" });
    const menu = page.getByRole("button", { name: "Open chats" });
    await expect(nav).toBeHidden();

    await menu.click();
    const first = await startChat(page);
    await expect(nav).toBeHidden();
    await expect(page.getByRole("heading", { name: "No messages yet" })).toBeVisible();

    await menu.click();
    await startChat(page);
    await expect(nav).toBeHidden();
    await menu.click();
    await nav.locator(`a[href="${first}"]`).click();
    await expect(page).toHaveURL(first);
    await expect(nav).toBeHidden();

    await menu.click();
    await page.getByRole("button", { name: "Delete New chat" }).nth(1).click();
    await page.getByRole("button", { name: "Delete chat" }).click();
    await expect(page).toHaveURL("/");
    await expect(nav).toBeHidden();

    await menu.click();
    await page.getByRole("button", { name: "Log out" }).click();
    await expect(page).toHaveURL("/login");
    await fillIn(page, email, PASSWORD, "Log in");
    await expect(page).toHaveURL("/");
  });
});
