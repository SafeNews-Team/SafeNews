import { useState } from 'react'

import type {
    Preferences,
    SensitivityCategory,
} from '../types/preferences'

import './PreferencesPage.css'


export interface ConsentChoices {
    auto_learning_enabled: boolean
    reading_history_enabled: boolean
}


interface PreferencesPageProps {
    preferences: Preferences
    consents: ConsentChoices

    onSave: (
        preferences: Preferences,
        consents: ConsentChoices
    ) => void | Promise<void>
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
            label: 'פגיעה מינית ואלימות',
        },
        {
            key: 'body_image',
            label: 'דימוי גוף והשוואה חיצונית',
        },
    ]


function PreferencesPage({
    preferences,
    consents,
    onSave,
}: PreferencesPageProps) {

    const [draft, setDraft] =
        useState<Preferences>({
            ...preferences,
        })

    const [consentDraft, setConsentDraft] =
        useState<ConsentChoices>({
            ...consents,
        })

    const [saving, setSaving] =
        useState(false)

    const [error, setError] =
        useState('')


    function updateSensitivity(
        category: SensitivityCategory,
        level: number
    ) {

        setDraft(previous => ({
            ...previous,
            [category]: level,
        }))
    }


    function updateConsent(
        key: keyof ConsentChoices,
        value: boolean
    ) {

        setConsentDraft(previous => ({
            ...previous,
            [key]: value,
        }))
    }


    async function handleSave() {

        if (saving) return

        setSaving(true)
        setError('')

        try {

            await onSave(
                { ...draft },
                { ...consentDraft }
            )

        } catch {

            setError(
                'לא הצלחנו לשמור את כל הבחירות. אפשר לנסות שוב.'
            )

        } finally {

            setSaving(false)
        }
    }


    return (
        <section className="page" dir="rtl">

            <div className="page-heading">

                <span className="eyebrow">
                    הבחירה בידיים שלך
                </span>

                <h1>
                    ההעדפות האישיות שלי
                </h1>

                <p>
                    אפשר לבחור את רמת ההתאמה הרצויה בכל נושא.
                    ככל שהרגישות גבוהה יותר, המערכת תבצע
                    התאמה משמעותית יותר לתוכן.
                </p>

            </div>


            <button type="button" className="back-button" disabled={saving} onClick={() => setDraft({ ...draft, war_security: 0, sexual_harm_violence: 0, body_image: 0 })}>איפוס כל הרגישויות ל־0 · יש לשמור את הבחירות</button>
            {categories.map(category => (

                <div
                    className="content-card"
                    key={category.key}
                >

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
                        disabled={saving}
                        value={draft[category.key]}
                        onChange={event =>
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


            <div className="page-heading privacy-heading">

                <span className="eyebrow">
                    השליטה נשארת אצלך
                </span>

                <h2>
                    פרטיות ולמידה אישית
                </h2>

                <p>
                    אפשר לבחור כיצד המערכת תשתמש
                    בהעדפות ובמשובים שלך.
                </p>

            </div>


            <div className="content-card privacy-card">

                <label className="privacy-option">

                    <div className="privacy-option-text">

                        <strong>
                            למידה אישית ממשובים
                        </strong>

                        <p>
                            התאמה הדרגתית של רמות הרגישות
                            בהתאם למשובים שנשלחו ביוזמתך.
                        </p>

                    </div>

                    <input
                        type="checkbox"
                        className="privacy-toggle"
                        checked={
                            consentDraft.auto_learning_enabled
                        }
                        disabled={saving}
                        onChange={event =>
                            updateConsent(
                                'auto_learning_enabled',
                                event.currentTarget.checked
                            )
                        }
                    />

                </label>


                <div className="privacy-divider" />


                <label className="privacy-option">

                    <div className="privacy-option-text">

                        <strong>
                            שמירת היסטוריית קריאה
                        </strong>

                        <p>
                            שמירת מידע על כתבות שנפתחו בחשבון שלך.
                            כיבוי האפשרות יפסיק שמירה עתידית.
                        </p>

                    </div>

                    <input
                        type="checkbox"
                        className="privacy-toggle"
                        checked={
                            consentDraft.reading_history_enabled
                        }
                        disabled={saving}
                        onChange={event =>
                            updateConsent(
                                'reading_history_enabled',
                                event.currentTarget.checked
                            )
                        }
                    />

                </label>

            </div>


            <div className="privacy-notice">

                <strong>
                    הפרטיות שלך חשובה לנו
                </strong>

                <p>
                    המערכת לא תפחית את רמות הרגישות
                    שלך באופן אוטומטי.
                    הבחירה תמיד נשארת בידיים שלך.
                </p>

            </div>


            <p className="privacy-preview-note">
                ההעדפות נשמרות בחשבון האישי שלך.
                אפשר לשנות אותן בכל עת.
            </p>


            {error && (

                <p
                    className="privacy-error"
                    role="alert"
                >
                    {error}
                </p>

            )}


            <button
                type="button"
                className="primary-button"
                disabled={saving}
                onClick={handleSave}
            >
                {saving
                    ? 'מתבצעת שמירה...'
                    : 'שמירת הבחירות'}
            </button>

        </section>
    )
}

export default PreferencesPage