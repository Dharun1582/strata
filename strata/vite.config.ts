import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { resolve } from "node:path";
import { defineConfig, type Connect, type Plugin } from "vite";

// Published pages live at /@username/page-name and are served by view.html — a
// separate, framework-free bundle so visitors download as little as possible.
// Vite's own /@vite, /@fs, /@id and /@react-refresh URLs are left alone (those
// usernames are reserved in the API).
const PUBLIC_PAGE = /^\/@(?!(?:vite|fs|id|react-refresh)\/)[a-z0-9_]{3,30}\/[a-z0-9-]+\/?(?:\?.*)?$/i;

const rewrite: Connect.NextHandleFunction = (req, _res, next) => {
  if (req.url && PUBLIC_PAGE.test(req.url)) req.url = "/view.html";
  next();
};

function publicPages(): Plugin {
  return {
    name: "strata-public-pages",
    configureServer: (server) => void server.middlewares.use(rewrite),
    configurePreviewServer: (server) => void server.middlewares.use(rewrite),
  };
}

// In development the API is reached through this proxy, so the browser sees one
// origin (localhost:5173) and cookies just work.
const proxy = {
  "/api": {
    target: process.env.STRATA_API_URL ?? "http://localhost:8000",
    changeOrigin: false,
    xfwd: true,
  },
};

export default defineConfig({
  plugins: [publicPages(), react(), tailwindcss()],
  build: {
    rollupOptions: {
      input: {
        app: resolve(__dirname, "index.html"),
        view: resolve(__dirname, "view.html"),
      },
    },
  },
  server: { port: 5173, strictPort: true, proxy },
  preview: { port: 4173, proxy },
});
