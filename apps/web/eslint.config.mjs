import { defineConfig, globalIgnores } from "eslint/config";
import nextVitals from "eslint-config-next/core-web-vitals";
import nextTs from "eslint-config-next/typescript";

const eslintConfig = defineConfig([
  ...nextVitals,
  ...nextTs,
  // Override default ignores of eslint-config-next.
  globalIgnores([
    // Default ignores of eslint-config-next:
    ".next/**",
    "out/**",
    "build/**",
    "next-env.d.ts",
    // Loaded by Node before the server, so it cannot be a module.
    "forwarded.cjs",
    // Vendored from React Bits and kept as published.
    "src/components/reactbits/**",
  ]),
]);

export default eslintConfig;
