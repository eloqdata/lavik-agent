import { displayExamples, type DisplayExamples } from "./examples";
import { z } from "zod";
import { readJson } from "../content/repository";
import {
  catalogSchema,
  caseSchema,
  manualClients,
  manualTitle,
  type CommandReport,
  type ClientReport,
} from "../manual/repository";
import {
  defaultDocVersion,
  stableDocVersions,
  releases,
  isStableDocVersion,
  type StableDocVersion,
} from "./versions";

const artifact = z.object({
  filename: z.string(),
  sha256: z.string().regex(/^[a-f0-9]{64}$/),
  url: z.string().url(),
});
const releaseSchema = z.object({
  version: z.string(),
  release: z.string(),
  tag: z.string(),
  commit: z.string(),
  date: z.string(),
  artifacts: z.object({ aarch64: artifact, x86_64: artifact }),
});
const downloadsSchema = z.object({
  tag_name: z.string(),
  published_at: z.string(),
  prerelease: z.boolean(),
  draft: z.boolean().optional(),
  assets: z.array(
    z.object({
      name: z.string(),
      digest: z.string(),
      size: z.number(),
      browser_download_url: z.string().url(),
    }),
  ),
});
export const stableReleaseFor = (
  version: StableDocVersion = defaultDocVersion,
) => releaseSchema.parse(readJson(`content/docs/${version}/release.json`));
export const stableDownloadsFor = (
  version: StableDocVersion = defaultDocVersion,
) => downloadsSchema.parse(readJson(`content/docs/${version}/downloads.json`));
export const stableRelease = stableReleaseFor();
export const stableDownloads = stableDownloadsFor();
const text = z
  .object({ en: z.string().min(1), "zh-CN": z.string().min(1) })
  .strict();
const block = z.discriminatedUnion("type", [
  z.object({ type: z.literal("paragraph"), text }).strict(),
  z.object({ type: z.literal("list"), items: z.array(text) }).strict(),
  z.object({ type: z.literal("link"), text, href: z.string() }).strict(),
  z
    .object({
      type: z.literal("code"),
      file: z.string().refine((value) => {
        const [root, section, version, ...file] = value.split("/");
        return (
          root === "verification" &&
          section === "docs" &&
          isStableDocVersion(version) &&
          file.length > 0 &&
          file.every((part) => /^[a-z0-9][a-z0-9.-]*$/.test(part))
        );
      }),
    })
    .strict(),
  z
    .object({
      type: z.literal("table"),
      headers: z.array(text),
      rows: z.array(z.array(text)),
    })
    .strict(),
]);
const guide = z
  .object({
    id: z.string().regex(/^[a-z0-9-]+$/),
    title: text,
    summary: text,
    sources: z.array(z.string()).min(1),
    sections: z
      .array(
        z
          .object({
            id: z.string(),
            title: text,
            blocks: z.array(block).min(1),
          })
          .strict(),
      )
      .min(1),
  })
  .strict();
