# Windows 分发渠道调研

调研日期：2026-12-17。2026-12-18 只改过当时过期的包版本，2026-12-20 只改了下面这一段里已经不是 latest 的版本号。2026-12-21 再核对了公开索引，没有改渠道结论。2026-12-22 改过已经过期的 GitHub 仓库搜索名次。同日再核对时，精确名不再是唯一结果。2026-12-23 再查时，「Muse Windows 安装」的第 1 名换了。只核实公开来源，没有向 winget-pkgs、Scoop 或 Chocolatey 提交 Issue 或 Pull Request，也没有新建包。这不是接入承诺。2026-12-28 只改了下面已经过期的 sitemap 日期、仓库 topics，以及 winget 源里的 Windows App Runtime 版本。渠道结论没有改。

对象是本仓库镜像的 Windows 官方原包。2026-12-22 的 latest 是 Release `muse-app-6.39.200.0`（published `2026-12-22T12:11:40Z`）里的 `Facebook.Muse_6.39.200.0_neutral_._8xx8rvfyw5nnt.msixbundle`（222,738,263 字节），以及同一次发布里的 Windows App Runtime 2.7.2.0 x64 / arm64 `.appx`。`muse-app-6.36.100.0` 的主包是 222,633,742 字节，仍保留，但已不是 latest。包清单声明的运行时最低版本是 `Microsoft.WindowsAppRuntime.2` `2.5.1.0`，最低系统版本是 `10.0.19041.0`。更早的 `muse-app-6.27.0.0` 主包是 222,307,897 字节，SHA-256 `b31d43d9f9c8e096c0092ce47765fa519f7c189fc017c689da6bea572ca8ea85`。渠道结论不随这个版本号变化：三个包管理渠道当前都不提交。

## 结论

| 渠道 | 2026-12-17 是否已有 Meta 桌面 Muse | 用本仓库镜像包提交 | 建议 |
| --- | --- | --- | --- |
| winget 官方源 | 没有 | 包类型匹配，但镜像 URL 不符合官方来源规则 | 唯一值得以后做的渠道；先由用户决定提交名义和维护人 |
| Scoop | 没有桌面 Muse；有另一个 Meta 产品 `muse-code` | 不适合主库，也不适合按 Scoop 的便携安装方式处理 | 不做 |
| Chocolatey | 没有查到同名包 | 社区库要求自写安装脚本并长期维护，嵌入二进制还有额外校验文件 | 不做 |

## winget

### 官方源里没有这个包

Windows Package Manager 社区源索引 `source2.msix`（HTTP 200，`sourceversion` `2026.1216.2155.34`，`last-modified` `2026-12-16T21:29:19Z`）里的 `Public/index.db` 有 17,422 个包。按 id、name、moniker 检索 `muse`、`facebook`、`Meta.`，没有 `Facebook.Muse`、`Meta.Muse` 或产品 ID `9PPFK9B2FP5M`。`pfns2` 里名称含 Muse 的 Package Family Name 只有 `muse.musehub_rb9pth70m6nz6`，不是 `Facebook.Muse_8xx8rvfyw5nnt`。

同一次检索能看到的相近包都是别的软件：`Muse.MuseHub` `3.6.2.2420`、`Musescore.Musescore`、`Pierre.Museeks`、`Meta.Oculus`、`Meta.QuestRemoteDesktop`、`Meta.Zstandard`、`facebook.watchman`、`facebook.pyrefly`。`manifests/m/Meta/` 下只有 Oculus、OculusPlatformUtility、QuestRemoteDesktop、Zstandard；`manifests/f/Facebook` 不存在；`manifests/m/Muse/` 下只有 MuseHub。

GitHub 代码搜索对 `microsoft/winget-pkgs` 查询 `9PPFK9B2FP5M`、`Facebook.Muse_8xx8rvfyw5nnt` 和 `PackageIdentifier: Facebook.` 都是 0 条。这个搜索对大仓库可能漏文件，所以“不在源里”以上面的源索引为准，不以代码搜索单独下结论。来源：2026-12-17 下载并查询 `https://cdn.winget.microsoft.com/cache/source2.msix`；GitHub Contents API 列出上述目录。

### manifest 在格式上能描述这个包

