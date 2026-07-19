import type { ComponentChildren } from 'preact'
import { Footer } from './Footer'

export function Layout({ children }: { children: ComponentChildren }) {
  return (
    <div class="page">
      <header class="site-header">
        <a class="site-title" href="#">
          Cara Cánach
        </a>
        <nav aria-label="Primary">
          <a href="#app">App</a>
          <a href="#help">Help</a>
        </nav>
      </header>
      <main>{children}</main>
      <Footer />
    </div>
  )
}
