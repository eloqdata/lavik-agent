import { isDeepStrictEqual } from "node:util";
import { hash, readJson, readText } from "../content/repository";
import { manualClients } from "../manual/repository";
import type { DisplayExamples } from "./examples";
import { documentationReviewFiles } from "./publication";
import { releases } from "./versions";

export const examplesFile = "content/docs/0.8.0/examples.json";
export const verificationFile = "evidence/docs/0.8.0/verification.json";

/** Bind the native run to its test inputs even after its Actions artifact expires. */
export function verificationInputsHash() {
  const files = documentationReviewFiles("0.8.0").filter(
    (file) =>
      file.startsWith("verification/") ||
      file.startsWith("scripts/verify-080-") ||
      file === "evidence/docs/0.8.0/source-inventory.json" ||
      ["release", "downloads", "catalog"].some(
        (name) => file === "content/docs/0.8.0/" + name + ".json",
      ),
  );
  return hash(
    JSON.stringify(files.map((file) => [file, hash(readText(file))])),
  );
}

export function verificationErrors(examples: DisplayExamples, names: string[]) {
  const proof = readJson(verificationFile) as {
    runId: number;
    artifactSha256: string;
    sourceCommit: string;
    inputsSha256: string;
    examplesSha256: string;
  };
  const errors: string[] = [];
  if (
    !Number.isSafeInteger(proof.runId) ||
    proof.runId <= 0 ||
    !/^[a-f0-9]{64}$/.test(proof.artifactSha256) ||
    proof.sourceCommit !== releases["0.8.0"].commit ||
    proof.inputsSha256 !== verificationInputsHash()
  )
    errors.push("Native verification inputs changed");
  if (proof.examplesSha256 !== hash(readText(examplesFile)))
    errors.push("Displayed examples differ from the verified results");
  if (
    !isDeepStrictEqual(
      examples.commands.map((c) => c.name).sort(),
      [...names].sort(),
    ) ||
    examples.commands.some((c) => !c.transcript?.trim()) ||
    !isDeepStrictEqual(
      examples.clients.map((c) => c.id).sort(),
      manualClients()
        .map((c) => c.id)
        .sort(),
    ) ||
    examples.clients.some((c) => c.status !== "passed" || !c.checks.length) ||
    !isDeepStrictEqual(examples.shutdownProbes.map((p) => p.id).sort(), [
      "ioredis",
      "iovalkey",
    ])
  )
    errors.push("Missing or incomplete public examples");
  return errors;
}
