import { supabase } from './supabase';

import { getApiUrl } from './config';

export interface ApiPreferences {
    war_security: number;
    sexual_harm_violence: number;
    body_image: number;
}

export interface ArticleChange {
    sentence_id: string;
    action: "rewrite" | "hide";
}

export interface PreviewResult {
    preview_only: true;
    content_type: "demo";
    article_id: string;
    source_name: string;
    adapted_title: string;
    adapted_text: string;
    changes: ArticleChange[];
    verification_status: "pending";
    verification: {
        structural_checks_passed: boolean;
        semantic_check: string;
    };
}

export async function getPersonalizedPreview(
    preferences: ApiPreferences,
    signal?: AbortSignal
): Promise<PreviewResult> {
    const { data: { session }, error } =
        await supabase.auth.getSession();

    if (error || !session) {
        throw new Error("Authentication required");
    }
    const response = await fetch(
        `${getApiUrl()}/api/dev/preview`,
        {
            method: "POST",

            headers: {
                "Content-Type": "application/json",
                "Authorization": `Bearer ${session.access_token}`,
            },

            body: JSON.stringify(preferences),

            signal,
            cache: "no-store",
        }
    );

    if (!response.ok) {
        throw new Error(
            `SafeNews API error: ${response.status}`
        );
    }

    const data = await response.json();

    if (
        data?.preview_only !== true ||
        data.content_type !== "demo" ||
        data.verification_status !== "pending" ||
        data.verification?.structural_checks_passed !== true ||
        typeof data.article_id !== "string" ||
        typeof data.source_name !== "string" ||
        typeof data.adapted_title !== "string" ||
        !data.adapted_title.trim() ||
        typeof data.adapted_text !== "string" ||
        !data.adapted_text.trim() ||
        !Array.isArray(data.changes) ||
        !data.changes.every(
            (change: ArticleChange) =>
                change &&
                typeof change.sentence_id === "string" &&
                (
                    change.action === "rewrite" ||
                    change.action === "hide"
                )
        )
    ) {
        throw new Error("Invalid SafeNews response");
    }

    return data as PreviewResult;
}