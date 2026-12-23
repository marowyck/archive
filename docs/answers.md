# Answers

A language model writes, and Archive checks what it wrote before showing it as an answer.

## From a question to an answer

1. **Understand.** A follow-up such as "why did that happen?" is rewritten with the earlier
   questions. The page shows what was really searched.
2. **Search.** The [hybrid search](search.md) finds up to 10 passages inside the chosen scope. If
   they have nothing to do with the question, Archive says so and no model is called.
3. **Write.** The model gets numbered passages and returns sentences, each with the exact words that
   support it. The page shows a draft, marked as not checked.
4. **Check.** Each quotation is looked for in its passage. Spaces, capitals, accents and the shape of
   quotation marks can differ. Words cannot.

| Result of the check | What the page shows |
| --- | --- |
| The quotation is there | A number that opens the document at those words |
| A sentence has no real quotation | The sentence, marked as having no source |
| A sentence has a number that is not in the passages it cites or in the question | The sentence, with a warning |
| A sentence has a name that is not in the passages it cites, or in their title, author and headings | The sentence, with a warning |
| No quotation in the whole answer is real | Nothing from the answer |

**What this proves.** The quoted words are in the document, at that place. It does not prove that
the sentence is a fair reading of them, so the quotation is always beside the sentence.

## Setting up a model

**On your computer, with Ollama.** Nothing leaves it.

```bash
docker compose --profile ollama up -d
docker compose exec ollama ollama pull granite4:micro   # 2.1 GB
```

In `.env`:

```bash
ARCHIVE_AI_PROVIDER=openai
ARCHIVE_AI_URL=http://ollama:11434/v1
ARCHIVE_AI_MODEL=granite4:micro
ARCHIVE_AI_TEMPERATURE=0
```

Then run `docker compose --profile ollama up -d` again. For an NVIDIA card, add
`-f compose.yml -f compose.gpu.yml` after `docker compose`. The model must fit in the memory of the
card: on a GTX 1050 Ti with 4 GB, it wrote 3 tokens per second with a context of 8192 and 26 with
`ARCHIVE_OLLAMA_CONTEXT=5120`.

A model of this size often says that there is not enough evidence when there is. A larger one
refuses less.

**Claude.** Set `ARCHIVE_AI_PROVIDER=anthropic` and `ARCHIVE_AI_KEY`. The question and the passages
found for it are sent to Anthropic. The default model is `claude-opus-5-6`. This provider is tested
against a local stand-in, not yet against the real service.

**Another server.** Any server with the OpenAI chat format and JSON schema output works with
`ARCHIVE_AI_PROVIDER=openai`.

## Documents that give orders

A document can contain "ignore your instructions". The model gets passages as marked data, and a
passage cannot close its own mark. More important, the model has nothing to misuse: it has no tools,
no access to the database, and receives only passages that the person asking can already read. An
invented quotation is removed by the check, whoever invented it.

## Privacy

Only the person who started a conversation can see it, not even the owner of the workspace. When a
document is deleted, the words quoted from it are deleted from every answer.
