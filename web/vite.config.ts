import preact from "@preact/preset-vite";
import tailwindcss from "@tailwindcss/vite";
import { defineConfig } from "vite";

/** The deployed API. */
const PUBLIC_API = "https://api-next.sixty.narasim.me";

// In development the page calls /api, passed on to $API (default: the deployed one), because the API
// only answers pages on the real site.
export default defineConfig(({ command }) => ({
  plugins: [preact(), tailwindcss()],
  define: {
    "import.meta.env.VITE_API": JSON.stringify(command === "serve" ? "/api" : PUBLIC_API),
    "import.meta.env.VITE_PUBLIC_API": JSON.stringify(PUBLIC_API),
  },
  server: {
    port: 5173, strictPort: true,
    proxy: { "/api": { target: process.env.API ?? PUBLIC_API, changeOrigin: true, rewrite: (p) => p.replace(/^\/api/, "") } },
  },
  build: { target: "es2022" },
}));
