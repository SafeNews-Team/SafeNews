import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'

import {
    supabase,
    emailCallbackKind,
} from '../api/supabase'

import './LoginPage.css'

type Status =
    | 'loading'
    | 'success'
    | 'recovery'
    | 'password_updated'
    | 'error'

async function closeTemporarySession() {
    try {
        await supabase.auth.signOut({
            scope: 'local',
        })
    } catch {
        // The temporary session is not persisted.
    }
}

async function prepareCallback(): Promise<Status> {

    let keepSession = false

    try {

        if (!emailCallbackKind) {
            return 'error'
        }

        const { data, error } =
            await supabase.auth.getSession()

        if (error || !data.session) {
            return 'error'
        }

        const {
            data: userData,
            error: userError,
        } = await supabase.auth.getUser(
            data.session.access_token
        )

        if (
            userError ||
            !userData.user?.email_confirmed_at
        ) {
            return 'error'
        }

        if (emailCallbackKind === 'recovery') {
            keepSession = true
            return 'recovery'
        }

        return 'success'

    } catch {
        return 'error'

    } finally {

        if (!keepSession) {
            await closeTemporarySession()
        }

        window.history.replaceState(
            null,
            '',
            '/auth/confirm'
        )
    }
}

let callbackPromise: Promise<Status> | undefined

function ConfirmEmailPage() {

    const [status, setStatus] =
        useState<Status>('loading')

    const [password, setPassword] = useState('')
    const [confirmPassword, setConfirmPassword] = useState('')
    const [loading, setLoading] = useState(false)
    const [error, setError] = useState('')

    useEffect(() => {

        let active = true

        callbackPromise ??= prepareCallback()

        callbackPromise.then(result => {
            if (active) {
                setStatus(result)
            }
        })

        return () => {
            active = false
        }

    }, [])

    async function handleResetPassword(
        event: FormEvent<HTMLFormElement>
    ) {

        event.preventDefault()

        if (loading || status !== 'recovery') return

        setError('')

        if (password.length < 8) {
            setError('הסיסמה חייבת להכיל לפחות 8 תווים.')
            return
        }

        if (password !== confirmPassword) {
            setError('הסיסמאות אינן תואמות.')
            return
        }

        setLoading(true)

        try {

            const { error } =
                await supabase.auth.updateUser({
                    password,
                })

            if (error) {
                setError(
                    'לא ניתן לעדכן את הסיסמה. כדאי לבדוק אותה או לבקש קישור איפוס חדש.'
                )
                return
            }

            setPassword('')
            setConfirmPassword('')

            await closeTemporarySession()

            setStatus('password_updated')

        } catch {

            setError(
                'אירעה תקלה בעדכון הסיסמה. אפשר לנסות שוב.'
            )

        } finally {
            setLoading(false)
        }
    }

    async function goToLogin() {
        if (status === 'recovery') {
            await closeTemporarySession()
        }

        window.location.replace('/')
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

                {status === 'loading' && (
                    <p role="status">
                        בודקים את קישור האימות...
                    </p>
                )}

                {status === 'success' && (
                    <div role="status">

                        <div
                            className="auth-status-icon"
                            aria-hidden="true"
                        >
                            ✓
                        </div>

                        <h1>המייל אומת בהצלחה!</h1>

                        <p>
                            החשבון שלך מוכן.
                            כעת אפשר להתחבר ל־SafeNews.
                        </p>

                    </div>
                )}

                {status === 'recovery' && (
                    <>
                        <h1>בחירת סיסמה חדשה</h1>

                        <p>
                            יש לבחור סיסמה חדשה לחשבון שלך.
                        </p>

                        <form
                            className="auth-form"
                            onSubmit={handleResetPassword}
                        >

                            <label htmlFor="new-password">
                                סיסמה חדשה
                            </label>

                            <input
                                id="new-password"
                                name="new-password"
                                type="password"
                                autoComplete="new-password"
                                value={password}
                                onChange={event =>
                                    setPassword(event.target.value)
                                }
                                minLength={8}
                                disabled={loading}
                                required
                            />

                            <label htmlFor="confirm-password">
                                אימות הסיסמה החדשה
                            </label>

                            <input
                                id="confirm-password"
                                name="confirm-password"
                                type="password"
                                autoComplete="new-password"
                                value={confirmPassword}
                                onChange={event =>
                                    setConfirmPassword(
                                        event.target.value
                                    )
                                }
                                minLength={8}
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

                            <button
                                className="primary-button"
                                type="submit"
                                disabled={loading}
                            >
                                {loading
                                    ? 'מתבצעת שמירה...'
                                    : 'שמירת הסיסמה החדשה'}
                            </button>

                        </form>
                    </>
                )}

                {status === 'password_updated' && (
                    <div role="status">

                        <div
                            className="auth-status-icon"
                            aria-hidden="true"
                        >
                            ✓
                        </div>

                        <h1>הסיסמה עודכנה בהצלחה!</h1>

                        <p>
                            ניתן להתחבר באמצעות
                            הסיסמה החדשה שלך.
                        </p>

                    </div>
                )}

                {status === 'error' && (
                    <div role="alert">

                        <h1>הקישור אינו תקין</h1>

                        <p>
                            ייתכן שהקישור פג או שכבר נעשה בו שימוש.
                            ניתן לחזור להתחברות ולבקש קישור חדש
                            במידת הצורך.
                        </p>

                    </div>
                )}

                {status !== 'loading' && (
                    <button
                        className={
                            status === 'recovery'
                                ? 'auth-switch'
                                : 'primary-button'
                        }
                        type="button"
                        disabled={loading}
                        onClick={goToLogin}
                    >
                        {status === 'recovery'
                            ? 'ביטול וחזרה להתחברות'
                            : 'מעבר להתחברות'}
                    </button>
                )}

            </div>

        </main>
    )
}

export default ConfirmEmailPage