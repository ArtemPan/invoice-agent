import { defineConfig, devices } from "@playwright/test";

const deployed = process.env.BASE_URL;

export default defineConfig({
  testDir: "./e2e",
  use: { baseURL: deployed ?? "http://localhost:3000", trace: "retain-on-failure" },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  webServer: deployed ? undefined : { command: "pnpm dev", url: "http://localhost:3000", reuseExistingServer: true },
});
