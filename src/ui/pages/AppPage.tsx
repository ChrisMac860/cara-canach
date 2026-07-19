import { useEffect } from 'preact/hooks'
import { Layout } from '../Layout'

const TITLE = 'The app — Cara Cánach'

export function AppPage() {
  useEffect(() => {
    document.title = TITLE
  }, [])

  return (
    <Layout>
      <h1>The upload-and-review wizard</h1>
      <p class="lede">
        Coming in this build: this milestone (M0) ships only the app shell, the design
        system, and the CI/CD pipeline. Uploading statement PDFs, reconciling balances,
        seeding categories from last year's spreadsheet, the one-question-at-a-time
        review queue, and the accountant-ready export all arrive in the milestones that
        follow (M1 through M5).
      </p>
    </Layout>
  )
}
