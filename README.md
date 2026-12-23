<div align="center">
  <img src="docs/images/logo.svg" alt="Archive logo" width="110" />
  <h1>Archive</h1>
  <p><strong>Ask the page. Check the page.</strong></p>
</div>

<p align="center">
  <a href="https://github.com/marowyck/archive/actions/workflows/ci.yml"><img alt="CI status" src="https://github.com/marowyck/archive/actions/workflows/ci.yml/badge.svg" /></a>
  <a href="LICENSE"><img alt="Licence: Apache 2.0" src="https://img.shields.io/badge/licence-Apache_2.0-b3a5e6?style=flat-square&labelColor=0b0a10" /></a>
  <img alt="Version 0.1.0" src="https://img.shields.io/badge/version-0.1.0-b3a5e6?style=flat-square&labelColor=0b0a10" />
  <a href="docs/pipeline.md"><img alt="9 file formats" src="https://img.shields.io/badge/formats-9-b3a5e6?style=flat-square&labelColor=0b0a10" /></a>
</p>
<p align="center">
  <a href="docs/search.md"><img alt="Search runs without a key" src="https://img.shields.io/badge/search-no_key_needed-9fd9bd" /></a>
  <a href="docs/answers.md#setting-up-a-model"><img alt="Ollama is optional" src="https://img.shields.io/badge/Ollama-optional-8dbce8" /></a>
  <a href="docs/answers.md#setting-up-a-model"><img alt="Claude is optional" src="https://img.shields.io/badge/Claude-optional-f2b184" /></a>
</p>
<p align="center">
  <a href="#how-to-use">Get started</a> ·
  <a href="docs/architecture.md">Architecture</a> ·
  <a href="docs/answers.md">Answers</a> ·
  <a href="docs/evaluation.md">Evaluation</a> ·
  <a href="docs/api.md">API</a> ·
  <a href="ROADMAP.md">Roadmap</a>
</p>

---

