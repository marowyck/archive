# Installation

## Requirements

Docker with Compose 2.24 or newer, on x86-64, with 6 GB of memory. A language model on the same
computer needs more: 2 GB for the smallest one we tried.

## Start

```bash
git clone https://github.com/marowyck/archive
cd archive
./scripts/setup.sh           # creates .env with random secrets
docker compose up --build
```

Open <http://localhost:3000> and create an account. On Windows, run the script in Git Bash or WSL.

Everything except answers, the graph and contradictions works now. To add a language model, see
[Answers](answers.md#setting-up-a-model).

## Settings

All of them live in `.env`. [`.env.example`](../.env.example) explains each one.

| Variable | Default | Meaning |
| --- | --- | --- |
| `ARCHIVE_SECRET_KEY`, `POSTGRES_PASSWORD`, `S3_SECRET_KEY` | required | Secrets, made by the script |
| `ARCHIVE_PUBLIC_URL` | `http://localhost:3000` | Address people open. With `https://`, cookies are marked secure |
| `ARCHIVE_PORT` | `3000` | Local port |
| `ARCHIVE_ALLOW_REGISTRATION` | `true` | Set to `false` after creating your accounts |
| `ARCHIVE_PROXIES_IN_FRONT` | `0` | Reverse proxies in front. Needed for correct rate limits |
| `ARCHIVE_OCR_LANGUAGES` | `eng+por` | Languages of scanned pages. Empty turns OCR off |
| `ARCHIVE_EMBEDDING_*` | model in the image | Where vectors are made |
| `ARCHIVE_RERANK_*` | off | [A second reading](search.md#a-second-reading) |
| `ARCHIVE_AI_*` | off | [The model that answers](answers.md#setting-up-a-model) |

## Providers

| Job | In the image | Other servers | What they receive |
| --- | --- | --- | --- |
| Vectors | multilingual-e5-small | OpenAI format | The text of every passage |
| Reranking | mmarco-mMiniLMv2-L12 | Cohere and Jina format | The question and 12 passages |
| Answers, graph | none | Anthropic, or OpenAI format such as Ollama | The question or task, and the passages for it |
| OCR | Tesseract | none | |

The Anthropic provider and the remote reranker are tested against local stand-ins, not against the
real services.

## On a server

Archive listens only on `127.0.0.1`. Put a reverse proxy with HTTPS in front, set
`ARCHIVE_PUBLIC_URL` to the public address and `ARCHIVE_PROXIES_IN_FRONT=1`. The proxy must add the
visitor to `X-Forwarded-For`, accept bodies of 100 MB and not buffer responses, or answers will not
appear while they are written.

## Backup

Two things hold your data: the database and the files. `.env` has the secrets.

```bash
docker compose exec postgres pg_dump -U archive -Fc archive > archive.dump
docker compose stop storage
docker run --rm -v archive_storage:/data:ro -v "$PWD":/backup alpine tar czf /backup/files.tar.gz -C /data .
docker compose start storage
```

## Update

```bash
git pull
docker compose up --build --detach
```

The database is changed to the new version when it starts. Make a backup first.
