# Processing pipeline

A file or web page becomes a **document**. Each upload of new content is a **version**, and a
version never changes after it is processed.

| Step | What it does | When it is skipped |
| --- | --- | --- |
| `fetch` | Downloads the web page | Files and notes |
| `store` | Checks the real type and saves the original under its SHA-256 | Never |
| `extract` | Reads the text into blocks: headings, paragraphs, lists, tables, code, quotes, references | Never |
| `ocr` | Reads pages that are images | The file already has text |
| `normalize` | Cleans Unicode, spaces and hyphens at line ends | Never |
| `metadata` | Finds title, author, date, language, DOI and ISBN | Never |
| `chunk` | Splits the text into passages | Never |
| `embed` | Makes a vector for each passage whose text is new | Never |
| `index` | Checks that every passage can be found | Never |

Each step has its own row with state, duration, attempts and error. If a worker stops, the next one
continues after the last finished step. Processing the same version twice gives the same rows, not
copies.

## Where a passage is

Archive only reports a location that the format has.

| Format | Location |
| --- | --- |
| PDF, image | Page and position of each line |
| PowerPoint | Slide, and whether it is in the speaker notes |
| Excel | Sheet and rows |
| CSV | Rows |
| Word, Markdown, HTML, text | Section headings. These files have no fixed pages, so none is shown |

## Safety

Extraction runs in a separate process with limits on memory and time. A damaged or hostile file
stops that process, not the worker. The type comes from the content, not the name. Macros, encrypted
files and archives that expand too much are refused.

A web page is downloaded only from public addresses. The address is checked after DNS and again at
each redirect, and the connection goes to the address that was checked.
