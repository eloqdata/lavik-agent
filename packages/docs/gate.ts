import { displayExamples } from "./examples";
import { verificationErrors } from "./verification";
import { releases, defaultDocVersion, type StableDocVersion } from "./versions";
import {
  documentationPublication,
  documentationPublicationErrors,
  containerBundleErrors,
} from "./publication";
import { isDeepStrictEqual } from "node:util";
import { hash, readJson, readText } from "../content/repository";
import { manualEvidenceErrors } from "../manual/gate";
import {
  manualClients,
  type ManualCase,
  type CommandReport,
  type ClientReport,
} from "../manual/repository";
import { ownerAuthorization, ownerAuthorizationErrors } from "./authorization";
import {
  stableDownloadsFor,
  stableReleaseFor,
  stableCatalog,
  archivedCases,
  stableExamples,
  stableGuides,
  stableReleaseNotes,
  stablePackages,
} from "./stable";

/** Validate full reports before extracting public examples. Historical
 * manuals still perform the same checks on their checked-in receipts. */
export function validateExecution(
  version: StableDocVersion,
  names: string[],
  cases: ManualCase[],
  directory: string,
) {
  const stableRelease = stableReleaseFor(version);
  const expected = releases[version];
  const errors: string[] = [];
  const commands = readJson(`${directory}/commands.json`) as CommandReport & {
      artifactSha256?: string;
    },
    clients = readJson(`${directory}/clients.json`) as ClientReport & {
      artifactSha256?: string;
    };
  errors.push(
    ...manualEvidenceErrors(
      {
        names,
        cases,
        commands,
        clients: manualClients(),
        clientResults: clients,
      },
      stableRelease,
    ),
  );
  if (
    !isDeepStrictEqual(
      names,
      stableCatalog(version)
        .commands.map((command) => command.name)
        .sort(),
    )
  )
    errors.push("Stable catalog omits a registered command");
  if (
    version === "0.8.0" &&
    [commands, clients].some(
      (r) =>
        r.architecture !== "x86_64" ||
        r.artifactSha256 !== stableRelease.artifacts.x86_64.sha256,
    )
  )
    errors.push("Manual examples used a different release archive");
  for (const report of [commands, clients])
    for (const [file, digest] of Object.entries(report.harnessFiles))
      if (hash(readText(file)) !== digest)
        errors.push(`Stable verification harness changed: ${file}`);
  for (const [file, digest] of Object.entries(clients.clientSourceFiles))
    if (hash(readText(`verification/manual/clients/${file}`)) !== digest)
      errors.push(`Stable client source changed: ${file}`);
  for (const layout of ["single", "ha"]) {
    const report = readJson(`${directory}/operations-${layout}.json`) as {
      status: string;
      sourceCommit: string;
      gracefulRestart: string;
      artifactSha256?: string;
      fileHashes: Record<string, string>;
      controlledFailover?: unknown;
      automaticFailover?: unknown;
    };
    if (
      report.status !== "passed" ||
      report.sourceCommit !== stableRelease.commit ||
      report.gracefulRestart !== "passed" ||
      (expected.nativeVerification &&
        report.artifactSha256 !== stableRelease.artifacts.aarch64.sha256) ||
      (layout === "ha" &&
        (!report.controlledFailover || !report.automaticFailover))
    )
      errors.push(`Incomplete stable operations evidence: ${layout}`);
    for (const [file, digest] of Object.entries(report.fileHashes))
      if (hash(readText(file)) !== digest)
        errors.push(`Stable operations example changed: ${file}`);
  }
  const install = readJson(`${directory}/install.json`) as {
    status: string;
    sourceCommit: string;
    fileHashes: Record<string, string>;
    packages: {
      filename: string;
      sha256: string;
      status: string;
      role?: string;
      architecture?: string;
      native?: boolean;
      files?: string[];
      runtime?: {
        status: string;
        http?: number;
        sourceCommit?: string;
        gracefulRestart?: string;
        binaryVersion?: string;
      };
    }[];
  };
  if (
    install.status !== "passed" ||
    install.sourceCommit !== stableRelease.commit ||
    install.packages.length !== stablePackages(version).length
  )
    errors.push("Incomplete stable installation evidence");
  for (const pkg of stablePackages(version)) {
    const tested = install.packages.find(
      (item) => item.filename === pkg.filename,
    );
    if (tested?.status !== "passed" || tested.sha256 !== pkg.sha256)
      errors.push(`Unverified stable archive: ${pkg.filename}`);
    if (
      pkg.variant === "minimal" &&
      stableRelease.artifacts[pkg.arch].sha256 !== pkg.sha256
    )
      errors.push("Minimal archive mismatch: " + pkg.arch);
    if (
      expected.nativeVerification &&
      (!tested?.native ||
        tested.architecture !== pkg.arch ||
        tested.role !== pkg.role ||
        !tested.files?.includes("lavik-ctl") ||
        tested.runtime?.status !== "passed" ||
        (pkg.role === "admin"
          ? tested.runtime.http !== 200 ||
            !tested.files.includes("lavik-admin") ||
            !tested.files.includes("runtime/bin/node")
          : tested.runtime.sourceCommit !== expected.commit ||
            tested.runtime.binaryVersion !== "lavik " + version ||
            tested.runtime.gracefulRestart !== "passed" ||
            !tested.files.includes("lavik") ||
            !tested.files.includes("lavik-meta")))
    )
      errors.push("Missing native package evidence: " + pkg.filename);
  }
  for (const [file, digest] of Object.entries(install.fileHashes))
    if (hash(readText(file)) !== digest)
      errors.push(`Stable install instructions changed: ${file}`);
  const monitoring = readJson(`${directory}/monitoring.json`) as {
    status: string;
    imageId?: string;
    artifactSha256?: string;
    architecture?: "x86_64" | "aarch64";
    sourceCommit: string;
    fileHashes: Record<string, string>;
  };
  if (
    expected.nativeVerification &&
    (!monitoring.architecture ||
      !/^sha256:[a-f0-9]{64}$/.test(monitoring.imageId ?? "") ||
      monitoring.artifactSha256 !==
        stableRelease.artifacts[monitoring.architecture].sha256)
  )
    errors.push("Monitoring fixture mismatch");
  if (
    monitoring.status !== "passed" ||
    monitoring.sourceCommit !== stableRelease.commit
  )
    errors.push("Stable monitoring did not pass");
  for (const [file, digest] of Object.entries(monitoring.fileHashes))
    if (hash(readText(file)) !== digest)
      errors.push(`Stable monitoring inputs changed: ${file}`);
  const migration = readJson(`${directory}/migration.json`) as {
    status: string;
    sourceCommit: string;
    fileHashes: Record<string, string>;
    lavikArchiveSha256?: string;
    runs: {
      source: string;
      target: string;
      status: string;
      redisVersion: string;
      redisShakeVersion: string;
    }[];
  };
  if (
    migration.status !== "passed" ||
    migration.sourceCommit !== stableRelease.commit ||
    (expected.nativeVerification &&
      migration.lavikArchiveSha256 !==
        stableRelease.artifacts.aarch64.sha256) ||
    migration.runs.length !== 4 ||
    new Set(migration.runs.map((run) => `${run.source}/${run.target}`)).size !==
      4 ||
    migration.runs.some(
      (run) =>
        run.status !== "passed" ||
        run.redisVersion !== "7.2.14" ||
        run.redisShakeVersion !== "4.6.2",
    )
  )
    errors.push("Incomplete stable RedisShake migration evidence");
  for (const [file, digest] of Object.entries(migration.fileHashes))
    if (hash(readText(file)) !== digest)
      errors.push(`Stable migration instructions changed: ${file}`);
  const migrationInstaller = readJson(
    `${directory}/migration-installer.json`,
  ) as {
    status: string;
    redisShakeVersion: string;
    fileHashes: Record<string, string>;
  };
  if (
    migrationInstaller.status !== "passed" ||
    migrationInstaller.redisShakeVersion !== "4.6.2"
  )
    errors.push("Incomplete RedisShake installer evidence");
  for (const [file, digest] of Object.entries(migrationInstaller.fileHashes))
    if (hash(readText(file)) !== digest)
      errors.push(`RedisShake installer changed: ${file}`);
  if (errors.length) throw new Error(errors.join("\n"));
  return displayExamples(cases, commands, clients);
}

