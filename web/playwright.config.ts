import { defineConfig } from "@playwright/test";

// Separate ports, so these tests can run next to the development servers.
const API_URL = "http://127.0.0.1:8011";
const WEB_URL = "http://localhost:3011";
const stop = { signal: "SIGTERM", timeout: 10_000 } as const;

export default defineConfig({
  testDir: "e2e",
  timeout: 20_000,
  forbidOnly: !!process.env.CI,
  use: { baseURL: WEB_URL, channel: "chrome", trace: "retain-on-failure" },
  webServer: [
    {
      command: "exec uv run python -m scripts.e2e_server",
      cwd: "../api",
      url: `${API_URL}/health/ready`,
      gracefulShutdown: stop,
    },
    {
      command: "npx next build && exec npx next start --port 3011",
      url: `${WEB_URL}/login`,
      env: { API_URL },
      timeout: 120_000,
      gracefulShutdown: stop,
    },
  ],
});
