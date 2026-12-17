// Generates frontend/src/contract/ww.v1.ts from ww.v1.schema.json.
// With --check, fails if the committed file is out of date.
import { readFileSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";

const require = createRequire(new URL("../frontend/package.json", import.meta.url));
const { compile } = require("json-schema-to-typescript");

const source = new URL("./ww.v1.schema.json", import.meta.url);
const target = new URL("../frontend/src/contract/ww.v1.ts", import.meta.url);

const output = await compile(JSON.parse(readFileSync(source, "utf8")), "WinterWayContract", {
  additionalProperties: false,
  unreachableDefinitions: true,
  bannerComment:
    "/* Generated from contracts/ww.v1.schema.json. Do not edit; run `npm run generate`. */",
});

if (process.argv.includes("--check")) {
  const current = readFileSync(target, "utf8").replaceAll("\r\n", "\n");
  if (current !== output) {
    console.error("Generated types are out of date. Run `npm run generate`.");
    process.exit(1);
  }
  console.log("Generated types match the schema.");
} else {
  writeFileSync(target, output);
  console.log("Wrote frontend/src/contract/ww.v1.ts");
}
