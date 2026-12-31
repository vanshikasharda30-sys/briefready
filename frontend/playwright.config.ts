import { defineConfig, devices } from "@playwright/test";

// Needs PostgreSQL with migrations applied (see README). Starts the API and the built site if they are not running.
export default defineConfig({
  testDir: "./e2e",
  timeout: 60_000,
  fullyParallel: true,
  retries: 0,
  use: { baseURL: "http://localhost:3000", screenshot: "only-on-failure", trace: "retain-on-failure" },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"], viewport: { width: 1360, height: 900 } } }],
  webServer: [
    { command: "cd ../backend && uv run uvicorn app.main:app --port 8000", url: "http://localhost:8000/api/health", reuseExistingServer: true },
    { command: "npm run start", url: "http://localhost:3000", reuseExistingServer: true },
  ],
});
