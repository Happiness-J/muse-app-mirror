# muse-app-mirror

Muse Windows 下载与 Muse Windows 安装：不用微软商店装 Muse。官方 Windows 安装包原样镜像，包没改过；这个镜像项目本身非官方。微软商店打不开、或商店里搜不到时用这一页，也不改系统地区。一条 Windows PowerShell 命令安装官方 `.msixbundle`，字节不改。这不是微软商店入口。最新版在 [GitHub Release](https://github.com/Happiness-J/muse-app-mirror/releases/latest)。手机、Mac 和 Linux 装不了这一份。

一条命令（Windows PowerShell，安装最新版）：

&amp; ([scriptblock]::Create((irm https://github.com/<wbr>Happiness-J/<wbr>muse-app-mirror/<wbr>releases/<wbr>latest/<wbr>download/<wbr>Install-Muse.ps1))) -Online

> [!IMPORTANT]
> **非官方项目**：与 Meta Platforms, Inc.、Microsoft Corporation 无任何隶属、合作或背书关系。  
> **不修改、不捆绑、不破解、不绕过**账号、地区、授权或企业策略。如果 Microsoft Store 可直接使用，请优先选择 [Microsoft Store](https://apps.microsoft.com/detail/9PPFK9B2FP5M)。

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

A green mirror badge 的中文说明：mirror 徽章是绿，只说明这个 workflow 最近一次运行成功。那一次可以是合并进 `main` 的 `push`，不是定时档。丢掉的定时档也可以让徽章保持绿色。[下载页](https://happiness-j.github.io/muse-app-mirror/)把最近一次成功探测的时间写在页脚，不写在版本行上。

[![CI](https://img.shields.io/github/actions/workflow/status/Happiness-J/muse-app-mirror/ci.yml?label=CI)](https://github.com/Happiness-J/muse-app-mirror/actions/workflows/ci.yml)
[![mirror](https://img.shields.io/github/actions/workflow/status/Happiness-J/muse-app-mirror/mirror.yml?label=mirror)](https://github.com/Happiness-J/muse-app-mirror/actions/workflows/mirror.yml)

> 现在只有 Windows。macOS 和 Linux 都还没接入，也不承诺哪一天接入。

Mac 和 Linux 装不了这一份，也不要下载 `.msixbundle` 再硬装。官方在其他平台怎么提供，以 Meta 官方为准；这里不写那些入口的链接。

macOS 复核：iOS 记录已从 `20.1` 变为 `21.0`，仍是 iOS 包 `21.0`，不是 Mac 包。

## 平台支持状态

| 平台 | 状态 |
| --- | --- |
| Windows | 已可用。Microsoft Store 的 `.msixbundle`，另加 Windows App Runtime |
| macOS | 未接入。官方 Mac 应用存在，安装包渠道未确认。见 `docs/macos-feasibility.md` |
| Linux | 官方尚未发布，持续关注 |

包标识 `Facebook.Muse`，Product ID `9PPFK9B2FP5M`，PackageFamilyName `Facebook.Muse_8xx8rvfyw5nnt`。主包是 neutral，里面有 x64 和 arm64。运行库是 `Microsoft.WindowsAppRuntime.2`。

## 下载与安装

同一行，不换行：

```powershell
& ([scriptblock]::Create((irm https://github.com/Happiness-J/muse-app-mirror/releases/latest/download/Install-Muse.ps1))) -Online
```

手动下载时，到最新 Release 的 **Assets** 里下名字以 `Facebook.Muse_` 开头、以 `.msixbundle` 结尾的那一个，不要按下拉列表的第一行。`uploading-` 开头的名字是传了一半留下的临时文件，不是安装包，也不要下。再把两个运行库、`SHA256SUMS-windows.txt`、`release-manifest.json` 和 `Install-Muse.ps1` 放进同一个文件夹，不要加 `-Online`。

失败时脚本会打印原因和下一步。复制没成功时，按钮旁边写着「没复制上。用鼠标选中上面这一整行，再复制。」这一句会留着。复制成功时，旁边写着「已复制。贴进这一扇 PowerShell，回车。」按钮过一会儿回到「复制」，这一句也会收起。

普通窗口成功时有 `Success: this account can now open Muse. Other accounts on this PC were not installed. Press the Windows key, type Muse, and press Enter.`。管理员窗口成功时改成 `Success: every account on this PC can now open Muse. Press the Windows key, type Muse, and press Enter.`。`Nothing was installed. Run the same command again without -WhatIf.` 只属于还没装过这一版、而且原来没有 `-Online` 或 `-ReleaseTag` 的预览。原来只有 `-ReleaseTag` 时，这行改成 `without -WhatIf, and keep`，标签留下。`-WhatIf` 和 `-Online` 一起用会在下载前停下，退出码 25，因为预览不下载。已经是这一版时，预览改写 `Nothing changed`，并写去掉 `-WhatIf` 也不会再改。同一个文件夹第二扇会写 `Another install is already using this folder.`。打开开始菜单，搜索 `Muse`。第一次打开会停在欢迎页，要点登录，用你自己的 Meta 账号（Facebook 或 Instagram 所用的那个账号）。

已经装过时，再贴上面同一条命令，回车。它跟最新版。已经是这一版时，窗口写 `Muse` 这一版 `is already installed`，`Nothing changed`。下一行和刚装完相同：普通窗口是 `Success: this account can now open Muse. Other accounts on this PC were not installed. Press the Windows key, type Muse, and press Enter.`，管理员窗口是 `Success: every account on this PC can now open Muse. Press the Windows key, type Muse, and press Enter.`。只卸当前账户：`Get-AppxPackage Facebook.Muse | Remove-AppxPackage`。卸完要再装，把上面那一整行再贴一次。脚本发现这个账户没有 Muse，会写出 `Installing`，退出码是 0。不要卸 Windows App Runtime。

装运行库或主包时 Muse 还开着，脚本会停。先关掉 Muse，等一会儿，再跑同一条命令。Windows 说部署服务正忙时，重启这台电脑再跑同一条命令。不要关掉安全软件，也不要关掉证书检查。这台电脑上已经装好的那一份不会改。

普通窗口只登记当前 Windows 账户，不是整台电脑。管理员窗口会登记到这台电脑上的每个账户。开始菜单里能看到的 Muse，就是这次登记能打开的那一份。不要去删系统文件或改注册表。已在用的运行库若更新失败，Windows 可能报 `0x80073D02`。不要再开一个「以管理员身份运行」的窗口去跑 `Add-AppxPackage`。运行库版本变化会记下来，不重发同一版。`Mirror runtime version changed` 重复探测只评论。运行库回到已发布版本时，已经开着就只评论，不另开。

## 校验安装包

```powershell
(Get-FileHash -Algorithm SHA256 -LiteralPath '.\<主包文件名>.msixbundle').Hash.ToLowerInvariant()
Get-AuthenticodeSignature -LiteralPath '.\<主包文件名>.msixbundle' |
  Format-List Status, StatusMessage, SignerCertificate, TimeStamperCertificate
```

打出来的是小写，要和 `SHA256SUMS-windows.txt` 里该文件那一行相同。`Get-FileHash` 默认打出的是大写，和这一行逐字对比会对不上。第二行用 `Format-List`。`Status` 应为 Valid，`StatusMessage` 应为 `Signature verified.`，签发者 CN 是 `Microsoft Marketplace CA`（后面是结尾、逗号或空格，`CAB` 不算）。叶子的 `[Not After]` 早于今天，有时间戳且 `Status` 仍是 Valid 时，签名仍然有效。不要关掉证书检查。本仓库的脚本没有那份签名。

`6.27.0.0` 的叶子证书在 `2026-12-19T17:18:58Z` 之后仍测过，Status 为 Valid，Status Ok，退出码 0。这是这一版的结果，不是对以后版本的承诺。

对照时会看到这些红字，意思如下，细节以脚本印出的下一句为准：

- `Invalid checksum line`：校验清单有一行不是「64 位哈希、两个空格、文件名」。40 也是 `SHA256SUMS-windows.txt` 这个名字本身是文件夹。把那个文件夹挪开，再把校验文件放进同一文件夹。不要加 `-Online`，除非本来就要下载一份新的。还没读清单，也没安装。
- `Checksum entry is not a plain file name`：清单里的名字带了路径，或以 `.` 开头、以 `.` 结尾。Windows 会先去掉结尾的点再做哈希，对不上就删掉那个文件。现在在哈希和删除之前停住，文件留下。
- `SHA256SUMS-windows.txt does not name a` Facebook.Muse `.msixbundle`：清单没有点名主包。
- `Could not read release-manifest.json`：清单读不到，不安装。
- 25 是 `-WhatIf` 和 `-Online` 一起用。预览不下载，还没下载，也没安装。去掉 `-Online` 预览文件夹里已有的文件，或去掉 `-WhatIf` 再下载并安装。这不是下载中断，也不是退出码 30。
- 30 是安装包下载中断。未完成的那一份已经删掉。已经对得上的文件会留下。没有 curl.exe 时也是这一码，红字写 Could not download。红字写 `proxy refused` 时，下一步是先登录这台网络的代理，或请管理这台网络的人放行 github.com，再在这一扇窗口跑同一条命令。不要关掉证书检查，也不要另开「以管理员身份运行」。已发布的 Install-Muse.ps1（ScriptVersion 2026-12-24）会停在这句。查标签时的 HTTP 407 是退出码 22，不是这一码。
- 31 是下到的字节数和清单不一致。未完成的那一份已经删掉。清单没写这一份的大小时还没有下载，没有未完成的那一份。
- 42 是清单点名的文件缺失、那个文件是 0 字节，或这个名字在文件夹里是一个文件夹而不是文件。
- 46 是记录的签名没通过，或现场校验没通过。清单里的状态不是 Valid 或 Pkcs7Verified、签发者不是 Microsoft Marketplace CA、这台没有 Get-AuthenticodeSignature、这个命令报错，现场 Status 不是 Valid，或现场签发者不是 Microsoft Marketplace CA，都会停，不安装。记录没通过、签发者不对、现场 Status 不是 Valid，或现场签发者不对时，下一步是重新下载这一份和 release-manifest.json。没有 Get-AuthenticodeSignature 时，下一步是改在 Windows PowerShell 里跑。这个命令报错时，下一步是再跑同一条命令。不要关掉证书检查。
- 39 是要保存的名字在这个文件夹里是文件夹、链接或联接。它原样留下，包括它指向的内容。下一步是把这个名字挪开，再跑同一条命令。没有盖写，也没有安装。
- 35 是路径太长。已发布的 Install-Muse.ps1（ScriptVersion 2026-12-24）会停，不安装。下一步是换一个更短的文件夹，或用 `-Destination` 指到短路径，例如 `C:\MuseAppMirror`。文件夹名里的中文和空格本身可以用。
- 10 是 32 位。已发布的 Install-Muse.ps1（ScriptVersion 2026-12-24）会停，不下载也不安装。下一步是换一台 64 位电脑，不要加 `-Architecture x64` 在这台再跑。
- 11 是指定了另一套架构。已发布的 Install-Muse.ps1（ScriptVersion 2026-12-24）会停，不下载也不安装。红字写这台电脑的架构，并写所要的 `-Architecture` 不能装。下一步是去掉 `-Architecture`，再跑同一条命令。不要改成另一套架构再试。
- 16 是内部版本低于清单。已发布的 Install-Muse.ps1（ScriptVersion 2026-12-24）会停，文件已经在文件夹里，但不会安装。下一步是换一台达到那一行的电脑，再跑同一条命令。红字写出 `Do not change -Architecture`，不要改 `-Architecture`。
- 18 是认不出这台电脑的架构。已发布的 Install-Muse.ps1（ScriptVersion 2026-12-24）会停，不下载也不安装。空的 `PROCESSOR_ARCHITECTURE` 会走到这一码，红字是 `processor architecture was not recognized`。下一步是换一台报出 x64 或 arm64 的电脑，再跑同一条命令。不要加 `-Architecture`。已发布脚本（ScriptVersion 2026-12-28，89515 字节，CRLF，换行归一后与仓库脚本相同）红字已经写出这一句下一步。
- 26 是执行策略拦住了下载的 `Install-Muse.ps1`，脚本还没开始。已发布的 Install-Muse.ps1（ScriptVersion 2026-12-24）会停，不下载也不安装。下一步是把一行命令贴进已经打开的窗口，或只对这一次用 `powershell -ExecutionPolicy Bypass -File .\Install-Muse.ps1`。不要运行 `Set-ExecutionPolicy`，也不要关掉安全软件。浏览器标记了脚本时按 `R`，那不是这一码。
- 19 是参数没用对。已发布的 Install-Muse.ps1（ScriptVersion 2026-12-24）会停，不下载也不安装。`-Help` 不是参数，下一步是改用 `-?`。`-Nope` 这类未知参数要去掉。`-Destination`、`-ReleaseTag` 或 `-Architecture` 后面没写值，要补上值或去掉这个参数。`-Architecture ppc` 只接受 `auto`、`x64` 或 `arm64`。同一个参数写了两次，只留一次。多出来的裸词去掉。缩写 `-On` 不会下载，红字写出全名 `-Online`，下一步是改用 `-Online`。
- 红字 `-ReleaseTag` 后面不是发布名称。红字 `-ReleaseTag` 并写 `was not found`。红字是 HTTP 500 这类其他状态时退出码是 24，检查网络后再跑，不要关掉证书检查。
- `so that runtime is not downloaded`：这一台不需要那一套架构的运行库。
- 50 是运行库没装上，所以 Muse 也没装。已发布的 Install-Muse.ps1（ScriptVersion 2026-12-24）会停。红字写 `confirmation was canceled` 时，下一步是在这一扇窗口再跑并确认。红字写 `does not have permission` 时，下一步是请管理员放行商店外的应用，再在这一扇窗口跑同一条命令，不要另开「以管理员身份运行」。红字有 `PackagesInUseClosed` 时，下一步是先关掉 Muse，等一会儿再跑；还不行就重启这台电脑再跑，不要关掉安全软件，也不要关掉证书检查。
- 52 是主包没装上。已发布的 Install-Muse.ps1（ScriptVersion 2026-12-24）会停，已经在这台电脑上的那一份不改。红字写 `confirmation was canceled` 时，下一步是在这一扇窗口再跑并确认。红字写 `does not have permission` 时，下一步是请管理员放行商店外的应用，再在这一扇窗口跑同一条命令，不要另开「以管理员身份运行」。红字有 `PackagesInUseClosed` 时，下一步是先关掉 Muse，等一会儿再跑；还不行就重启这台电脑再跑。其余失败先装和这台电脑匹配的运行库，再跑同一条命令。
- 电脑上已有更新的版本时，脚本会停，退出码是 51，并说不会用旧版本替换。红字没有 `-ReleaseTag` 时，已安装的版本不会被改掉。红字里有 `-ReleaseTag` 和那个旧标签时，先只卸当前账户里的 Muse，再把带同一个 `-ReleaseTag` 的那一行再跑一次。
- 53 是主包已经交给 Windows，但没有登记到这个账户。已发布的 Install-Muse.ps1（ScriptVersion 2026-12-24）会停。红字写 `Muse was not registered for this account`。下一步是用装的时候那个 Windows 账户再登录，再在这一扇窗口跑同一条命令。红字说管理员拦住时，请管理员放行商店外的应用，再在这一扇窗口跑同一条命令，不要另开「以管理员身份运行」。

MIT 只覆盖本仓库代码，不适用本仓库的 MIT License 的是官方安装包。GitHub 仓库页的 License 显示 Other，不覆盖镜像来的官方安装包。


定时探测超过 12 小时没有成功的 schedule，会开 `Mirror schedule was absent`。间隔只看结论为 success 的 schedule；cancelled 或 failed 的那一档没有探测商店，不算上一次成功。手动运行和 `push` 运行都不开关这条 issue。失败运行开 `Mirror workflow failed`。草稿标签会让探测停下，未完成的预发布不算已经发布。看 `docs/operations.md`。

## 版本与发布规则

不带 `-ReleaseTag` 的一行命令和下载页都只跟 latest。2026-12-25 的 latest 是 `muse-app-7.19.0.0`。旧标签还在，不会被新版本清掉。`muse-app-7.17.0.0` 与 `muse-app-7.16.0.0` 仍保留。本仓库没有 Muse 应用的更新日志。

| 版本 | 发布 | 字节 |
| --- | --- | --- |
| 7.19.0.0 | 2026-12-25T03:05:00Z | 227714195 字节，是 latest |
| 7.17.0.0 | 2026-12-24T15:58:22Z | 227432582 |
| 7.16.0.0 | 2026-12-23T14:27:12Z | 226692270 |
| 6.39.200.0 | 2026-12-22T12:11:40Z | 222738263 |
| 6.36.100.0 | 2026-12-19T01:48:20Z | 222633742 |
| 6.33.100.0 | 2026-12-18T01:50:11Z | 222408499 |
| 6.31.0.0 | 2026-12-17T01:18:08Z | 222340482 |
| 6.27.0.0 | 2026-12-16T19:02:00Z | 222307897 |
| 6.25.0.0 | 2026-12-16T16:31:28Z | 222129201 |

## 常见问题

**这是什么？** 官方 Muse Windows 安装包（`Facebook.Muse`，来自 Microsoft Store，Product ID `9PPFK9B2FP5M`）的非官方原样镜像。字节不改，定时探测新版本，发布在 [GitHub Release](https://github.com/Happiness-J/muse-app-mirror/releases/latest)。与 Meta、Microsoft 无隶属或背书关系。

**Muse Windows 去哪下载？** 打开[下载页](https://happiness-j.github.io/muse-app-mirror/)，或去[最新 GitHub Release](https://github.com/Happiness-J/muse-app-mirror/releases/latest)。本页这一条 PowerShell 命令装最新官方 `.msixbundle`，不用微软商店，也不改系统地区。

**微软商店打不开、或里面搜不到 Muse？** 用上面那一条命令：它装的是同一份官方包，签发者是 `Microsoft Marketplace CA`，和商店那份逐字节一致。商店打得开、搜得到时，请优先用 [Microsoft Store](https://apps.microsoft.com/detail/9PPFK9B2FP5M)。

**和 Microsoft Store 什么关系？** 不是商店入口，也不改系统地区。商店打得开、搜得到时，请优先用 [Microsoft Store](https://apps.microsoft.com/detail/9PPFK9B2FP5M)。商店打不开或搜不到时，用上面一条命令装同一份官方包。

**哪些平台能装？** 只有 Windows（x64 和 arm64）。手机、Mac、Linux 装不了，也不要下 `.msixbundle` 硬装。macOS 可行性见 `docs/macos-feasibility.md`。

**这是官方版吗？安全吗？** 主包是官方 `.msixbundle`，签名签发者是 `Microsoft Marketplace CA`，下载后按 `SHA256SUMS-windows.txt` 和 `release-manifest.json` 逐字节校验，脚本内置校验，见「校验安装包」。本项目不修改、不捆绑、不破解、不绕过账号、地区、授权或企业策略。

**怎么更新？** 已经装过时，把同一条命令再贴一次，回车。它跟 latest；已是这一版时写 `is already installed`、`Nothing changed`。不要去卸 Windows App Runtime。

**怎么卸载？** 当前账户执行 `Get-AppxPackage Facebook.Muse | Remove-AppxPackage`。卸完要再装，把那一整行再贴一次。

**要登录吗？** 第一次打开 Muse 停在欢迎页，点登录，用你自己的 Meta 账号。安装脚本本身不需要任何账号。

## 参与贡献

看 [CONTRIBUTING.md](CONTRIBUTING.md)。安全问题看 [SECURITY.md](SECURITY.md)。免责声明全文是 [DISCLAIMER.md](DISCLAIMER.md)，不要改那段原文。


## 本地开发

`requirements.txt` 里有 `jsonschema==4.26.0`。写出发布清单时才需要它。探测只用标准库。

```powershell
python3 -m pip install -r requirements.txt
```

## 项目结构

- `scripts/install-windows.ps1`：发布成 `Install-Muse.ps1`。同版本不重发安装包；latest 上的脚本和这一份正文不同时，只刷新这一份资产
- `scripts/probe_release.py`
- `scripts/mirror_windows.py`
- `scripts/publish_release_assets.py`
- `scripts/report_workflow.py`
- `web/index.html`：下载页源码
- `web/app.js`
- `web/styles.css`
- `web/config.js`
- `docs/operations.md`
- `docs/architecture.md`
- `docs/distribution-channels.md`
- `docs/share.md`
- `docs/macos-feasibility.md`
- `web/robots.txt`
- `web/sitemap.xml`
- `web/404.html`
- `.github/workflows/arm64-install.yml`
- `requirements.txt`
- `CONTRIBUTING.en.md`
- `tests/store_link_selection/`
- `assets/social-preview.png` 不会自动换掉 GitHub 的图
- `jsonschema==4.26.0` 写出发布清单时才需要它。探测只用标准库。

**不修改、不捆绑、不破解、不绕过**账号、地区、授权或企业策略。如果 Microsoft Store 可直接使用，请优先选择 [Microsoft Store](https://apps.microsoft.com/detail/9PPFK9B2FP5M)。

## English

[README.en.md](README.en.md)
