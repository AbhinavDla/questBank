import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { VitePWA } from "vite-plugin-pwa";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [
    react(),
    tailwindcss(),
    VitePWA({
      registerType: "prompt", // we show "Update ready", never swap mid-form
      workbox: { importScripts: ["/push.js"] }, // what to do with a push message
      manifest: {
        name: "QuestBank",
        short_name: "QuestBank",
        start_url: "/today",
        display: "standalone",
        id: "/",
        background_color: "#f5f7f6",
        theme_color: "#0f6b4f",
        icons: [
          { src: "/icon-192.png", sizes: "192x192", type: "image/png" },
          { src: "/icon-512.png", sizes: "512x512", type: "image/png" },
          {
            src: "/icon-512-maskable.png",
            sizes: "512x512",
            type: "image/png",
            purpose: "maskable",
          },
        ],
      },
    }),
  ],
  test: {
    environment: "jsdom",
    css: { include: /themes\.css/ }, // or the contrast test would read an empty file
    setupFiles: "./src/test/setup.ts",
    include: ["src/**/*.test.{ts,tsx}"], // e2e/ belongs to Playwright
  },
});
