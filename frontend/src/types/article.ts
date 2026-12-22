export type ArticleCategory =
    | 'security'
    | 'technology'
    | 'health'
    | 'general'

export interface Article {
    reference?: string
    credit?: string | null
    collected?: string
    id: string
    title: string
    summary: string
    category: ArticleCategory
    source: string
    published_at: string
    body: string[]
    changes: string[]
}

export const categoryLabels: Record<ArticleCategory, string> = {
    general: 'אקטואליה',
    security: 'ביטחון',
    technology: 'טכנולוגיה',
    health: 'בריאות',
}
