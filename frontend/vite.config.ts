import tailwindcss from "@tailwindcss/vite"
import react from "@vitejs/plugin-react"
import { defineConfig } from "vite"

// The React app owns page URLs such as `/plans`. The API owns `/api`.
// Vite forwards only `/api` to FastAPI. Any other path is a page, so a
// refresh receives `index.html` and React Router renders the screen. A new
// page does not need a proxy rule.
export default defineConfig({
  plugins: [react(), tailwindcss()],
  optimizeDeps: {
    exclude: ["@huggingface/transformers"],
  },
  server: {
    proxy: {
      "/api": "http://127.0.0.1:8000",
    },
  },
})
