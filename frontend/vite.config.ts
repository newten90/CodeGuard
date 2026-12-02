import { defineConfig } from "vite"
import tailwindcss from "@tailwindcss/vite"

const proxy = { "/api": process.env.API_ORIGIN || "http://api:8000" }

export default defineConfig({
  define: { __VERCEL__: JSON.stringify(process.env.VERCEL === "1") },
  plugins: [tailwindcss()],
  server: { proxy, strictPort: true },
  preview: { proxy, strictPort: true },
})
