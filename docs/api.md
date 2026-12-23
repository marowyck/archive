# API

Base address: `/api/v1`. The full schema is generated from the code, at `/api/openapi.json` on a
running server.

## Authentication

`POST /auth/login` sets a session cookie. Every request that writes also needs the header
`X-CSRF-Token`, with the value returned by `GET /auth/me`. There are no API tokens yet.

Errors have the form `{"detail": "text for people"}`. A workspace you are not in answers 404, the
same as one that does not exist. A rate limit answers 429 with `Retry-After`.

## Accounts and workspaces

| Method and path | Purpose |
| --- | --- |
| `POST /auth/register`, `/auth/login`, `/auth/logout` | Account and session |
| `GET`, `PATCH /auth/me` | Profile and CSRF token |
| `POST /auth/password`, `/auth/delete-account` | Password and account removal |
| `GET`, `POST /workspaces`, `GET`, `PATCH`, `DELETE /workspaces/{id}` | Workspaces |
| `GET /workspaces/{id}/members`, `PATCH`, `DELETE .../{user}` | Members and roles |
| `GET`, `POST /workspaces/{id}/invitations`, `DELETE .../{invitation}` | Invitations |
| `POST /invitations/{token}/accept` | Join |

The paths below start with `/workspaces/{id}`.

## Documents

| Method and path | Purpose |
| --- | --- |
| `GET /documents`, `/facets` | List with filters, and the values to filter by |
| `POST /documents/upload`, `/documents/web` | Add a file or a web page |
| `GET`, `PATCH`, `DELETE /documents/{id}` | Read, change details, remove |
| `POST /documents/{id}/upload`, `/refresh` | New version |
| `GET /versions/{id}`, `/blocks`, `/chunks` | Steps, extracted text and passages |
| `POST /versions/{id}/link` | Signed address of the original, valid for five minutes |
| `POST /versions/{id}/retry`, `/reprocess` | Run again |
| `POST`, `PUT`, `GET /notes` | Notes |
| `GET`, `POST /collections`, `PATCH`, `DELETE .../{id}` | Collections |
| `GET /queue` | What is being processed |

## Search and answers

| Method and path | Purpose |
| --- | --- |
| `POST /search` | Search, with the ranks of each result |
| `GET`, `PUT /index`, `POST /index/rebuild` | How passages are cut |
| `GET`, `POST /conversations`, `GET`, `PATCH`, `DELETE .../{id}` | Conversations |
| `POST /conversations/{id}/ask` | Ask. The answer arrives as server-sent events |
| `POST /answers/{id}/again`, `/stop`, `PUT .../feedback` | One answer |
| `POST /documents/{id}/summary` | Summary with citations |
| `GET /conversations/{id}/export` | Markdown or JSON |

## Graph, discovery and quality

| Method and path | Purpose |
| --- | --- |
| `GET /graph`, `/graph/status`, `POST /graph/build`, `/graph/stop` | Graph and its reading |
| `GET /entities`, `/entities/{id}`, `/relations/{id}` | Details and evidence |
| `PATCH /entities/{id}`, `POST .../merge` | Corrections |
| `GET /topics`, `/recurring`, `/documents/{id}/related` | Discovery |
| `GET`, `POST /contradictions`, `POST .../{id}/dismiss` | Possible contradictions |
| `GET /versions/{id}/compare/{other}` | Differences between versions |
| `GET`, `POST /datasets`, `/datasets/{id}/cases`, `/datasets/{id}/evaluations` | Questions and runs |
| `GET /analytics?days=30`, `/searches`, `/searches/{id}` | Usage, and the trace of a search |

The words of a question are only returned to the person who asked it.
