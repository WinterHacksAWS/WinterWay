import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  // The local API: python -m scripts.local_api
  server: { port: 5173, strictPort: true, proxy: { "/v1": process.env.WINTERWAY_API ?? "http://127.0.0.1:8000" } },
  // The other tests in test/ run with node --test.
  test: { environment: "jsdom", include: ["test/**/*.test.tsx"] },
});
