# Backend tests

Integration tests use [testcontainers](https://testcontainers-python.readthedocs.io/)
to spin up an ephemeral MongoDB container. Docker must be reachable.

## Run

```bash
uv run --project backend/app pytest
```

## First-run speedup

Enable container reuse so the MongoDB container stays alive between `pytest`
invocations (one slow boot, then instant reuses):

```bash
echo "testcontainers.reuse.enable=true" >> ~/.testcontainers.properties
```

## WSL / Docker Desktop

If the fixture skips with "Docker not reachable", enable Docker Desktop's WSL
integration (Settings → Resources → WSL Integration), then reopen your shell.
If you use rootless or custom Docker, export `DOCKER_HOST`:

```bash
export DOCKER_HOST=unix:///var/run/docker.sock
```

## Running only fast tests

Tests that require Docker/MongoDB are marked `@pytest.mark.integration`. To
skip them:

```bash
uv run --project backend/app pytest -m "not integration"
```
