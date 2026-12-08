import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { VitePWA } from "vite-plugin-pwa";

// The API runs on :8000; the dev server forwards /api so the browser sees one origin.
export default defineConfig({
  plugins: [
    react(),
    // НФТ-2 (Д-58): the client installs to the home screen and opens without a
    // connection. Offline covers READING material that was loaded before;
    // sending answers and updating progress still need the network, so only
    // GET content requests are cached and nothing else is.
    VitePWA({
      registerType: "autoUpdate",
      includeAssets: ["favicon.svg", "apple-touch-icon.png"],
      manifest: {
        name: "Понятно — русский язык для иностранных студентов",
        short_name: "Понятно",
        description:
          "Учебная платформа по русскому языку с объяснениями на родном языке студента.",
        lang: "ru",
        dir: "ltr",
        start_url: "/",
        scope: "/",
        display: "standalone",
        orientation: "portrait-primary",
        background_color: "#f6f2ea",
        theme_color: "#1f3a5f",
        icons: [
          { src: "icon-192.png", sizes: "192x192", type: "image/png" },
          { src: "icon-512.png", sizes: "512x512", type: "image/png" },
          {
            src: "icon-maskable-512.png",
            sizes: "512x512",
            type: "image/png",
            purpose: "maskable",
          },
        ],
      },
      workbox: {
        globPatterns: ["**/*.{js,css,html,svg,png,woff2}"],
        // A navigation while offline falls back to the app shell, but an API
        // address never does: a cached page in place of a failed request would
        // look like a successful answer.
        navigateFallback: "index.html",
        navigateFallbackDenylist: [/^\/api\//, /^\/media\//, /^\/(docs|redoc|openapi\.json|health|ready)/],
        runtimeCaching: [
          {
            // Lessons and the course map: show the stored copy at once, refresh
            // it in the background. Matches Д-49 — a student in the middle of a
            // lesson finishes the revision they started.
            urlPattern: ({ url, sameOrigin }) =>
              sameOrigin && /^\/api\/v[12]\/content\//.test(url.pathname),
            handler: "StaleWhileRevalidate",
            method: "GET",
            options: {
              cacheName: "ponyatno-content",
              expiration: { maxEntries: 120, maxAgeSeconds: 60 * 60 * 24 * 30 },
              cacheableResponse: { statuses: [200] },
              // The server answers in the language of the account that asks,
              // so one URL holds different lessons for different students. On
              // a shared computer the stored copy of one student must not be
              // shown to the next: the cache key carries the account id read
              // from the token. Self-contained: workbox copies its source.
              plugins: [
                {
                  cacheKeyWillBeUsed: async ({ request }) => {
                    let who = "guest";
                    try {
                      const auth = request.headers.get("Authorization") ?? "";
                      const part = auth.replace(/^Bearer\s+/i, "").split(".")[1];
                      if (part) {
                        const claims = JSON.parse(atob(part.replace(/-/g, "+").replace(/_/g, "/")));
                        if (claims.sub) who = String(claims.sub);
                      }
                    } catch { /* not a token we can read: keep it apart as a guest */ }
                    const key = new URL(request.url);
                    key.searchParams.set("_account", who);
                    return key.href;
                  },
                },
              ],
            },
          },
          {
            // Pictures carry the meaning in this course (Д-43…Д-46), so a lesson
            // read offline without them would be a different lesson. Status 0
            // is allowed because object storage answers cross-origin.
            urlPattern: ({ request }) => request.destination === "image",
            handler: "CacheFirst",
            method: "GET",
            options: {
              cacheName: "ponyatno-images",
              expiration: { maxEntries: 400, maxAgeSeconds: 60 * 60 * 24 * 60 },
              cacheableResponse: { statuses: [0, 200] },
            },
          },
        ],
      },
      // The service worker is built, not run in development: a stale worker
      // during `npm run dev` hides source changes and costs more time than it saves.
      devOptions: { enabled: false },
    }),
  ],
  // /media serves lesson pictures until object storage exists (server/content/media.py).
  server: { port: 5173, proxy: { "/api": "http://127.0.0.1:8000", "/media": "http://127.0.0.1:8000" } },
});
