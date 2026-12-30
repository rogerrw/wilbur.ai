import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { Chat } from "@/lib/chats";
import { reloadTo } from "@/lib/navigation";

import { ChatNav } from "./chat-nav";

const router = { push: vi.fn(), refresh: vi.fn() };
let openChatId: string | undefined;

vi.mock("next/navigation", () => ({
  useRouter: () => router,
  useParams: () => ({ id: openChatId }),
}));
vi.mock("@/lib/navigation", () => ({ reloadTo: vi.fn() }));

const fetchMock = vi.fn<typeof fetch>();
const onNavigate = vi.fn();

beforeEach(() => {
  openChatId = undefined;
  vi.stubGlobal("fetch", fetchMock);
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.resetAllMocks();
});

function chat(id: string, title: string | null): Chat {
  return { id, title, created_at: "2026-12-01T10:00:00Z", updated_at: "2026-12-01T10:00:00Z" };
}

const CHATS = [chat("tokyo", "Seattle to Tokyo"), chat("untitled", null)];

function renderNav(chats = CHATS) {
  render(<ChatNav chats={chats} email="traveler@example.com" onNavigate={onNavigate} />);
}

function reply(status: number, body?: unknown) {
  fetchMock.mockResolvedValue(
    body === undefined ? new Response(null, { status }) : Response.json(body, { status }),
  );
}

async function openDeleteDialog(name = "Delete Seattle to Tokyo") {
  await userEvent.click(screen.getByRole("button", { name }));
  return screen.findByRole("alertdialog");
}

async function confirmDelete() {
  const dialog = await openDeleteDialog();
  await userEvent.click(within(dialog).getByRole("button", { name: "Delete chat" }));
}

describe("the chat list", () => {
  it("links to each chat in the order given, naming untitled ones", () => {
    renderNav();
    const links = within(screen.getByRole("list")).getAllByRole("link");
    expect(links.map((link) => [link.textContent, link.getAttribute("href")])).toEqual([
      ["Seattle to Tokyo", "/chats/tokyo"],
      ["New chat", "/chats/untitled"],
    ]);
  });

  it("marks only the open chat as current", () => {
    openChatId = "tokyo";
    renderNav();
    const current = screen.getAllByRole("link").filter((link) => link.ariaCurrent === "page");
    expect(current.map((link) => link.textContent)).toEqual(["Seattle to Tokyo"]);
  });

  it("says so when there are no chats", () => {
    renderNav([]);
    expect(screen.queryByRole("list")).toBeNull();
    expect(screen.getByText("No chats yet")).toBeTruthy();
  });

  it("shows who is signed in and a way to log out", () => {
    renderNav();
    expect(screen.getByText("traveler@example.com")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Log out" })).toBeTruthy();
  });
});

describe("starting a chat", () => {
  const start = () => userEvent.click(screen.getByRole("button", { name: "New chat" }));

  it("creates it, opens it and updates the list", async () => {
    reply(201, chat("created", null));
    renderNav();
    await start();
    expect(fetchMock).toHaveBeenCalledExactlyOnceWith("/api/chats", { method: "POST" });
    await waitFor(() => expect(router.push).toHaveBeenCalledWith("/chats/created"));
    expect(router.refresh).toHaveBeenCalledOnce();
    expect(onNavigate).toHaveBeenCalledOnce();
  });

  it.each([
    ["the server fails", () => reply(500, {})],
    ["the network fails", () => fetchMock.mockRejectedValue(new TypeError("Failed to fetch"))],
  ])("stays put and explains when %s", async (_, arrange) => {
    arrange();
    renderNav();
    await start();
    expect((await screen.findByRole("alert")).textContent).toContain("Couldn't start a chat");
    expect(router.push).not.toHaveBeenCalled();
    expect(screen.getByRole("button", { name: "New chat" })).toHaveProperty("disabled", false);
  });

  it("creates one chat however often it is clicked", async () => {
    fetchMock.mockReturnValue(new Promise(() => {}));
    renderNav();
    await start();
    await start();
    expect(fetchMock).toHaveBeenCalledOnce();
  });

  it("goes to login with a full page load if the session has ended", async () => {
    reply(401, { detail: "Not signed in" });
    renderNav();
    await start();
    await waitFor(() => expect(reloadTo).toHaveBeenCalledWith("/login"));
  });
});

describe("deleting a chat", () => {
  it("asks first, and does nothing if cancelled", async () => {
    renderNav();
    const dialog = await openDeleteDialog();
    expect(dialog.textContent).toContain("Seattle to Tokyo");
    expect(dialog.textContent).toContain("can't be undone");
    await userEvent.click(within(dialog).getByRole("button", { name: "Cancel" }));
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    expect(fetchMock).not.toHaveBeenCalled();
    expect(document.activeElement).toBe(
      screen.getByRole("button", { name: "Delete Seattle to Tokyo" }),
    );
  });

  it.each([
    ["deleted", 204],
    ["already gone", 404],
  ])("closes and updates the list once the chat is %s", async (_, status) => {
    reply(status);
    openChatId = "untitled";
    renderNav();
    await confirmDelete();
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    expect(fetchMock).toHaveBeenCalledExactlyOnceWith("/api/chats/tokyo", { method: "DELETE" });
    expect(router.refresh).toHaveBeenCalledOnce();
    expect(router.push).not.toHaveBeenCalled();
  });

  it("leaves the page of the chat that was deleted", async () => {
    reply(204);
    openChatId = "tokyo";
    renderNav();
    await confirmDelete();
    await waitFor(() => expect(router.push).toHaveBeenCalledWith("/"));
    expect(onNavigate).toHaveBeenCalledOnce();
  });

  it.each([
    ["the server fails", () => reply(500, {})],
    ["the network fails", () => fetchMock.mockRejectedValue(new TypeError("Failed to fetch"))],
  ])("keeps the chat and allows another try when %s", async (_, arrange) => {
    arrange();
    renderNav();
    await confirmDelete();
    const dialog = screen.getByRole("alertdialog");
    expect((await within(dialog).findByRole("alert")).textContent).toContain(
      "Couldn't delete this chat",
    );
    expect(router.refresh).not.toHaveBeenCalled();

    reply(204);
    await userEvent.click(within(dialog).getByRole("button", { name: "Delete chat" }));
    await waitFor(() => expect(router.refresh).toHaveBeenCalledOnce());
  });

  it("does not show an old failure for the next chat", async () => {
    reply(500, {});
    renderNav();
    await confirmDelete();
    await screen.findByRole("alert");
    await userEvent.click(screen.getByRole("button", { name: "Cancel" }));
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    await openDeleteDialog("Delete New chat");
    expect(screen.queryByRole("alert")).toBeNull();
  });
});
