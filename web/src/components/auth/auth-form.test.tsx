import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { reloadTo } from "@/lib/navigation";

import { AuthForm, type AuthMode } from "./auth-form";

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

function reply(status: number, body: unknown = {}, headers: HeadersInit = {}) {
  fetchMock.mockResolvedValue(Response.json(body, { status, headers }));
}

async function submit(mode: AuthMode, password = "correct horse battery") {
  render(<AuthForm mode={mode} />);
  await userEvent.type(screen.getByLabelText("Email"), "traveler@example.com");
  await userEvent.type(screen.getByLabelText("Password"), password);
  const name = mode === "login" ? "Log in" : "Create account";
  await userEvent.click(screen.getByRole("button", { name }));
}

describe("AuthForm", () => {
  it.each(["login", "register"] as const)("sends %s details and opens the app", async (mode) => {
    reply(200);
    await submit(mode);
    expect(fetchMock).toHaveBeenCalledOnce();
    const [url, options] = fetchMock.mock.calls[0];
    expect(url).toBe(`/api/auth/${mode}`);
    expect(options?.method).toBe("POST");
    expect(JSON.parse(String(options?.body))).toEqual({
      email: "traveler@example.com",
      password: "correct horse battery",
    });
    expect(reloadTo).toHaveBeenCalledWith("/");
  });

  it("shows the reason when login is refused, and allows another try", async () => {
    reply(401, { detail: "Wrong email or password" });
    await submit("login");
    expect((await screen.findByRole("alert")).textContent).toContain("Wrong email or password");
    expect(screen.getByRole("button", { name: "Log in" })).toHaveProperty("disabled", false);
    expect(reloadTo).not.toHaveBeenCalled();
  });

  it("says how long to wait after too many attempts", async () => {
    reply(429, { detail: "Too many failed logins." }, { "Retry-After": "610" });
    await submit("login");
    expect((await screen.findByRole("alert")).textContent).toContain("Try again in 11 minutes");
  });

  it("explains rejected fields", async () => {
    reply(422, { detail: [{ loc: ["body", "email"], msg: "value is not a valid email" }] });
    await submit("register");
    expect((await screen.findByRole("alert")).textContent).toContain("Check your email address");
  });

  it.each([
    ["the server fails", () => fetchMock.mockResolvedValue(new Response("oops", { status: 500 }))],
    ["the network fails", () => fetchMock.mockRejectedValue(new TypeError("Failed to fetch"))],
  ])("gives a plain message when %s", async (_, arrange) => {
    arrange();
    await submit("login");
    expect((await screen.findByRole("alert")).textContent).toContain("Wilbur isn't responding");
  });

  it("does not send a password that is too short to register", async () => {
    await submit("register", "short");
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("ignores repeat clicks while waiting", async () => {
    fetchMock.mockReturnValue(new Promise(() => {}));
    await submit("login");
    await userEvent.click(screen.getByRole("button"));
    expect(fetchMock).toHaveBeenCalledOnce();
  });

  it("never puts the password in the address bar if submitted before the page is ready", () => {
    const { container } = render(<AuthForm mode="login" />);
    expect(container.querySelector("form")?.method).toBe("post");
  });

  it.each([
    ["login", "current-password"],
    ["register", "new-password"],
  ] as const)("helps password managers on %s", (mode, autocomplete) => {
    render(<AuthForm mode={mode} />);
    expect(screen.getByLabelText("Password").getAttribute("autocomplete")).toBe(autocomplete);
  });
});
