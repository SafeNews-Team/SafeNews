import { useState } from 'react'
import type {
    Preferences,
    SensitivityCategory,
} from '../types/preferences'

interface PreferencesPageProps {
    preferences: Preferences
    onSave: (preferences: Preferences) => void
}

const categories: {
    key: SensitivityCategory
    label: string
}[] = [
        {
            key: 'war_security',
            label: 'מלחמה וביטחון',
        },
        {
            key: 'sexual_harm_violence',
            label: 'פגיעות מיניות ואלימות',
        },
        {
            key: 'body_image',
            label: 'דימוי גוף והשוואה חיצונית',
        },
    ]

function PreferencesPage({
    preferences,
    onSave,
}: PreferencesPageProps) {
    const [draft, setDraft] = useState<Preferences>({
        ...preferences,
    })

    function updateSensitivity(
        category: SensitivityCategory,
        level: number
    ) {
        setDraft(previous => ({
            ...previous,
            [category]: level
        }))
    }

    return (
        <section className="page">
            <div className="page-heading">
                <span className="eyebrow">
                    הבחירה בידיים שלך
                </span>

                <h1>ההעדפות האישיות שלי</h1>

                <p>
                    בחרי את רמת ההתאמה הרצויה לך בכל נושא.
                    תמיד תוכלי לשנות את הבחירה שלך.
                </p>
            </div>

            {categories.map((category) => (
                <div className="content-card" key={category.key}>
                    <div className="sensitivity-heading">
                        <label htmlFor={category.key}>
                            {category.label}
                        </label>

                        <output htmlFor={category.key}>
                            {draft[category.key]}/10
                        </output>
                    </div>

                    <input
                        id={category.key}
                        className="sensitivity-slider"
                        type="range"
                        min={0}
                        max={10}
                        step={1}
                        value={draft[category.key]}
                        onChange={(event) =>
                            updateSensitivity(
                                category.key,
                                event.currentTarget.valueAsNumber
                            )
                        }
                    />

                    <div className="slider-labels">
                        <span>ללא התאמה</span>
                        <span>התאמה מרבית</span>
                    </div>
                </div>
            ))}

            <button
                type="button"
                className="primary-button"
                onClick={() => onSave(draft)}
            >
                שמירת ההעדפות שלי
            </button>
        </section>
    )
}

export default PreferencesPage