import type { SupportLine } from '../types/article'

// Checked on 23 December 2026: eran.org.il, 1202.org.il, gov.il (105).
const lines: Record<SupportLine, { name: string; phones: { number: string; note?: string }[] }> = {
    sexual: {
        name: 'מרכזי הסיוע לנפגעות ולנפגעי תקיפה מינית',
        phones: [
            { number: '1202', note: 'מענה מנשים' },
            { number: '1203', note: 'מענה מגברים' },
        ],
    },
    online: {
        name: 'מוקד 105, הגנה על ילדים ובני נוער ברשת',
        phones: [{ number: '105' }],
    },
    emotional: {
        name: 'ער״ן, עזרה ראשונה נפשית',
        phones: [{ number: '1201' }],
    },
}

function SupportLines({ support }: { support: SupportLine[] }) {
    return (
        <aside className="support-lines" aria-labelledby="support-title">

            <h2 id="support-title">הכתבה עוררה משהו קשה? אפשר לדבר עם מישהו</h2>
            <p>הקווים פתוחים בכל שעות היממה.</p>

            <ul>
                {support.filter(key => key in lines).map(key => (
                    <li key={key}>
                        <span>{lines[key].name}</span>
                        <span className="support-phones">
                            {lines[key].phones.map(phone => (
                                <a key={phone.number} href={`tel:${phone.number}`}>
                                    <strong>{phone.number}</strong>
                                    {phone.note && ` ${phone.note}`}
                                </a>
                            ))}
                        </span>
                    </li>
                ))}
            </ul>

        </aside>
    )
}

export default SupportLines
