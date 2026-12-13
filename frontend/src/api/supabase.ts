import { createClient } from '@supabase/supabase-js'

const supabaseUrl = import.meta.env.VITE_SUPABASE_URL
const publishableKey =
    import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY

if (
    !supabaseUrl ||
    !publishableKey ||
    !publishableKey.startsWith('sb_publishable_')
) {
    throw new Error(
        'Missing SafeNews Supabase public configuration'
    )
}

export const supabase = createClient(
    supabaseUrl,
    publishableKey
)