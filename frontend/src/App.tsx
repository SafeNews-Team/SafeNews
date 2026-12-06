import { useState } from 'react'
import Header from './components/Header'
import type { Page } from './components/Header'
import './App.css'

function App() {
  const [activePage, setActivePage] = useState<Page>('feed')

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
          <section className="page">

            <div className="page-heading">
              <span className="eyebrow">הבחירה בידיים שלך</span>
              <h1>ההעדפות האישיות שלי</h1>
              <p>
                בחרי כיצד תרצי שהתוכן יוצג עבורך.
              </p>
            </div>

            <div className="content-card">
              <h3>התאמת חוויית הקריאה</h3>
              <p>
                כאן נפתח את הקטגוריות ואת הגדרות הרגישות האישיות.
              </p>
            </div>

            <button
              className="primary-button"
              onClick={() => setActivePage('feed')}
            >
              חזרה לחדשות שלי
            </button>

          </section>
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