import { supabase } from './supabase'

import type {
    Preferences,
    SensitivityCategory,
} from '../types/preferences'

import { getApiUrl } from './config'


export interface PreferencesSnapshot {
    preferences: Preferences
    preferences_version: number
    auto_learning_enabled: boolean
    reading_history_enabled: boolean
}


export type FeedbackRating =
    | 'too_sensitive'
    | 'just_right'
    | 'too_filtered'


export interface FeedbackPayload {
    article_id: string
    category: SensitivityCategory | null
    rating: FeedbackRating
}


export interface FeedbackResponse
    extends PreferencesSnapshot {

    preferences_changed: boolean
    duplicate: boolean
}


export class UserApiError extends Error {

    readonly status: number

    constructor(status: number) {
        super(`User API error: ${status}`)
        this.name = 'UserApiError'
        this.status = status
    }
}


function isRecord(
    value: unknown
): value is Record<string, unknown> {

    return (
        typeof value === 'object' &&
        value !== null &&
        !Array.isArray(value)
    )
}


function isPreferences(
    value: unknown
): value is Preferences {

    if (
        !isRecord(value) ||
        Object.keys(value).length !== 3
    ) return false

    return [
        'war_security',
        'sexual_harm_violence',
        'body_image',
    ].every(key => {

        const score = value[key]

        return (
            typeof score === 'number' &&
            Number.isInteger(score) &&
            score >= 0 &&
            score <= 10
        )
    })
}


function parseSnapshot(
    value: unknown
): PreferencesSnapshot {

    if (
        !isRecord(value) ||
        !isPreferences(value.preferences) ||
        typeof value.preferences_version !== 'number' ||
        !Number.isSafeInteger(value.preferences_version) ||
        value.preferences_version < 0 ||
        typeof value.auto_learning_enabled !== 'boolean' ||
        typeof value.reading_history_enabled !== 'boolean'
    ) {
        throw new Error('Invalid preferences response')
    }

    return {
        preferences: value.preferences,
        preferences_version: value.preferences_version,
        auto_learning_enabled: value.auto_learning_enabled,
        reading_history_enabled: value.reading_history_enabled,
    }
}


async function request(
    path: string,
    method: 'GET' | 'PUT' | 'POST',
    body?: object,
    signal?: AbortSignal
): Promise<unknown> {

    const {
        data: { session },
        error,
    } = await supabase.auth.getSession()

    if (error || !session) {
        throw new UserApiError(401)
    }

    const response = await fetch(
        `${getApiUrl()}${path}`,
        {
            method,

            headers: {
                'Content-Type': 'application/json',
                Authorization: `Bearer ${session.access_token}`,
            },

            body: body === undefined
                ? undefined
                : JSON.stringify(body),

            cache: 'no-store',
            signal,
        }
    )

    if (!response.ok) {
        throw new UserApiError(response.status)
    }

    return response.json()
}


// Load saved preferences

export async function getPreferences(
    signal?: AbortSignal
): Promise<PreferencesSnapshot> {

    return parseSnapshot(
        await request(
            '/api/preferences',
            'GET',
            undefined,
            signal
        )
    )
}


// Save sensitivity preferences

export async function savePreferences(
    preferences: Preferences,
    expectedVersion: number,
    signal?: AbortSignal
): Promise<PreferencesSnapshot> {

    return parseSnapshot(
        await request(
            '/api/preferences',
            'PUT',
            {
                preferences,
                expected_version: expectedVersion,
            },
            signal
        )
    )
}


// Save privacy settings

export async function saveConsents(
    autoLearningEnabled: boolean,
    readingHistoryEnabled: boolean,
    expectedVersion: number,
    signal?: AbortSignal
): Promise<PreferencesSnapshot> {

    return parseSnapshot(
        await request(
            '/api/consents',
            'PUT',
            {
                auto_learning_enabled: autoLearningEnabled,
                reading_history_enabled: readingHistoryEnabled,
                expected_version: expectedVersion,
            },
            signal
        )
    )
}


// Submit article feedback

export async function submitFeedback(
    feedback: FeedbackPayload,
    signal?: AbortSignal
): Promise<FeedbackResponse> {

    const data = await request(
        '/api/feedback',
        'POST',
        {
            article_id: feedback.article_id,
            category: feedback.category,
            rating: feedback.rating,
        },
        signal
    )

    if (
        !isRecord(data) ||
        typeof data.preferences_changed !== 'boolean' ||
        typeof data.duplicate !== 'boolean' ||
        (data.duplicate && data.preferences_changed)
    ) {
        throw new Error('Invalid feedback response')
    }

    return {
        ...parseSnapshot(data),
        preferences_changed: data.preferences_changed,
        duplicate: data.duplicate,
    }
}


// Record article opening

export async function recordOpen(
    articleId: string
): Promise<boolean> {

    const data = await request(
        `/api/articles/${encodeURIComponent(articleId)}/open`,
        'POST'
    )

    if (
        !isRecord(data) ||
        typeof data.saved !== 'boolean'
    ) {
        throw new Error('Invalid history response')
    }

    return data.saved
}