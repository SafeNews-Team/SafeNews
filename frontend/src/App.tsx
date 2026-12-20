import { useEffect, useState } from 'react'
import type { Session } from '@supabase/supabase-js'

import {
  supabase,
  isEmailConfirmation,
} from './api/supabase'

import LoginPage from './pages/LoginPage'
import ConfirmEmailPage from './pages/ConfirmEmailPage'

import Header from './components/Header'
import type { Page } from './components/Header'

import FeedPage from './pages/FeedPage'
import PreferencesPage from './pages/PreferencesPage'
import type { ConsentChoices } from './pages/PreferencesPage'
import ArticlePage from './pages/ArticlePage'

import { initialPreferences } from './types/preferences'
import type { Preferences } from './types/preferences'
import type { Article } from './types/article'

import './App.css'

function NewsApp() {

  const [activePage, setActivePage] =
    useState<Page>('feed')

  const [preferences, setPreferences] =
    useState<Preferences>(initialPreferences)

  const [previewConsents, setPreviewConsents] =
    useState<ConsentChoices>({
      auto_learning_enabled: false,
      reading_history_enabled: false,
    })

  const [selectedArticle, setSelectedArticle] =
    useState<Article | null>(null)

  const showFeed =
    activePage === 'feed' && selectedArticle === null

  function handleNavigate(page: Page) {

    setSelectedArticle(null)
    setActivePage(page)
    window.scrollTo(0, 0)
  }

  function handleSavePreferences(
    newPreferences: Preferences,
    newConsents: ConsentChoices
  ) {

    setPreferences({ ...newPreferences })
    setPreviewConsents({ ...newConsents })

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

        <div
          hidden={!showFeed}
          style={{
            display: showFeed ? undefined : 'none'
          }}
        >
          <FeedPage
            preferences={preferences}
            onOpenPreferences={() =>
              handleNavigate('preferences')
            }
            onOpenArticle={handleOpenArticle}
          />
        </div>

        {activePage === 'feed' && selectedArticle && (
          <ArticlePage
            key={selectedArticle.id}
            article={selectedArticle}
            learningEnabled={previewConsents.auto_learning_enabled}
            onBack={() =>
              handleNavigate('feed')
            }
          />
        )}

        {activePage === 'preferences' && (
          <PreferencesPage
            preferences={preferences}
            consents={previewConsents}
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

function AuthenticatedApp() {

  const [session, setSession] =
    useState<Session | null | undefined>(undefined)

  const [signingOut, setSigningOut] =
    useState(false)

  const [logoutError, setLogoutError] =
    useState('')

  useEffect(() => {

    const { data: { subscription } } =
      supabase.auth.onAuthStateChange(
        (_event, currentSession) => {
          setSession(currentSession)
        }
      )

    return () => subscription.unsubscribe()

  }, [])

  async function handleLogout() {

    if (signingOut) return

    setSigningOut(true)
    setLogoutError('')

    try {

      const { error } =
        await supabase.auth.signOut({
          scope: 'local',
        })

      if (error) {
        setLogoutError(
          'ההתנתקות נכשלה. אפשר לנסות שוב.'
        )
      }

    } catch {

      setLogoutError(
        'אירעה תקלה בעת ההתנתקות.'
      )

    } finally {

      setSigningOut(false)
    }
  }

  if (session === undefined) {

    return (
      <main
        className="auth-loading"
        role="status"
      >
        מתחברים ל־SafeNews...
      </main>
    )
  }

  if (!session) {

    return <LoginPage />
  }

  return (
    <>
      <div className="auth-account-bar">

        <span>
          {session.user.email}
        </span>

        <button
          type="button"
          disabled={signingOut}
          onClick={handleLogout}
        >
          {signingOut
            ? 'מתבצעת התנתקות...'
            : 'התנתקות'}
        </button>

        {logoutError && (
          <span role="alert">
            {logoutError}
          </span>
        )}

      </div>

      <NewsApp key={session.user.id} />

    </>
  )
}

function App() {

  if (isEmailConfirmation) {
    return <ConfirmEmailPage />
  }

  return <AuthenticatedApp />
}

export default App