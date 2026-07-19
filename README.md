# Cara Cánach

*(pronounced **KAR-ah KAWN-akh** — Irish for "taxmate")*

**[MIT licensed](./LICENSE)**

A free, open-source, fully-static web app that turns a year of bank-statement
PDFs into an accountant-ready, Business-vs-Personal categorised Excel
workbook — with a review flow so simple your dad can use it.

## Privacy by architecture

This is the whole point of the project, so it's stated plainly: **every byte
of parsing, categorising, and exporting happens in your browser.** Nothing
you upload here is ever sent anywhere. No server, no account, no upload.
Close the tab and it's gone, unless you choose to save your progress file.

Don't take our word for it — check yourself:

- Open your browser's devtools, go to the Network tab, and use the app. You
  will not see a single request leave your machine.
- The production build ships a strict `Content-Security-Policy` (see
  "Development notes" below for exactly what it says and where it's
  injected) that makes it technically impossible for the shipped site to
  call out to anywhere but itself.
- The CI pipeline runs an automated Playwright test
  (`tests/e2e/privacy.spec.ts`) that fails the build if any network request,
  during page load or navigation, resolves to anything other than the page's
  own origin.

## Supported banks

- **Santander UK**
- **Danske Bank (NI)** — parsing arrives in milestone M1; this M0 skeleton
  ships the app shell only.

More banks can be added — see the adapter interface described in
`PRODUCT_PLAN.md` §3.3. Unsupported banks get a clear message, never a
silent half-parse.

## Status

This repository currently holds **M0 — the skeleton**: the Vite + Preact +
TypeScript app shell, the design system, routing, the CSP, and the CI/CD
pipeline. The actual statement-sorting wizard (upload, reconcile, review,
export) is not built yet — see `PRODUCT_PLAN.md` for the full milestone plan
(M1 through M7).

## Dev quickstart

Requires Node 22+ and npm 10+.

```bash
npm install       # install dependencies
npm run dev       # start the Vite dev server
npm run test      # run the Vitest unit tests
npm run test:e2e  # build + run the Playwright E2E tests (see note below)
npm run build     # production build → dist/
```

`npm run test:e2e` needs a production build to test against — Playwright's
`webServer` config runs `vite preview` for you, but that serves whatever is
already in `dist/`, so run `npm run build` first if you've changed anything.

### Development notes

**CSP injection.** The production build's `index.html` gets a strict
`Content-Security-Policy` meta tag:

```
default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data: blob:; worker-src 'self' blob:; connect-src 'self'; font-src 'self'; object-src 'none'; base-uri 'self'
```

This is injected only at build time, by a small Vite plugin in
`vite.config.ts` (`cspPlugin`, using `transformIndexHtml` with
`apply: 'build'`). It's deliberately **not** present in `npm run dev` — the
Vite dev server needs its own websocket connection for hot-module-reload,
which a strict `connect-src 'self'` would block. Run `npm run build` and
inspect `dist/index.html` if you want to see the injected tag directly.

**Two Vite-family configs, on purpose.** `vite.config.ts` (used for `dev`,
`build`, `preview`) and `vitest.config.ts` (used for `npm run test`) are
separate files. Vitest bundles its own internal copy of Vite, and combining
plugins (like `@preact/preset-vite`) into one shared `defineConfig` from
`vitest/config` fails to typecheck against this project's Vite 8 — the two
copies' `Plugin` types aren't structurally compatible. Splitting the configs
sidesteps the conflict entirely; Vitest doesn't need the Preact plugin
anyway; it's told how to transform JSX directly via `esbuild.jsx` /
`esbuild.jsxImportSource` in `vitest.config.ts`.

## Deploy notes

Hosted on **GitHub Pages**, deployed by `.github/workflows/deploy.yml` on
every push to `main` (`vite build` → upload-pages-artifact →
deploy-pages).

For the workflow to work, the repository's **Settings → Pages → Source**
must be set to **"GitHub Actions"** (not "Deploy from a branch").

`vite.config.ts` sets `base: './'` so the built assets resolve correctly
whether the site is served from the repo root or from a GitHub Pages
sub-path (`https://<owner>.github.io/cara-canach/`).

## Support this project

Cara Cánach is free. If it saved you an afternoon of statement-wrangling,
you're welcome to [buy Christopher a coffee](https://buymeacoffee.com/christopheosp).
That's a plain link, not a widget — see "Contributing" below for why.

## Contributing

> **Fixtures are synthetic and committed — never add real bank statements to
> this repo.** Test fixtures live under `fixtures/` and are generated,
> fake-name-and-amount PDFs in the banks' layouts. Real family/client
> statements must never be committed, attached to issues, or pasted into PRs.

No external scripts, widgets, badges, or fonts. This project's entire value
proposition is "nothing phones home" — so the GitHub link, the coffee link,
and any badges in this README or in the app are plain `<a>` tags, never
embedded widgets, tracking pixels, or remote images. That rule is
non-negotiable; it's enforced in code by the CSP and the CI privacy test
described above, so a PR that adds a third-party script tag will fail CI.

## Disclaimer

A sorting tool, not tax advice.
