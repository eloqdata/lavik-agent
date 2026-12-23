// This module is bundled in the browser. Keep source snapshots and execution
// transcripts in stable.ts on the server side.
const binary = ["quick-start"] as const;
const packaged = [
  ...binary,
  "install-packages",
  "install-docker",
  "install-docker-compose",
] as const;
export const releases = {
  "0.8.0": {
    date: "2026-12-22",
    commit: "3a94af755a4f91a11e1647e2b0583eb51332dff1",
    base: "f6c2db4b13f65896734168205890c47458aa90bb",
    count: 8,
    install: binary,
    separateAdmin: true,
    bundledLibraries: true,
    nativeVerification: true,
  },
  "0.2.0": {
    date: "2026-10-21",
    commit: "2908f86f2770e9c6e8acc6585b3bedb4b44d1cd5",
    base: "feb61224e414c5653fd09560e20c9d214db1e3ac",
    count: 47,
    install: packaged,
    separateAdmin: false,
    bundledLibraries: false,
    nativeVerification: false,
  },
  "0.1.0": {
    date: "2026-10-13",
    commit: "feb61224e414c5653fd09560e20c9d214db1e3ac",
    base: "3955b98d43b312324aa8d52775df52cfb111c0d0",
    count: 135,
    install: packaged,
    separateAdmin: false,
    bundledLibraries: false,
    nativeVerification: false,
  },
} as const;
export const upstreamOnly = {
  "0.7.0": "2026-12-22",
  "0.6.0": "2026-12-18",
  "0.5.0": "2026-12-17",
  "0.4.1": "2026-12-16",
  "0.4.0": "2026-12-07",
  "0.3.2": "2026-11-20",
  "0.3.1": "2026-11-19",
  "0.3.0": "2026-11-16",
} as const;
export type StableDocVersion = keyof typeof releases;
export const defaultDocVersion = "0.8.0" satisfies StableDocVersion;
export const stableDocVersions = Object.keys(releases) as StableDocVersion[];
export const betaDocVersion = "0.1.0-beta.1";
export const docVersions = [...stableDocVersions, betaDocVersion] as const;
export type DocVersion = (typeof docVersions)[number];
export function isStableDocVersion(value: string): value is StableDocVersion {
  return Object.hasOwn(releases, value);
}
export const releaseRoute = (version: DocVersion) =>
  "releases/" + version.replaceAll(".", "-");
export const releaseForRoute = (route: string) =>
  stableDocVersions.find((v) => releaseRoute(v) === route);
export function installationPages(version: DocVersion): readonly string[] {
  return isStableDocVersion(version) ? releases[version].install : packaged;
}
export function isInstallationPath(path: string) {
  const parts = /^\/(?:en|zh-CN)\/docs\/([^/]+)\/([^/]+)\/$/.exec(path);
  return (
    !!parts &&
    isDocVersion(parts[1]) &&
    installationPages(parts[1]).includes(parts[2])
  );
}
export function installationVersion(version: string, page: string) {
  if (isDocVersion(version) && installationPages(version).includes(page))
    return version;
  const available = stableDocVersions.find((v) =>
    installationPages(v).includes(page),
  );
  if (!available) throw new Error("Unknown installation guide " + page);
  return available;
}

export function isDocVersion(value: string): value is DocVersion {
  return docVersions.some((version) => version === value);
}
export function docVersionForRoute(route: string): DocVersion | undefined {
  const [section, version] = route.split("/");
  if (section === "docs" && version && isDocVersion(version)) return version;
  return route === "docs" ? defaultDocVersion : undefined;
}
export function downloadPath(locale: string, version: DocVersion) {
  return `/${locale}/download/${version === defaultDocVersion ? "" : `${version}/`}`;
}
