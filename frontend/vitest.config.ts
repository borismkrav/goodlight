import { defineConfig } from "vitest/config"

// The tests cover pure TypeScript rules such as the schedule's ripple and
// conflict checks. They need no browser and no React, so they run in Node and
// leave out the Tailwind and React plugins `vite.config.ts` loads for the app.
export default defineConfig({
  test: {
    include: ["src/**/*.test.ts"],
    environment: "node",
  },
})