function checkedGuide(version: StableDocVersion) {
  return guide.refine(
    (g) =>
      g.sections.every((section) =>
        section.blocks.every(
          (block) =>
            block.type !== "code" ||
            block.file.startsWith(`verification/docs/${version}/`),
        ),
      ),
    "Snippet version mismatch",
  );
}
export type StableGuide = z.infer<typeof guide>;
export function stableGuides(version: StableDocVersion = defaultDocVersion) {
  return z
    .array(checkedGuide(version))
    .parse(readJson(`content/docs/${version}/guides.json`));
}
export function stableReleaseNotes(
  version: StableDocVersion = defaultDocVersion,
) {
  return checkedGuide(version).parse(
    readJson(`content/docs/${version}/release-notes.json`),
  );
}
export function stableCatalog(version: StableDocVersion = defaultDocVersion) {
  return catalogSchema
    .extend({ commands: z.array(catalogSchema.shape.commands.element).min(1) })
    .parse(readJson(`content/docs/${version}/catalog.json`));
}
/** Historical manuals still carry their original case definitions and full reports. */
export function archivedCases(version: Exclude<StableDocVersion, "0.8.0">) {
  return z
    .array(caseSchema)
    .parse(readJson(`content/docs/${version}/cases.json`));
}
export function stableExamples(
  version: StableDocVersion = defaultDocVersion,
): DisplayExamples {
  if (version === "0.8.0")
    return readJson(`content/docs/${version}/examples.json`) as DisplayExamples;
  return displayExamples(
    archivedCases(version),
    readJson(`evidence/docs/${version}/commands.json`) as CommandReport,
    readJson(`evidence/docs/${version}/clients.json`) as ClientReport,
    true,
  );
}
export function stableCases(version: StableDocVersion = defaultDocVersion) {
  return stableExamples(version).commands;
}
export const stableGuideRoutes = (version?: StableDocVersion): string[] =>
  (version ? [version] : stableDocVersions).flatMap((v) =>
    stableGuides(v).map((guide) => `docs/${v}/${guide.id}`),
  );
export function stablePackages(version: StableDocVersion = defaultDocVersion) {
  const stableRelease = stableReleaseFor(version),
    stableDownloads = stableDownloadsFor(version);
  if (
    stableDownloads.tag_name !== stableRelease.tag ||
    stableDownloads.prerelease
  )
    throw new Error(`Expected the stable ${stableRelease.tag} release`);
  const variants = releases[version].separateAdmin
    ? (["minimal", "standard", "admin"] as const)
    : (["minimal", "standard"] as const);
  return variants.flatMap((variant) =>
    (["x86_64", "aarch64"] as const).map((arch) => {
      const filename = `lavik-${variant === "admin" ? "admin-" : ""}${stableRelease.tag}-linux-${arch}${variant === "minimal" ? "-minimal" : ""}.tar.gz`;
      const asset = stableDownloads.assets.find((a) => a.name === filename);
      const checksum = stableDownloads.assets.find(
        (a) => a.name === `${filename}.sha256`,
      );
      const url = `https://github.com/eloqdata/lavik/releases/download/${stableRelease.tag}/${filename}`;
      if (
        !asset ||
        !checksum ||
        !/^sha256:[a-f0-9]{64}$/.test(asset.digest) ||
        asset.browser_download_url !== url ||
        checksum.browser_download_url !== `${url}.sha256`
      )
        throw new Error(`Invalid stable asset: ${filename}`);
      return {
        arch,
        role: variant === "admin" ? "admin" : "server",
        variant,
        filename,
        url,
        checksumUrl: `${url}.sha256`,
        sha256: asset.digest.slice(7),
        size: asset.size,
        commands: `curl -fLO --retry 3 ${url} &&\ncurl -fLO --retry 3 ${url}.sha256 &&\nsha256sum -c ${filename}.sha256 &&\ntar -xzf ${filename}`,
      };
    }),
  );
}

export const stableManualRoutes = (version?: StableDocVersion): string[] =>
  (version ? [version] : stableDocVersions).flatMap((v) => [
    `docs/${v}/commands`,
    `docs/${v}/clients`,
    ...stableCases(v).map((c) => `docs/${v}/commands/${c.name.toLowerCase()}`),
    ...manualClients().map((c) => `docs/${v}/clients/${c.id}`),
  ]);

/** Resolve command detail pages only from the selected release catalog. */
export function stableManualTitle(
  route: string,
  locale: "en" | "zh-CN",
  version: StableDocVersion,
) {
  const root = `docs/${version}/`;
  if (!route.startsWith(root)) return;
  const suffix = route.slice(root.length);
  if (suffix.startsWith("commands/"))
    return stableCatalog(version).commands.find(
      (c) => "commands/" + c.name.toLowerCase() === suffix,
    )?.name;
  return manualTitle("docs/0.1.0/" + suffix, locale);
}
