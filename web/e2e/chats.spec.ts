import { expect, test, type Page } from "@playwright/test";

import { fillIn, PASSWORD, register } from "./helpers";

const CHAT_URL = /\/chats\/[0-9a-f-]{36}$/;
// Written in three pieces by the scripted model in api/scripts/e2e_server.py.
const REPLY = "Where are you flying from?";

const nav = (page: Page) => page.getByRole("navigation", { name: "Chats" });
const chatLinks = (page: Page) => nav(page).getByRole("listitem").getByRole("link");
const messageBox = (page: Page) => page.getByRole("textbox", { name: "Message" });
const messages = (page: Page) => page.getByRole("region", { name: "Messages" }).getByRole("listitem");

async function say(page: Page, text: string) {
  await messageBox(page).fill(text);
  await messageBox(page).press("Enter");
}

/** Start a chat with its first message and wait for the whole reply. */
async function startChat(page: Page, text: string) {
  await nav(page).getByRole("link", { name: "New chat", exact: true }).click();
  await expect(page).toHaveURL("/");
  await say(page, text);
  await expect(page).toHaveURL(CHAT_URL);
  await expect(messages(page).last()).toContainText(REPLY);
  await expect(page.getByText("Wilbur is writing…")).toBeHidden();
  return new URL(page.url()).pathname;
}

test("a chat is created by its first message, and the reply arrives in pieces", async ({
  page,
}) => {
  await register(page, "e2e-9@example.com");
  await nav(page).getByRole("link", { name: "New chat", exact: true }).click();
  await messageBox(page).fill("To Tokyo");
  await page.reload();
  await expect(page.getByText("No chats yet")).toBeVisible();

  await say(page, "To Tokyo with card 4111 1111 1111 1111");
  await expect(page).toHaveURL(CHAT_URL);
  // The start of the reply shows before the end exists.
  await expect(messages(page).last()).toContainText("Where are you");
  expect(await messages(page).last().textContent()).not.toContain("from?");
  await expect(page.getByText("Wilbur is writing…")).toBeVisible();
  await expect(chatLinks(page)).toHaveCount(1);

  await expect(messages(page).last()).toContainText(REPLY);
  await expect(messages(page)).toHaveCount(2);
  await expect(messages(page).first()).toHaveText("You: To Tokyo with card [card number removed]");
  await expect(chatLinks(page)).toHaveText("To Tokyo with card [card number removed]");

  await say(page, "Seattle");
  await expect(messages(page)).toHaveCount(4);
  await expect(messages(page).last()).toContainText(REPLY);
  // Reloading before the reply is finished would cut it short.
  await expect(page.getByText("Wilbur is writing…")).toBeHidden();
  await page.reload();
  await expect(messages(page)).toHaveCount(4);
  await expect(page.getByText("This reply was cut short.")).toBeHidden();
});

test("a reply carries on while another chat is open", async ({ page }) => {
  await register(page, "e2e-10@example.com");
  const first = await startChat(page, "First trip");
  await startChat(page, "Second trip");
  await page.locator(`a[href="${first}"]`).click();
  await expect(messages(page).first()).toContainText("First trip");
  await say(page, "Seattle");
  await expect(page.getByText("Wilbur is writing…")).toBeVisible();
  await nav(page).getByRole("link", { name: "Second trip" }).click();
  await expect(messages(page).first()).toContainText("Second trip");
  await expect(messages(page)).toHaveCount(2);
  await page.waitForTimeout(2500);
  await page.locator(`a[href="${first}"]`).click();
  await expect(messages(page)).toHaveCount(4);
  await expect(messages(page).last()).toHaveText(`Wilbur: ${REPLY}`);
});