export function stableDocumentationErrors({
  requireAuthorization = true,
  version = defaultDocVersion as StableDocVersion,
} = {}) {
  try {
    const errors: string[] = [];
    const stableRelease = stableReleaseFor(version);
    const expected = releases[version];
    const dl = stableDownloadsFor(version);
    if (
      stableRelease.commit !== expected.commit ||
      stableRelease.tag !== "v" + version ||
      stableRelease.version !== version ||
      stableRelease.release !== version ||
      stableRelease.date !== expected.date ||
      dl.published_at.slice(0, 10) !== expected.date ||
      dl.draft
    )
      errors.push("Release registry mismatch: " + version);
    let upstream: Set<string> | undefined;
    if (version === "0.8.0") {
      const inventory = readJson(
        `evidence/docs/${version}/source-inventory.json`,
      ) as {
        commit: string;
        sources: { path: string; sha256: string }[];
      };
      upstream = new Set(inventory.sources.map((s) => s.path));
      if (
        inventory.commit !== stableRelease.commit ||
        upstream.size !== inventory.sources.length ||
        !upstream.has("src/redis/command_table.cpp") ||
        inventory.sources.some(
          (s) => !s.path || !/^[a-f0-9]{64}$/.test(s.sha256),
        )
      )
        errors.push("Invalid upstream inventory");
      errors.push(
        ...verificationErrors(
          stableExamples(version),
          stableCatalog(version).commands.map((c) => c.name),
        ),
      );
    } else {
      const names = [
        ...readText(
          `evidence/docs/${version}/sources/src_redis_command_table.cpp`,
        ).matchAll(/\{"([^"]+)", CommandKind::/g),
      ]
        .map((match) => match[1].toUpperCase())
        .sort();
      validateExecution(
        version,
        names,
        archivedCases(version),
        `evidence/docs/${version}`,
      );
      const inventory = readJson(
        `evidence/docs/${version}/source-inventory.json`,
      ) as {
        commit: string;
        sources: { file: string; url: string; sha256: string }[];
      };
      if (inventory.commit !== stableRelease.commit)
        errors.push("Stable sources use a different commit");
      for (const source of inventory.sources)
        if (
          !source.url.startsWith(
            `https://github.com/eloqdata/lavik/blob/${stableRelease.commit}/`,
          ) ||
          hash(readText(source.file)) !== source.sha256
        )
          errors.push(`Stable source mismatch: ${source.file}`);
      if (
        !inventory.sources.length ||
        !inventory.sources.some(
          (s) =>
            s.file ===
            `evidence/docs/${version}/sources/src_redis_command_table.cpp`,
        )
      )
        errors.push("Missing command source inventory");
    }
    if (version === "0.2.0") {
      errors.push(...containerBundleErrors());
      const docker = readJson("evidence/docs/0.2.0/docker.json") as {
        status: string;
        images: Record<string, { configDigest: string }>;
        fileHashes: Record<string, string>;
      };
      if (
        docker.status !== "passed" ||
        !docker.images["lavik:0.2.0"] ||
        !docker.images["lavik:0.2.0-cluster"]
      )
        errors.push("0.2.0 container examples lack passing execution evidence");
      for (const [file, digest] of Object.entries(docker.fileHashes))
        if (hash(readText(`packaging/docker/0.2.0/${file}`)) !== digest)
          errors.push(`0.2.0 Docker input changed: ${file}`);
    }
    const commits = readJson(`evidence/docs/${version}/commits.json`) as {
      head: string;
      base: string;
      total: number;
      commits: { sha: string }[];
    };
    if (
      commits.head !== stableRelease.commit ||
      commits.base !== expected.base ||
      commits.total !== expected.count ||
      commits.commits.at(-1)?.sha !== expected.commit ||
      commits.commits.some((c) => !/^[a-f0-9]{40}$/.test(c.sha)) ||
      commits.commits.length !== commits.total ||
      new Set(commits.commits.map((c) => c.sha)).size !== commits.total
    )
      errors.push("Invalid release commit inventory");
    const installIds = stableGuides(version)
      .map((g) => g.id)
      .filter((id) => id === "quick-start" || id.startsWith("install-"));
    if (!isDeepStrictEqual(installIds.sort(), [...expected.install].sort()))
      errors.push("Installation guide mismatch");
    for (const guide of [
      ...stableGuides(version),
      stableReleaseNotes(version),
    ]) {
      for (const source of guide.sources) {
        if (source === "commits") continue;
        if (upstream) {
          if (!upstream.has(source))
            errors.push("Missing upstream guide source: " + source);
        } else
          readText(
            `evidence/docs/${version}/sources/${source.replaceAll("/", "_")}`,
          );
      }
      for (const section of guide.sections)
        for (const block of section.blocks)
          if (block.type === "code") {
            if (block.file.includes(".."))
              errors.push("Invalid stable snippet path");
            else readText(block.file);
          }
    }
    if (requireAuthorization)
      errors.push(
        ...(version === "0.1.0"
          ? ownerAuthorizationErrors()
          : documentationPublicationErrors(version)),
      );
    return errors;
  } catch (error) {
    return [`Stable documentation: ${String(error)}`];
  }
}
export function requireStableDocs(
  version: StableDocVersion = defaultDocVersion,
) {
  const errors = stableDocumentationErrors({ version });
  if (errors.length)
    throw new Error(
      `Stable documentation cannot be exported:\n${errors.join("\n")}`,
    );
  return version === "0.1.0"
    ? ownerAuthorization()
    : documentationPublication(version);
}
