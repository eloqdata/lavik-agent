import assert from "node:assert/strict";
import test from "node:test";
import fs from "node:fs";
import { comparisonFaq } from "../packages/comparisons/content.ts";
import { selectVerificationArtifact } from "../scripts/import-verification-080.ts";
import { releaseDrift } from "../scripts/check-release.ts";
import {
  stableExamples,
  stableDownloads,
  stableRelease,
  stableCatalog,
  stablePackages,
  stableManualTitle,
  stableGuides,
} from "../packages/docs/stable.ts";
import { stableDocumentationErrors } from "../packages/docs/gate.ts";
import {
  defaultDocVersion,
  docVersions,
  installationPages,
  isInstallationPath,
} from "../packages/docs/versions.ts";
import { siteCampaigns } from "../packages/marketing/site-campaigns.ts";
import { pageMetadata } from "../packages/seo/site.ts";

test("only registered installation pages can produce an install event", () => {
  for (const locale of ["en", "zh-CN"])
    for (const version of docVersions)
      for (const id of installationPages(version))
        assert.ok(isInstallationPath(`/${locale}/docs/${version}/${id}/`));
  for (const path of [
    "/en/docs/0.8.0/install-docker/",
    "/en/docs/0.3.0/quick-start/",
    "/de/docs/0.8.0/quick-start/",
    "/other/en/docs/0.8.0/quick-start/",
    "/en/docs/0.8.0/commands/get/",
  ])
    assert.equal(isInstallationPath(path), false);
  const links = siteCampaigns(defaultDocVersion).filter((c) =>
    c.id.startsWith("install-"),
  );
  assert.equal(links.length, 8);
  for (const link of links)
    assert.ok(
      isInstallationPath(new URL(link.canonical, "https://lavik.dev").pathname),
    );
});

test("both languages expose the right catalogs, canonical download and historical packages", () => {
  const commands = stableCatalog().commands;
  assert.equal(commands.length, 222);
  assert.deepEqual(
    commands
      .filter(
        (c) =>
          !stableCatalog("0.2.0").commands.some((old) => old.name === c.name),
      )
      .map((c) => c.name),
    ["LATENCY", "LAVIK.ISPINNED", "LAVIK.PIN", "LAVIK.UNPIN"],
  );
  assert.equal(stablePackages().filter((p) => p.role === "admin").length, 2);
  assert.deepEqual(
    stableGuides().filter((g) => g.id.startsWith("install-")),
    [],
  );
  for (const locale of ["en", "zh-CN"] as const) {
    for (const faq of comparisonFaq("redis", locale).slice(1))
      assert.ok(faq.answer.includes(defaultDocVersion));
    for (const name of [
      "latency",
      "lavik.pin",
      "lavik.unpin",
      "lavik.ispinned",
    ]) {
      assert.equal(
        stableManualTitle("docs/0.8.0/commands/" + name, locale, "0.8.0"),
        name.toUpperCase(),
      );
      assert.equal(
        stableManualTitle("docs/0.2.0/commands/" + name, locale, "0.2.0"),
        undefined,
      );
    }
    assert.equal(
      pageMetadata(locale, "download/0.8.0").alternates?.canonical,
      `https://lavik.dev/${locale}/download/`,
    );
    assert.equal(
      pageMetadata(locale, "download/0.2.0").alternates?.canonical,
      `https://lavik.dev/${locale}/download/0.2.0/`,
    );
    assert.ok(
      fs
        .readFileSync("apps/web/public/_redirects", "utf8")
        .includes(`/${locale}/docs/ /${locale}/docs/${defaultDocVersion}/ 302`),
    );
  }
});

test("the release monitor catches retags, missing archives, checksums and additional assets", () => {
  assert.deepEqual(releaseDrift(stableDownloads, stableRelease.commit), []);
  const changed = structuredClone(stableDownloads);
  changed.assets.pop();
  changed.assets[0].digest = "sha256:" + "a".repeat(64);
  changed.assets[1].name = "unexpected";
  changed.tag_name = "v0.9.0";
  assert.equal(releaseDrift(changed, "0".repeat(40)).length, 6);
});

