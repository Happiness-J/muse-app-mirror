# macOS 可行性调研

调研日期：2026-12-17，2026-12-18 复核，2026-12-22 再复核。只记录当天能打开的公开页面。没有下载安装包，没有在 Mac 上安装，也没有做签名或公证校验。这不是接入承诺。

2026-12-22 再复核仍没有找到可镜像的官方安装包。仍不接入，也不承诺哪一天接入。

## 有没有官方 macOS 版

有公开证据表明存在 Mac 上的官方 Muse 应用，但没有找到可镜像的官方安装包。

- `https://muse.ai/` 英文 HTML 写的是 “Chat with your agent using the Muse app on mobile, desktop or directly in WhatsApp”。同一页的中文渲染写的是“移动版、Mac 版 Muse 应用”。页面没有 `.dmg`、`.pkg` 或 App Store 链接。站点地图 11 个地址里没有下载页。`/download` 返回 HTTP 401。来源：2026-12-17 直接请求 `muse.ai` 与 `muse.ai/sitemap.xml`。
- Meta 帮助中心有文章 [How Muse works with your Mac](https://www.meta.com/help/superintelligence/1126304576638594/)，更新时间显示为 21 hours ago（相对 2026-12-17 打开页面的时刻）。正文描述的是 Mac 上的 Muse app 申请 macOS 的辅助功能、屏幕录制、完全磁盘访问、自动化和通知权限。文章正文没有安装包链接。来源：2026-12-17 浏览器打开该帮助页。
- 同站 [How to get started with Muse](https://www.meta.com/help/superintelligence/1331373868832401/) 只写了 App 和网页，并用 “Tap” 描述操作。没有 Mac 安装步骤。来源：2026-12-17 浏览器打开。
- 英文维基 [Muse (AI agent)](https://en.wikipedia.org/wiki/Muse_(AI_agent)) 在 2026-12-18 的信息框里，操作系统已写成 iOS、Android、web、macOS。正文仍把 2026-09-23 的能力写成 Meta 宣布可控制 macOS 应用。这是二手来源。官方帮助页已经描述正在使用的 Mac 应用，所以“即将推出”不能再当作当前状态。维基没有给出安装包地址。

`https://www.meta.com/muse/`、`https://www.meta.com/ai-glasses/muse/` 和 `https://www.meta.com/help/muse/` 在 2026-12-17 返回页面不可用或 HTTP 404。免责声明里的 `https://ai.meta.com/muse/` 返回 HTTP 200，标题是 Muse 产品介绍，正文没有下载链接。

## 官方分发渠道

查到的公开渠道：

| 渠道 | 2026-12-17 核实结果 | 2026-12-18 复核 |
| --- | --- | --- |
| 官网直链 `.dmg` / `.pkg` | 未找到。`muse.ai` 首页、站点地图和 Mac 帮助文都没有安装包地址。 | 仍未找到。`muse.ai` 与 `muse.ai/sitemap.xml` 都是 HTTP 200，站点地图仍是 11 个地址，没有下载页。`/download` 仍是 HTTP 401。首页英文仍是 mobile、desktop 或 WhatsApp，没有安装包链接。 |
| Mac App Store | iTunes Search API 没有返回独立的 Mac 软件记录。`entity=desktopSoftware` 对 “Muse from Meta” 的结果数是 0。 | 同一查询返回 4 条，没有 `com.facebook.hatch`。其中一条 `kind` 为 `mac-software` 的记录是别的开发者的 “Muze Smart Chatbot Assistant”，不是 Meta 的 Muse。 |
| iPhone / iPad App Store | 有。`https://apps.apple.com/us/app/muse-from-meta/id6760173601` 返回 HTTP 200。iTunes Lookup 的 `kind` 是 `software`，`bundleId` 是 `com.facebook.hatch`，`features` 是 `iosUniversal`，`minimumOsVersion` 是 `18.0`，`version` 是 `20.0`，`fileSizeBytes` 是 `165651456`。`supportedDevices` 有 133 项，没有名称含 Mac 的设备。Apple 产品页可见文字写 iPhone、iPad、Apple Watch，兼容性写 Requires iOS 18.0 or later，没有 macOS。 | 同一记录仍是 `software` / `iosUniversal`，`minimumOsVersion` 仍是 `18.0`。`version` 变为 `20.1`，`fileSizeBytes` 变为 `165819392`，`currentVersionReleaseDate` 是 `2026-12-16T17:48:24Z`。`supportedDevices` 仍是 133 项，没有名称含 Mac 的设备。产品页可见文字仍是 iPhone、iPad、Apple Watch，没有 macOS。这是 iOS 包，不是 Mac 包。 |
| Microsoft Store | 只有 Windows。DisplayCatalog `9PPFK9B2FP5M` 的允许平台是 `Windows.Desktop` 等 Windows 平台名，没有 Mac。商店页系统要求写着 “Available on: PC” 和 “OS: Windows 10 version 19041.0 or higher”。 |
| 网页 | `https://muse.ai/` 是官方产品与登录页，不是安装包分发页。 |

Mac 版应用具体从哪里安装，公开页面没有写明。可能是 App 内分发、登录后分发，或尚未公开的地址。这三种都没有在本次打开的页面里得到证实，不能当作事实。

## 和 Windows 镜像的差别

Windows 能做镜像，是因为 Microsoft Store 的 FE3 接口给出 `dl.delivery.mp.microsoft.com` 上的包地址，发布流可以下载原字节并在 `windows-latest` 上用 `Get-AuthenticodeSignature` 验证。macOS 目前缺的是这一步的前提：没有公开、稳定、无需登录的官方包地址。

即便以后出现官方 `.dmg` 或 `.pkg`，也不能把 Windows 流水线原样套过去：

- 文件名、版本号和 Windows 包不必相同。2026-12-28 的 Windows latest 是 `7.19.0.0`。2026-12-22 记下的 iOS 记录仍是 `21.0`，Mac 包版本还不知道。
- Apple 的签名和公证不是 Authenticode。完整检查需要在 macOS 上用 `codesign`、`spctl` 和 `stapler` 看 Gatekeeper、公证票据和开发者证书。Linux CI 没有 Apple 的信任链，不能宣称完成公证校验。
- Linux 上最多能做与平台无关的检查：记录官方 URL 和 SHA-256，用 `hdiutil` 以外的通用工具查看文件类型。`codesign` 和 `spctl` 不能在当前 `ubuntu-latest` 上替代。没有官方包之前，这些命令也没有可验证对象。
- 没有直链时，不从第三方转载站、论坛附件或来源不明的 `.dmg` 补一个包。

## 2026-12-18 复核

直接请求，没有登录：

- [How Muse works with your Mac](https://www.meta.com/help/superintelligence/1126304576638594/) HTTP 200。页面显示 Updated: a day ago。正文仍是权限说明：辅助功能、屏幕与系统音频录制、完全磁盘访问、自动化、通知。没有 `.dmg`、`.pkg` 或下载链接。
- [How to get started with Muse](https://www.meta.com/help/superintelligence/1331373868832401/) HTTP 200，Updated: 3 weeks ago。仍只写 App 和网页，操作用 “Tap”。没有 Mac 安装步骤。
- `https://www.meta.com/muse/`、`https://www.meta.com/ai-glasses/muse/`、`https://www.meta.com/help/muse/` 仍是 HTTP 404。`https://ai.meta.com/muse/` 仍是 HTTP 200。
- `https://muse.ai/support` HTTP 200。页面是联系支持的表单，没有安装包。

Linux 同一天另查了公开索引，不把它写成已发布：

- Snapcraft `store.json` 查询 `muse meta`：`packages` 为空，`total_items` 是 0。
- Ubuntu App Store 搜索 API 查询 `muse meta`：`clickindex:package` 为空。
- Flathub 网页搜索 `muse` 没有返回 Meta 的 Muse 应用。`muse.ai` 正文里的 “Secure VM is a persistent, isolated Linux computer” 指的是官方托管的虚拟机，不是可下载的 Linux 桌面客户端。

## 2026-12-22 再复核

直接请求，没有登录，也没有下载安装包。没有找到 `.dmg` 或 `.pkg`。仍不接入。

- `https://muse.ai/` HTTP 200。英文正文仍是 “Chat with your agent using the Muse app on mobile, desktop or directly in WhatsApp”。没有 `.dmg`、`.pkg` 或 App Store 链接。这次直接请求没有中文渲染，所以不再把“Mac 版”写成当天首页可见文字。
- `https://muse.ai/sitemap.xml` HTTP 200，13 个地址：`/`、`/business`、`/privacy`、`/security-and-privacy`、`/terms`、`/support`、`/blog`，以及 6 篇博客。没有下载页。2026-12-18 写的 11 个地址已经过时。`/download` 仍是 HTTP 401。
- `https://muse.ai/support` HTTP 200。仍是联系支持的表单，没有安装包。
- [How Muse works with your Mac](https://www.meta.com/help/superintelligence/1126304576638594/) 直接请求 HTTP 200，正文要等页面脚本跑完才出现。浏览器打开后标题仍是 How Muse works with your Mac，显示 Updated: 6 days ago。JSON-LD 的 `dateModified` 是 `2026-12-15T14:57:53-08:00`。可见正文仍是 macOS 权限：Accessibility、Screen & System Audio Recording、Full Disk Access、Automation、Notifications。没有 `.dmg`、`.pkg` 或下载链接。
- [How to get started with Muse](https://www.meta.com/help/superintelligence/1331373868832401/) 浏览器打开后 HTTP 页面显示 Updated: 3 weeks ago。仍写 app 或 web，操作用 “Tap”。没有 Mac 安装步骤，也没有安装包链接。
- `https://www.meta.com/muse/`、`https://www.meta.com/ai-glasses/muse/`、`https://www.meta.com/help/muse/` 仍是 HTTP 404。`https://ai.meta.com/muse/` 仍是 HTTP 200，标题是 Muse 产品介绍。正文里出现的 `.pkg` 是页面样式包文件名，不是 macOS 安装包。
- iTunes Lookup `id=6760173601` 仍是一条记录：`kind=software`，`bundleId=com.facebook.hatch`，`features` 是 `iosUniversal`，`minimumOsVersion` 是 `18.0`。`version` 从 `20.1` 变为 `21.0`，`fileSizeBytes` 从 `165819392` 变为 `139863040`，`currentVersionReleaseDate` 是 `2026-12-20T11:11:01Z`。`supportedDevices` 仍是 133 项，没有名称含 Mac 的设备。Apple 产品页 HTTP 200，可见文字仍是 iPhone、iPad、Apple Watch，Compatibility 写 Requires iOS 18.0 or later，Size 139.9 MB，Version 21.0。没有 macOS。这仍是 iOS 包，不是 Mac 包。
- iTunes Search API，`entity=desktopSoftware`，词是 “Muse from Meta”，返回 12 条。没有 `com.facebook.hatch`。`kind` 为 `mac-software` 的记录仍是别的开发者的软件，不是 Meta 的 Muse。
- 商店页 `https://apps.microsoft.com/detail/9ppfk9b2fp5m` 最终 HTTP 200。页面数据里 `allowedPlatforms` 只有 `Windows.Desktop`。系统要求的描述是 “PC” 和 “Windows 10 version 19041.0 or higher”。没有 Mac。
- 英文维基 [Muse (AI agent)](https://en.wikipedia.org/wiki/Muse_(AI_agent)) HTTP 200。信息框操作系统仍是 iOS、Android、web、macOS。正文仍把控制 macOS 应用写成 2026-09-23 宣布的能力。没有安装包地址。这仍是二手来源。
- Linux 索引同一天再查，不把它写成已发布。Snapcraft `v2/snaps/find` 查询 `muse meta`，`results` 是空数组。Flathub 网页搜索 `muse` 的结果是 MuseScore、Museum of All Things、MusE、MuseAmp，没有 Meta 的 Muse。`muse.ai` 正文里的 “Secure VM is a persistent, isolated Linux computer” 仍指官方托管的虚拟机，不是可下载的 Linux 桌面客户端。

## 未实测

- 没有 Mac 或 macOS 虚拟机，没有安装，没有打开 Muse.app。
- 没有登录 `muse.ai`，没有看到登录后是否提供下载。
- 没有在 App Store 的 Mac 客户端里搜索，只查了公开网页和 iTunes Search/Lookup API。
- 没有下载那个 iOS 包，也没有下载任何 macOS 包。
- 没有验证签名、公证、最低 macOS 版本、CPU 架构或 `Info.plist`。
- 没有把第三方商店里名字相近的软件当成 Muse。
