import { useState } from 'react'
import type { FormEvent } from 'react'
import type { SensitivityCategory } from '../types/preferences'
import './ArticleFeedback.css'

type FeedbackRating =
    | 'too_sensitive'
    | 'just_right'
    | 'too_filtered'

export interface FeedbackPayload {
    article_id: string
    category: SensitivityCategory | null
    rating: FeedbackRating
}

interface ArticleFeedbackProps {
    articleId: string
    learningEnabled: boolean
    onSubmit: (feedback: FeedbackPayload) => Promise<void>
}

const ratingOptions: {
    value: FeedbackRating
    label: string
}[] = [
        {
            value: 'too_sensitive',
            label: 'הכתבה עדיין הייתה רגישה מדי',
        },
        {
            value: 'just_right',
            label: 'רמת ההתאמה הייתה טובה',
        },
        {
            value: 'too_filtered',
            label: 'הכתבה סוננה יותר מדי',
        },
    ]

const categoryOptions: {
    value: SensitivityCategory
    label: string
}[] = [
        {
            value: 'war_security',
            label: 'מלחמה וביטחון',
        },
        {
            value: 'sexual_harm_violence',
            label: 'פגיעה מינית ואלימות',
        },
        {
            value: 'body_image',
            label: 'דימוי גוף',
        },
    ]

function ArticleFeedback({
    articleId,
    learningEnabled,
    onSubmit,
}: ArticleFeedbackProps) {
    const [selectedRating, setSelectedRating] =
        useState<FeedbackRating | null>(null)
    const [selectedCategory, setSelectedCategory] =
        useState<SensitivityCategory | null>(null)
    const [isSubmitting, setIsSubmitting] = useState(false)
    const [isSubmitted, setIsSubmitted] = useState(false)
    const [errorMessage, setErrorMessage] =
        useState<string | null>(null)
    const [isSkipped, setIsSkipped] = useState(false)

    const needsCategory =
        selectedRating === 'too_sensitive'
        || selectedRating === 'too_filtered'

    const canSubmit =
        selectedRating !== null
        && (!needsCategory || selectedCategory !== null)
        && !isSubmitting

    async function handleSubmit(event: FormEvent<HTMLFormElement>) {
        event.preventDefault()

        if (!canSubmit || selectedRating === null) {
            return
        }

        setIsSubmitting(true)
        setErrorMessage(null)

        try {
            await onSubmit({
                article_id: articleId,
                category: needsCategory ? selectedCategory : null,
                rating: selectedRating,
            })

            setIsSubmitted(true)
        } catch {
            setErrorMessage(
                'לא הצלחנו לשלוח את המשוב. ניתן לנסות שוב.'
            )
        } finally {
            setIsSubmitting(false)
        }
    }

    if (isSkipped) {
        return null
    }

    if (isSubmitted) {
        return (
            <section
                className="article-feedback article-feedback--success"
                aria-live="polite"
            >
                <p className="article-feedback-success-message">
                    תודה על המשוב!
                </p>
            </section>
        )
    }

    return (
        <section
            className="article-feedback"
            aria-labelledby="article-feedback-title"
        >
            <h3
                id="article-feedback-title"
                className="article-feedback-title"
            >
                חוויית הקריאה שלך חשובה לנו
            </h3>

            <form
                className="article-feedback-form"
                onSubmit={handleSubmit}
                noValidate
            >
                <fieldset
                    className="article-feedback-fieldset"
                    disabled={isSubmitting}
                >
                    <legend className="article-feedback-question">
                        האם הכתבה הייתה מותאמת לרגישות שלך?
                    </legend>

                    <div className="article-feedback-options">
                        {ratingOptions.map((option) => (
                            <label
                                key={option.value}
                                className="article-feedback-option"
                            >
                                <input
                                    type="radio"
                                    name={`article-feedback-rating-${articleId}`}
                                    value={option.value}
                                    checked={selectedRating === option.value}
                                    onChange={() => {
                                        setSelectedRating(option.value)
                                        setErrorMessage(null)
                                    }}
                                />
                                <span>{option.label}</span>
                            </label>
                        ))}
                    </div>
                </fieldset>

                {needsCategory && (
                    <fieldset
                        className="article-feedback-fieldset"
                        disabled={isSubmitting}
                    >
                        <legend className="article-feedback-question">
                            באיזה תחום?
                        </legend>

                        <div className="article-feedback-options">
                            {categoryOptions.map((option) => (
                                <label
                                    key={option.value}
                                    className="article-feedback-option"
                                >
                                    <input
                                        type="radio"
                                        name={`article-feedback-category-${articleId}`}
                                        value={option.value}
                                        checked={
                                            selectedCategory === option.value
                                        }
                                        onChange={() => {
                                            setSelectedCategory(option.value)
                                            setErrorMessage(null)
                                        }}
                                    />
                                    <span>{option.label}</span>
                                </label>
                            ))}
                        </div>
                    </fieldset>
                )}

                <p className="article-feedback-learning-note">
                    {learningEnabled
                        ? 'המשוב עשוי לסייע בהתאמת הרגישויות שלך לקריאות עתידיות.'
                        : 'הלמידה האוטומטית כבויה. המשוב שלך לא ישנה את ההעדפות באופן אוטומטי.'}
                </p>

                {errorMessage && (
                    <p className="article-feedback-error" role="alert">
                        {errorMessage}
                    </p>
                )}

                <div className="article-feedback-actions">
                    <button
                        type="submit"
                        className="article-feedback-submit"
                        disabled={!canSubmit}
                    >
                        {isSubmitting ? 'שולחים משוב...' : 'שליחת משוב'}
                    </button>

                    <button
                        type="button"
                        className="article-feedback-skip"
                        disabled={isSubmitting}
                        onClick={() => setIsSkipped(true)}
                    >
                        לא עכשיו
                    </button>
                </div>
            </form>
        </section>
    )
}

export default ArticleFeedback
