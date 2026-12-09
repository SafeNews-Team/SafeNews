import { useEffect, useState } from 'react'
import { getPersonalizedPreview } from '../api/safenews'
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
    article: Article | null
    error: string | null
}

const filters: { key: FeedFilter; label: string }[] = [
    { key: 'all', label: 'הכול' },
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

        getPersonalizedPreview(
            {
                war_security,
                sexual_harm_violence,
                body_image,
            },
            controller.signal
        )
            .then(data => {

                if (controller.signal.aborted) return

                const article: Article = {
                    id: data.article_id,
                    title: data.adapted_title,
                    summary: data.adapted_text,
                    category: 'security',
                    source: data.source_name,
                    published_at: '',
                    body: [data.adapted_text],

                    changes: data.changes.map(change => {

                        const target =
                            change.sentence_id === 'headline'
                                ? 'הכותרת'
                                : `משפט ${change.sentence_id.slice(1)}`

                        return change.action === 'rewrite'
                            ? `${target} נוסח מחדש`
                            : `${target} הוסתר בהתאם לרגישות שלך`
                    }),
                }

                setResult({
                    key,
                    article,
                    error: null,
                })
            })
            .catch(() => {

                if (controller.signal.aborted) return

                setResult({
                    key,
                    article: null,
                    error: 'לא הצלחנו לקבל את הכתבה מהשרת.',
                })
            })

        return () => controller.abort()

    }, [
        war_security,
        sexual_harm_violence,
        body_image,
        key,
    ])

    const article = currentResult?.article

    const visibleArticles =
        article && (
            activeCategory === 'all' ||
            article.category === activeCategory
        )
            ? [article]
            : []

    return (
        <section className="page">

            <div className="page-heading">
                <span className="eyebrow">
                    מרחב החדשות האישי שלך
                </span>

                <h1>העדכון היומי</h1>

                <p>
                    להישאר מעודכנת, בדרך שמתאימה לך.
                </p>
            </div>

            <div className="info-banner">

                <h3>
                    {hasPreferences
                        ? 'העדפות הקריאה שלך נשמרו למסך הנוכחי'
                        : 'את בוחרת איך לקרוא את החדשות'}
                </h3>

                <p>
                    תוכלי לשנות את רמות הרגישות בכל עת.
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
                    מתאימות עבורך את הכתבה...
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
                        נסי שוב
                    </button>

                </div>
            )}

            {!loading && !currentResult?.error && (
                <>
                    <p className="feed-caption">
                        {visibleArticles.length} כתבות ·
                        תוכן בדיוני להדגמה
                    </p>

                    <div className="feed-grid">

                        {visibleArticles.map(item => (
                            <article
                                key={item.id}
                                className="content-card"
                            >
                                <span className="article-category">
                                    ביטחון
                                </span>

                                <h2>{item.title}</h2>

                                <p>{item.summary}</p>

                                <p>{item.source}</p>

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
                            אין כרגע כתבות הדגמה בקטגוריה זו.
                        </p>
                    )}
                </>
            )}

        </section>
    )
}

export default FeedPage