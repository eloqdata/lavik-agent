import {
  defaultDocVersion,
  releases,
  installationVersion,
  isStableDocVersion,
  docVersions,
  downloadPath,
  type DocVersion,
} from "../../../packages/docs/versions";
import {
  stableReleaseFor,
  stableDownloadsFor,
  stablePackages,
} from "../../../packages/docs/stable";
import { requireStableDocs } from "../../../packages/docs/gate";
import { DocVersionSelect } from "./doc-version-select";
import Link from "next/link";
import type { Locale } from "../../../packages/content/schema";
import { release as betaRelease } from "../../../packages/content/repository";
import {
  downloadPackages as betaPackages,
  downloadRelease as betaDownloads,
} from "../../../packages/content/downloads";
import { CopyCode } from "./copy-code";

export function DownloadPage({
  locale,
  version = defaultDocVersion,
}: {
  locale: Locale;
  version?: DocVersion;
}) {
  const stable = isStableDocVersion(version);
  if (stable) requireStableDocs(version);
  const admin = stable && releases[version].separateAdmin;
  const release = stable ? stableReleaseFor(version) : betaRelease;
  const downloadRelease = stable ? stableDownloadsFor(version) : betaDownloads;
  const downloadPackages = stable ? stablePackages(version) : betaPackages;
  const zh = locale === "zh-CN";
  const source = `https://github.com/eloqdata/lavik/blob/${release.commit}`;
  return (
    <main id="main" className="container wide-page resource-page">
      <p className="eyebrow">LAVIK / {zh ? "下载" : "DOWNLOAD"}</p>
      <h1>{zh ? "让 Lavik 跑起来。" : "Put Lavik to work."}</h1>
      <p className="page-lead">
        {zh
          ? "选择适合你机器的 Linux 发布包，验证校验和，然后运行第一组命令。Apache 2.0 开源，免费使用。"
          : "Choose a Linux package for your machine, verify the checksum, and run your first commands. Free to use, open source under Apache 2.0."}
      </p>
      <DocVersionSelect
        locale={locale}
        version={version}
        options={docVersions.map((version) => ({
          version,
          href: downloadPath(locale, version),
        }))}
      />
      <div className="release-banner">
        <div>
          <span className="eyebrow">
            {stable
              ? zh
                ? version === defaultDocVersion
                  ? "当前稳定版本"
                  : "历史稳定版本"
                : version === defaultDocVersion
                  ? "CURRENT STABLE RELEASE"
                  : "ARCHIVED STABLE RELEASE"
              : zh
                ? "历史 Beta"
                : "ARCHIVED BETA"}
          </span>
          <h2>
            {release.tag}{" "}
            <span className="status-pill">
              {stable ? (zh ? "稳定版" : "Stable") : "Beta"}
            </span>
          </h2>
          <p>
            {zh ? "发布于" : "Released"}{" "}
            {downloadRelease.published_at.slice(0, 10)}
          </p>
        </div>
        <div className="button-row">
          <Link
            className="button"
            href={`/${locale}/docs/${version}/quick-start/`}
          >
            {zh ? "快速开始" : "Quick start"} →
          </Link>
          <a
            className="button secondary"
            href={`/${locale}/releases/${stable ? version.replaceAll(".", "-") : "0-1-0-beta-1"}/`}
          >
            {zh ? "版本说明" : "Release notes"} ↗
          </a>
        </div>
      </div>
      {version !== defaultDocVersion && (
        <Link
          className="text-link"
          href={downloadPath(locale, defaultDocVersion)}
        >
          {zh ? "当前版本" : "Current release"} · {defaultDocVersion} →
        </Link>
      )}
      {stable && releases[version].install.length === 1 && (
        <section className="download-requirements">
          <h2>{zh ? "历史安装渠道" : "Archived installation channels"}</h2>
          <p>
            {zh
              ? "以下指南使用历史版本。当前版请下载下方二进制包。"
              : "These guides install older releases. For this release use the archives below."}
          </p>
          <div className="button-row">
            {[
              ["install-packages", "APT"],
              ["install-docker", "Docker"],
              ["install-docker-compose", "Compose"],
            ].map(([page, label]) => {
              const target = installationVersion(version, page);
              return (
                <Link
                  key={page}
                  className="text-link"
                  href={`/${locale}/docs/${target}/${page}/`}
                >
                  {label} · {target}
                </Link>
              );
            })}
          </div>
        </section>
      )}
      {version === "0.1.0" ? (
        <section className="download-requirements">
          <h2>{zh ? "更多安装方式" : "More Ways To Install"}</h2>
          <p>
            {zh
              ? "发布压缩包包含 lavik、lavik-meta、lavik-ctl，以及 Lavik Admin 和其 Node.js 运行时。APT 软件包及 Docker 镜像提供服务端程序，不包含 Admin。"
              : "Release archives include lavik, lavik-meta, lavik-ctl, and Lavik Admin with its Node.js runtime. APT packages and Docker images contain the server tools; Admin is available in the archives."}
          </p>
          <div className="button-row">
            <Link
              className="button secondary"
              href={`/${locale}/docs/0.1.0/install-packages/`}
            >
              APT · 0.1.0-1
            </Link>
            <Link
              className="button secondary"
              href={`/${locale}/docs/0.1.0/install-docker/`}
            >
              Docker · 0.1.0
            </Link>
            <Link
              className="button secondary"
              href={`/${locale}/docs/0.1.0/install-docker-compose/`}
            >
              Docker Compose
            </Link>
          </div>
        </section>
      ) : null}
      <section className="download-requirements" aria-labelledby="requirements">
        <h2 id="requirements">{zh ? "下载之前" : "Before you download"}</h2>
        <p>
          {admin
            ? zh
              ? "服务端需要 glibc 2.38+、Linux 6.1+ 和可用的 io_uring，使用 SPDK 或 DPDK 时也一样。管理机请单独下载 Admin。"
              : "Servers require glibc 2.38+, Linux 6.1+ and usable io_uring, including SPDK or DPDK deployments. Download Admin separately for your management machine."
            : zh
              ? "所有预编译包均要求 Linux 6.1+、可用的 io_uring 和兼容 Ubuntu 24.04 的 glibc；即使选择 SPDK / DPDK，也需要 io_uring。"
              : "All prebuilt packages require Linux 6.1+, usable io_uring, and Ubuntu 24.04-compatible glibc, including deployments using SPDK / DPDK."}
        </p>
        <a
          className="text-link"
          href={`${source}/README.md#release-hardware-and-platform-requirements`}
        >
          {zh
            ? "完整硬件与平台要求"
            : "Full hardware and platform requirements"}{" "}
          ↗
        </a>
      </section>
      {[...new Set(downloadPackages.map((p) => p.variant))].map((variant) => (
        <section
          className="download-section"
          key={variant}
          aria-labelledby={`variant-${variant}`}
        >
          <div className="section-heading">
            <div>
              <p className="eyebrow">
                {variant === "admin"
                  ? zh
                    ? "管理机"
                    : "MANAGEMENT MACHINE"
                  : variant === "minimal"
                    ? zh
                      ? "从这里开始"
                      : "START HERE"
                    : zh
                      ? "启用 SPDK / DPDK"
                      : "FOR SPDK / DPDK"}
              </p>
              <h2 id={`variant-${variant}`}>
                {variant === "admin"
                  ? "Admin"
                  : variant === "minimal"
                    ? "Minimal"
                    : "Standard"}
              </h2>
            </div>
          </div>
          <p className="section-description">
            {variant === "admin"
              ? zh
                ? "含浏览器管理界面、Node.js 和 lavik-ctl。解压后运行 ./lavik-admin。"
                : "Includes the browser UI, Node.js and lavik-ctl. Extract the archive and run ./lavik-admin."
              : variant === "standard" &&
                  stable &&
                  releases[version].bundledLibraries
                ? zh
                  ? "包含 SPDK 和 DPDK，需要 x86-64-v2 或 ARMv8-A + CRC32。默认使用内核 TCP 和 io_uring。"
                  : "Includes SPDK and DPDK. Requires x86-64-v2 or ARMv8-A + CRC32. Defaults to kernel TCP and io_uring."
                : variant === "minimal"
                  ? zh
                    ? "内核 TCP / io_uring，使用编译器默认 CPU 目标。适合快速开始，也用于本站的本地 Docker 命令与客户端验证。"
                    : "Kernel TCP / io_uring with compiler-default CPU targets. Use this for the quick start; it is also the package variant used for this site's local Docker command and client checks."
                  : zh
                    ? "包含 DPDK 网络和 SPDK 存储支持。要求 x86-64-v2 或 ARMv8-A + CRC32，以及 NUMA / UUID 运行库。默认使用内核 TCP / io_uring；需单独配置并显式启用 DPDK / SPDK。"
                    : "Includes DPDK networking and SPDK storage. Requires x86-64-v2 or ARMv8-A + CRC32, plus NUMA / UUID runtime libraries. Defaults to kernel TCP / io_uring; provision and explicitly select DPDK / SPDK to use them."}
          </p>
          <div className="download-grid">
            {downloadPackages
              .filter((p) => p.variant === variant)
              .map((pkg) => (
                <article className="download-card" key={pkg.filename}>
                  <div className="card-topline">
                    <span>Linux</span>
                    <span>{(pkg.size / 1024 / 1024).toFixed(1)} MiB</span>
                  </div>
                  <h3>{pkg.arch === "x86_64" ? "x86-64" : "ARM64"}</h3>
                  <p className="architecture-label">
                    {pkg.arch === "x86_64"
                      ? "AMD / Intel · x86_64"
                      : "AArch64 · aarch64"}
                  </p>
                  <a className="button" href={pkg.url}>
                    {zh ? "下载" : "Download"}{" "}
                    {variant === "admin"
                      ? "Admin"
                      : variant === "minimal"
                        ? "Minimal"
                        : "Standard"}{" "}
                    ↓
                  </a>
                  <p className="download-filename">{pkg.filename}</p>
                  <details>
                    <summary>
                      {zh
                        ? "SHA-256 与安装命令"
                        : "SHA-256 & installation commands"}
                    </summary>
                    <p>
                      <a className="text-link" href={pkg.checksumUrl}>
                        {zh ? "下载校验和文件" : "Download checksum file"} ↗
                      </a>
                    </p>
                    <code className="checksum-value">{pkg.sha256}</code>
                    <CopyCode locale={locale} code={pkg.commands} />
                    <Link
                      className="text-link"
                      href={`/${locale}/docs/${version}/${variant === "admin" ? "lavik-admin" : "quick-start"}/`}
                    >
                      {variant === "admin"
                        ? zh
                          ? "启动 Admin"
                          : "Start Admin"
                        : zh
                          ? "下一步：启动并连接 Lavik"
                          : "Next: start and connect to Lavik"}{" "}
                      →
                    </Link>
                  </details>
                </article>
              ))}
          </div>
        </section>
      ))}
      <section className="resource-next">
        <div>
          <h2>{zh ? "从源码构建" : "Build from source"}</h2>
          <p>
            {zh
              ? "使用固定版本的构建指南了解依赖项与 CPU 优化。该指南中的构建流程不属于本站本地命令与客户端测试的验证范围。"
              : "Use the pinned build guide for dependencies and CPU-specific optimizations. Its build procedures are outside this site's local command and client verification."}
          </p>
        </div>
        <a
          className="text-link"
          href={`${source}/docs/operations/building-and-packaging.md`}
        >
          {zh ? "构建与打包指南" : "Building and packaging"} ↗
        </a>
      </section>
    </main>
  );
}
