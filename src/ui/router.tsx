import { useEffect, useState } from 'preact/hooks'
import type { JSX } from 'preact'
import { Landing } from './pages/Landing'
import { AppPage } from './pages/AppPage'
import { Help } from './pages/Help'

/** The three M0 routes. More will join AppPage's territory in later milestones. */
export type Route = 'landing' | 'app' | 'help'

/**
 * Pure function mapping a `location.hash` string to a Route. Kept separate
 * from the hook so it's trivially unit-testable without touching the DOM.
 */
export function routeFromHash(hash: string): Route {
  const clean = hash.replace(/^#\/?/, '')
  if (clean === 'app') return 'app'
  if (clean === 'help') return 'help'
  return 'landing'
}

function readCurrentRoute(): Route {
  if (typeof window === 'undefined') return 'landing'
  return routeFromHash(window.location.hash)
}

/** Tiny hash-based router — no router library, per the M0 scope. */
export function useHashRoute(): Route {
  const [route, setRoute] = useState<Route>(readCurrentRoute)

  useEffect(() => {
    const onHashChange = () => setRoute(readCurrentRoute())
    window.addEventListener('hashchange', onHashChange)
    return () => window.removeEventListener('hashchange', onHashChange)
  }, [])

  return route
}

const PAGES: Record<Route, () => JSX.Element> = {
  landing: Landing,
  app: AppPage,
  help: Help,
}

export function RouterOutlet() {
  const route = useHashRoute()
  const Page = PAGES[route]
  return <Page />
}
