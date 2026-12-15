import assert from "node:assert/strict";
import fs from "node:fs/promises";
import path from "node:path";
import { createRequire } from "node:module";

const [input, output] = process.argv.slice(2);
const require = createRequire(path.join(process.env.OPSMIND_DECK_MODULES, "local-runtime.cjs"));
const JSZip = require("jszip");
const archive = await JSZip.loadAsync(await fs.readFile(input), {checkCRC32: true});
const manifest = "ppt/presentation.xml";
const xml = await archive.file(manifest).async("text");
const fixed = xml.replace(
  /(<p:sldIdLst\b[^>]*>[\s\S]*?<\/p:sldIdLst>)(\s*)(<p:notesMasterIdLst\b[^>]*>[\s\S]*?<\/p:notesMasterIdLst>)/,
  "$3$2$1",
);
assert.notEqual(fixed, xml);
archive.file(manifest, fixed);
await fs.writeFile(output, await archive.generateAsync({type: "nodebuffer", compression: "DEFLATE"}), {flag:"wx"});
console.log("Restored the presentation manifest order.");
