import { useEffect, useState } from 'react'

import type { Session } from '@supabase/supabase-js'

import {
  supabase,
  isEmailConfirmation,
} from './api/supabase'

import {
  getPreferences,
  savePreferences,
  saveConsents,
  submitFeedback,
  recordOpen,
} from './api/user'

import type {
  FeedbackPayload,
  PreferencesSnapshot,
} from './api/user'

import LoginPage from './pages/LoginPage'
import ConfirmEmailPage from './pages/ConfirmEmailPage'

import Header from './components/Header'
import type { Page } from './components/Header'

import FeedPage from './pages/FeedPage'
import PreferencesPage from './pages/PreferencesPage'
import AboutPage from './pages/AboutPage'
import ArticlePage from './pages/ArticlePage'

import type { ConsentChoices } from './pages/PreferencesPage'
import type { Preferences } from './types/preferences'
import type { Article } from './types/article'

import './App.css'


function NewsApp() {

  const [activePage, setActivePage] =
    useState<Page>('feed')

  const [account, setAccount] =
    useState<PreferencesSnapshot | null>(null)

  const [selectedArticle, setSelectedArticle] =
    useState<Article | null>(null)

  const [failed, setFailed] =
    useState(false)

  const [historyError, setHistoryError] =
    useState(false)


  // Load saved preferences after authentication

  useEffect(() => {

    const controller = new AbortController()

    getPreferences(controller.signal)

      .then(data => {

        if (!controller.signal.aborted) {
          setAccount(data)
        }

      })

      .catch(() => {

        if (!controller.signal.aborted) {
          setFailed(true)
        }

      })

    return () => controller.abort()

  }, [])


  if (failed) {

    return (

      <main className="page" role="alert">

        <h2>
          לא הצלחנו לוודא את ההעדפות שלך
        </h2>

        <p>
          יש לטעון מחדש את ההעדפות
          לפני המשך הקריאה.
        </p>

        <button
          type="button"
          className="primary-button"
          onClick={() => window.location.reload()}
        >
          טעינה מחדש
        </button>

      </main>

    )
  }


  if (!account) {

    return (

      <main
        className="auth-loading"
        role="status"
      >
        טעינת ההעדפות האישיות שלך...
      </main>

    )
  }


  const snapshot = account

  const preferences = snapshot.preferences

  const consents: ConsentChoices = {

    auto_learning_enabled:
      snapshot.auto_learning_enabled,

    reading_history_enabled:
      snapshot.reading_history_enabled,

  }


  const showFeed =
    activePage === 'feed' &&
    selectedArticle === null


  function handleNavigate(page: Page) {

    setSelectedArticle(null)

    setActivePage(page)

    window.scrollTo(0, 0)
  }


  async function handleSavePreferences(
    next: Preferences,
    choices: ConsentChoices
  ) {

    let latest = snapshot

    try {

      // Save privacy settings when changed

      if (
        choices.auto_learning_enabled !==
        snapshot.auto_learning_enabled ||

        choices.reading_history_enabled !==
        snapshot.reading_history_enabled
      ) {

        latest = await saveConsents(
          choices.auto_learning_enabled,
          choices.reading_history_enabled,
          latest.preferences_version
        )
      }


      // Save sensitivity preferences when changed

      if (
        next.war_security !==
        preferences.war_security ||

        next.sexual_harm_violence !==
        preferences.sexual_harm_violence ||

        next.body_image !==
        preferences.body_image
      ) {

        latest = await savePreferences(
          next,
          latest.preferences_version
        )
      }


      setAccount(latest)

      handleNavigate('feed')

    } catch (error) {

      setFailed(true)

      throw error
    }
  }


  async function handleFeedback(
    payload: FeedbackPayload
  ): Promise<string> {

    const response =
      await submitFeedback(payload)

    setAccount(previous =>

      previous &&
        previous.preferences_version >
        response.preferences_version

        ? previous
        : response

    )

    if (response.duplicate) {

      return 'כבר התקבל משוב לכתבה הזו. לא בוצע שינוי נוסף.'
    }

    if (response.preferences_changed) {

      return 'תודה על המשוב! רמת הרגישות שלך עודכנה בהתאם.'
    }

    return 'תודה על המשוב! המשוב נשמר ורמות הרגישות נשארו כפי שהיו.'
  }


  function handleOpenArticle(
    article: Article
  ) {

    setHistoryError(false)

    if (consents.reading_history_enabled) {

      recordOpen(article.id)

        .then(saved => {
          setHistoryError(!saved)
        })

        .catch(() => {
          setHistoryError(true)
        })
    }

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


        {selectedArticle && historyError && (

          <p role="status">
            לא ניתן לאשר את שמירת הכתבה בהיסטוריה.
          </p>

        )}


        {activePage === 'feed' && selectedArticle && (

          <ArticlePage
            key={selectedArticle.id}
            article={selectedArticle}
            learningEnabled={
              consents.auto_learning_enabled
            }
            onFeedback={handleFeedback}
            onBack={() =>
              handleNavigate('feed')
            }
          />

        )}


        {activePage === 'about' && (

          <AboutPage
            onOpenFeed={() => handleNavigate('feed')}
            onOpenPreferences={() => handleNavigate('preferences')}
          />

        )}


        {activePage === 'preferences' && (

          <PreferencesPage
            preferences={preferences}
            consents={consents}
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

    const {
      data: { subscription },
    } = supabase.auth.onAuthStateChange(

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