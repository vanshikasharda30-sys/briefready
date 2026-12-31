import { readFileSync } from "node:fs";
import { expect, test, type Page } from "@playwright/test";

const BRIEF = "I need a premium e-commerce website for my clothing brand. It should look modern and be ready as soon as possible.";
const PAY = "Customers pay through an online payment gateway.";
const WHATSAPP = "Customers place orders through WhatsApp.";
const nav = (page: Page, name: string) => page.getByRole("navigation", { name: "Project" }).getByRole("link", { name }).click();
const card = (page: Page, title: string) => page.getByRole("listitem").filter({ has: page.getByRole("heading", { name: title, exact: true }) });

test("full workflow with a new account, from message to PDF", async ({ page }) => {
  const problems: string[] = [];
  page.on("pageerror", (e) => problems.push(e.message));
  page.on("console", (m) => m.type() === "error" && !/40[19]|422/.test(m.text()) && problems.push(m.text()));

  // 1-4: open, sign up, create a project from the client's message
  await page.goto("/");
  await page.getByRole("navigation").getByRole("link", { name: "Create account" }).click();
  await page.getByLabel("Your name").fill("Judge");
  await page.getByLabel("Email").fill(`judge-${Date.now()}-${Math.random()}@example.com`);
  await page.getByLabel("Password").fill("a long enough password");
  await page.getByRole("button", { name: "Create account" }).click();
  await page.getByLabel("Project name").fill("Asha's store");
  await page.getByLabel("Client name (optional)").fill("Asha");
  await page.getByLabel("Original client message").fill(BRIEF);
  await page.getByRole("button", { name: "Analyse message" }).click();

  // 5-7: categorised with evidence; approve the only confirmed item
  await expect(page.getByRole("button", { name: "Confirmed 1" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Unclear 3" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Missing 7" })).toBeVisible();
  await expect(card(page, "Payment method").getByRole("button", { name: "Approve" })).toHaveCount(0);
  await card(page, "E-commerce website for a clothing brand").getByRole("button", { name: "Approve" }).click();
  await expect(card(page, "E-commerce website for a clothing brand").getByText("Approved", { exact: true })).toBeVisible();

  // 8: practise with the simulator
  await nav(page, "Client simulator");
  await page.getByRole("button", { name: "Start practice meeting" }).click();
  await page.getByLabel("Your question").fill("How should customers pay?");
  await page.getByRole("button", { name: "Send" }).click();
  const conversation = page.getByRole("region", { name: "Practice conversation" });
  await expect(conversation.getByText("I haven't decided how people should pay.")).toBeVisible();
  expect(await conversation.getByText("SIMULATED").count()).toBeGreaterThan(2);
  await page.getByRole("button", { name: "End meeting and see report" }).click();
  await expect(page.getByRole("heading", { name: "You asked about (1)" })).toBeVisible();
  await expect(page.getByText("Hi Asha,")).toBeVisible();

  // 9-10: a pasted simulator reply is refused, the real answer is recorded and approved
  await nav(page, "Requirements");
  await card(page, "Payment method").getByRole("button", { name: "Record client answer" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("Client’s answer").fill("I haven't decided how people should pay. What do most small shops do?");
  await expect(dialog.getByRole("button", { name: "Save answer" })).toBeDisabled();
  await dialog.getByRole("checkbox").check();
  await dialog.getByRole("button", { name: "Save answer" }).click();
  await expect(dialog.getByRole("alert")).toContainText("simulator");
  await dialog.getByLabel("Client’s answer").fill(PAY);
  await dialog.getByRole("button", { name: "Save answer" }).click();
  const payment = card(page, "Payment method: Payment Gateway");
  await payment.getByRole("button", { name: "Approve" }).click();
  await expect(payment.getByText("Approved", { exact: true })).toBeVisible();

  // 11-12: generate and explore the map
  await nav(page, "Project map");
  await page.getByRole("button", { name: "Generate project map" }).click();
  const map = page.getByTestId("project-map");
  await map.getByText("Payment Gateway").click();
  await expect(page.getByRole("region", { name: "Payment Gateway details" }).getByText(PAY)).toBeVisible();

  // 13-15: change the approved requirement, review the impact, apply
  await page.getByRole("link", { name: "See what changing this affects" }).click();
  await page.getByLabel("New decision", { exact: true }).fill(WHATSAPP);
  await page.getByRole("radio", { name: /The client decided this/ }).check();
  await page.getByRole("checkbox").check();
  await page.getByRole("button", { name: "Analyse impact" }).click();
  await expect(page.getByRole("heading", { name: "Directly affected 3. One step away in the map." })).toBeVisible();
  for (const name of ["Payment Gateway", "Payment Confirmation", "Shopping Cart", "Checkout", "Inventory", "Order Tracking", "WhatsApp Ordering", "Refunds"])
    await expect(page.getByRole("checkbox", { name: `Accept the effect on ${name}` })).toBeChecked();
  await page.getByRole("button", { name: "Approve and apply" }).click();
  await expect(page.getByText(/^Applied /)).toBeVisible();

  // 16: the map has updated and nothing was removed
  await page.getByRole("link", { name: "Open the updated map" }).click();
  await map.getByText("WhatsApp Ordering").click();
  await expect(page.getByRole("region", { name: "WhatsApp Ordering details" }).getByText("Confirmed")).toBeVisible();
  await expect(map.getByRole("group", { name: "Payment Gateway, Obsolete" })).toBeVisible();

  // 17: history
  await nav(page, "History");
  await expect(page.getByRole("listitem").filter({ hasText: "Change: Payment method: WhatsApp Ordering" }).first()).toBeVisible();
  await expect(page.getByRole("heading", { name: "Components", exact: true })).toBeVisible();

  // 18: PDF
  await nav(page, "Export");
  const [file] = await Promise.all([page.waitForEvent("download"), page.getByRole("button", { name: "Download PDF" }).click()]);
  expect(file.suggestedFilename()).toBe("asha-s-store-specification.pdf");
  expect(readFileSync(await file.path()).subarray(0, 5).toString()).toBe("%PDF-");

  // Persistence and sign-out
  await page.reload();
  await expect(page.getByRole("heading", { name: "Export specification" })).toBeVisible();
  const url = page.url();
  await page.getByRole("button", { name: "Sign out" }).click();
  await page.waitForURL("/");
  await page.goto(url);
  await page.waitForURL("/login");
  expect(problems).toEqual([]);
});

test("demo opens without an account, labelled, with a change ready to review", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Try the demo" }).click();
  await expect(page.getByRole("heading", { name: "Dashboard" })).toBeVisible();
  await expect(page.getByText("Sample data")).toHaveCount(2);
  await page.getByRole("link", { name: /after the client call/ }).first().click();
  await nav(page, "Change impact");
  await page.getByRole("link", { name: /To review/ }).click();
  await expect(page.getByTestId("project-map").getByText("New", { exact: true })).toHaveCount(4);
  await page.getByRole("checkbox", { name: "Accept the effect on Refunds" }).uncheck();
  await expect(page.getByText("10 of 11 effects accepted")).toBeVisible();
});

test("a what-if cannot be applied until the client confirms it", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Try the demo" }).click();
  await page.getByRole("link", { name: /after the client call/ }).first().click();
  await nav(page, "Change impact");
  await page.getByLabel("New decision", { exact: true }).fill("Customers pay by cash on delivery.");
  await page.getByRole("button", { name: "Analyse impact" }).click();
  await expect(page.getByRole("button", { name: "Approve and apply" })).toBeDisabled();
  await page.getByRole("button", { name: "Record client decision" }).click();
  await page.getByRole("textbox", { name: "Client’s decision" }).fill("Customers pay by cash on delivery.");
  await page.getByRole("dialog").getByRole("checkbox").check();
  await page.getByRole("button", { name: "Save decision" }).click();
  await expect(page.getByRole("button", { name: "Approve and apply" })).toBeEnabled();
});

