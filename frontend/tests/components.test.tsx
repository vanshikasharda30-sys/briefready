import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test, vi } from "vitest";
import { BriefDemo } from "@/components/brief-demo";
import { EvidenceText } from "@/components/evidence-text";
import { EngineTag, Loaded, Simulated } from "@/components/ui";
import { ApiError } from "@/lib/api";
import type { Requirement } from "@/lib/types";

afterEach(cleanup);
const req = (id: string, start: number, end: number, extra: Partial<Requirement> = {}) => ({
  id, title: id, approval_status: "pending", sources: [{ id: `s${id}`, document_id: "m", start, end, quote: "" }], ...extra,
}) as Requirement;

test("evidence is highlighted, selectable, and hidden for rejected items", async () => {
  const pick = vi.fn();
  render(<EvidenceText body="A premium shop" documentId="m" active={null} onPick={pick} requirements={[req("one", 2, 9), req("two", 10, 14, { approval_status: "rejected" })]} />);
  expect(screen.getAllByRole("button")).toHaveLength(1);
  await userEvent.click(screen.getByRole("button", { name: "premium" }));
  expect(pick).toHaveBeenCalledWith("one");
});
test("the landing example explains each highlight", async () => {
  render(<BriefDemo />);
  expect(screen.getByText("Premium design")).toBeTruthy();
  await userEvent.click(screen.getByRole("button", { name: "as soon as possible" }));
  expect(screen.getByText("Launch timeline")).toBeTruthy();
});
test("loading, error and content states", async () => {
  const retry = vi.fn();
  const { rerender } = render(<Loaded data={undefined}>{() => null}</Loaded>);
  expect(screen.getByRole("status")).toBeTruthy();
  rerender(<Loaded data={undefined} error={new ApiError(500, "x", "Broken")} retry={retry}>{() => null}</Loaded>);
  await userEvent.click(screen.getByRole("button", { name: "Try again" }));
  expect(retry).toHaveBeenCalled();
  rerender(<Loaded data={[1]}>{(d: number[]) => <p>{d.length} item</p>}</Loaded>);
  expect(screen.getByText("1 item")).toBeTruthy();
});
test("labels tell simulated and rule-based output apart from live AI", () => {
  render(<><Simulated /><EngineTag engine="rules" /></>);
  expect(screen.getByText("SIMULATED")).toBeTruthy();
  expect(screen.queryByText(/Live AI/)).toBeNull();
});
