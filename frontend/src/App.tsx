import { useState } from 'react'
import Header from './components/Header'
import type { Page } from './components/Header'
import './App.css'
import PreferencesPage from './pages/PreferencesPage'
import { initialPreferences } from './types/preferences'
import type { Preferences } from './types/preferences'
import FeedPage from './pages/FeedPage'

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
          <FeedPage
            preferences={preferences}
            onOpenPreferences={() => setActivePage('preferences')}
          />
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