test("risks, scope changes, map editing and project deletion", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Try the demo" }).click();
  await page.getByRole("link", { name: /after the client call/ }).first().click();
  await nav(page, "Client answers");
  await page.getByLabel("Client message").fill("Please also add a loyalty program with reward points.");
  await page.getByRole("button", { name: "Check message" }).click();
  await expect(page.getByText("1 request outside the approved scope")).toBeVisible();
  await nav(page, "Risks");
  const risk = card(page, "New request outside the approved scope: Loyalty Programme");
  await risk.getByRole("button", { name: "Resolve" }).click();
  await page.getByLabel("How was it resolved?").fill("Moved to phase two");
  await page.getByRole("button", { name: "Resolve risk" }).click();
  await page.getByRole("button", { name: /Resolved or dismissed/ }).click();
  await expect(risk.getByText("Moved to phase two")).toBeVisible();

  await nav(page, "Project map");
  await page.getByRole("button", { name: "Add component" }).click();
  await page.getByLabel("Name").fill("Gift Wrapping");
  await page.getByRole("dialog").getByRole("button", { name: "Add component" }).click();
  await page.getByRole("button", { name: /^Gift Wrapping/ }).click();
  await page.getByLabel("Component it depends on").selectOption({ label: "Checkout" });
  await page.getByRole("button", { name: "Add", exact: true }).click();
  await expect(page.getByRole("button", { name: "Remove dependency on Checkout" })).toBeVisible();

  await page.getByRole("link", { name: "Settings" }).click();
  await page.getByRole("button", { name: "Delete Clothing store: new brief" }).click();
  await page.getByRole("button", { name: "Delete project" }).click();
  await expect(page.getByRole("button", { name: "Delete Clothing store: new brief" })).toHaveCount(0);
});

test("no page scrolls sideways on a phone", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 760 });
  await page.goto("/");
  const fits = async () => expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth), page.url()).toBeLessThanOrEqual(0);
  await fits();
  await page.getByRole("button", { name: "Try the demo" }).click();
  await page.getByRole("link", { name: /after the client call/ }).first().click();
  await page.waitForURL(/projects\/[0-9a-f-]+$/);
  const base = page.url();
  for (const path of ["", "/requirements", "/simulator", "/answers", "/map", "/changes", "/risks", "/history", "/export"]) {
    await page.goto(base + path);
    await expect(page.locator("main h1")).toBeVisible();
    await page.waitForLoadState("networkidle");
    await fits();
  }
  await page.getByRole("button", { name: "Open menu" }).click();
  await page.getByRole("navigation", { name: "Main" }).getByRole("link", { name: "Dashboard" }).click();
  await expect(page.getByRole("heading", { name: "Dashboard" })).toBeVisible();
});