社区仓库 README 写明，当前接受的安装器包括 MSIX、MSI、APPX、MSIXBundle、APPXBundle 和 exe；脚本安装器不支持。`doc/Policies.md` 的安装器类型包含 MSIX 和 APPX，并明确不允许 `.bat`、`.ps1` 作为安装器。因此本仓库的 `Install-Muse.ps1` 不能当作 winget 安装器提交，只能把官方 `.msixbundle` 写成 `InstallerType: msix`。

schema `1.12.0` 的 installer 文档要求 `InstallerUrl` 和 `InstallerSha256`。`SignatureSha256` 对 MSIX 是推荐字段；同一文档写明，进入社区仓库的 MSIX 必须有签名，并建议写入包内 `AppxSignature.p7x` 的 SHA-256。`winget hash <文件> --msix` 可以计算它。本次没有为了填写这个字段而拆包。

MSIX 示例把 `InstallModes` 写成 `silent`，并填写 `PackageFamilyName`。`InstallModes` 文档写：社区仓库要求安装器支持 silent 和 silent with progress；客户端本身不根据这个字段改变行为。MSIX 没有单独的静默命令行参数。Policies 对安装行为的要求是：默认模式是 silent with progress，可以显示界面，但不能要求用户操作。依赖如果弹出交互，包不能进入社区仓库。

`PackageDependencies` 只能引用同一源里的包标识。2026-12-17 的源索引已有 `Microsoft.WindowsAppRuntime.2`，显示名 Windows App Runtime 2.0，最新版本 `2.7.0`。本包声明的最低版本是 `2.5.1.0`，镜像里附带的依赖是 `2.7.2.0`。2026-12-18 再看 `manifests/m/Microsoft/WindowsAppRuntime/2`，目录仍只有到 `2.7.0`，没有 `2.7.2`。索引落后于已发布的运行时，不能把索引版本写成已经满足镜像附带的 `2.7.2.0`。Learn 的仓库文档把校验失败标签 `Validation-MSIX-Dependency` 解释为 MSIX 依赖无法解析，处理方式是补齐组件或在 manifest 里声明依赖后重提。

`Markets` 和 `ExcludedMarkets` 在 schema 里标为 Restricted Field。本次没有核实普通贡献者能否用它们表达商店地区限制。

### 用本仓库镜像地址提交不合规

这是不做的直接原因。

- Learn 政策 1.1.4 写明：`InstallerUrl` 必须是 ISV 的发布位置，来自下载网站的产品不被允许。
- `doc/Policies.md` 写明：manifest URL 应来自官方来源或发布者，安装器 URL 需要能从发布者网站找到；优先每个版本使用唯一 URL，避免固定地址替换文件后哈希失效。
- `doc/Validation.md` 第 4 步检查域名是否为该发布者的已批准官方域，并会标记非官方镜像、下载聚合站和短链接。失败标签包括 `Validation-Domain`、`Validation-Unapproved-URL`、`Validation-Indirect-URL`。
- 同一文档第 7 步下载安装器，比对 `InstallerSha256`，做静态扫描和 PUA 检查。哈希不一致会失败；被标成 PUA 的包不能接收，不论应用本身是否正当。
- 仓库 README 还写明：如果第三方禁止链接其材料，或者链接侵犯第三方权利，就不能提交。

`github.com/Happiness-J/muse-app-mirror` 是非官方镜像，不是 Meta 的发布位置。把 Release 资产写成 `InstallerUrl`，正好落在上述镜像和第三方链接规则里。本次没有把商店 FE3 返回的 `tlu.dl.delivery.mp.microsoft.com` 地址写成可用替代：本仓库记录该地址会变化。`6.27.0.0` 主包的签名叶子证书 `NotAfter` 是 `2026-12-19T17:18:58Z`，该包有时间戳副署（见 `docs/operations.md`）。证书过期之后再装一次，要到这个时点之后，本次没有做。这不改变直链会变、不能当长期唯一 URL 的结论。商店直链是否会被域名校验接受，本次没有提交验证。

### 审核和后续维护

一次 PR 只能包含一个包的一个版本，且只能改 manifest 文件。新包比版本更新接受更严格的人工审核。自动校验通过后仍要社区版主批准，合并后通常一小时内进入源。首次提交还要签 Microsoft CLA。校验流水线会实际下载并安装，所以 PR 作者需要能在 Windows 上测试无人值守安装。来源：`microsoft/winget-pkgs` 的 `doc/Validation.md`、`CONTRIBUTING.md`、`doc/Moderation.md`，以及 Microsoft Learn 的 repository 与 policies 页面，均于 2026-12-17 读取。

