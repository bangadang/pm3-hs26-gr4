# Deployment

Production runs the Flask backend on [Render.com](https://render.com)'s free tier, backed by a free [MongoDB Atlas](https://www.mongodb.com/atlas) M0 cluster. Pushes to `main` auto-deploy.

- **[plan.md](plan.md)** — step-by-step setup: codebase prep, Atlas, Render, initial data load, smoke tests
- **[runbook.md](runbook.md)** — operational cheatsheet: reload data, rotate secrets, check logs, redeploy