test("a failed reply keeps its text after a reload", async ({ page }) => {
  await register(page, "e2e-11@example.com");
  await say(page, "Please fail");
  await expect(page.getByText("Wilbur couldn't write a reply.")).toBeVisible();
  for (const reload of [false, true]) {
    if (reload) await page.reload();
    await expect(messages(page).last()).toContainText(REPLY);
    await expect(messages(page).last()).toContainText("This reply was cut short.");
  }
  await say(page, "Again");
  await expect(messages(page)).toHaveCount(4);
  await expect(page.getByText("Wilbur couldn't write a reply.")).toBeHidden();
});

test("closing the page keeps the text so far", async ({ page, context }) => {
  await register(page, "e2e-12@example.com");
  await say(page, "To Tokyo");
  await expect(messages(page).last()).toContainText("Where are you");
  const path = new URL(page.url()).pathname;
  await page.close();
  const next = await context.newPage();
  await expect(async () => {
    await next.goto(path);
    await expect(messages(next).last()).toContainText("This reply was cut short.", { timeout: 500 });
  }).toPass();
  await expect(messages(next).last()).toContainText("Where are you");
});

test("open and delete chats", async ({ page }) => {
  await register(page, "e2e-2@example.com");
  const first = await startChat(page, "First trip");
  const second = await startChat(page, "Second trip");
  await expect(chatLinks(page)).toHaveText(["Second trip", "First trip"]);

  await chatLinks(page).nth(1).click();
  await expect(page).toHaveURL(first);
  await page.reload();
  await expect(chatLinks(page).nth(1)).toHaveAttribute("aria-current", "page");
  await expect(chatLinks(page).nth(0)).not.toHaveAttribute("aria-current");

  await page.route(`**/api${first}`, (route) => route.fulfill({ status: 500 }));
  await page.getByRole("button", { name: "Delete First trip" }).click();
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
  const path = await startChat(page, "Private trip");

  const other = await browser.newPage();
  await register(other, "e2e-4@example.com");
  for (const url of [path, "/chats/00000000-0000-4000-8000-000000000000", "/chats/nonsense"]) {
    await other.goto(url);
    await expect(other.getByRole("heading", { name: "Chat not found" })).toBeVisible();
  }
  await startChat(other, "My own trip");
  await other.close();
});

test("the next person to log in never sees the last person's chats", async ({ page }) => {
  await register(page, "e2e-5@example.com");
  const path = await startChat(page, "Private trip");
  await page.getByRole("button", { name: "Log out" }).click();
  await expect(page).toHaveURL("/login");
  await page.goBack();
  await expect(page).toHaveURL("/login");
  await expect(page.locator(`a[href="${path}"]`)).toHaveCount(0);
  await expect(page.getByText("Private trip")).toHaveCount(0);

  await register(page, "e2e-6@example.com");
  await expect(page.getByText("No chats yet")).toBeVisible();
  await expect(page.locator(`a[href="${path}"]`)).toHaveCount(0);
  await expect(page.getByText("Private trip")).toHaveCount(0);
});

test("a session that ends while the app is open leads to a clean login", async ({
  page,
  context,
}) => {
  await register(page, "e2e-7@example.com");
  const older = await startChat(page, "First trip");
  await startChat(page, "Second trip");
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
    const menu = page.getByRole("button", { name: "Open chats" });
    await expect(nav(page)).toBeHidden();

    await menu.click();
    const first = await startChat(page, "First trip");
    await expect(nav(page)).toBeHidden();

    await menu.click();
    await startChat(page, "Second trip");
    await expect(nav(page)).toBeHidden();
    await menu.click();
    await nav(page).locator(`a[href="${first}"]`).click();
    await expect(page).toHaveURL(first);
    await expect(nav(page)).toBeHidden();

    await menu.click();
    await page.getByRole("button", { name: "Delete First trip" }).click();
    await page.getByRole("button", { name: "Delete chat" }).click();
    await expect(page).toHaveURL("/");
    await expect(nav(page)).toBeHidden();

    await menu.click();
    await page.getByRole("button", { name: "Log out" }).click();
    await expect(page).toHaveURL("/login");
    await fillIn(page, email, PASSWORD, "Log in");
    await expect(page).toHaveURL("/");
  });
});
