# SafeNews

**One story, different ways to read it.** A Hebrew news reader that lets people adjust how sensitive details are presented and inspect what changed.

[Open SafeNews](https://safenews-hackathon.onrender.com/) · Built for BeSafe #4 by QueenB and AppsFlyer

## Try it in a minute

1. Sign in and set all three sensitivities to zero. Open an article and read its headline.
2. Raise one relevant sensitivity and reopen the same story.
3. Expand **מה השתנה בכתבה?** to see which parts were rephrased or hidden.

In our hackathon walkthrough, changing the violence sensitivity from 0 to 8 changed the headline, rephrased two sentences and hid one scene description. The injury count remained in the headline. The live feed and available versions can change.

## How it works

| Stage | What happens |
| --- | --- |
| Background processing | A scheduled GitHub Actions workflow retrieves news items. The processing pipeline uses the OpenAI API to analyze eligible text and prepare alternative wording. |
| Personalization | Python applies reader preferences for war and security, sexual harm and violence, and body image. The available actions are keep, rewrite and hide. |
| Verification | Structural checks flag changes to protected details such as numbers. Semantic checks assess meaning and attribution. Prepared results can be reused across requests. |
| Reading | React, TypeScript and Vite provide a right-to-left interface. A FastAPI backend connects the reader to Supabase Auth and PostgreSQL. |
| Feedback | Readers can rate the adaptation. Automatic preference learning is opt-in. |

The application is packaged with Docker for deployment on Render. Background processing lets readers request prepared versions without waiting for a new model response on every visit.

## Development

Use a separate Supabase development project. Review [the database setup](backend/database/README.md) before applying any migration. Never run integration tests against production data.

From the repository root with Node.js, npm and Python 3.11 installed, check the frontend with

```sh
npm --prefix frontend ci
npm --prefix frontend run lint
npm --prefix frontend run build
```

For Python, create a virtual environment and follow the dependency installation in the [Dockerfile](Dockerfile). With the project dependencies, pytest and httpx installed, run these focused tests from the repository root.

```sh
python -m pytest -q backend/algorithm/test_decision.py backend/algorithm/test_personalization.py backend/feedback/test_learning.py
```

| Environment | Variables |
| --- | --- |
| Browser build | `VITE_SUPABASE_URL`, `VITE_SUPABASE_PUBLISHABLE_KEY`, `VITE_API_URL` |
| Server | `SUPABASE_URL`, `SUPABASE_SECRET_KEY` |
| Background processing | `SUPABASE_URL`, `SUPABASE_SECRET_KEY`, `OPENAI_API_KEY` |

Treat every Vite variable as public. Keep server credentials in local untracked environment files or the deployment platform's secret store. See the [worker configuration](.github/workflows/safenews_worker.yml) for the scheduled job.

## Limitations

Automated checks can miss errors. A rewrite can lose context, and a reader may still encounter distressing details. Consult the original reporting for full context. The prototype is not a medical or emergency information service.

## Hackathon team

Efrat Katz · Gali Kroyter · Leanne Sharoni
