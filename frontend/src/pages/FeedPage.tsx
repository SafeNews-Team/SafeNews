import { useState } from 'react'
import ArticleCard from '../components/ArticleCard'
import { articles } from '../mocks/articles'
import type { Article, ArticleCategory } from '../types/article'
import type { Preferences } from '../types/preferences'

type FeedFilter = 'all' | ArticleCategory

interface FeedPageProps {
    preferences: Preferences
    onOpenPreferences: () => void
    onOpenArticle: (article: Article) => void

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

    const hasPreferences =
        Object.values(preferences).some(level => level > 0)

    const visibleArticles =
        activeCategory === 'all'
            ? articles
            : articles.filter(
                article => article.category === activeCategory
            )

    return (
        <section className="page">

            <div className="page-heading">
                <span className="eyebrow">
                    מרחב החדשות האישי שלך
                </span>
                <h1>העדכונים שלך</h1>
                <p>להישאר מעודכנת, בדרך שמתאימה לך.</p>
            </div>

            <div className="info-banner">
                <h3>
                    {hasPreferences
                        ? 'העדפות הקריאה שלך נשמרו'
                        : 'את בוחרת איך לקרוא את החדשות'}
                </h3>

                <p>תוכלי לשנות את רמות הרגישות בכל עת.</p>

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
                        className={`filter-button ${activeCategory === filter.key ? 'active' : ''
                            }`}
                        aria-pressed={activeCategory === filter.key}
                        onClick={() => setActiveCategory(filter.key)}
                    >
                        {filter.label}
                    </button>
                ))}
            </div>

            <p className="feed-caption">
                {visibleArticles.length} כתבות · נתוני הדגמה
            </p>

            <div className="feed-grid">
                {visibleArticles.map(article => (

                    <ArticleCard
                        key={article.id}
                        article={article}
                        onOpen={onOpenArticle}
                    />

                ))}
            </div>

        </section>
    )
}

export default FeedPage