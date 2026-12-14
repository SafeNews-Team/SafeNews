export type Page = 'feed' | 'preferences'

interface HeaderProps {
    activePage: Page
    onNavigate: (page: Page) => void
}

function Header({ activePage, onNavigate }: HeaderProps) {
    return (
        <header className="site-header">
            <div className="header-inner">

                <div className="brand">
                    <div className="brand-logo">
                        <svg
                            width="27"
                            height="27"
                            viewBox="0 0 24 24"
                            fill="none"
                            stroke="currentColor"
                            strokeWidth="1.7"
                            strokeLinecap="round"
                            strokeLinejoin="round"
                            aria-hidden="true"
                        >
                            <path d="M12 3L21 7V12C21 17 17 20 12 22C7 20 3 17 3 12V7L12 3Z" />
                            <path d="M8 12L11 15L16 10" />
                        </svg>
                    </div>

                    <div>
                        <span className="brand-name" lang="en" dir="ltr">
                            SafeNews
                        </span>
                        <p className="brand-tagline">
                            החדשות שלך. בדרך שלך.
                        </p>
                    </div>
                </div>

                <nav className="navigation" aria-label="ניווט ראשי">
                    <button
                        type="button"
                        className={`nav-button ${activePage === 'feed' ? 'active' : ''}`}
                        onClick={() => onNavigate('feed')}
                        aria-current={activePage === 'feed' ? 'page' : undefined}
                    >
                        החדשות שלי
                    </button>

                    <button
                        type="button"
                        className={`nav-button ${activePage === 'preferences' ? 'active' : ''}`}
                        onClick={() => onNavigate('preferences')}
                        aria-current={activePage === 'preferences' ? 'page' : undefined}
                    >
                        העדפות אישיות
                    </button>
                </nav>

            </div>
        </header>
    )
}

export default Header