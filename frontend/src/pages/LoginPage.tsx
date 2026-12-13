import { useState } from 'react'
import type { FormEvent } from 'react'
import { supabase } from '../api/supabase'

import './LoginPage.css'

function LoginPage() {

    const [mode, setMode] =
        useState<'login' | 'register'>('login')

    const [email, setEmail] = useState('')
    const [password, setPassword] = useState('')
    const [loading, setLoading] = useState(false)

    const [error, setError] = useState('')
    const [message, setMessage] = useState('')

    const isRegister = mode === 'register'

    async function handleSubmit(
        event: FormEvent<HTMLFormElement>
    ) {

        event.preventDefault()

        if (loading) return

        setLoading(true)
        setError('')
        setMessage('')

        try {

            if (isRegister) {

                const { data, error } =
                    await supabase.auth.signUp({
                        email: email.trim(),
                        password,
                        options: {
                            emailRedirectTo:
                                window.location.origin,
                        },
                    })

                if (error) {
                    setError(
                        'לא הצלחנו ליצור חשבון. בדקי את הפרטים ונסי שוב.'
                    )
                    return
                }

                if (!data.session) {
                    setMessage(
                        'אם ההרשמה הצליחה, יש לאשר את כתובת הדוא״ל לפני ההתחברות.'
                    )
                    setPassword('')
                    setMode('login')
                }

            } else {

                const { error } =
                    await supabase.auth.signInWithPassword({
                        email: email.trim(),
                        password,
                    })

                if (error) {
                    setError(
                        'לא ניתן להתחבר. בדקי את הפרטים ואת אישור הדוא״ל.'
                    )
                }
            }

        } catch {

            setError(
                'אירעה תקלה בחיבור. נסי שוב מאוחר יותר.'
            )

        } finally {

            setLoading(false)
        }
    }

    function switchMode() {

        setMode(previous =>
            previous === 'login'
                ? 'register'
                : 'login'
        )

        setError('')
        setMessage('')
        setPassword('')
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
                    {isRegister
                        ? 'יצירת חשבון'
                        : 'ברוכה הבאה'}
                </h1>

                <p>
                    החדשות שלך, בדרך שמתאימה לך.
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
                        type="email"
                        value={email}
                        onChange={event =>
                            setEmail(event.target.value)
                        }
                        autoComplete="email"
                        disabled={loading}
                        required
                    />

                    <label htmlFor="auth-password">
                        סיסמה
                    </label>

                    <input
                        id="auth-password"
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

                    {error && (
                        <p
                            className="auth-error"
                            role="alert"
                        >
                            {error}
                        </p>
                    )}

                    {message && (
                        <p role="status">
                            {message}
                        </p>
                    )}

                    <button
                        className="primary-button"
                        type="submit"
                        disabled={loading}
                    >
                        {loading
                            ? 'מתבצע חיבור...'
                            : isRegister
                                ? 'הרשמה'
                                : 'התחברות'}
                    </button>

                </form>

                <button
                    className="auth-switch"
                    type="button"
                    disabled={loading}
                    onClick={switchMode}
                >
                    {isRegister
                        ? 'כבר יש לך חשבון? התחברי'
                        : 'עדיין אין לך חשבון? הירשמי'}
                </button>

            </div>

        </main>
    )
}

export default LoginPage