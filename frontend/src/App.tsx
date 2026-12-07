import { useState } from 'react'
import Header from './components/Header'
import type { Page } from './components/Header'
import './App.css'
import PreferencesPage from './pages/PreferencesPage'
import { initialPreferences } from './types/preferences'
import type { Preferences } from './types/preferences'

function App() {
  const [activePage, setActivePage] = useState<Page>('feed')
  const [preferences, setPreferences] =
    useState<Preferences>(initialPreferences)
  function handleSavePreferences(newPreferences: Preferences) {
    setPreferences(newPreferences)
    setActivePage('feed')
  }
  return (
    <div className="app">

      <Header
        activePage={activePage}
        onNavigate={setActivePage}
      />

      <main className="main-content">

        {activePage === 'feed' && (
          <section className="page">

            <div className="page-heading">
              <span className="eyebrow">מרחב החדשות האישי שלך</span>
              <h1>החדשות שלך, בדרך שלך.</h1>
              <p>
                להישאר מעודכנת, בדרך שמתאימה לך.
              </p>
            </div>

            <div className="info-banner">
              <h3>את בוחרת איך לקרוא את החדשות</h3>
              <p>
                התאימי את חוויית הקריאה להעדפות ולרגישויות שלך.
              </p>

              <button
                className="primary-button"
                onClick={() => setActivePage('preferences')}
              >
                התאמה אישית
              </button>
            </div>

            <h2 className="section-title">העדכונים שלך</h2>

            <div className="content-card">
              <h3>פיד החדשות האישי</h3>
              <p>כאן יוצגו בהמשך הכתבות המותאמות עבורך.</p>
            </div>

          </section>
        )}

        {activePage === 'preferences' && (
          <PreferencesPage
            preferences={preferences}
            onSave={handleSavePreferences}
          />
        )}

      </main>

      <footer className="site-footer">
        <span lang="en" dir="ltr">
          SafeNews · Same reality. Different experience.
        </span>
      </footer>

    </div>
  )
}

export default App