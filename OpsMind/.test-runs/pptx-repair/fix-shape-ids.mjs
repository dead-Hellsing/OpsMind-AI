import assert from "node:assert/strict";
import fs from "node:fs/promises";
import path from "node:path";
import { createRequire } from "node:module";

const [sourcePath, outputPath] = process.argv.slice(2);
const require = createRequire(path.join(process.env.OPSMIND_DECK_MODULES, "local-runtime.cjs"));
const JSZip = require("jszip");
const archive = await JSZip.loadAsync(await fs.readFile(sourcePath), {checkCRC32: true});
const slideNames = Object.keys(archive.files).filter(name => /^ppt\/slides\/slide\d+\.xml$/.test(name));
const shapeId = /(<p:cNvPr\b[^>]*?\bid=")(\d+)(")/g;
let changedSlides = 0;
let fixedIds = 0;

for (const slideName of slideNames) {
  const xml = await archive.file(slideName).async("text");
  const ids = [...xml.matchAll(shapeId)].map(match => Number(match[2]));
  if (new Set(ids).size === ids.length) continue;
  assert(!/\bspid=|<a:(?:stCxn|endCxn)\b/.test(xml), `Check shape links in ${slideName} before renumbering`);

  const used = new Set();
  let nextId = Math.max(...ids) + 1;
  const updated = xml.replace(shapeId, (match, before, value, after) => {
    const id = Number(value);
    if (used.has(id)) {
      fixedIds += 1;
      return before + nextId++ + after;
    }
    used.add(id);
    return match;
  });
  archive.file(slideName, updated);
  changedSlides += 1;
}

assert.equal(slideNames.length, 17);
assert.equal(changedSlides, 11);
assert.equal(fixedIds, 12);
await fs.writeFile(outputPath, await archive.generateAsync({type: "nodebuffer", compression: "DEFLATE"}), {flag:"wx"});
console.log(`Corrected ${fixedIds} duplicated identifiers across ${changedSlides} slides.`);
