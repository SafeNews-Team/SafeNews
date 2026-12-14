# SafeNews - Deployment Guide

## Architecture

- Frontend: React, TypeScript, Vite
- Backend: FastAPI, Python
- Database and authentication: Supabase
- AI processing: OpenAI

## Frontend

Root directory: frontend

Install:
npm ci

Build:
npm run build

Output directory:
dist

Environment variables:

- VITE_API_URL
- VITE_SUPABASE_URL
- VITE_SUPABASE_PUBLISHABLE_KEY

VITE_API_URL must point to the deployed HTTPS backend.

Configure SPA fallback routing to index.html,
including /auth/confirm.

## Backend

Working directory: repository root

Install:
pip install -r backend/requirements-integration.txt

Start on Linux:
uvicorn backend.api:app --host 0.0.0.0 --port "$PORT"

Environment variables:

- SUPABASE_URL
- SUPABASE_SECRET_KEY
- SAFENEWS_ALLOWED_ORIGINS
- OPENAI_API_KEY (when AI is enabled)
- OPENAI_MODEL (optional)

SAFENEWS_ALLOWED_ORIGINS must contain the exact
frontend origin, with comma-separated origins
when multiple environments are needed.

Never expose backend secrets to the frontend.

## Supabase Authentication

Configure the production frontend URL as Site URL.

Add the exact production /auth/confirm redirect URL.

Preserve approved localhost redirect URLs for
development.

Verify email confirmation and password recovery.

## Background Processing

Run article processing as a separate worker.

Do not process unapproved news sources.

Do not run AI processing on every user login.

## Deployment Checklist

- All branches reviewed and integrated
- Database migrations verified
- Backend deployed using HTTPS
- Frontend deployed using HTTPS
- Environment variables configured
- CORS tested
- Authentication and redirects tested
- Preferences and feedback persistence tested
- User account isolation tested
- AI verification tested
- Feed performance measured
- Backup demonstration prepared

## Current Status

Deployment configuration prepared.

Cloud provider selection, actual deployment
and end-to-end cloud testing are pending.