import { act, cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { Message } from "@/lib/chats";
import { reloadTo } from "@/lib/navigation";

import { Conversation } from "./conversation";
import { NewChat } from "./new-chat";
import { ReplyProvider } from "./replies";

const router = { push: vi.fn(), refresh: vi.fn() };

vi.mock("next/navigation", () => ({ useRouter: () => router }));
vi.mock("@/lib/navigation", () => ({ reloadTo: vi.fn() }));

const fetchMock = vi.fn<typeof fetch>();

beforeEach(() => {
  vi.stubGlobal("fetch", fetchMock);
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.resetAllMocks();
});

function message(role: Message["role"], text: string, incomplete = false): Message {
  return { role, parts: [{ type: "text", text }], created_at: "2026-12-01T10:00:00Z", incomplete };
}

/** A reply the test writes one event at a time. */
function streamedReply() {
  let controller!: ReadableStreamDefaultController<Uint8Array>;
  const body = new ReadableStream<Uint8Array>({ start: (c) => void (controller = c) });
  return {
    response: new Response(body, { headers: { "Content-Type": "text/event-stream" } }),
    send: (event: string, data: unknown) =>
      act(async () => {
        const text = `event: ${event}\ndata: ${JSON.stringify(data)}\n\n`;
        controller.enqueue(new TextEncoder().encode(text));
      }),
    close: () => act(async () => controller.close()),
    drop: () => act(async () => controller.error(new TypeError("network error"))),
  };
}

const items = () => screen.getAllByRole("listitem").map((item) => item.textContent);
const say = (text: string) =>
  userEvent.type(screen.getByRole("textbox", { name: "Message" }), `${text}{Enter}`);

describe("an open chat", () => {
  const earlier = [message("user", "To Tokyo"), message("assistant", "From where?")];

  function renderChat(messages = earlier) {
    const ui = (list: Message[]) => (
      <ReplyProvider>
        <Conversation chatId="tokyo" messages={list} />
      </ReplyProvider>
    );
    const { rerender } = render(ui(messages));
    return { refreshed: (list: Message[]) => rerender(ui(list)) };
  }

  it("shows the message at once and the reply as it is written", async () => {
    const reply = streamedReply();
    fetchMock.mockResolvedValue(reply.response);
    const page = renderChat();
    await say("Seattle");
    const [url, options] = fetchMock.mock.calls[0];
    expect(url).toBe("/api/chats/tokyo/messages");
    expect(options?.method).toBe("POST");
    expect(JSON.parse(String(options?.body))).toEqual({ text: "Seattle" });
    expect(items().slice(0, 3)).toEqual(["You: To Tokyo", "Wilbur: From where?", "You: Seattle"]);
    expect(screen.getByText("Wilbur is writing…")).toBeTruthy();

    await reply.send("delta", { text: "Which " });
    expect(items().at(-1)).toContain("Which ");
    await reply.send("searching", { any: "future event" });
    await reply.send("delta", { text: "dates?" });
    expect(items().at(-1)).toContain("Which dates?");
    router.refresh.mockClear();
    const saved = message("assistant", "Which dates?");
    await reply.send("done", { message: saved });
    await waitFor(() => expect(screen.queryByText("Wilbur is writing…")).toBeNull());
    expect(router.refresh).toHaveBeenCalled();
    expect(items()).toHaveLength(4);

    // The saved chat takes over without repeating anything.
    page.refreshed([...earlier, message("user", "Seattle (saved)"), saved]);
    expect(items()).toEqual([
      "You: To Tokyo",
      "Wilbur: From where?",
      "You: Seattle (saved)",
      "Wilbur: Which dates?",
    ]);
  });

  it("keeps the text so far and explains when a reply fails", async () => {
    const reply = streamedReply();
    fetchMock.mockResolvedValue(reply.response);
    renderChat();
    await say("Seattle");
    await reply.send("delta", { text: "Which " });
    await reply.send("error", { detail: "Wilbur took too long to reply. Try again." });
    expect((await screen.findByRole("alert")).textContent).toContain("Wilbur took too long");
    expect(items().at(-1)).toContain("Which ");
    expect(items().at(-1)).toContain("This reply was cut short");
    expect(screen.queryByText("Wilbur is writing…")).toBeNull();
  });

  it.each(["close", "drop"] as const)(
    "treats a stream that ends early (%s) as a failed reply",
    async (end) => {
      const reply = streamedReply();
      fetchMock.mockResolvedValue(reply.response);
      renderChat();
      await say("Seattle");
      await reply.send("delta", { text: "Which " });
      await reply[end]();
      expect((await screen.findByRole("alert")).textContent).toContain("The reply was interrupted");
      expect(items().at(-1)).toContain("Which ");
    },
  );

  it("clears an old failure when the next message is sent", async () => {
    const failed = streamedReply();
    fetchMock.mockResolvedValueOnce(failed.response);
    renderChat();
    await say("Seattle");
    await failed.send("error", { detail: "Wilbur couldn't write a reply. Try again." });
    await screen.findByRole("alert");
    fetchMock.mockResolvedValueOnce(streamedReply().response);
    await say("Hello?");
    expect(screen.queryByRole("alert")).toBeNull();
    expect(items().slice(2, 4)).toEqual(["You: Seattle", "You: Hello?"]);
  });

  it.each([
    ["busy", () => Response.json({ detail: "Wilbur is still replying in this chat" }, { status: 409 }), "still replying"],
    ["failing", () => new Response("oops", { status: 500 }), "Wilbur isn't responding"],
    ["deleted", () => Response.json({ detail: "Chat not found" }, { status: 404 }), "Chat not found"],
  ])("gives the text back if the chat is %s", async (_, response, explanation) => {
    fetchMock.mockResolvedValue(response());
    renderChat();
    await say("Seattle");
    expect((await screen.findByRole("alert")).textContent).toContain(explanation);
    expect(items()).toEqual(["You: To Tokyo", "Wilbur: From where?"]);
    expect(screen.getByRole("textbox")).toHaveProperty("value", "Seattle");
  });

  it("goes to login if the session has ended", async () => {
    fetchMock.mockResolvedValue(new Response(null, { status: 401 }));
    renderChat();
    await say("Seattle");
    await waitFor(() => expect(reloadTo).toHaveBeenCalledWith("/login"));
  });
});

describe("a new chat", () => {
  const created = () => Response.json({ id: "new-id", title: null }, { status: 201 });
  const calls = () => fetchMock.mock.calls.map(([url, options]) => `${options?.method} ${url}`);

  function renderNew() {
    render(
      <ReplyProvider>
        <NewChat />
      </ReplyProvider>,
    );
  }

  it("creates nothing until the first message, then opens the chat", async () => {
    const reply = streamedReply();
    fetchMock.mockResolvedValueOnce(created()).mockResolvedValueOnce(reply.response);
    renderNew();
    await userEvent.type(screen.getByRole("textbox", { name: "Message" }), "To Tokyo");
    expect(fetchMock).not.toHaveBeenCalled();
    await userEvent.keyboard("{Enter}");
    await waitFor(() => expect(router.push).toHaveBeenCalledWith("/chats/new-id"));
    expect(calls()).toEqual(["POST /api/chats", "POST /api/chats/new-id/messages"]);
  });

  it("creates one chat however often Send is pressed", async () => {
    fetchMock.mockReturnValue(new Promise(() => {}));
    renderNew();
    await say("To Tokyo");
    await say("again");
    expect(fetchMock).toHaveBeenCalledOnce();
  });

  it("leaves no empty chat behind if the message can't be sent", async () => {
    fetchMock
      .mockResolvedValueOnce(created())
      .mockResolvedValueOnce(new Response("oops", { status: 500 }))
      .mockResolvedValueOnce(new Response(null, { status: 204 }));
    renderNew();
    await say("To Tokyo");
    expect((await screen.findByRole("alert")).textContent).toContain("Wilbur isn't responding");
    expect(calls().at(-1)).toBe("DELETE /api/chats/new-id");
    expect(router.push).not.toHaveBeenCalled();
    expect(screen.getByRole("textbox")).toHaveProperty("value", "To Tokyo");
  });

  it("gives the text back if the chat can't be created", async () => {
    fetchMock.mockRejectedValue(new TypeError("Failed to fetch"));
    renderNew();
    await say("To Tokyo");
    expect((await screen.findByRole("alert")).textContent).toContain("Wilbur isn't responding");
    expect(screen.getByRole("textbox")).toHaveProperty("value", "To Tokyo");
  });
});
