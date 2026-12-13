import { createClient } from '@supabase/supabase-js'

const supabaseUrl = import.meta.env.VITE_SUPABASE_URL
const publishableKey = import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY

if (
    !supabaseUrl ||
    !publishableKey ||
    !publishableKey.startsWith('sb_publishable_')
) {
    throw new Error('Missing Supabase configuration')
}

export const isEmailConfirmation =
    window.location.pathname.replace(/\/$/, '') === '/auth/confirm'

const callbackParams = new URLSearchParams(
    window.location.hash.slice(1)
)

const callbackType = callbackParams.get('type')

export const emailCallbackKind =
    callbackType === 'recovery'
        ? 'recovery'
        : callbackType === 'signup' || callbackType === 'email'
            ? 'signup'
            : null

export const supabase = createClient(
    supabaseUrl,
    publishableKey,
    {
        auth: {
            flowType: 'implicit',
            detectSessionInUrl: isEmailConfirmation,
            persistSession: !isEmailConfirmation,
            autoRefreshToken: !isEmailConfirmation,
            ...(isEmailConfirmation
                ? { storageKey: 'safenews-email-confirmation' }
                : {}),
        },
    }
)

export async function registerWithEmail(
    email: string,
    password: string
) {
    const registration = createClient(
        supabaseUrl,
        publishableKey,
        {
            auth: {
                flowType: 'implicit',
                detectSessionInUrl: false,
                persistSession: false,
                autoRefreshToken: false,
                storageKey: 'safenews-email-registration',
            },
        }
    )

    const { data, error } = await registration.auth.signUp({
        email,
        password,
        options: {
            emailRedirectTo:
                `${window.location.origin}/auth/confirm`,
        },
    })

    if (error) {
        if (
            error.code === 'user_already_exists' ||
            error.code === 'email_exists'
        ) {
            return import.meta.env.DEV
                ? 'already_exists' as const
                : 'email_pending' as const
        }

        throw error
    }

    if (
        !data.session &&
        data.user?.identities?.length === 0
    ) {
        return import.meta.env.DEV
            ? 'already_exists' as const
            : 'email_pending' as const
    }

    if (data.session) {
        try {
            await registration.auth.signOut({
                scope: 'local',
            })
        } catch {
            // Temporary session is not persisted.
        }

        return 'confirmed' as const
    }

    return 'email_pending' as const
}

export async function requestPasswordReset(email: string) {

    const { error } =
        await supabase.auth.resetPasswordForEmail(email, {
            redirectTo:
                `${window.location.origin}/auth/confirm`,
        })

    if (error && error.code !== 'user_not_found') {
        throw error
    }
}