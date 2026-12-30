import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, it } from "vitest";

import { Composer } from "./composer";

afterEach(cleanup);

it("is disabled and says that sending doesn't work yet", () => {
  render(<Composer />);
  expect(screen.getByLabelText("Message")).toHaveProperty("disabled", true);
  expect(screen.getByRole("button", { name: "Send" })).toHaveProperty("disabled", true);
  expect(screen.getByText("You can't send messages yet. That part is still being built.")).toBeTruthy();
});
