<div align="center">
  <img src="docs/images/logo.svg" alt="Archive logo" width="96" />
  <h1>Archive</h1>
  <p><strong>Ask the page. Check the page.</strong></p>
</div>

Archive is an open source knowledge management system: a place for documents, and a way to ask
them questions and check every answer at its source.

**It is in development.** Document processing, collections, notes, the reader and search work today. The [roadmap](ROADMAP.md) says what comes next, and [Processing pipeline](docs/pipeline.md)
explains what happens to a file, and [Search](docs/search.md) how passages are found.

## Run it

You need Docker with Compose 2.24 or newer, on x86-64.

```bash
git clone https://github.com/marowyck/archive
cd archive
./scripts/setup.sh           # creates .env with random secrets
docker compose up --build
```

Open <http://localhost:3000> and create an account.

## Licence

[Apache 2.0](LICENSE). The components in `apps/web/src/components/reactbits` come from
[React Bits](https://reactbits.dev) and keep their own licence. See [NOTICE](NOTICE).
