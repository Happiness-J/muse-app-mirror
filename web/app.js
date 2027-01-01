(function () {
  "use strict";

  if (document.documentElement && document.documentElement.classList) {
    document.documentElement.classList.add("js");
  }

  var config = window.MUSE_MIRROR_CONFIG || {};
  var reportHref = "https://github.com/Happiness-J/muse-app-mirror/issues/new?template=bug_report.yml";
  var lang = "zh";
  var latestRelease = null;
  var latestRepo = "";
  var loadError = null;
  // Last published package, used only when /releases/latest cannot be read.
  // A release updates this object; the page test fails if it lags GitHub latest.
  var bundledRelease = {"version":"7.19.0.0","published_at":"2026-12-25T03:05:00Z","name":"Facebook.Muse_7.19.0.0_neutral_._8xx8rvfyw5nnt.msixbundle","size":227714195};
  var lastProbeAt = "";
  var placeHeaderOffset = function () {};

  var copy = {
    zh: {
      pageTitle: "Muse 下载：Windows 安装（非官方镜像，不是微软商店入口）",
      description: "Muse Windows 下载与安装页。微软商店打不开、或商店里搜不到时用这一页，也不改系统地区。一条 Windows PowerShell 命令安装官方包，字节不改，带 SHA-256。手机和平板不能装。这是非官方镜像，与 Meta、Microsoft 无关。",
      ogTitle: "Muse for Windows 电脑，直链下载（手机不能装）",
      ogDescription: "非官方镜像。一条 Windows PowerShell 命令安装官方包。只在 Windows 电脑上安装。手机和平板不能装，把链接转到电脑再打开。安装包按 Microsoft Store 原样提供，可核对 SHA-256，不改签名。",
      imageAlt: "Muse App Mirror, an unofficial mirror. One Windows PowerShell command installs the official package. Not affiliated with Meta or Microsoft. 非官方镜像。一条 Windows PowerShell 命令。",
      theme: "深色",
      themeOn: "浅色",
      themeLabel: "切换为深色",
      themeLabelOn: "切换为浅色",
      eyebrow: "只在 Windows 电脑上安装。手机和平板不能装。",
      title: "不用微软商店，装 Muse",
      lead: "官方 Windows 安装包原样镜像，非官方。商店里搜不到时也能用，也不改系统地区。先二选一：点下面的下载钮直接下安装包，或复制那一行 PowerShell 命令，贴进 Windows PowerShell 回车。",
      loading: "版本号要等这一页的脚本读到。没有脚本时，下面这一钮打开最新 Release。",
      loadingFailed: "版本没读到。下载钮改用页面记下的最近一版。",
      bundledNote: "（页面记下的最近一版）",
      downloadPending: "正在读取这一版",
      pendingMeta: "读到版本后，这一钮换成这一版主包。",
      assetPick: "到 Release 的 Assets 里，下名字以 Facebook.Muse_ 开头、以 .msixbundle 结尾的那一个。不要按下拉列表的第一行。uploading- 开头的名字不是安装包。",
      downloadWaiting: "下载 Muse 安装包",
      waitingMeta: "没有脚本时，这一钮打开最新 Release。",
      downloadLabel: "下载 Muse ",
      downloadSuffix: "",
      commandLabel: "一行命令",
      commandNote: "贴进 Windows PowerShell，回车。",
      stepsTitle: "三步",
      step1: "下载，或复制上面这一行。",
      step2: "在已经打开的 Windows PowerShell 里回车。普通窗口就够，不必用管理员。",
      step3: "从开始菜单打开 Muse。第一次打开会停在欢迎页，要点登录。",
      failLine: "失败时脚本会打印原因和下一步。",
      verifyTitle: "校验",
      verifyLineBefore: "打出来的是小写，要和 ",
      verifyLineAfter: " 里该文件那一行相同。第二行用 Format-List，Status 应为 Valid，StatusMessage 应为 Signature verified.，签发者 CN 是 Microsoft Marketplace CA（后面是结尾、逗号或空格，CAB 不算）。叶子的 Not After 早于今天，有时间戳且 Status 仍是 Valid 时，签名仍然有效。不要关掉证书检查。对不上就不要安装。",
      manualSummary: "手动下载",
      manualRelease: "Release 资产",
      faqTitle: "常见问题",
      faq5q: "怎么更新",
      faq5a: "已经装过时，再贴上面同一条命令，回车。它跟最新版。已经是这一版时，窗口写 Muse 这一版 is already installed，Nothing changed。不要去卸 Windows App Runtime。",
      faq1q: "怎么卸载",
      faq1a: "当前账户执行 Get-AppxPackage Facebook.Muse | Remove-AppxPackage。卸完要再装，把上面那一整行再贴一次。脚本发现这个账户没有 Muse，会写出 Installing，退出码是 0。不要卸 Windows App Runtime。",
      faq2q: "手机能装吗",
      faq2a: "不能。手机和平板打得开这一页，但不能安装。把链接转到 Windows 电脑再打开。",
      faq3q: "这是微软商店吗",
      faq3aBefore: "不是。这是非官方镜像，不是微软商店入口。商店能用时请用 ",
      faq3aAfter: "。",
      faq4q: "没有 JavaScript 呢",
      faq4a: "上面的命令仍可复制。下载钮打开最新 Release。到 Assets 里下名字以 Facebook.Muse_ 开头、以 .msixbundle 结尾的那一个。不要按下拉列表的第一行。uploading- 开头的名字不是安装包。页首的中文、English、深色、浅色是普通链接，不用脚本。",
      noticeLabel: "声明：",
      notice: "本项目与 Meta、Microsoft 无关联。Muse 的账号、服务地区与功能可用性由 Meta 官方决定；本镜像不绕过账号、地区、授权或组织策略限制。若官方渠道可用，请优先使用 Microsoft Store。",
      footer: "Muse App Mirror · 代码以 MIT 许可开源，安装包版权归其各自权利人所有。",
      repo: "GitHub",
      repoFooter: "仓库",
      sitemap: "站点地图",
      official: "Muse 官网",
      badge: "非官方开源镜像",
      hashLabel: "主包文件名",
      hashWaiting: "读取 Release 后显示主包文件名。SHA-256 在下方校验文件里，一行一个。",
      copy: "复制",
      copyCommandLabel: "复制安装命令",
      copyNameLabel: "复制主包文件名",
      copied: "已复制",
      copiedNext: "已复制。贴进这一扇 PowerShell，回车。",
      copyFailed: "没复制上。用鼠标选中上面这一整行，再复制。",
      skip: "跳到主内容",
      version: "版本 ",
      published: "",
      checkedLabel: "探测 ",
      checkedMissing: "",
      neutralNote: "",
      noBundle: "这一版的 Release 里没有 .msixbundle 主包，按钮打不开安装包。",
      emptyBundle: "这一版的主包是 0 字节，按钮没有链接，不会下载。",
      emptyAsset: "0 字节，未提供下载",
      missingBundleMeta: "这一版没有主包，这一钮不会下载。",
      missingDownloadMeta: "这一版主包没有 https 下载地址，这一钮不会下载。",
      missingDownload: "这一版的主包没有 https 下载地址，按钮没有链接，不会下载。",
      noDeps: "此 Release 未附带依赖包",
      checksum: "SHA-256 校验和",
      manifest: "release-manifest.json",
      scriptFile: "安装脚本",
      ready: "",
      readyMid: "",
      readyEnd: "",
      noRepo: "尚未配置 GitHub 仓库。",
      fileListCleared: "版本号没读到，这一版的依赖和校验链接已清掉。",
      fetchFail: "读取最新 Release 失败：",
      fetchFailMid: "。请打开 ",
      openReleases: "最新 Release 页面",
      fetchFailEnd: "。",
      downloadBusy: "正在打开下载…",
      downloadFail: "下载还没准备好。请点 GitHub Release。",
      releasePage: "GitHub Release",
      newTab: "（新标签页）",
      langLabel: "语言",
      langCurrentZh: "中文，当前语言",
      langCurrentEn: "English",
      langChanged: "语言已切换为中文",
      locale: "zh-CN"
    },
    en: {
      pageTitle: "Muse download: Windows install (unofficial mirror, not the Microsoft Store entry)",
      description: "Muse for Windows download and install. Use this page when the Microsoft Store will not open, or when search in the Store finds nothing. It does not change the Windows region. One Windows PowerShell command installs the official package. The bytes are unchanged and SHA-256 is published. A phone or tablet cannot install it. Unofficial mirror. Not affiliated with Meta or Microsoft.",
      ogTitle: "Muse for Windows PCs, direct download (a phone cannot install it)",
      ogDescription: "Unofficial mirror. One Windows PowerShell command installs the official package. The signature is unchanged. Windows PC only. A phone or tablet cannot. Send the link to the PC, then open it there. The Store package is mirrored as published. Check SHA-256.",
      imageAlt: "Muse App Mirror, an unofficial mirror. One Windows PowerShell command installs the official package. Not affiliated with Meta or Microsoft.",
      theme: "Dark",
      themeOn: "Light",
      themeLabel: "Switch to dark",
      themeLabelOn: "Switch to light",
      eyebrow: "Installs on a Windows PC only. Phones and tablets cannot.",
      title: "Install Muse without the Microsoft Store",
      lead: "An unofficial mirror of the official Windows package. Store search can miss it, and this page does not change the Windows region. Install either way: click the download button below to get the package, or copy the one-liner on this page into PowerShell and press Enter.",
      loading: "The version waits for this page's script. Without that script, the button below opens the latest Release.",
      loadingFailed: "The version did not load. The download button uses the last version saved in this page.",
      bundledNote: " (last version saved in this page)",
      downloadPending: "Reading this version",
      pendingMeta: "This button waits for the version, then becomes this version's package.",
      assetPick: "On the Release Assets list, download the file whose name starts with Facebook.Muse_ and ends with .msixbundle. Do not take the first row. A name that starts with uploading- is not an installer.",
      downloadWaiting: "Download the Muse package",
      waitingMeta: "Without a script, this button opens the latest Release.",
      downloadLabel: "Download Muse ",
      downloadSuffix: "",
      commandLabel: "One command",
      commandNote: "Paste into Windows PowerShell and press Enter.",
      stepsTitle: "Three steps",
      step1: "Download, or copy the line above.",
      step2: "Press Enter in the Windows PowerShell window that is already open. A normal window is enough. Administrator is not required.",
      step3: "Open Muse from the Start menu. The first launch stops on a welcome page and asks you to sign in.",
      failLine: "On failure the script prints the reason and the next step.",
      verifyTitle: "Check",
      verifyLineBefore: "The printed hash is lowercase. It must match the line for that file in ",
      verifyLineAfter: ". The second line uses Format-List. Status should be Valid, StatusMessage should be Signature verified., and the issuer CN is Microsoft Marketplace CA (then the end, a comma, or a space; CAB does not count). A leaf Not After before today, with a timestamp and Status still Valid, means the signature is still good. Do not turn certificate checking off. If it does not match, do not install.",
      manualSummary: "Manual download",
      manualRelease: "Release assets",
      faqTitle: "FAQ",
      faq5q: "How to update",
      faq5a: "If Muse is already installed, paste the same command above and press Enter. It follows the latest release. When this version is already installed, the window says Muse and this version, then is already installed, and Nothing changed. Do not remove Windows App Runtime.",
      faq1q: "How to uninstall",
      faq1a: "For this account, run Get-AppxPackage Facebook.Muse | Remove-AppxPackage. To install it again after that, paste the same whole line again. The script sees that this account has no Muse, prints Installing, and the exit code is 0. Do not remove Windows App Runtime.",
      faq2q: "Can a phone install it?",
      faq2a: "No. A phone or tablet can open this page, but cannot install it. Send the link to a Windows PC.",
      faq3q: "Is this the Microsoft Store?",
      faq3aBefore: "No. This is an unofficial mirror, not the Microsoft Store entry. Use the ",
      faq3aAfter: " when it works.",
      faq4q: "What if JavaScript is off?",
      faq4a: "The command above can still be copied. The download button opens the latest Release. In Assets, download the file whose name starts with Facebook.Muse_ and ends with .msixbundle. Do not take the first row. A name that starts with uploading- is not an installer. At the top, 中文, English, 深色, and 浅色 are ordinary links and need no script.",
      noticeLabel: "Notice:",
      notice: "This project is not affiliated with Meta or Microsoft. Muse accounts, service regions, and feature availability are decided by Meta. This mirror does not bypass account, region, license, or organization policy. If the Microsoft Store is available, use that instead.",
      footer: "Muse App Mirror · Code is MIT licensed. Installer copyrights belong to their respective owners.",
      repo: "GitHub",
      repoFooter: "Repo",
      sitemap: "Sitemap",
      official: "Muse site",
      badge: "Unofficial open-source mirror",
      hashLabel: "Main package file name",
      hashWaiting: "The main package file name appears after the Release loads.",
      copy: "Copy",
      copyCommandLabel: "Copy the install command",
      copyNameLabel: "Copy the main package file name",
      copied: "Copied",
      copiedNext: "Copied. Paste it into this PowerShell window and press Enter.",
      copyFailed: "Not copied. Select the whole line above and copy it.",
      skip: "Skip to content",
      version: "Version ",
      published: "",
      checkedLabel: "Probed ",
      checkedMissing: "",
      neutralNote: "",
      noBundle: "This Release has no .msixbundle main package, so the button does not open an installer.",
      emptyBundle: "This version's main package is 0 bytes, so the button has no link and does not download.",
      emptyAsset: "0 bytes, no download",
      missingBundleMeta: "This version has no main package, so this button does not download.",
      missingDownloadMeta: "This version's main package has no https download address, so this button does not download.",
      missingDownload: "This version's main package has no https download address, so the button has no link and does not download.",
      noDeps: "This Release has no dependency packages",
      checksum: "SHA-256 checksums",
      manifest: "Release manifest",
      scriptFile: "Install script",
      ready: "",
      readyMid: "",
      readyEnd: "",
      noRepo: "No GitHub repository is configured.",
      fileListCleared: "The version did not load. This version's dependency and checksum links were cleared.",
      fetchFail: "Could not read the latest Release: ",
      fetchFailMid: ". Open ",
      openReleases: "the latest Release",
      fetchFailEnd: ".",
      downloadBusy: "Opening the download…",
      downloadFail: "The download is not ready. Open GitHub Release.",
      releasePage: "GitHub Release",
      newTab: " (new tab)",
      langLabel: "Language",
      langCurrentZh: "中文",
      langCurrentEn: "English, current language",
      langChanged: "Language changed to English",
      locale: "en"
    }
  };

  function t() {
    return copy[lang] || copy.zh;
  }

  function markNewTab(link) {
    if (!link || !link.appendChild || !link.getAttribute) return;
    if (link.getAttribute("target") !== "_blank") return;
    var visible = link.textContent || "";
    var marker = t().newTab;
    if (visible.slice(-marker.length) === marker) visible = visible.slice(0, -marker.length);
    link.textContent = visible;
    var note = document.createElement("span");
    note.className = "visually-hidden new-tab-note";
    note.textContent = marker;
    link.appendChild(note);
  }

  function textOf(id, value) {
    var element = byId(id);
    if (element) element.textContent = value;
  }

  function versionParts(version) {
    var match = /^(\d+)\.(\d+)\.(\d+)\.(\d+)$/.exec(String(version || ""));
    if (!match) return null;
    return [match[1], match[2], match[3], match[4]];
  }

  function ensureVersionDigits() {
    var meta = byId("release-meta");
    if (!meta) return null;
    var host = byId("version-digits");
    if (!host) {
      host = document.createElement("span");
      host.id = "version-digits";
      host.className = "version-digits";
      host.hidden = true;
      host.setAttribute("aria-hidden", "true");
    }
    if (host.parentNode !== meta) meta.appendChild(host);
    return host;
  }

  function versionLineName(meta) {
    var text = "";
    (meta.childNodes || []).forEach(function (node) {
      if (node.nodeType === 3) text += node.textContent || "";
      else if (node !== ensureVersionDigits()) text += node.textContent || "";
    });
    var host = byId("version-digits");
    var digits = "";
    if (host && !host.hidden) {
      digits = host.textContent || "";
      if (!/\d/.test(digits)) {
        var parts = [];
        Array.prototype.forEach.call(host.children || [], function (node) {
          if (String(node.tagName || node.nodeName || "").toLowerCase() !== "number-flow") return;
          var shown = [];
          var root = node.shadowRoot;
          if (root && root.querySelectorAll) {
            Array.prototype.forEach.call(root.querySelectorAll(".digit__num"), function (digit) {
              if (!digit.hasAttribute("inert")) shown.push(digit.textContent || "");
            });
          }
          if (!shown.length) {
            var fallback = node.value;
            if (fallback === undefined || fallback === null || fallback === "") fallback = node.textContent || "";
            shown.push(String(fallback));
          }
          parts.push(shown.join(""));
        });
        if (parts.length) digits = parts.join(".");
      }
    }
    return (text + digits).replace(/\s+/g, " ").trim();
  }

  function writeVersionLine(meta, text) {
    var host = ensureVersionDigits();
    meta.textContent = "";
    meta.appendChild(document.createTextNode(text));
    if (host) meta.appendChild(host);
  }

  function paintVersionDigits(version) {
    var host = ensureVersionDigits();
    if (!host) return;
    var parts = versionParts(version);
    host.hidden = !parts;
    if (parts) host.removeAttribute("aria-hidden");
    else host.setAttribute("aria-hidden", "true");
    if (!parts) {
      host.textContent = "";
      var cleared = byId("release-meta");
      if (cleared) cleared.removeAttribute("aria-label");
      return;
    }
    var existing = [];
    Array.prototype.forEach.call(host.children || [], function (node) {
      if (String(node.tagName || node.nodeName || "").toLowerCase() === "number-flow") existing.push(node);
    });
    if (existing.length === 4) {
      existing.forEach(function (node, index) {
        var next = Number(parts[index]);
        if (window.MuseNumberFlow && window.MuseNumberFlow.prefersReducedMotion && window.MuseNumberFlow.prefersReducedMotion.matches) {
          node.animated = false;
          node.respectMotionPreference = true;
        }
        if (typeof node.update === "function") node.update(next);
        else node.textContent = parts[index];
      });
      var meta = byId("release-meta");
      if (meta) {
        var name = versionLineName(meta);
        if (name) meta.setAttribute("aria-label", name);
      }
      return;
    }
    while (host.firstChild) host.removeChild(host.firstChild);
    parts.forEach(function (part, index) {
      if (index) host.appendChild(document.createTextNode("."));
      var node = document.createElement("number-flow");
      node.setAttribute("data-part", String(index));
      if (window.MuseNumberFlow && window.MuseNumberFlow.prefersReducedMotion && window.MuseNumberFlow.prefersReducedMotion.matches) {
        node.animated = false;
        node.respectMotionPreference = true;
      }
      host.appendChild(node);
      if (typeof node.update === "function") node.update(Number(part));
      else node.textContent = part;
    });
    var meta = byId("release-meta");
    if (meta) {
      var name = versionLineName(meta);
      if (name) meta.setAttribute("aria-label", name);
    }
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
    if (message) element.removeAttribute("hidden");
    else element.setAttribute("hidden", "");
  }

  function formatBytes(bytes) {
    if (bytes === 0) return "0 B";
    if (typeof bytes !== "number" || !isFinite(bytes) || bytes < 0) return "";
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
    return date.toLocaleString(t().locale, { dateStyle: "medium", timeStyle: "short", hourCycle: "h23" });
  }

  function formatDay(value) {
    if (!value) return "";
    var date = new Date(value);
    if (isNaN(date.getTime())) return String(value).slice(0, 10);
    var month = String(date.getUTCMonth() + 1).padStart(2, "0");
    var day = String(date.getUTCDate()).padStart(2, "0");
    return date.getUTCFullYear() + "-" + month + "-" + day;
  }

  function createAssetLink(asset, label) {
    var link = document.createElement("a");
    link.className = "asset-link";
    link.href = asset.browser_download_url;
    link.target = "_blank";
    link.rel = "noreferrer";
    link.textContent = label || asset.name;
    markNewTab(link);
    return link;
  }

  function positiveSize(value) {
    return typeof value === "number" && isFinite(value) && value > 0;
  }

  function downloadUrl(value) {
    return typeof value === "string" && /^https:\/\//i.test(value) ? value : "";
  }

  function blockMainDownload(mainButton, mainLabel, mainMeta, note) {
    mainButton.href = "#";
    mainButton.classList.remove("is-pending", "is-busy");
    mainButton.classList.add("disabled");
    mainButton.removeAttribute("aria-busy");
    mainButton.setAttribute("aria-disabled", "true");
    mainButton.removeAttribute("target");
    mainLabel.textContent = t().downloadWaiting;
    mainMeta.textContent = note;
  }

  function hashCommand(name) {
    return "(Get-FileHash -Algorithm SHA256 -LiteralPath '.\\" + name + "').Hash.ToLowerInvariant()";
  }

  function writeVerifyCommand(node, name) {
    node.textContent = "";
    appendVerifyLine(node, "(Get-FileHash -Algorithm SHA256 -LiteralPath", name);
    var hashTail = "').Hash.ToLowerInvariant()\n";
    node.appendChild(document.createTextNode(hashTail.slice(0, 8)));
    node.appendChild(document.createElement("wbr"));
    node.appendChild(document.createTextNode(hashTail.slice(8)));
    appendVerifyLine(node, "Get-AuthenticodeSignature -LiteralPath", name);
    node.appendChild(document.createTextNode("' | Format-List Status, StatusMessage, SignerCertificate, TimeStamperCertificate"));
  }

  function placeholderVerifyCommand(node) {
    var name = (lang === "en" ? "<package file name>" : "<主包文件名>") + ".msixbundle";
    writeVerifyCommand(node, name);
  }

  function clearPackageIdentity() {
    var hashValue = byId("hash-value");
    if (hashValue) hashValue.textContent = t().hashWaiting || "";
    var verifyCommand = byId("verify-command");
    if (verifyCommand) placeholderVerifyCommand(verifyCommand);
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
    if (releaseLink && !latestRelease) releaseLink.href = repoUrl + "/releases/latest";
    var manual = byId("manual-release");
    if (manual && !latestRelease) manual.href = repoUrl + "/releases/latest";
    var checksum = byId("checksum-link");
    if (checksum && !latestRelease) checksum.href = repoUrl + "/releases/latest";
  }


  function breakableName(name) {
    var frag = document.createDocumentFragment();
    String(name).split(/([._~])/).forEach(function (part) {
      frag.appendChild(document.createTextNode(part));
      if (part === "." || part === "_" || part === "~") {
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
    var assets = Array.isArray(release.assets) ? release.assets.filter(function (asset) {
      return asset && typeof asset === "object";
    }) : [];
    var mainAsset = assets.find(function (asset) {
      return /\.msixbundle$/i.test(asset.name || "");
    });
    var version = String(release.tag_name || "").replace(/^muse-app-/, "") || release.tag_name || "unknown";

    var meta = byId("release-meta");
    if (meta) {
      var parts = ["Windows 10/11"];
      if (release.published_at) parts.push(formatDay(release.published_at));
      writeVersionLine(meta, parts.join(" · ") + " · " + t().version);
      paintVersionDigits(version);
    }
    var probe = byId("probe-time");
    if (probe) {
      probe.textContent = lastProbeAt ? (t().checkedLabel + formatDate(lastProbeAt)) : "";
    }

    var mainButton = byId("main-download");
    var mainLabel = byId("main-download-label");
    var mainMeta = byId("main-download-meta");
    var mainBlocked = false;
    var mainUnlinked = false;
    if (mainAsset && mainButton && mainLabel && mainMeta) {
      var mainSize = typeof mainAsset.size === "number" ? mainAsset.size : -1;
      var mainUrl = downloadUrl(mainAsset.browser_download_url);
      mainBlocked = !positiveSize(mainSize);
      mainUnlinked = !mainBlocked && !mainUrl;
      if (mainBlocked) {
        blockMainDownload(mainButton, mainLabel, mainMeta, "");
        mainMeta.appendChild(document.createTextNode(t().emptyAsset + " · "));
        mainMeta.appendChild(breakableName(mainAsset.name));
      } else if (mainUnlinked) {
        blockMainDownload(mainButton, mainLabel, mainMeta, t().missingDownloadMeta);
        var nameNote = document.createElement("span");
        nameNote.className = "arch-note";
        nameNote.appendChild(breakableName(mainAsset.name));
        mainMeta.appendChild(nameNote);
      } else {
        mainButton.href = mainUrl;
        mainButton.classList.remove("disabled", "is-busy", "is-pending");
        mainButton.removeAttribute("aria-disabled");
        mainButton.removeAttribute("aria-busy");
        mainButton.setAttribute("target", "_blank");
        mainButton.setAttribute("rel", "noreferrer");
        mainLabel.textContent = t().downloadLabel + version + t().downloadSuffix;
        mainMeta.textContent = "";
        mainMeta.appendChild(document.createTextNode(formatBytes(mainSize) + " · "));
        mainMeta.appendChild(breakableName(mainAsset.name));
        fillBreakable(byId("hash-value"), mainAsset.name);
        var verifyCommand = byId("verify-command");
        if (verifyCommand) writeVerifyCommand(verifyCommand, mainAsset.name);
      }
    } else if (mainButton && mainLabel && mainMeta) {
      mainBlocked = true;
      blockMainDownload(mainButton, mainLabel, mainMeta, t().missingBundleMeta);
    } else {
      setStatus(t().noBundle, "error");
      return;
    }

    var dependencies = byId("dependencies");
    if (dependencies) {
      clearElement(dependencies);
      var runtimeAssets = assets.filter(function (asset) {
        return /^Microsoft\.WindowsAppRuntime\./i.test(asset.name || "");
      });
      if (runtimeAssets.length === 0) {
        var none = document.createElement("span");
        none.className = "muted";
        none.textContent = t().noDeps;
        dependencies.appendChild(none);
      } else {
        runtimeAssets.forEach(function (asset) {
          var arch = architectureFromName(asset.name || "");
          var sizeLabel = formatBytes(asset.size);
          if (!sizeLabel) sizeLabel = t().emptyAsset;
          if (positiveSize(asset.size) && !downloadUrl(asset.browser_download_url)) sizeLabel = t().emptyAsset;
          var label = "Windows App Runtime" + (arch ? " (" + arch + ")" : "") + " · " + sizeLabel;
          if (positiveSize(asset.size) && downloadUrl(asset.browser_download_url)) {
            dependencies.appendChild(createAssetLink(asset, label));
          } else {
            var blocked = document.createElement("span");
            blocked.className = "muted";
            blocked.textContent = label;
            dependencies.appendChild(blocked);
          }
        });
      }
    }

    var verification = byId("verification-links");
    if (verification) {
      clearElement(verification);
      var wanted = [
        { test: /^SHA256SUMS-windows\.txt$/i, label: t().checksum },
        { test: /^release-manifest\.json$/i, label: t().manifest },
        { test: /^Install-Muse\.ps1$/i, label: t().scriptFile }
      ];
      wanted.forEach(function (item) {
        var asset = assets.find(function (candidate) {
          return item.test.test(candidate.name || "");
        });
        if (!asset) return;
        if (positiveSize(asset.size) && downloadUrl(asset.browser_download_url)) {
          verification.appendChild(createAssetLink(asset, item.label));
          return;
        }
        var blocked = document.createElement("span");
        blocked.className = "muted";
        blocked.textContent = item.label + " · " + t().emptyAsset;
        verification.appendChild(blocked);
      });
      if (!verification.firstChild) {
        var none = document.createElement("span");
        none.className = "muted";
        none.textContent = "—";
        verification.appendChild(none);
      }
    }

    var releaseLink = byId("release-page-link");
    if (releaseLink && release.tag_name) {
      releaseLink.href = "https://github.com/" + repo + "/releases/tag/" + encodeURIComponent(release.tag_name);
    }

    if (!mainAsset) setStatus(t().noBundle, "error");
    else if (mainUnlinked) setStatus(t().missingDownload, "error");
    else if (mainBlocked) setStatus(t().emptyBundle, "error");
    else setStatus("", "");
    setStructuredVersion(version, mainAsset && positiveSize(mainAsset.size) ? mainAsset.size : 0);
    if (!mainAsset || mainBlocked || mainUnlinked) clearPackageIdentity();
  }

  function setStructuredVersion(version, byteSize, packageUrl) {
    var blocks = document.querySelectorAll('script[type="application/ld+json"]');
    Array.prototype.forEach.call(blocks, function (block) {
      var data;
      try {
        data = JSON.parse(block.textContent || "");
      } catch (error) {
        return;
      }
      if (!data || data["@type"] !== "SoftwareApplication") return;
      if (!version || version === "unknown") {
        delete data.softwareVersion;
        delete data.fileSize;
      } else {
        data.softwareVersion = version;
        if (typeof byteSize === "number" && byteSize > 0) {
          data.fileSize = String(byteSize);
        } else {
          delete data.fileSize;
        }
        if (downloadUrl(packageUrl)) data.downloadUrl = packageUrl;
      }
      data.inLanguage = ["zh-CN", "en"];
      data.image = "https://happiness-j.github.io/muse-app-mirror/og.png";
      data.url = lang === "en"
        ? "https://happiness-j.github.io/muse-app-mirror/?lang=en"
        : "https://happiness-j.github.io/muse-app-mirror/";
      block.textContent = JSON.stringify(data, null, 2);
    });
  }


  function applyLanguage() {
    var strings = t();
    document.documentElement.lang = lang === "en" ? "en" : "zh-CN";
    document.title = strings.pageTitle;
    var description = document.querySelector('meta[name="description"]');
    if (description) description.setAttribute("content", strings.description);
    ["og:title", "twitter:title"].forEach(function (key) {
      var node = document.querySelector(key.indexOf("og:") === 0
        ? 'meta[property="' + key + '"]'
        : 'meta[name="' + key + '"]');
      if (node) node.setAttribute("content", strings.ogTitle);
    });
    ["og:description", "twitter:description"].forEach(function (key) {
      var node = document.querySelector(key.indexOf("og:") === 0
        ? 'meta[property="' + key + '"]'
        : 'meta[name="' + key + '"]');
      if (node) node.setAttribute("content", strings.ogDescription);
    });
    ["og:image:alt", "twitter:image:alt"].forEach(function (key) {
      var node = document.querySelector(key.indexOf("og:") === 0
        ? 'meta[property="' + key + '"]'
        : 'meta[name="' + key + '"]');
      if (node) node.setAttribute("content", strings.imageAlt);
    });
    var locale = document.querySelector('meta[property="og:locale"]');
    if (locale) locale.setAttribute("content", lang === "en" ? "en_US" : "zh_CN");
    var localeAlternate = document.querySelector('meta[property="og:locale:alternate"]');
    if (localeAlternate) localeAlternate.setAttribute("content", lang === "en" ? "zh_CN" : "en_US");
    var pageUrl = lang === "en"
      ? "https://happiness-j.github.io/muse-app-mirror/?lang=en"
      : "https://happiness-j.github.io/muse-app-mirror/";
    var shareUrl = document.querySelector('meta[property="og:url"]');
    if (shareUrl) shareUrl.setAttribute("content", pageUrl);
    var twitterUrl = document.querySelector('meta[name="twitter:url"]');
    if (twitterUrl) twitterUrl.setAttribute("content", pageUrl);
    var canonical = document.querySelector('link[rel="canonical"]');
    if (canonical) canonical.setAttribute("href", pageUrl);
    var structuredBlocks = document.querySelectorAll('script[type="application/ld+json"]');
    Array.prototype.forEach.call(structuredBlocks, function (block) {
      var data;
      try {
        data = JSON.parse(block.textContent || "");
      } catch (error) {
        return;
      }
      if (!data || data["@type"] !== "SoftwareApplication") return;
      data.url = pageUrl;
      block.textContent = JSON.stringify(data, null, 2);
    });
    var alternates = document.querySelectorAll('link[rel="alternate"][hreflang]');
    Array.prototype.forEach.call(alternates, function (link) {
      var code = link.getAttribute("hreflang");
      if (code === "en") link.setAttribute("href", "https://happiness-j.github.io/muse-app-mirror/?lang=en");
      else if (code === "zh-CN" || code === "x-default") link.setAttribute("href", "https://happiness-j.github.io/muse-app-mirror/");
    });
    textOf("repo-link", strings.repo);
    textOf("repo-link-footer", strings.repoFooter);
    textOf("nav-faq", lang === "en" ? strings.faqTitle : copy.zh.faqTitle);
    var langGroup = document.querySelector(".lang-switch");
    if (langGroup) langGroup.setAttribute("aria-label", strings.langLabel);
    var notice = document.querySelector(".notice");
    if (notice) notice.setAttribute("aria-label", lang === "en" ? "Disclaimer" : "免责声明");
    var skipLink = document.querySelector(".skip-link");
    if (skipLink) {
      skipLink.textContent = strings.skip;
      if (skipLink.dataset && !skipLink.dataset.bound) {
        skipLink.dataset.bound = "1";
        var placeSkipLink = placeHeaderOffset = function () {
          var header = document.querySelector(".site-header");
          if (!header) return;
          var narrow = window.matchMedia && window.matchMedia("(max-width: 720px)").matches;
          var gap = narrow ? 8 : 7;
          document.documentElement.style.setProperty("--header-offset", Math.ceil(header.getBoundingClientRect().height + gap) + "px");
        };
        placeSkipLink();
        window.addEventListener("resize", placeSkipLink);
        if (window.matchMedia) {
          var narrowQuery = window.matchMedia("(max-width: 720px)");
          if (narrowQuery.addEventListener) narrowQuery.addEventListener("change", placeSkipLink);
          else if (narrowQuery.addListener) narrowQuery.addListener(placeSkipLink);
        }
        if (document.fonts && document.fonts.addEventListener) {
          document.fonts.addEventListener("loadingdone", placeSkipLink);
        }
        if (window.ResizeObserver) {
          var headerWatch = new ResizeObserver(placeSkipLink);
          headerWatch.observe(document.querySelector(".site-header"));
        }
        skipLink.addEventListener("click", function (event) {
          var target = document.getElementById("content");
          if (!target || !event || typeof event.preventDefault !== "function") return;
          event.preventDefault();
          if (target.getAttribute("tabindex") === null) target.setAttribute("tabindex", "-1");
          target.focus({ preventScroll: true });
          if (window.history && window.history.replaceState) {
            window.history.replaceState(null, "", "#content");
          }
        });
      }
    }
    textOf("badge", strings.badge);
    textOf("hash-label", strings.hashLabel);
    if (!latestRelease && !loadError) {
      var waitingVerify = byId("verify-command");
      if (waitingVerify) placeholderVerifyCommand(waitingVerify);
    }
    var themeButton = byId("theme-toggle");
    if (themeButton && themeButton.dataset.mode !== "busy") {
      var darkNow = document.documentElement.getAttribute("data-theme") === "dark"
        || (!document.documentElement.hasAttribute("data-theme") && window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches);
      var themeWord = themeButton.querySelector && themeButton.querySelector(".theme-word-light");
      var themeName = themeButton.querySelector && themeButton.querySelector(".theme-name-light");
      if (themeWord) themeWord.textContent = darkNow ? strings.themeOn : strings.theme;
      else themeButton.textContent = darkNow ? strings.themeOn : strings.theme;
      if (themeName) themeName.textContent = darkNow ? strings.themeLabelOn : strings.themeLabel;
      themeButton.setAttribute("aria-pressed", darkNow ? "true" : "false");
      if (!themeName) themeButton.setAttribute("aria-label", darkNow ? strings.themeLabelOn : strings.themeLabel);
    }
    textOf("hero-title", strings.title);
    textOf("phone-note", strings.eyebrow);
    textOf("hero-lead", strings.lead);
    textOf("release-page-link", strings.releasePage);
    if (loadError) showLoadError(loadError);
    else if (!latestRelease) {
      textOf("main-download-label", strings.downloadPending);
      textOf("main-download-meta", strings.pendingMeta);
      var pendingButton = byId("main-download");
      if (pendingButton) {
        pendingButton.classList.add("is-pending");
        pendingButton.setAttribute("aria-busy", "true");
        pendingButton.removeAttribute("aria-disabled");
      }
    }
    textOf("command-label", strings.commandLabel);
    var copyButton = byId("copy-command");
    if (copyButton) {
      if (copyButton.classList.contains("is-copied")) copyButton.textContent = strings.copied;
      else copyButton.textContent = strings.copy;
      copyButton.setAttribute("aria-label", strings.copyCommandLabel);
    }
    var copyName = byId("copy-hash");
    if (copyName) {
      if (copyName.classList.contains("is-copied")) copyName.textContent = strings.copied;
      else copyName.textContent = strings.copy;
      copyName.setAttribute("aria-label", strings.copyNameLabel);
    }
    ["copy-status", "copy-name-status"].forEach(function (id) {
      var live = byId(id);
      if (!live || !live.textContent) return;
      var owner = document.querySelector('[aria-describedby="' + id + '"]');
      if (!owner && id === "copy-status") owner = byId("copy-command");
      if (!owner && id === "copy-name-status") owner = byId("copy-hash");
      if (owner && owner.classList.contains("is-copied")) live.textContent = id === "copy-status" ? strings.copiedNext : strings.copied;
      else if (owner && owner.dataset.copyState === "failed") live.textContent = strings.copyFailed;
    });
    textOf("command-note", strings.commandNote);
    textOf("steps-title", strings.stepsTitle);
    textOf("step-1-body", strings.step1);
    textOf("step-2-body", strings.step2);
    textOf("step-3-body", strings.step3);
    textOf("fail-line", strings.failLine);
    textOf("verify-title", strings.verifyTitle);
    var verifyLine = byId("verify-line") || byId("verify-note");
    if (verifyLine) {
      var checksum = byId("checksum-link");
      var href = checksum ? checksum.getAttribute("href") : "";
      var checksumFocused = checksum && document.activeElement === checksum;
      verifyLine.textContent = "";
      verifyLine.appendChild(document.createTextNode(strings.verifyLineBefore));
      var link = document.createElement("a");
      link.id = "checksum-link";
      link.href = href || "https://github.com/Happiness-J/muse-app-mirror/releases/latest";
      link.textContent = "SHA256SUMS-windows.txt";
      verifyLine.appendChild(link);
      verifyLine.appendChild(document.createTextNode(strings.verifyLineAfter));
      if (checksumFocused) link.focus();
    }
    textOf("manual-summary", strings.manualSummary);
    textOf("manual-release", strings.manualRelease);
    if (loadError) {
      ["dependencies", "verification-links"].forEach(function (id) {
        var list = byId(id);
        if (!list) return;
        Array.prototype.forEach.call(list.children || [], function (child) {
          if (!child.getAttribute("href")) child.textContent = strings.fileListCleared;
        });
      });
    }
    textOf("faq-title", strings.faqTitle);
    textOf("faq-5-q", strings.faq5q);
    textOf("faq-5-a", strings.faq5a);
    textOf("faq-1-q", strings.faq1q);
    textOf("faq-1-a", strings.faq1a);
    textOf("faq-2-q", strings.faq2q);
    textOf("faq-2-a", strings.faq2a);
    textOf("faq-3-q", strings.faq3q);
    var faqStore = byId("faq-3-a");
    if (faqStore) {
      var storeLink = byId("nav-store");
      var storeHref = storeLink ? storeLink.getAttribute("href") : "";
      var storeFocused = storeLink && document.activeElement === storeLink;
      faqStore.textContent = "";
      faqStore.appendChild(document.createTextNode(strings.faq3aBefore));
      var store = document.createElement("a");
      store.id = "nav-store";
      store.href = storeHref || "https://apps.microsoft.com/detail/9PPFK9B2FP5M";
      store.textContent = "Microsoft Store";
      faqStore.appendChild(store);
      faqStore.appendChild(document.createTextNode(strings.faq3aAfter));
      if (storeFocused) store.focus();
    }
    textOf("faq-4-q", strings.faq4q);
    textOf("faq-4-a", strings.faq4a);
    textOf("asset-pick", strings.assetPick);
    textOf("notice-label", strings.noticeLabel);
    textOf("notice-text", strings.notice);
    textOf("footer-note", strings.footer);
    textOf("sitemap-link", strings.sitemap);
    textOf("official-link", strings.official);
    markNewTab(byId("release-page-link"));
    markNewTab(byId("repo-link-footer"));
    markNewTab(byId("official-link"));
    var langStatus = byId("lang-status");
    if (langStatus && langStatus.dataset.announced === "1") langStatus.textContent = strings.langChanged;
    var zh = byId("lang-zh");
    var en = byId("lang-en");
    if (zh) {
      zh.setAttribute("aria-pressed", lang === "zh" ? "true" : "false");
      zh.setAttribute("aria-label", lang === "zh" ? strings.langCurrentZh : "中文");
      if (lang === "zh") zh.setAttribute("aria-current", "true");
      else zh.removeAttribute("aria-current");
    }
    if (en) {
      en.setAttribute("aria-pressed", lang === "en" ? "true" : "false");
      en.setAttribute("aria-label", lang === "en" ? strings.langCurrentEn : "English");
      if (lang === "en") en.setAttribute("aria-current", "true");
      else en.removeAttribute("aria-current");
    }
    var status = byId("status");
    if (status && !latestRelease && !loadError && !status.textContent) status.textContent = strings.loading;
    if (latestRelease && latestRepo) renderRelease(latestRepo, latestRelease);
  }


  function appendVerifyLine(node, prefix, name) {
    node.appendChild(document.createTextNode(prefix));
    node.appendChild(document.createTextNode(" '.\\"));
    appendBrokenPackageName(node, name);
  }

  function appendBrokenPackageName(node, name) {
    var pieces = String(name).split("_");
    if (pieces.length < 3) {
      node.appendChild(document.createTextNode(String(name)));
      return;
    }
    // Break only on "_" so "neutral_." never starts the next line as "._…".
    node.appendChild(document.createTextNode(pieces[0] + "_" + pieces[1] + "_"));
    for (var index = 2; index < pieces.length; index += 1) {
      node.appendChild(document.createElement("wbr"));
      node.appendChild(document.createTextNode((index > 2 ? "_" : "") + pieces[index]));
    }
  }

  function fillWrapped(node, text) {
    node.textContent = "";
    node.setAttribute("data-copy", "line");
    String(text).split(/([\/])/).forEach(function (part) {
      node.appendChild(document.createTextNode(part));
      if (part === "/") node.appendChild(document.createElement("wbr"));
    });
  }

  function copyText(text, button) {
    var liveId = button && button.getAttribute("aria-describedby");
    var flash = function (message, ok) {
      var strings = t();
      var spoken = message;
      if (ok && liveId === "copy-status") spoken = strings.copiedNext;
      else if (!ok) spoken = strings.copyFailed;
      button.textContent = ok ? strings.copied : strings.copy;
      button.classList.toggle("is-copied", !!ok);
      if (ok) delete button.dataset.copyState;
      else button.dataset.copyState = "failed";
      var live = liveId ? byId(liveId) : null;
      if (live) live.textContent = spoken;
      if (!ok) return;
      window.setTimeout(function () {
        if (button.dataset.copyState === "failed") return;
        button.textContent = t().copy;
        button.classList.remove("is-copied");
        if (live && live.textContent === spoken) live.textContent = "";
      }, 1600);
    };
    var fallback = function () {
      var area = document.createElement("textarea");
      area.value = line;
      area.setAttribute("readonly", "");
      area.setAttribute("aria-hidden", "true");
      area.tabIndex = -1;
      area.style.position = "fixed";
      area.style.top = "0";
      area.style.left = "0";
      area.style.opacity = "0";
      document.body.appendChild(area);
      area.select();
      var ok = false;
      try { ok = document.execCommand("copy"); } catch (error) { ok = false; }
      document.body.removeChild(area);
      if (document.activeElement !== button) button.focus();
      flash(ok ? t().copied : t().copyFailed, ok);
    };
    var line = String(text || "").replace(/[\r\n\t\f\v]+/g, " ").replace(/ {2,}/g, " ").trim();
    if (!line) {
      flash(t().copyFailed, false);
      return;
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(line).then(function () { flash(t().copied, true); }).catch(fallback);
    } else {
      fallback();
    }
  }

  function keepHashInView() {
    var hash = "";
    try { hash = window.location.hash || ""; } catch (error) { hash = ""; }
    if (!hash || hash === "#content") return;
    var target = document.getElementById(hash.slice(1));
    if (!target) return;
    var align = function () {
      var header = document.querySelector(".site-header");
      var headerBottom = header ? header.getBoundingClientRect().bottom : 0;
      var box = target.getBoundingClientRect();
      var gap = 8;
      var top = window.scrollY + box.top - headerBottom - gap;
      var next = Math.max(0, top);
      var room = Math.max(0, document.documentElement.scrollHeight - window.innerHeight);
      if (next > room) next = room;
      var short = next < top - 1;
      var hidden = box.top < headerBottom + gap - 1 || box.top >= window.innerHeight;
      if ((hidden || short) && Math.abs(window.scrollY - next) > 1) window.scrollTo(0, next);
    };
    align();
    if (window.requestAnimationFrame) {
      window.requestAnimationFrame(function () {
        window.requestAnimationFrame(align);
      });
    }
  }

  function themeFromLocation() {
    var query = "";
    try { query = window.location.search || ""; } catch (error) { query = ""; }
    var match = /(?:^|[?&])theme=(dark|light)(?:&|$)/.exec(query);
    return match ? match[1] : "";
  }

  function writeThemeLocation(code) {
    if (!window.history || !window.history.replaceState || !window.location) return;
    var search = "";
    var hash = "";
    try {
      search = window.location.search || "";
      hash = window.location.hash || "";
    } catch (error) {
      return;
    }
    var next = search.replace(/^[?]/, "");
    next = next
      .replace(/(?:^|&)theme=(?:dark|light)(?=&|$)/g, "")
      .replace(/^&/, "")
      .replace(/&&+/g, "&")
      .replace(/&$/, "");
    if (code === "dark" || code === "light") next = next ? next + "&theme=" + code : "theme=" + code;
    var query = next ? "?" + next : "";
    if ((search || "") === query) return;
    window.history.replaceState(null, "", query + hash);
  }

  function bindTheme() {
    var root = document.documentElement;
    var button = byId("theme-toggle");
    var fromLink = themeFromLocation();
    var stored = "";
    try { stored = window.localStorage.getItem("muse-mirror-theme") || ""; } catch (error) { stored = ""; }
    if (fromLink === "dark" || fromLink === "light") {
      root.setAttribute("data-theme", fromLink);
      try { window.localStorage.setItem("muse-mirror-theme", fromLink); } catch (error) {}
    } else if (stored === "dark" || stored === "light") {
      root.setAttribute("data-theme", stored);
      writeThemeLocation(stored);
    }
    function syncLabel() {
      if (!button) return;
      var darkNow = root.getAttribute("data-theme") === "dark"
        || (!root.hasAttribute("data-theme") && window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches);
      var word = button.querySelector && button.querySelector(".theme-word-light");
      var name = button.querySelector && button.querySelector(".theme-name-light");
      if (word) word.textContent = darkNow ? t().themeOn : t().theme;
      else button.textContent = darkNow ? t().themeOn : t().theme;
      if (name) name.textContent = darkNow ? t().themeLabelOn : t().themeLabel;
      button.setAttribute("aria-pressed", darkNow ? "true" : "false");
      if (!name) button.setAttribute("aria-label", darkNow ? t().themeLabelOn : t().themeLabel);
    }
    syncLabel();
    if (!root.hasAttribute("data-theme") && window.matchMedia && !bindTheme.followed) {
      var media = window.matchMedia("(prefers-color-scheme: dark)");
      var follow = function () {
        if (!root.hasAttribute("data-theme")) syncLabel();
      };
      if (media.addEventListener) media.addEventListener("change", follow);
      if (media.addListener) media.addListener(follow);
      bindTheme.followed = true;
    }
    if (button && !button.dataset.bound) {
      button.dataset.bound = "1";
      button.addEventListener("click", function () {
        var darkNow = root.getAttribute("data-theme") === "dark"
          || (!root.hasAttribute("data-theme") && window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches);
        var next = darkNow ? "light" : "dark";
        root.setAttribute("data-theme", next);
        try { window.localStorage.setItem("muse-mirror-theme", next); } catch (error) {}
        writeThemeLocation(next);
        syncLabel();
        placeHeaderOffset();
        keepHashInView();
      });
    }
  }



  function bindHashCopy() {
    var button = byId("copy-hash");
    var target = byId("hash-value");
    if (!button || !target || button.dataset.bound) return;
    button.dataset.bound = "1";
    button.addEventListener("click", function () {
      copyText(target.textContent || "", button);
    });
  }

  function languageFromLocation() {
    var query = "";
    try { query = window.location.search || ""; } catch (error) { query = ""; }
    var match = /(?:^|[?&])lang=(en|zh)(?:&|$)/.exec(query);
    return match ? match[1] : "";
  }

  function rememberLanguage(code) {
    try { window.localStorage.setItem("muse-mirror-lang", code); } catch (error) {}
  }

  function writeLanguageLocation(code) {
    if (!window.history || !window.history.replaceState || !window.location) return;
    var search = "";
    var hash = "";
    try {
      search = window.location.search || "";
      hash = window.location.hash || "";
    } catch (error) {
      return;
    }
    var next = search.replace(/^[?]/, "");
    next = next
      .replace(/(?:^|&)lang=(?:en|zh)(?=&|$)/g, "")
      .replace(/^&/, "")
      .replace(/&&+/g, "&")
      .replace(/&$/, "");
    if (code === "en") next = next ? next + "&lang=en" : "lang=en";
    else if (code === "zh") next = next ? next + "&lang=zh" : "lang=zh";
    var query = next ? "?" + next : "";
    if ((search || "") === query) return;
    window.history.replaceState(null, "", query + hash);
  }

  function bindLanguage() {
    var fromLink = languageFromLocation();
    var stored = "";
    try { stored = window.localStorage.getItem("muse-mirror-lang") || ""; } catch (error) { stored = ""; }
    if (fromLink === "en" || fromLink === "zh") {
      lang = fromLink;
      rememberLanguage(fromLink);
    } else if (stored === "en" || stored === "zh") {
      lang = stored;
    } else {
      var browser = "";
      try { browser = (window.navigator.language || "").toLowerCase(); } catch (error) { browser = ""; }
      if (browser && browser.indexOf("zh") !== 0) lang = "en";
    }
    if (lang === "en") writeLanguageLocation(lang);
    ["zh", "en"].forEach(function (code) {
      var button = byId("lang-" + code);
      if (!button || button.dataset.bound) return;
      button.dataset.bound = "1";
      button.addEventListener("click", function () {
        var changed = lang !== code;
        lang = code;
        rememberLanguage(code);
        writeLanguageLocation(code);
        var live = byId("lang-status");
        if (live) {
          if (changed) live.dataset.announced = "1";
          else delete live.dataset.announced;
          live.textContent = "";
        }
        applyLanguage();
      });
    });
    applyLanguage();
  }


  function bundledDownloadUrl(repo, release) {
    return "https://github.com/" + repo + "/releases/download/muse-app-" +
      release.version + "/" + release.name;
  }

  function showBundledRelease(repo) {
    var release = bundledRelease;
    if (!release || !release.version || !release.name || !positiveSize(release.size)) return false;
    var version = String(release.version);
    var releaseBase = "https://github.com/" + repo + "/releases/download/muse-app-" + encodeURIComponent(version) + "/";
    var meta = byId("release-meta");
    if (meta) {
      var parts = ["Windows 10/11"];
      if (release.published_at) parts.push(formatDay(release.published_at));
      parts.push(t().bundledNote);
      writeVersionLine(meta, parts.join(" · ") + " · " + t().version);
      paintVersionDigits(version);
    }
    var mainButton = byId("main-download");
    var mainLabel = byId("main-download-label");
    var mainMeta = byId("main-download-meta");
    var url = bundledDownloadUrl(repo, release);
    if (mainButton && mainLabel && mainMeta && downloadUrl(url)) {
      mainButton.href = url;
      mainButton.classList.remove("disabled", "is-busy", "is-pending");
      mainButton.removeAttribute("aria-disabled");
      mainButton.removeAttribute("aria-busy");
      mainButton.setAttribute("target", "_blank");
      mainButton.setAttribute("rel", "noreferrer");
      mainLabel.textContent = t().downloadLabel + version + t().downloadSuffix;
      mainMeta.textContent = "";
      mainMeta.appendChild(document.createTextNode(formatBytes(release.size) + " · "));
      mainMeta.appendChild(breakableName(release.name));
      fillBreakable(byId("hash-value"), release.name);
      var verifyCommand = byId("verify-command");
      if (verifyCommand) writeVerifyCommand(verifyCommand, release.name);
    }
    var releaseLink = byId("release-page-link");
    if (releaseLink) {
      releaseLink.href = "https://github.com/" + repo + "/releases/tag/muse-app-" + encodeURIComponent(version);
    }
    var checksum = byId("checksum-link");
    if (checksum) checksum.href = releaseBase + "SHA256SUMS-windows.txt";
    var manual = byId("manual-release");
    if (manual) manual.href = "https://github.com/" + repo + "/releases/tag/muse-app-" + encodeURIComponent(version);
    setStructuredVersion(version, release.size, url);
    return true;
  }

  function showLoadError(failure) {
    latestRelease = null;
    latestRepo = "";
    lastProbeAt = "";
    var fallback = "https://github.com/" + failure.repo + "/releases/latest";
    var link = document.createElement("a");
    link.href = fallback;
    link.target = "_blank";
    link.rel = "noreferrer";
    var saved = bundledRelease && bundledRelease.version && bundledRelease.name && positiveSize(bundledRelease.size);
    var mainLabel = byId("main-download-label");
    if (mainLabel) mainLabel.textContent = t().downloadWaiting;
    var failedButton = byId("main-download");
    if (failedButton) {
      failedButton.classList.remove("is-pending", "is-busy", "disabled");
      failedButton.removeAttribute("aria-busy");
      failedButton.removeAttribute("aria-disabled");
      failedButton.href = fallback;
      failedButton.setAttribute("target", "_blank");
      failedButton.setAttribute("rel", "noreferrer");
    }
    var failedMeta = byId("main-download-meta");
    if (failedMeta) failedMeta.textContent = t().waitingMeta;
    var meta = byId("release-meta");
    if (meta) writeVersionLine(meta, t().loadingFailed);
    paintVersionDigits("");
    var probe = byId("probe-time");
    if (probe) probe.textContent = "";
    ["dependencies", "verification-links"].forEach(function (id) {
      var list = byId(id);
      if (!list) return;
      clearElement(list);
      var note = document.createElement("span");
      note.className = "muted";
      note.textContent = t().fileListCleared;
      list.appendChild(note);
    });
    clearPackageIdentity();
    var showedAgain = showBundledRelease(failure.repo);
    if (!showedAgain) {
      var failedRelease = byId("release-page-link");
      if (failedRelease) failedRelease.href = fallback;
      setStructuredVersion("");
    }
    var status = byId("status");
    if (status) {
      status.className = "status error";
      status.removeAttribute("hidden");
      status.textContent = "";
      if (showedAgain) {
        status.appendChild(document.createTextNode(t().loadingFailed));
      } else {
        status.appendChild(document.createTextNode(t().fetchFail + failure.message + t().fetchFailMid));
        link.textContent = t().openReleases;
        status.appendChild(link);
        status.appendChild(document.createTextNode(t().fetchFailEnd));
      }
    }
  }


  var WORKFLOW_PAGE_MAX_BYTES = 1024 * 1024;
  var RELEASE_PAGE_MAX_BYTES = 1024 * 1024;

  function workflowPage(text) {
    if (typeof text !== "string") return null;
    if (text.length > WORKFLOW_PAGE_MAX_BYTES) return null;
    var payload;
    try {
      payload = JSON.parse(text);
    } catch (error) {
      return null;
    }
    return payload && typeof payload === "object" ? payload : null;
  }

  function loadProbeTime(repo) {
    return fetch(
      "https://api.github.com/repos/" + repo + "/actions/workflows/mirror.yml/runs?status=success&per_page=1",
      { cache: "no-store", headers: { Accept: "application/vnd.github+json" } }
    ).then(function (response) {
      if (!response.ok || typeof response.text !== "function") return null;
      return response.text();
    }).then(function (text) {
      return workflowPage(text);
    }).catch(function () {
      return null;
    }).then(function (payload) {
      var runs = payload && Array.isArray(payload.workflow_runs) ? payload.workflow_runs : [];
      lastProbeAt = runs[0] && runs[0].created_at ? String(runs[0].created_at) : "";
    });
  }

  function load() {
    var repo = inferRepo();
    if (!repo) {
      setStatus(t().noRepo, "error");
      return;
    }
    var pending = byId("release-meta");
    if (pending && !latestRelease) writeVersionLine(pending, t().loading);

    setRepoLinks(repo);

    var mainButton = byId("main-download");
    if (mainButton && !latestRelease && !loadError) {
      mainButton.classList.add("is-pending");
      mainButton.setAttribute("aria-busy", "true");
      mainButton.removeAttribute("aria-disabled");
      var pendingLabel = byId("main-download-label");
      if (pendingLabel) pendingLabel.textContent = t().downloadPending;
      var pendingMeta = byId("main-download-meta");
      if (pendingMeta) pendingMeta.textContent = t().pendingMeta;
    }
    if (mainButton && !mainButton.dataset.bound) {
      mainButton.dataset.bound = "1";
      mainButton.addEventListener("keydown", function (event) {
        var key = event.key || "";
        if (key !== "Enter" && key !== " ") return;
        if (!(mainButton.classList.contains("disabled") || mainButton.getAttribute("aria-disabled") === "true" || mainButton.getAttribute("href") === "#")) return;
        event.preventDefault();
      });
      mainButton.addEventListener("click", function (event) {
        if (mainButton.classList.contains("is-pending")) {
          mainButton.classList.remove("is-pending");
          mainButton.removeAttribute("aria-busy");
          mainButton.removeAttribute("aria-disabled");
          var waitingLabel = byId("main-download-label");
          if (waitingLabel) waitingLabel.textContent = t().downloadWaiting;
          var waitingMeta = byId("main-download-meta");
          if (waitingMeta) waitingMeta.textContent = t().waitingMeta;
          return;
        }
        if (mainButton.classList.contains("disabled") || mainButton.getAttribute("aria-disabled") === "true" || mainButton.getAttribute("href") === "#") {
          event.preventDefault();
          if (mainButton.classList.contains("disabled") && latestRelease) {
            var releasedAssets = Array.isArray(latestRelease.assets) ? latestRelease.assets : [];
            var releasedMain = releasedAssets.filter(function (asset) {
              return asset && /\.msixbundle$/i.test(asset.name || "");
            })[0];
            if (!releasedMain) setStatus(t().noBundle, "error");
            else if (downloadUrl(releasedMain.browser_download_url) && positiveSize(releasedMain.size)) setStatus(t().downloadFail, "error");
            else if (downloadUrl(releasedMain.browser_download_url)) setStatus(t().emptyBundle, "error");
            else setStatus(positiveSize(releasedMain.size) ? t().missingDownload : t().emptyBundle, "error");
          } else setStatus(t().downloadFail, "error");
          return;
        }
        mainButton.classList.add("is-busy");
        var label = byId("main-download-label");
        var previous = label ? label.textContent : "";
        if (label) label.textContent = t().downloadBusy;
        window.setTimeout(function () {
          mainButton.classList.remove("is-busy");
          if (label) label.textContent = previous;
        }, 1600);
      });
    }

    var command = byId("install-command");
    if (command) {
      fillWrapped(
        command,
        "& ([scriptblock]::Create((irm https://github.com/" +
          repo +
          "/releases/latest/download/Install-Muse.ps1))) -Online"
      );
    }
    var copyButton = byId("copy-command");
    if (copyButton && command && !copyButton.dataset.bound) {
      copyButton.dataset.bound = "1";
      copyButton.addEventListener("click", function () {
        copyText(command.textContent || "", copyButton);
      });
    }

    fetch("https://api.github.com/repos/" + repo + "/releases/latest", {
      cache: "no-store",
      headers: { Accept: "application/vnd.github+json" }
    })
      .then(function (response) {
        if (!response.ok || typeof response.text !== "function") {
          throw new Error("GitHub API HTTP " + response.status);
        }
        return response.text();
      })
      .then(function (text) {
        if (typeof text !== "string" || text.length > RELEASE_PAGE_MAX_BYTES) {
          throw new Error("GitHub API response is larger than " + RELEASE_PAGE_MAX_BYTES + " bytes");
        }
        return JSON.parse(text);
      })
      .then(function (release) {
        if (loadError) return;
        latestRelease = release;
        latestRepo = repo;
        renderRelease(repo, release);
        loadProbeTime(repo).then(function () {
          if (!loadError && latestRelease === release) renderRelease(repo, release);
        });
      })
      .catch(function (error) {
        loadError = { repo: repo, message: error && error.message ? error.message : String(error) };
        latestRelease = null;
        latestRepo = "";
        showLoadError(loadError);
      });
  }

  bindTheme();
  bindHashCopy();
  bindLanguage();
  load();

  var motionStarted = false;

  function bootLandingMotion() {
    if (motionStarted) return;
    var motion = window.MuseMotion;
    if (!motion || typeof motion.animate !== "function") return;
    motionStarted = true;
    if (window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    if (window.MuseNumberFlow && window.MuseNumberFlow.prefersReducedMotion && window.MuseNumberFlow.prefersReducedMotion.matches) return;
    var hero = document.querySelector(".hero");
    var steps = document.querySelector(".steps");
    if (hero) {
      motion.animate(hero, { opacity: [0, 1], transform: ["translateY(10px)", "translateY(0px)"] }, { duration: 0.45, ease: "easeOut" });
    }
    if (steps) {
      motion.animate(steps, { opacity: [0, 1], transform: ["translateY(8px)", "translateY(0px)"] }, { duration: 0.45, delay: 0.08, ease: "easeOut" });
    }
  }

  function numberFlowPart(node) {
    var shown = [];
    var root = node.shadowRoot;
    if (root && root.querySelectorAll) {
      Array.prototype.forEach.call(root.querySelectorAll(".digit__num"), function (digit) {
        if (!digit.hasAttribute("inert")) shown.push(digit.textContent || "");
      });
    }
    if (shown.length && /\d/.test(shown.join(""))) return shown.join("");
    var fallback = node.value;
    if (fallback === undefined || fallback === null || fallback === "") fallback = node.textContent || "";
    return String(fallback);
  }

  function replayVersionDigits() {
    var host = ensureVersionDigits();
    if (!host) return;
    var parts = [];
    Array.prototype.forEach.call(host.children || [], function (node) {
      if (String(node.tagName || node.nodeName || "").toLowerCase() !== "number-flow") return;
      parts.push(numberFlowPart(node));
    });
    var version = parts.join(".");
    if (!/^(\d+)\.(\d+)\.(\d+)\.(\d+)$/.test(version)) return;
    host.textContent = "";
    paintVersionDigits(version);
  }

  if (window.MuseMotion) {
    bootLandingMotion();
  } else {
    window.addEventListener("muse-motion-ready", function () {
      replayVersionDigits();
      bootLandingMotion();
    });
  }
})();
