import './Newsroom.css'
import { getApiUrl } from '../api/config'
import { supabase } from '../api/supabase'
import { useState } from 'react'

import type { Article } from '../types/article'
import { categoryLabels } from '../types/article'

import ArticleFeedback from '../components/ArticleFeedback'
import type { FeedbackPayload } from '../api/user'

interface ArticlePageProps {
    article: Article
    onBack: () => void
    learningEnabled: boolean
    onFeedback: (payload: FeedbackPayload) => Promise<string>
}

function ArticlePage({
    article,
    onBack,
    learningEnabled,
    onFeedback,
}: ArticlePageProps) {

    const [showChanges, setShowChanges] =
        useState(false)

    const [message, setMessage] = useState('')
    const [original, setOriginal] = useState<Article | null>(null)
    const [busy, setBusy] = useState(false)
    const [failed, setFailed] = useState(false)
    async function compare() {
        if (original) { setOriginal(null); return }
        setBusy(true)
        setFailed(false)
        try {
            const { data: { session } } = await supabase.auth.getSession()
            if (!session) throw new Error()
            const res = await fetch(getApiUrl() + '/api/feed', {
                method: 'POST', cache: 'no-store',
                headers: { Authorization: 'Bearer ' + session.access_token, 'Content-Type': 'application/json' },
                body: JSON.stringify({ war_security: 0, sexual_harm_violence: 0, body_image: 0 }),
            })
            if (!res.ok) throw new Error()
            const data = await res.json()
            const base = data.items.find((a: Article) => a.id === article.id)
            if (!base || base.changes.length || data.levels?.war_security !== 0 ||
                data.levels?.sexual_harm_violence !== 0 || data.levels?.body_image !== 0) throw new Error()
            setOriginal(base)
        } catch {
            setFailed(true)
        } finally {
            setBusy(false)
        }
    }

    async function handleFeedback(feedback: FeedbackPayload) {
        setMessage(await onFeedback(feedback))
    }

    return (
        <section className="page article-page">

            <button
                type="button"
                className="back-button"
                onClick={onBack}
            >
                → חזרה לחדשות שלי
            </button>

            <div className="article-meta">

                <span className="article-category">
                    {categoryLabels[article.category]}
                </span>

                {article.published_at && (
                    <time dateTime={article.published_at}>
                        {new Date(
                            article.published_at
                        ).toLocaleDateString('he-IL', {
                            timeZone: 'Asia/Jerusalem',
                        })}
                    </time>
                )}

            </div>

            <div className="page-heading">

                <h1>{article.title}</h1>



            </div>

            <div className="adaptation-banner">

                <h3>
                    {article.changes.length > 0
                        ? 'הכתבה הותאמה להעדפות שלך'
                        : 'לא נדרשו שינויים בכתבה'}
                </h3>

                <p>
                    ההתאמה נבדקה אוטומטית מול הטקסט המקורי. ייתכנו טעויות.
                </p>

            </div>

            {article.changes.length > 0 && (
                <div className="sn-compare">
                    <button className="primary-button" type="button" onClick={compare}
                        disabled={busy} aria-expanded={Boolean(original)}>
                        {busy ? 'טוענים…' : original ? 'סגירת ההשוואה' : 'השוואה למקור · עשוי להכיל תוכן רגיש'}
                    </button>
                    {failed && <p role="alert">המקור אינו זמין כרגע. אפשר לנסות שוב.</p>}
                    {original && <div className="sn-pair">
                        {[original, article].map((version, index) => (
                            <section key={index}>
                                <strong>{index ? 'לפי ההעדפות שלך' : 'לפני התאמה'}</strong>
                                <h2>{version.title}</h2>
                                <p>{version.body[0]}</p>
                            </section>
                        ))}
                    </div>}
                </div>
            )}

            <div className="article-body">

                {article.body.map((paragraph, index) => (
                    <p key={index}>{paragraph}</p>
                ))}

            </div>

            <div className="content-card transparency-card">

                <button
                    type="button"
                    className="transparency-toggle"
                    aria-expanded={showChanges}
                    onClick={() =>
                        setShowChanges(previous => !previous)
                    }
                >
                    <span>מה השתנה בכתבה?</span>

                    <span aria-hidden="true">
                        {showChanges ? '−' : '+'}
                    </span>

                </button>

                {showChanges && (
                    <div className="transparency-details">

                        {article.changes.length > 0 ? (
                            <>
                                <p>
                                    בוצעו {article.changes.length} שינויים.
                                </p>

                                <ul className="changes-list">

                                    {article.changes.map(
                                        (change, index) => (
                                            <li key={index}>
                                                {change}
                                            </li>
                                        )
                                    )}

                                </ul>
                            </>
                        ) : (
                            <p>
                                בהתאם להעדפות שלך,
                                לא נדרשה התאמה של הכתבה.
                            </p>
                        )}

                    </div>
                )}

            </div>

            {article.reference && (
                <div className="newsroom-credit">
                    {article.credit && (
                        <p>
                            עיבוד של מבזק מאת
                            {' '}<a href={article.credit} target="_blank" rel="noreferrer">
                                כותבי ויקיפדיה העברית
                            </a>
                            {' '}· המקור והעיבוד ברישיון
                            {' '}<a href="https://creativecommons.org/licenses/by-sa/4.0/"
                                target="_blank" rel="noreferrer">CC BY-SA 4.0</a>
                        </p>
                    )}
                    <a href={article.reference} target="_blank" rel="noreferrer">
                        מקור חיצוני · <bdi>{new URL(article.reference).hostname.replace(/^www[.]/, '')}</bdi>
                    </a>
                    <span> · התוכן בקישור אינו מותאם להעדפות שלך</span>
                </div>
            )}

            <div style={{ marginTop: '28px' }}>

                {message ? (
                    <p className="article-feedback-learning-note" role="status">{message}</p>
                ) : (
                    <>
                        <p className="article-feedback-learning-note">
                            המשוב יישמר בחשבון שלך גם כשהלמידה כבויה. אפשר לדלג על השליחה.
                        </p>
                        <ArticleFeedback
                            articleId={article.id}
                            learningEnabled={learningEnabled}
                            onSubmit={handleFeedback}
                        />
                    </>
                )}
            </div>

        </section>
    )
}

export default ArticlePage
