import type { Article } from '../types/article'

export const articles: Article[] = [
  {
    id: '1',
    title: 'עדכון בנושא היערכות לשעת חירום',
    summary: 'פורסמו הנחיות מעודכנות לציבור בנוגע להיערכות ולשמירה על הבטיחות.',
    category: 'security',
    source: 'מקור הדגמה',
    published_at: '2026-12-07T10:30:00+02:00',
  },
  {
    id: '2',
    title: 'תוכנית חדשה לקידום לימודי טכנולוגיה',
    summary: 'יוזמה חינוכית חדשה תאפשר ליותר תלמידות ותלמידים להתנסות בתכנות.',
    category: 'technology',
    source: 'מקור הדגמה',
    published_at: '2026-12-07T09:15:00+02:00',
  },
  {
    id: '3',
    title: 'פעילות גופנית כחלק משגרת היום',
    summary: 'סקירה העוסקת בשילוב פעילות גופנית בשגרת החיים.',
    category: 'health',
    source: 'מקור הדגמה',
    published_at: '2026-12-07T08:40:00+02:00',
  },
]