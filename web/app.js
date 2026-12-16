(function () {
  "use strict";

  var config = window.MUSE_MIRROR_CONFIG || {};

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
    return date.toLocaleString("zh-CN", { dateStyle: "medium", timeStyle: "short" });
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
      var parts = ["版本 " + version];
      if (release.published_at) parts.push("发布于 " + formatDate(release.published_at));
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
      mainLabel.textContent = "下载 Muse " + version + " 安装包";
      mainMeta.textContent = mainAsset.name + " · " + formatBytes(mainAsset.size);
    } else {
      setStatus("Release 中没有找到 .msixbundle 文件，请检查镜像工作流输出。", "error");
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
        none.textContent = "此 Release 未附带依赖包";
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
        { test: /^SHA256SUMS.*\.txt$/i, label: "SHA-256 校验和" },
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

    setStatus(
      "已找到 " + version + "：安装包与 " + assets.length + " 个发布文件已就绪。",
      "ok"
    );
  }

  function load() {
    var repo = inferRepo();
    if (!repo) {
      setStatus(
        "尚未配置 GitHub 仓库。请在 web/config.js 中填写 repo（例如 \"yourname/muse-app-mirror\"），或通过 GitHub Pages 访问本页面。",
        "error"
      );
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
          copyButton.textContent = "已复制";
          window.setTimeout(function () {
            copyButton.textContent = "复制";
          }, 1600);
        };
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(text).then(done).catch(function () {
            copyButton.textContent = "复制失败";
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
        renderRelease(repo, release);
      })
      .catch(function (error) {
        var fallback = "https://github.com/" + repo + "/releases";
        var link = document.createElement("a");
        link.href = fallback;
        link.target = "_blank";
        link.rel = "noreferrer";
        link.textContent = "打开 Releases 页面";
        var status = byId("status");
        if (status) {
          status.className = "status error";
          status.textContent = "读取最新 Release 失败：" + error.message + "。请直接前往 ";
          status.appendChild(link);
          status.appendChild(document.createTextNode(" 下载。"));
        }
      });
  }

  load();
})();
