import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

const backend = process.env.VITE_BACKEND_URL || "http://127.0.0.1:9000";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    host: true,
    proxy: {
      "/api": { target: backend, changeOrigin: true },
      "/player_api.php": { target: backend, changeOrigin: true },
      "/panel_api.php": { target: backend, changeOrigin: true },
      "/get.php": { target: backend, changeOrigin: true },
      "/xmltv.php": { target: backend, changeOrigin: true },
      "/live": { target: backend, changeOrigin: true },
      "/movie": { target: backend, changeOrigin: true },
      "/series": { target: backend, changeOrigin: true },
      "/docs": { target: backend, changeOrigin: true },
      "/redoc": { target: backend, changeOrigin: true },
      "/openapi.json": { target: backend, changeOrigin: true },
    },
  },
  build: {
    outDir: "dist",
    sourcemap: false,
  },
});
