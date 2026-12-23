import { useEffect, useState } from 'react'
import './Newsroom.css'
import { getApiUrl } from '../api/config'
import { supabase } from '../api/supabase'
import { categoryLabels } from '../types/article'
import type { Article, ArticleCategory } from '../types/article'
import type { Preferences } from '../types/preferences'

type FeedFilter = 'all' | ArticleCategory

interface FeedPageProps {
    preferences: Preferences
    onOpenPreferences: () => void
    onOpenArticle: (article: Article) => void
}

interface FeedResult {
    key: string
    items: Article[]
    error: string | null
}

const filters: { key: FeedFilter; label: string }[] = [
    { key: 'all', label: 'הכול' },
    { key: 'online', label: 'בטיחות ברשת' },
    { key: 'general', label: 'אקטואליה' },
    { key: 'security', label: 'ביטחון' },
    { key: 'technology', label: 'טכנולוגיה' },
    { key: 'health', label: 'בריאות' },
]

function FeedPage({
    preferences,
    onOpenPreferences,
    onOpenArticle,
}: FeedPageProps) {

    const [activeCategory, setActiveCategory] =
        useState<FeedFilter>('all')

    const [result, setResult] =
        useState<FeedResult | null>(null)

    const [links, setLinks] = useState<{name:string, url:string, date:string}[]>([])
    const [retry, setRetry] = useState(0)

    const {
        war_security,
        sexual_harm_violence,
        body_image,
    } = preferences

    const key =
        `${war_security}:${sexual_harm_violence}:${body_image}:${retry}`

    const currentResult =
        result?.key === key ? result : null

    const loading = currentResult === null

    const hasPreferences =
        Object.values(preferences).some(level => level > 0)

    useEffect(() => {

        const controller = new AbortController()

        let timer: number | undefined
        const signal = controller.signal

        async function refresh() {
            try {
                const { data: { session }, error } = await supabase.auth.getSession()
                if (signal.aborted) return
                if (!session || error) throw new Error('Login required')
                void fetch(getApiUrl() + '/api/links', {signal, headers:{Authorization:'Bearer '+session.access_token}})
                    .then(r => r.ok ? r.json() : []).then(data => {
                        if (!signal.aborted && Array.isArray(data)) setLinks(data)
                    }).catch(() => {})
                const response = await fetch(getApiUrl() + '/api/feed', {
                    method: 'POST',
                    headers: {
                        Authorization: 'Bearer ' + session.access_token,
                        'Content-Type': 'application/json',
                    },
                    body: JSON.stringify({ war_security, sexual_harm_violence, body_image }),
                    cache: 'no-store',
                    signal,
                })
                if (!response.ok) throw new Error('Feed unavailable')
                const data = await response.json()
                if (!Array.isArray(data.items) || data.levels?.war_security !== war_security ||
                    data.levels?.body_image !== body_image ||
                    data.levels?.sexual_harm_violence !== sexual_harm_violence ||
                    (!(war_security || body_image || sexual_harm_violence) &&
                        data.items.some((item: Article) => item.changes.length > 0))) {
                    throw new Error('Unexpected feed levels')
                }
                if (!signal.aborted) setResult({ key, items: data.items, error: null })
            } catch {
                if (!signal.aborted) {
                    setResult({ key, items: [], error: 'טעינת החדשות נכשלה. ננסה שוב בעוד דקה.' })
                }
            } finally {
                if (!signal.aborted) timer = window.setTimeout(refresh, 60000)
            }
        }

        void refresh()
        return () => {
            controller.abort()
            window.clearTimeout(timer)
        }
    }, [war_security, sexual_harm_violence, body_image, key])

    const articles = currentResult?.items ?? []
    const visibleArticles = articles.filter(item =>
        activeCategory === 'all' || item.category === activeCategory
    )

    return (
        <section className="page">

            <div className="page-heading">
                <span className="eyebrow">
                    מרחב החדשות האישי שלך
                </span>

                <h1>העדכון היומי</h1>

                <p>
                    להישאר בעניינים, בדרך שלך.
                </p>
            </div>

            <div className="info-banner">

                <h3>
                    {hasPreferences
                        ? 'ההתאמה מבוססת על ההעדפות שלך'
                        : 'ללא סינון אישי'}
                </h3>

                <p>
                    ביטחון {war_security}/10 · פגיעה מינית ואלימות {sexual_harm_violence}/10 · דימוי גוף {body_image}/10
                </p>

                <button
                    className="primary-button"
                    onClick={onOpenPreferences}
                >
                    ההעדפות שלי
                </button>

            </div>

            <div className="category-filters">

                {filters.map(filter => (
                    <button
                        key={filter.key}
                        type="button"
                        className={`filter-button ${activeCategory === filter.key
                                ? 'active'
                                : ''
                            }`}
                        aria-pressed={
                            activeCategory === filter.key
                        }
                        onClick={() =>
                            setActiveCategory(filter.key)
                        }
                    >
                        {filter.label}
                    </button>
                ))}

            </div>

            {loading && (
                <p role="status">
                    מתאימים עבורך את הכתבות...
                </p>
            )}

            {currentResult?.error && (
                <div className="content-card" role="alert">

                    <p>{currentResult.error}</p>

                    <button
                        className="primary-button"
                        onClick={() =>
                            setRetry(previous => previous + 1)
                        }
                    >
                        ניסיון נוסף
                    </button>

                </div>
            )}

            {!loading && !currentResult?.error && (
                <>
                    <p className="feed-caption">
                        עדכונים זמינים · {visibleArticles.length}
                    </p>

                    <div className="feed-grid newsroom-grid">

                        {visibleArticles.map(item => (
                            <article
                                key={item.id}
                                className="content-card"
                            >
                                <span className="article-category">
                                    {categoryLabels[item.category]}
                                </span>

                                <h2>{item.title}</h2>

                                {item.summary && <p>{item.summary}</p>}

                                <button
                                    className="primary-button"
                                    onClick={() =>
                                        onOpenArticle(item)
                                    }
                                >
                                    לקריאת הכתבה
                                </button>

                            </article>
                        ))}

                    </div>

                    {visibleArticles.length === 0 && (
                        <p>
                            אין עדיין עדכונים מאומתים שמתאימים לבחירה שלך. הפיד מתעדכן אוטומטית.
                        </p>
                    )}
                </>
            )}

            {links.length > 0 && <details className="content-card">
                <summary>כתבות נוספות באתרי החדשות · ללא התאמת רגישות</summary>
                <p>הקישורים פותחים כתבות מקוריות מחוץ ל־SafeNews. ייתכן תוכן רגיש.</p>
                {links.map(l => <p key={l.url}><a href={l.url} target="_blank" rel="noreferrer">
                    {l.name} · {new Date(l.date).toLocaleString('he-IL', {timeZone:'Asia/Jerusalem',dateStyle:'short',timeStyle:'short'})}
                </a></p>)}
            </details>}
        </section>
    )
}

export default FeedPage
