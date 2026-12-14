import { useState } from 'react'
import type { FormEvent } from 'react'

import {
    registerWithEmail,
    requestPasswordReset,
    supabase,
} from '../api/supabase'

import './LoginPage.css'

type Mode = 'login' | 'register' | 'reset'

type Notice =
    | 'email_pending'
    | 'confirmed'
    | 'reset_pending'
    | 'already_exists'
    | null

function LoginPage() {

    const [mode, setMode] = useState<Mode>('login')
    const [email, setEmail] = useState('')
    const [password, setPassword] = useState('')
    const [loading, setLoading] = useState(false)
    const [error, setError] = useState('')
    const [notice, setNotice] = useState<Notice>(null)

    const isRegister = mode === 'register'
    const isReset = mode === 'reset'

    function changeMode(nextMode: Mode) {
        setMode(nextMode)
        setNotice(null)
        setPassword('')
        setError('')
    }

    async function handleSubmit(
        event: FormEvent<HTMLFormElement>
    ) {

        event.preventDefault()

        if (loading) return

        setLoading(true)
        setError('')

        try {

            if (isReset) {

                await requestPasswordReset(email.trim())
                setNotice('reset_pending')

            } else if (isRegister) {

                const status = await registerWithEmail(
                    email.trim(),
                    password
                )

                setPassword('')
                setNotice(status)

            } else {

                const { error } =
                    await supabase.auth.signInWithPassword({
                        email: email.trim(),
                        password,
                    })

                if (error) {

                    setError(
                        error.code === 'email_not_confirmed'
                            ? 'יש לאמת את כתובת הדוא״ל לפני ההתחברות.'
                            : 'כתובת הדוא״ל או הסיסמה שגויות.'
                    )
                }
            }

        } catch (err) {

            const code =
                typeof err === 'object' &&
                    err !== null &&
                    'code' in err
                    ? err.code
                    : null

            if (
                code === 'over_email_send_rate_limit' ||
                code === 'over_request_rate_limit'
            ) {

                setError(
                    'נשלחו יותר מדי בקשות. אפשר לנסות שוב מאוחר יותר.'
                )

            } else if (code === 'weak_password') {

                setError('יש לבחור סיסמה חזקה יותר.')

            } else {

                setError(
                    'לא הצלחנו להשלים את הפעולה. אפשר לנסות שוב מאוחר יותר.'
                )
            }

        } finally {

            setLoading(false)
        }
    }

    if (notice === 'already_exists') {

        return (
            <main className="auth-page" dir="rtl">

                <div className="auth-card">

                    <div className="auth-brand">
                        SafeNews
                    </div>

                    <p className="auth-tagline" dir="ltr">
                        Same reality. Different experience.
                    </p>

                    <div
                        className="auth-status-icon"
                        aria-hidden="true"
                    >
                        !
                    </div>

                    <div role="status">

                        <h1>כבר קיים חשבון במערכת</h1>

                        <p>
                            כתובת הדוא״ל שהזנת
                            כבר רשומה ל־SafeNews.
                        </p>

                        <p
                            className="auth-email-address"
                            dir="ltr"
                        >
                            {email.trim()}
                        </p>

                        <p>
                            אין צורך להירשם מחדש.
                            ניתן להתחבר לחשבון הקיים
                            או לאפס את הסיסמה.
                        </p>

                    </div>

                    <button
                        className="primary-button"
                        type="button"
                        onClick={() => changeMode('login')}
                    >
                        מעבר להתחברות
                    </button>

                    <button
                        className="auth-switch"
                        type="button"
                        onClick={() => changeMode('reset')}
                        style={{
                            display: 'block',
                            width: '100%',
                            border: '1px solid #397b69',
                            borderRadius: '10px',
                            padding: '12px',
                        }}
                    >
                        שכחתי סיסמה
                    </button>

                    <button
                        className="auth-switch"
                        type="button"
                        onClick={() => {
                            setEmail('')
                            changeMode('register')
                        }}
                    >
                        הרשמה עם כתובת דוא״ל אחרת
                    </button>

                </div>

            </main>
        )
    }

    if (notice) {

        const reset = notice === 'reset_pending'
        const pending = notice !== 'confirmed'

        return (
            <main className="auth-page" dir="rtl">

                <div className="auth-card">

                    <div className="auth-brand">
                        SafeNews
                    </div>

                    <p className="auth-tagline" dir="ltr">
                        Same reality. Different experience.
                    </p>

                    <div
                        className="auth-status-icon"
                        aria-hidden="true"
                    >
                        {pending ? '✉' : '✓'}
                    </div>

                    <div role="status">

                        <h1>
                            {pending
                                ? 'השלב הבא: בדיקת תיבת הדוא״ל'
                                : 'אפשר להתחבר לחשבון'}
                        </h1>

                        {pending ? (
                            <>
                                <p>
                                    {reset
                                        ? 'אם קיים חשבון מתאים, יישלח קישור לאיפוס הסיסמה לכתובת:'
                                        : 'בקשת ההרשמה התקבלה. אם נדרש אימות, יישלח מייל לכתובת:'}
                                </p>

                                <p
                                    className="auth-email-address"
                                    dir="ltr"
                                >
                                    {email.trim()}
                                </p>

                                <p>
                                    {reset
                                        ? 'לבחירת סיסמה חדשה, יש לפתוח את הקישור בדוא״ל.'
                                        : 'להשלמת ההרשמה, יש לפתוח את קישור האימות.'}
                                </p>

                                <p className="auth-hint">
                                    לא קיבלת מייל?
                                    כדאי לבדוק גם בתיקיית הספאם.
                                </p>
                            </>
                        ) : (
                            <p>
                                כעת אפשר להתחבר לחשבון.
                            </p>
                        )}

                    </div>

                    <button
                        className="primary-button"
                        type="button"
                        onClick={() => changeMode('login')}
                    >
                        חזרה להתחברות
                    </button>

                    {!reset && (
                        <button
                            className="auth-switch"
                            type="button"
                            onClick={() => changeMode('reset')}
                        >
                            כבר יש לך חשבון? שכחת סיסמה?
                        </button>
                    )}

                </div>

            </main>
        )
    }

    return (
        <main className="auth-page" dir="rtl">

            <div className="auth-card">

                <div className="auth-brand">
                    SafeNews
                </div>

                <p className="auth-tagline" dir="ltr">
                    Same reality. Different experience.
                </p>

                <h1>
                    {isReset
                        ? 'שכחת את הסיסמה?'
                        : isRegister
                            ? 'יצירת חשבון'
                            : 'ברוכים הבאים'}
                </h1>

                <p>
                    {isReset
                        ? 'יש להזין את כתובת הדוא״ל. אם קיים חשבון מתאים, יישלח אליה קישור לאיפוס הסיסמה.'
                        : 'החדשות שלך. בדרך שלך.'}
                </p>

                <form
                    className="auth-form"
                    onSubmit={handleSubmit}
                >

                    <label htmlFor="auth-email">
                        כתובת דוא״ל
                    </label>

                    <input
                        id="auth-email"
                        name="email"
                        type="email"
                        value={email}
                        onChange={event =>
                            setEmail(event.target.value)
                        }
                        autoComplete={
                            mode === 'login'
                                ? 'username'
                                : 'email'
                        }
                        disabled={loading}
                        required
                    />

                    {!isReset && (
                        <>
                            <label htmlFor="auth-password">
                                סיסמה
                            </label>

                            <input
                                id="auth-password"
                                name="password"
                                type="password"
                                value={password}
                                onChange={event =>
                                    setPassword(event.target.value)
                                }
                                minLength={
                                    isRegister ? 8 : undefined
                                }
                                autoComplete={
                                    isRegister
                                        ? 'new-password'
                                        : 'current-password'
                                }
                                disabled={loading}
                                required
                            />

                            {isRegister && (
                                <p className="auth-hint">
                                    לפחות 8 תווים.
                                    ניתן להשתמש בהצעת הסיסמה
                                    של מנהל הסיסמאות בדפדפן.
                                </p>
                            )}

                            <button
                                className="auth-switch"
                                type="button"
                                disabled={loading}
                                onClick={() => changeMode('reset')}
                                style={{
                                    marginTop: '4px',
                                    textAlign: 'right',
                                }}
                            >
                                שכחתי סיסמה
                            </button>
                        </>
                    )}

                    {error && (
                        <p
                            className="auth-error"
                            role="alert"
                        >
                            {error}
                        </p>
                    )}

                    <button
                        className="primary-button"
                        type="submit"
                        disabled={loading}
                    >
                        {loading
                            ? 'מתבצע חיבור...'
                            : isReset
                                ? 'שליחת קישור לאיפוס סיסמה'
                                : isRegister
                                    ? 'הרשמה'
                                    : 'התחברות'}
                    </button>

                </form>

                <button
                    className="auth-switch"
                    type="button"
                    disabled={loading}
                    onClick={() =>
                        changeMode(
                            mode === 'login'
                                ? 'register'
                                : 'login'
                        )
                    }
                >
                    {isReset
                        ? 'חזרה להתחברות'
                        : isRegister
                            ? 'כבר יש לך חשבון? מעבר להתחברות'
                            : 'עדיין אין לך חשבון? יצירת חשבון'}
                </button>

            </div>

        </main>
    )
}

export default LoginPage