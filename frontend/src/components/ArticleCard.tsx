import type { Article } from '../types/article'
import { categoryLabels } from '../types/article'

interface ArticleCardProps {
    article: Article
    onOpen: (article: Article) => void
}

function ArticleCard({ article, onOpen }: ArticleCardProps) {
    return (
        <article className="content-card article-card">

            <div className="article-meta">
                <span className="article-category">
                    {categoryLabels[article.category]}
                </span>

                <time dateTime={article.published_at}>
                    {new Date(article.published_at).toLocaleDateString(
                        'he-IL',
                        { timeZone: 'Asia/Jerusalem' }
                    )}
                </time>
            </div>

            <h2>{article.title}</h2>

            <p>{article.summary}</p>

            <div className="article-footer">
                <span>{article.source}</span>

                <button
                    type="button"
                    className="read-button"
                    onClick={() => onOpen(article)}
                >
                    לקריאת הכתבה ←
                </button>
            </div>

        </article>
    )
}

export default ArticleCard