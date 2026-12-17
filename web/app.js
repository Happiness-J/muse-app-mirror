(function () {
  "use strict";

  var config = window.MUSE_MIRROR_CONFIG || {};
  var lang = "zh";
  var latestRelease = null;
  var latestRepo = "";

  var copy = {
    zh: {
      repo: "GitHub 仓库",
      navInstall: "安装",
      navVerify: "校验",
      navFaq: "常见问题",
      navStore: "Microsoft Store",
      badge: "非官方开源镜像",
      theme: "深色",
      themeOn: "浅色",
      feat1: "官方原样",
      feat2: "SHA-256 校验",
      feat3: "每 6 小时跟新版",
      feat4: "一条命令安装",
      card1t: "官方原样",
      card1b: "安装包从 Microsoft Store 原样下载，字节不改，数字签名还在。",
      card2t: "SHA-256 可校验",
      card2b: "每个文件都有公开的 SHA-256。对不上就不要安装。",
      card3t: "自动跟新版",
      card3b: "每 6 小时探测一次官方新版本。有新包才发布，旧版本仍保留。",
      card4t: "一条命令安装",
      card4b: "PowerShell 里贴一行：先核对，再装运行库，最后装 Muse。",
      hashLabel: "主包文件名",
      hashWaiting: "读取 Release 后显示主包文件名。SHA-256 在下方校验文件里，一行一个。",
      title: "Muse for Windows\n直链下载",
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
      commandNote: "粘贴到 Windows PowerShell 后回车。脚本下载最新一版，核对每个文件，再安装。文件放在你的用户文件夹里的 MuseAppMirror。装好后最后一行是绿色的 Muse installed。这是非官方镜像，不修改官方包。",
      guideTitle: "第一次安装，照着做",
      guideOnlineTitle: "推荐：一条命令",
      guideOfflineTitle: "或者：手动下载",
      stepsOnline: [
        "打开开始菜单，输入 PowerShell，打开蓝色的 Windows PowerShell。不必用管理员。",
        "点进蓝色窗口，确认光标在一行 PS C:\\...> 后面，把上面那一整行一次贴进去，按回车。如果红字问你要不要运行网上的脚本，输入 Y 再回车。",
        "等它自己跑完。文件会下到你的用户文件夹里的 MuseAppMirror。主包大约 212 MB。",
        "看到绿色的 Muse installed. Launch it from the Start menu. 后，到开始菜单打开 Muse。第一次会停在欢迎页，用你自己的 Meta 账号登录。"
      ],
      stepsOffline: [
        "在本页或 Release 的 Assets 里，把 Facebook.Muse 开头的 .msixbundle、两个 Windows App Runtime（x64 和 arm64）、SHA256SUMS-windows.txt，以及 Install-Muse.ps1，下到同一个新文件夹。",
        "在那个文件夹的地址栏输入 powershell 并回车。把下面这一整行贴进去再回车，不要加 -Online。",
        "脚本先核对每个文件。有一个对不上就停，不会安装。核对通过后，它只装和这台电脑匹配的那个运行库，再装 Muse。",
        "不想用脚本就先双击带 x64 的 .appx（ARM 电脑用带 arm64 的），再双击 .msixbundle。只双击主包会被 Windows 拒绝。"
      ],
      doneTitle: "怎么确认装好了",
      done: "最后一行是绿色的 Muse installed，或者写着 already installed. Nothing changed。开始菜单能搜到 Muse 并打开。在 PowerShell 里运行 Get-AppxPackage Facebook.Muse，Status 为 Ok 就是登记成功。装好只对当前这个 Windows 账户有效。",
      errorsTitle: "常见报错",
      errors: [
        "找不到 SHA256SUMS 或 Missing file：四个文件不在同一个文件夹，回到 Release 重新下全。",
        "SHA-256 mismatch：有个文件下坏了，删掉那个文件再下一次。脚本不会继续安装。",
        "Could not download：网络断了。同一条命令再跑一次，已经下完的文件不会重下。",
        "提示管理员阻止，或这是公司、学校电脑：要管理员允许，本页不能绕过。",
        "窗口打开了但里面是白的：多见于只有虚拟显卡的虚拟机。普通电脑上同一个已安装的包会显示欢迎页。"
      ],
      infoTitle: "安装包信息",
      factId: "包标识",
      factArchLabel: "架构",
      factArch: "x64 / ARM64",
      factOsLabel: "系统要求",
      factOs: "Windows 10 19041+ / Windows 11",
      factDep: "依赖",
      factSrcLabel: "来源",
      factSrc: "Microsoft Store（原样镜像）",
      stepsTitle: "第一次安装，照着做",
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
      navInstall: "Install",
      navVerify: "Verify",
      navFaq: "FAQ",
      navStore: "Microsoft Store",
      badge: "Unofficial open-source mirror",
      theme: "Dark",
      themeOn: "Light",
      feat1: "Unchanged official package",
      feat2: "SHA-256 checksums",
      feat3: "Checked every 6 hours",
      feat4: "One-command install",
      card1t: "Unchanged bytes",
      card1b: "The installer is the Microsoft Store package as published. The signature stays intact.",
      card2t: "SHA-256 you can check",
      card2b: "Every file has a published SHA-256. If it does not match, do not install.",
      card3t: "Follows new versions",
      card3b: "The official catalog is probed every 6 hours. A release is published only when the package is new.",
      card4t: "One command",
      card4b: "Paste one line in PowerShell. It checks the files, installs the runtime, then installs Muse.",
      hashLabel: "Package file name",
      hashWaiting: "The package file name appears after the Release loads. SHA-256 is in the checksum file below, one line per file.",
      title: "Muse for Windows\ndirect download",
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
      commandNote: "Paste into Windows PowerShell and press Enter. The script downloads the latest version, checks every file, then installs. Files go in MuseAppMirror inside your user folder. The last line is green: Muse installed. This is an unofficial mirror and it does not modify the official package.",
      guideTitle: "First install, step by step",
      guideOnlineTitle: "Recommended: one command",
      guideOfflineTitle: "Or: download the files yourself",
      stepsOnline: [
        "Open Start, type PowerShell, and open the blue Windows PowerShell. You do not need administrator.",
        "Click the blue window, check the cursor is after a line like PS C:\\...>, paste the whole line above once, and press Enter. If red text asks whether to run a script from the internet, type Y and press Enter.",
        "Wait. It continues on its own. Files are saved in MuseAppMirror inside your user folder. The Muse package is about 212 MB.",
        "When you see the green line Muse installed. Launch it from the Start menu., open Muse from Start. The first launch stops on a welcome page; sign in with your own Meta account."
      ],
      stepsOffline: [
        "From this page or the Release Assets, download the .msixbundle whose name starts with Facebook.Muse, both Windows App Runtime packages (x64 and arm64), SHA256SUMS-windows.txt, and Install-Muse.ps1 into one new folder.",
        "Click that folder's address bar, type powershell, and press Enter. Paste the line below and press Enter. Do not add -Online.",
        "The script checks every file first. If one does not match, it stops and does not install. It then installs only the runtime that matches this PC, then Muse.",
        "To click instead of using the script, double-click the .appx whose name contains x64 first (arm64 on an ARM PC), then double-click the .msixbundle. The main package alone is refused."
      ],
      doneTitle: "How to tell it installed",
      done: "The last line is green Muse installed, or it says already installed. Nothing changed. Start search finds Muse and it opens. In PowerShell, Get-AppxPackage Facebook.Muse shows Status Ok when Windows registered it. The install applies only to the Windows account you used.",
      errorsTitle: "Common errors",
      errors: [
        "SHA256SUMS was not found, or Missing file: the files are not in the same folder. Download all four from the Release again.",
        "SHA-256 mismatch: one file is incomplete. Delete that file and download it again. The script will not continue.",
        "Could not download: the network dropped. Run the same command again. Finished files are not downloaded again.",
        "Windows says an administrator blocked it, or this is a work or school PC: an administrator has to allow it. This page cannot bypass that.",
        "The window opens but stays white inside: that showed up on a virtual machine with only a basic virtual display. On a normal PC the same installed package shows the welcome page."
      ],
      infoTitle: "Package",
      factId: "Identity",
      factArchLabel: "Architecture",
      factArch: "x64 / ARM64",
      factOsLabel: "Requires",
      factOs: "Windows 10 19041+ / Windows 11",
      factDep: "Dependency",
      factSrcLabel: "Source",
      factSrc: "Microsoft Store (unmodified mirror)",
      stepsTitle: "First install, step by step",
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


  function breakableName(name) {
    var frag = document.createDocumentFragment();
    String(name).split(/([._])/).forEach(function (part) {
      frag.appendChild(document.createTextNode(part));
      if (part === "." || part === "_") {
        frag.appendChild(document.createElement("wbr"));
      }
    });
    return frag;
  }

  function fillBreakable(element, name) {
    if (!element) return;
    element.textContent = "";
    element.appendChild(breakableName(name));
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
      mainMeta.textContent = "";
      mainMeta.appendChild(document.createTextNode(formatBytes(mainAsset.size) + " · "));
      mainMeta.appendChild(breakableName(mainAsset.name));
      fillBreakable(byId("hash-value"), mainAsset.name);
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


  function fillList(id, sentences) {
    var list = byId(id);
    if (!list || !sentences) return;
    clearElement(list);
    sentences.forEach(function (sentence) {
      var item = document.createElement("li");
      item.textContent = sentence;
      if (sentence.indexOf("不要加 -Online") !== -1 || sentence.indexOf("Do not add -Online") !== -1) {
        var code = document.createElement("code");
        code.id = "offline-command";
        code.className = "command-inline";
        code.textContent = "powershell -ExecutionPolicy Bypass -File .\\Install-Muse.ps1";
        item.appendChild(code);
      }
      list.appendChild(item);
    });
  }

  function fillSteps() {
    var strings = t();
    fillList("steps-online", strings.stepsOnline);
    fillList("steps-offline", strings.stepsOffline);
    fillList("guide-errors", strings.errors);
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
    textOf("nav-install", strings.navInstall);
    textOf("nav-verify", strings.navVerify);
    textOf("nav-faq", strings.navFaq);
    textOf("nav-store", strings.navStore);
    textOf("badge", strings.badge);
    textOf("feat-1", strings.feat1);
    textOf("feat-2", strings.feat2);
    textOf("feat-3", strings.feat3);
    textOf("feat-4", strings.feat4);
    textOf("card-1-title", strings.card1t);
    textOf("card-1-body", strings.card1b);
    textOf("card-2-title", strings.card2t);
    textOf("card-2-body", strings.card2b);
    textOf("card-3-title", strings.card3t);
    textOf("card-3-body", strings.card3b);
    textOf("card-4-title", strings.card4t);
    textOf("card-4-body", strings.card4b);
    textOf("hash-label", strings.hashLabel);
    if (!latestRelease) textOf("hash-value", strings.hashWaiting);
    var themeButton = byId("theme-toggle");
    if (themeButton && themeButton.dataset.mode !== "busy") {
      var darkNow = document.documentElement.getAttribute("data-theme") === "dark"
        || (!document.documentElement.hasAttribute("data-theme") && window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches);
      themeButton.textContent = darkNow ? strings.themeOn : strings.theme;
    }
    var heroTitle = byId("hero-title");
    if (heroTitle) {
      heroTitle.textContent = "";
      var parts = String(strings.title).split("\n");
      parts.forEach(function (part, index) {
        if (index) heroTitle.appendChild(document.createElement("br"));
        var span = document.createElement("span");
        span.textContent = part;
        heroTitle.appendChild(span);
      });
    }
    textOf("hero-lead", strings.lead);
    textOf("download-title", strings.downloadTitle);
    textOf("release-page-link", strings.releasePage);
    if (!latestRelease) {
      textOf("main-download-label", strings.downloadWaiting);
      textOf("main-download-meta", strings.waitingMeta);
    }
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
    textOf("steps-title", strings.guideTitle || strings.stepsTitle);
    textOf("guide-online-title", strings.guideOnlineTitle);
    textOf("guide-offline-title", strings.guideOfflineTitle);
    textOf("guide-done-title", strings.doneTitle);
    textOf("guide-done", strings.done);
    textOf("guide-errors-title", strings.errorsTitle);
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

  function bindTheme() {
    var root = document.documentElement;
    var button = byId("theme-toggle");
    var stored = "";
    try { stored = window.localStorage.getItem("muse-mirror-theme") || ""; } catch (error) { stored = ""; }
    if (stored === "dark" || stored === "light") root.setAttribute("data-theme", stored);
    function syncLabel() {
      if (!button) return;
      var darkNow = root.getAttribute("data-theme") === "dark"
        || (!root.hasAttribute("data-theme") && window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches);
      button.textContent = darkNow ? t().themeOn : t().theme;
      button.setAttribute("aria-pressed", darkNow ? "true" : "false");
    }
    syncLabel();
    if (button && !button.dataset.bound) {
      button.dataset.bound = "1";
      button.addEventListener("click", function () {
        var darkNow = root.getAttribute("data-theme") === "dark"
          || (!root.hasAttribute("data-theme") && window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches);
        var next = darkNow ? "light" : "dark";
        root.setAttribute("data-theme", next);
        try { window.localStorage.setItem("muse-mirror-theme", next); } catch (error) {}
        syncLabel();
      });
    }
  }

  function bindHashCopy() {
    var button = byId("copy-hash");
    var target = byId("hash-value");
    if (!button || !target || button.dataset.bound) return;
    button.dataset.bound = "1";
    button.addEventListener("click", function () {
      var text = target.textContent || "";
      var done = function () {
        button.textContent = t().copied;
        window.setTimeout(function () { button.textContent = t().copy; }, 1600);
      };
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(done).catch(function () {
          button.textContent = t().copyFailed;
        });
      }
    });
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

  bindTheme();
  bindHashCopy();
  bindLanguage();
  load();
})();