for (const [file, mutate] of [
  [
    "content/docs/0.8.0/guides.json",
    (s: string) =>
      s.replace("verification/docs/0.8.0/", "verification/docs/0.2.0/"),
  ],
  [
    "content/docs/0.8.0/catalog.json",
    (s: string) => s.replace('"zh-CN":', '"missing":'),
  ],
  [
    "evidence/docs/0.8.0/commits.json",
    (s: string) => s.replace('"total": 8', '"total": 7'),
  ],
  [
    "evidence/docs/0.8.0/source-inventory.json",
    () => '{"sources":[],"commit":"' + stableRelease.commit + '"}',
  ],
  [
    "evidence/docs/0.8.0/verification.json",
    (s: string) =>
      s.replace(/"inputsSha256": "[a-f0-9]+"/, '"inputsSha256": "changed"'),
  ],
  [
    "evidence/docs/0.8.0/source-inventory.json",
    (s: string) => s.replace("src/redis/command_table.cpp", "absent.cpp"),
  ],
  [
    "verification/docs/0.8.0/cases.py",
    (s: string) => s + "# altered after verification",
  ],
] as const)
  test(
    "fail closed for invalid release inputs in " +
      file +
      " " +
      mutate.name +
      " " +
      mutate.toString().slice(-23),
    (t) => {
      const original = fs.readFileSync.bind(fs);
      t.mock.method(fs, "readFileSync", ((
        p: fs.PathOrFileDescriptor,
        ...args: unknown[]
      ) => {
        const result = Reflect.apply(original, fs, [p, ...args]);
        return String(p).endsWith(file) ? mutate(String(result)) : result;
      }) as typeof fs.readFileSync);
      assert.ok(
        stableDocumentationErrors({ requireAuthorization: false }).length > 0,
      );
    },
  );

test("the example import requires one live artifact from the requested commit", () => {
  const entry = {
    name: "verified-docs",
    id: 1,
    expired: false,
    digest: "digest",
    workflow_run: { head_sha: "abc" },
  };
  assert.equal(selectVerificationArtifact([entry], "abc"), entry);
  for (const invalid of [
    [],
    [entry, entry],
    [{ ...entry, expired: true }],
    [{ ...entry, workflow_run: { head_sha: "other" } }],
  ])
    assert.throws(
      () => selectVerificationArtifact(invalid, "abc"),
      /No matching/,
    );
});

test("the release ships only displayed replies and checks, with no source tree or raw receipts", () => {
  assert.deepEqual(fs.readdirSync("evidence/docs/0.8.0").sort(), [
    "commits.json",
    "publication.json",
    "review.json",
    "source-inventory.json",
    "verification.json",
  ]);
  assert.equal(fs.existsSync("content/docs/0.8.0/cases.json"), false);
  const examples = stableExamples("0.8.0");
  assert.equal(examples.commands.length, 222);
  assert.equal(examples.clients.length, 18);
  assert.match(
    examples.commands.find((c) => c.name === "GET")!.transcript,
    /> GET /,
  );
  const scan = examples.commands.find((c) => c.name === "SCAN")!.transcript;
  assert.match(scan, /intermediate replies omitted/);
  assert.equal(scan.match(/^> SCAN /gm)?.length, 2);
  for (const command of examples.commands)
    assert.deepEqual(
      Object.keys(command)
        .filter((k) => k !== "capture")
        .sort(),
      ["group", "name", "scope", "transcript"],
    );
  for (const client of examples.clients)
    assert.deepEqual(Object.keys(client).sort(), ["checks", "id", "status"]);
  for (const probe of examples.shutdownProbes)
    assert.deepEqual(Object.keys(probe).sort(), ["id", "outcome"]);
});
