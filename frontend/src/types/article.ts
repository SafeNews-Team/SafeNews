export type ArticleCategory = 'online' | 'security'
    | 'technology'
    | 'health'
    | 'general'

export type SupportLine = 'sexual' | 'online' | 'emotional'

export interface Article {
    support?: SupportLine[]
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
    online: 'בטיחות ברשת',
    general: 'אקטואליה',
    security: 'ביטחון',
    technology: 'טכנולוגיה',
    health: 'בריאות',
}
