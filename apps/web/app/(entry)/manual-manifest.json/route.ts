import { stableReleaseFor } from "../../../../../packages/docs/stable";
import {
  defaultDocVersion,
  stableDocVersions,
} from "../../../../../packages/docs/versions";
import { userGuideRoutes } from "../../../../../packages/docs/repository";
import {
  requireReviewedManual,
  manualContentFileHashes,
  manualBundleHash,
} from "../../../../../packages/manual/gate";
import { manualRoutes } from "../../../../../packages/manual/repository";
import { operationsRoutes } from "../../../../../packages/operations/repository";
import { requireStableDocs } from "../../../../../packages/docs/gate";
import {
  stableRelease,
  stableGuideRoutes,
  stableManualRoutes,
} from "../../../../../packages/docs/stable";
export const dynamic = "force-static";
export function GET() {
  const publication = requireReviewedManual();
  const stable = requireStableDocs();

  return Response.json({
    version: defaultDocVersion,
    defaultVersion: defaultDocVersion,
    release: stableRelease.release,
    sourceCommit: stableRelease.commit,
    bundleHash: stable.bundleHash,
    reviewScope: "independent-release-review",
    reviewPolicy: `Lavik ${defaultDocVersion} documentation independently reviewed. Historical approvals and execution evidence retained.`,
    versions: {
      ...Object.fromEntries(
        stableDocVersions.map((version) => {
          const release = stableReleaseFor(version),
            record = requireStableDocs(version);
          return [
            version,
            {
              release: release.release,
              sourceCommit: release.commit,
              bundleHash: record.bundleHash,
              reviewSha256:
                "reviewSha256" in record ? record.reviewSha256 : undefined,
              reviewScope:
                "reviewSha256" in record
                  ? "independent-release-review"
                  : "historical-owner-authorization",
              routes: stableManualRoutes(version).length * 2,
            },
          ];
        }),
      ),
      "0.1.0-beta.1": {
        release: publication.release,
        sourceCommit: publication.sourceCommit,
        bundleHash: publication.bundleHash,
        routes: manualRoutes().length * 2,
      },
    },
    contentBundleHash: manualBundleHash(manualContentFileHashes()),
    routes: stableManualRoutes(defaultDocVersion).length * 2,
    userGuides: ["en", "zh-CN"].flatMap((locale) =>
      stableGuideRoutes()
        .filter((route) => !route.includes("/lavik-ctl-"))
        .map((route) => `/${locale}/${route}/`),
    ),
    operatorGuides: ["en", "zh-CN"].flatMap((locale) =>
      stableGuideRoutes()
        .filter((route) => route.includes("/lavik-ctl-"))
        .map((route) => `/${locale}/${route}/`),
    ),
  });
}
