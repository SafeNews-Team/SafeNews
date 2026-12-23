import './Newsroom.css'
import { getApiUrl } from '../api/config'
import { supabase } from '../api/supabase'
import { useState } from 'react'

import type { Article } from '../types/article'

import ArticleDetails from '../components/ArticleDetails'
import SupportLines from '../components/SupportLines'
import ArticleFeedback from '../components/ArticleFeedback'
import type { FeedbackPayload } from '../api/user'

interface ArticlePageProps {
    article: Article
    onBack: () => void
    learningEnabled: boolean
    onFeedback: (payload: FeedbackPayload) => Promise<string>
}

// The API describes every change as "<where> · <what was done>".
function describeChanges(changes: string[]): string {

    const hidden = changes.filter(change => change.endsWith('הסתרה')).length
    const rewritten = changes.length - hidden

    return [
        rewritten === 1 && 'קטע אחד נוסח מחדש',
        rewritten > 1 && `${rewritten} קטעים נוסחו מחדש`,
        hidden === 1 && 'משפט אחד הוסתר',
        hidden > 1 && `${hidden} משפטים הוסתרו`,
    ].filter(Boolean).join(', ')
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

            <header className="article-header">
                <ArticleDetails article={article} />
                <h1>{article.title}</h1>
            </header>

            <div className="article-adaptation">

                {article.changes.length > 0 ? (
                    <>
                        <button
                            type="button"
                            aria-expanded={showChanges}
                            onClick={() => setShowChanges(previous => !previous)}
                        >
                            <span>
                                <strong>הכתבה הותאמה לרמות הרגישות שלך</strong>
                                {describeChanges(article.changes)}
                            </span>
                            <span className="article-adaptation-toggle">
                                {showChanges ? 'סגירה' : 'מה השתנה?'}
                            </span>
                        </button>

                        {showChanges && (
                            <ul>
                                {article.changes.map((change, index) => (
                                    <li key={index}>{change}</li>
                                ))}
                            </ul>
                        )}
                    </>
                ) : (
                    <p><strong>לא נדרשו שינויים בכתבה לפי ההעדפות שלך</strong></p>
                )}

                <p>הטקסט נבדק אוטומטית מול המקור. ייתכנו טעויות.</p>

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

            {article.support && article.support.length > 0 && (
                <SupportLines support={article.support} />
            )}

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

            <div className="article-response">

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
