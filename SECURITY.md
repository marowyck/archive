# Security policy

## Reporting a vulnerability

Use **Report a vulnerability** in the Security tab of
[this repository](https://github.com/marowyck/archive/security). Please do not open a public issue.
Include the version or commit, the steps and the impact. Only the latest commit on `main` gets
fixes.

## What Archive assumes

Every document is hostile. The people who run the server and hold `.env` are trusted.

| Threat | Protection |
| --- | --- |
| Another workspace's data | Every request checks membership. A workspace you are not in answers 404, the same as one that does not exist. |
| A member doing more than allowed | Three roles, checked on the server for each request. |
| A leaked invitation | It works once, expires, can be revoked, and only its hash is stored. |
| Stolen database | Passwords use Argon2id. Session tokens are hashed. |
| Cross-site requests and scripts | SameSite cookie, CSRF token and Content-Security-Policy. |
| Guessing passwords | Limits per account and per address. Visitors cannot choose the address that is counted. |
| A hostile file | The type comes from the content. Extraction runs in a separate process with memory and time limits. Macros, encrypted files and zip bombs are refused. |
| A web page that points inside the network | Only public addresses, checked after DNS and at each redirect. |
| Scripts in a document | HTML is reduced to text. Originals are never shown as HTML from the same site. |
| A shared file link | Links are signed, expire, and work for one file. |

## Known limits

- `script-src` allows inline scripts, which Next.js needs for static pages.