版本每次变化都要新的 manifest、新的文件哈希和签名哈希。本仓库已有镜像流水线，但 winget PR 不能由“把 URL 指到 latest”自动满足，因为哈希必须对应该版本的固定文件。

## Scoop

Scoop 主库、Extras 和 Nonportable 都没有桌面 Muse 的 manifest。精确路径 `bucket/muse.json`、`facebook-muse.json`、`muse-from-meta.json`、`meta-muse.json` 在这三个仓库都是 HTTP 404。GitHub 代码搜索 `9PPFK9B2FP5M`、`Facebook.Muse` 和组织范围内的 `filename:muse.json` 都是 0 条。

主库有 `muse-code.json`，版本 `1.5.0-R11039.1`。描述是 “Meta's coding agent for the terminal and CI, built for Muse Spark.”，主页是 `https://dev.meta.ai/docs/muse-code`，下载地址在 `lookaside.facebook.com`，文件名是 `muse-x86-windows.exe` 和 `muse-aarch64-windows.exe`。这是另一个 Meta 产品，不是 Microsoft Store 上的 Muse 桌面应用，不能复用这个包名。

主库收录标准要求知名开发者工具、最新稳定版、完整版、标准安装，以及非 GUI。桌面 Muse 不符合“非 GUI”。Extras 接收不符合主库标准的 manifest，贡献指南要求优先便携式配置，测试安装、卸载和持久化，并配置 `checkver` / `autoupdate`；只改版本号的 PR 不收，Excavator 大约每 4 小时自动更新。App Manifests 文档把 `installer.script` 定义为用命令代替安装文件执行；`hash` 默认是 SHA-256。

已有的 MSIX 例子不适合照搬。Extras 的 `modernflyouts` 下载 `.Msixbundle` 后用 7-Zip 解开，再删除其他文件，不是调用系统的 MSIX 安装。Muse 这 222 MB 的签名包如果解开，会失去本次镜像要保留的原始签名安装路径，也会把 Windows App Runtime 依赖甩给用户。用 `installer.script` 去调用 `Add-AppxPackage` 则要长期维护脚本、依赖和自动更新。Scoop 没有本次查到的“只接受官方域名”条款，但维护成本落在清单作者身上。来源：2026-12-17 的 GitHub Contents / 代码搜索，以及 Scoop wiki 的 App Manifests、主库标准和 `.github/CONTRIBUTING.md`。

## Chocolatey

社区库网页搜索 `Muse from Meta` 显示 “Found 0 Stable Community Maintained Packages”。包页 `https://community.chocolatey.org/packages/muse` 和 `/packages/facebook-muse` 都是 HTTP 404。OData `Packages()` 过滤 `substringof('muse',Id)` 与 `substringof('facebook',Id)` 都返回 0 个 entry；搜索 `facebook` 时页面显示 130 个稳定包，列出的是 caprine、franz、watchman 等，没有 Muse 桌面应用。`/api/v2/Search()` 这次返回 HTTP 400，所以“没有包”以上面的包页、OData 过滤和网页结果为准。

Chocolatey 社区包通常是 nuspec 加 `chocolateyInstall.ps1`，由脚本下载或调用安装器，不是一份原生 msix manifest。规则页写明：

- 包内带二进制时必须有 `LICENSE.txt` 一类许可文件，只写 LicenseUrl 不够，因为 URL 以后可能变化。
- 包内带二进制时还必须有 `VERIFICATION.txt`，说明如何到官方位置核对文件。
- 校验和规则 `CPMR0027` 被标为 Requirement，但规则页同时写明它还没有在 package-validator 中实现，页面仍是 stub。不能把它写成已经自动强制。

审核通过前，维护者要按审核意见修改并重新上传同一版本。包过期或损坏时，社区先联系维护者；维护者不再处理时走接管流程。来源：2026-12-17 打开的 Chocolatey 文档 `cpmr0005`、`cpmr0006`、`cpmr0027`、Package Triage Process，以及 community.chocolatey.org 的包页和 OData。

