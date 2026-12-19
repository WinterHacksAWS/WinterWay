// Builds the fog camera into dist/fog-camera/, apart from the trip planner, so that the headers it
// needs can be sent for that folder only. Runs after the planner's build, which empties dist/ and
// copies public/, the camera's models included.
import { defineConfig } from "vite";

export default defineConfig({
  root: "fog-camera",
  base: "/fog-camera/",
  publicDir: false,
  build: { outDir: "../dist/fog-camera", emptyOutDir: false },
  worker: { format: "es" },
});