![Archive's landing page, with a map of the passages of six books](docs/images/landing.png)

## What is Archive?

Archive is an open source knowledge management system. Put your documents in it, search them by
meaning and by words, and ask questions. Every sentence of an answer shows the exact words it comes
from, and one click opens the document at that place with the words marked.

It also reads a graph of people, things and ideas, keeps every version of a document, finds what
documents have in common, and measures how good its own search is on *your* files.

It runs on your computer. Search needs no key and sends nothing out.

## Results on real books

Six books in the public domain: Lovelace and Menabrea on the Analytical Engine, Lardner, three by
Babbage, and Boole's *Laws of Thought*. 3,002 passages and 27 questions, on a laptop.

**Search.** Share of the expected words found in the first 5 passages.

| Configuration | Recall | MRR | NDCG |
| --- | ---: | ---: | ---: |
| **Meaning and words (default)** | **0.75** | 0.52 | 0.58 |
| Meaning and words, reranked | 0.71 | **0.58** | **0.62** |
| Meaning only | 0.63 | 0.39 | 0.45 |
| Words only | 0.54 | 0.42 | 0.45 |

**Answers**, by a 2 GB model on a graphics card from 2016. It answered 15 of the 24 questions that
have an answer in the books: 13 right and 2 wrong. For the rest it said that there
was not enough evidence. It also answered 1 of the 3 questions that have none, and that sentence now
gets a warning. A larger model refuses less.

**Speed.** With 50,000 passages in 1,000 documents, a search usually takes 124 ms and each page of
the app loads its data in less than 0.1 s.
[How we measured](docs/evaluation.md#our-measurements).

> **How to read this.** We wrote the questions, and 27 are too few to rank methods in general. The
> numbers support the default settings on these books. Run the same test on yours.

## Why Archive?

### The problem with most answers

- **A source is not a proof.** A link to a 300-page file does not show which words support a
  sentence.
- **Models invent quotations.** They look real, with a page number.
- **Silence is rare.** Without evidence, a model still answers.
- **Search is a black box.** You cannot see why something is first, or what was missed.

### Core design: no quotation, no source

The model has to copy the words it used. Then code, not another model, looks for them in the
document.

| What the code finds | What you see |
| --- | --- |
| The words are there | A numbered citation that opens the document at that place |
| They are not | The quotation is removed, and the sentence is marked as without a source |
| They are, but a name or number of the sentence is not | The sentence, with a warning |
| No quotation is real | Nothing from the answer |
| No passage is relevant | "Not enough evidence", without asking the model |

```mermaid
flowchart LR
  file[File, page<br/>or note] --> text[Text with its place]
  text --> passages[Passages]
  passages --> meaning[By meaning]
  passages --> words[By words]
  question([Question]) --> meaning & words
  meaning & words --> joined[One ranking]
  joined --> model[Language model]
  model --> check[Every quotation<br/>is looked for]
  passages --> check
  check --> answer([Checked answer])
```

**What this proves.** The quoted words are in the document. It does not prove that the sentence is a
fair reading of them, so both are always side by side.

## What you get

| Area | Included |
| --- | --- |
| Documents | PDF, scans with OCR, Word, PowerPoint, Excel, CSV, Markdown, HTML and text, web pages, notes, collections, tags and versions |
| Search | By meaning and by words, filters, and an explanation of each ranking |
| Answers | Conversations over a workspace, a collection or some documents, summaries, export |
| Graph | Entities and relations, each with the sentence that states it |
| Discovery | Subjects, related documents, possible contradictions, changes between versions |
| Quality | Your questions, 11 measures, and a comparison of configurations |
| Teams | Workspaces with owners, editors and viewers, and invitations by link |

| | |
| --- | --- |
| ![An answer with its citations](docs/images/chat.png) | ![A PDF with the cited words marked](docs/images/reader.png) |
| ![The knowledge graph](docs/images/graph.png) | ![A comparison of configurations](docs/images/quality.png) |

## How to use

You need Docker with Compose 2.24 or newer, on x86-64, with 6 GB of memory.

**1. Start it**

```bash
git clone https://github.com/marowyck/archive
cd archive
./scripts/setup.sh           # creates .env with random secrets
docker compose up --build
```

**2. Add documents**

Open <http://localhost:3000>, create an account and a workspace, and drop your files in the library.

**3. Add a language model, if you want answers**

Search works without one. Answers, the graph and contradictions need a model on your computer:

```bash
docker compose --profile ollama up -d
docker compose exec ollama ollama pull granite4:micro   # 2.1 GB
```

or Claude, with a key. Both are explained in [Answers](docs/answers.md#setting-up-a-model), and
servers, backup and every setting in [Installation](docs/installation.md).

## Documentation

- [Installation](docs/installation.md): settings, providers, servers and backup
- [Architecture](docs/architecture.md): containers, data and [decisions](docs/adr)
- [Processing pipeline](docs/pipeline.md): what happens to a file
- [Search](docs/search.md): how passages are cut, found and ranked
- [Answers](docs/answers.md): how each sentence is checked
- [Knowledge graph](docs/graph.md): how relations are read, and what they prove
- [Discovery](docs/discovery.md): subjects, related documents and contradictions
- [Evaluation](docs/evaluation.md): what is measured, and our results
- [API](docs/api.md): endpoints and authentication
- [Security policy](SECURITY.md): what is protected, and known limits

## Limits worth knowing

- A small local model misreads some sentences, mostly in the graph, and is not able to find real
  contradictions. The words it read are always shown, so you can tell.
- Formulas in PDF files become plain text and lose their layout.
- OCR reads English and Portuguese. Other languages need a change in the image.
- The Claude provider was tested against a stand-in, not yet against the real service.
- There is no sign-in with other services, and no API tokens yet.

## Contributing

Bug reports and ideas are welcome. [CONTRIBUTING.md](CONTRIBUTING.md) explains the setup and the
checks. Report vulnerabilities in private, as described in [SECURITY.md](SECURITY.md).

## Licence

[Apache 2.0](LICENSE). The components in `apps/web/src/components/reactbits` come from
[React Bits](https://reactbits.dev) and keep their own licence. See [NOTICE](NOTICE).
