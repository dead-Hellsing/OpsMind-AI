import fs from "node:fs/promises";
import path from "node:path";
import { createHash } from "node:crypto";
import { pathToFileURL } from "node:url";

const workspaceDir = process.cwd();
const work = path.join(workspaceDir,".test-runs","pptx-repair");
const source = path.join(workspaceDir,"OpsMind_AI_DEPI_Final_Enhanced.pptx");
const candidatePath = path.join(work,"native-repair-validated-candidate.pptx");
const finalPath = path.join(workspaceDir,"output","OpsMind_AI_DEPI_Final_Enhanced_Repaired.pptx");
const helpers = path.join(process.env.OPSMIND_PRESENTATION_SKILL,"container_tools");
const { finalizePresentation } = await import(pathToFileURL(path.join(helpers,"artifact_tool_utils.mjs")).href);
const referenceSha256 = createHash("sha256").update(await fs.readFile(source)).digest("hex");
try {
  await finalizePresentation({
    workspaceDir, candidatePath, finalPath, sourcePresentationPath: source,
    pythonExecutable: process.env.RUNTIME_PYTHON,
    integrityValidatorPath: path.join(helpers,"inspect_presentation_package_integrity.py"),
    layoutValidatorPath: path.join(helpers,"inspect_presentation_layout_geometry.py"),
    layoutArgs: ["--cover-role","preserve","--expected-slide-size-emu","12192000,6858000"],
    requestedSlideCount: 17,
    fontPolicy: {basis:"reference",families:["Arial"],referencePath:source,referenceSha256},
    verifyArtifactToolImport: true,
    receiptPath: path.join(work,"repair-validation.json"),
  });
  console.log(finalPath);
} catch (error) {
  console.error(error.message);
  process.exitCode = 1;
}

