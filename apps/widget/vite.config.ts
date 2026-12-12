import { defineConfig } from "vite";
import cssInjectedByJs from "vite-plugin-css-injected-by-js";

export default defineConfig({
  plugins: [cssInjectedByJs()],
  server: {
    port: 5175,
  },
  build: {
    lib: {
      entry: "src/index.ts",
      name: "AdiresiWidget",
      fileName: () => "adiresi-widget.js",
      formats: ["iife"],
    },
    target: "es2018",
    minify: "esbuild",
  },
});
