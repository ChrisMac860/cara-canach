import { defineConfig } from 'vitest/config'

// Deliberately separate from vite.config.ts — see the note there. No Vite
// plugins are needed for tests, just esbuild's JSX transform pointed at
// Preact (spelled out explicitly rather than relied on tsconfig
// auto-detection, which isn't consistently picked up under Vitest).
export default defineConfig({
  esbuild: {
    jsx: 'automatic',
    jsxImportSource: 'preact',
  },
  test: {
    environment: 'jsdom',
    include: ['tests/unit/**/*.test.{ts,tsx}'],
  },
})
