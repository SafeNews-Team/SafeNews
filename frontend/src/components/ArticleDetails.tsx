import { categoryLabels } from '../types/article'
import type { Article } from '../types/article'

function ArticleDetails({ article }: { article: Article }) {

    const date = article.published_at || article.collected

    return (
        <div className="news-details">

            <span className={`news-category news-category--${article.category}`}>
                {categoryLabels[article.category]}
            </span>

            {date && (
                <time dateTime={date}>
                    {new Date(date).toLocaleDateString('he-IL', {
                        timeZone: 'Asia/Jerusalem',
                        day: 'numeric',
                        month: 'long',
                    })}
                </time>
            )}

            {article.changes.length > 0 && (
                <span className="news-adapted">הותאם עבורך</span>
            )}

        </div>
    )
}

export default ArticleDetails