因此 Chocolatey 能技术上包一层脚本，但要比 winget 多维护脚本、许可说明、校验说明和每次版本更新。嵌入 222 MB 原包还会把分发和校验责任放进 nupkg。本项目的红线是只镜像原包，不改包，这个渠道没有比现有 GitHub Release 更好的结果。

## 建议

值得继续评估的只有 winget，而且现在不能提交。

先要用户决定的是：

1. 提交名义。社区 manifest 可以由个人提交，但 `InstallerUrl` 必须是 Meta 的官方发布地址。本仓库没有这样的稳定地址。除非 Meta 提供版本化官方直链，或者用户明确改用 Microsoft Store 分发并接受其审核，否则没有合规 URL。
2. 维护人。每个商店版本都要新 manifest、新哈希、Windows 上的无人值守安装测试，以及 PR 审核往返。需要指定 GitHub 账号签 CLA，并承诺版本更新后继续提交；否则源里的包会停在旧版本。
3. 依赖策略。要决定声明 `Microsoft.WindowsAppRuntime.2`，还是假定系统已有足够新的运行时。2026-12-28 再看时，源目录已经有 `2.7.2`，不再只有 `2.7.0`。声明前仍要核对这个依赖是不是本包实际要求的 Windows App Runtime，不能只看最低版本 `2.5.1.0`。

在这三项有决定之前，不创建 winget manifest，不向 `microsoft/winget-pkgs` 开 PR。Scoop 和 Chocolatey 不建议做。

## 未核实

- 没有在 Windows 上运行 `winget search`，本机没有 winget。官方源索引是直接查的。
- 没有计算 `.msixbundle` 内 `AppxSignature.p7x` 的 `SignatureSha256`，没有拆包。
- 没有向校验流水线提交 URL，因此没有实测域名校验、SmartScreen、杀毒扫描或 MSIX 依赖解析的最终结论。
- 没有核实普通贡献者提交 `Markets` 是否会被拒绝。
- Scoop 的 Nonportable 目录列表只看了接口返回的 135 个文件名；精确包名路径和代码搜索是分开做的。
- Chocolatey 的 `Search()` 函数返回 HTTP 400；没有用它作为“没有包”的证据。


## 搜索引擎提交材料

这一节只核对用户自己提交时要用的地址和步骤。本仓库不登录 Bing Webmaster 或 Google Search Console，也不代为提交。

| 项 | 值 |
| --- | --- |
| 站点 | `https://happiness-j.github.io/muse-app-mirror/` |
| Sitemap | `https://happiness-j.github.io/muse-app-mirror/sitemap.xml` |
| robots | `https://happiness-j.github.io/muse-app-mirror/robots.txt` |

## 2026-12-21 再核对

只读公开来源，没有登录，没有提交。

