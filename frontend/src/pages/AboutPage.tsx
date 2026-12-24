import './AboutPage.css'

interface AboutPageProps {
    onOpenFeed: () => void
    onOpenPreferences: () => void
}

function AboutPage({ onOpenFeed, onOpenPreferences }: AboutPageProps) {
    return (
        <section className="page about-page">

            <button type="button" className="back-button" onClick={onOpenFeed}>
                → חזרה לעמוד הראשי
            </button>

            <h1>לדעת מה קורה, בלי שזה יישאר איתך כל היום</h1>

            <p className="about-lead">
                SafeNews הוא אתר חדשות לכל מי שרוצה להישאר בעניינים,
                גם כשהחדשות קשות לקריאה.
            </p>

            <h2>למה הקמנו את האתר</h2>
            <p>
                כתבות על מלחמה, אלימות, פגיעה מינית ודימוי גוף יכולות להשפיע עלינו
                הרבה אחרי שסגרנו את המסך. לא צריך לבחור בין להתנתק מהחדשות
                לבין להיחשף לכל פרט.
            </p>

            <h2>איך זה עובד</h2>
            <ol>
                <li>
                    <strong>הבחירה שלך.</strong> לכל נושא אפשר לקבוע רמת רגישות, מ־0 עד 10.
                </li>
                <li>
                    <strong>אנחנו מתאימים.</strong> מערכת AI מנסחת מחדש או מסתירה קטעים קשים,
                    לפי הבחירה שלך.
                </li>
                <li>
                    <strong>בודקים מול המקור.</strong> גרסה שלא עברה בדיקה אוטומטית
                    מול הטקסט המקורי לא מוצגת.
                </li>
            </ol>

            <h2>מה חשוב לנו</h2>
            <p>
                לא להסתיר ממך מה קרה. בכל כתבה שהותאמה אפשר לראות אילו חלקים השתנו.
                ההתאמה נעשית באופן אוטומטי, ולכן ייתכנו טעויות.
            </p>

            <div className="about-actions">
                <button type="button" className="primary-button" onClick={onOpenFeed}>
                    לעמוד הראשי
                </button>
                <button type="button" className="about-secondary" onClick={onOpenPreferences}>
                    לבחירת רמות הרגישות
                </button>
            </div>

        </section>
    )
}

export default AboutPage
