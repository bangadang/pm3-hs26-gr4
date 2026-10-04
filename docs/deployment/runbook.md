# Deployment Runbook

Short "how do I do X in production" cheatsheet. Deeper context lives in [plan.md](plan.md).

## Reload production data

Pull a fresh Overpass export, then push it to Atlas from any dev machine. Full query lives in [plan.md](plan.md#phase-c-initial-data-load); the short version covers drinking_water + water_point + restaurant + cafe + pub + biergarten + shop=supermarket in the Switzerland bbox. To add new amenity types, edit `backend/data_loader.py` (`ACCEPTED_TAGS`) and the Overpass query together.

```bash
uv run --project backend/app python -m backend.scripts.import_data \
  data/osm-output.json \
  --uri "<atlas connection string>" \
  --database osm
```

The importer uses `bulk_write` + upsert by `osm_id`, so re-running is safe and takes ~30 seconds.

## Rotate `SECRET_KEY`

Render Dashboard → service → Environment → `SECRET_KEY` → Regenerate → Save.
Render redeploys automatically. All existing Flask sessions become invalid (users would need to re-authenticate — doesn't matter today since there's no login).

## Rotate the Atlas user password

1. Atlas → Database Access → Edit `osm-app` → Edit Password → Autogenerate → Save.
2. Build the new connection string.
3. Render Dashboard → service → Environment → update `MONGO_URI` → Save.
4. Render redeploys automatically.
5. Update the team secrets note.

## Check logs

- **App logs**: Render Dashboard → service → Logs tab (live tail; `grep`-able).
- **Database metrics**: Atlas → cluster → Metrics tab (connection count, ops/sec, storage).

## Redeploy without a code change

Render Dashboard → service → Manual Deploy → **Clear build cache & deploy**.

Useful if a base image / dependency pulls a new version and you want a fresh container.

## Roll back a bad deploy

```bash
# locally, from main
git revert <bad-commit-sha>
git push origin main
```

Render auto-deploys the revert commit. No special rollback UI needed.

## Tighten / change `CORS_ORIGINS`

Render Dashboard → Environment → `CORS_ORIGINS` → set to a comma-separated list (e.g. `https://osm-drinking-water.onrender.com,https://custom-domain.ch`) → Save. Auto-redeploys.

## When the service won't start

Common causes (check Render logs):
- `RuntimeError: SECRET_KEY is not set` — the env var was removed; re-generate via Dashboard.
- `ServerSelectionTimeoutError` — `MONGO_URI` is wrong or Atlas user password was rotated without updating Render.
- `TemplateNotFound: index.html` — the Dockerfile's `COPY frontend` step didn't run; check that `dockerContext: .` is still set in `render.yaml`.
