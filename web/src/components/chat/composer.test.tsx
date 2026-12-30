import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { Composer } from "./composer";

const onSend = vi.fn<(text: string) => Promise<string | null>>();

afterEach(() => {
  cleanup();
  vi.resetAllMocks();
});

const box = () => screen.getByRole<HTMLTextAreaElement>("textbox", { name: "Message" });
const sendButton = () => screen.getByRole<HTMLButtonElement>("button", { name: "Send" });

describe("Composer", () => {
  it.each([
    ["Enter", () => userEvent.keyboard("{Enter}")],
    ["the Send button", () => userEvent.click(sendButton())],
  ])("sends trimmed text with %s and clears the box", async (_, act) => {
    onSend.mockResolvedValue(null);
    render(<Composer onSend={onSend} />);
    await userEvent.type(box(), "  To Tokyo ");
    await act();
    expect(onSend).toHaveBeenCalledExactlyOnceWith("To Tokyo");
    expect(box().value).toBe("");
  });

  it("starts a new line with Shift+Enter", async () => {
    render(<Composer onSend={onSend} />);
    await userEvent.type(box(), "One{Shift>}{Enter}{/Shift}Two");
    expect(box().value).toBe("One\nTwo");
    expect(onSend).not.toHaveBeenCalled();
  });

  it("does not send while Enter is choosing a character", async () => {
    render(<Composer onSend={onSend} />);
    await userEvent.type(box(), "とうきょう");
    fireEvent.keyDown(box(), { key: "Enter", isComposing: true });
    expect(onSend).not.toHaveBeenCalled();
  });

  it("does not send blank text", async () => {
    render(<Composer onSend={onSend} />);
    await userEvent.type(box(), "   {Enter}");
    expect(onSend).not.toHaveBeenCalled();
    expect(sendButton().disabled).toBe(true);
  });

  it("allows drafting but not sending during a reply", async () => {
    render(<Composer onSend={onSend} busy />);
    await userEvent.type(box(), "Next question{Enter}");
    expect(box().value).toBe("Next question");
    expect(sendButton().disabled).toBe(true);
    expect(onSend).not.toHaveBeenCalled();
  });

  it("gives the text back when it wasn't sent", async () => {
    onSend.mockResolvedValue("Wilbur isn't responding.");
    render(<Composer onSend={onSend} />);
    await userEvent.type(box(), "To Tokyo{Enter}");
    expect((await screen.findByRole("alert")).textContent).toContain("Wilbur isn't responding.");
    expect(box().value).toBe("To Tokyo");
  });
});
