# muse-app-mirror

Muse Windows 下载与安装：非官方镜像。微软商店打不开，或不用微软商店装 Muse 时，一条 PowerShell 命令安装官方 `.msixbundle`，字节不改。这不是微软商店入口。最新版在 [GitHub Release](https://github.com/Happiness-J/muse-app-mirror/releases/latest)。手机、Mac 和 Linux 装不了这一份。

一条命令（Windows PowerShell，安装最新版）：

&amp; ([scriptblock]::Create((irm https://github.com/<wbr>Happiness-J/<wbr>muse-app-mirror/<wbr>releases/<wbr>latest/<wbr>download/<wbr>Install-Muse.ps1))) -Online

逐步说明见 [下载与安装](#下载与安装)。

> [!IMPORTANT]
> **非官方项目**：与 Meta Platforms, Inc.、Microsoft Corporation 无任何隶属、合作或背书关系。  
> 本项目只原样镜像官方渠道提供的安装包，**不修改、不捆绑、不破解、不绕过**账号、地区、授权或企业策略。如果 Microsoft Store 可直接使用，请优先选择 [Microsoft Store](https://apps.microsoft.com/detail/9PPFK9B2FP5M)。

[English](README.en.md)

<a href="https://happiness-j.github.io/muse-app-mirror/"><picture>
  <source media="(max-width: 640px)" srcset="./assets/mirror-banner-narrow.svg">
  <img src="./assets/mirror-banner.svg" alt="Muse App Mirror: unofficial mirror. Open the download page. The official Microsoft Store package is probed on a nominal hourly schedule. A scheduled run can arrive late. Not affiliated with Meta or Microsoft." width="720">
</picture></a>

[![release](https://img.shields.io/github/v/release/Happiness-J/muse-app-mirror?display_name=tag&label=release)](https://github.com/Happiness-J/muse-app-mirror/releases/latest)
[![download](https://img.shields.io/badge/download-GitHub%20Pages-5b6cff)](https://happiness-j.github.io/muse-app-mirror/)
[![Platform](https://img.shields.io/badge/platform-Windows%20only-2ea44f)](#平台支持状态)
[![License](https://img.shields.io/badge/license-MIT%20for%20this%20repository-blue)](LICENSE)

**下载：** [打开下载页](https://happiness-j.github.io/muse-app-mirror/) · [最新 Release](https://github.com/Happiness-J/muse-app-mirror/releases/latest)

[![CI](https://img.shields.io/github/actions/workflow/status/Happiness-J/muse-app-mirror/ci.yml?label=CI)](https://github.com/Happiness-J/muse-app-mirror/actions/workflows/ci.yml)
[![mirror](https://img.shields.io/github/actions/workflow/status/Happiness-J/muse-app-mirror/mirror.yml?label=mirror)](https://github.com/Happiness-J/muse-app-mirror/actions/workflows/mirror.yml)
mirror 徽章是绿，只说明这个 workflow 最近一次运行成功。那一次可以是合并进 `main` 的 `push`，不是定时档。定时档整档丢掉时，徽章仍可以是绿。最近一次成功探测的时间在 [下载页](https://happiness-j.github.io/muse-app-mirror/) 的版本行上。手机、Mac 和 Linux 装不了这一份。

> 把 Meta 的 **Muse 桌面端官方安装包**原样、可校验、可追溯地镜像到 GitHub Release。  
> 现在只有 Windows。macOS 和 Linux 都还没接入，也不承诺哪一天接入。

现在这个仓库里的安装包只给 Windows。Mac 和 Linux 装不了这一份，也不要下载 `.msixbundle` 再硬装。官方在其他平台怎么提供，以 Meta 官方为准；这里不写那些入口的链接。

面向不习惯使用 Microsoft Store、商店地区受限，或需要直链下载、离线安装、固定版本归档与哈希校验的用户，提供官方安装包、运行时依赖、校验文件、发布清单和安装脚本。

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
- **macOS**：2026-12-18 复核后仍是这样：公开页面能确认有 Mac 上的官方 Muse 应用，但没有找到官网 `.dmg` / `.pkg` 直链，也没有独立的 Mac App Store 记录。2026-12-22 再复核，iOS 记录已从 `20.1` 变为 `21.0`，设备列表仍不含 Mac。详情见 [docs/macos-feasibility.md](docs/macos-feasibility.md)。在找到可校验的官方原包之前，不把它写成已支持；
- **Linux**：截至 2026-12-18，Meta 尚未发布官方 Linux 桌面客户端。当天 Snapcraft 与 Ubuntu 软件包索引都没有对应包。`muse.ai` 提到的 Linux 电脑是官方托管的虚拟机，不是可下载客户端。本项目不会制作或分发非官方重打包版本；一旦官方发布，将按同样的原样镜像与校验标准接入。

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
| 最低系统 | 这一版主包清单里的最低 Windows。近年是 Windows 10 内部版本 19041 / Windows 11。清单写得更高时，以那一行为准 |
| 运行时依赖 | `Microsoft.WindowsAppRuntime.2`（当前清单最低版本 `2.5.1.0`） |
| 主包体积 | 随版本变化。近年大约 220 MB。下载页上这一版主包旁边的数字才是这一版的大小 |

每个 Windows Release 包含：

- `Facebook.Muse_<version>_neutral_~_8xx8rvfyw5nnt.msixbundle` — 官方 Muse 主安装包
- `Microsoft.WindowsAppRuntime.2_<version>_{x64,arm64}__8wekyb3d8bbwe.appx` — 必需的框架依赖包
- `SHA256SUMS-windows.txt` — 所有安装包的 SHA-256
- `release-manifest.json` — 机器可读元数据（版本、签名、依赖、内部包信息）
- `Install-Muse.ps1` — 可选的校验与安装脚本
- `release-notes.md` — 发布说明

后续 macOS / Linux 接入后，Release 会增加对应平台的原始安装包和校验文件；`release-manifest.json` 计划在现有顶层 `windows` 字段旁增加 `macos`、`linux` 字段，必要时通过 `schemaVersion` 升级保持兼容。

## 下载与安装

只支持 64 位的 Windows 10 和 Windows 11，普通电脑是 x64，ARM 电脑是 arm64。32 位 Windows 装不了。最低内部版本看这一版主包清单里的「最低 Windows」，近年是 19041；那一行更高时，以那一行为准。现在这条命令下载的是已发布的 Install-Muse.ps1（ScriptVersion 2026-12-20）。低于那一行时脚本会停，退出码是 16，文件已经在文件夹里，但不会安装。清单缺失、读不了，或没有可用的最低 Windows 时，退出码是 17，这一次没有拿来比较。需要能上网。安装只登记在**当前登录的这个 Windows 账户**里，不是给这台电脑上的每个账户一起装。换一个 Windows 账户要用，就用那个账户自己的窗口再跑一次同一条命令。普通窗口就够，不必用管理员。右键「以管理员身份运行」也只登记开着这个窗口的那个账户，不是给所有账户安装。Windows 的 S 模式会不会拦住商店以外的安装，本页没有验证过。

推荐用下面的「一条命令」。不想复制命令的话，用后面的「手动下载」。两种都会装同一份官方安装包。

> **非官方项目**：与 Meta Platforms, Inc.、Microsoft Corporation 无任何隶属、合作或背书关系。  
> 本项目只原样镜像官方渠道提供的安装包，**不修改、不捆绑、不破解、不绕过**账号、地区、授权或企业策略。如果 Microsoft Store 可直接使用，请优先选择 [Microsoft Store](https://apps.microsoft.com/detail/9PPFK9B2FP5M)。

全部文件也在仓库的 **Releases** 页。下载页：<https://happiness-j.github.io/muse-app-mirror/>。

### 推荐：一条命令

在你自己的 Windows 上做，不要用远程桌面里的 SYSTEM 任务。

1. 点开始菜单，输入 `PowerShell`，打开 **Windows PowerShell**（蓝色图标）。不要选「命令提示符」。普通窗口即可，不必「以管理员身份运行」。
2. 点一下这个窗口。粘贴前先确认光标停在一行 `PS C:\...>` 的后面，而不是停在一段说明文字里。把下面这一整行原样粘贴进去（右键或 `Ctrl+V`），按回车。要整行一次贴完，不要拆开，也不要多打空格：

```powershell
& ([scriptblock]::Create((irm https://github.com/Happiness-J/muse-app-mirror/releases/latest/download/Install-Muse.ps1))) -Online
```

3. 如果窗口弹出红字，出现 `[R] Run once` 和 `[V] Never run`，按 `R` 再按回车。这是 Windows 自己的确认。不要去改执行策略，也不要关掉安全软件。
4. 然后窗口会自己往下走，你不用再点别的。它会依次做这些事：

   - 写出 `Downloading release files from Happiness-J/muse-app-mirror (latest)...`，去取最新一版的文件清单。
   - 下一行是 This step saves the checksum list, then each package. A finished file that already matches is kept.，意思是先存校验清单，再存每个安装包，已经对得上的文件会留下。
   - 写出 `download` 和文件名，下一行是 `Still working on <文件名>. A slow connection can sit here for several minutes. This is not stuck, and nothing is installed yet.`，意思是正在下这一份，慢网会停在这一行好几分钟，没有卡住，也还没安装。底下会有一条进度，百分比往前走就是还在下。把文件存到你的用户文件夹里的 `MuseAppMirror`（地址栏输入 `%USERPROFILE%\MuseAppMirror` 能打开）。近年主包大约 220 MB，加上一个运行库大约 50 MB，要等一会儿。下载页上这一版主包旁边的数字才是这一版的大小。另一套架构的运行库还没在文件夹里时，会先写 `skip  <文件名> (this PC is x64 或 arm64, so that runtime is not downloaded)`，这不是失败，那一份不下载。已经下过、内容对得上的安装包、`SHA256SUMS-windows.txt` 和 `release-manifest.json` 会写 `keep  <文件名> (already matches this release)`，不再替换。文件夹里已有、但对不上的文件会写 `replace  <文件名> (the copy here does not match this release, so it will be downloaded again)`，然后重新下载。下完这一步，最后一行是绿色的 `Downloaded packages for release latest. Next: checksums.`
   - 写出 `Verifying package checksums...`。下下来的每个文件一行 `OK`。另一套架构的运行库会写 `skip`，这不是失败。对不上就停，**不会安装**。
   - 写出黄色提醒：`This is an unofficial mirror. Muse accounts, features and service availability are controlled by Meta.` 这是非官方镜像，账号、功能和能不能用由 Meta 管。
   - 如果这台电脑还没有登记状态为 Ok 的同架构 Windows 运行库，或已装的比这一版低，写出 `Installing dependency ...`，下一行是 `Windows may ask you to confirm. This is the runtime Muse needs, not Muse itself.`，这是在装运行库，不是 Muse 本身，窗口弹出确认时要点允许。只有同架构、状态为 Ok、并且是同一版或更新的，才写 `<运行库名> <版本> (x64 或 arm64，跟这台电脑一致) is already installed. Skipping that runtime.`，跳过。另一套架构即使更新，也不算这台电脑已经有了。状态不是 Ok 的，会重新安装。
   - 写出 `Installing Facebook.Muse_...`，装上 Muse。装完再读一次这个账户登记的版本，写出绿色的 `Muse <版本号> is installed for this account (Status Ok). Launch it from the Start menu.`，下一行是 `Success: this account can now open Muse. Press the Windows key, type Muse, and press Enter.`

5. 打开开始菜单，搜索 `Muse`，能打开就说明装好了。第一次打开会停在欢迎页，要点登录，用你自己的 Meta 账号（Facebook 或 Instagram 所用的那个账号）。登录、功能能不能用，由 Meta 决定，这个镜像管不了。

这一行会装**最新**一版。文件落在 `MuseAppMirror` 文件夹，不落在你当前打开的目录。

想先看它准备做什么、先不装，把上面那一行改成下面三行，逐行回车。第一行只保存脚本，第二行只核对文件，第三行只打印会安装什么，最后一行是 `Nothing was installed. Run the same command again without -WhatIf.` 这行不是装好了。第二行核对通过时，绿色一行仍是核对通过，下一行是 `Success: the files in this folder match this release. Nothing was installed. To install, run the same command again without -VerifyOnly.` 这表示文件对得上，不是已经装好：

```powershell
irm https://github.com/Happiness-J/muse-app-mirror/releases/latest/download/Install-Muse.ps1 -OutFile .\Install-Muse.ps1
powershell -ExecutionPolicy Bypass -File .\Install-Muse.ps1 -Online -VerifyOnly
powershell -ExecutionPolicy Bypass -File .\Install-Muse.ps1 -Online -WhatIf
```

确认没问题后，再跑下面这一行才会真正安装：

```powershell
powershell -ExecutionPolicy Bypass -File .\Install-Muse.ps1 -Online
```

### 手动下载（不跑那一行命令）

适合不想粘贴命令、或者准备拷到另一台暂时不能上网的电脑上装。

1. 打开最新一版的 Release 页：<https://github.com/Happiness-J/muse-app-mirror/releases/latest>。
2. 拉到页面下方的 **Assets**，把这些文件下到**同一个新文件夹**（名字随意，例如 `Muse`）：
   - 名字以 `Facebook.Muse_` 开头、以 `.msixbundle` 结尾的那个。近年大约 220 MB，下载页上这一版旁边的数字才是这一版的大小。这是 Muse 本体，里面同时有普通 64 位和 ARM 两种。
   - 两个名字以 `Microsoft.WindowsAppRuntime.2_` 开头、以 `.appx` 结尾的文件。一个名字里有 `_x64_`，一个有 `_arm64_`。两个都下。普通电脑用 x64 那个；只有 ARM 电脑（例如部分 Surface）才用 arm64 那个。不确定就两个都留下，安装脚本会自己挑。
   - `SHA256SUMS-windows.txt`。这是核对文件有没有下完整的清单。
   - `release-manifest.json`。已发布的 Install-Muse.ps1（ScriptVersion 2026-12-20）离线安装会读 release-manifest.json。文件夹里没有它就会停，红字点出这个文件名，不会安装。
   - `Install-Muse.ps1`。下面第 4 步用得到。浏览器如果把它存成 `Install-Muse (1).ps1`，先改回 `Install-Muse.ps1`。
   - `release-notes.md` 不用下。
3. 上面这些文件必须在同一个文件夹。不要只下主包。
4. 在那个文件夹的地址栏输入 `powershell` 然后回车，会打开一个已经停在这个文件夹里的窗口。粘贴下面这一行并回车：

```powershell
powershell -ExecutionPolicy Bypass -File .\Install-Muse.ps1
```

   这里**不要**加 `-Online`。脚本只检查这个文件夹里的文件：先按 `SHA256SUMS-windows.txt` 逐个核对，有一个对不上就停、不安装；然后只装和这台电脑匹配的那个运行库（同架构、状态为 Ok、并且是相同或更新的版本才跳过；另一套架构不算，状态不是 Ok 的会重新安装）；最后装 Muse。成功时绿色的一行是 `Muse <版本号> is installed for this account (Status Ok). Launch it from the Start menu.`，下一行是 `Success: this account can now open Muse. Press the Windows key, type Muse, and press Enter.`
5. 开始菜单里能搜到 `Muse` 并打开，即安装完成。第一次打开会停在欢迎页，要点登录，用你自己的 Meta 账号（Facebook 或 Instagram 所用的那个账号）。登录失败、地区限制、窗口一片白，或开始菜单找不到，都是官方应用或这台 Windows 的行为，这个镜像改不了，也不能绕过。

不想用脚本、要自己点安装时，顺序不能反：

1. 先双击和这台电脑匹配的那个 `.appx`（普通电脑是名字里带 `_x64_` 的）。如果 Windows 问你是否安装，点安装。已经装过相同或更新的运行库时，这一步可能提示已安装，关掉即可。
2. 再双击 `Facebook.Muse_` 开头的那个 `.msixbundle`。Windows 会打开「应用安装程序」窗口，点安装。
3. 装好后从开始菜单打开 Muse。

只双击主包、不先装运行库，Windows 会说缺组件并拒绝安装。

双击 `Install-Muse.ps1` 不会开始安装：窗口一闪就关，或者用记事本打开。用上面第 4 步那一行。文件名如果是 `Install-Muse (1).ps1`，先改回 `Install-Muse.ps1`，再跑那一行。

### 怎么确认装好了

- 一条命令或脚本跑完后，绿色的一行是 `Muse <版本号> is installed for this account (Status Ok). Launch it from the Start menu.`，下一行是 `Success: this account can now open Muse. Press the Windows key, type Muse, and press Enter.` 版本号就是刚才登记的那一版。
- 这台电脑上已经是同一版、并且 Status 为 Ok 时，绿色的一行是 `Muse <版本号> is already installed (Status Ok). Nothing changed.` 下一行同样是 `Success: this account can now open Muse. Press the Windows key, type Muse, and press Enter.` 这也是成功，不用再装。Status 不是 Ok 的会重新安装。
- 只跑了 `-VerifyOnly` 时，绿色一行是核对通过，下一行是 `Success: the files in this folder match this release. Nothing was installed. To install, run the same command again without -VerifyOnly.` 这只说明文件对得上，Muse 还没装。要装就去掉 `-VerifyOnly` 再跑。
- 开始菜单能搜到 **Muse**，点开能出现窗口。
- 想再看一眼版本，在 PowerShell 里运行：

```powershell
Get-AppxPackage Facebook.Muse | Select-Object Name, Version, Status
```

  `Status` 为 `Ok` 就是登记成功。

### 换新版本、卸掉

镜像不会在后台替你更新。下载页读出数字版本（例如 `6.33.100.0`）后，那一行才是最新版。正在读取，或写着没读到，都还不是版本号。下载按钮或 Release 的 Assets 里，文件名以 `Facebook.Muse_` 加同一串数字开头，才是这一版的包。这个数字比开始菜单里的新，才是有新版。Release 出了新版本后，把「一条命令」再跑一遍即可，不要加 `-ReleaseTag`。已经下过且内容一致的文件会留下，然后覆盖安装，开始菜单里的版本号会变成新的。

旧 Release 仍留在仓库里。那些旧标签的 Assets 展开后，主包也在最上面。有的旧说明写着只下四个文件。按那个说明下，校验清单点名的文件不在这个文件夹里，脚本会停，不会安装。已发布的 Install-Muse.ps1（ScriptVersion 2026-12-20）离线安装会读 release-manifest.json。旧标签也要下这一份，不能只下 SHA256SUMS-windows.txt。release-notes.md 不用下。要装旧版，先卸掉当前账户里的 Muse，再在同一行末尾加上 `-ReleaseTag` 和那个旧标签，例如 `-ReleaseTag muse-app-6.31.0.0`。电脑上已有更新的版本时，脚本会停，退出码是 51，并说不会用旧版本替换。现在这条命令下载的是已发布的 Install-Muse.ps1（ScriptVersion 2026-12-20）。红字停住时，这一份的进程退出码是 51。红字没有 `-ReleaseTag` 时，已安装的版本不会被改掉。红字里有 `-ReleaseTag` 和那个旧标签时，先只卸当前账户里的 Muse，再把带同一个 `-ReleaseTag` 的那一行再跑一次。

卸掉当前账户里的 Muse（不要去卸 Windows App Runtime，那是别的软件也在用的运行库）：

```powershell
Get-AppxPackage Facebook.Muse | Remove-AppxPackage
```

卸掉的是这个账户里的应用，别的 Windows 账户不受影响。同一个文件夹同时只跑一个窗口。第二个窗口会停，并写 Another install is already using this folder.，这一扇没有下载，也没有安装。等第一扇结束，再把同一行命令跑一次。用户文件夹里的 `MuseAppMirror` 安装包还在。在线安装会留下主包和这一台电脑的运行库，近年主包大约 220 MB，运行库大约 50 MB，两份合计大约 270 MB。下载页上这一版主包旁边的数字才是这一版的大小。装好后可以删掉整个 `MuseAppMirror` 文件夹，开始菜单里的 Muse 还在。删掉后，下次在线安装会重新下载。下载中断时，半截文件在 Windows 临时文件夹，不在 `MuseAppMirror` 里；脚本失败后会删掉它，不会接着续传。

- **看退出码。** 窗口最后是 `Success:` 时，进程退出码是 0。这包括装好、已经是同一版且 Status 为 Ok，以及 `-VerifyOnly` 核对通过。`-WhatIf` 只预览、没有安装，最后一行是 `Nothing was installed. Run the same command again without -WhatIf.`，退出码也是 0。红字停住时退出码不是 0，不同原因用不同数字，看红字仍以这一节为准。现在这条命令下载的是已发布的 Install-Muse.ps1（ScriptVersion 2026-12-20）。红字停住时，这一份的进程退出码是下面这些数字，不是 1。参数写错时退出码仍是 1。这些数字是：10 是 32 位 Windows；11 是指定了另一套架构；12 是下载地址不是 https，或仓库名不像 owner/name；13 是 `-ReleaseTag` 不是发布名称；14 是同一个文件夹已有另一个窗口；15 是找不到 `SHA256SUMS-windows.txt`；16 是这台电脑的内部版本低于这一版清单里的最低 Windows，文件已在，但不会安装；17 是清单缺失、读不了，或没有可用的最低 Windows，所以没有拿来比较；18 不是这一份的退出码，认不出架构时已发布脚本会当成 x64 继续，仓库脚本才会停；20 是查标签时连不上 GitHub；21 是没有这个标签；22 是代理拒绝（HTTP 407）；23 是 GitHub 拒绝或限速（HTTP 403 或 429）；24 是查标签得到其他 HTTP 状态；30 是安装包下载中断；31 是下到的字节数和清单不一致，或清单没写这一份的大小；32 是下载没有落成文件；33 是文件夹拒绝写入；34 是磁盘已满；35 是保存或建文件夹的其他失败；36 是剩余空间不足 700 MB；37 是读不到 `release-manifest.json`；40 是校验行格式不对；41 是校验文件名带了路径；42 是清单点名的文件缺失、那个文件是 0 字节，或这个名字在文件夹里是一个文件夹而不是文件；43 是 SHA-256 对不上，或校验清单和 release-manifest.json 给同一份文件写下不同的哈希；44 是校验清单没有点名 Muse 主包；45 是清单缺失、读不了，或没有可用的包名，所以分不出哪个是 Muse 主包；50 是运行库没装上；51 是电脑上的 Muse 更新，不会用旧版替换；52 是主包没装上；53 是没有登记到这个账户；54 是登记上的不是这一份。参数写错（例如 `-Architecture` 不在 auto、x64、arm64 里）由 PowerShell 拦下，退出码是 1，还没进入上面这些数字。认不出这台电脑是 x64 还是 arm64 时，这一份没有退出码 18。空的 `PROCESSOR_ARCHITECTURE` 会走到退出码 15，红字是 `SHA256SUMS-windows.txt was not found`。仓库脚本才会停在 `processor architecture was not recognized`，退出码才是 18。

### 常见报错

- **红字说找不到 `SHA256SUMS-windows.txt`，或 `Missing file listed`。** 手动安装时，清单里点名的文件没有全部放在脚本同一个文件夹。回到 Release 页把主包、两个 `.appx`、`SHA256SUMS-windows.txt` 和 `release-manifest.json` 下全，再跑一次，不要加 `-Online`。
- **红字 `Invalid checksum line`。** 校验清单里有一行不是「64 位哈希、两个空格、一个文件名」，这份清单不能用。在线安装会停在下载安装包之前，离线核对也会停，都不会安装。把同一条命令再跑一次。还是这一行，就从 Release 页重新下载 `SHA256SUMS-windows.txt`，放进同一个文件夹，运行 `Install-Muse.ps1` 时不要加 `-Online`。
- **红字 `Checksum entry is not a plain file name`。** 校验清单里的文件名带了路径，不是这个文件夹里的一个文件名，这份清单不能用。在线安装会停在下载安装包之前，离线核对也会停，都不会下载、也不会安装。从 Release 页重新下载 `SHA256SUMS-windows.txt`，放进同一个文件夹，运行 `Install-Muse.ps1` 时不要加 `-Online`。
- **红字说校验清单没有点名主包。** 已发布的 Install-Muse.ps1（ScriptVersion 2026-12-20）红字是 `SHA256SUMS-windows.txt does not name a Facebook.Muse msixbundle`。主包名字以 `Facebook.Muse_` 开头，以 `.msixbundle` 结尾。这份清单不能用来安装。核对会停，不会安装。从 Release 页把 `SHA256SUMS-windows.txt`、`release-manifest.json` 和那个主包下到同一个文件夹，运行 `Install-Muse.ps1` 时不要加 `-Online`。
- **红字 `SHA-256 mismatch`，或 `Missing file listed` 点出的名字和 Release 页不一样。** 红字会点出文件名。先看这个文件夹里有没有这个原名，以及有没有多出一段、例如浏览器的 `(1)`、或安全软件加上的隔离标记。那不是这份文件。不要去关安全软件，也不要改执行策略。停在这里。从 Release 页把红字点名的那一份按原名重新下载到同一个文件夹，再跑同一条命令。对不上时脚本不会安装。
- **红字 `Could not download`，并写 `No package was installed`。** 安装包下载中断。脚本已经重试过 6 次，每次都从头下，不会接着半截文件续传。检查网络后再跑同一行命令，已经对得上的文件会写 `keep`，不会重下。同一段红字会点出 `curl.exe` 的退出码：`exit 22` 且上面有 `407`，是这台电脑的代理拒绝了这次下载；`exit 22` 且上面有 `403` 或 `429`，是 GitHub 拒绝或限速；`exit 60` 是 TLS 证书检查没通过。停在这里。不要关掉证书检查，也不要绕过这台网络的策略。`exit 23` 是磁盘写不下这一份。已发布的 Install-Muse.ps1（ScriptVersion 2026-12-20）会把 curl.exe 的 exit 23 写成磁盘已满。腾出 Muse 主包（近年大约 220 MB）和运行库的空间，再跑同一条命令。
- **红字 `Downloaded`，并点出文件名，说字节数和 `the release lists` 不一样。** 这一份下短了或下多了，没有安装。同一条命令再跑一次。已经对得上的文件会留下。
- **红字说 `Downloaded` 的文件 `is 0 bytes`，或 `does not list a size`。**已发布的 Install-Muse.ps1（ScriptVersion 2026-12-20）会因为 0 字节或清单没写大小而停在这句。 这一份是空的，或这一版清单没写它有多大，所以不安装。同一条命令再跑一次。还是这样，就到 Release 页面下完整文件，不要加 `-Online`。0 字节的文件不要安装。
- **红字 `Download for`，并点出文件名，说 `did not produce a file`。** 已发布的 Install-Muse.ps1（ScriptVersion 2026-12-20）在 `did not produce a file` 后面写上没有安装、再跑同一条、已经对得上的文件会留下。这一份没有落成文件。没有安装。把同一条命令再跑一次。已经对得上的文件会留下。
- **红字出现 `[R] Run once` 和 `[V] Never run`。** 这是 Windows 在问要不要运行这一次网上的脚本。按 `R` 再回车，只放行这一次。不要去改执行策略，也不要关掉安全软件。按 `V` 会记住，下次不再问。本页不能替你关掉这道确认。
- **浏览器把 `.msixbundle` 或 `.ps1` 标成已阻止，或 Windows 弹出 `Windows protected your PC`。** 这是浏览器或 Windows 安全提示拦下了这份从网页来的文件。停在这里，不要安装，也不要去关安全软件。改用上面那一行命令。命令从本仓库的 GitHub Release 下载，安装包仍由 Microsoft Store 签名。
- **复制按钮写着没复制上，或这一行被拆成两行。** 按钮写「没复制上，请手动选中复制」时，这一行还在页面上，用鼠标拖过它，再按 `Ctrl+C`。聊天或浏览器把它拆成两行时，删掉中间那个换行，拼回一行再贴。贴进蓝色的 Windows PowerShell 或 PowerShell 7 都可以。不要改引号，也不要自己加空格。还是红字，就改用上面的手动下载：把文件下到同一个文件夹，运行 `Install-Muse.ps1` 时不要加 `-Online`。
- **还没有出现 `Downloading release files`，红字停在 `irm`。** 安装脚本这一步就没下下来，后面的安装还没开始。检查网络后，把同一整行再贴一次。仍然停在这里，就改用上面的手动下载：把文件下到同一个文件夹，运行 `Install-Muse.ps1` 时不要加 `-Online`。
- **红字说 `Could not read release-manifest.json`，并写 `No package was installed`。** 连不上这一版的文件清单。稍后把同一行命令再跑一次，或改用上面的手动下载：把文件下到同一个文件夹，运行 `Install-Muse.ps1` 时不要加 `-Online`。
- **黄色提醒 `No dependency packages for architecture`。** 核对已经通过，但这个文件夹里没有和这台电脑匹配的运行库（名字里要有 `_x64_` 或 `_arm64_`）。这条黄字不是失败，脚本没有停，接着会装主包。只留下主包时，Windows 随后会说缺少组件。从 Release 页把对应的 `.appx` 下到同一个文件夹，再跑一次，不要加 `-Online`。
- **红字停在 `Installing dependency`，并说运行库没有装上。** Muse 还没开始装，电脑上原来的应用也不改。管理员拦住时要管理员允许，本镜像不能绕过。否则同一条命令再跑一次。脚本看的是当前 Windows 账户能不能看见同架构、状态为 Ok 的运行库，不是整台电脑都没有。这个账户看不见时仍会写 Installing dependency，即使别的账户已经装过。2026-12-18 在已有的 x64 虚拟机上，整机运行库卸不掉（部署日志 0x80073D02 / DynamicDependenciesInUse）。那不是这一步的失败，也不要为此去删系统文件或改注册表。同架构、状态为 Ok、并且是同一版或更新的，才会跳过这一步。只有另一套架构，或状态不是 Ok，都会重新安装这一份。红字里有 `HRESULT 0x80070005` 或 `PackagesInUseClosed` 时，是 Muse 还开着，或 Windows 的部署服务正忙，不是缺组件。已发布的 Install-Muse.ps1（ScriptVersion 2026-12-20）会单独写出 PackagesInUseClosed，并把 Windows 的原句附在红字后面。关掉 Muse，等一会儿，再跑同一条命令。还不行就重启电脑后再跑同一条命令。不要关掉安全软件，也不要关掉证书检查。原始 HRESULT 留在红字里。
- **红字停在 `Installing Facebook.Muse`，并说 `Muse was not installed`。** 主包这一步没有装上，电脑上原来的 Muse 也不改。管理员拦住时要管理员允许，本镜像不能绕过。否则先把名字里带这台电脑架构的 `.appx` 装上，再跑同一条命令。红字里有 `HRESULT 0x80070005` 或 `PackagesInUseClosed` 时，是 Muse 还开着，或 Windows 的部署服务正忙。已发布的 Install-Muse.ps1（ScriptVersion 2026-12-20）会单独写出 PackagesInUseClosed，并把 Windows 的原句附在红字后面。关掉 Muse，等一会儿，再跑同一条命令。还不行就重启电脑后再跑同一条命令。不要关掉安全软件，也不要关掉证书检查。原始 HRESULT 留在红字里。
- **红字 `Not enough free disk space`，或说磁盘满了、`Could not save` 并提到 space。** 已发布的 Install-Muse.ps1（ScriptVersion 2026-12-20）在空间不够时写 `about 220 MB for Muse in recent releases, plus about 50 MB for the runtime`。磁盘满时写 `about 220 MB in recent releases`。腾出至少 700 MB 后，把同一条命令再跑一次。已经核对通过的文件会留下。没有任何包被安装。
- **红字 `Could not save` 或 `Could not create the download folder`，并说这个文件夹拒绝写入。** 当前账户写不了那个目录。换一个你能写入的文件夹再跑，或在命令末尾加上 `-Destination` 并写上那个文件夹。本项目不能绕过文件夹权限。
- **红字 Repository must look like owner/name。** -Repository 后面要写成两段，中间只有一个斜杠，像本仓库这样。带空格、写成网址，或多出一截，都不是。脚本会停，还没下载，也没安装。要装这个镜像，再跑时不要带仓库名参数。
- **红字 `-ReleaseTag` 后面不是发布名称。** 标签要和 Release 页上的一样，例如 `-ReleaseTag muse-app-6.33.100.0`。带空格、斜杠或问号的不是标签。脚本会停，还没下载，也没安装。要装最新版就去掉 `-ReleaseTag` 再跑。
- **红字 `-ReleaseTag` 并写 `was not found`。** 名字是标签的样子，但这个仓库没有这一版。还没下载，也没安装。到 Release 页对一下标签，例如 `-ReleaseTag muse-app-6.33.100.0`，或去掉 `-ReleaseTag` 装最新版。红字是 `does not mean the tag is missing` 时，是网络、代理或 GitHub 限速，标签不一定不存在，过一会儿再跑同一条命令。
- **红字 `This PC is Windows build`，并说 `needs Windows build`。**已发布的 Install-Muse.ps1（ScriptVersion 2026-12-20）会打出这句红字。这台电脑的内部版本低于这一版清单里的最低 Windows。退出码是 16。文件已经在文件夹里，但不会安装，电脑上原来的应用也不改。换一台达到那一行的电脑再跑。清单缺失、读不了，或没有可用的最低 Windows 时，退出码是 17，这一次没有拿来比较，同样不会安装。
- **红字 `This PC is 32-bit (x86)`。** 这台电脑是 32 位 Windows。这一份只有 x64 和 arm64，这里装不了。不写 `-Architecture` 也会停在这句。还没下载，也没安装。
- **红字 `processor architecture was not recognized`。** 脚本没有认出这台电脑是 x64 还是 arm64。这一份只有这两套，认不出就不装。不写 `-Architecture` 也会停在这句。还没下载，也没安装。退出码是 18。
- **红字 `This PC is x64, so -Architecture arm64 cannot be installed`（或相反）。** 你指定了另一套架构。去掉 `-Architecture` 再跑，脚本会按这台电脑自己选。
- **最后一行是 `Nothing was installed. Run the same command again without -WhatIf.`** 这是 `-WhatIf` 的预览，只打印会安装什么，没有安装。要装就去掉 `-WhatIf` 再跑。
- **红字 `Muse <较高版本> is already installed`，并说不会用旧版本替换。** 这台电脑上的 Muse 比你要装的新。退出码是 51。现在这条命令下载的是已发布的 Install-Muse.ps1（ScriptVersion 2026-12-20）。红字停住时，这一份的进程退出码是 51。红字没有 `-ReleaseTag` 时，想装最新版就不要加 `-ReleaseTag`，已安装的版本不会被改掉。红字里有 `-ReleaseTag` 和那个旧标签时，先只卸当前账户里的 Muse，再把带同一个 `-ReleaseTag` 的那一行再跑一次。
- **红字 `Muse was not registered for this account`。** 安装步骤没有在当前账户里登记成功。用同一个 Windows 账户再跑一次。如果 Windows 说被管理员拦住，需要管理员允许来自商店以外的应用。本项目不能绕过这个限制。
- **红字 `is registered for this account, not`，并说不是这一份登记上的。** 这个账户上登记的 Muse 版本，和这个文件夹里的安装包不是同一个。电脑上原来的应用不改。去掉 `-ReleaseTag` 再跑一次，装最新一版。
- **窗口提示需要管理员，或公司/学校设备拒绝安装。** 这是这台电脑的管理策略，不是包坏了。需要这台电脑的管理员允许安装来自商店以外的应用。本项目不能绕过这个限制。
- **装完能打开窗口，里面却是一片白。** 在只有虚拟显卡的虚拟机里见过；换成本机或正常显卡后，同一个已安装的包能显示欢迎页。安装本身已经完成。
- **开始菜单里没有 Muse，但脚本说已安装。** 用装的时候同一个 Windows 账户登录。这个安装只对当前账户有效。

上面这些对不上、窗口停住，或红字不在上面时：打开本仓库的 [Bug report](https://github.com/Happiness-J/muse-app-mirror/issues/new?template=bug_report.yml)。这一步直接打开安装失败表单，不用再选模板。写上这一版的版本号（例如 `muse-app-6.33.100.0`）、窗口退出码、红字原句、Windows 版本，以及这台电脑是 x64 还是 arm64。不要贴账号、密码、令牌、聊天记录，也不要贴用户文件夹的完整路径。登录、账号和订阅问题不在这里处理。这里不承诺回复时间。

x64 的在线安装已在 Windows 11 虚拟机上跑通过。2026-12-20，GitHub Actions 的 `windows-11-arm` 运行器（镜像 `windows-11-vs2026-arm64`，`PROCESSOR_ARCHITECTURE=ARM64`，Windows 11 Enterprise 25H2，内部版本 26200.10251）用 Release `muse-app-6.36.100.0` 自带的 `Install-Muse.ps1` 离线装过官方包。装前没有 `Facebook.Muse`；arm64 运行库 `2.7.2.0` 已在并跳过。装后 `Get-AppxPackage` 是 `Facebook.Muse_6.36.100.0_arm64__8xx8rvfyw5nnt`，Architecture Arm64，Status Ok。主包和两份运行库的 SHA-256 都是 OK。记录在 Actions run `50652361914`。没有登录 Muse，也没有打开应用。这是一次性的托管运行器，不是一台长期使用的 ARM 电脑。

## 校验安装包

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath .\Facebook.Muse_6.36.100.0_neutral_._8xx8rvfyw5nnt.msixbundle
Get-AuthenticodeSignature -LiteralPath .\Facebook.Muse_6.36.100.0_neutral_._8xx8rvfyw5nnt.msixbundle |
  Format-List Status, StatusMessage, SignerCertificate, TimeStamperCertificate
```

把文件名换成你要核对的那一份。不要用 `Facebook.Muse_*.msixbundle`：同一个文件夹里若还有旧版，通配符会把它们一起算进去。`-LiteralPath` 把名字里的方括号当普通字符。

- `Get-FileHash` 先打表头 `Algorithm`、`Hash`、`Path`，下一行才是 `SHA256`、64 位哈希和完整路径。拿这一行的 `Hash` 去对 `SHA256SUMS-windows.txt` 里该文件名那一行。清单是小写，命令打出大写，大小写不同仍算相同。对不上就不要安装：删掉这一份，再从同一 Release 下载。安装脚本发现任一文件不符会直接退出，不会调用安装。
- 把 `SHA256SUMS-windows.txt` 和要核对的安装包放在同一目录后，也可以一次对完。运行库同样写出完整文件名，不要用通配符：

  ```powershell
  Get-FileHash -Algorithm SHA256 -LiteralPath .\Facebook.Muse_6.36.100.0_neutral_._8xx8rvfyw5nnt.msixbundle, .\Microsoft.WindowsAppRuntime.2_2.7.2.0_x64__8wekyb3d8bbwe.appx, .\Microsoft.WindowsAppRuntime.2_2.7.2.0_arm64__8wekyb3d8bbwe.appx
  Get-Content -LiteralPath .\SHA256SUMS-windows.txt
  ```

  清单每一行是 64 位十六进制哈希、两个空格、文件名。哈希必须和上面的 `Hash` 逐字相同（忽略大小写）。
- 计算出的 SHA-256 应与 `SHA256SUMS-windows.txt` 和 `release-manifest.json` 中一致。
- `Get-AuthenticodeSignature` 不加 `Format-List` 时，默认表的列是 `SignerCertificate`（指纹）、`Status`、`Path`，不是单独一行 `Status`。加上面的 `Format-List` 后才看这些字段：`Status` 应为 `Valid`，`StatusMessage` 应为 `Signature verified.`。`SignerCertificate` 的 `[Issuer]` 应以 `CN=Microsoft Marketplace CA` 开头。Muse 主包的 `[Subject]` 是 GUID 形式的 `CN=...`，与包清单 Publisher 一致。还要有 `TimeStamperCertificate`，主体是 `CN=Microsoft Time-Stamp Service`。
- `[Not After]` 早于今天，只说明这张叶子证书过期，不是叫你关掉证书检查。商店叶子大约三天有效。有时间戳副署、并且 `Status` 仍是 `Valid` 时，签名仍然有效。2026-12-20 在 Windows 11 x64 虚拟机上，`6.27.0.0` 主包叶子已于 `2026-12-19T17:18:58Z` 过期，x64 运行库叶子已于 `2026-12-11T17:07:59Z` 过期；`Format-List` 仍是 `Status : Valid`、`StatusMessage : Signature verified.`，并且 `TimeStamperCertificate` 还在。
- 工作流发布前会自动验证：文件长度、SHA-256、Authenticode 签名、发布者匹配、bundle 版本、内部 `.msix` 架构，以及 `Microsoft.WindowsAppRuntime.2` 依赖版本是否满足内部清单声明。

## macOS

2026-12-17 做了可行性调研，2026-12-18 复核了同一批公开页面。没有接入，也没有承诺接入时间。[docs/macos-feasibility.md](docs/macos-feasibility.md) 记录了来源和未实测项。

当天能确认的是：`muse.ai` 和 Meta 帮助中心都描述 Mac 上的官方 Muse 应用。不能确认的是安装包本身：公开页面没有 `.dmg` 或 `.pkg` 直链，iTunes Search API 也没有返回独立的 Mac App Store 软件记录。因此这里不写安装步骤。

以后只有拿到无需登录、可重复获取的官方原包，才按 Windows 的标准原样保存并校验。Apple 签名和公证要在 macOS 上检查；Linux CI 不能把结构检查说成公证通过。版本号不与 Windows 包 `6.36.100.0` 或 iOS 包 `21.0` 强行对齐。

## Linux 接入计划

截至 2026-12-18，Muse 尚无官方 Linux 桌面客户端。2026-12-18 查过 Snapcraft 与 Ubuntu 软件包索引，都没有 Meta Muse 的包。因此本项目不提供、也不推荐任何非官方的 Linux 重打包版本。

一旦 Meta 发布官方 Linux 桌面客户端，本项目会按同样的原样镜像原则接入：

- 仅从官方渠道获取原始安装包，保留原始格式和文件名（无论实际是 `.deb`、`.rpm`、AppImage 还是其他格式）；
- 计算 SHA-256；如果官方提供 GPG 签名、仓库元数据或官方校验和，则一并验证；
- 增加 `SHA256SUMS-linux.txt`、`release-manifest.json` 的 `linux` 字段及下载页 Linux 区块；
- 在 CI 中增加 Linux 平台解析和校验测试。

## 工作原理

1. **解析官方直链**：`scripts/store-link`（C# / .NET 10）通过 Microsoft DisplayCatalog 获取 `WuCategoryId`，再调用 FE3 `SyncUpdates` 与 `GetExtendedUpdateInfo2`，取得 Microsoft CDN 上未经修改的 `.msixbundle` 与依赖包下载地址。
2. **版本探测**：`scripts/probe_release.py` 解析最新主包版本并生成 `muse-app-<version>` 标签；如果该 Release 已存在则跳过，也支持 `--force`。
3. **下载与验证**：`scripts/mirror_windows.py` 下载主包和依赖包，计算 SHA-256，在 Windows 上调用 `Get-AuthenticodeSignature` 验证 Authenticode；在 Linux 上若存在 `osslsigncode`，则做 PKCS#7 结构与 Microsoft Marketplace 签发者检查（不是完整信任链）。随后解析 `AppxBundleManifest.xml` 和内部 `AppxManifest.xml`，校验版本、发布者、架构与依赖，生成 `release-manifest.json`、校验和、`release-notes.md` 和 `Install-Muse.ps1`。
4. **自动发布**：`.github/workflows/mirror.yml` 的定时表达式是名义每小时探测一次，也支持手动触发。GitHub 的定时档可能迟到，也可能整档丢掉，这不是承诺几小时内跟上。合并到 `main` 也会顺带探测一次；这次探测不代替定时档，也不计入缺席间隔。发现新版本后发布 GitHub Release 并上传资产。定时或手动运行失败时，会打开或评论 [Mirror workflow failed](https://github.com/Happiness-J/muse-app-mirror/issues?q=is%3Aissue+Mirror+workflow+failed)；上方 mirror 徽章同时变红。这个徽章变绿只说明最近一次运行成功，那一次也可以是合并进 `main` 的 `push`；定时档整档丢掉时徽章仍可以是绿。连续失败留在同一条还开着的 issue 里。下一次 schedule 若距上次 schedule 超过 6 小时，会另开 **Mirror schedule was absent**；间隔恢复后由成功的 schedule 关掉每一条同标题的 open issue。手动运行和 `push` 运行都不开关这条 issue。 商店里的运行库版本变了、Muse 主包没变时，另开 **Mirror runtime version changed**。重复探测只评论这条，不另开。运行库回到已发布版本，或下一版 Muse 带上新运行库后再探测，才关掉每一条同标题的 open issue。这条不重发同一版，也不关失败或缺席 issue。排查入口在 [运维手册](docs/operations.md) 的「失败 Issue」和「故障时怎么判断、怎么重试」。
5. **下载页**：`web/` 静态页面读取最新 GitHub Release，展示直链、校验文件与发布信息。

> 版本号以 FE3 解析到的最新商店包为准。DisplayCatalog 可能短暂滞后（2026-12-17 目录仍是 `6.27.0.0`，FE3 已是 `6.31.0.0`）；manifest 会记录两者状态。

## 版本与发布规则

- 当前 Windows Release 使用 `muse-app-<version>` 作为 tag。2026-12-23 的 latest 是 `muse-app-7.16.0.0`（published `2026-12-23T14:27:12Z`）。`muse-app-6.39.200.0`、`muse-app-6.36.100.0`、`muse-app-6.33.100.0`、`muse-app-6.31.0.0`、`muse-app-6.27.0.0` 与 `muse-app-6.25.0.0` 仍保留，但已不是 latest。不带 `-ReleaseTag` 的一行命令和下载页都只跟 latest。旧标签还在，不会被新版本清掉。
- 已发布的版本按发布时间从新到旧：`7.16.0.0` 发布于 `2026-12-23T14:27:12Z`，主包 226692270 字节，是 latest；`6.39.200.0` 发布于 `2026-12-22T12:11:40Z`，主包 222738263 字节；`6.36.100.0` 发布于 `2026-12-19T01:48:20Z`，主包 222633742 字节；`6.33.100.0` 发布于 `2026-12-18T01:50:11Z`，主包 222408499 字节；`6.31.0.0` 发布于 `2026-12-17T01:18:08Z`，主包 222340482 字节；`6.27.0.0` 发布于 `2026-12-16T19:02:00Z`，主包 222307897 字节；`6.25.0.0` 发布于 `2026-12-16T16:31:28Z`，主包 222129201 字节。这些数字只说明镜像何时留下这一包、包有多大。本仓库没有 Muse 应用的更新日志，也不描述官方应用里改了什么。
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
4. 工作流会创建 `muse-app-<version>` 标签与 Release，并上传主包和两份运行库。近年这三份合计大约 320 MB，随版本变化。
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
- Python 3.12+。探测只用标准库。下载并写出发布清单前，先装 `requirements.txt` 里的 `jsonschema==4.26.0`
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
│   ├── pages.yml               # 发布 web/ 到 GitHub Pages
│   └── arm64-install.yml       # 手动在 windows-11-arm 上装最新 Release，不参与定时探测
├── scripts/
│   ├── store-link/             # DisplayCatalog → FE3 → Microsoft CDN 解析器（C#）
│   ├── probe_release.py        # 版本探测与是否需要发布
│   ├── mirror_windows.py       # 下载、签名/清单校验、生成 manifest 与 Install-Muse.ps1
│   ├── publish_release_assets.py  # 把 dist/windows 排成可重试的 Release 上传计划
│   ├── report_workflow.py      # 定时或手动运行失败时开、评或关那条失败 issue
│   └── install-windows.ps1     # 仓库里的安装脚本；Release 资产是当次生成的 Install-Muse.ps1
├── docs/
│   ├── architecture.md         # 探测、下载、发布和下载页怎么串起来
│   ├── operations.md           # 发布、失败处理和旧版本保留
│   ├── distribution-channels.md  # winget / Scoop / Chocolatey 是否适合，当前都不提交
│   ├── share.md                  # 可转发的短介绍，中文和英文各一段
│   └── macos-feasibility.md    # 2026-12-22 再复核的 macOS 调研，不是已支持
├── schemas/
│   └── release-manifest.schema.json
├── assets/
│   ├── mirror-banner.svg            # 中文 README 宽屏横幅
│   ├── mirror-banner-narrow.svg     # 中文 README 窄屏横幅，标题与说明分行
│   ├── mirror-banner.en.svg         # 英文 README 宽屏横幅
│   ├── mirror-banner-narrow.en.svg  # 英文 README 窄屏横幅，标题与说明分行
│   └── social-preview.png           # 仓库社交预览备料，1280×640；放进仓库不会自动换掉 GitHub 的图
├── web/                        # 下载页源码：index.html、404.html、styles.css、app.js、config.js、robots.txt、sitemap.xml
├── tests/
│   ├── test_scripts.py
│   └── store_link_selection/   # 解析器选择逻辑的 C# 测试，不参与发布
├── requirements.txt            # 钉住 jsonschema==4.26.0；探测只用标准库，写出发布清单时才需要它
├── CONTRIBUTING.md
├── CONTRIBUTING.en.md
├── SECURITY.md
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

这通常是企业或学校的侧载（sideloading）策略、App Installer 限制或受管设备策略导致的。停在脚本已经打出的红字上，把那一行交给这台电脑的管理员。不要再开一个「以管理员身份运行」的窗口去跑 `Add-AppxPackage`：那样仍只登记开着那个窗口的账户，也不是绕过策略的办法。受管设备需要管理员允许来自商店以外的应用。本项目不会也不能绕过这些限制。

### 如何确认安装包没有被篡改？

优先从本仓库 Releases 下载完整的一组文件，核对 `SHA256SUMS-windows.txt` 或 `release-manifest.json` 中的 SHA-256，再检查 Authenticode 签名是否为 `Valid`。不要使用来源不明的网盘转存或二次打包文件。

### 会自动更新吗？

不会。本项目只发现和归档官方新版本，不修改 Muse 的更新逻辑，也不在你的电脑上留下计划任务。要装到当前最新版，重跑[一条命令](#推荐一条命令)里的那一行；它会下载最新 Release 并覆盖安装。

### 签名证书只有几天，过期后还能安装吗？

`signerNotAfter` 不是安装截止日期。商店叶子证书大约三天有效，所以 `release-manifest.json` 里的这个日期会早于你下载的日子。这三个已发布的包都有 RFC 3161 时间戳副署（`AppxSignature.p7x` 未认证属性 `1.3.6.1.4.1.311.3.3.1`）。2026-12-17 在 Windows 11 虚拟机上，叶子证书已于 2026-12-11 过期的两个 Windows App Runtime 依赖，`Get-AuthenticodeSignature` 仍是 `Status=Valid`，并且有 `TimeStamperCertificate`。主包叶子证书在 2026-12-19T17:18:58Z 过期。过期之后，2026-12-20 在同一台 Windows 11 x64 虚拟机上，用镜像脚本把 `6.27.0.0` 装上了，退出码 0，Status Ok；当时签名检查仍是 `Valid`。这是这一版的结果，不是对以后版本的承诺。字段见 [docs/operations.md](docs/operations.md)。

## 安全、合规与非目标

- **不做**：修改、破解、注入、捆绑或重打包官方安装包。
- **不做**：绕过账号、地区、授权、支付或企业/学校设备策略。
- **不做**：发布来源不明的第三方构建或伪装成官方的安装器。
- **不做**：保证 Muse 服务在任意地区或账号下可用。
- **会做**：原样镜像官方安装包，公开校验值、签名信息、元数据和生成流程。
- **会做**：在官方发布新平台客户端后，按同样标准扩展到 macOS 和 Linux。

详细免责声明见 [DISCLAIMER.md](DISCLAIMER.md)。

## License

- 本仓库源码与文档：MIT，见 [LICENSE](LICENSE)。GitHub 仓库页的 License 显示 Other，是因为许可证开头写明它不覆盖镜像来的官方安装包，检测器对不上标准 MIT 模板。许可证正文仍是 MIT，只覆盖本仓库自己写的部分。
- 第三方代码归属与许可声明见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。
- 上游安装包（Muse、Windows App Runtime 等）：版权与许可归其各自权利人所有，不适用本仓库的 MIT License。

## English

The English README is [README.en.md](README.en.md).
