import { defineConfig } from "vitest/config";

// The web server must send these for detection to run at full speed. The worker file needs them too.
const headers = { "Cross-Origin-Opener-Policy": "same-origin", "Cross-Origin-Embedder-Policy": "require-corp" };

export default defineConfig({
  server: { port: 5190, strictPort: true, headers },
  preview: { headers },
  worker: { format: "es" },
  test: { include: ["test/**/*.test.ts"] },
});
