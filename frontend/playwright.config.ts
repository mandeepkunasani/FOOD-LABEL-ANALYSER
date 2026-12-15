import { defineConfig } from "@playwright/test";

/**
 * End-to-end tests run the real backend against PostgreSQL with AI_PROVIDER=fake
 * (a deterministic stand-in for Gemini), so they are free, fast and repeatable.
 */
export default defineConfig({
  testDir: "e2e",
  timeout: 60_000,
  expect: { timeout: 10_000 },
  workers: 1,
  reporter: [["list"]],
  use: {
    baseURL: "http://localhost:5173",
    channel: process.env.PW_CHANNEL ?? undefined,
    screenshot: "only-on-failure",
  },
  webServer: process.env.E2E_NO_SERVER
    ? undefined
    : [
        {
          command: "cd ../backend && .venv/bin/alembic upgrade head && AI_PROVIDER=fake .venv/bin/uvicorn app.main:app --port 8000",
          url: "http://localhost:8000/api/health",
          reuseExistingServer: true,
          timeout: 60_000,
        },
        { command: "npm run build && npx vite preview --port 5173 --strictPort", url: "http://localhost:5173", reuseExistingServer: true, timeout: 120_000 },
      ],
});
