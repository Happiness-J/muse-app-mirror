(function () {
  "use strict";

  var config = window.MUSE_MIRROR_CONFIG || {};
  var lang = "zh";
  var latestRelease = null;
  var latestRepo = "";

  var copy = {
    zh: {
      repo: "GitHub 仓库",
      badge: "非官方开源镜像",
      title: "Muse for Windows 直链下载",
      lead: "原样镜像 Microsoft Store 中的官方安装包，保留原始签名，提供可直接下载的 .msixbundle、依赖包、SHA-256 校验与机器可读版本清单。",
      downloadTitle: "最新版本",
      releasePage: "查看 Release 页面",
      loading: "正在获取最新版本信息…",
      downloadWaiting: "下载 Muse 安装包",
      waitingMeta: "等待 Release 数据",
      depLabel: "安装依赖：",
      verifyLabel: "校验与脚本：",
      commandLabel: "一行安装（Windows PowerShell）",
      copy: "复制",
      copied: "已复制",
      copyFailed: "复制失败",
      commandNote: "脚本会下载最新 Release 的安装包，核对 SHA-256 后再安装。已安装时重跑同一行会覆盖升级到当前最新版。这是非官方镜像，不修改官方包。",
      infoTitle: "安装包信息",
      factId: "包标识",
      factArchLabel: "架构",
      factArch: "x64 / ARM64",
      factOsLabel: "系统要求",
      factOs: "Windows 10 19041+ / Windows 11",
      factDep: "依赖",
      factSrcLabel: "来源",
      factSrc: "Microsoft Store（原样镜像）",
      stepsTitle: "怎么安装",
      steps: [
        "下载对应架构的 Windows App Runtime 依赖包并安装。",
        "双击 .msixbundle 调起 App Installer，或运行 Release 中的 Install-Muse.ps1。",
        "安装完成后从开始菜单打开 Muse，并登录 Meta 账号。"
      ],
      verifyTitle: "如何验证",
      verifyNote: "签名状态应为 Valid。本项目不修改官方安装包，也不绕过账号、地区或组织策略限制。",
      noticeLabel: "声明：",
      notice: "本项目与 Meta、Microsoft 无关联，仅提供公开可下载的官方安装包镜像。Muse 的账号、服务地区与功能可用性由 Meta 官方决定；若你的地区可直接使用 Microsoft Store，请优先使用官方商店。",
      footer: "Muse App Mirror · 代码以 MIT 许可开源，安装包版权归其各自权利人所有。",
      version: "版本 ",
      published: "发布于 ",
      downloadLabel: "下载 Muse ",
      downloadSuffix: " 安装包",
      noBundle: "Release 中没有找到 .msixbundle 文件，请检查镜像工作流输出。",
      noDeps: "此 Release 未附带依赖包",
      checksum: "SHA-256 校验和",
      ready: "已找到 ",
      readyMid: "：安装包与 ",
      readyEnd: " 个发布文件已就绪。",
      noRepo: "尚未配置 GitHub 仓库。请在 web/config.js 中填写 repo（例如 \"yourname/muse-app-mirror\"），或通过 GitHub Pages 访问本页面。",
      fetchFail: "读取最新 Release 失败：",
      fetchFailMid: "。请直接前往 ",
      openReleases: "打开 Releases 页面",
      fetchFailEnd: " 下载。",
      locale: "zh-CN"
    },
    en: {
      repo: "GitHub repo",
      badge: "Unofficial open-source mirror",
      title: "Direct download for Muse on Windows",
      lead: "Mirrors the official Microsoft Store package unchanged, keeps the original signature, and offers a direct .msixbundle, dependency packages, SHA-256 checksums, and a machine-readable manifest.",
      downloadTitle: "Latest version",
      releasePage: "View the Release",
      loading: "Reading the GitHub Release…",
      downloadWaiting: "Download the Muse package",
      waitingMeta: "Waiting for Release data",
      depLabel: "Dependencies:",
      verifyLabel: "Checksums and script:",
      commandLabel: "One-line install (Windows PowerShell)",
      copy: "Copy",
      copied: "Copied",
      copyFailed: "Copy failed",
      commandNote: "The script downloads the latest Release, checks SHA-256, then installs. Run the same line again to upgrade in place. This is an unofficial mirror and it does not modify the official package.",
      infoTitle: "Package",
      factId: "Identity",
      factArchLabel: "Architecture",
      factArch: "x64 / ARM64",
      factOsLabel: "Requires",
      factOs: "Windows 10 19041+ / Windows 11",
      factDep: "Dependency",
      factSrcLabel: "Source",
      factSrc: "Microsoft Store (unmodified mirror)",
      stepsTitle: "Install",
      steps: [
        "Download and install the Windows App Runtime dependency for your architecture.",
        "Double-click the .msixbundle to open App Installer, or run Install-Muse.ps1 from the Release.",
        "Open Muse from the Start menu and sign in with a Meta account."
      ],
      verifyTitle: "Verify",
      verifyNote: "Signature status should be Valid. This project does not modify the official package and does not bypass account, region, or organization policy.",
      noticeLabel: "Notice:",
      notice: "Not affiliated with Meta or Microsoft. This page only mirrors a publicly downloadable official installer. Muse accounts, regions, and features are decided by Meta. If the Microsoft Store works where you are, use the Store.",
      footer: "Muse App Mirror · code is MIT; installer copyrights stay with their owners.",
      version: "Version ",
      published: "Published ",
      downloadLabel: "Download Muse ",
      downloadSuffix: "",
      noBundle: "This Release has no .msixbundle. Check the mirror workflow output.",
      noDeps: "This Release has no dependency packages",
      checksum: "SHA-256 checksums",
      ready: "Found ",
      readyMid: ": the package and ",
      readyEnd: " release files are ready.",
      noRepo: "No GitHub repository is configured. Set repo in web/config.js (for example \"yourname/muse-app-mirror\"), or open this page on GitHub Pages.",
      fetchFail: "Could not read the latest Release: ",
      fetchFailMid: ". Go to ",
      openReleases: "the Releases page",
      fetchFailEnd: " to download.",
      locale: "en-US"
    }
  };

  function t() {
    return copy[lang] || copy.zh;
  }

  function textOf(id, value) {
    var element = byId(id);
    if (element) element.textContent = value;
  }

  function inferRepo() {
    if (typeof config.repo === "string" && config.repo.trim()) {
      return config.repo.trim();
    }
    var host = window.location.hostname || "";
    if (host.endsWith(".github.io")) {
      var owner = host.slice(0, -".github.io".length);
      var segments = window.location.pathname.split("/").filter(Boolean);
      if (segments.length > 0) {
        return owner + "/" + segments[0];
      }
    }
    return "";
  }

  function byId(id) {
    return document.getElementById(id);
  }

  function setStatus(message, kind) {
    var element = byId("status");
    if (!element) return;
    element.textContent = message;
    element.className = "status" + (kind ? " " + kind : "");
  }

  function formatBytes(bytes) {
    if (typeof bytes !== "number" || !isFinite(bytes) || bytes <= 0) return "";
    var units = ["B", "KB", "MB", "GB"];
    var value = bytes;
    var index = 0;
    while (value >= 1024 && index < units.length - 1) {
      value = value / 1024;
      index += 1;
    }
    return value.toFixed(index === 0 ? 0 : 1) + " " + units[index];
  }

  function formatDate(value) {
    if (!value) return "";
    var date = new Date(value);
    if (isNaN(date.getTime())) return value;
    return date.toLocaleString(t().locale, { dateStyle: "medium", timeStyle: "short" });
  }

  function createAssetLink(asset, label) {
    var link = document.createElement("a");
    link.className = "asset-link";
    link.href = asset.browser_download_url;
    link.target = "_blank";
    link.rel = "noreferrer";
    link.textContent = label || asset.name;
    return link;
  }

  function architectureFromName(name) {
    var match = /_(x64|arm64|arm)__/i.exec(name);
    if (!match) return "";
    var arch = match[1].toLowerCase();
    return arch === "arm" ? "arm64" : arch;
  }

  function clearElement(element) {
    while (element.firstChild) {
      element.removeChild(element.firstChild);
    }
  }

  function setRepoLinks(repo) {
    var repoUrl = "https://github.com/" + repo;
    ["repo-link", "repo-link-footer"].forEach(function (id) {
      var element = byId(id);
      if (element) element.href = repoUrl;
    });
    var releaseLink = byId("release-page-link");
    if (releaseLink) releaseLink.href = repoUrl + "/releases";
  }

  function renderRelease(repo, release) {
    var assets = Array.isArray(release.assets) ? release.assets : [];
    var mainAsset = assets.find(function (asset) {
      return /\.msixbundle$/i.test(asset.name);
    });
    var version = String(release.tag_name || "").replace(/^muse-app-/, "") || release.tag_name || "unknown";

    var meta = byId("release-meta");
    if (meta) {
      var parts = [t().version + version];
      if (release.published_at) parts.push(t().published + formatDate(release.published_at));
      meta.textContent = parts.join(" · ");
    }

    var mainButton = byId("main-download");
    var mainLabel = byId("main-download-label");
    var mainMeta = byId("main-download-meta");
    if (mainAsset && mainButton && mainLabel && mainMeta) {
      mainButton.href = mainAsset.browser_download_url;
      mainButton.classList.remove("disabled");
      mainButton.removeAttribute("aria-disabled");
      mainButton.setAttribute("target", "_blank");
      mainButton.setAttribute("rel", "noreferrer");
      mainLabel.textContent = t().downloadLabel + version + t().downloadSuffix;
      mainMeta.textContent = mainAsset.name + " · " + formatBytes(mainAsset.size);
    } else {
      setStatus(t().noBundle, "error");
      return;
    }

    var dependencies = byId("dependencies");
    if (dependencies) {
      clearElement(dependencies);
      var runtimeAssets = assets.filter(function (asset) {
        return /^Microsoft\.WindowsAppRuntime\./i.test(asset.name);
      });
      if (runtimeAssets.length === 0) {
        var none = document.createElement("span");
        none.className = "muted";
        none.textContent = t().noDeps;
        dependencies.appendChild(none);
      } else {
        runtimeAssets.forEach(function (asset) {
          var arch = architectureFromName(asset.name);
          var label = "Windows App Runtime" + (arch ? " (" + arch + ")" : "") + " · " + formatBytes(asset.size);
          dependencies.appendChild(createAssetLink(asset, label));
        });
      }
    }

    var verification = byId("verification-links");
    if (verification) {
      clearElement(verification);
      var wanted = [
        { test: /^SHA256SUMS.*\.txt$/i, label: t().checksum },
        { test: /^release-manifest\.json$/i, label: "release-manifest.json" },
        { test: /^Install-Muse\.ps1$/i, label: "Install-Muse.ps1" }
      ];
      wanted.forEach(function (item) {
        var asset = assets.find(function (candidate) {
          return item.test.test(candidate.name);
        });
        if (asset) verification.appendChild(createAssetLink(asset, item.label));
      });
      if (!verification.firstChild) {
        var none = document.createElement("span");
        none.className = "muted";
        none.textContent = "—";
        verification.appendChild(none);
      }
    }

    var releaseLink = byId("release-page-link");
    if (releaseLink) releaseLink.href = "https://github.com/" + repo + "/releases/tag/" + encodeURIComponent(release.tag_name || "");
    if (release.html_url) {
      var page = byId("release-page-link");
      if (page) page.href = release.html_url;
    }

    setStatus(t().ready + version + t().readyMid + assets.length + t().readyEnd, "ok");
  }


  function fillSteps() {
    var list = byId("steps");
    if (!list) return;
    clearElement(list);
    t().steps.forEach(function (sentence, index) {
      var item = document.createElement("li");
      if (index === 1) {
        var parts = sentence.split(".msixbundle");
        item.appendChild(document.createTextNode(parts[0]));
        var code = document.createElement("code");
        code.textContent = ".msixbundle";
        item.appendChild(code);
        var rest = parts.slice(1).join(".msixbundle");
        var script = rest.split("Install-Muse.ps1");
        item.appendChild(document.createTextNode(script[0]));
        var code2 = document.createElement("code");
        code2.textContent = "Install-Muse.ps1";
        item.appendChild(code2);
        item.appendChild(document.createTextNode(script.slice(1).join("Install-Muse.ps1")));
      } else {
        item.textContent = sentence;
      }
      list.appendChild(item);
    });
  }

  function applyLanguage() {
    var strings = t();
    document.documentElement.lang = lang === "en" ? "en" : "zh-CN";
    document.title = lang === "en"
      ? "Muse App Mirror — Windows direct download"
      : "Muse App Mirror — Windows 直链下载";
    var description = document.querySelector('meta[name="description"]');
    if (description) {
      description.setAttribute("content", lang === "en"
        ? "Unofficial open-source mirror of Muse for Windows: the official Microsoft Store package, unchanged, with direct links, SHA-256, and signature checks. Not affiliated with Meta or Microsoft."
        : "Muse for Windows 的非官方开源镜像：原样搬运 Microsoft Store 官方安装包，提供直链、SHA-256 和签名校验。与 Meta、Microsoft 无关联。");
    }
    textOf("repo-link", strings.repo);
    textOf("badge", strings.badge);
    textOf("hero-title", strings.title);
    textOf("hero-lead", strings.lead);
    textOf("download-title", strings.downloadTitle);
    textOf("release-page-link", strings.releasePage);
    textOf("main-download-label", strings.downloadWaiting);
    textOf("main-download-meta", strings.waitingMeta);
    textOf("dep-label", strings.depLabel);
    textOf("verify-label", strings.verifyLabel);
    textOf("command-label", strings.commandLabel);
    var copyButton = byId("copy-command");
    if (copyButton && copyButton.textContent !== strings.copied && copyButton.textContent !== strings.copyFailed) {
      copyButton.textContent = strings.copy;
    }
    textOf("command-note", strings.commandNote);
    textOf("info-title", strings.infoTitle);
    textOf("fact-id-label", strings.factId);
    textOf("fact-arch-label", strings.factArchLabel);
    textOf("fact-arch", strings.factArch);
    textOf("fact-os-label", strings.factOsLabel);
    textOf("fact-os", strings.factOs);
    textOf("fact-dep-label", strings.factDep);
    textOf("fact-src-label", strings.factSrcLabel);
    textOf("fact-src", strings.factSrc);
    textOf("steps-title", strings.stepsTitle);
    fillSteps();
    textOf("verify-title", strings.verifyTitle);
    textOf("verify-note", strings.verifyNote);
    textOf("notice-label", strings.noticeLabel);
    textOf("notice-text", strings.notice);
    textOf("footer-note", strings.footer);
    var zh = byId("lang-zh");
    var en = byId("lang-en");
    if (zh) zh.setAttribute("aria-pressed", lang === "zh" ? "true" : "false");
    if (en) en.setAttribute("aria-pressed", lang === "en" ? "true" : "false");
    var status = byId("status");
    if (status && !latestRelease) status.textContent = strings.loading;
    if (latestRelease && latestRepo) renderRelease(latestRepo, latestRelease);
  }

  function bindLanguage() {
    var stored = "";
    try { stored = window.localStorage.getItem("muse-mirror-lang") || ""; } catch (error) { stored = ""; }
    if (stored === "en" || stored === "zh") lang = stored;
    ["zh", "en"].forEach(function (code) {
      var button = byId("lang-" + code);
      if (!button || button.dataset.bound) return;
      button.dataset.bound = "1";
      button.addEventListener("click", function () {
        lang = code;
        try { window.localStorage.setItem("muse-mirror-lang", code); } catch (error) {}
        applyLanguage();
      });
    });
    applyLanguage();
  }

  function load() {
    var repo = inferRepo();
    if (!repo) {
      setStatus(t().noRepo, "error");
      return;
    }

    setRepoLinks(repo);
    var command = byId("install-command");
    if (command) {
      command.textContent =
        "& ([scriptblock]::Create((irm https://github.com/" +
        repo +
        "/releases/latest/download/Install-Muse.ps1))) -Online";
    }
    var copyButton = byId("copy-command");
    if (copyButton && command && !copyButton.dataset.bound) {
      copyButton.dataset.bound = "1";
      copyButton.addEventListener("click", function () {
        var text = command.textContent || "";
        var done = function () {
          copyButton.textContent = t().copied;
          window.setTimeout(function () {
            copyButton.textContent = t().copy;
          }, 1600);
        };
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(text).then(done).catch(function () {
            copyButton.textContent = t().copyFailed;
          });
        }
      });
    }

    fetch("https://api.github.com/repos/" + repo + "/releases/latest", {
      headers: { Accept: "application/vnd.github+json" }
    })
      .then(function (response) {
        if (!response.ok) {
          throw new Error("GitHub API HTTP " + response.status);
        }
        return response.json();
      })
      .then(function (release) {
        latestRelease = release;
        latestRepo = repo;
        renderRelease(repo, release);
      })
      .catch(function (error) {
        var fallback = "https://github.com/" + repo + "/releases";
        var link = document.createElement("a");
        link.href = fallback;
        link.target = "_blank";
        link.rel = "noreferrer";
        var status = byId("status");
        if (status) {
          status.className = "status error";
          status.textContent = t().fetchFail + error.message + t().fetchFailMid;
          link.textContent = t().openReleases;
          status.appendChild(link);
          status.appendChild(document.createTextNode(t().fetchFailEnd));
        }
      });
  }

  bindLanguage();
  load();
})();
