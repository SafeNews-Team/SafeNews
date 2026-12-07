export type ArticleCategory =
    | 'security'
    | 'technology'
    | 'health'

export interface Article {
    id: string
    title: string
    summary: string
    category: ArticleCategory
    source: string
    published_at: string
}

export const categoryLabels: Record<ArticleCategory, string> = {
    security: 'ביטחון',
    technology: 'טכנולוגיה',
    health: 'בריאות',
}