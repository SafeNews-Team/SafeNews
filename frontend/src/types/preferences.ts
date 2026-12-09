export type SensitivityCategory =
    | 'war_security'
    | 'sexual_harm_violence'
    | 'body_image'

export type Preferences = Record<SensitivityCategory, number>

export const initialPreferences: Preferences = {
    war_security: 0,
    sexual_harm_violence: 0,
    body_image: 0,
}