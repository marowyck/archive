# Contributing

## Set up

You need Python 3.12, Node 24, pnpm 10 and Docker.

```sh
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install ruff
(cd apps/web && pnpm install)
./scripts/setup.sh
docker compose -f compose.yml -f compose.dev.yml up --build -d
(cd apps/web && ARCHIVE_API_URL=http://localhost:8010 pnpm dev --port 3100)
```

## Checks

CI runs these, and they have to pass.

```sh
ruff check apps packages scripts && ruff format --check apps packages scripts
docker compose -f compose.test.yml run --rm test
docker compose -f compose.test.yml run --rm --no-deps --workdir /app/packages/engine test python -m pytest -q -p no:cacheprovider
(cd apps/web && pnpm lint && pnpm typecheck && pnpm test)
(cd apps/web && pnpm exec playwright install chromium && pnpm e2e)   # needs the system running
```

The browser tests open <http://localhost:3200>. Set `ARCHIVE_URL` for another address,
and `ARCHIVE_E2E_MODEL=1` when a language model is set up.

## Ground rules

- Never show a citation, page or number that the system did not find or compute. An unknown value
  is "n/a".
- Never commit anything shaped like a credential.
- Commits follow [Conventional Commits](https://www.conventionalcommits.org).
- Contributions are licensed under Apache 2.0.
