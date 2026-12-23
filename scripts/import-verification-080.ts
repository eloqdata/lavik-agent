// Only an explicit import changes the public examples. CI and regular builds
// never require access to private or expired Actions artifacts.
import fs from "node:fs";
import { pathToFileURL } from "node:url";
import { execFileSync } from "node:child_process";
import { z } from "zod";
import { hash, readText } from "../packages/content/repository.ts";
import { validateExecution } from "../packages/docs/gate.ts";
import { stableCatalog, stableReleaseFor } from "../packages/docs/stable.ts";
import {
  examplesFile,
  verificationFile,
  verificationInputsHash,
} from "../packages/docs/verification.ts";
import { caseSchema } from "../packages/manual/repository.ts";

export function selectVerificationArtifact(
  artifacts: {
    name: string;
    id: number;
    expired: boolean;
    digest: string;
    workflow_run: { head_sha: string };
  }[],
  sha: string,
) {
  const matches = artifacts.filter((a) => a.name === "verified-docs");
  const [entry] = matches;
  if (
    matches.length !== 1 ||
    entry.expired ||
    entry.workflow_run.head_sha !== sha
  )
    throw new Error(
      "No matching verified-docs artifact. Run native verification again.",
    );
  return entry;
}

/** Recheck the full artifact during independent review without publishing raw data. */
export function importVerification(runId: number, check: boolean) {
  if (!Number.isSafeInteger(runId) || runId <= 0)
    throw new Error("Pass a successful native verification run ID");
  const version = "0.8.0";
  const cache = ".cache/release-0.8.0";
  const root = "repos/eloqdata/lavik-agent/actions";
  const api = (endpoint: string) =>
    execFileSync("gh", ["api", root + endpoint]);
  const inputsSha256 = verificationInputsHash();
  const run = JSON.parse(api("/runs/" + runId).toString());
  if (
    run.path !== ".github/workflows/verify-docs-080.yml" ||
    run.conclusion !== "success" ||
    run.head_repository?.full_name !== "eloqdata/lavik-agent"
  )
    throw new Error("Expected a successful native Lavik verification workflow");
  const artifacts = JSON.parse(
    api("/runs/" + runId + "/artifacts").toString(),
  ).artifacts;
  const entry = selectVerificationArtifact(artifacts, run.head_sha);
  const archive = api("/artifacts/" + entry.id + "/zip");
  if ("sha256:" + hash(archive) !== entry.digest)
    throw new Error("Artifact checksum mismatch");
  execFileSync("python3", ["scripts/verify-doc-sources.py", version], {
    stdio: "inherit",
  });
  fs.mkdirSync(cache, { recursive: true });
  const dir = fs.mkdtempSync(cache + "/verified-");
  const reports = [
    "commands",
    "clients",
    "install",
    "operations-single",
    "operations-ha",
    "monitoring",
    "migration",
    "migration-installer",
  ];
  // Read only the eight named files into a fresh directory. Never overlay
  // incomplete reports on an earlier successful run.
  fs.writeFileSync(dir + "/verified.zip", archive);
  for (const report of reports) {
    fs.writeFileSync(
      dir + "/" + report + ".json",
      execFileSync("unzip", ["-p", dir + "/verified.zip", report + ".json"]),
    );
  }
  const cases = z
    .array(caseSchema)
    .parse(
      JSON.parse(
        execFileSync("python3", ["verification/docs/0.8.0/cases.py"], {
          encoding: "utf8",
        }),
      ),
    );
  const names = stableCatalog(version)
    .commands.map((c) => c.name)
    .sort();
  const examples = validateExecution(version, names, cases, dir);
  const display = JSON.stringify(examples, null, 2) + "\n";
  const proof = {
    runId,
    sourceCommit: stableReleaseFor(version).commit,
    artifactSha256: hash(archive),
    inputsSha256,
    examplesSha256: hash(display),
  };
  if (inputsSha256 !== verificationInputsHash())
    throw new Error("Verification inputs changed during import");
  const text = JSON.stringify(proof, null, 2) + "\n";
  if (check) {
    if (
      readText(examplesFile) !== display ||
      readText(verificationFile) !== text
    )
      throw new Error("Approved examples and artifact differ");
  } else {
    fs.writeFileSync(examplesFile, display);
    fs.writeFileSync(verificationFile, text);
  }
  console.log("Verified examples from run", runId, "with full reports in", dir);

  return dir;
}
if (import.meta.url === pathToFileURL(process.argv[1]).href)
  importVerification(Number(process.argv[2]), process.argv.includes("--check"));
