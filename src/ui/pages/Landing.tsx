import { useEffect } from 'preact/hooks'
import { Layout } from '../Layout'

const TITLE = 'Cara Cánach — sort your statements for the accountant'

export function Landing() {
  useEffect(() => {
    document.title = TITLE
  }, [])

  return (
    <Layout>
      <h1>{TITLE}</h1>
      <p class="lede">
        Every byte of parsing, categorising, and exporting happens in your browser.
        Nothing you upload here ever leaves your machine — no server, no account, no
        upload. Close the tab and it's gone, unless you choose to save your progress
        file. This is the headline claim, and it must stay literally true: check for
        yourself — open devtools and watch the network tab.
      </p>
      <p>
        <a class="button button-green" href="#app">
          Start sorting
        </a>
      </p>
    </Layout>
  )
}
