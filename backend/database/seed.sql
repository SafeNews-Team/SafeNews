-- Fresh isolated database only; synthetic demos cover all three sensitivity categories.
BEGIN;
INSERT INTO public.users (id, display_name, war_security, sexual_harm_violence, body_image)
VALUES
('10000000-0000-4000-8000-000000000001', 'משתמשת דמו א', 8, 8, 7),
('10000000-0000-4000-8000-000000000002', 'משתמשת דמו ב', 1, 2, 1)
ON CONFLICT (id) DO NOTHING;

-- All articles below are fictional test fixtures, not actual news.
INSERT INTO public.articles (id, title, original_text, source_name, content_type)
VALUES
('20000000-0000-4000-8000-000000000001', 'מתיחות ביטחונית בעקבות התרעה', 'בשעה 09:00 הופעלה התרעה באזור לדוגמה. הרשויות דיווחו כי לא היו נפגעים. תושבים סיפרו על תחושת פחד. הרשויות ביקשו לעקוב אחר ההנחיות הרשמיות.', 'SafeNews – תוכן בדיוני לדמו', 'demo'),
('20000000-0000-4000-8000-000000000002', 'דיווח על אירוע אלימות', 'המשטרה דיווחה כי אדם אחד נפצע באירוע בעיר לדוגמה. נסיבות האירוע נמצאות בבדיקה. עדי ראייה תיארו את המקרה כמפחיד במיוחד.', 'SafeNews – תוכן בדיוני לדמו', 'demo'),
('20000000-0000-4000-8000-000000000003', 'קמפיין חדש מעורר דיון על אידיאל היופי', 'קמפיין פרסומי הציג תמונות שעברו עריכה. מומחיות מתחום התקשורת מתחו ביקורת על המסרים המעודדים השוואה חיצונית. החברה הודיעה שתבחן את המשוב.', 'SafeNews – תוכן בדיוני לדמו', 'demo'),
('20000000-0000-4000-8000-000000000004', 'דיווח על חקירת חשד לפגיעה מינית', 'המשטרה הודיעה שנפתחה חקירה בעקבות תלונה על חשד לפגיעה מינית. בשלב זה לא נקבעו ממצאים סופיים. פרטי המתלוננת לא פורסמו.', 'SafeNews – תוכן בדיוני לדמו', 'demo'),
('20000000-0000-4000-8000-000000000005', 'ספרייה קהילתית פותחת סדנאות חדשות', 'ספרייה בעיר לדוגמה הודיעה על פתיחת שלוש סדנאות קריאה בחודש הבא. ההשתתפות בסדנאות תהיה ללא תשלום.', 'SafeNews – תוכן בדיוני לדמו', 'demo')
ON CONFLICT (id) DO NOTHING;

UPDATE public.articles
SET processing_allowed = true, license = 'SafeNews original demo', attribution = 'SafeNews Team'
WHERE content_type = 'demo';

-- Illustrative hand-written versions only; not validated by AI and not approved for display.
INSERT INTO public.personalized_feed (user_id, article_id, adapted_title, adapted_text, changes, preferences_snapshot)
VALUES
('10000000-0000-4000-8000-000000000001','20000000-0000-4000-8000-000000000001','התרעה ביטחונית באזור לדוגמה','בשעה 09:00 הופעלה התרעה באזור לדוגמה. הרשויות דיווחו כי לא היו נפגעים. תושבים דיווחו על חשש. הרשויות ביקשו לעקוב אחר ההנחיות הרשמיות.','[{"sentence_id":"headline","action":"rewrite"},{"sentence_id":"s3","action":"rewrite"}]','{"war_security":8,"sexual_harm_violence":8,"body_image":7}'),
('10000000-0000-4000-8000-000000000002','20000000-0000-4000-8000-000000000001','מתיחות ביטחונית בעקבות התרעה','בשעה 09:00 הופעלה התרעה באזור לדוגמה. הרשויות דיווחו כי לא היו נפגעים. תושבים סיפרו על תחושת פחד. הרשויות ביקשו לעקוב אחר ההנחיות הרשמיות.','[]','{"war_security":1,"sexual_harm_violence":2,"body_image":1}')
ON CONFLICT (user_id, article_id) DO NOTHING;
COMMIT;