| 项 | 2026-12-21 的结果 |
| --- | --- |
| 仓库 | 2 stars、2 forks。description 和 homepage 已是下载页。topics 是 `direct-download`、`microsoft-store`、`mirror`、`msix`、`msixbundle`、`muse`、`windows`、`windows-install`。没有再改。 |
| GitHub 仓库搜索 | 2026-12-22 的名次已经过期。`2026-12-22T20:52:58Z` 只读再查：「Muse 下载」仍是 27 条，本仓库第 3，第 1 仍是 `Xmader/musescore-downloader`（2773 stars）。「Muse Windows 安装」变成 15 条，本仓库仍是第 4；第 1 换成 `YOIMIYA66/muse-windows-install`（12 stars），`geisusu/muse-phone-control`（17 stars）降到第 2。「Muse 微软商店」仍是 1 条，就是本仓库。「不用微软商店装 Muse」仍是 0 条。精确名 `muse-app-mirror` 仍是 3 条，本仓库第 1。 |
| Bing RSS（zh-CN） | `2026-12-22T20:53:15Z` 用 `format=rss` 与 `setlang=zh-CN`，这五个词的前 10 仍没有本仓库。`cc=CN` 时五个词不再返回同一组前 10。「Muse 下载」这一组里有 Meta 下载页和商店页。不带 `cc=CN` 时，「Muse 下载」的第 7 是 `YOIMIYA66/muse-windows-install`，本仓库不在其中；其余四词仍是日文结果。 |
| winget 源索引 | `source2.msix` HTTP 200，`last-modified` `2026-12-20T02:17:22Z`，`Public/index.db` 17,470 个包。没有 `Facebook.Muse`、`Meta.Muse` 或 `9PPFK9B2FP5M`。`pfns2` 里名称含 Muse 的仍只有 `muse.musehub_rb9pth70m6nz6`。GitHub 代码搜索 `9PPFK9B2FP5M` 与 `Facebook.Muse_8xx8rvfyw5nnt` 仍是 0 条。 |
| Windows App Runtime | 索引里 `Microsoft.WindowsAppRuntime.2` 最新仍是 `2.7.0`。`manifests/m/Microsoft/WindowsAppRuntime/2` 列到 `2.7.0`，没有 `2.7.2`。镜像附带的依赖仍是 `2.7.2.0`。 |
| winget 规则 | Policies 仍写明脚本安装器不允许，所以 `Install-Muse.ps1` 不能当安装器。Validation 的 URL Domain Validation 要求 `InstallerUrl` 来自出版方官网可发现的域名，第三方镜像会被标成 `Validation-Domain`。本仓库的 GitHub Release 不是这个域名。 |
| Scoop | 主库 `bucket/muse-code.json` 仍是另一个 Meta 产品，单文件 `muse.exe`，不是这个 `.msixbundle`。代码搜索 `Facebook.Muse` 是 0 条。Scoop 按便携清单放一个可执行文件；本包还要带 Windows App Runtime，并且不能改官方包。 |
| Chocolatey | 不重查包页。上一节的结论不变：要自写脚本并长期维护，不做。 |
| 下载页分享信息 | `og:image` 仍是 `1200×630` 的 `web/og.png`。仓库 About 的社交预览图仍是空的，GitHub 用自动图。可上传的 `1280×640` 图在 `assets/social-preview.png`，上传步骤见下一节。 |
| sitemap | 页面在 `2026-12-23` 又改过，退出码 31 补上了清单没写大小。`web/sitemap.xml` 的 `lastmod` 是 `2026-12-23`。`2026-12-22T19:04:02Z` 再取公开页，`https://happiness-j.github.io/muse-app-mirror/sitemap.xml` 已是这一天，HTTP 200。上一行写下的「要等这次 Pages 部署」已经过期。 |

渠道结论不变：winget 格式上能写 `.msixbundle`，但安装地址过不了官方域名规则，而且不能把依赖脚本当成安装器。Scoop 和 Chocolatey 仍不适合。三项用户决定之前不提交。

## 2026-12-28 再核对

只读公开来源，没有登录，没有提交。上一节按日期写下的结果留着；这一节只改已经对不上的现状。

| 项 | 2026-12-28 的结果 |
| --- | --- |
| 仓库 | 5 stars、2 forks。description 仍是 241 个字符，homepage 仍是下载页。topics 不再是上面那 8 个，现在是 `direct-download`、`microsoft-store`、`mirror`、`msix`、`msixbundle`、`muse`、`muse-app`、`powershell`、`unofficial`、`windows`、`windows-app`、`windows-install`，共 12 个。本轮没有调用修改接口。 |
| sitemap | `2026-12-29` 再取公开页，`web/sitemap.xml` 和 `https://happiness-j.github.io/muse-app-mirror/sitemap.xml` 的 `lastmod` 都是 `2026-12-29`，HTTP 200。上面写成 `2026-12-25` 的那一行已经过期。地址仍是这一个，`robots.txt` 仍指向它。 |
| Windows App Runtime | `manifests/m/Microsoft/WindowsAppRuntime/2` 现在列到 `2.7.2`，`PackageVersion` 是 `2.7.2`，显示版本 `2.7.2.0`。上面「没有 `2.7.2`」和「最新仍是 `2.7.0`」已经过期。这是 winget 的安装器清单，不是本仓库附带的 `.appx`。 |
| 其余链接 | 下载页、`releases/latest`、`Install-Muse.ps1`、`robots.txt`、`muse-code` 主页和 Chocolatey 两个包页都还在。后两个仍是 HTTP 404。`bucket/muse-code.json` 仍是另一个 Meta 产品，版本已是 `1.5.5-R11585.1`，主页没变。 |

渠道结论不变：winget 格式上能写 `.msixbundle`，但安装地址过不了官方域名规则，而且不能把依赖脚本当成安装器。Scoop 和 Chocolatey 仍不适合。三项用户决定之前不提交。


