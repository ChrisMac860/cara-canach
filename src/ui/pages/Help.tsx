import { useEffect } from 'preact/hooks'
import { Layout } from '../Layout'

const TITLE = 'Help — Cara Cánach'

export function Help() {
  useEffect(() => {
    document.title = TITLE
  }, [])

  return (
    <Layout>
      <h1>Help</h1>
      <p class="lede">
        Cara Cánach is Irish for "taxmate", pronounced KAR-ah KAWN-akh. This section
        will grow into a full getting-started guide, FAQ, and troubleshooting page once
        the wizard is built — for now it's a placeholder, so the site's navigation and
        structure stay honest about what exists today.
      </p>
    </Layout>
  )
}
