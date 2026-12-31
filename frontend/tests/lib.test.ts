import { afterEach, expect, test, vi } from "vitest";
import { api, ApiError } from "@/lib/api";
import { ago, engineName, plural, segments } from "@/lib/format";
import { groupBoxes, NODE_H, NODE_W, type MapNode } from "@/lib/graph";

afterEach(() => vi.unstubAllGlobals());

test("segments keep the full text and split overlapping evidence", () => {
  const text = "I need a premium shop";
  const out = segments(text, [{ id: "a", start: 0, end: 21 }, { id: "b", start: 9, end: 16 }]);
  expect(out.map((s) => s.text).join("")).toBe(text);
  expect(out).toEqual([{ text: "I need a ", ids: ["a"] }, { text: "premium", ids: ["a", "b"] }, { text: " shop", ids: ["a"] }]);
});
test("segments survive no evidence and out-of-range evidence", () => {
  expect(segments("abc", [])).toEqual([{ text: "abc", ids: [] }]);
  expect(segments("abc", [{ id: "x", start: 1, end: 99 }]).map((s) => s.text).join("")).toBe("abc");
});
test("engine names never call the rule engine live AI", () => {
  expect(engineName("rules")).toBe("Built-in rule engine");
  expect(engineName("openai:some-model")).toBe("Live AI: some-model");
});
test("plural and ago", () => {
  expect([plural(1, "risk"), plural(2, "risk"), plural(0, "risk")]).toEqual(["1 risk", "2 risks", "0 risks"]);
  const now = Date.parse("2026-01-01T12:00:00Z");
  expect(ago("2026-01-01T11:59:50Z", now)).toBe("just now");
  expect(ago("2026-01-01T09:00:00Z", now)).toBe("3 h ago");
});
test("a group area encloses all of its components", () => {
  const node = (id: string, x: number, y: number): MapNode => ({ id, label: id, group: "Orders", status: "suggested", x, y });
  const [box] = groupBoxes([node("a", 0, 0), node("b", 40, 300)]);
  expect(box.x).toBeLessThan(0);
  expect(box.x + box.width).toBeGreaterThan(40 + NODE_W);
  expect(box.y + box.height).toBeGreaterThan(300 + NODE_H);
});
test("api sends the CSRF header and surfaces the server's message", async () => {
  const fetch = vi.fn().mockResolvedValue(new Response(JSON.stringify({ error: { code: "stale", message: "Analyse again" } }), { status: 409 }));
  vi.stubGlobal("fetch", fetch);
  await expect(api("POST", "/x", { a: 1 })).rejects.toMatchObject({ status: 409, code: "stale", message: "Analyse again" });
  expect(fetch.mock.calls[0][1].headers["X-BriefReady"]).toBe("1");
});
test("api explains a lost connection and a non-JSON failure", async () => {
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("network")));
  await expect(api("GET", "/x")).rejects.toMatchObject({ code: "offline" });
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response("<html>", { status: 502 })));
  await expect(api("GET", "/x")).rejects.toBeInstanceOf(ApiError);
});
