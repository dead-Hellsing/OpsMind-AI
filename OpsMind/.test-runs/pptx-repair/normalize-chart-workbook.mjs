import assert from "node:assert/strict";
import fs from "node:fs/promises";
import path from "node:path";
import { createRequire } from "node:module";

const [input, output] = process.argv.slice(2);
const require = createRequire(path.join(process.env.RUNTIME_NODE_MODULES,"local-runtime.cjs"));
const JSZip = require("jszip");
const deck = await JSZip.loadAsync(await fs.readFile(input));
const workbookName = "ppt/embeddings/Microsoft_Excel_Worksheet.xlsx";
const workbook = await JSZip.loadAsync(await deck.file(workbookName).async("nodebuffer"));
const stylePart = "xl/styles.xml";
const oldStyles = await workbook.file(stylePart).async("text");
assert(!oldStyles.includes("<cellXfs"));
assert(oldStyles.includes('<fonts count="4">') && oldStyles.includes('</borders><dxfs'));
const defaultXf = '<xf numFmtId="0" fontId="4" fillId="0" borderId="0" applyFont="1"';
const styles = oldStyles.replace('<fonts count="4">','<fonts count="5">')
    .replace('</fonts>','<font><sz val="10"/><color indexed="8"/><name val="Arial"/></font></fonts>')
    .replace('</borders>', '</borders>' +
      '<cellStyleXfs count="1">' + defaultXf + '/></cellStyleXfs>' +
      '<cellXfs count="1">' + defaultXf + ' xfId="0"/></cellXfs>' +
      '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>');
workbook.file(stylePart, styles);
deck.file(workbookName, await workbook.generateAsync({type:"nodebuffer", compression:"DEFLATE"}));
await fs.writeFile(output, await deck.generateAsync({type:"nodebuffer",compression:"DEFLATE"}),{flag:"wx"});
console.log("Set an explicit worksheet font without changing values, formulas, or slide XML.");
