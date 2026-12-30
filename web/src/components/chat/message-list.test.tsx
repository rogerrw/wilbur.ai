import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import type { Message, MessagePart } from "@/lib/chats";

import { MessageList } from "./message-list";

afterEach(cleanup);

function message(role: Message["role"], ...parts: MessagePart[]): Message {
  return { role, parts, created_at: "2026-12-01T10:00:00Z" };
}

const text = (value: string): MessagePart => ({ type: "text", text: value });

describe("MessageList", () => {
  it("shows messages in order and says who wrote each one", () => {
    render(
      <MessageList
        messages={[
          message("user", text("Seattle to Tokyo")),
          message("assistant", text("Which dates?")),
        ]}
      />,
    );
    expect(screen.getAllByRole("listitem").map((item) => item.textContent)).toEqual([
      "You: Seattle to Tokyo",
      "Wilbur: Which dates?",
    ]);
  });

  it("shows every text part of a message", () => {
    render(<MessageList messages={[message("assistant", text("One."), text("Two."))]} />);
    expect(screen.getByText("One.")).toBeTruthy();
    expect(screen.getByText("Two.")).toBeTruthy();
  });

  it("shows markup as plain text", () => {
    const markup = "<img src=x onerror=alert(1)> <b>bold</b>";
    const { container } = render(<MessageList messages={[message("assistant", text(markup))]} />);
    expect(screen.getByText(markup)).toBeTruthy();
    expect(container.querySelector("img, b")).toBeNull();
  });

  it("skips parts it doesn't know and keeps the rest", () => {
    render(
      <MessageList
        messages={[message("assistant", { type: "flight_table", id: "x" }, text("Two options."))]}
      />,
    );
    expect(screen.getByRole("listitem").textContent).toBe("Wilbur: Two options.");
  });

  it("leaves out a message with nothing it can show", () => {
    render(
      <MessageList
        messages={[message("assistant", { type: "flight_table" }), message("user", text("Hi"))]}
      />,
    );
    expect(screen.getAllByRole("listitem")).toHaveLength(1);
  });

  it("marks a reply that was cut short", () => {
    const cut = { ...message("assistant", text("You could fly")), incomplete: true };
    render(<MessageList messages={[cut, message("assistant", text("Done."))]} />);
    const [first, second] = screen.getAllByRole("listitem");
    expect(first.textContent).toContain("This reply was cut short");
    expect(second.textContent).not.toContain("cut short");
  });

  it("says when there are no messages", () => {
    render(<MessageList messages={[]} />);
    expect(screen.getByText("No messages yet")).toBeTruthy();
    expect(screen.queryByRole("list")).toBeNull();
  });
});
