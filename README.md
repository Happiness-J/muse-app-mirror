# muse-app-mirror

[English](README.en.md)

[![CI](https://img.shields.io/github/actions/workflow/status/Happiness-J/muse-app-mirror/ci.yml?label=CI)](https://github.com/Happiness-J/muse-app-mirror/actions/workflows/ci.yml)
[![mirror](https://img.shields.io/github/actions/workflow/status/Happiness-J/muse-app-mirror/mirror.yml?label=mirror)](https://github.com/Happiness-J/muse-app-mirror/actions/workflows/mirror.yml)
[![release](https://img.shields.io/github/v/release/Happiness-J/muse-app-mirror?display_name=tag&label=release)](https://github.com/Happiness-J/muse-app-mirror/releases/latest)

> 把 Meta 的 **Muse 桌面端官方安装包**原样、可校验、可追溯地镜像到 GitHub Release。  
> Windows 先行，macOS 规划接入，Linux 随官方客户端发布同步支持。

![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20planned%20%7C%20Linux%20tracking-2ea44f)
![License](https://img.shields.io/badge/license-MIT-blue)

面向不习惯使用 Microsoft Store、商店地区受限，或需要直链下载、离线安装、固定版本归档与哈希校验的用户，提供官方安装包、运行时依赖、校验文件、发布清单和安装脚本。

> [!IMPORTANT]
> **非官方项目**：与 Meta Platforms, Inc.、Microsoft Corporation 无任何隶属、合作或背书关系。  
> 本项目只原样镜像官方渠道提供的安装包，**不修改、不捆绑、不破解、不绕过**账号、地区、授权或企业策略。如果 Microsoft Store 可直接使用，请优先选择 [Microsoft Store](https://apps.microsoft.com/detail/9PPFK9B2FP5M)。

## 为什么做这个项目

### 1. 大多数人更习惯直接下载安装包

最直接的原因：**在 Windows 上，大多数人更习惯从网页下载 `.exe` 安装包，双击后按向导安装，而不是先打开 Microsoft Store 搜索、登录账号、再点安装。**

这种习惯看重的并不只是扩展名，而是：

- **入口直接**：打开网页或链接就能下载，不需要先经过商店客户端；
- **文件透明**：文件名、版本、大小、发布时间都可见，可以自己计算和核对哈希；
- **可保存、可携带**：下载一次后可以备份、传到内网、拷进 U 盘，或在离线机器上安装；
- **可固定版本**：需要回滚或批量部署时，可以直接保留指定版本；
- **可校验**：可以核对 SHA-256 和数字签名，而不是只能点击“安装”。

### 2. Microsoft Store 并不总是最顺手的渠道

Microsoft Store 是官方渠道，但并非对所有用户都方便：

- 可能受 Store 客户端状态、账号登录、区域商店可用性和网络环境影响；
- 在中国大陆等地区，Store 中可能搜索不到 Muse；
- 历史版本、精确版本直链、离线分发和自动化部署不够直接；
- 下载或安装失败时，问题可能来自商店、账号、区域、网络或本机策略，排查链路较长。

因此，本项目提供一个**官方直链镜像**作为补充：不替代官方渠道，也不改变 Meta 对账号、地区和服务可用性的限制。

### 3. 原样镜像，而不是重打包

目前 Muse Windows 版官方分发的是带数字签名的 `.msixbundle`，Meta 并没有提供官方 `.exe` 或 `.msi`。把 `.msixbundle` 解包重打成 `.msi`，或者伪装成官方 `.exe`，会带来几个问题：

- 破坏 Meta / Microsoft 的原始数字签名，无法证明文件来源；
- 可能破坏包清单、依赖声明、更新机制和权限模型；
- 用户难以区分“官方原包”和“第三方改包”；
- 增加不必要的安全和合规风险。

所以本项目采取更稳妥的做法：

1. 原样镜像官方 `.msixbundle` 和运行时依赖 `.appx`；
2. 自动计算 SHA-256，验证 Authenticode 签名和包内清单；
3. 提供 PowerShell 安装脚本，把“校验文件 → 安装依赖 → 安装 Muse”串起来；
4. 后续如有必要，再增加**独立、开源、非官方**的 `.exe` 引导器：它只负责下载或读取官方包、校验完整性和签名，再调用系统安装接口，不修改 Muse 本体。

### 4. 为什么未来还要加入 macOS 和 Linux

Muse 是跨平台产品，不同系统的官方分发方式也不一样：

- **Windows**：官方通过 Microsoft Store 分发 `.msixbundle`，采用 `.exe` 习惯的用户缺少直接下载入口；
- **macOS**：2026-12-17 的公开页面能确认有 Mac 上的官方 Muse 应用，但没有找到官网 `.dmg` / `.pkg` 直链，也没有独立的 Mac App Store 记录。详情和未实测项见 [docs/macos-feasibility.md](docs/macos-feasibility.md)。在找到可校验的官方原包之前，不把它写成已支持；
- **Linux**：截至 2026-12-16，Meta 尚未发布官方 Linux 桌面客户端。本项目不会制作或分发非官方重打包版本；一旦官方发布，将按同样的原样镜像与校验标准接入。

最终目标是让这个仓库成为 **Meta Muse 桌面端安装包的跨平台归档入口**：不管用户使用 Windows、macOS 还是 Linux，都能找到官方原包、清楚知道文件来源，并能验证文件没有被修改。

## 项目目标

- 为 Muse 桌面端提供**跨平台官方安装包镜像**：Windows → macOS → Linux。
- 每次发布都明确回答三个问题：**文件来自哪里、是否被修改、如何校验**。
- 为普通用户提供尽量简单的下载与安装体验，也为自动化和归档场景提供稳定的机器可读元数据。
- 坚持原样分发：不修改官方包、不捆绑任何内容、不绕过地区/账号/组织策略。
- 保持透明：安装包、校验值、签名信息、生成脚本和发布流程全部公开可查。

## 平台支持状态

| 平台 | 官方分发方式 | 当前状态 | 计划产物 |
| --- | --- | --- | --- |
| Windows | Microsoft Store `.msixbundle` + 运行时依赖 | **已可用（MVP）** | 官方主包、依赖包、SHA-256、`release-manifest.json`、`Install-Muse.ps1`、静态下载页 |
| macOS | 官方 Mac 应用存在；安装包渠道未确认 | **未接入** | 找到官方原包后再做镜像与校验；见 `docs/macos-feasibility.md` |
| Linux | 官方尚未发布 | **持续关注** | 官方客户端发布后原样接入，保留其实际发行格式并校验 |

## 当前镜像内容（Windows）

| 项目 | 值 |
| --- | --- |
| 产品 | Muse from Meta |
| Store Product ID | `9PPFK9B2FP5M` |
| 包身份 | `Facebook.Muse` |
| PackageFamilyName | `Facebook.Muse_8xx8rvfyw5nnt` |
| 包格式 | `MsixBundle`（内含 `x64` 与 `arm64`） |
| 最低系统 | Windows 10 build 19041 / Windows 11 |
| 运行时依赖 | `Microsoft.WindowsAppRuntime.2`（当前清单最低版本 `2.5.1.0`） |
| 主包体积 | 约 222 MB（随版本变化） |

每个 Windows Release 包含：

- `Facebook.Muse_<version>_neutral_~_8xx8rvfyw5nnt.msixbundle` — 官方 Muse 主安装包
- `Microsoft.WindowsAppRuntime.2_<version>_{x64,arm64}__8wekyb3d8bbwe.appx` — 必需的框架依赖包
- `SHA256SUMS-windows.txt` — 所有安装包的 SHA-256
- `release-manifest.json` — 机器可读元数据（版本、签名、依赖、内部包信息）
- `Install-Muse.ps1` — 可选的校验与安装脚本
- `release-notes.md` — 发布说明

后续 macOS / Linux 接入后，Release 会增加对应平台的原始安装包和校验文件；`release-manifest.json` 计划在现有顶层 `windows` 字段旁增加 `macos`、`linux` 字段，必要时通过 `schemaVersion` 升级保持兼容。

## 下载与安装

当前开放 Windows 版本。发布后可在仓库的 **Releases** 页面下载全部文件。本仓库的下载页在 <https://happiness-j.github.io/muse-app-mirror/>；`web/` 也可部署到任意静态托管。

### 方式一：手动安装

1. 下载 `.msixbundle` 主包和对应架构的 `Microsoft.WindowsAppRuntime.2_*.appx` 依赖包（`x64` 或 `arm64`）。
2. 先安装依赖包：双击 `.appx`，或运行：

   ```powershell
   Add-AppxPackage .\Microsoft.WindowsAppRuntime.2_*_x64__8wekyb3d8bbwe.appx
   ```

3. 双击 `Facebook.Muse_*.msixbundle`（会调起 Windows App Installer），按提示完成安装。
4. 从开始菜单启动 Muse，并登录 Meta 账号。

### 方式二：一条命令在线安装

在 Windows PowerShell 里运行下面这一行。它会从最新的 GitHub Release 下载安装脚本，带 `-Online` 执行，再由脚本下载校验清单和全部安装包，核对 SHA-256，安装对应架构的依赖，然后安装 Muse：

```powershell
& ([scriptblock]::Create((irm https://github.com/Happiness-J/muse-app-mirror/releases/latest/download/Install-Muse.ps1))) -Online
```

`irm | iex` 会直接执行刚下载的脚本。只想先看清它会做什么，可以先把脚本存下来：

```powershell
irm https://github.com/Happiness-J/muse-app-mirror/releases/latest/download/Install-Muse.ps1 -OutFile .\Install-Muse.ps1
powershell -ExecutionPolicy Bypass -File .\Install-Muse.ps1 -Online -VerifyOnly
powershell -ExecutionPolicy Bypass -File .\Install-Muse.ps1 -Online -WhatIf
powershell -ExecutionPolicy Bypass -File .\Install-Muse.ps1 -Online
```

指定某一次发布时，在命令末尾加上 `-ReleaseTag muse-app-<version>`，例如当前仍保留的 `muse-app-6.25.0.0`。本机已经装了更新的 Muse 时，脚本会停下来并说明 Windows 不会用旧版本替换它，已安装的版本保持不变。默认按本机架构安装：`PROCESSOR_ARCHITECTURE`（或 WOW64 下的 `PROCESSOR_ARCHITEW6432`）为 `ARM64` 时选 arm64 依赖，否则选 x64。`-Architecture` 只能写成这台电脑的架构；写了另一套架构会直接报错，不会去装那个依赖包。这一行会把文件下载到 `%USERPROFILE%\MuseAppMirror`。已经存在且 SHA-256 相符的文件不会重复下载。安装包已经在脚本旁边时，不要加 `-Online`，直接运行脚本就只做本地校验和安装。

主包是同时包含 x64 与 arm64 的 `.msixbundle`，两种架构共用这一行命令。x64 的在线安装已在 Windows 11 虚拟机上跑通；arm64 只核对了脚本的架构选择和 arm64 依赖包在 Release 里，**没有在 ARM64 实机上安装过**。

这一行在 Windows PowerShell 5.1 和 PowerShell 7 上都能跑。普通用户和已提升权限的管理员都能执行；包只注册给当前用户，不是全机安装。没有交互登录的 SYSTEM 任务会在安装依赖时失败（本次实测 HRESULT 0x80073CF9），不要用那种方式运行。

2026-12-17 在同一台 Windows 11 x64 虚拟机上实测：5.1（`5.1.26100.9444`）此前已完成在线安装；PowerShell 7.6.11 卸掉当时的 `Facebook.Muse` 6.27.0.0 后执行该行，装回 6.27.0.0（Status Ok），再跑一次输出 `Nothing changed`，`-Online -VerifyOnly` 校验 3 个包后退出、没有安装。同一天稍后，这台虚拟机已从 6.27.0.0 覆盖升级到 6.31.0.0。

### 怎么升级到新版本

镜像不会改 Muse 自己的更新逻辑，也不会在后台替你升级。新版本发布后，重跑上面那一行即可：脚本向 GitHub 要**最新** Release，下载校验清单和安装包（哈希已相符的文件会留下），校验通过后调用 `Add-AppxPackage`。对同一个 `Facebook.Muse` 包，这一步是覆盖安装，开始菜单里的版本会变成新版本。已经是这个版本时，脚本说明无需改动并退出。下载失败时会重试有限次数，然后说明没有安装任何包。想先确认而不安装，把命令末尾的 `-Online` 换成先保存脚本再跑 `-Online -VerifyOnly`。

### 怎么卸载

```powershell
Get-AppxPackage Facebook.Muse | Remove-AppxPackage
```

这只移除当前用户的 Muse。Windows App Runtime 是系统共享依赖，卸载 Muse 时不要删它。这一行在准备离线安装测试时用来卸掉已安装的 Muse，随后离线安装能再次装上。

### 方式三：文件已经下载到同一个目录

```powershell
powershell -ExecutionPolicy Bypass -File .\Install-Muse.ps1 -VerifyOnly   # 只校验，不安装
powershell -ExecutionPolicy Bypass -File .\Install-Muse.ps1 -WhatIf       # 预演安装步骤，不实际安装
powershell -ExecutionPolicy Bypass -File .\Install-Muse.ps1              # 校验、装依赖、装 Muse
powershell -ExecutionPolicy Bypass -File .\Install-Muse.ps1 -Architecture arm64
```

脚本会：

- 在线模式下，先从 GitHub Release 下载 `SHA256SUMS-windows.txt` 和其中列出的安装包；
- 按 `SHA256SUMS-windows.txt` 校验同目录所有安装包，任一文件不符就停止，不安装；
- 根据当前系统架构选择并安装 `Microsoft.WindowsAppRuntime.2`（如果系统中已有同版本或更新版本则跳过）；
- 调用 `Add-AppxPackage` 安装 Muse 的 `.msixbundle`。

脚本不会绕过企业/学校的侧载（sideloading）策略或 App Installer 限制。

## 校验安装包

```powershell
Get-FileHash -Algorithm SHA256 .\Facebook.Muse_*.msixbundle
Get-AuthenticodeSignature .\Facebook.Muse_*.msixbundle |
  Format-List Status, StatusMessage, SignerCertificate
```

- 把 `SHA256SUMS-windows.txt` 和安装包放在同一目录后，也可以一次对完：

  ```powershell
  Get-FileHash -Algorithm SHA256 .\Facebook.Muse_*.msixbundle, .\Microsoft.WindowsAppRuntime.2_*.appx
  Get-Content .\SHA256SUMS-windows.txt
  ```

  左边两列是 64 位十六进制哈希，右边是文件名（中间两个空格）。哈希必须逐字相同；安装脚本发现任一文件不符会直接退出，不会调用安装。
- 计算出的 SHA-256 应与 `SHA256SUMS-windows.txt` 和 `release-manifest.json` 中一致。
- 签名 `Status` 应为 `Valid`。Muse 主包使用 Microsoft Store 签名证书（证书 Subject 为 GUID 形式的 `CN=...`，与包清单 Publisher 一致，签发者为 `Microsoft Marketplace CA`），并带时间戳。
- 工作流发布前会自动验证：文件长度、SHA-256、Authenticode 签名、发布者匹配、bundle 版本、内部 `.msix` 架构，以及 `Microsoft.WindowsAppRuntime.2` 依赖版本是否满足内部清单声明。

## macOS

2026-12-17 只做了可行性调研，没有接入，也没有承诺接入时间。[docs/macos-feasibility.md](docs/macos-feasibility.md) 记录了来源和未实测项。

当天能确认的是：`muse.ai` 和 Meta 帮助中心都描述 Mac 上的官方 Muse 应用。不能确认的是安装包本身：公开页面没有 `.dmg` 或 `.pkg` 直链，iTunes Search API 也没有返回独立的 Mac App Store 软件记录。因此这里不写安装步骤。

以后只有拿到无需登录、可重复获取的官方原包，才按 Windows 的标准原样保存并校验。Apple 签名和公证要在 macOS 上检查；Linux CI 不能把结构检查说成公证通过。版本号不与当时的 Windows 包 `6.27.0.0` 强行对齐。

## Linux 接入计划

截至 2026-12-16，Muse 尚无官方 Linux 桌面客户端，因此本项目不提供、也不推荐任何非官方的 Linux 重打包版本。

一旦 Meta 发布官方 Linux 桌面客户端，本项目会按同样的原样镜像原则接入：

- 仅从官方渠道获取原始安装包，保留原始格式和文件名（无论实际是 `.deb`、`.rpm`、AppImage 还是其他格式）；
- 计算 SHA-256；如果官方提供 GPG 签名、仓库元数据或官方校验和，则一并验证；
- 增加 `SHA256SUMS-linux.txt`、`release-manifest.json` 的 `linux` 字段及下载页 Linux 区块；
- 在 CI 中增加 Linux 平台解析和校验测试。

## 工作原理

1. **解析官方直链**：`scripts/store-link`（C# / .NET 10）通过 Microsoft DisplayCatalog 获取 `WuCategoryId`，再调用 FE3 `SyncUpdates` 与 `GetExtendedUpdateInfo2`，取得 Microsoft CDN 上未经修改的 `.msixbundle` 与依赖包下载地址。
2. **版本探测**：`scripts/probe_release.py` 解析最新主包版本并生成 `muse-app-<version>` 标签；如果该 Release 已存在则跳过，也支持 `--force`。
3. **下载与验证**：`scripts/mirror_windows.py` 下载主包和依赖包，计算 SHA-256，在 Windows 上调用 `Get-AuthenticodeSignature` 验证 Authenticode；在 Linux 上若存在 `osslsigncode`，则做 PKCS#7 结构与 Microsoft Marketplace 签发者检查（不是完整信任链）。随后解析 `AppxBundleManifest.xml` 和内部 `AppxManifest.xml`，校验版本、发布者、架构与依赖，生成 `release-manifest.json`、校验和、`release-notes.md` 和 `Install-Muse.ps1`。
4. **自动发布**：`.github/workflows/mirror.yml` 每 6 小时定时探测，也支持手动触发；发现新版本后发布 GitHub Release 并上传资产。
5. **下载页**：`web/` 静态页面读取最新 GitHub Release，展示直链、校验文件与发布信息。

> 版本号以 FE3 解析到的最新商店包为准。DisplayCatalog 可能短暂滞后（2026-12-17 目录仍是 `6.27.0.0`，FE3 已是 `6.31.0.0`）；manifest 会记录两者状态。

## 版本与发布规则

- 当前 Windows Release 使用 `muse-app-<version>` 作为 tag。2026-12-17 的 latest 是 `muse-app-6.31.0.0`，`muse-app-6.27.0.0` 与 `muse-app-6.25.0.0` 仍保留。
- Release 标题、body、`release-manifest.json` 和 `SHA256SUMS-windows.txt` 与该次包版本一致。安装脚本按这份校验清单决定装哪个包，脚本头注释不写包版本。
- 如果某次探测发现 Release 已经存在，默认跳过，避免重复上传；需要重发时可使用 `force_release`。
- 未来多平台版本号可能不同步：优先按平台记录真实版本，必要时采用平台前缀 tag，或在同一 Release 中标注各平台的实际版本与状态。

## 路线图

- [x] Windows 官方 `.msixbundle` 与依赖包自动探测、下载、校验、发布
- [x] SHA-256、Authenticode、包清单、发布者、架构与依赖校验
- [x] PowerShell 一键校验与安装脚本
- [x] 静态下载页与 GitHub Pages 工作流
- [ ] macOS：官方原包地址核实后再考虑镜像，不预支 `.dmg` 支持
- [ ] 多平台统一 Release 与下载页平台切换
- [ ] 可选 Windows `.exe` 引导安装器：只负责下载/校验官方包并调用系统安装接口
- [ ] 可选加速镜像与对象存储（如 Cloudflare R2 或国内 CDN）以及下载统计
- [ ] 可选桌面管理器：检查更新、一键安装、校验与卸载
- [ ] Linux 官方桌面客户端支持（等待 Meta 正式发布）

## 部署到你的 GitHub 仓库

1. 创建一个新仓库（建议名 `muse-app-mirror`），将本项目推送到 `main` 分支；不要提交 `dist/`（已加入 `.gitignore`）。
2. 确认工作流权限：**Settings → Actions → General → Workflow permissions** 选择 **Read and write permissions**，否则 `gh release create` 会失败。
3. 打开 **Actions → Mirror Muse Windows Installer → Run workflow**。首次运行可勾选 `force_release`；之后定时任务会自动探测新版本。
4. 工作流会创建 `muse-app-<version>` 标签与 Release，并上传约 320 MB 的安装包与校验文件。
5. （可选）启用 GitHub Pages 下载页：
   - 在仓库 **Settings → Pages → Build and deployment** 中把 **Source** 设为 **GitHub Actions**；
   - 推送 `web/` 改动或手动运行 **Deploy Download Page** 工作流，`.github/workflows/pages.yml` 会发布 `web/` 目录；
   - 通过 `https://<owner>.github.io/muse-app-mirror/` 访问时，页面会自动推断仓库；
   - 使用自定义域名或本地预览时，在 `web/config.js` 中填写 `repo: "owner/muse-app-mirror"`。

## 参与贡献

报告问题和提交改动的方式见 [CONTRIBUTING.md](CONTRIBUTING.md)。

## 本地开发

环境要求：

- .NET 10 SDK
- Python 3.12+（仅使用标准库）
- Windows PowerShell 5.1 或 PowerShell 7（验证签名所需）

```powershell
# 1. 编译解析器
dotnet build scripts/store-link/StoreLink.csproj -c Release

# 2. 解析 Muse 主包与依赖包（输出 JSON，包含临时 CDN 直链）
dotnet .\scripts\store-link\bin\Release\net10.0\StoreLink.dll `
  9PPFK9B2FP5M neutral Facebook.Muse --json --include-dependencies

# 3. 探测最新版本
python scripts/probe_release.py --output probe.json

# 4. 下载、校验并生成发布文件
python scripts/mirror_windows.py --out-dir dist/windows

# 5. 运行单元测试
python -m unittest discover -s tests -v
```

说明：

- `StoreLink` 默认参数就是 Muse（`9PPFK9B2FP5M` / `Facebook.Muse`），可简写为 `StoreLink.dll --json --include-dependencies`。
- 解析出的 CDN URL 是**短期签名地址**，需要立即下载；脚本在下载失败时会重新解析重试。
- Windows 上用 `Get-AuthenticodeSignature` 做完整 Authenticode 信任链校验。Linux CI 没有这条信任链：安装 `osslsigncode` 和 `openssl` 后，脚本会抽出 APPX 的 PKCS#7，确认签名结构，并核对签发者名称是 `Microsoft Marketplace CA`。这一步**不能**代替 Windows 的证书链、吊销和时间戳校验；发布工作流仍固定在 `windows-latest`。

## 项目结构

```text
.
├── .github/workflows/
│   ├── ci.yml                  # 构建、Python 语法检查、单元测试
│   ├── mirror.yml              # 定时探测 + 下载校验 + 发布 Release
│   └── pages.yml               # 发布 web/ 到 GitHub Pages
├── scripts/
│   ├── store-link/             # DisplayCatalog → FE3 → Microsoft CDN 解析器（C#）
│   ├── probe_release.py        # 版本探测与是否需要发布
│   ├── mirror_windows.py       # 下载、签名/清单校验、生成 manifest
│   └── install-windows.ps1     # 下载、校验并安装 Release 中的安装包
├── docs/
│   ├── architecture.md
│   ├── operations.md          # 发布、失败处理和旧版本保留
│   └── macos-feasibility.md   # 2026-12-17 macOS 调研，不是已支持
├── schemas/
│   └── release-manifest.schema.json
├── web/                        # 静态下载页（index.html / styles.css / app.js / config.js）
├── tests/
│   └── test_scripts.py
├── CONTRIBUTING.md
├── DISCLAIMER.md
├── THIRD_PARTY_NOTICES.md
├── LICENSE
└── README.md
```

## 常见问题

### 为什么下载下来是 `.msixbundle`，不是 `.exe`？

因为 Meta 官方目前给 Windows 提供的就是 `.msixbundle`，没有官方 `.exe` 或 `.msi`。本项目不做破坏签名的重打包，只镜像官方原包。后续可增加 `.exe` 引导器，让使用体验更接近用户习惯。

### 为什么不直接提供 `.msi`？

MSI 重打包会修改或重新封装官方安装包，导致原始签名失效，并可能改变更新、服务和权限行为。除非上游官方提供 MSI，否则本项目不会制作第三方 MSI。

### 安装后还是登录不了，或者功能不可用？

镜像只解决“下载和安装官方安装包”的问题。Muse 账号登录、功能开放和云端服务仍取决于 Meta 的账号政策、地区支持和服务条款，本项目不提供绕过方法。

### 虚拟机里窗口打开了，客户区却是白的？

这台测试虚拟机在 virtio 显卡、只有 Microsoft Basic Display Adapter 时，Muse 进程和窗口都在，标题栏正常，但客户区一直是白的。换成 QXL 后，同一套已安装的包立刻显示出「欢迎使用 Muse」和登录按钮。安装与包内容没有变化，所以这是虚拟显卡下 WebView2 的渲染问题，不代表安装失败，真实机器通常不会这样。

### Windows 提示“已被系统管理员阻止”怎么办？

这通常是企业或学校的侧载（sideloading）策略、App Installer 限制或受管设备策略导致的。可以尝试在管理员终端中运行 `Add-AppxPackage` 查看具体错误；受管设备需要联系管理员放行。本项目不会也不能绕过这些限制。

### 如何确认安装包没有被篡改？

优先从本仓库 Releases 下载完整的一组文件，核对 `SHA256SUMS-windows.txt` 或 `release-manifest.json` 中的 SHA-256，再检查 Authenticode 签名是否为 `Valid`。不要使用来源不明的网盘转存或二次打包文件。

### 会自动更新吗？

不会。本项目只发现和归档官方新版本，不修改 Muse 的更新逻辑，也不在你的电脑上留下计划任务。要装到当前最新版，重跑[一条命令在线安装](#方式二一条命令在线安装)里的那一行；它会下载最新 Release 并覆盖安装。

### 签名证书只有几天，过期后还能安装吗？

`signerNotAfter` 不是安装截止日期。商店叶子证书大约三天有效，所以 `release-manifest.json` 里的这个日期会早于你下载的日子。这三个已发布的包都有 RFC 3161 时间戳副署（`AppxSignature.p7x` 未认证属性 `1.3.6.1.4.1.311.3.3.1`）。2026-12-17 在 Windows 11 虚拟机上，叶子证书已于 2026-12-11 过期的两个 Windows App Runtime 依赖，`Get-AuthenticodeSignature` 仍是 `Status=Valid`，并且有 `TimeStamperCertificate`。主包叶子证书要到 2026-12-19T17:18:58Z 才过期，过期之后没有再跑 `Add-AppxPackage`。字段见 [docs/operations.md](docs/operations.md)。

## 安全、合规与非目标

- **不做**：修改、破解、注入、捆绑或重打包官方安装包。
- **不做**：绕过账号、地区、授权、支付或企业/学校设备策略。
- **不做**：发布来源不明的第三方构建或伪装成官方的安装器。
- **不做**：保证 Muse 服务在任意地区或账号下可用。
- **会做**：原样镜像官方安装包，公开校验值、签名信息、元数据和生成流程。
- **会做**：在官方发布新平台客户端后，按同样标准扩展到 macOS 和 Linux。

详细免责声明见 [DISCLAIMER.md](DISCLAIMER.md)。

## License

- 本仓库源码与文档：MIT，见 [LICENSE](LICENSE)。
- 第三方代码归属与许可声明见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。
- 上游安装包（Muse、Windows App Runtime 等）：版权与许可归其各自权利人所有，不适用本仓库的 MIT License。

## English

The English README is [README.en.md](README.en.md).
