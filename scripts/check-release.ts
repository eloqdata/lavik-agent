import { execFileSync } from "node:child_process";
import { appendFileSync } from "node:fs";
import { pathToFileURL } from "node:url";
import { stableDownloads, stableRelease } from "../packages/docs/stable.ts";
import {
  installationVersion,
  defaultDocVersion,
} from "../packages/docs/versions.ts";

type Snapshot = Pick<
  typeof stableDownloads,
  "tag_name" | "assets" | "draft" | "prerelease"
>;

/** Compare an upstream snapshot without changing the approved site version. */
export function releaseDrift(latest: Snapshot, commit: string) {
  const errors = new Set<string>();
  if (
    latest.draft ||
    latest.prerelease ||
    latest.tag_name !== stableRelease.tag
  )
    errors.add(`Website ${stableRelease.tag}, upstream ${latest.tag_name}`);
  if (commit !== stableRelease.commit)
    errors.add(`Source commit ${commit} differs from ${stableRelease.commit}`);
  const assets = new Map(latest.assets.map((a) => [a.name, a.digest]));
  for (const expected of stableDownloads.assets) {
    if (!assets.has(expected.name)) errors.add("Missing " + expected.name);
    else if (assets.get(expected.name) !== expected.digest)
      errors.add("Digest changed for " + expected.name);
    assets.delete(expected.name);
  }
  for (const name of assets.keys()) errors.add("Unreviewed " + name);
  return [...errors];
}
if (
  process.argv[1] &&
  import.meta.url === pathToFileURL(process.argv[1]).href
) {
  const api = (endpoint: string) =>
    JSON.parse(
      execFileSync("gh", ["api", "repos/eloqdata/lavik/" + endpoint], {
        encoding: "utf8",
      }),
    );
  const latest: Snapshot = api("releases/latest");
  if (!/^v\d+\.\d+\.\d+$/.test(latest.tag_name))
    throw new Error("Unexpected stable release tag");
  // Never let deduplication for a newer release hide a retag or changed
  // checksum on the archive that is still linked from the site.
  const pinned: Snapshot = api("releases/tags/" + stableRelease.tag);
  const commit = api("commits/" + stableRelease.tag).sha;
  const integrity = releaseDrift(pinned, commit);
  const newer = latest.tag_name !== stableRelease.tag;
  const issues = newer
    ? releaseDrift(latest, api("commits/" + latest.tag_name).sha)
    : [];
  const lines = [
    `## Upstream ${latest.tag_name} · website ${stableRelease.tag}`,
    ...integrity.map((i) => "- Published release integrity failure: " + i),
    ...issues.map((i) => "- " + i),
  ];
  for (const page of [
    "quick-start",
    "install-packages",
    "install-docker",
    "install-docker-compose",
  ]) {
    const version = installationVersion(defaultDocVersion, page);
    lines.push(
      `- ${page} · verified v${version}` +
        ("v" + version === latest.tag_name
          ? ""
          : " (no guide for upstream release)"),
    );
  }
  console.log(lines.join("\n"));
  if (process.env.GITHUB_STEP_SUMMARY)
    appendFileSync(process.env.GITHUB_STEP_SUMMARY, lines.join("\n") + "\n");
  if (process.env.GITHUB_OUTPUT)
    appendFileSync(
      process.env.GITHUB_OUTPUT,
      `tag=${latest.tag_name}\ndrift=${issues.length > 0}\n`,
    );
  if (integrity.length || (issues.length && !process.env.GITHUB_OUTPUT))
    process.exitCode = 1;
}
