/** Fonts, character maps and decoders that PDF.js loads while running. */
import { cpSync, mkdirSync } from "node:fs";
import { createRequire } from "node:module";
import path from "node:path";

const source = path.dirname(createRequire(import.meta.url).resolve("pdfjs-dist/package.json"));
mkdirSync("public/pdfjs", { recursive: true });
for (const folder of ["cmaps", "standard_fonts", "wasm", "iccs"]) cpSync(path.join(source, folder), `public/pdfjs/${folder}`, { recursive: true });
