export function getApiUrl(): string {

    if (import.meta.env.PROD) return window.location.origin

    const localHosts = [
        'localhost',
        '127.0.0.1',
        '[::1]',
    ]

    const localPage = localHosts.includes(
        window.location.hostname
    )

    const configuredUrl =
        (import.meta.env.VITE_API_URL ?? '').trim()

    const rawUrl = configuredUrl || (
        localPage
            ? 'http://127.0.0.1:8000'
            : ''
    )

    if (!rawUrl) {
        throw new Error('VITE_API_URL is not configured')
    }

    const url = new URL(rawUrl)

    const localApi = localHosts.includes(url.hostname)

    const allowedProtocol =
        url.protocol === 'https:' ||
        (
            url.protocol === 'http:' &&
            localPage &&
            localApi
        )

    if (
        !allowedProtocol ||
        (localApi && !localPage) ||
        url.username ||
        url.password ||
        url.pathname !== '/' ||
        url.search ||
        url.hash
    ) {
        throw new Error('Invalid API URL')
    }

    return url.origin
}