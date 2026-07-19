import { defineConfig } from 'vite'
import preact from '@preact/preset-vite'
import type { Plugin } from 'vite'

// The zero-network-requests privacy claim (see PRODUCT_PLAN.md §3.1, §8) is
// enforced with this CSP. It is injected only into the production build's
// index.html (see cspPlugin below) because the Vite dev server needs its own
// websocket connection for HMR, which a strict connect-src would break.
const CONTENT_SECURITY_POLICY = [
  "default-src 'self'",
  "script-src 'self'",
  "style-src 'self'",
  "img-src 'self' data: blob:",
  "worker-src 'self' blob:",
  "connect-src 'self'",
  "font-src 'self'",
  "object-src 'none'",
  "base-uri 'self'",
].join('; ')

/**
 * Injects the CSP <meta> tag into index.html at build time only. This keeps
 * `npm run dev` (which needs the Vite HMR websocket) working while the
 * shipped, static site enforces the strict policy that backs the privacy
 * claim. See README.md "Development notes" for the rationale.
 */
function cspPlugin(): Plugin {
  return {
    name: 'cara-canach-inject-csp',
    apply: 'build',
    transformIndexHtml(html) {
      return html.replace(
        '</head>',
        `    <meta http-equiv="Content-Security-Policy" content="${CONTENT_SECURITY_POLICY}" />\n  </head>`,
      )
    },
  }
}

// https://vite.dev/config/
//
// Note: Vitest's own config lives in vitest.config.ts, not here. Vitest
// bundles its own (currently older) copy of Vite internally, whose Plugin
// type isn't structurally compatible with this project's Vite 8 + the
// @preact/preset-vite plugin's Plugin type — combining them in one
// `defineConfig` (from `vitest/config`) fails to typecheck. Splitting the
// configs sidesteps that entirely, and vitest doesn't need these plugins
// anyway (esbuild reads the JSX settings straight from tsconfig.json).
export default defineConfig({
  // Relative base so the built site works when served from a sub-path
  // (GitHub Pages serves this project at /cara-canach/).
  base: './',
  plugins: [preact(), cspPlugin()],
})
