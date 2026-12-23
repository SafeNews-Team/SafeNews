import { useEffect, useState } from 'react'
import './Newsroom.css'
import { getApiUrl } from '../api/config'
import { supabase } from '../api/supabase'
import ArticleDetails from '../components/ArticleDetails'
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
    // A topic without articles gets no button. The active one stays, so it can be left.
    const visibleFilters = filters.filter(filter =>
        filter.key === 'all' ||
        filter.key === activeCategory ||
        articles.some(item => item.category === filter.key)
    )

    const visibleArticles = articles.filter(item =>
        activeCategory === 'all' || item.category === activeCategory
    )

    const today = new Date().toLocaleDateString('he-IL', {
        timeZone: 'Asia/Jerusalem',
        weekday: 'long',
        day: 'numeric',
        month: 'long',
    })

    return (
        <section className="page newsroom">

            <div className="newsroom-top">

                <div>
                    <p className="newsroom-date">{today}</p>
                    <h1>העדכון היומי</h1>
                </div>

                <div className="newsroom-preferences">
                    <p>
                        <strong>
                            {hasPreferences
                                ? 'הכתבות מותאמות להעדפות שלך'
                                : 'ללא סינון אישי'}
                        </strong>
                    </p>

                    <p>
                        ביטחון {war_security}/10 · פגיעה מינית ואלימות {sexual_harm_violence}/10 · דימוי גוף {body_image}/10
                    </p>

                    <button type="button" onClick={onOpenPreferences}>
                        {hasPreferences ? 'שינוי ההעדפות' : 'בחירת העדפות'}
                    </button>
                </div>

            </div>

            <div className="category-filters" role="group" aria-label="סינון לפי נושא">

                {visibleFilters.map(filter => (
                    <button
                        key={filter.key}
                        type="button"
                        className={`filter-button ${activeCategory === filter.key ? 'active' : ''}`}
                        aria-pressed={activeCategory === filter.key}
                        onClick={() => setActiveCategory(filter.key)}
                    >
                        {filter.label}
                    </button>
                ))}

            </div>

            {loading && (
                <div className="news-grid" role="status">
                    <span className="visually-hidden">מתאימים עבורך את הכתבות...</span>
                    {[0, 1, 2].map(index => (
                        <div key={index} className="news-card news-skeleton" aria-hidden="true">
                            <span /><span /><span />
                        </div>
                    ))}
                </div>
            )}

            {currentResult?.error && (
                <div className="content-card" role="alert">

                    <p>{currentResult.error}</p>

                    <button
                        type="button"
                        className="primary-button"
                        onClick={() => setRetry(previous => previous + 1)}
                    >
                        ניסיון נוסף
                    </button>

                </div>
            )}

            {!loading && !currentResult?.error && (
                visibleArticles.length > 0 ? (
                    <div className="news-grid">

                        {visibleArticles.map(item => (
                            <article key={item.id} className="news-card">

                                <ArticleDetails article={item} />

                                <h2>
                                    <button type="button" onClick={() => onOpenArticle(item)}>
                                        {item.title}
                                    </button>
                                </h2>

                                {item.summary && <p>{item.summary}</p>}

                                <span className="news-more" aria-hidden="true">
                                    לכתבה המלאה ←
                                </span>

                            </article>
                        ))}

                    </div>
                ) : (
                    <div className="news-empty">
                        <h2>אין כרגע כתבות להצגה</h2>
                        <p>
                            {activeCategory === 'all'
                                ? 'עדיין אין עדכונים מאומתים שמתאימים להעדפות שלך. הפיד מתעדכן אוטומטית.'
                                : 'עדיין אין עדכונים מאומתים בנושא הזה. אפשר לבחור נושא אחר.'}
                        </p>
                    </div>
                )
            )}

            {links.length > 0 && (
                <details className="news-links">
                    <summary>כתבות באתרי חדשות אחרים, ללא התאמת רגישות</summary>
                    <p>הקישורים פותחים כתבות מקוריות מחוץ ל־SafeNews. ייתכן תוכן רגיש.</p>
                    <ul>
                        {links.map(link => (
                            <li key={link.url}>
                                <a href={link.url} target="_blank" rel="noreferrer">{link.name}</a>
                                {' '}
                                <time dateTime={link.date}>
                                    {new Date(link.date).toLocaleString('he-IL', {
                                        timeZone: 'Asia/Jerusalem',
                                        dateStyle: 'short',
                                        timeStyle: 'short',
                                    })}
                                </time>
                            </li>
                        ))}
                    </ul>
                </details>
            )}

        </section>
    )
}

export default FeedPage
