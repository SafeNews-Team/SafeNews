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

    const [message, setMessage] =
        useState('')


    async function handleFeedback(
        feedback: FeedbackPayload
    ): Promise<void> {

        const result = await onFeedback(feedback)

        setMessage(result)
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

                <p>{article.source}</p>

            </div>


            <div className="adaptation-banner">

                <h3>
                    {article.changes.length > 0
                        ? 'הכתבה הותאמה להעדפות שלך'
                        : 'לא נדרשו שינויים בכתבה'}
                </h3>

                <p>
                    תוכן בדיוני להדגמה.
                    הבדיקות המבניות עברו,
                    האימות הסמנטי טרם בוצע.
                </p>

            </div>


            <div className="article-body">

                {article.body.map((paragraph, index) => (

                    <p key={index}>
                        {paragraph}
                    </p>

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

                    <span>
                        מה השתנה בכתבה?
                    </span>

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


            <div style={{ marginTop: '28px' }}>

                {message ? (

                    <section
                        className="article-feedback article-feedback--success"
                        role="status"
                    >

                        <p className="article-feedback-success-message">
                            {message}
                        </p>

                    </section>

                ) : (

                    <>

                        <p className="article-feedback-learning-note">
                            המשוב יישמר בחשבון שלך גם כשהלמידה כבויה.
                            אפשר לדלג על השליחה.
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