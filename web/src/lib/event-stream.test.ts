import { expect, it } from "vitest";

import { readEvents } from "./event-stream";

async function read(...chunks: (string | Uint8Array)[]) {
  const encoder = new TextEncoder();
  const body = new ReadableStream<Uint8Array>({
    start(controller) {
      for (const chunk of chunks) {
        controller.enqueue(typeof chunk === "string" ? encoder.encode(chunk) : chunk);
      }
      controller.close();
    },
  });
  const events = [];
  for await (const event of readEvents(body)) events.push(event);
  return events;
}

it("reads several events from one chunk", async () => {
  expect(await read("event: delta\ndata: 1\n\nevent: done\ndata: 2\n\n")).toEqual([
    { event: "delta", data: "1" },
    { event: "done", data: "2" },
  ]);
});

it("joins an event split across chunks, even inside a character", async () => {
  const bytes = new TextEncoder().encode("event: delta\ndata: café ✈\n\n");
  const pieces = Array.from(bytes, (byte) => new Uint8Array([byte]));
  expect(await read(...pieces)).toEqual([{ event: "delta", data: "café ✈" }]);
});

it("accepts Windows line endings", async () => {
  expect(await read("event: delta\r", "\ndata: 1\r\n\r", "\n")).toEqual([
    { event: "delta", data: "1" },
  ]);
});

it("skips keep-alive comments", async () => {
  expect(await read(": ping\n\n", "event: delta\ndata: 1\n\n", ": ping\n\n")).toEqual([
    { event: "delta", data: "1" },
  ]);
});

it("drops an event that was cut off", async () => {
  expect(await read("event: delta\ndata: 1\n\nevent: done\ndata: 2")).toEqual([
    { event: "delta", data: "1" },
  ]);
});
