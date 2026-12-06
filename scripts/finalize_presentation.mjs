import fs from "node:fs/promises";
import path from "node:path";
import { pathToFileURL } from "node:url";

const ROOT = "/Users/dainguyen/AI_lab/du-an";
const SKILL_DIR = "/Users/dainguyen/.codex/plugins/cache/openai-primary-runtime/presentations/26.1203.11240/skills/presentations";
const PYTHON = "/Users/dainguyen/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3";
const stagingDir = path.join(ROOT, ".codex-build", "slides", "finalizer");
const candidatePath = path.join(ROOT, ".codex-build", "slides", "M43_Presentation_Draft.pptx");
const finalPath = path.join(ROOT, "deliverables", "M43_Presentation.pptx");
const receiptPath = path.join(stagingDir, "M43_Presentation.validation.json");

const { finalizePresentation } = await import(pathToFileURL(
  path.join(SKILL_DIR, "container_tools", "artifact_tool_utils.mjs")
).href);

await fs.mkdir(stagingDir, { recursive: true });
await fs.mkdir(path.dirname(finalPath), { recursive: true });
await fs.rm(finalPath, { force: true });
await fs.rm(receiptPath, { force: true });

const result = await finalizePresentation({
  explicitTotalSlideCount: 10,
  requiredNativeTableOwnerSlides: [],
  requiredNativeChartOwnerSlides: [7],
  workspaceDir: ROOT,
  candidatePath,
  finalPath,
  pythonExecutable: PYTHON,
  integrityValidatorPath: path.join(SKILL_DIR, "container_tools", "inspect_presentation_package_integrity.py"),
  layoutValidatorPath: path.join(SKILL_DIR, "container_tools", "inspect_presentation_layout_geometry.py"),
  layoutArgs: [
    "--expected-slide-size-emu", "12192000,6858000",
    "--validate-bullet-geometry",
    "--cover-role", "cover",
  ],
  requiredNativeTableOwnerSlides: [],
  fontPolicy: { basis: "design", families: ["Arial"] },
  materializeLiteralChartWorkbooks: true,
  verifyArtifactToolImport: true,
  receiptPath,
});

console.log(JSON.stringify(result, null, 2));
