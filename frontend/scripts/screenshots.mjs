// Regenerates docs/screenshots from the running app: node scripts/screenshots.mjs
import { chromium } from "@playwright/test";

const out = new URL("../../docs/screenshots/", import.meta.url).pathname;
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1360, height: 850 }, deviceScaleFactor: 2 });
const base = process.env.BASE_URL ?? "http://localhost:3000";
const shot = async (name, fullPage = false) => { await page.waitForLoadState("networkidle"); await page.mouse.move(0, 0); await page.waitForTimeout(600);
  // A full-page shot would freeze the sticky action bar halfway down the page.
  await page.screenshot({ path: `${out}${name}.png`, fullPage, style: fullPage ? ".sticky { position: static !important; }" : undefined });  };

await page.goto(base); await shot("01-landing");
await page.getByRole("button", { name: "Try the demo" }).click();
await page.getByRole("heading", { name: "Dashboard" }).waitFor(); await shot("02-dashboard");
await page.getByRole("link", { name: /new brief/ }).first().click();
await page.waitForURL(/projects\/[0-9a-f-]+$/); const fresh = page.url();
await page.goto(`${fresh}/requirements`); await shot("03-requirements");
await page.goto(`${fresh}/simulator`);
await page.getByRole("button", { name: "Start practice meeting" }).click();
for (const q of ["What does premium mean to you?", "How should customers pay?", "What is your budget?"]) {
  await page.getByLabel("Your question").fill(q); await page.getByRole("button", { name: "Send" }).click();
  await page.waitForLoadState("networkidle"); await page.waitForTimeout(300);
}
await shot("04-simulator");
await page.getByRole("button", { name: "End meeting and see report" }).click();
await page.getByRole("heading", { name: "Your meeting report" }).scrollIntoViewIfNeeded(); await shot("05-simulator-report", true);
await page.goto(`${base}/dashboard`);
await page.getByRole("link", { name: /after the client call/ }).first().click();
await page.waitForURL(/projects\/[0-9a-f-]+$/); const p = page.url(); await shot("06-overview");
await page.goto(`${p}/map`); await page.getByTestId("project-map").getByText("Payment Gateway").click(); await shot("07-project-map");
await page.goto(`${p}/changes`); await page.getByRole("link", { name: /To review/ }).click(); await page.getByTestId("project-map").getByText("WhatsApp Ordering").waitFor(); await shot("08-change-impact", true);
await page.goto(`${p}/risks`); await shot("09-risks");
await page.goto(`${p}/changes`); await page.getByRole("link", { name: /To review/ }).click(); await page.getByRole("button", { name: "Approve and apply" }).click(); await page.getByText(/^Applied /).waitFor();
await page.goto(`${p}/map`); await page.getByTestId("project-map").getByText("WhatsApp Ordering").click(); await shot("10-map-after-change");
await page.goto(`${p}/history`); await shot("11-history");
await page.goto(`${p}/export`); await shot("12-export");
await browser.close();
