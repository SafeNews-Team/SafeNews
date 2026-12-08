import { useState } from 'react'

import Header from './components/Header'
import type { Page } from './components/Header'

import FeedPage from './pages/FeedPage'
import PreferencesPage from './pages/PreferencesPage'
import ArticlePage from './pages/ArticlePage'

import { initialPreferences } from './types/preferences'
import type { Preferences } from './types/preferences'
import type { Article } from './types/article'

import './App.css'

function App() {
  const [activePage, setActivePage] =
    useState<Page>('feed')

  const [preferences, setPreferences] =
    useState<Preferences>(initialPreferences)

  const [selectedArticle, setSelectedArticle] =
    useState<Article | null>(null)

  function handleNavigate(page: Page) {
    setSelectedArticle(null)
    setActivePage(page)
    window.scrollTo(0, 0)
  }

  function handleSavePreferences(
    newPreferences: Preferences
  ) {
    setPreferences(newPreferences)
    handleNavigate('feed')
  }

  function handleOpenArticle(article: Article) {
    setSelectedArticle(article)
    window.scrollTo(0, 0)
  }

  return (
    <div className="app">

      <Header
        activePage={activePage}
        onNavigate={handleNavigate}
      />

      <main className="main-content">

        {activePage === 'feed' && !selectedArticle && (
          <FeedPage
            preferences={preferences}
            onOpenPreferences={() =>
              handleNavigate('preferences')
            }
            onOpenArticle={handleOpenArticle}
          />
        )}

        {activePage === 'feed' && selectedArticle && (
          <ArticlePage
            key={selectedArticle.id}
            article={selectedArticle}
            onBack={() => handleNavigate('feed')}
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