`web/sitemap.xml` 只有上面这一个地址，`lastmod` 是页面最近一次改动的日期。`web/robots.txt` 允许抓取，并指向这份 sitemap。下载页、sitemap 和 robots 都由 GitHub Pages 提供，不是仓库首页 `https://github.com/Happiness-J/muse-app-mirror`。

用户自己提交时：

1. 用上面的站点地址添加资源，不要填 GitHub 仓库地址。
2. 提交上面的 sitemap 地址。Bing 在 Webmaster Tools 的 Sitemaps；Google 在 Search Console 的站点地图。
3. 提交后看工具里的抓取结果。公开搜索名次不由这次提交保证。



## 仓库社交预览图

仓库 About 的社交预览图要在网页里上传。GitHub 不接受用仓库文件代替这次上传，所以把图放进仓库不会自动换掉社交卡。上传由仓库管理员自己做。本轮没有登录网页，也没有代为上传。

用这一张：`assets/social-preview.png`。尺寸是 `1280×640`。图上写的是 Windows 一行命令安装，官方包原样、可校验，以及 `Install-Muse.ps1 -Online`。也写了非官方镜像，手机、Mac、Linux 装不了。不要改用 `web/og.png`，那是下载页的 `1200×630` 分享图。

1. 打开 `https://github.com/Happiness-J/muse-app-mirror/settings`。
2. 在 General 里找到 Social preview。
3. 点 Edit，再点 Upload an image。
4. 选仓库里的 `assets/social-preview.png`。
5. 保存后，仓库首页和分享出去的卡片会换成这一张。GitHub 可能要过一会儿才刷新缓存。

`2026-12-22` 只改了 description。homepage 和 topics 与下表一致，没有调用修改接口。

| 字段 | 现状 |
| --- | --- |
| description | `非官方镜像。不是官方下载。Muse Windows 下载与安装：一条命令安装官方 .msixbundle，字节不改。微软商店打不开、或商店里搜不到时用这一页，也不改系统地区。手机、Mac、Linux 装不了。Unofficial mirror. Not an official download, and it does not change the Windows region. A phone, Mac, or Linux machine cannot install it.` |
| homepage | `https://happiness-j.github.io/muse-app-mirror/` |
| topics | `direct-download`、`microsoft-store`、`mirror`、`msix`、`msixbundle`、`muse`、`windows`、`windows-install` |

description 仍没有写版本号，也没有写探测间隔。补上的是商店里可能搜不到，以及这一页不改系统地区。2026-12-26 起这两句也在中英 README 首段，仓库简介之前没有。241 个字符，低于 350。当时的 latest 是 `muse-app-6.36.100.0`。homepage 是下载页，不是仓库地址。topics 仍是上面这 8 个。
`2026-12-24` 只把「不是官方下载」提前，字符数仍是 241，没有调用 topics 或 homepage 接口。GitHub 仓库搜索卡片只画出简介前 138 个字符，后面变成省略号。改前这 138 个字符里没有「不是官方下载」，英文 `Not an official download` 被截成 `Not an officia`。改后这 138 个字符同时有「不是官方下载」和「Muse Windows 下载」。「也不改系统地区」仍在全文里，只是落到卡片后面。homepage 和 topics 没有改。
`2026-12-30` 把安装方法提前到搜索卡片里。公开简介当时仍是上面这 241 个字符。前 138 个字符停在「一条命令安装官方 .msixbundle，字节不改。微软商店打不开、或商店里搜不到」，没有「Windows PowerShell」。下载页静态说明和 JSON-LD 已经写了这一句。现在改成下面这一句，253 个字符，仍低于 350。前 138 个字符同时有「不是官方下载」「Muse Windows 下载」「Windows PowerShell」和「也不改系统地区」。homepage 和 topics 没有改。

`非官方镜像。不是官方下载。Muse Windows 下载：一条 Windows PowerShell 命令安装官方 .msixbundle，字节不改。商店打不开或搜不到时用这一页，也不改系统地区。手机、Mac、Linux 装不了。Unofficial mirror. Not an official download. One Windows PowerShell command installs it. A phone, Mac, or Linux machine cannot install it.`
Dependabot 的漏洞告警要仓库管理员在 Settings → Advanced Security 里打开。只读接口返回的是告警未启用，本仓库不能代为打开。版本更新配置在 `.github/dependabot.yml`，已经覆盖 github-actions 和 pip。
