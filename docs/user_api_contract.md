# SafeNews - User API Contract

Status: Proposed integration contract.

## Authentication

All personal API endpoints require a verified Bearer access token.

The server determines the user identity from authentication.
Never trust a user_id supplied by the frontend.

## Proposed endpoints

GET /api/preferences
Returns PreferencesSnapshot.

PUT /api/preferences
Accepts PreferencesUpdate.
Returns PreferencesSnapshot.

PUT /api/consents
Accepts ConsentUpdate.
Returns PreferencesSnapshot.

POST /api/feedback
Accepts FeedbackRequest.
Returns FeedbackResponse.

## Sensitivity categories

- war_security
- sexual_harm_violence
- body_image

Each preference is an integer between 0 and 10.

## Feedback

Allowed ratings:

- too_sensitive
- just_right
- too_filtered

A category is required for too_sensitive and too_filtered.
For just_right, category must be null.

Only real article UUIDs are accepted by the API.

## Consent and privacy

Automatic learning and reading history are disabled by default.
Consent must be provided explicitly.

The backend reads learning consent from the database.
The frontend must not supply it as part of a feedback request.

## Database consistency

Preferences start with preferences_version = 0.

Preference and consent updates must check expected_version.
Return HTTP 409 when the supplied version is outdated.

Update the version when preferences or consent actually change.

Feedback is unique per user and article.

Saving feedback and applying preference changes must be atomic.

Duplicate feedback must not update preferences again.

Return the current preference snapshot for duplicate requests.

## Cache

Personalized articles must match the current sensitivity values,
article content hash and processing versions.

Only fully verified article results may be served as verified news.

## Responsibilities

Lianne: database persistence, transactions and authorization support.

Chani: pure feedback learning function and tests.

Efrat: API endpoints, authentication and frontend integration.

Gali: precomputed article processing and verified results.

## Implementation status

The models and validation tests are implemented.

Database persistence and live API integration are not implemented yet.
