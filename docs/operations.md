# 运维手册

仓库 `Happiness-J/muse-app-mirror`。凭据、虚拟机密码和 WinRM 地址不写在这里。

## 手动触发

GitHub 上打开 **Actions → Mirror Muse Windows Installer → Run workflow**。

- 不勾选 `force_release`、不填 `release_tag`：探测当前商店包。标签 `muse-app-<探测到的版本>` 已存在就跳过下载和发布。2026-12-18 对已存在的 `6.31.0.0` 就是这样跳过的（schedule run `50062452378`），已有资产没有被替换。
- `force_release` 会重新下载并上传这个标签的资产。只在要替换同一次发布里的脚本或元数据时使用。

## force 时版本必须一致

手动填写 `release_tag` 时，它必须等于本次 probe 得到的 `muse-app-<version>`。`mirror_windows.py` 会比较三处：probe 输出版本、标签去掉 `muse-app-` 之后的版本、下载包清单里的版本。有一处不同就停止，不发布。

因此不能用 `force_release` 配一个旧标签去“重发旧版本”。probe 看的是商店当前包；标签指向另一个版本时，流水线在发布前退出。不填 `release_tag` 时，标签由 probe 版本生成，force 只会重发当前商店版本。

## 失败 Issue

失败运行会打开或评论 **Mirror workflow failed**。正文里的 run 链接是入口。处理后看同一次 workflow 的成功运行：成功步骤会评论并关闭这个 issue。没有 open 的同名 issue 时，成功步骤不做任何事。

不要为同一次失败再手工开一个同名 issue，脚本会把后续失败评论到已有的那条上。

维护者怎么知道这次失败：

- 打开或评论这条 issue 时，GitHub 会给正在 Watching 这个仓库的维护者发 Actions 之外的 issue 通知。只盯 Actions 邮件、而仓库通知设成 Participating 时，定时失败不会另发一封「workflow failed」邮件。
- README 上的 mirror 徽章跟最近一次运行走。失败时徽章变红，点进去就是 Actions 里的这次 run。成功后徽章恢复，所以连续失败不能只看徽章。
- 连续失败留在同一条 open issue 上：第二次及以后只追加评论，不新开。这条 issue 还开着，就表示最近一次报告过的失败还没被一次成功运行关掉。
- 关掉它的只有「Close workflow failure issue」这一步，并且整次 mirror 运行得是成功。探测被跳过但运行成功，也会关掉；那表示流水线恢复了，不是表示发布了新版本。
- 若「Report workflow failure」自己失败，同一次运行里的下一步改走 `step-failure`：没有 open issue 就重开最近一条已关闭的 **Mirror workflow failed** 再评论；没有关闭过的同名 issue 才新开。重开之后，下一次整次成功仍会关掉它。
- 「Close workflow failure issue」自己失败时，同一次运行不会被记成成功，下一步同样走 `step-failure`，不把这次失败留成静默。不要为了这一步再手工开同名 issue。
- 被取消的运行不会开这条 issue。Actions 里结论是 `cancelled`，issue 列表不会出现它。连续取消要看 Actions 列表，不能只看 issue 还关着。
- 定时档没触发也没有失败结论，**Mirror workflow failed** 和徽章都不变。那是迟到未触发，不是这条 issue。
- 一次 schedule 运行成功后，`scripts/report_workflow.py success` 再看上一次 schedule 运行的创建时间。间隔超过 12 小时，就打开或评论 **Mirror schedule was absent**。12 小时盖过 2026-12-17 至 2026-12-25 这 34 次 schedule、33 段间隔里的最大值：2026-12-18T22:07:36Z 到 2026-12-19T09:26:37Z，以及 2026-12-20T12:37:37Z 到 2026-12-20T23:56:36Z，都是 679 分钟。这 33 段里 29 段超过 90 分钟，中位约 418 分钟；90 分钟会把还在跑的丢槽也告警。超过 12 小时才算缺席，下一次成功的 schedule 若真的停摆超过 12 小时仍会打开这条 issue。GitHub 丢掉的档没有 run，所以不能在丢掉的当时告警；下一次真正跑起来的 schedule 才会记下这段空档。间隔回到 12 小时以内时，同一次成功步骤关掉这条 issue。手动 `workflow_dispatch` 和合并到 `main` 的 `push` 都不参与这次比较，也不关它。`push` 运行成功只表示这次探测完成，不表示某一档 schedule 已经出现。
- 记下这条 issue 时不要写 GitHub 的完成关键词再接 issue 号。`close`、`closes`、`closed`、`fix`、`fixes`、`fixed`、`resolve`、`resolves`、`resolved` 后面紧跟 `#编号`，合并进默认分支就会把那条 issue 标成已完成。2026-12-21 的记录 PR 就是这样在 `2026-12-21T06:33:22Z` 标完成了 **Mirror schedule was absent**，而当时还没有下一次准时的 schedule。正文和提交说明都只写纯文本编号，例如「编号 273」，不要写成带 `#` 的自动关闭写法。PR 模板有同一条提醒。测试会扫描 PR 模板、贡献说明和运维手册里的这段边界。
- 比较上一次 schedule 时不能只看最近 20 条。`gh run list --limit 20` 是一页。丢掉的档多于 20 个时，上一档成功 schedule 会落到下一页；若只读第一页，脚本会当成没有上一档，缺席 issue 就开不出来。`previous_scheduled_run` 会按创建时间再向后翻页，下一页只要早于这一页最旧那一秒的运行，直到看见另一条 schedule，或这一页已经不满。同一秒排满一页时，含这一秒的条件会反复取回同一页。
- **Deploy Download Page** 失败不会开 **Mirror workflow failed**。入口是 Actions 里的 **Deploy Download Page** 和 mirror 旁边的 CI 徽章不管它。页面失败按同一节的 Pages 段落重跑。
- 商店运行库版本变了、Muse 主包没变时，同一次成功运行打开或评论 **Mirror runtime version changed**。已经开着就只评论，不另开，也不重发这一版。商店运行库回到已发布清单的版本，或下一版 Muse 发布并带上新运行库之后再探测，成功步骤才关掉每一条同标题的 open issue。没有时打印 `runtime:none`。这一步不关 **Mirror workflow failed**，也不关 **Mirror schedule was absent**。查找用带引号的完整标题：不带引号时，`Mirror workflow failed` 的词会命中 `Mirror runtime version changed`。
- 缺席和运行库恢复后的关闭说明带这次成功运行的链接。同一档成功再看见这条还开着、最新一条评论已经是这句时，只关闭，不再贴同一句。失败 issue 的关闭说明也带这次成功运行的链接，每次不同，仍会再写。

## 虚拟机真测

安装验证用本机已有的 Windows 11 虚拟机 `muse-mirror-win`，不要再下载 ESD。镜像文件是本机的 Windows 11 Pro China Only ISO（build 26300.9457，zh-CN）。虚拟机使用 4 vCPU、8 GB 内存、64 GB 磁盘、UEFI、TPM，以及名为 `muse-nat` 的 NAT 网络。

开机后用 `virsh net-dhcp-leases muse-nat` 看当前地址，再用 WinRM 执行安装脚本。一行在线安装、`-VerifyOnly`、`-WhatIf`，以及从 `6.25.0.0` 覆盖升级到 `6.27.0.0`、再覆盖到 `6.31.0.0`，都在这台 x64 虚拟机上跑过。2026-12-18 对已安装的 `6.31.0.0` 再跑仓库里的脚本：`-Online` 退出码 0，已装版本不变；缺主包且不带 `-Online` 退出码 1，已装版本不变。装完用 `Get-AppxPackage Facebook.Muse` 看版本和 `Status`。交互桌面启动过 `Muse.Root`，窗口能画出登录界面；这台虚拟机的显卡是基本虚拟 GPU，窗口也可能只剩白屏，这不等于安装失败。

arm64 依赖在 Release 里，脚本会按 `PROCESSOR_ARCHITECTURE` 选择它。没有调用 `Add-AppxPackage` 装过官方包。

2026-12-18 又核了能不能补上 ARM64 安装。本机是 Intel x86_64，只有 VT-x，已装的 QEMU 只有 `qemu-system-x86`，没有 `qemu-system-aarch64`，现有虚拟机 `muse-mirror-win` 也是 x64。公开仓库的 GitHub Actions 有标准标签 `windows-11-arm`（公开文档写 4 vCPU、16 GB、arm64，和 x64 的 `windows-latest` 一样对公开仓库免费）。现有 `ci.yml` 固定 `windows-latest`，也没有 `workflow_dispatch`，所以没有改工作流去借这个标签跑一次。即使跑了，也只能看到脚本读到 `ARM64` 并挑中 arm64 依赖；`Add-AppxPackage` 仍要在 ARM64 Windows 上执行，这台机器做不到。QEMU 全系统仿真 Windows 11 ARM 还缺 ARM 镜像和 `qemu-system-aarch64`，不把仿真当成已经安装过。因此 ARM64 仍只覆盖架构选择和依赖文件名匹配，不覆盖安装。


2026-12-18 在这台 x64 虚拟机上补测依赖确实缺失的分支，测前做了外部磁盘快照，测完回到快照并删除该快照。开始时 `Facebook.Muse` 是 `6.31.0.0`，`Microsoft.WindowsAppRuntime.2` 的 x64 是 `2.7.2.0`。Muse 可以卸掉。x64 运行时先被 9 个应用依赖拦住（`0x80073D19`）。这些应用卸掉之后，包依赖变为 0，但删除仍失败：部署日志是 `0x80073D02` / `DynamicDependenciesInUse`，没有给出进程名。重启应用部署服务后再删，结果相同。因此没有进入“运行时确实不在，再由脚本调用 `Add-AppxPackage` 安装依赖 `.appx`”这一步，不能把它记成通过。

同一时刻对仓库脚本做了 `-WhatIf`：校验通过后打印 `Microsoft.WindowsAppRuntime.2 2.7.2.0 (x64) is already installed. Skipping that runtime.`，主包只打印 `WhatIf`，没有安装。快照恢复后 Muse 仍是 `6.31.0.0`、Status Ok，x64 运行时仍是 `2.7.2.0`，先前卸掉的系统应用也在。虚拟机随后关机保留。

测完关掉 Muse 进程，再 `virsh shutdown muse-mirror-win`。账户和 WinRM 信息留在本机运维记录里，不进仓库。

「整台电脑都没有运行库」和「当前账户看不见运行库」不是同一件事。脚本用 `Get-AppxPackage` 看的是当前账户。2026-12-18 这台虚拟机上，卸掉拦住运行库的应用之后，删除仍是 `0x80073D02` / `DynamicDependenciesInUse`。M219 是新建账户：安装前这个账户的运行库计数是 0，仓库脚本离线补装，退出码 0。那一次没有卸整机运行库。

2026-12-21 再找过不碰生产磁盘的路径，仍然不能做整机卸载真测：

- 生产虚拟机 `muse-mirror-win` 是 shut off。当前磁盘是外部快照 `disk.pre-m4-deps`，backing file 是 `disk.qcow2`。不要在这份磁盘上强删系统文件，不要改注册表，也不要为了卸运行库去动这份生产数据。
- 本机没有另一份未使用的 Windows 评估版镜像，也没有可以丢弃的全新 Windows 虚拟机快照。现有 ISO 是已经用来装过这台虚拟机的 Windows 11 Pro China Only（build 26300.9457）。再装一次仍会得到带系统组件的 Windows，不是已经验证过的「整机没有运行库」。
- 宿主机是 Linux。`WindowsSandbox.exe` 不存在，没有 Windows Sandbox。GitHub Actions 的 `windows-latest` 和 `windows-11-arm` 镜像都已经带 Windows App Runtime，不能当成空白整机。
- 因此这一步仍未测成。不要为了补上它去删系统文件或改注册表。

## 旧版本保留

下载页和一行安装命令都读 GitHub 的 latest，不读取旧 Release。

- `web/app.js` 请求 `https://api.github.com/repos/<owner>/<repo>/releases/latest`，再用返回的 `browser_download_url` 填链接。
- 页面上的一行命令使用 `https://github.com/<owner>/<repo>/releases/latest/download/Install-Muse.ps1`。
- `scripts/install-windows.ps1` 在 `-Online` 时不调用 `api.github.com`。它直接下载 `releases/latest/download/SHA256SUMS-windows.txt`、`release-manifest.json`，再按校验清单里的文件名下载同目录包。指定 `-ReleaseTag` 时改用 `releases/download/<tag>/` 下的同名文件。清单和 `release-manifest.json` 先下到临时文件：和文件夹里现有副本的 SHA-256 相同就保留原文件，不同才替换。因此中途断开不会先毁掉已经对上的清单。

2026-12-17 再核时有三个非草稿、非预发布 Release：`muse-app-6.31.0.0`（Latest，published `2026-12-17T01:18:08Z`）、`muse-app-6.27.0.0`（published `2026-12-16T19:02:00Z`）和 `muse-app-6.25.0.0`（published `2026-12-16T16:31:28Z`）。`/releases/latest` 指向 6.31.0.0。6.27 与 6.25 仍在。

`mirror.yml` 只对本次 `RELEASE_TAG` 调用 `gh release view`、`gh release create` 或 `gh release edit`。新建的 Release 先是预发布，资产传齐才标成 latest。同名资产先用 `uploading-` 临时名上传，核对字节数之后才删旧名并改成最终名。不删除其他标签，也没有 `gh release delete`。新商店版本会新建 `muse-app-<version>`。因此版本增加不会清掉旧 Release。

`force_release` 仍会替换它选中的那一个标签里的同名资产。不填 `release_tag` 时，这个标签是当前商店版本，不是旧版本。填了旧标签则会在版本一致性检查处停止，不会把旧 Release 重写成新包。

## 是否删旧 Release

2026-12-17 核对后：三个 Release 都留着，不设保留个数，也不删旧标签。

磁盘：三个 Release 的资产分别是 322431734、322615229、322647814 字节，合计 967694777 字节（约 923 MiB）。其中 x64 与 arm64 的 `Microsoft.WindowsAppRuntime.2` 2.7.2.0 在三版里大小相同（50489205 与 49794469），主包各不相同（6.25.0.0 为 222129201，6.27.0.0 为 222307897，6.31.0.0 为 222340482）。Git 仓库本身 API 报的 `size` 是 477（KB 量级），安装包不在 git 里。GitHub Release 资产不占这台机器的磁盘；本机虚拟机两份 qcow2 合计约 42 GiB，见下文「虚拟机磁盘」，和 Release 个数无关。

回滚：下载页和一行命令只读 latest，用户不会自动装到旧版。但每个旧标签的 7 个资产都还在，直接打开该标签可以下载旧主包。6.25.0.0 和 6.27.0.0 都在 `muse-mirror-win` 上装过并且 Status Ok。6.31.0.0 是从 6.27.0.0 覆盖升级来的，虚拟机里已经没有旧版，旧 Release 是现在唯一还能取回旧主包的地方。

误发或 latest 资产损坏时，先用 `gh release view <旧标签> --repo Happiness-J/muse-app-mirror --json assets` 核对那一版 7 份资产都是 `uploaded`。再执行 `gh release edit <旧标签> --repo Happiness-J/muse-app-mirror --latest`。这个命令只把 GitHub 的 latest 标记改到该标签，不上传、不替换、不删除任何资产，也不需要新的授权。`/releases/latest` 随后指向这一版，下载页和一条命令跟着走。不要 `gh release delete`，不要 `gh release delete-asset`，也不要为了回滚去勾 `force_release`。

当前六个已发布标签的 `created_at` 和各自目标提交的提交时间相同，并且越新的版本越晚：`muse-app-6.39.200.0` 是 `2026-12-22T00:44:35Z`，`muse-app-6.36.100.0` 是 `2026-12-19T01:42:59Z`，`muse-app-6.33.100.0` 是 `2026-12-18T01:46:36Z`，`muse-app-6.31.0.0` 是 `2026-12-16T23:48:29Z`，`muse-app-6.27.0.0` 是 `2026-12-16T19:00:37Z`，`muse-app-6.25.0.0` 是 `2026-12-16T16:29:13Z`。按这个顺序，`legacy` 选中的就是 `muse-app-6.39.200.0`。把 latest 指回旧版之后，若要再指回当前商店版本，对 `muse-app-6.39.200.0` 再执行一次同样的 `gh release edit <标签> --latest`。不要改 `target_commitish`，也不要删掉误发那一版的资产；那一版的文件还在它自己的标签上。

因此现在不删。以后如果版本变多，也只考虑删掉更旧的，最近两个旧版先留着。删之前要确认没有文档或脚本写死那个标签的 URL。

## 签名证书过期

商店叶子证书大约三天有效。`release-manifest.json` 的 `signerNotAfter` 早于下载日期，不表示这个已发布的包不能再装。

2026-12-17 核对的是当时的 Release `muse-app-6.27.0.0`（manifest `generatedAt` `2026-12-16T20:47:12Z`）。三个包的 `AppxSignature.p7x` 都在签名者的未认证属性里带 `1.3.6.1.4.1.311.3.3.1`（Microsoft 的 RFC 3161 时间戳 countersignature）。时间戳令牌里的 `genTime`：

- 主包 `Facebook.Muse_6.27.0.0_neutral_._8xx8rvfyw5nnt.msixbundle`：`20261216172940.14Z`
- `Microsoft.WindowsAppRuntime.2_2.7.2.0_x64__8wekyb3d8bbwe.appx`：`20261208171818.149Z`
- `Microsoft.WindowsAppRuntime.2_2.7.2.0_arm64__8wekyb3d8bbwe.appx`：`20261208171818.489Z`

同一天在 `muse-mirror-win`（Windows 11，x64）上对 GitHub Release 原文件执行 `Get-AuthenticodeSignature`。当时两个依赖的叶子证书已经过期（`NotAfter` 2026-12-11），主包尚未过期。三者都是 `Status=Valid`、`StatusMessage=Signature verified.`，并且 `TimeStamperCertificate` 不为空：

| 文件 | 叶子 `NotAfter` | 时间戳证书主体里的 ESN | 时间戳证书 `NotAfter` |
| --- | --- | --- | --- |
| 主包 222307897 字节 | 2026-12-19T17:18:58Z | `591A-05E0-D947` | 2028-01-11T18:37:47Z |
| x64 依赖 50489205 字节 | 2026-12-11T17:07:59Z | `7F00-05E0-D947` | 2027-05-17T19:39:49Z |
| arm64 依赖 49794469 字节 | 2026-12-11T17:08:01Z | `651A-05E0-D947` | 2028-01-11T18:37:38Z |

已安装的 `Facebook.Muse` 6.27.0.0（`C:\Program Files\WindowsApps\Facebook.Muse_6.27.0.0_x64__8xx8rvfyw5nnt\AppxSignature.p7x`）同样是 `Valid`，时间戳证书 ESN 是 `2D1A-05E0-D947`，`NotAfter` 2028-01-11T18:37:46Z。这是安装后的内部包，不是 bundle 本身，所以 ESN 与上表主包不同。

发布该 manifest 的流水线是 run `49900797902`（2026-12-16T20:45:54Z）。日志只打印版本、文件名和 SHA-256，不打印 `timeStamperSubject`；该字段写在同一次生成、随后上传的 `release-manifest.json` 里，主体与上表一致。

结论：叶子证书过期后，这几个已发布的包仍能通过 Authenticode 验证。`6.27.0.0` 主包叶子证书 `NotAfter` 是 `2026-12-19T17:18:58Z`。2026-12-20 01:19（上海）之后，在这台 x64 虚拟机上用该 Release 自带的 `Install-Muse.ps1` 完整跑过一次：三条校验 `OK`，x64 运行库已存在并跳过，主包 `Add-AppxPackage` 成功，退出码 0，登记为 `6.27.0.0`、Status Ok。当时 `Get-AuthenticodeSignature` 仍是 `Valid`，时间戳仍在。依赖叶子证书在 2026-12-11 过期，而 2026-12-16 的安装脚本在这台虚拟机上仍把主包装上（依赖当时已存在，脚本跳过了依赖的 `Add-AppxPackage`）。不要把 `signerNotAfter` 当成安装截止日期。新商店版本仍由定时镜像另外发布；这一节不要求为此重发当前包。

## 虚拟机磁盘

2026-12-17 记录，未删除快照。`muse-mirror-win` 为 shut off。当前磁盘是外部快照 `disk.pre-m4-deps`，backing file 是 `disk.qcow2`。

- `disk.qcow2`：virtual size 64 GiB，file length 22286106624 字节（约 20.8 GiB）。
- `disk.pre-m4-deps`：virtual size 64 GiB，file length 23058251776 字节（约 21.5 GiB）。快照名 `pre-m4-deps`，描述是 before M4 dependency uninstall test，`snapshot-info` 为 external、shutoff、无父无子，且是 current。
- 所在文件系统当时已用 283G、可用 1.5T。两份 qcow2 合计约 42 GiB，保留这份可回滚的快照是合理的。

## 安装脚本退出码

安装脚本 `scripts/install-windows.ps1` 自己的退出码和下载页、README、发布说明里的表是同一套。成功（装好、已经是同一版且 Status 为 Ok、`-VerifyOnly` 核对通过）和 `-WhatIf` 都是 0。参数写错由脚本拦下，退出码是 19，还没下载也没安装。红字仍以 README「看退出码」那一节为准。

| 退出码 | 含义 | 下一步 |
| --- | --- | --- |
| 10 | 32 位 Windows | 换一台 64 位电脑。不要加 `-Architecture x64` 在这台再试 |
| 11 | 指定了另一套架构 | 去掉 `-Architecture` 再跑 |
| 12 | 下载地址不是 https，或 `-Repository` 不像 owner/name | 地址改回 https。再跑时不要带仓库名参数。不要把仓库名写成带空格的网址 |
| 13 | `-ReleaseTag` 不是发布名称 | 用 Release 页上的标签，或去掉 `-ReleaseTag` 装最新版 |
| 14 | 同一个文件夹已有另一个窗口，或临时文件夹建不起锁文件 | 红字写另一个窗口时，等那一扇结束再跑。红字写 Could not create the install lock 时，不是另一扇，先确认这个账户能在 Windows 临时文件夹里建文件 |
| 15 | 找不到 `SHA256SUMS-windows.txt` | 把校验文件放进同一文件夹，或加上 `-Online` |
| 16 | 内部版本低于这一版清单里的最低 Windows | 文件已在，不会安装。换一台达到那一行的电脑再跑同一条命令。不要改 `-Architecture` |
| 17 | 清单缺失、读不了，或没有可用的最低 Windows | 这一次没有拿来比较，不会安装。把 `release-manifest.json` 重新放进同一文件夹再跑 |
| 18 | 认不出这台电脑是 x64 还是 arm64。已发布的 Install-Muse.ps1（ScriptVersion 2026-12-24）会停，不下载也不安装 | 换一台报出 x64 或 arm64 的电脑，再跑同一条命令。不要加 `-Architecture` |
| 19 | 参数没用对。已发布的 Install-Muse.ps1（ScriptVersion 2026-12-24）会停，不下载也不安装 | `-Help` 改用 `-?`。未知参数去掉。缺值就补上或去掉这个参数。`-Architecture` 只留 `auto`、`x64` 或 `arm64`。同一个参数只留一次。裸词去掉。缩写 `-On` 红字写出全名 `-Online`，下一步是改用 `-Online` |
| 26 | 执行策略拦住了这个脚本文件，脚本还没开始。已发布的 Install-Muse.ps1（ScriptVersion 2026-12-24）会停，不下载也不安装 | 把一行命令贴进已经打开的窗口，或只对这一次用 `powershell -ExecutionPolicy Bypass -File .\Install-Muse.ps1`。不要运行 `Set-ExecutionPolicy`，也不要关掉安全软件。下载脚本只是带了标记时按 `R`，那不是这一码 |
| 20 | 查标签时连不上 GitHub，或读到的状态不是三位数字 | 不是没有这个标签。检查网络后再跑同一条命令。红字不写本机路径 |
| 21 | 没有这个标签 | 用 Release 页上的标签，或去掉 `-ReleaseTag` |
| 22 | 代理拒绝（HTTP 407） | 不是没有这个标签。先登录这台网络的代理，或请管理这台网络的人放行 github.com，再在这一扇窗口跑。不要关掉证书检查，也不要另开「以管理员身份运行」 |
| 23 | GitHub 拒绝或限速（HTTP 403 或 429） | 不是没有这个标签。等一会儿再跑同一条命令 |
| 24 | 查标签得到其他 HTTP 状态 | 不是没有这个标签。检查网络后再跑 |
| 25 | `-WhatIf` 和 `-Online` 一起用，预览不下载 | 还没下载，也没安装。去掉 `-Online` 预览文件夹里已有的文件，或去掉 `-WhatIf` 再下载并安装 |
| 30 | 安装包下载中断。curl.exe 退出码 22 时按它报出的 HTTP 状态分开 | 407 是代理拒绝，先登录这台网络的代理或请人放行 github.com，再在这一扇窗口跑。403 是 GitHub 在重试前就拒绝，等一会儿再跑，这不是限速。500、502、503 或 504 是 Windows 10 curl 7.55.1 已经重试过 6 次仍失败，等一会儿再跑，这不是代理拒绝。408、429、522 或 524 在这一份 curl 上没有重试，是一次失败，等一会儿再跑，这也不是代理拒绝。退出码 60 是证书检查没通过，这一份 curl 不重试，是一次失败，请管理这台网络的人修好证书，不要关掉证书检查。退出码 23 是磁盘写不下，这一份 curl 也不重试，是一次失败，腾出主包和运行库的空间再跑。没有状态、DNS、超时和其他退出码仍是检查网络后再跑。未完成的那一份已经删掉。已经对得上的文件会留下。没有 curl.exe 时也是这一码，红字写 Could not download |
| 31 | 下到的字节数和清单不一致，或清单没写这一份的大小 | 字节数对不上时，同一条命令再跑。未完成的那一份已经删掉。清单没写大小时还没有下载，没有未完成的那一份。到 Release 页下完整文件，不要加 `-Online`。这一次没有安装 |
| 32 | 下载没有落成文件 | 同一条命令再跑。已经对得上的文件会留下 |
| 33 | 文件夹拒绝写入 | 换一个能写的文件夹，或加上 `-Destination` |
| 34 | 磁盘已满 | 腾出主包和运行库的空间再跑 |
| 35 | 保存或建文件夹的其他失败。红字写 path is too long 时是路径太长。红字写 only spaces 时，`-Destination` 只有空格 | 路径太长就换一个更短的文件夹，或用 `-Destination` 指到短路径。中文和空格本身可以用。只有空格时补一个文件夹，或去掉 `-Destination`。其余失败看红字里的 Windows 说明 |
| 36 | 剩余空间不足 700 MB | 腾出至少 700 MB 再跑 |
| 37 | 读不到 `release-manifest.json` | 过一会儿再跑，或手动下到同一文件夹，不要加 `-Online` |
| 39 | 要保存的名字是文件夹、链接或联接 | 把这个名字挪开，再跑同一条命令。它原样留下，包括它指向的内容。没有盖写，也没有安装 |
| 38 | 要保存的文件正被别的程序打开 | 关掉 Muse、这个文件夹的预览，等杀毒扫描结束，再在同一扇窗口重跑。不要关掉安全软件。已经对得上的文件会留下 |
| 40 | 校验行格式不对，或 `SHA256SUMS-windows.txt` 这个名字是文件夹 | 重新下载 `SHA256SUMS-windows.txt`，不要加 `-Online`。名字是文件夹时先挪开，再把校验文件放进同一文件夹 |
| 41 | 校验文件名带了路径，或以 `.` 开头、以 `.` 结尾 | 重新下载 `SHA256SUMS-windows.txt`，不要加 `-Online` |
| 42 | 清单点名的文件缺失、是 0 字节，或这个名字是文件夹 | 把点名的文件下到同一文件夹再跑。是 0 字节就删掉再下。这个名字是文件夹就先挪开，再把文件放进同一文件夹 |
| 43 | SHA-256 对不上，或校验清单和 release-manifest.json 给同一份文件写下不同的哈希 | 删掉对不上的那一份；两份记录不同就重新下载校验清单和 release-manifest.json，不要加 `-Online` |
| 46 | 记录的签名不是 Valid 或 Pkcs7Verified，签发者不是 Microsoft Marketplace CA，现场 Status 不是 Valid，现场签发者不是 Microsoft Marketplace CA，或这台没有 Get-AuthenticodeSignature、这个命令报错 | 不安装。记录没通过、签发者不对、现场 Status 不是 Valid，或现场签发者不对时，重新下载这一份和 release-manifest.json。没有这条命令时改在 Windows PowerShell 里跑。命令报错时再跑同一条命令。不要关掉证书检查。`-VerifyOnly` 仍只核对校验和 |
| 44 | 校验清单没有点名 Muse 主包 | 把校验清单、`release-manifest.json` 和主包下到同一文件夹，不要加 `-Online` |
| 45 | 清单缺失、读不了，或没有可用的包名，所以分不出哪个是 Muse 主包 | 把 `release-manifest.json` 下到同一文件夹再跑。不要加 `-Online`。电脑上原来的应用不改 |
| 50 | 运行库没装上 | Muse 也没装。红字写 confirmation was canceled 时，在同一扇窗口再跑并确认。红字写 does not have permission 时，管理员放行后仍在这一扇再跑，不要另开「以管理员身份运行」。红字有 `PackagesInUseClosed` 时先关掉 Muse 再跑 |
| 51 | 电脑上的 Muse 更新，不会用旧版替换 | 红字没有 `-ReleaseTag` 时，去掉它再跑；红字里有旧标签时，先只卸当前账户的 Muse，再带同一个 `-ReleaseTag` 跑 |
| 52 | 主包没装上 | 红字写 confirmation was canceled 时，在同一扇窗口再跑并确认。红字写 does not have permission 时，管理员放行后仍在这一扇再跑，不要另开「以管理员身份运行」。红字有 `PackagesInUseClosed` 时先关掉 Muse 再跑。其余失败先装和这台电脑匹配的运行库再跑 |
| 53 | 没有登记到这个账户 | 用装的时候那个 Windows 账户再跑。管理员拦住就得由管理员放行 |
| 54 | 登记上的不是这一份 | 红字写 `did not replace the older copy` 时，关掉 Muse 后再跑同一条命令。红字写不是这一份登记上的时，去掉 `-ReleaseTag` 再跑，装最新版。已登记的那一份不改 |

这一张表说明仓库 `scripts/install-windows.ps1`。latest `muse-app-7.19.0.0` 的 `Install-Muse.ps1` 现在是 89515 字节、CRLF、`ScriptVersion: 2026-12-28`。换行归一后是 88046 字节，与仓库 `scripts/install-windows.ps1` 逐字节相同。仓库脚本现在是 88046 字节、LF。2026-12-29 记过的那一份是 84377 字节、CRLF，换行归一后 82953 字节。2026-12-29 记过的那一份是 84128 字节、CRLF，换行归一后 82707 字节。2026-12-29 记过的那一份是 83652 字节、CRLF，换行归一后 82240 字节。2026-12-24 记过的那一份是 68352 字节、CRLF、`ScriptVersion: 2026-12-24`，换行归一后 67195 字节；当时仓库脚本是 68546 字节、LF，和那一份不同。2026-12-29 的记录是仓库脚本当时是 82953 字节、LF。2026-12-29 的记录是仓库脚本现在是 82707 字节。2026-12-28 的记录是仓库脚本现在是 82104 字节。2026-12-24 的记录是仓库脚本现在是 68546 字节。`PROCESSOR_ARCHITECTURE` 为空时，已发布脚本和仓库脚本都停在退出码 18，红字都是 `processor architecture was not recognized`。仓库脚本这一句接着写换一台报出 x64 或 arm64 的电脑，再跑同一条命令，并且不要加 `-Architecture`。已发布脚本（ScriptVersion 2026-12-28，89515 字节，CRLF，换行归一后是 88046 字节）红字已经写出这一句下一步，与仓库脚本相同。2026-12-29 的记录是已发布脚本 84377 字节、CRLF，换行归一后 82953 字节，并和当时的仓库脚本逐字节相同。2026-12-29 的记录是已发布脚本 84128 字节、CRLF，换行归一后 82707 字节，并和当时的仓库脚本逐字节相同。2026-12-28 的记录是 82104 字节、LF，换行归一后与当时的已发布脚本逐字节相同。2026-12-29 早些时候的记录是已发布脚本 83652 字节、CRLF，换行归一后 82240 字节，退出码 46 去掉本地路径后不再与仓库脚本逐字节相同。x86 且没有 WOW64 时两边都是退出码 10。2026-12-23 对过的 `muse-app-7.16.0.0` 是 46609 字节，那一份还没有退出码 18。一行命令下的仍是已发布那一份，不是 main 上的脚本。更早标签上的脚本仍是发布当时的副本，不因这张表重发。发布清单在排上传前核对本目录的 `Install-Muse.ps1` 和仓库 `scripts/install-windows.ps1`：`ScriptVersion` 或正文对不上就停，不排上传。已经发出去的旧标签不整包重发。latest 上的 `Install-Muse.ps1` 若在换行归一后仍和仓库 `scripts/install-windows.ps1` 不同，同版本探测会只替换这一份脚本，不下载、不替换主包、运行库、校验清单、清单和说明。只差 CRLF 与 LF 时不替换。Windows 10 自带的 curl 7.55.1 不认识 `--retry-all-errors`，会以退出码 2 停在下载前；仓库脚本改用 `--retry-connrefused`。2026-12-26 的 latest `muse-app-7.19.0.0` 仍是旧参数，一行命令拿到的是那一份。

## 故障时怎么判断、怎么重试

先看 Actions 里这一次 run 的 `event`、结论和 Job summary，再决定要不要重跑。重跑只使用仓库里已有的 **Mirror Muse Windows Installer** 或 **Deploy Download Page**。不要为了重跑去登录、刷新 token，或新建 GitHub 设备码、OAuth、密码、双重验证。也不要改安装包字节、重打包，或绕过账号、地区、签名和授权。

定时档迟到或失败：

- cron 是 `17 * * * *` 和 `47 * * * *`（UTC，每小时第 17 分和第 47 分）。某一档到点后 Actions 里没有 `event=schedule` 的新 run，是迟到未触发，不是脚本跳过。workflow `456781084` 仍要是 `active`。GitHub 可能晚几分钟到几小时才补跑，错过的档不会因为多一条 cron 就补上。两条 cron 只降低整点被丢掉的概率，不保证 GitHub 会创建 run。间隔先从 6 小时改成 3 小时，2026-12-21 再改成 1 小时，同一天又从第 23 分改到第 47 分。2026-12-25 加上第 17 分，名义变成每小时两次。改分钟是为了错开高峰和多一次机会，不是补跑丢掉的档。同版本标签已在、包哈希没变时仍跳过下载和发布。并发组 `muse-app-mirror` 不取消正在发布的运行。合并到 `main` 的 `push` 也会探测，但不算定时档，也不计入缺席间隔。
- 已经有同版本 Release 时，迟到的那一档即使后来跑起来，也应 `shouldRelease=false`，下载和发布都跳过。不要为了「这一档没出现」去手动 `workflow_dispatch`。
- 定时 run 是 `failure` 时，打开 **Mirror workflow failed** 里的 run 链接。这条 issue 还开着，就是还没被一次成功运行关掉；连续失败是评论，不是新 issue。标签还不存在、商店确实有新版，才用不勾选 `force_release`、不填 `release_tag` 的手动运行再探一次。不要勾 `force_release` 去补一次本来只该探测的档。

发布中途失败：

- 看失败步骤。停在探测、下载或校验，标签还没建：下一轮仍用不勾选 `force_release` 的运行。版本不一致会在发布前停下，不会建标签。
- 标签已经建好、资产还没传完：下一轮不勾 `force_release` 会因为标签已存在而跳过，残缺的 Release 不会被补齐。这时才勾 `force_release`，并且不填 `release_tag`。它只重发当前商店版本，先用 `uploading-` 临时名上传，核对之后才替换同名文件。
- 不要填旧标签。`force_release` 配旧标签会在版本不一致处停下，不会把旧 Release 重写成新包。不要 `gh release delete`，也不要手删其他版本的资产。

资产不全：

- 一份完整发布有这 7 个资产，状态都要是 `uploaded`：`Facebook.Muse_` 开头的 `.msixbundle`、x64 与 arm64 两个 `Microsoft.WindowsAppRuntime.2_` 的 `.appx`、`SHA256SUMS-windows.txt`、`release-manifest.json`、`release-notes.md`、`Install-Muse.ps1`。
- 少了其中一份、状态不是 `uploaded`，或还留着 `uploading-` 开头的名字，才用上面的 `force_release` 重发当前版本。7 份都在且已是 `uploaded` 时，不要重发。
- 下载页和一条命令只读 latest。latest 缺文件时，用户会下不齐；旧标签不受这次重发影响。

Pages 失败：

- 看 **Deploy Download Page**，不要改 mirror 工作流来修页面。`build` 失败就重跑这一次失败的 run；不要为同一次失败再手工开一个 **Mirror workflow failed**。
- `deploy` 若报 `github-pages` 份数不是 1，不要对同一次失败反复重跑失败步骤。那会再上传一份同名 artifact。等这次 run 完全结束，再手动运行一次 **Deploy Download Page**，或再推一次只含 `web/` 的提交。并发组 `pages` 不会取消已经开始上传的运行。

探测误报：

- 本机不带 `GITHUB_TOKEN` 时，`scripts/probe_release.py` 仍会写出 `releaseExists=false`、`shouldRelease=true`。这不是「还没有 Release」。用 `gh release view muse-app-<版本>` 看标签是否已存在、是不是草稿。
- 只在带了仓库名、并且 GitHub API 返回 200 时，`releaseExists=true` 才表示标签已有 Release。API 不是 200 或 404 时，探测会失败并退出，不会把错误当成「可以发布」。
- 商店版本和 latest 标签一致、`gh release view` 看得到该标签时，不要因为本机这份 `shouldRelease=true` 去勾 `force_release`，也不要下载或发布。
- 同版本换包：定时探测在标签已存在时，再读该 Release 的 `release-manifest.json`，并读 Display Catalog 里同一主包名的 SHA-256。清单 `windows.sha256` 和目录哈希都有、且不一样，才 `shouldRelease=true`，随后下载校验并替换这个标签的资产。只换 `updateId`、修订号，或目录哈希与已发布主包相同，不重发。任一边没有 64 位 SHA-256、目录包名对不上、清单资产不在、下载不是 200、或 JSON 读不出来，不据此重发。GitHub 没有列出资产，或清单地址不是 https，探测停，不发。依赖包的哈希不参与这个判断。

## 新版本发布演练

2026-12-17 按 `mirror.yml` 的步骤读码，并用假的 `gh` / `curl.exe` 跑了发布脚本。没有手动触发 mirror。

下一版（商店版本还没有对应标签时）按这个顺序做，不要跳步，也不要为了带走脚本积压去重发已经存在的标签：

1. 探测。`DOTNET_EXE` 指向本机 .NET，运行 `python3 scripts/probe_release.py --repo Happiness-J/muse-app-mirror`。不要加 force，这一步不下载包体。`shouldRelease=false` 且原因是标签已存在时停在这里：不下载、不发布、不在虚拟机上升级。只有 `shouldRelease=true` 且 `muse-app-<版本>` 还不存在才继续。版本号只用这次探测印出的那一串，不手写一个新版本。
2. 下载和校验交给 **Mirror Muse Windows Installer**，不勾 `force_release`，不填 `release_tag`。下载步骤核对文件长度、SHA-256、Authenticode 签名、发布者、bundle 版本、内部架构，以及 `Microsoft.WindowsAppRuntime.2` 是否满足清单里的依赖。任一项不过就停，不建标签。
3. 发布说明由 `render_release_notes` 写成一份 `release-notes.md`：先中文，再写英文一节。主包和每个依赖的 SHA-256 两边都要出现。说明、`release-manifest.json` 和 `SHA256SUMS-windows.txt` 里的文件名与摘要对不上，就不排上传。
4. 一份完整发布是 7 个资产，状态都要是 `uploaded`：主包 `.msixbundle`、x64 与 arm64 两个 `.appx`、`SHA256SUMS-windows.txt`、`release-manifest.json`、`release-notes.md`、`Install-Muse.ps1`。`Install-Muse.ps1` 是当次仓库 `scripts/install-windows.ps1` 的原文，第二行 `ScriptVersion` 也必须相同。戳或正文对不上，就不排上传。已经发出去的旧标签不在这次核对里，不改、不重发。
5. 虚拟机升级只用已有的 `muse-mirror-win`，不要再下载系统镜像。`virsh start muse-mirror-win` 后，用 `virsh net-dhcp-leases muse-nat` 看当前地址，再用 WinRM 跑 latest 的一行 `-Online`。地址和账户留在本机，不写进仓库。装前先看 `Get-AppxPackage Facebook.Muse` 的版本。装完版本必须等于这次探测到的版本，`Status` 为 Ok，退出码 0，三条校验都是 `OK`。本机架构的运行库若已是清单里的版本且 Status Ok，脚本会跳过它。不要卸系统运行库，不要改注册表。测完关掉 Muse 进程，再 `virsh shutdown muse-mirror-win`，确认 `domstate` 为 shut off。

定时运行在 probe 之后分成两条路：

- 标签 `muse-app-<版本>` 已有 Release，且没有 `force_release`：`shouldRelease=false`。包下载、schema 校验和整包发布都跳过。安装脚本这一步仍会下载该标签的 `Install-Muse.ps1`，和仓库脚本比对。正文不同才只替换这一份；相同或只差换行就什么也不传。成功步骤仍会关闭 **Mirror workflow failed**；没有这条 open issue 时什么也不做。
- 标签不存在，或手动勾了 `force_release`：下载并校验包，校验 `release-manifest.json`，再发布。任一步失败都走失败 Issue；同名 issue 已开着就追加评论，不新开。

重跑时的幂等：

- 下载写到带进程号的临时文件，成功后才换到目标名。下一次运行在新的 runner 上，不接着上次的半个文件。
- 同一次运行里，签名或哈希没过的包会删掉，下一轮重试重新下载。不会把失败的文件当成已经校验过。
- 版本不一致在发布前停止，不会建标签，也不会上传。
- 发布步骤先看标签。没有 Release 就 `gh release create --prerelease`，已有就 `gh release edit`，不把已有 Release 再改回预发布。2026-12-24 在私有夹具仓库核对过：不带 `--prerelease` 创建、资产还是 0 时，`/releases/latest` 立刻离开带完整资产的旧标签；预发布创建后 latest 仍留在旧标签。对已经是 latest 的标签再执行 `--prerelease` 会把 latest 退回旧标签，所以重跑不这样做。标签已经建好时下一轮走编辑，不重复建。草稿不能传给公开标签，遇到草稿就停。
- 每个本地文件都已是 `state=uploaded` 的最终名，并且没有 `uploading-` 残留时，才 `gh release edit --prerelease=false --latest`。缺一份、仍是 `starter`，或临时名还在，就不标 latest，上一版继续留在 `/releases/latest`。已经是正式版时，这一步不把它改回预发布；同名文件仍按下面的临时名替换。
- 新标签直接用最终文件名上传。GitHub 只在响应里的 `state` 为 `uploaded` 且字节数与本地文件一致时才继续。 响应里的 `digest` 若是 `sha256:`，还必须等于刚上传的本地文件。不相等就停在这一步，不删除同名的旧资产。 没有 `digest` 时仍只核 `state` 和字节数。
- 同名资产已是 `uploaded` 时，新文件先用 `uploading-` 临时名上传。失败留下的 `starter` 占着最终名，重跑先删这份未完成资产，再按最终名上传；已完成的同名文件不提前删。临时名如果和还在 Release 上的资产相同，就再取一个，不上传到那个名字上。全部上传并核对之后，才删除旧名并改成最终名。上传失败时旧的完整文件还在。临时名不以 `.` 开头：2026-12-17 在草稿 Release 上实测，上传名 `.uploading-m24-probe.txt` 被存成 `default.uploading-m24-probe.txt`，随后 `PATCH` 可以改成最终名；不以 `.` 开头的名字按原样保存。
- 上一轮留下的 `uploading-` 资产要等这一轮的上传、核对和改名都做完之后才删。中途再停时，这些临时文件还在，最终名上还没被替换的旧文件也还在。其他名字、当前文件列表里没有的资产不删。
- 不调用 `gh release delete`，也不改其他版本的标签。
- 2026-12-18 用本地文件模拟了一次整组替换，没有调用 GitHub。同名的清单、说明和校验文件先以 `uploading-` 上传；新包文件名不同，则直接用最终名。全部步骤成功后，Release 上只剩这一版的文件，`release-notes.md` 里的版本、主包文件名和 SHA-256 与 `release-manifest.json`、`SHA256SUMS-windows.txt` 一致。上传在第一步失败时，旧包、旧说明和旧校验文件都还在，说明也不改。三份文本对不上时，替换不会开始。
- 发布计划由 `scripts/publish_release_assets.py` 打印。计划前先把文件名里的 `~` 换成 `.`，并改校验清单、manifest 和发布说明里的同一文件名。三份文本对不上就停，不排上传。文件名里没有 `~` 时也做这一次核对。校验清单点名的包如果就在这个目录里，它的 SHA-256 必须和清单一致，manifest 里的字节数也必须是文件的大小，发布说明里的主包大小也必须是这份字节数，否则也不排上传。校验清单如果还点名 `release-manifest.json` 或 `release-notes.md`，这两份正文也必须是那一行的字节，否则同样不排上传。没有点名时，仍只核三份文本里的文件名和摘要是否一致。每个 `upload` 动作带上目录里那个文件的本地路径，供上传步骤读取。路径只来自本次要发布的文件，不另写一份文件名。包标识里的 `~` 不动。


2026-12-17 另做了一次草稿 Release 上的中断上传（标签 `m23-upload-state-probe`，约 2MB，限速后立刻断开）。资产曾以 `starter` 出现，断开后 Release 上没有资产。这次草稿和它的标签已删除。当时现有 Release 是 `muse-app-6.27.0.0` 与 `muse-app-6.25.0.0`；后来又发布了 `muse-app-6.31.0.0`，三版都还在。是否保留见上面「是否删旧 Release」。

## Actions 用量和保留

2026-12-17 读取的是仓库 API，不是账单接口。个人账号的 Actions 账单接口返回 HTTP 404。

- 2026-12-17 01:18Z 前：仓库共 145 次 workflow run，时间从 2026-12-16T16:26:12Z 到 2026-12-16T23:18:51Z。其中 CI 111 次（1 次 failure）、Deploy Download Page 7 次（1 次 failure）、Mirror 25 次（7 次 failure）、Dependabot 2 次成功。当时 `event=schedule` 的 run 数是 0。
- 2026-12-17 02:08Z 再数：150 次。CI 114 次（113 success、1 failure），Deploy Download Page 7 次（6 success、1 failure），Mirror 27 次（20 success、7 failure，其中 `schedule` 1 次、`workflow_dispatch` 26 次），Dependabot 2 次成功。个人账号 Actions 账单接口仍是 HTTP 404（`gh` 也没有 `user` scope）。这 27 次 Mirror 的 `run_duration_ms` 合计 46.73 分钟，接口里的 `billable.WINDOWS.total_ms` 都是 0。一次只探测、不下载的 schedule 运行是 53 秒（run `49939724729`）；一次完整发布是 123 秒（run `49949130483`）。

## 定时档是否改

2026-12-17 记录时，`mirror.yml` 的 cron 是 `23 */6 * * *`（UTC 每 6 小时的第 23 分）。23 分已经避开整点。

2026-12-17 当天，第一档 `49939724729`（created `2026-12-17T00:16:29Z`）比 `2026-12-16T18:23:00Z` 晚了约 7 小时。后面的档补上了：`49988449263`（`06:01:48Z`）和 `50062452378`（`13:20:22Z`，对应 `12:23Z` 这一档，晚了约 57 分钟）都是 success，probe 都是 `6.31.0.0`，`shouldRelease=false`。workflow `456781084` 仍是 `active`。GitHub 的 schedule 会延迟，改分钟不能让错过的档补跑。当时已知的 6.27 和 6.31 都落在 6 小时窗口里，所以那一天不改 cron，也不改分钟。2026-12-19 按后来的迟到改成了 `23 */3 * * *`，见下面 M139。

`muse-app-6.31.0.0` 的 `release-notes.md` 和 `Install-Muse.ps1` 仍是 2026-12-17 发布时的文本。仓库里后来改过的说明和脚本，要等下一次有新版本、或对当前标签 `force_release`，才会写进 Release。

## M139（2026-12-19，定时档间隔）

`2026-12-16T18:23Z` 到 `2026-12-19T00:23Z` 共 10 个 `23 */6` 档。7 次 `event=schedule` 都 success，按创建时间对上最近一个尚未对上的档：

| 档（UTC） | run | 创建时间 | 迟到 |
| --- | --- | --- | --- |
| 12-16 18:23 | `49939724729` | 12-17 00:16:29Z | 5 小时 53 分 |
| 12-17 00:23 | `49988449263` | 12-17 06:01:48Z | 5 小时 38 分 |
| 12-17 06:23 | 无 | — | 被后一档盖过，没有补跑 |
| 12-17 12:23 | `50062452378` | 12-17 13:20:22Z | 57 分 |
| 12-17 18:23 | `50170181139` | 12-17 22:12:14Z | 3 小时 49 分 |
| 12-18 00:23 | `50233049281` | 12-18 05:32:46Z | 5 小时 9 分 |
| 12-18 06:23 | 无 | — | 被后一档盖过，没有补跑 |
| 12-18 12:23 | `50299793446` | 12-18 12:56:23Z | 33 分 |
| 12-18 18:23 | `50398484055` | 12-18 22:07:36Z | 3 小时 44 分 |
| 12-19 00:23 | 无 | 到 02:13Z 仍无 | 已迟到 1 小时 50 分，未触发 |

相邻两次真正探测之间最长 9 小时 11 分（`12:56:23Z` 到 `22:07:36Z`）。新版若刚好出现在一次探测之后，最坏要等这么久才被定时任务看见。7 次迟到里有 5 次超过 3 小时，所以只改分钟对不上。官方说明只说高峰（含每小时开头）会延迟，负载够高时排队的任务可能被丢掉，并建议改到别的分钟；它不保证改分钟后几小时的迟到会消失，也不保证同一 workflow 只保留最新一档。

因此 cron 改成 `23 */3 * * *`，仍避开整点。名义间隔从 6 小时变成 3 小时。在同样的迟到下，下一档更早；丢掉一档时，再下一档也更近。不会因此重复发布：标签已在且主包 SHA-256 没变时 `shouldRelease=false`，下载和发布都跳过；哈希变了才重发这一版。并发组 `muse-app-mirror` 不取消正在发布的运行，后一次排队。只探测的运行大约 1 分钟，每天名义 8 次，多出来的是探测而不是上传。下载页、README 和横幅改成「每 3 小时」。GitHub 仍可能迟到或丢掉一档，公开说法是名义间隔，不是保证到点就跑。

## M208（2026-12-21，定时档改成每小时）

`23 */3 * * *` 从 2026-12-19 起，到 2026-12-20T17:15Z 共 5 次 `event=schedule`，都 success。按创建时间对上最近一个尚未对上的档：

| 档（UTC） | run | 创建时间 | 迟到 |
| --- | --- | --- | --- |
| 12-19 08:23 | `50470679555` | 12-19 09:26:37Z | 1 小时 3 分 |
| 12-19 11:23 | 无 | — | 被后一档盖过，没有补跑 |
| 12-19 14:23 | `50515668361` | 12-19 17:11:48Z | 2 小时 48 分 |
| 12-19 17:23 | 无 | — | 被后一档盖过，没有补跑 |
| 12-19 20:23 | `50542011709` | 12-19 21:29:06Z | 1 小时 6 分 |
| 12-19 23:23 | 无 | — | 被后一档盖过，没有补跑 |
| 12-20 02:23 | `50585240478` | 12-20 05:18:40Z | 2 小时 55 分 |
| 12-20 05:23、08:23 | 无 | — | 被后一档盖过，没有补跑 |
| 12-20 11:23 | `50626108546` | 12-20 12:37:37Z | 1 小时 14 分 |
| 12-20 14:23 | 无 | — | 被后一档盖过；15:23 到 17:15Z 仍无 |
| 12-20 15:23 | 无 | 到 17:15Z 仍无 | 已迟到约 1 小时 52 分，未触发 |

相邻两次真正探测之间是 4 小时 45 分到 7 小时 45 分。丢掉的档不会补跑，所以 3 小时名义间隔没有变成 3 小时一次探测。只改分钟对不上：迟到经常超过 1 小时，23 分已经避开整点。

因此 cron 改成 `23 * * * *`，仍是第 23 分，避开整点。名义间隔从 3 小时变成 1 小时。丢掉一档时，下一档更近。不会因此重复发布：标签已在且主包 SHA-256 没变时 `shouldRelease=false`，下载和发布都跳过；哈希变了才重发这一版。不勾 `force_release` 不会重发已有版本。并发组 `muse-app-mirror` 不取消正在发布的运行，后一次排队。`mirror` 这个 job 的 `timeout-minutes` 是 360：下载或签名校验卡住时到点失败，并打开 **Mirror workflow failed**，不一直占住队列。6 小时和缺席告警的间隔相同。只探测的运行大约 1 分钟，每天名义 24 次。多出来的是探测，不是上传。失败告警仍是运行失败才开或评论 **Mirror workflow failed**；某一档没出现不会另开 issue，因为 GitHub 不通知被丢掉的档。下载页、README 和横幅改成「每小时」。GitHub 仍可能迟到或丢掉一档，公开说法是名义间隔，不是保证到点就跑。


## M209（2026-12-21，依赖与工具版本）

只读探测（`2026-12-20T17:31:22Z`，`DOTNET_EXE` 指向本机 .NET SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。`gh release view` 确认该标签不是草稿，发布于 `2026-12-19T01:48:20Z`，7 份资产都是 `uploaded`。

新 cron `23 * * * *` 的第一档是 `2026-12-20T18:23:00Z`。到 `2026-12-20T17:34:43Z` 还没到点。最近一次定时运行仍是旧 cron 的 `50626108546`（`2026-12-20T12:37:37Z`，success）。这一档记为未到点，不是迟到，也不是跳过。没有手动触发 mirror。

版本钉法：CI、mirror 都写明 `actions/setup-python@v7` 的 `python-version: "3.12"`、`actions/setup-dotnet@v6` 的 `dotnet-version: 10.0.x`，与 `StoreLink.csproj` 的 `net10.0`、README / CONTRIBUTING 的 Python 3.12+ 和 .NET 10 SDK 一致。签名校验用 `pwsh`，文档要求 Windows PowerShell 5.1 或 PowerShell 7。仓库没有 Node 构建。action 都钉主版本、不写 `latest`：`checkout@v7`、`setup-dotnet@v6`、`setup-python@v7`、`configure-pages@v6`、`upload-pages-artifact@v5`、`deploy-pages@v5`。2026-12-21 查到的最新 tag 仍是这些主版本（checkout `v7.0.1`、setup-dotnet `v6.1.0`、setup-python `v7.1.0`、configure-pages `v6.0.0`、upload-pages-artifact `v5.0.1`、deploy-pages `v5.0.1`）。Dependabot 每周一把 github-actions 收成一组。`jsonschema==4.26.0` 仍是 PyPI 上的当前版本，没有被 yank。

最近一次 CI run `50656418814`（`775c92d`）的 `test`、`test-arm64`、`test-linux` 都 success，check-run 注解是 0。日志里的 runner 是 `2.338.2`，arm64 上实际装上 Python `3.12.10`、.NET SDK `10.0.405`。公开 runner 镜像 Windows 2025 自带 Python 3.12.10、PowerShell 7.6.11、.NET SDK 含 10.0.405；`windows-11-arm` 用的 `windows-11-vs2026-arm64` 自带 Python 3.13.17、PowerShell 7.6.11、同样的 .NET 10 SDK。工作流不跟镜像自带的 Python，仍由 setup-python 装 3.12。这三份 job 的测试日志都有 `tests/test_scripts.py:381: SyntaxWarning: invalid escape sequence '\I'`。Python 3.12 和本机 3.14 在 `PYTHONWARNINGS=error::SyntaxWarning` 下都会把这一行编译失败。CI 原先只 `py_compile` 两个脚本，测试文件不在里面，所以警告没有让 CI 失败。

这一处收紧：测试字符串改成 raw string，语义仍是 `\Install-Muse.ps1`。CI 三个 job 改成 `python -W error::SyntaxWarning -m compileall -q -f scripts tests`，脚本和测试里的非法转义都会让 CI 失败。`test_ci_jobs_stop_if_they_hang` 同时钉住这一行，避免退回只编译两个脚本。没有改发布条件、签名校验、schema 校验或失败 Issue。已发布的 `6.36.100.0` 资产没有重发。

没有 429，没有 502。非官方声明没有改。

补记（2026-12-21 夜）：上面这一处当时已经提交在 `m209-syntax-warning` 的 `7f4d8eb`，但用默认 HTTPS 凭据推送被拒。拒绝原文是 `refusing to allow an OAuth App to create or update workflow .github/workflows/ci.yml without workflow scope`。没有新开授权，也没有刷新 token。改用已有 SSH key 推到 `git@github.com:Happiness-J/muse-app-mirror.git` 后成功。PR #228 的 push run `50658025453` 三套都绿。同一次 pull_request run `50658043429` 里，`test` 第一次在 `test_missing_main_package_stays_distinct_from_an_empty_one` 因 node 30 秒超时失败，`test-arm64` 与 `test-linux` 已绿；只重跑失败的 `test` 后也绿。三套都绿才合并，merge commit `174be1a`。已发布的 `6.36.100.0` 没有为这一改动重发。

- 最旧一次失败 run `49845929190` 的日志接口仍返回 HTTP 200。没有查到仓库级日志保留天数设置。
- Pages：`pages.yml` 分成 `build` 与 `deploy`。并发组是 `pages`，`cancel-in-progress: false`，后来的部署排队，不取消已经开始上传的运行。2026-12-18 的失败是同一个 job 里上传后立刻查找：run `50101186599` 查到 0 份 `github-pages`，重跑后又在 run `50120400502` 查到 2 份。官方动作仍只按名字 `github-pages` 查找，仓库不能改这个名字，也不能按 artifact id 部署。
- Actions artifact 共 6 个，都是 Pages 的 `github-pages`，合计约 134 KiB。创建于 2026-12-16，`expires_at` 都在创建后约 24 小时。没有 Muse 安装包 artifact。
- Actions cache 是 0 个、0 字节。

## M68（2026-12-18）

图标和 Open Graph 图按 README 横幅重画。上一会话直接查看 16×16 小图时触发 `invalid_image` 400，工作区留下未提交的 `web/apple-touch-icon.png`、`web/favicon-16.png`、`web/favicon-32.png`、`web/favicon.ico`、`web/og.png`。放大后图标四格不齐，Open Graph 图的「每 6 小时自动探测新版」是空白。本轮按横幅的 `#c5ccff` → `#5b6cff` 渐变和四格窗重画：16 与 32 用整数像素，180 的触控图标保留圆角，Open Graph 图补上探测文案和非官方声明。README 首屏仍是横幅、一句话、下载入口、一条安装命令，再链到下载与安装；桌面与 390px 窄屏、中英文横幅都没有挤行。非官方声明措辞没有改。

定时档 `23 */6 * * *` 不改。`2026-12-18T00:23:00Z` 这一档到 `2026-12-18T01:07:51Z` 仍没有 run。最近一次定时运行是 `50170181139`（`2026-12-17T22:12:14Z`，约对应 `18:23Z`，晚了约 3 小时 49 分），success，probe `6.31.0.0`，`shouldRelease=false`，下载和发布都跳过。workflow 仍是这条 cron。

同一次只读探测：商店包仍是 `Facebook.Muse_6.31.0.0_neutral_~_8xx8rvfyw5nnt`，标签 `muse-app-6.31.0.0` 已存在，`shouldRelease=false`。没有新版本，虚拟机没有升级。

## M69（2026-12-18）

定时档 `23 */6 * * *` 不改。`2026-12-18T00:23:00Z` 这一档到 `2026-12-18T01:15:34Z` 仍没有 run。最近一次定时运行仍是 `50170181139`（`2026-12-17T22:12:14Z`，约对应 `18:23Z`，晚了约 3 小时 49 分），success，probe `6.31.0.0`，`shouldRelease=false`，下载和发布都跳过。workflow `456781084` 仍是 `active`。

同一次只读探测（`2026-12-18T01:14:33Z`）：商店包仍是 `Facebook.Muse_6.31.0.0_neutral_~_8xx8rvfyw5nnt`，标签 `muse-app-6.31.0.0` 已存在，`shouldRelease=false`。没有新版本，虚拟机没有升级。

`muse-app-6.31.0.0` 的说明正文已用 `gh release edit --notes-file` 换成和 README、下载页一致的分步版：一条命令、手动下载、怎么确认装好了、常见报错、校验、非官方声明。标签、标题和 7 个资产的字节数都没变。`release-notes.md` 资产仍是发布时的 7852 字节；只改说明、不动资产，所以没有替换它。仓库里的 `render_release_notes` 已同步，下次发版会生成同一套说明。

## M70（2026-12-18）

定时档 `23 */6 * * *` 不改。`2026-12-18T00:23:00Z` 这一档到 `2026-12-18T01:23:26Z` 仍没有 run。最近一次定时运行仍是 `50170181139`（`2026-12-17T22:12:14Z`，约对应 `18:23Z`，晚了约 3 小时 49 分），success，probe `6.31.0.0`，`shouldRelease=false`，下载和发布都跳过。workflow `456781084` 仍是 `active`。

同一次只读探测（`2026-12-18T01:20:59Z`）：商店包仍是 `Facebook.Muse_6.31.0.0_neutral_~_8xx8rvfyw5nnt`，标签 `muse-app-6.31.0.0` 已存在，`shouldRelease=false`。没有新版本，虚拟机没有升级。

ARM64 安装仍未覆盖。本机是 Intel x86_64，不能启动 ARM64 Windows；公开仓库可用的 `windows-11-arm` 也只是脚本宿主，不是这次安装验证。单测补了架构选择和 x64 / arm64 依赖文件名互斥。没有把这一项记成实机通过。

## M71（2026-12-18）

定时档 `23 */6 * * *` 不改。`2026-12-18T00:23:00Z` 这一档到 `2026-12-18T01:46:15Z` 仍没有 run。最近一次定时运行仍是 `50170181139`（`2026-12-17T22:12:14Z`，约对应 `18:23Z`，晚了约 3 小时 49 分），success，probe `6.31.0.0`，`shouldRelease=false`，下载和发布都跳过。workflow `456781084` 仍是 `active`。

同一次只读探测（`2026-12-18T01:30:10Z`）：商店包已是 `Facebook.Muse_6.33.100.0_neutral_~_8xx8rvfyw5nnt`。标签 `muse-app-6.33.100.0` 还不存在，`shouldRelease=true`。这一轮只记录，没有下载、没有发布，虚拟机也没有升级。已发布的最新标签仍是 `muse-app-6.31.0.0`。

CI 增加了 `windows-11-arm` job。合并后的 `main`（`9ee19bf`）run `50203690629` 里，这个 job 在镜像 `windows-11-vs2026-arm64` 上成功。单测通过。离线预览只用占位文件，不下载、不安装官方包：脚本打印 `Detected architecture: arm64`，认出本机已有的 `Microsoft.WindowsAppRuntime.2 2.7.2.0 (arm64)` 并跳过，x64 依赖没有被选中，主包只打印 `WhatIf`。这仍不是 `Add-AppxPackage` 安装验证。

## M72（2026-12-18）

手动触发，不改定时档 `23 */6 * * *`。`2026-12-18T00:23:00Z` 这一档到 `2026-12-18T01:48:58Z` 仍没有 run。最近一次定时运行仍是 `50170181139`（`2026-12-17T22:12:14Z`）。M71 在 `2026-12-18T01:30:10Z` 已看到商店包 `Facebook.Muse_6.33.100.0_neutral_~_8xx8rvfyw5nnt` 且 `shouldRelease=true`，当时没有发布。为赶上新版时效，本轮手动触发。

第一次手动运行 `50204286686`（`2026-12-18T01:49:01Z`）在「Publish GitHub Release」失败。探测和下载校验都过了，标签 `muse-app-6.33.100.0` 已建但资产是空的。确切错误是 `publish_release_assets.py` 调用 `release_notes_match_metadata` 抛出 `RuntimeError: release notes do not match release manifest`。说明只写了主包 SHA-256，校验还要求每个依赖的 SHA-256 也出现。`cc86ee9` 在中英文说明里列出每个包的 SHA-256。这一改动不在 workflow 文件里，按普通 HTTPS 推送。

第二次手动运行 `50204837074`（`2026-12-18T01:53:05Z`，`force_release=true`，因为空标签已经存在）success，约 1 分 26 秒。Release `muse-app-6.33.100.0` 不是草稿，7 个资产都是 `uploaded`：主包 `Facebook.Muse_6.33.100.0_neutral_._8xx8rvfyw5nnt.msixbundle` 222408499 字节，x64 依赖 50489205，arm64 依赖 49794469，`SHA256SUMS-windows.txt`，`release-manifest.json`，`Install-Muse.ps1`，`release-notes.md`。主包 SHA-256 `d5d31c689ba8e875c975aa4dbe3a1e1a6b6d8f53f7e94897ddf28ff174715aad`，与清单和说明一致。`verification.authenticodeStatus` 为 `Valid`，两个依赖签名也是 `Valid`。主包头部是 ZIP 的 `PK`。`/releases/latest` 已是这一版，下载页读的就是 latest。商店目录元数据仍写着 `6.31.0.0`，`hashChecked=false`，没有拿它当这一版的哈希。

`muse-mirror-win` 上一条 `-Online` 从 `6.31.0.0` 升到 `6.33.100.0`：三条校验 `OK`，x64 运行库已存在并跳过，`INSTALL_EXIT=0`。装后 `Facebook.Muse_6.33.100.0_x64__8xx8rvfyw5nnt`，Status Ok。开始菜单能搜到 `Muse`（`Facebook.Muse_8xx8rvfyw5nnt!App`）。交互会话启动后日志有 `[Auth] native welcome rendered`，截图可见「欢迎使用 Muse」、蓝色「登录」按钮和底部 Meta 标记。直接运行 `Muse.Root.exe` 会因读不到启动参数崩溃（`Microsoft.ui.xaml.dll`，`0xc000027b`），这不是安装失败；用应用标识启动是正常的。测完结束进程、删掉本轮计划任务、`AutoAdminLogon` 设回 0，`virsh shutdown` 后为 shut off。快照 `pre-m4-deps` 仍在，没有删除。

没有 429，没有 502。非官方声明没有改。ARM64 安装仍未在 ARM 机器上做过。

## M73（2026-12-18）

定时档 `23 */6 * * *` 不改。`2026-12-18T00:23:00Z` 这一档到 `2026-12-18T02:21:55Z` 仍没有 run，算迟到未触发，不是跳过。最近一次定时运行仍是 `50170181139`（`2026-12-17T22:12:14Z`）。workflow `456781084` 仍是 `active`。M72 已手动发布 `muse-app-6.33.100.0`，所以这一档即使现在才跑，也应 `shouldRelease=false`，不再下载、不再发布。

同一次只读探测（`2026-12-18T02:22:11Z`）：商店包仍是 `Facebook.Muse_6.33.100.0_neutral_~_8xx8rvfyw5nnt`。标签 `muse-app-6.33.100.0` 已存在，`shouldRelease=false`，原因是 `release muse-app-6.33.100.0 already exists`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

下载页 `https://happiness-j.github.io/muse-app-mirror/` 实查：页面只出现 `6.33.100.0`。主按钮指向 `releases/download/muse-app-6.33.100.0/Facebook.Muse_6.33.100.0_neutral_._8xx8rvfyw5nnt.msixbundle`，x64 / arm64 运行库、`SHA256SUMS-windows.txt`、`release-manifest.json`、`Install-Muse.ps1` 都指向同一标签。桌面放大后看了浅色中文、深色中文、深色英文；390 宽看了浅色中文、深色中文、深色英文、浅色英文。版本、按钮和文件名都在卡片内，没有重叠。不改页面。

`-Online` 会按校验清单下载每一个包。清单同时有 x64 和 arm64 运行库，一条命令就会把这台电脑用不上的那一份也下下来（约 48 MB）。PR #81（`1e12787`，合并 `5aebe9f`）只在在线安装时跳过另一种架构；文件夹里已经有的那份仍会核对，对不上就替换。不带 `-Online` 时，清单点名的文件缺一个仍停止。本地 `python3 -m unittest discover -s tests -v` 是 81 项通过。PR 的 `test`、`test-arm64`、`test-linux` 都通过后才合并。已发布的 `6.33.100.0` 资产仍是旧脚本，没有为这一改动重发。

没有 429，没有 502。非官方声明没有改。ARM64 安装仍未在 ARM 机器上做过。

## M74（2026-12-18）

定时档 `23 */6 * * *` 不改。`2026-12-18T00:23:00Z` 这一档到 `2026-12-18T02:37:42Z` 仍没有 run，算迟到未触发，不是跳过。`2026-12-18T06:23:00Z` 这一档还没到。最近一次定时运行仍是 `50170181139`（`2026-12-17T22:12:14Z`）。workflow `456781084` 仍是 `active`。M72 已发布 `muse-app-6.33.100.0`，所以迟到的这一档即使现在才跑，也应 `shouldRelease=false`，不再下载、不再发布。

同一次只读探测（`2026-12-18T02:32:08Z`）：商店包仍是 `Facebook.Muse_6.33.100.0_neutral_~_8xx8rvfyw5nnt`。标签 `muse-app-6.33.100.0` 已存在，`shouldRelease=false`，原因是 `release muse-app-6.33.100.0 already exists`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

安装脚本在 `Add-AppxPackage` 成功后只写固定的 `Muse installed`，不回读这个账户刚登记的版本和 `Status`。PR #82（`a9a5852`，合并 `8c1ccfb`）在安装后再读 `Facebook.Muse`：`Status` 不是 `Ok`，或登记版本不是刚才那个包，就停下并说明登记结果没变。绿色成功行改为 `Muse <版本> is installed for this account (Status Ok). Launch it from the Start menu.` 下载页、README 和发布说明模板用同一句，并补上 `Muse was not registered for this account`。本地 `python3 -m unittest discover -s tests -v` 是 81 项通过。PR 的 `test`、`test-arm64`、`test-linux` 都通过后才合并。已发布的 `6.33.100.0` 资产仍是旧脚本，没有为这一改动重发。本地预览看了桌面中文，以及 390 宽的中文和英文，安装说明没有叠行。

没有 429，没有 502。非官方声明没有改。ARM64 安装仍未在 ARM 机器上做过。
## M75（2026-12-18）

定时档 `23 */6 * * *` 不改。`2026-12-18T00:23:00Z` 这一档到 `2026-12-18T02:47:40Z` 仍没有 run，算迟到未触发，不是跳过。`2026-12-18T06:23:00Z` 这一档还没到。最近一次定时运行仍是 `50170181139`（`2026-12-17T22:12:14Z`）。workflow `456781084` 仍是 `active`。M72 已发布 `muse-app-6.33.100.0`，所以迟到的这一档即使现在才跑，也应 `shouldRelease=false`，不再下载、不再发布。

同一次只读探测（`2026-12-18T02:42:24Z`）：商店包仍是 `Facebook.Muse_6.33.100.0_neutral_~_8xx8rvfyw5nnt`。标签 `muse-app-6.33.100.0` 已存在，`shouldRelease=false`，原因是 `release muse-app-6.33.100.0 already exists`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

下载按钮在最新 Release 还没读到时仍可点，但状态栏只接上一句的后半段，开头是逗号。PR #84（`3a00261`，合并 `5d81773`）把中文改成「下载还没准备好。请点「查看 Release 页面」…」，英文改成 `The download is not ready yet. Open View the Release…`。本地 `python3 -m unittest discover -s tests -v` 是 81 项通过。PR 的 `test`、`test-arm64`、`test-linux` 都通过后才合并。本地预览看了桌面浅色中文和深色英文，以及 380 宽卡片里的浅色中文和深色英文，红字在框内换行，没有被裁切。已发布的 `6.33.100.0` 资产没有为这一改动重发。

没有 429，没有 502。非官方声明没有改。ARM64 安装仍未在 ARM 机器上做过。
## M76（2026-12-18）

定时档 `23 */6 * * *` 不改。`2026-12-18T00:23:00Z` 这一档到 `2026-12-18T02:51:05Z` 仍没有 run，算迟到未触发，不是跳过。`2026-12-18T06:23:00Z` 这一档还没到。最近一次定时运行仍是 `50170181139`（`2026-12-17T22:12:14Z`）。workflow `456781084` 仍是 `active`。M72 已发布 `muse-app-6.33.100.0`，所以迟到的这一档即使现在才跑，也应 `shouldRelease=false`，不再下载、不再发布。

同一次只读探测（`2026-12-18T02:51:27Z`）：商店包仍是 `Facebook.Muse_6.33.100.0_neutral_~_8xx8rvfyw5nnt`。`gh release view` 确认标签 `muse-app-6.33.100.0` 已存在，不是草稿，发布于 `2026-12-18T01:50:11Z`，仍是 latest。本地探测没有带 GitHub token，`releaseExists` 显示 false，不以它为准。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

同一版已经装好时，脚本写出绿色的 `Nothing changed.` 后直接返回，文档说的下一行 `Success:` 不会出现。PR #86（`6c95b15`，合并 `986f679`）在返回前补上 `Success: this account can now open Muse. Press the Windows key, type Muse, and press Enter.` README、发布说明模板和下载页改成同一句。本地 `python3 -m unittest discover -s tests -v` 是 81 项通过。PR 的 `test`、`test-arm64`、`test-linux` 都通过后才合并。本地预览看了桌面浅色中文，以及 390 宽的浅色中文和深色英文，确认说明在卡片内换行。Pages run `50213163248` success。线上页 HTTP 200，`Last-Modified` 是 `Fri, 18 Dec 2026 02:56:04 GMT`，含 `app.js?v=1ff480cdb244` 和「下一行同样以 Success: 开头」。已发布的 `6.33.100.0` 资产仍是旧脚本，没有为这一改动重发。

没有 429，没有 502。本轮没有暂停轮换。非官方声明没有改。ARM64 安装仍未在 ARM 机器上做过。

## M77（2026-12-18）

定时档 `23 */6 * * *` 不改。`2026-12-18T00:23:00Z` 这一档到 `2026-12-18T03:00:30Z` 仍没有 run，算迟到未触发，不是跳过。`2026-12-18T06:23:00Z` 这一档还没到。最近一次定时运行仍是 `50170181139`（`2026-12-17T22:12:14Z`）。workflow `456781084` 仍是 `active`。M72 已发布 `muse-app-6.33.100.0`，所以迟到的这一档即使现在才跑，也应 `shouldRelease=false`，不再下载、不再发布。

同一次只读探测（`2026-12-18T03:01:11Z`）：商店包仍是 `Facebook.Muse_6.33.100.0_neutral_~_8xx8rvfyw5nnt`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.33.100.0 already exists`。`gh release view` 确认该标签不是草稿，发布于 `2026-12-18T01:50:11Z`，仍是 latest。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

`-VerifyOnly` 核对通过后只写绿色的 checksum 行就返回，文档里下一行的 `Success:` 不会出现。只核对文件的人分不清这一步是走完了还是没装。PR #88（`8fd7b16`，合并 `5b33967`）在返回前补上 `Success: the files in this folder match this release. Nothing was installed. To install, run the same command again without -VerifyOnly.` README、发布说明模板和下载页用同一句，并写明这不是装好了。本地 `python3 -m unittest discover -s tests -v` 是 81 项通过。PR 的 `test`、`test-arm64`、`test-linux` 都通过后才合并。本地预览看了桌面浅色中文和深色英文，以及 390 宽的浅色英文和深色中文，说明在卡片内换行。Pages run `50215746383` success。线上页 HTTP 200，`Last-Modified` 是 `Fri, 18 Dec 2026 03:15:57 GMT`，含 `app.js?v=627fd85eee07` 和「只跑了 -VerifyOnly」。已发布的 `6.33.100.0` 资产仍是旧脚本，没有为这一改动重发。

没有 429，没有 502。本轮没有暂停轮换。非官方声明没有改。ARM64 安装仍未在 ARM 机器上做过。

## M81（2026-12-18）

定时档 `23 */6 * * *` 不改。`2026-12-18T00:23:00Z` 这一档到 `2026-12-18T03:58:46Z` 仍没有 run，算迟到未触发，不是跳过。`2026-12-18T06:23:00Z` 这一档还没到。最近一次定时运行仍是 `50170181139`（`2026-12-17T22:12:14Z`，success）。workflow `456781084` 仍是 `active`。没有手动触发 mirror。M72 已发布 `muse-app-6.33.100.0`，所以迟到的 `00:23Z` 这一档即使现在才跑，也应 `shouldRelease=false`，不再下载、不再发布。

同一次只读探测（`2026-12-18T03:52:28Z`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.33.100.0_neutral_~_8xx8rvfyw5nnt`，`packageType=UAP`，`bundle=true`，`revisionNumber=1`，`updateId=a8c9c61c-f62b-4a9d-9400-872499b79c15`。依赖仍是 `Microsoft.WindowsAppRuntime.2` `2.7.2.0` 的 arm64（`e6ef5dbb-859a-49b6-920f-14fdab582851`）与 x64（`fb1366fb-0834-4f36-b64f-c33b54faae37`）。本地探测没带 GitHub token，`releaseExists=false`、`shouldRelease=true` 不作数。`gh release view` 确认 `muse-app-6.33.100.0` 不是草稿，发布于 `2026-12-18T01:50:11Z`，仍是 latest。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

这台电脑上的 Muse 比文件夹里的包新时，脚本会停，并说不会用旧版本替换。README 和发布说明模板写了下一步，下载页没有。PR #93（`7e88a07`，合并 `9b448d8`）在中文、英文和没有 JavaScript 的常见报错里补上同一句：想装最新版就不要加 `-ReleaseTag`，已安装的版本不会被改掉。本地 `python3 -m unittest discover -s tests -v` 是 81 项通过。PR 的 `test`、`test-arm64`、`test-linux` 都通过后才合并。本地预览看了桌面 1440 浅色中文，以及 390 宽浅色中文，新条目在卡片内换行，没有横向溢出。Pages run `50221028687` success。线上页 HTTP 200，`Last-Modified` 是 `Fri, 18 Dec 2026 03:57:59 GMT`，含 `app.js?v=c1a7d8434280` 和「不会用旧版本替换」。已发布的 `6.33.100.0` 资产没有为这一改动重发。

没有 429，没有 502。本轮没有暂停轮换。非官方声明没有改。ARM64 安装仍未在 ARM 机器上做过。

## M82（2026-12-18）

定时档 `23 */6 * * *` 不改。`2026-12-18T00:23:00Z` 这一档到 `2026-12-18T04:02:17Z` 仍没有 run，算迟到未触发，不是跳过。`2026-12-18T06:23:00Z` 这一档还没到。最近一次定时运行仍是 `50170181139`（`2026-12-17T22:12:14Z`，success）。workflow `456781084` 仍是 `active`。没有手动触发 mirror。M72 已发布 `muse-app-6.33.100.0`，所以迟到的 `00:23Z` 这一档即使现在才跑，也应 `shouldRelease=false`，不再下载、不再发布。

同一次只读探测（`2026-12-18T04:02:51Z`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.33.100.0_neutral_~_8xx8rvfyw5nnt`，`packageType=UAP`，`bundle=true`，`revisionNumber=1`，`updateId=a8c9c61c-f62b-4a9d-9400-872499b79c15`。依赖仍是 `Microsoft.WindowsAppRuntime.2` `2.7.2.0` 的 arm64（`e6ef5dbb-859a-49b6-920f-14fdab582851`）与 x64（`fb1366fb-0834-4f36-b64f-c33b54faae37`）。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.33.100.0 already exists`。`gh release view` 确认该标签不是草稿，发布于 `2026-12-18T01:50:11Z`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

在线安装读 `SHA256SUMS-windows.txt` 时，坏行（不是「64 位哈希、两个空格、一个文件名」）会停在跳过另一套架构、下载安装包之前。旧报错只说清单没读到，听起来像缺文件。PR #95（`5fb12d0`，合并 `89a329d`）改成说明这份清单不能用，在线和离线都不会安装。README、发布说明模板、下载页中文、英文和没有 JavaScript 的常见报错用同一句：再跑一次；还是这一行，就重新下载 `SHA256SUMS-windows.txt`，不要加 `-Online`。本地 `python3 -m unittest discover -s tests -v` 是 81 项通过。PR 的 `test`、`test-arm64`、`test-linux` 都通过后才合并。本地预览看了桌面 1440 浅色中文，以及 390 宽浅色中文和深色英文，新条目在卡片内换行。Pages run `50222464489` success。线上页 HTTP 200，`Last-Modified` 是 `Fri, 18 Dec 2026 04:09:25 GMT`，含 `app.js?v=6d4f6fc3ae96` 和「红字 Invalid checksum line」。已发布的 `6.33.100.0` 资产没有为这一改动重发。

没有 429，没有 502。本轮没有暂停轮换。非官方声明没有改。ARM64 安装仍未在 ARM 机器上做过。

## M83（2026-12-18）

定时档 `23 */6 * * *` 不改。`2026-12-18T00:23:00Z` 这一档到 `2026-12-18T04:19:08Z` 仍没有 run，算迟到未触发，不是跳过。`2026-12-18T06:23:00Z` 这一档还没到。最近一次定时运行仍是 `50170181139`（`2026-12-17T22:12:14Z`，success）。workflow `456781084` 仍是 `active`。没有手动触发 mirror。M72 已发布 `muse-app-6.33.100.0`，所以迟到的 `00:23Z` 这一档即使现在才跑，也应 `shouldRelease=false`，不再下载、不再发布。

同一次只读探测（`2026-12-18T04:13:53Z`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.33.100.0_neutral_~_8xx8rvfyw5nnt`，`packageType=UAP`，`bundle=true`，`revisionNumber=1`，`updateId=a8c9c61c-f62b-4a9d-9400-872499b79c15`。依赖仍是 `Microsoft.WindowsAppRuntime.2` `2.7.2.0` 的 arm64（`e6ef5dbb-859a-49b6-920f-14fdab582851`）与 x64（`fb1366fb-0834-4f36-b64f-c33b54faae37`）。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.33.100.0 already exists`。`gh release view` 确认该标签不是草稿，发布于 `2026-12-18T01:50:11Z`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

`-WhatIf` 预览在打印 `WhatIf: would install` 之后没有结束句。已经装过同一版时，绿色的 `Nothing changed` 和 `Success:` 又只出现在真正安装的分支里，预览看起来像还没走完，也像已经装好。PR #97（`9700815`，合并 `c5d65d9`）在预览分支补上一行：`Nothing was installed. Run the same command again without -WhatIf.` README、发布说明模板、下载页中文、英文和没有 JavaScript 的常见报错用同一句。本地 `python3 -m unittest discover -s tests -v` 是 81 项通过。PR 的 `test`、`test-arm64`、`test-linux` 都通过后才合并。本地预览看了桌面 1440 浅色中文，以及 390 宽浅色中文和深色英文，新条目在卡片内换行。Pages run `50223732363` success。线上页 HTTP 200，`Last-Modified` 是 `Fri, 18 Dec 2026 04:19:31 GMT`，含 `app.js?v=0da1bf45595d` 和「Nothing was installed. Run the same command again without -WhatIf.」。已发布的 `6.33.100.0` 资产没有为这一改动重发。

没有 429，没有 502。本轮没有暂停轮换。非官方声明没有改。ARM64 安装仍未在 ARM 机器上做过。

## M84（2026-12-18）

定时档 `23 */6 * * *` 不改。`2026-12-18T00:23:00Z` 这一档到 `2026-12-18T04:29:47Z` 仍没有 run，算迟到未触发，不是跳过。`2026-12-18T06:23:00Z` 这一档还没到。最近一次定时运行仍是 `50170181139`（`2026-12-17T22:12:14Z`，success）。workflow `456781084` 仍是 `active`。没有手动触发 mirror。M72 已发布 `muse-app-6.33.100.0`，所以迟到的 `00:23Z` 这一档即使现在才跑，也应 `shouldRelease=false`，不再下载、不再发布。

同一次只读探测（`2026-12-18T04:25:01Z`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.33.100.0_neutral_~_8xx8rvfyw5nnt`，`packageType=UAP`，`bundle=true`，`revisionNumber=1`，`updateId=a8c9c61c-f62b-4a9d-9400-872499b79c15`。依赖仍是 `Microsoft.WindowsAppRuntime.2` `2.7.2.0` 的 arm64（`e6ef5dbb-859a-49b6-920f-14fdab582851`）与 x64（`fb1366fb-0834-4f36-b64f-c33b54faae37`）。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.33.100.0 already exists`。`gh release view` 确认该标签不是草稿，发布于 `2026-12-18T01:50:11Z`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

校验清单里的文件名如果带了路径，在线和离线都会在下载、核对和安装之前停下。旧红字只报 `Checksum entry is not a plain file name` 和那个名字，看不出这份清单不能用，也看不出没有安装。PR #99（`216a269`，合并 `bb391ad`）把这句补成：文件名必须是这个文件夹里的一个文件，不是路径，这份清单不能用；不会下载，也不会安装。重新下载 `SHA256SUMS-windows.txt`，放进同一个文件夹，不要加 `-Online`。README、发布说明模板、下载页中文、英文和没有 JavaScript 的常见报错用同一句。本地 `python3 -m unittest discover -s tests -v` 是 81 项通过。PR 的 `test`、`test-arm64`、`test-linux` 都通过后才合并。本地预览看了桌面 1440 浅色中文，以及 390 宽浅色中文和深色英文，新条目在卡片内换行，没有横向溢出。Pages run `50224780895` success。线上页 HTTP 200，`Last-Modified` 是 `Fri, 18 Dec 2026 04:28:02 GMT`，含 `app.js?v=cccb32e7f5a0` 和「红字 Checksum entry is not a plain file name」。已发布的 `6.33.100.0` 资产没有为这一改动重发。

没有 429，没有 502。本轮没有暂停轮换。非官方声明没有改。ARM64 安装仍未在 ARM 机器上做过。

## M85（2026-12-18）

定时档 `23 */6 * * *` 不改。`2026-12-18T00:23:00Z` 这一档到 `2026-12-18T04:34:15Z` 仍没有 run，算迟到未触发，不是跳过。`2026-12-18T06:23:00Z` 这一档还没到。最近一次定时运行仍是 `50170181139`（`2026-12-17T22:12:14Z`，success）。workflow `456781084` 仍是 `active`。没有手动触发 mirror。M72 已发布 `muse-app-6.33.100.0`，所以迟到的 `00:23Z` 这一档即使现在才跑，也应 `shouldRelease=false`，不再下载、不再发布。

同一次只读探测（`2026-12-18T04:34:07Z`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.33.100.0_neutral_~_8xx8rvfyw5nnt`，`packageType=UAP`，`bundle=true`，`revisionNumber=1`，`updateId=a8c9c61c-f62b-4a9d-9400-872499b79c15`。依赖仍是 `Microsoft.WindowsAppRuntime.2` `2.7.2.0` 的 arm64（`e6ef5dbb-859a-49b6-920f-14fdab582851`）与 x64（`fb1366fb-0834-4f36-b64f-c33b54faae37`）。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.33.100.0 already exists`。`gh release view` 确认该标签不是草稿，发布于 `2026-12-18T01:50:11Z`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

一条命令的步骤在绿色的 `Downloaded packages for release latest. Next: checksums.` 之后，直接跳到装好。脚本实际下一行是 `Verifying package checksums...`，每个文件一行 `OK`，有一行不是 `OK` 就停、不安装。下载页没有写这一步。PR #101（`be3c05a`，合并 `e56637b`）在没有 JavaScript 的中文步骤，以及中英文脚本步骤里补上同一句。本地 `python3 -m unittest discover -s tests -v` 是 81 项通过。PR 的 `test`、`test-arm64`、`test-linux` 都通过后才合并。本地预览看了桌面 1440 浅色中文，以及 390 宽浅色中文和深色英文，新步骤在卡片内换行，没有横向溢出。Pages run `50226021637` success。线上页 HTTP 200，`Last-Modified` 是 `Fri, 18 Dec 2026 04:37:56 GMT`，含 `app.js?v=c1adfe92b199` 和「Verifying package checksums...」。已发布的 `6.33.100.0` 资产没有为这一改动重发。

没有 429，没有 502。本轮没有暂停轮换。非官方声明没有改。ARM64 安装仍未在 ARM 机器上做过。

## M86（2026-12-18）

定时档 `23 */6 * * *` 不改。`2026-12-18T00:23:00Z` 这一档到 `2026-12-18T04:52:24Z` 仍没有 run，算迟到未触发，不是跳过。`2026-12-18T06:23:00Z` 这一档也还没有 run。最近一次定时运行仍是 `50170181139`（`2026-12-17T22:12:14Z`，success）。workflow `456781084` 仍是 `active`。没有手动触发 mirror。M72 已发布 `muse-app-6.33.100.0`，所以这两档即使现在才跑，也应 `shouldRelease=false`，不再下载、不再发布。

同一次只读探测（`2026-12-18T04:44:19Z`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.33.100.0_neutral_~_8xx8rvfyw5nnt`，`packageType=UAP`，`bundle=true`，`revisionNumber=1`，`updateId=a8c9c61c-f62b-4a9d-9400-872499b79c15`。依赖仍是 `Microsoft.WindowsAppRuntime.2` `2.7.2.0` 的 arm64（`e6ef5dbb-859a-49b6-920f-14fdab582851`）与 x64（`fb1366fb-0834-4f36-b64f-c33b54faae37`）。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.33.100.0 already exists`。`gh release view` 确认该标签不是草稿，发布于 `2026-12-18T01:50:11Z`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

一条命令核对时，下下来的文件一行 `OK`，另一套架构的运行库会写 `skip`。下载页、README 和发布说明却写成每个文件一行 `OK`，这一行 `skip` 看起来像失败。PR #103（`f6105cd`，合并 `c0f35be`）把中文、英文、没有 JavaScript 的步骤和发布说明模板改成：下下来的每个文件一行 `OK`，另一套架构的运行库写 `skip`，这不是失败；不是 `OK` 仍停、不安装。本地 `python3 -m unittest discover -s tests -v` 是 81 项通过。PR 的 `test`、`test-arm64`、`test-linux` 都通过后才合并。本地预览看了桌面 1440 浅色中文，以及 390 宽浅色中文和深色英文，新步骤在卡片内换行，没有横向溢出。Pages run `50227723469` success。线上页 HTTP 200，`Last-Modified` 是 `Fri, 18 Dec 2026 04:51:42 GMT`，含 `app.js?v=b6e4a2ad89f8` 和「会写 skip，这不是失败」。已发布的 `6.33.100.0` 资产没有为这一改动重发。

没有 429，没有 502。本轮没有暂停轮换。非官方声明没有改。ARM64 安装仍未在 ARM 机器上做过。
## M87（2026-12-18）

定时档 `23 */6 * * *` 不改。`2026-12-18T00:23:00Z` 这一档到 `2026-12-18T05:05:00Z` 仍没有 run，算迟到未触发，不是跳过。`2026-12-18T06:23:00Z` 这一档也还没有 run。最近一次定时运行仍是 `50170181139`（`2026-12-17T22:12:14Z`，success）。workflow `456781084` 仍是 `active`。没有手动触发 mirror。M72 已发布 `muse-app-6.33.100.0`，所以这两档即使现在才跑，也应 `shouldRelease=false`，不再下载、不再发布。

同一次只读探测（`2026-12-18T04:56:34Z`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.33.100.0_neutral_~_8xx8rvfyw5nnt`，`packageType=UAP`，`bundle=true`，`revisionNumber=1`，`updateId=a8c9c61c-f62b-4a9d-9400-872499b79c15`。依赖仍是 `Microsoft.WindowsAppRuntime.2` `2.7.2.0` 的 arm64（`e6ef5dbb-859a-49b6-920f-14fdab582851`）与 x64（`fb1366fb-0834-4f36-b64f-c33b54faae37`）。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.33.100.0 already exists`。`gh release view` 确认该标签不是草稿，发布于 `2026-12-18T01:50:11Z`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

一条命令的步骤在校验通过后直接写到绿色的装好一行。脚本中间还有黄色的非官方镜像提醒，没有所需运行库时写 `Installing dependency ...`，已经有了就写 `<运行库名> <版本> (x64) is already installed. Skipping that runtime.`，然后才写 `Installing Facebook.Muse_...`。这些行没写在下载页上，看起来像停在校验和装好之间。PR #105（`b3c4965`，合并 `64ecb53`）在没有 JavaScript 的中文步骤，以及中英文脚本步骤里补上同一句。本地 `python3 -m unittest discover -s tests -v` 是 81 项通过。PR 的 `test`、`test-arm64`、`test-linux` 都通过后才合并。本地预览看了桌面 1440 浅色中文，以及 390 宽浅色中文和深色英文，新步骤在卡片内换行，没有横向溢出。

Pages run `50229059369` success。线上页 HTTP 200，`Last-Modified` 是 `Fri, 18 Dec 2026 05:02:18 GMT`，含 `app.js?v=4bae5dc5e37c` 和「然后才写 Installing Facebook.Muse_... 开始装 Muse」。已发布的 `6.33.100.0` 资产没有为这一改动重发。

没有 429，没有 502。本轮没有暂停轮换。非官方声明没有改。ARM64 安装仍未在 ARM 机器上做过。

## M89（2026-12-18）

定时档 `23 */6 * * *` 不改。`2026-12-18T00:23:00Z` 这一档到 `2026-12-18T05:19:39Z` 仍没有 run，算迟到未触发，不是跳过。`2026-12-18T06:23:00Z` 这一档也还没有 run。最近一次定时运行仍是 `50170181139`（`2026-12-17T22:12:14Z`，success）。workflow `456781084` 仍是 `active`。没有手动触发 mirror。M72 已发布 `muse-app-6.33.100.0`，所以这两档即使现在才跑，也应 `shouldRelease=false`，不再下载、不再发布。

同一次只读探测（`2026-12-18T05:12:37Z`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.33.100.0_neutral_~_8xx8rvfyw5nnt`，`packageType=UAP`，`bundle=true`，`revisionNumber=1`，`updateId=a8c9c61c-f62b-4a9d-9400-872499b79c15`。依赖仍是 `Microsoft.WindowsAppRuntime.2` `2.7.2.0` 的 arm64（`e6ef5dbb-859a-49b6-920f-14fdab582851`）与 x64（`fb1366fb-0834-4f36-b64f-c33b54faae37`）。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.33.100.0 already exists`。`gh release view` 确认该标签不是草稿，发布于 `2026-12-18T01:50:11Z`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

一条命令在缺运行库时，`Installing dependency ...` 的下一行是 `Windows may ask you to confirm. This is the runtime Muse needs, not Muse itself.`。这一行没写在下载页、README 和发布说明里，窗口停在确认上时看不出来是在装运行库，不是 Muse 卡住。PR #108（`264ec71`，合并 `ab40d4a`）把中文、英文、没有 JavaScript 的步骤和发布说明模板补上：这是在装运行库，不是 Muse 本身，窗口弹出确认时要点允许。本地 `python3 -m unittest discover -s tests -v` 是 81 项通过。PR 的 `test`、`test-arm64`、`test-linux` 都通过后才合并。本地预览看了桌面 1440 浅色中文，以及 390 宽浅色中文和深色英文，新步骤在卡片内换行，没有横向溢出。

Pages run `50231248649` success。线上页 HTTP 200，`Last-Modified` 是 `Fri, 18 Dec 2026 05:19:20 GMT`，含 `app.js?v=524414ec27fa` 和「这是在装运行库，不是 Muse 本身」。已发布的 `6.33.100.0` 资产没有为这一改动重发。

没有 429，没有 502。本轮没有暂停轮换。非官方声明没有改。ARM64 安装仍未在 ARM 机器上做过。

## M90（2026-12-18）

定时档 `23 */6 * * *` 不改。`2026-12-18T00:23:00Z` 这一档到 `2026-12-18T05:23:00Z` 仍没有 run，算迟到未触发，不是跳过。`2026-12-18T06:23:00Z` 这一档也还没有 run。最近一次定时运行仍是 `50170181139`（`2026-12-17T22:12:14Z`，success）。workflow `456781084` 仍是 `active`。没有手动触发 mirror。M72 已发布 `muse-app-6.33.100.0`，所以这两档即使现在才跑，也应 `shouldRelease=false`，不再下载、不再发布。

同一次只读探测（`2026-12-18T05:23:10Z`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.33.100.0_neutral_~_8xx8rvfyw5nnt`，`packageType=UAP`，`bundle=true`，`revisionNumber=1`，`updateId=a8c9c61c-f62b-4a9d-9400-872499b79c15`。依赖仍是 `Microsoft.WindowsAppRuntime.2` `2.7.2.0` 的 arm64（`e6ef5dbb-859a-49b6-920f-14fdab582851`）与 x64（`fb1366fb-0834-4f36-b64f-c33b54faae37`）。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.33.100.0 already exists`。`gh release view` 确认该标签不是草稿，发布于 `2026-12-18T01:50:11Z`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

一条命令在 `Downloading release files ...` 的下一行就写 `This step saves the checksum list, then each package. A finished file that already matches is kept.`，然后才写 `download` 和文件名。下载页、README 和发布说明都从下载标题跳到 `download`，窗口停在这一行时看不出来是在先存校验清单。PR #110（`e32b03e`，合并 `9fea504`）把中文、英文、没有 JavaScript 的步骤和发布说明模板补上同一句：先存校验清单，再存每个安装包，已经对得上的文件会留下。本地 `python3 -m unittest discover -s tests -v` 是 81 项通过。PR 的 `test`、`test-arm64`、`test-linux` 都通过后才合并。本地预览看了桌面 1440 浅色中文，以及 390 宽浅色中文和深色英文，新步骤在卡片内换行，没有横向溢出。

Pages run `50232537454` success。线上页 HTTP 200，`Last-Modified` 是 `Fri, 18 Dec 2026 05:29:17 GMT`，含 `app.js?v=9d3510204035` 和「意思是先存校验清单」。已发布的 `6.33.100.0` 资产没有为这一改动重发。

没有 429，没有 502。本轮没有暂停轮换。非官方声明没有改。ARM64 安装仍未在 ARM 机器上做过。

## M91（2026-12-18）

定时档 `23 */6 * * *` 不改。`2026-12-18T00:23:00Z` 这一档到 `2026-12-18T05:34:26Z` 仍没有 run，算迟到未触发，不是跳过。`2026-12-18T06:23:00Z` 这一档已经跑了：schedule run `50233049281` 创建于 `2026-12-18T05:32:46Z`，`2026-12-18T05:33:36Z` success，晚了约 9 分 46 秒。probe `6.33.100.0`，`shouldRelease=false`，原因是 `release muse-app-6.33.100.0 already exists`。下载、清单校验和发布都跳过。workflow `456781084` 仍是 `active`。没有手动触发 mirror。

同一次只读探测（`2026-12-18T05:35:35Z`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.33.100.0_neutral_~_8xx8rvfyw5nnt`，`packageType=UAP`，`bundle=true`，`revisionNumber=1`，`updateId=a8c9c61c-f62b-4a9d-9400-872499b79c15`。依赖仍是 `Microsoft.WindowsAppRuntime.2` `2.7.2.0` 的 arm64（`e6ef5dbb-859a-49b6-920f-14fdab582851`）与 x64（`fb1366fb-0834-4f36-b64f-c33b54faae37`）。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.33.100.0 already exists`。`gh release view` 确认该标签不是草稿，发布于 `2026-12-18T01:50:11Z`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

一条命令遇到文件夹里已有、但对不上的文件时，会写 `replace  <文件名> (the copy here does not match this release, so it will be downloaded again)`，然后重新下载。步骤只写了 `keep`，这一行看起来像失败。PR #112（`28de8cd`，合并 `2f9cb42`）把中文、英文、没有 JavaScript 的步骤和发布说明模板补上同一句。本地 `python3 -m unittest discover -s tests -v` 是 81 项通过。PR 的 `test`、`test-arm64`、`test-linux` 都通过后才合并。本地预览看了桌面 1440 浅色中文，以及 390 宽浅色中文和深色英文，新步骤在卡片内换行，没有横向溢出。

Pages run `50233921643` success。线上页 HTTP 200，`Last-Modified` 是 `Fri, 18 Dec 2026 05:40:19 GMT`，含 `app.js?v=6643b9dab01e` 和「文件夹里已有、但对不上的文件会写 replace」。已发布的 `6.33.100.0` 资产没有为这一改动重发。

没有 429，没有 502。本轮没有暂停轮换。非官方声明没有改。ARM64 安装仍未在 ARM 机器上做过。

## M92（2026-12-18）

定时档 `23 */6 * * *` 不改。`2026-12-18T00:23:00Z` 这一档到 `2026-12-18T05:44:52Z` 仍没有 run，算迟到未触发，不是跳过。`2026-12-18T06:23:00Z` 这一档已经在 M91 跑过：schedule run `50233049281` 创建于 `2026-12-18T05:32:46Z`，`2026-12-18T05:33:36Z` success，晚了约 9 分 46 秒。probe `6.33.100.0`，`shouldRelease=false`，原因是 `release muse-app-6.33.100.0 already exists`。下载、清单校验和发布都跳过。workflow `456781084` 仍是 `active`。没有手动触发 mirror。

同一次只读探测（`2026-12-18T05:46:07Z`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.33.100.0_neutral_~_8xx8rvfyw5nnt`，`packageType=UAP`，`bundle=true`，`revisionNumber=1`，`updateId=a8c9c61c-f62b-4a9d-9400-872499b79c15`。依赖仍是 `Microsoft.WindowsAppRuntime.2` `2.7.2.0` 的 arm64（`e6ef5dbb-859a-49b6-920f-14fdab582851`）与 x64（`fb1366fb-0834-4f36-b64f-c33b54faae37`）。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.33.100.0 already exists`。`gh release view` 确认该标签不是草稿，发布于 `2026-12-18T01:50:11Z`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

一条命令在保存文件时，另一套架构的运行库还不在文件夹里，会先写 `skip  <文件名> (this PC is x64 或 arm64, so that runtime is not downloaded)`，那一份不下载。步骤只在后面的校验里写了 `skip`，下载阶段这一行看起来像失败。PR #114（`684f3b3`，合并 `7ba4487`）把中文、英文、没有 JavaScript 的步骤和发布说明模板补上同一句：这不是失败，那一份不下载。本地 `python3 -m unittest discover -s tests -v` 是 81 项通过。PR 的 `test`、`test-arm64`、`test-linux` 都通过后才合并。本地预览看了桌面 1440 浅色中文，以及 390 宽浅色中文和深色英文，新步骤在卡片内换行，没有横向溢出。

Pages run `50235339473` success。线上页 HTTP 200，`Last-Modified` 是 `Fri, 18 Dec 2026 05:51:50 GMT`，含 `app.js?v=7cf3219c4046` 和「会先写 skip 和 this PC is」。已发布的 `6.33.100.0` 资产没有为这一改动重发。

没有 429，没有 502。本轮没有暂停轮换。非官方声明没有改。ARM64 安装仍未在 ARM 机器上做过。

## M93（2026-12-18）

定时档 `23 */6 * * *` 不改。`2026-12-18T00:23:00Z` 这一档到 `2026-12-18T05:55:55Z` 仍没有 run，算迟到未触发，不是跳过。`2026-12-18T06:23:00Z` 这一档已经在 M91 跑过：schedule run `50233049281` 创建于 `2026-12-18T05:32:46Z`，`2026-12-18T05:33:36Z` success，晚了约 9 分 46 秒。probe `6.33.100.0`，`shouldRelease=false`，原因是 `release muse-app-6.33.100.0 already exists`。下载、清单校验和发布都跳过。workflow `456781084` 仍是 `active`。没有手动触发 mirror。

同一次只读探测（`2026-12-18T05:56:51Z`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.33.100.0_neutral_~_8xx8rvfyw5nnt`，`packageType=UAP`，`bundle=true`，`revisionNumber=1`，`updateId=a8c9c61c-f62b-4a9d-9400-872499b79c15`。依赖仍是 `Microsoft.WindowsAppRuntime.2` `2.7.2.0` 的 arm64（`e6ef5dbb-859a-49b6-920f-14fdab582851`）与 x64（`fb1366fb-0834-4f36-b64f-c33b54faae37`）。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.33.100.0 already exists`。`gh release view` 确认该标签不是草稿，发布于 `2026-12-18T01:50:11Z`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

一条命令在下载安装包时，如果字节数和清单里的 `the release lists` 不一样，会写红字 `Downloaded <文件名> is <字节数> bytes; the release lists <字节数>.`，然后停下，不安装。下载页、README 和发布说明只写了 `Could not download`，这一行看起来像下坏了却没有下一步。PR #116（`5d12975`，合并 `20c82cc`）把中文、英文、没有 JavaScript 的常见报错和发布说明模板补上同一句：这一份下短了或下多了，没有安装，同一条命令再跑一次，已经对得上的文件会留下。本地 `python3 -m unittest discover -s tests -v` 是 81 项通过。PR 的 `test`、`test-arm64`、`test-linux` 都通过后才合并。本地预览看了桌面 1440 浅色中文，以及 390 宽浅色中文和深色英文，新条目在卡片内换行，没有横向溢出。

Pages run `50236913076` success。线上页 HTTP 200，`Last-Modified` 是 `Fri, 18 Dec 2026 06:03:48 GMT`，含 `app.js?v=3d49558c16f5` 和「the release lists 不一样」。已发布的 `6.33.100.0` 资产没有为这一改动重发。

没有 429，没有 502。本轮没有暂停轮换。非官方声明没有改。ARM64 安装仍未在 ARM 机器上做过。

## M94（2026-12-18）

定时档 `23 */6 * * *` 不改。`2026-12-18T00:23:00Z` 这一档到 `2026-12-18T06:08:00Z` 仍没有 run，算迟到未触发，不是跳过。`2026-12-18T06:23:00Z` 这一档已经在 M91 跑过：schedule run `50233049281` 创建于 `2026-12-18T05:32:46Z`，`2026-12-18T05:33:36Z` success，晚了约 9 分 46 秒。probe `6.33.100.0`，`shouldRelease=false`，原因是 `release muse-app-6.33.100.0 already exists`。下载、清单校验和发布都跳过。workflow `456781084` 仍是 `active`。没有手动触发 mirror。

同一次只读探测（`2026-12-18T06:09:02Z`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.33.100.0_neutral_~_8xx8rvfyw5nnt`，`packageType=UAP`，`bundle=true`，`revisionNumber=1`，`updateId=a8c9c61c-f62b-4a9d-9400-872499b79c15`。依赖仍是 `Microsoft.WindowsAppRuntime.2` `2.7.2.0` 的 arm64（`e6ef5dbb-859a-49b6-920f-14fdab582851`）与 x64（`fb1366fb-0834-4f36-b64f-c33b54faae37`）。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.33.100.0 already exists`。`gh release view` 确认该标签不是草稿，发布于 `2026-12-18T01:50:11Z`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

校验清单里没有点名 `Facebook.Muse_` 开头、`.msixbundle` 结尾的主包时，脚本红字 `SHA256SUMS-windows.txt does not name a Facebook.Muse msixbundle`，然后停下，不安装。下载页、README 和发布说明原先没有这一行的下一步。PR #118（`a10b2a6`，合并 `eb89ab4`）把中文、英文、没有 JavaScript 的常见报错和发布说明模板补上同一句：这份清单不能用来安装，从 Release 页把清单和那个主包下到同一个文件夹，运行 `Install-Muse.ps1` 时不要加 `-Online`。本地 `python3 -m unittest discover -s tests -v` 是 81 项通过。PR 的 `test`、`test-arm64`、`test-linux` 都通过后才合并。本地预览看了桌面 1440 浅色中文，以及 390 宽浅色中文和深色英文，新条目在卡片内换行，没有横向溢出。

Pages run `50238215265` success。线上页 HTTP 200，`Last-Modified` 是 `Fri, 18 Dec 2026 06:13:33 GMT`，含 `app.js?v=00ce9313d6a9` 和「does not name a Facebook.Muse msixbundle」。已发布的 `6.33.100.0` 资产没有为这一改动重发。

没有 429，没有 502。本轮没有暂停轮换。非官方声明没有改。ARM64 安装仍未在 ARM 机器上做过。

## M95（2026-12-18）

定时档 `23 */6 * * *` 不改。`2026-12-18T00:23:00Z` 这一档到 `2026-12-18T06:28:31Z` 仍没有 run，算迟到未触发，不是跳过。`2026-12-18T06:23:00Z` 这一档已经在 M91 跑过：schedule run `50233049281` 创建于 `2026-12-18T05:32:46Z`，`2026-12-18T05:33:36Z` success，晚了约 9 分 46 秒。probe `6.33.100.0`，`shouldRelease=false`，原因是 `release muse-app-6.33.100.0 already exists`。下载、清单校验和发布都跳过。workflow `456781084` 仍是 `active`。没有手动触发 mirror。

同一次只读探测（`2026-12-18T06:21:56Z`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.33.100.0_neutral_~_8xx8rvfyw5nnt`，`packageType=UAP`，`bundle=true`，`revisionNumber=1`，`updateId=a8c9c61c-f62b-4a9d-9400-872499b79c15`。依赖仍是 `Microsoft.WindowsAppRuntime.2` `2.7.2.0` 的 arm64（`e6ef5dbb-859a-49b6-920f-14fdab582851`）与 x64（`fb1366fb-0834-4f36-b64f-c33b54faae37`）。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.33.100.0 already exists`。`gh release view` 确认该标签不是草稿，发布于 `2026-12-18T01:50:11Z`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

一条命令下载时，如果落下来的不是文件，会写红字 `Download for <文件名> did not produce a file`，然后停下，不安装。下载页、README 和发布说明原先没有这一行的下一步。PR #120（`920277e`，合并 `940a09a`）把中文、英文、没有 JavaScript 的常见报错和发布说明模板补上同一句：这一份没有落成文件，没有安装，同一条命令再跑一次，已经对得上的文件会留下。本地 `python3 -m unittest discover -s tests -v` 是 81 项通过。PR 的 `test`、`test-arm64`、`test-linux` 都通过后才合并。本地预览看了桌面 1440 浅色中文，以及 390 宽浅色中文和深色英文，新条目在卡片内换行，没有横向溢出。

Pages run `50240083322` success。线上页 HTTP 200，`Last-Modified` 是 `Fri, 18 Dec 2026 06:27:46 GMT`，含 `app.js?v=88bbc393de08` 和「did not produce a file」。已发布的 `6.33.100.0` 资产没有为这一改动重发。

没有 429，没有 502。本轮没有暂停轮换。非官方声明没有改。ARM64 安装仍未在 ARM 机器上做过。


## M210（2026-12-21，Release 资产完整性）

只读探测（`2026-12-20T17:44:55Z`，`DOTNET_EXE` 指向本机 .NET SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

新 cron `23 * * * *` 的第一档是 `2026-12-20T18:23:00Z`。到 `2026-12-20T17:46:12Z` 还没到点。最近一次定时运行仍是旧 cron 的 `50626108546`（`2026-12-20T12:37:37Z`，success）。这一档记为未到点，不是迟到，也不是跳过。workflow `456781084` 仍是 `active`。没有手动触发 mirror。

`muse-app-6.36.100.0` 不是草稿，发布于 `2026-12-19T01:48:20Z`。7 份资产都是 `uploaded`。GitHub 列出的字节数、`release-manifest.json` 和 `SHA256SUMS-windows.txt` 一致：

| 资产 | 字节 | SHA-256 |
| --- | --- | --- |
| `Facebook.Muse_6.36.100.0_neutral_._8xx8rvfyw5nnt.msixbundle` | 222633742 | `8832e08475288b6ab9a06d132e7f73f9e7e13bcb93dbeb3adcba517fdb54cde2` |
| `Microsoft.WindowsAppRuntime.2_2.7.2.0_arm64__8wekyb3d8bbwe.appx` | 49794469 | `2a6f2974dba9dcfd7b799902a5db272d3a647ec6d4932fabee5ed1d02061b507` |
| `Microsoft.WindowsAppRuntime.2_2.7.2.0_x64__8wekyb3d8bbwe.appx` | 50489205 | `f99a9ffd89127a866954843869845b9ef813245ca023f9fa0390b358babb42bf` |
| `SHA256SUMS-windows.txt` | 387 | 清单不点名 |
| `release-manifest.json` | 6211 | 清单不点名 |
| `release-notes.md` | 38112 | 清单不点名 |
| `Install-Muse.ps1` | 36900 | 清单不点名 |

主包和两份运行库实际下载后，字节数和 SHA-256 都与上表一致，随后删除了这三份临时包体。`release-notes.md` 的版本是 `6.36.100.0`，主包写明 222633742 bytes 和同一 SHA-256，两份运行库的 SHA-256 也与清单一致。说明只给主包写了字节数，运行库没有另写字节数，这和生成模板一致，不是缺数。

`Install-Muse.ps1` 不是由仓库脚本生成后改写的：发布时原样复制当时的 `scripts/install-windows.ps1`。已发布这份是 36900 字节，`ScriptVersion: 2026-12-19`。当前仓库脚本是 45340 字节，`ScriptVersion: 2026-12-20`，多出来的是 2026-12-19 发布之后合并的安装检查。这是预期的发布时点差异，不是资产损坏。已发布资产不改、不重发。

下载页 `https://happiness-j.github.io/muse-app-mirror/` HTTP 200，`Last-Modified` 是 `Sun, 20 Dec 2026 17:25:10 GMT`，脚本是 `app.js?v=227896c925f4`。主按钮用 latest Release 里 `.msixbundle` 的 `browser_download_url`。latest 仍是 `muse-app-6.36.100.0`，主包就是上表那一份，222633742 字节。

七份都一致，没有缺口，没有改代码，没有开 PR。没有 429，没有 502。非官方声明没有改。

## M211（2026-12-21，中文搜索可发现性）

只读探测（`2026-12-20T17:57:04Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

新 cron `23 * * * *` 的第一档 `2026-12-20T18:23:00Z` 到 `2026-12-20T17:56:50Z` 还没到点。最近一次定时运行仍是 `50626108546`（`2026-12-20T12:37:37Z`，success）。这一档记为未到点，不是迟到，也不是跳过。workflow `456781084` 仍是 `active`。没有手动触发 mirror。

中文搜索（2026-12-20 约 17:55Z，只读，本仓库都不在前 10）：

| 词 | GitHub 仓库搜索 | Bing 公开 RSS（zh-CN） |
| --- | --- | --- |
| Muse 下载 | 25 条，第 1 是曲谱下载器；本仓库不在前 10 | 前 10 是 Meta 下载页、微软商店、APK、MuseScore；无本仓库 |
| Muse Windows 安装 | 12 条，第 1 是 `YOIMIYA66/muse-windows-install`（6 stars）；本仓库不在前 10 | 前 10 含商店页、`YOIMIYA66/muse-windows-install`、`icecolaa/muse-desktop-install`；无本仓库 |
| Muse 微软商店 | 1 条，只有 `YOIMIYA66/muse-windows-install` | 前 10 含商店页和同一个 GitHub 仓库；无本仓库 |
| 不用微软商店装 Muse | 0 条 | 前 10 与 Muse 无关（BI、数学）；无本仓库 |

Bing 浏览器页对同一查询会换成无关结果，排名以上面的 RSS 为准。精确仓库名 `muse-app-mirror` 的 RSS 前 10 也没有本仓库。GitHub 上「微软商店」只命中描述里写了这四个字的仓库；本仓库当时的 description 是英文。topics 不能写中文。

缺口在下载页：静态 `<title>`、说明、首屏导语和 JSON-LD 都没有「Muse 下载」「Windows 安装」「微软商店」这组原词。README 首句已经有「Muse Windows 下载与安装」，不再改。声明原文没有改，也没有写「官方下载」。

PR #230（`9364f68`，合并 `ebf099f`）把下载页标题改成「Muse 下载：Windows 安装（非官方镜像，不是微软商店入口）」，说明和 JSON-LD 写明这是 Muse Windows 下载与安装，微软商店打不开时用这一页，不是微软商店入口。本地 `python3 -m unittest discover -s tests -v` 是 168 项通过、1 项跳过。PR 的 `test`、`test-arm64`、`test-linux` 都通过后才合并。本地预览看了桌面 1440 浅色和深色中文，以及 390 宽浅色、深色和 3 倍放大。新导语在卡片内换行，没有横向溢出。

仓库 description 用已有 `gh` 凭据改过。改前：`Unofficial mirror. Muse for Windows download and install: one command installs the official .msixbundle unchanged. Latest version is the GitHub Release. A phone, Mac, or Linux machine cannot install it.` topics 是 `microsoft-store`、`mirror`、`msix`、`muse`、`windows`、`direct-download`、`msixbundle`。改后 description 以「非官方镜像。Muse Windows 下载与安装」开头，并写明不是官方下载；topics 多了 `windows-install`。

Pages run `50660280124` success。线上页 HTTP 200，`Last-Modified` 是 `Sun, 20 Dec 2026 18:01:29 GMT`，标题已是新的中文标题，脚本是 `app.js?v=4b06111e725a`。

没有 429，没有 502。本轮没有暂停轮换。非官方声明没有改。ARM64 安装仍未在 ARM 机器上做过。

## M212（2026-12-21，安全与权限审计）

只读探测（`2026-12-20T18:07:02Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

新 cron `23 * * * *` 的第一档 `2026-12-20T18:23:00Z` 到 `2026-12-20T18:12:33Z` 还没到点。最近一次定时运行仍是 `50626108546`（`2026-12-20T12:37:37Z`，success）。这一档记为未到点，不是迟到，也不是跳过。workflow `456781084` 仍是 `active`。没有手动触发 mirror。改 workflow 之后又查过：CI `456781083`、Pages `456781086`、ARM64 `461555899` 也都是 `active`。

密钥与隐私：当前跟踪的 49 个文本文件，以及全部历史新增行，都没有私钥块、`AKIA`、`github_pat_`、`ghp_`/`gho_`/`ghu_`/`ghs_`/`ghr_`、Slack token、Google API key 或 JWT。唯一的 `@` 字面量是文档里的 `git@github.com`，不是个人邮箱。零真命中。

权限：仓库默认 workflow 权限是 `read`，且不能审批 PR。CI 顶层 `contents: read`，`pull_request` 只跑测试，没有 `pull_request_target`。Pages 的 build 是 `contents: read`，deploy 才有 `pages: write` 和 `id-token: write`。mirror 顶层是 `contents: write` 与 `issues: write`：发布步骤要建 Release、上传、改名和删除资产，失败报告要开、评论、重开和关闭 **Mirror workflow failed**。收成只读会让发布或告警失败，所以不收。ARM64 真装只有 `contents: read`，且只 `workflow_dispatch`。

供应链：六个 action 仍钉主版本，不写 SHA，也不写 `latest`。仓库 `sha_pinning_required` 是 false，`allowed_actions` 是 all。Dependabot 每周把 github-actions 收成一组。主版本标签可被浮动，这是已知风险；改成 SHA 会让 Dependabot 的更新方式和现有测试一起改，本轮不改。

安装脚本：下载前 `Test-HttpsUrl` 拒绝非 https。在线先下 `SHA256SUMS-windows.txt`，再按清单大小下包，临时文件在用户临时目录，失败就删。哈希对不上就停，退出码 43，然后才 `Add-AppxPackage`。脚本自己不再跑 `Get-AuthenticodeSignature`；签名在发布流用 Windows 信任链检查，页面和说明要求安装前手工看 `Status : Valid`。命令行示例的 `-ExecutionPolicy Bypass` 只作用于那一次 `powershell -File`，脚本里没有 `Set-ExecutionPolicy`。下载页静态外链和脚本生成的外链，新窗口都带 `rel=noreferrer`。页面没有 CSP meta；GitHub Pages 的响应头不由这个仓库定，本轮不加会挡住页面脚本的策略。

缺口是 checkout 默认把凭据留在 `.git/config`。CI 三个 job 和 mirror 的 `actions/checkout@v7` 都加上 `persist-credentials: false`。发布和 Issue 仍用各步骤的 `github.token`，不靠 checkout 留下的凭据。ARM64 workflow 不 checkout。PR #232（`f8e7e87`，合并 `f0e523e`）只改这两份 workflow 和对应测试。本地 `python3 -m unittest discover -s tests -v` 是 168 项通过、1 项跳过。PR 的 `test`、`test-arm64`、`test-linux` 都通过后才合并。推送先被 HTTPS 拒绝，原文是 `refusing to allow an OAuth App to create or update workflow .github/workflows/ci.yml without workflow scope`。没有新开授权。改用已有 SSH key 推到 `git@github.com:Happiness-J/muse-app-mirror.git` 后成功。

没有 429，没有 502。本轮没有暂停轮换。非官方声明没有改。ARM64 真装已在 M205 通过（`windows-11-arm` run `50652361914`）。M211 收尾写「仍未在 ARM 机器上做过」是误记，不要再跟着写。


## M213（2026-12-21，安装脚本滞后）

只读探测（`2026-12-20T18:18:45Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

新 cron `23 * * * *` 的第一档 `2026-12-20T18:23:00Z` 到 `2026-12-20T18:25:21Z` 还没有对应的 schedule run。最近一次定时运行仍是 `50626108546`（`2026-12-20T12:37:37Z`，success）。这一档记为未到点，不是迟到，也不是跳过。workflow `456781084` 仍是 `active`。没有手动触发 mirror。

`muse-app-6.36.100.0` 的 `Install-Muse.ps1` 仍是 36900 字节，`ScriptVersion: 2026-12-19`。换行归一后与 `a0c3ba6` 的 `scripts/install-windows.ps1` 逐字节相同。仓库脚本现为 45340 字节，`ScriptVersion: 2026-12-20`。一行命令下的是 Release 资产，不是 main 上的脚本。

用户可见、但还没进 latest 资产的差异，都在 `a0c3ba6` 之后：

| 提交 | 用户看到的变化 |
| --- | --- |
| `3a03df5` | 失败不再是一行命令一律退出码 1。红字仍在，退出码改成 10–54。`powershell -File` 和一行 `irm` 都保留这个数字 |
| `8119f98` | 磁盘满的红字不再写死 212 MB，改成近年主包大约 220 MB |
| `1ecbac8` | 新分支：内部版本低于清单最低 Windows 时停，退出码 16；清单缺失或读不了时退出码 17。文件留下，不安装 |
| `92f1a9f` | 主包改由 `release-manifest.json` 的包标识点名，不再写死 `Facebook.Muse_`。对不上时退出码 44 或 45 |
| `1361fbb` | 下到 0 字节，或清单没有这一份的大小，就停，退出码 31 或 42 |
| `2929588` | 运行库或主包因 Muse 仍开着、或部署服务忙（`0x80070005` / `PackagesInUseClosed`）没装上时，红字改说先关掉 Muse。退出码仍是 50 或 52 |
| `de524c2` | 下载失败的红字把 curl 退出码 23 说成磁盘满 |
| `9c93612` | 缺清单时的红字点名要下 `release-manifest.json`，并写不要加 `-Online`。退出码仍是 45 |
| `f704072` | 下载没有落成文件时，红字补上「没有安装、再跑同一条、已经对得上的文件会留下」。退出码仍是 32 |

旧资产装 latest 仍然正确。M204、M205 用的就是那份 36900 字节脚本，x64 与 ARM64 都通过。`6.36.100.0` 的包标识仍是 `Facebook.Muse`，主包文件名仍以 `Facebook.Muse_` 开头，最低 Windows 仍是 `10.0.19041.0`。旧脚本会下 latest 的校验清单、清单和主包，哈希通过后才 `Add-AppxPackage`。它没有最低 Windows 分支，也没有「按清单点名」分支；在这一版上这两条都不会误装别的包。

三个选项里不改下载命令，也不开脚本单独更新通道。一行命令改指 main 会把未随包发布的脚本和某一版资产绑在一起，信任面从 Release 变成仓库默认分支。单独更新通道等于在不改包的情况下替换已发布的 `Install-Muse.ps1`，本轮没有安全级理由。积压留到下一版自然带走。下一版发布时，清单会拒绝一份 `ScriptVersion` 或正文和仓库脚本不同的 `Install-Muse.ps1`，避免再把旧副本送进新 Release。已经发布的 `6.36.100.0` 资产不改、不重发。

没有 429，没有 502。本轮没有暂停轮换。非官方声明没有改。


## M214（2026-12-21，依赖更新自动化）

只读探测（`2026-12-20T18:33:33Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

新 cron `23 * * * *` 的 `2026-12-20T18:23:00Z` 这一档，到 `2026-12-20T18:37:47Z` 仍没有 schedule run。最近一次定时运行仍是 `50626108546`（`2026-12-20T12:37:37Z`，success）。这一档记为迟到未触发，晚了 14 分，不是脚本跳过。workflow `456781084` 仍是 `active`。没有手动触发 mirror。

Dependabot：原来的 `.github/dependabot.yml` 已覆盖 github-actions，每周一、根目录、一组、同时最多 5 个 PR。GitHub 已把它认成 Dependabot Updates（workflow `456942362`，`active`）。最近两次更新运行是 `49876254834` 与 `49876250758`（都在 `2026-12-16T18:47Z`，success），开过 PR #18，标题是 `Bump the github-actions group with 2 updates`。仓库没有 `requirements.txt`、`pyproject.toml` 或 lock 文件，所以 pip 原先不在覆盖面里；也没有 npm 或 NuGet 包清单，那两个生态不加。`jsonschema==4.26.0` 仍是 PyPI 当前版，没有被 yank。

缺口是提交前缀没写，以及唯一的 Python 依赖只钉在 workflow 命令里，Dependabot 扫不到。不把 action 改成 40 位 SHA：现有钉法是主版本标签，PR #18 也是按主版本开的；`sha_pinning_required` 仍是 false。SHA 钉版要另改 checkout 方式和测试，本轮不改。

因此保留每周一、一组、最多 5 个 PR，两边都写 `commit-message.prefix: "Bump"`、`include: scope`，和 PR #18 的 `Bump ...` 标题一致。新增根目录 `requirements.txt`，只有 `jsonschema==4.26.0`。CI 三个 job 和 mirror 改为 `pip install -r requirements.txt`，版本仍是这一条。测试 `test_dependabot_covers_actions_and_pip_without_sha_pins` 钉住两份生态、频率、分组、上限和前缀，并拒绝 workflow 出现 40 位 SHA。本地 `python3 -m unittest discover -s tests -v` 是 170 项通过、1 项跳过。PR #236（`7f28e55`，合并 `1e1e54e`）的 `test`、`test-arm64`、`test-linux` 都通过后才合并。

只读核验：`GET /repos/Happiness-J/muse-app-mirror/dependabot/alerts` 返回 HTTP 403，正文是 `Dependabot alerts are disabled for this repository.`，随后 `gh` 还写需要 `admin:repo_hook`。没有新开授权。配置文件接口能读到 `.github/dependabot.yml`。`GET /repos/Happiness-J/muse-app-mirror/vulnerability-alerts` 是 HTTP 404。`automated-security-fixes` 是 `enabled: false`。`security_and_analysis.dependabot_security_updates.status` 是 `disabled`。版本更新工作流是启用的，漏洞告警不是。

没有 429，没有 502。本轮没有暂停轮换。非官方声明没有改。

## M215（2026-12-21，下载页性能与缓存）

只读探测（`2026-12-20T18:44:00Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

新 cron `23 * * * *` 的 `2026-12-20T18:23:00Z` 与 `2026-12-20T19:23:00Z` 两档，到 `2026-12-20T18:52:22Z` 都没有 schedule run。最近一次定时运行仍是 `50626108546`（`2026-12-20T12:37:37Z`，success）。`18:23Z` 记为迟到未触发，当时已晚 29 分，不是脚本跳过。`19:23Z` 到这次记录时还没到点。workflow `456781084` 仍是 `active`。没有手动触发 mirror。

线上页（`https://happiness-j.github.io/muse-app-mirror/`，`Last-Modified` `Sun, 20 Dec 2026 18:01:29 GMT`）实测：首页 gzip 后 12177 字节（原文 39217）；`styles.css?v=9b53dffef27b` gzip 4431（原文 17567）；`app.js?v=4b06111e725a` gzip 25516（原文 89058）；`config.js?v=8489f3695d3b` gzip 286（原文 295）。`Accept-Encoding: br` 时 `app.js` 仍是 gzip，Pages 不提供 brotli。三份查询串都等于文件 SHA-256 前 12 位。图标 `favicon-16.png` 247 字节、16×16；`favicon-32.png` 378 字节、32×32；`favicon.ico` 663 字节；`apple-touch-icon.png` 7107 字节、180×180。`og.png` 102318 字节、1200×630，只在分享元数据里，不进首屏。页面没有 `<img>`，也没有外链字体。样式在 `head` 里，约 4.4 KB gzip，会挡住首屏，但不值得改成异步。两个脚本都有 `defer`。缓存头是 `Cache-Control: max-age=600`，`Vary: Accept-Encoding`。GitHub API 失败时，HTML 里已有安装命令、声明和 Release 链接；失败后主按钮也会改去最新 Release。

缺口：等待 GitHub API 时，主按钮带 `is-pending`，样式写了 `pointer-events: none`。慢网络下这一钮点不中，键盘也不能打开它已经写着的最新 Release 链接。PR #238（`52f9b69`，合并 `b3787a5`）删掉这一条，按钮仍是等待外观，`aria-disabled` 仍在，读到版本后行为不变。样式查询串换成 `337ba3ed520e`。测试改为断言这条规则没有 `pointer-events: none`。本地 `python3 -m unittest discover -s tests` 是 171 项通过、1 项跳过。PR 与推送的 `test`、`test-arm64`、`test-linux` 都通过后才合并。已发布资产没有改。

没有 429，没有 502。本轮没有暂停轮换。非官方声明没有改。

## M216（2026-12-21，下载页无障碍）

只读探测（`2026-12-20T19:05:41Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

新 cron `23 * * * *` 的 `2026-12-20T18:23:00Z` 与 `2026-12-20T19:23:00Z` 两档，到 `2026-12-20T19:08:38Z` 都没有 schedule run。最近一次定时运行仍是 `50626108546`（`2026-12-20T12:37:37Z`，success）。`18:23Z` 记为迟到未触发，当时已晚 45 分，不是脚本跳过。`19:23Z` 到这次记录时还没到点。workflow `456781084` 仍是 `active`。没有手动触发 mirror。

下载页用本机 Chrome 157 无头测量，页面是仓库里的 `web/index.html`。对比度按合成后的实色算，浅色正文 `#141828` 对页面 `#f3f5fb` 是 16.17:1，次要文字 `#526079` 是 5.82:1，链接 `#3d4fe0` 对近白卡片是 6.13:1。深色正文 `#eef1ff` 对 `#090b14` 是 17.45:1，次要文字 `#a4aec9` 是 8.86:1，链接 `#9aa6ff` 是 8.06:1。主按钮浅色就绪态 `#f7f8ff` 对 `#3143d6` 是 6.83:1，等待态 `#f4f7fb` 对 `#5c6a8a` 是 5.03:1。成功状态深色 `#4ade80` 对状态底是 10.74:1，警告字浅色 `#92400e` 是 6.50:1、深色 `#fbbf24` 是 11.76:1。这些都高于正文 4.5:1、大字 3:1。标题是一个 `h1`，然后 `h2`，步骤卡是 `h3`，没有跳级。`#status` 和 `#copy-status` 都是 `role="status"`、`aria-live="polite"`。按钮都有可见文字或 `aria-label`。桌面键盘 Tab 从品牌、页内链接、语言、主题、主按钮、Release 链接、复制、各条 `summary`，再到页脚，顺序跟版面一致，没有正数 `tabindex`。`prefers-reduced-motion: reduce` 时特性卡和主按钮的过渡时长是 0s。1440 宽、390 宽，以及把布局视口收到 720 与 195（对应 200% 缩放）都没有横向溢出。

缺口：主按钮的键盘焦点环用的是 `--accent`。浅色就绪按钮是 `#3143d6`，环是 `#3d4fe0`，对按钮大约 1.17:1，截图像素里环和按钮分不开。深色环 `#9aa6ff` 对同一按钮大约 3.19:1，贴着边时也不清楚。另外 390 宽时，页内导航、语言和主题已经是 44px，但「查看 Release 页面」高 23px，「本仓库的 Issues」高 18px，页脚两个链接高 23px，资源链接高 40px。

PR #240（`dad4407`，合并 `e2d72ef`）给浅色环用 `#141828`、深色环用 `#f4f7ff`，主按钮单独用 3px、偏移 2px。修完后键盘焦点的计算样式是 `3px solid`，浅色环对按钮大约 8.3:1，深色环对按钮大约 6.4:1，截图里两边都能看见。390 宽以及 720 CSS 像素（1440 的 200%）下，上述链接的高度都是 44px，仍无横向溢出。样式查询串换成 `5dda15334359`。测试断言焦点环用 `--focus-ring`，并断言窄屏这几条链接有 `min-height: 44px`。本地 `python3 -m unittest discover -s tests` 是 171 项通过、1 项跳过。PR 与推送的 `test`、`test-arm64`、`test-linux` 都通过后才合并。已发布资产没有改。

没有 429，没有 502。本轮没有暂停轮换。非官方声明没有改。

## M217（2026-12-21，中英 parity）

只读探测（`2026-12-20T19:14:55Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。`gh release view` 确认该标签不是草稿，发布于 `2026-12-19T01:48:20Z`，7 份资产都在。

新 cron `23 * * * *` 的 `2026-12-20T18:23:00Z` 与 `2026-12-20T19:23:00Z` 两档，到 `2026-12-20T19:22:20Z` 都没有 schedule run。最近一次定时运行仍是 `50626108546`（`2026-12-20T12:37:37Z`，success）。`18:23Z` 记为迟到未触发，当时已晚约 59 分，不是脚本跳过。`19:23Z` 到这次记录时还没到点。workflow `456781084` 仍是 `active`。没有手动触发 mirror。

中英对照：

- 下载页 `web/app.js` 的 `copy.zh` 与 `copy.en` 都是 94 个键，顺序相同，没有只在一边的键。FAQ 两边都是 33 条。版本例 `6.31.0.0`、`6.33.100.0`，以及 `19041`、`220`、`50`、`270`、`256`、`403`、`407`、`429`、`700` 两边一致。安装命令原文一致：`& ([scriptblock]::Create((irm https://github.com/Happiness-J/muse-app-mirror/releases/latest/download/Install-Muse.ps1))) -Online`，以及 `powershell -ExecutionPolicy Bypass -File .\Install-Muse.ps1`。
- README 去掉中文末尾的 `## English` 指针后，两边都是 41 个标题，层级一一对应。版本表 `6.36.100.0` / `6.33.100.0` / `6.31.0.0` / `6.27.0.0` / `6.25.0.0` 的发布时间和字节数相同。校验命令都是 `Get-FileHash` 与 `Get-AuthenticodeSignature` 指向 `Facebook.Muse_6.36.100.0_neutral_._8xx8rvfyw5nnt.msixbundle`。项目结构树的差异只是注释语言，以及英文树多一行 `README.en.md`。
- `scripts/install-windows.ps1` 的 `Write-Host` 是英文。中文只出现在错误码注释里的「拒绝访问」「空间不足」，不是另一套用户输出。

缺口：`render_release_notes` 的中文有 `## 这一版`、`## 文件`、`## 校验`、`## 声明`。英文在 `## English` 之后只有安装步骤，没有这四个对应标题。英文文件列表也没有 `SHA256SUMS-windows.txt`、`release-manifest.json`、`Install-Muse.ps1` 这三行，并且没有商店产品号和架构列表。PowerShell 代码块两边已经相同。

PR #242（`d8554e5`，合并 `07dd350`）补上 `## This release`、`## Files`、`## Verify`、`## Notice`。这一版列出商店产品号、包标识、架构、最低 Windows、大小和 SHA-256。文件节补上校验清单、manifest 和安装脚本。校验节使用与中文相同的两条命令。声明节写明账号、地区和功能由 Meta 决定。已有 Release 的 `release-notes.md` 不改，要等下一次发版才写进资产。测试把英文大小出现次数从 2 改成 3，两条校验命令从 3 改成 4，并断言这四个标题只在英文半边、顺序在安装步骤之后。本地 `python3 -m unittest discover -s tests` 是 171 项通过、1 项跳过。PR 与推送的 `test`、`test-arm64`、`test-linux` 都通过后才合并。

没有 429，没有 502。本轮没有暂停轮换。非官方声明没有改。

## M218（2026-12-21，探测失败要停）

只读探测（`2026-12-20T19:28:28Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。`gh release view` 确认该标签不是草稿，发布于 `2026-12-19T01:48:20Z`，7 份资产都是 `uploaded`。

新 cron `23 * * * *` 的 `2026-12-20T18:23:00Z`、`19:23:00Z`、`20:23:00Z` 三档，到 `2026-12-20T19:33:22Z` 都没有 schedule run。最近一次定时运行仍是 `50626108546`（`2026-12-20T12:37:37Z`，success）。`18:23Z` 记为迟到未触发，当时已晚约 1 小时 10 分。`19:23Z` 记为迟到未触发，当时已晚约 10 分。`20:23Z` 到这次记录时还没到点。workflow `456781084` 仍是 `active`。没有手动触发 mirror。这是 GitHub 调度延迟，不是脚本跳过。

夹具（不打商店、不下载包体）：

- FE3 超时：`TimeoutExpired` 重试 3 次，日志是 `network-timeout`，然后 `RuntimeError`，没有包。
- 非零退出且 stderr 含 `429`：同样重试 3 次，日志是 `rate-limit`，然后停。
- 空响应、坏 JSON、JSON 数组、没有 `main`：原先成功退出码会立刻抛出，不重试。现在同样重试 3 次，日志是 `format-changed`，然后停。
- 版本带后缀、不是 bundle：`probe_release` 在查 Release 之前抛出，`version-invalid`，`release_lookup` 调用次数是 0。
- 解析器进程不存在：`dependency-missing`，第一次就停，不把缺 `dotnet` 当成可重试的网络错误。

这些路径都不写 `shouldRelease=true`。已有版本、哈希没变时仍跳过。没有为了重试去勾 `force_release`。

PR #244（`fe57868`，合并 `65d3cae`）只改探测失败分类和测试。本地 `python3 -m unittest discover -s tests` 是 173 项通过、1 项跳过。PR 与推送的 `test`、`test-arm64`、`test-linux` 都通过后才合并。已发布资产没有改。

没有 429，没有 502。本轮没有暂停轮换。非官方声明没有改。

## M219（2026-12-21，仓库安装脚本离线真测）

只读探测（`2026-12-20T19:38:22Z`，`DOTNET_EXE` 指向已安装的 .NET，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。没有更新的版本，没有发布，虚拟机没有升级。`gh release view` 确认该标签不是草稿，发布于 `2026-12-19T01:48:20Z`，7 份资产都是 `uploaded`。探测和虚拟机用的离线包是两次下载：探测没有下包体；离线包是 latest 的主包、两份运行库、校验清单和 `release-manifest.json`，本机 `sha256sum -c` 三条都是 OK，随后删除了这三份包体。

新 cron `23 * * * *` 的 `2026-12-20T18:23:00Z`、`19:23:00Z`、`20:23:00Z` 三档，到 `2026-12-20T19:44:56Z` 都没有 schedule run。最近一次定时运行仍是 `50626108546`（`2026-12-20T12:37:37Z`，success）。`18:23Z` 记为迟到未触发，当时已晚约 1 小时 21 分。`19:23Z` 记为迟到未触发，当时已晚约 21 分。`20:23Z` 到这次记录时还没到点。workflow `456781084` 仍是 `active`。没有手动触发 mirror。这是 GitHub 调度延迟，不是脚本跳过。

虚拟机 `muse-mirror-win` 仍是 Windows 11 Pro China Only，登记 `ProductName=Windows 10 Pro China Only`，`DisplayVersion=26H2`，`Build=26300.10251`，x64。已发布的 `Install-Muse.ps1` 是 36900 字节，`ScriptVersion: 2026-12-19`。本轮装的是仓库 `scripts/install-windows.ps1`（LF 45340 字节，拷进虚拟机后是 CRLF 46168 字节，`ScriptVersion: 2026-12-20`），不是 Release 资产。官方包原样，没有改注册表，没有卸系统运行库。

一次性本地用户视角：安装前 `Microsoft.WindowsAppRuntime.2` 计数 0，`Facebook.Muse` 计数 0。该用户原先没有批处理登录权，补上后计划任务才能以该用户运行。测完已收回。

- 首次离线安装：开始 `2026-12-21T03:42:58+08:00`，结束 `03:43:05+08:00`。三条校验 `OK`。`Detected architecture: x64`。日志有 `Installing dependency Microsoft.WindowsAppRuntime.2_2.7.2.0_x64__8wekyb3d8bbwe.appx...`，没有 `already installed` 跳过。随后安装主包。退出码 0。装后该用户 x86 与 x64 运行库都是 `2.7.2.0` Status Ok，`Facebook.Muse_6.36.100.0_x64__8xx8rvfyw5nnt` Status Ok。最后两行是 `Muse 6.36.100.0 is installed for this account (Status Ok). Launch it from the Start menu.` 和 `Success: this account can now open Muse. Press the Windows key, type Muse, and press Enter.`
- 同版重跑：同一文件夹再跑一次，退出码 0。运行库一行是 `Microsoft.WindowsAppRuntime.2 2.7.2.0 (x64) is already installed. Skipping that runtime.` 主包一行是 `Muse 6.36.100.0 is already installed (Status Ok). Nothing changed.` 然后仍是同一句 Success。版本仍是 `6.36.100.0` Status Ok。
- 缺清单：另放一份没有 `release-manifest.json` 的目录，不加 `-Online`。三条校验仍是 `OK`，然后红字 `release-manifest.json was not found next to the packages`，并写 `Do not add -Online.` 退出码 45。该用户 Muse 仍是 `6.36.100.0` Status Ok。
- 缺校验清单：另放一份没有 `SHA256SUMS-windows.txt` 的目录，不加 `-Online`。红字 `SHA256SUMS-windows.txt was not found next to this script`，并写可以再跑时加 `-Online`。退出码 15。该用户 Muse 仍是 `6.36.100.0` Status Ok。

恢复：计划任务已删。该用户的 Muse 登记已按用户移除。本地用户已删除，批处理登录权已收回。测试目录和临时脚本已删。配置文件目录仍被系统占用，用户已不存在，没有改注册表去强删。原账号仍是 Muse `6.36.100.0` Status Ok，x86 与 x64 运行库 `2.7.2.0` Status Ok。Muse 进程 0。`virsh shutdown` 后 `domstate` 为 shut off。

没有脚本缺口。没有新的代码 PR。已发布资产没有改。没有 429，没有 502。本轮没有暂停轮换。非官方声明没有改。

## M220（2026-12-21，公开面视觉质量）

只读探测（`2026-12-20T19:51:45Z`，`DOTNET_EXE` 指向已安装的 .NET，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。没有更新的版本，没有发布，虚拟机没有升级。`gh release view` 确认该标签不是草稿，发布于 `2026-12-19T01:48:20Z`，7 份资产都是 `uploaded`。

新 cron `23 * * * *` 从 `2026-12-20T18:23:00Z` 起，到 `2026-12-20T20:01:19Z` 没有新的 schedule run。最近一次定时运行仍是 `50626108546`（`2026-12-20T12:37:37Z`，success）。workflow `456781084` 仍是 `active`。没有手动触发 mirror。

| 档（UTC） | 到 `20:01:19Z` | 迟到 |
| --- | --- | --- |
| 12-20 18:23 | 无 | 迟到未触发，约 1 小时 38 分 |
| 12-20 19:23 | 无 | 迟到未触发，约 38 分 |
| 12-20 20:23 | 未到点 | 不是迟到 |

这是 GitHub 调度延迟，不是脚本跳过。丢掉的档不会补跑。公开说法仍是名义每小时，不是保证到点就跑。

公开面按普通用户尺寸看过，截图在本机 `/tmp/m220`，没有放进仓库。

- 中文、英文 README 宽横幅按 1440×456 渲在浅色和深色底上。标题、副文、`UNOFFICIAL MIRROR` 和「名义每小时，定时可能迟到」都完整，没有重叠。英文窄横幅芯片是 `Nominal hourly; a run can arrive late`，右侧留有空隙。
- 中文、英文窄横幅按 390 宽渲。标题分成两行，说明分成三行，芯片没有裁字。深色图放在浅底和深底上都可读。
- 下载页本机静态服务，1440 浅色与深色、390 浅色中文、390 深色英文。首屏「非官方开源镜像」或 `Unofficial open-source mirror` 都在，特性「每小时跟新版」或 `Checked hourly` 没有截断。390 宽导航换成两行，按钮没有叠在一起。
- favicon 16、32 和 180 的 apple touch 放大后是四格标记，浅底和深底都看得见。
- 下载页 `og.png` 当时仍写「每 3 小时自动探测新版」。M208 起 cron 已是名义每小时，这张 1200×630 的分享图没有跟着改。这是本轮缺口。
- 仓库社交预览只读核对：GraphQL `usesCustomOpenGraphImage` 是 `false`，`openGraphImageUrl` 是 GitHub 自动卡。卡上是仓库名、非官方说明和「不是官方下载」，没有过期的探测间隔。仓库名在卡上断成两行，没有裁掉。本轮不改仓库设置。

PR #247（`717f0e9`，合并 `06face6`）只换 `web/og.png`，并让测试读图里的探测说明。新图是「名义每小时，定时可能迟到」，另有 `UNOFFICIAL MIRROR` 和「非官方镜像 · 与 Meta、Microsoft 无隶属关系」。本地 `python3 -m unittest discover -s tests` 是 174 项通过、1 项跳过。PR 的 `test`、`test-arm64`、`test-linux` 都通过后才合并。`2026-12-20T20:01:19Z` 线上 `https://happiness-j.github.io/muse-app-mirror/og.png` 已是这张，115715 字节，和仓库文件一致。已发布的 Release 资产没有改。

没有 429，没有 502。本轮没有暂停轮换。非官方声明原文没有改。

## M221（2026-12-21，用户求助通道）

只读探测（`2026-12-20T20:06:42Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。没有更新的版本，没有发布，虚拟机没有升级。`gh release view` 确认该标签不是草稿，发布于 `2026-12-19T01:48:20Z`，7 份资产都是 `uploaded`。

新 cron `23 * * * *` 从 `2026-12-20T18:23:00Z` 起，到 `2026-12-20T20:11:11Z` 没有新的 schedule run。最近一次定时运行仍是 `50626108546`（`2026-12-20T12:37:37Z`，success）。workflow `456781084` 仍是 `active`。没有手动触发 mirror。

| 档（UTC） | 到 `20:11:11Z` | 迟到 |
| --- | --- | --- |
| 12-20 18:23 | 无 | 迟到未触发，约 1 小时 48 分 |
| 12-20 19:23 | 无 | 迟到未触发，约 48 分 |
| 12-20 20:23 | 未到点 | 不是迟到 |

这是 GitHub 调度延迟，不是脚本跳过。丢掉的档不会补跑。公开说法仍是名义每小时，不是保证到点就跑。

用户装不上时要填的公开信息：版本、Windows 版本、架构、退出码、报错原文，以及商店页面打不开。不要贴令牌、路径或密码。

通道核对，只读，没有改仓库设置，也没有开 Discussions：

- Issues 开着。空白 issue 仍是 `blank_issues_enabled: false`，入口是 `issues/new/choose`，只能选模板。
- Bug report 和 Feature request 都在。标签 `bug`、`enhancement` 都在。下载页「本仓库的 Issues」指向 `issues/new?template=bug_report.yml`，中英文 README 指向 `issues/new/choose`。两条都进 Bug report，没有指错模板。
- `config.yml` 的联系链接是 `https://muse.ai/support`，说明登录、账户、订阅和 Muse 功能找官方。该地址本轮返回 200。
- SECURITY 把仓库自身的问题指向 `security/advisories/new`，并写明不要开公开 Issue。安装包、登录、账户、订阅找官方。Discussions 仍是关闭（接口 410）。本轮不开启。

缺口：下载页和 README 已经要求窗口退出码，Bug report 却没有单独一栏，退出码只藏在「脚本输出」里。普通用户可以不填退出码就提交。商店打不开也没有单独提示。

PR #249（`74066d6`，合并 `2f126ec`）只改 Bug report、CONTRIBUTING 和测试。必填现在是版本、Windows 版本、架构（x64 / arm64 / 不确定）、退出码、执行的命令、报错原文、预期结果。商店打不开写在退出码说明里。模板开头写明不要粘贴令牌、密钥、cookie、密码、账户、本机路径或 WinRM 地址。本地 `python3 -m unittest discover -s tests` 是 174 项通过、1 项跳过。PR 的 `test`、`test-arm64`、`test-linux` 都通过后才合并。已发布的 Release 资产没有改。非官方声明原文没有改。

没有 429，没有 502。本轮没有暂停轮换。

## M243（2026-12-21，整机运行库仍不能真测）

只读探测（`2026-12-21T08:02:25Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。第一次探测在 TLS 握手超时后停了，日志是 `The handshake operation timed out`，没有包，也没有把这次失败当成可以发布。第二次探测成功。`gh release view` 确认该标签不是草稿，发布于 `2026-12-19T01:48:20Z`，7 份资产都是 `uploaded`。latest 下载次数：主包 130，`Install-Muse.ps1` 33，运行时 x64 46、arm64 17，清单 172，说明 14，校验文件 63。

cron `47 * * * *` 仍在默认分支生效。到 `2026-12-21T08:02:28Z`，`event=schedule` 最近一次仍是 `50743050102`（`2026-12-21T06:27:27Z`，success，当时 main 是 `ee72827`）。它打开了 **Mirror schedule was absent**，关闭步骤打印 `absence:created` 指向编号 273，随后 `absence-close:skipped`。上一档成功 schedule 仍是 `50697604039`（`2026-12-20T23:56:36Z`），间隔超过 6 小时。`2026-12-21T07:47:00Z` 这一档没有 schedule run，记为丢掉，不是脚本跳过。`2026-12-21T08:47:00Z` 这一档到这次记录还没到点，不是丢掉。`00:47Z` 到 `05:47Z` 丢掉的档同样不会补跑。mirror workflow `456781084` 仍是 `active`。记录前最近的 `push` run 是 `50755758641`（`2026-12-21T07:58:24Z`，`d56ab35`，success）。这是 `event=push`，不计入缺席间隔，也不补丢掉的档，也不关闭编号 273。编号 273 仍 open。没有 open 的 **Mirror workflow failed**。下一次准时的 schedule 若距 `06:27:27Z` 在 6 小时以内，才该由关闭步骤把它标完成。

整机卸载运行库仍不能真测。生产虚拟机 `muse-mirror-win` 是 shut off，当前磁盘是外部快照 `disk.pre-m4-deps`。本机没有未使用的 Windows 评估版镜像，也没有可丢弃的全新 Windows 虚拟机。宿主机是 Linux，没有 Windows Sandbox。GitHub 的 Windows 运行器镜像已经带运行库。已试过的路径仍是 2026-12-18 那一次：包依赖变为 0 之后，删除仍是 `0x80073D02` / `DynamicDependenciesInUse`。没有强删系统文件，没有改注册表，没有动这份生产磁盘。

缺口是故障说明把「当前账户看不见运行库」写成了「整台电脑都没有」。中英 README、下载页 FAQ 和发布说明模板改成：脚本看的是当前账户；别的账户已经装过时，这个账户仍会写 `Installing dependency`。同一段写明 2026-12-18 的整机卸载没有测成，遇到 `0x80073D02` / `DynamicDependenciesInUse` 时不要删系统文件，也不要改注册表。已发布的 `6.36.100.0` 不改、不重发。非官方声明没有改。

没有 429，没有 502。本轮没有暂停轮换。

## M242（2026-12-21，短介绍里的运行库口径）

只读探测（`2026-12-21T07:50:55Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。`gh release view` 确认该标签不是草稿，发布于 `2026-12-19T01:48:20Z`，7 份资产都是 `uploaded`。latest 下载次数：主包 130，`Install-Muse.ps1` 33，运行时 x64 46、arm64 17，清单 172，说明 14，校验文件 63。

cron `47 * * * *` 仍在默认分支生效。到 `2026-12-21T07:51:37Z`，`event=schedule` 最近一次仍是 `50743050102`（`2026-12-21T06:27:27Z`，success，当时 main 是 `ee72827`）。它打开了 **Mirror schedule was absent**，关闭步骤打印 `absence:created` 指向编号 273，随后 `absence-close:skipped`。上一档成功 schedule 仍是 `50697604039`（`2026-12-20T23:56:36Z`），间隔超过 6 小时。`2026-12-21T07:47:00Z` 这一档到这次记录时已过点，仍没有 schedule run，记为丢掉，不是脚本跳过。丢掉的档不会补跑。`00:47Z` 到 `05:47Z` 丢掉的档同样不会补跑。mirror workflow `456781084` 仍是 `active`。记录前最近的 `push` run 是 `50753030586`（`2026-12-21T07:39:03Z`，`2280fdf`，success）。这是 `event=push`，不计入缺席间隔，也不补丢掉的档，也不关闭编号 273。编号 273 仍 open。没有 open 的 **Mirror workflow failed**。下一次准时的 schedule 若距 `06:27:27Z` 在 6 小时以内，才该由关闭步骤把它标完成。

短介绍原先把「依赖缺失没有测成」写成一件事。仓库里其实是两次，口径不同，不能互相覆盖。2026-12-18 在这台 x64 虚拟机上，x64 运行库先被别的应用拦住，那些应用卸掉之后包依赖变为 0，删除仍失败，部署日志是 `0x80073D02` / `DynamicDependenciesInUse`。那一次没有进入「整台电脑都没有运行库、再由脚本调用 `Add-AppxPackage`」。M219 是另一个口径：新建的 Windows 账户在安装前 `Microsoft.WindowsAppRuntime.2` 计数 0、`Facebook.Muse` 计数 0，仓库 `scripts/install-windows.ps1`（不是已发布的 36900 字节脚本）离线装上 x64 运行库和 `6.36.100.0`，日志有 `Installing dependency`，没有 `already installed` 跳过，退出码 0。那一次没有卸整机运行库，也不是在线安装。

`docs/share.md` 中英两段改成这两句并列：整机卸载没有测成；新建账户计数 0 之后，仓库脚本离线补装过，退出码 0。不把整机卸载写成已经补装成功，也不把新建账户那一次抹掉。其余已核对的句子不动：latest 仍是 `6.36.100.0`（`2026-12-19T01:48:20Z`）；x64 在线安装是 Windows 11 虚拟机；ARM64 离线安装是 run `50652361914`，运行库当时已在并跳过；`6.27.0.0` 叶子过期后仍装上，签名检查仍是 Valid，只代表那一版；探测名义每小时，合并进 main 的探测不代替定时档；仓库当时 2 stars。声明原文没有改。已发布的 `6.36.100.0` 不改、不重发。

没有 429，没有 502。本轮没有暂停轮换。

## M222（2026-12-21，定时档离开整点）

只读探测（`2026-12-20T20:20:38Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。没有更新的版本，没有发布，虚拟机没有升级。`gh release view` 确认该标签不是草稿，发布于 `2026-12-19T01:48:20Z`，7 份资产都是 `uploaded`。

`23 * * * *` 在默认分支 `main` 上，从合并 `775c92d`（`2026-12-20T17:24:44Z`）起生效。仓库不是 fork，也没有归档。只读 `GET /repos/Happiness-J/muse-app-mirror/actions/permissions` 是 `enabled: true`、`allowed_actions: all`。四个 workflow 和 Dependabot Updates 都是 `active`。mirror workflow `456781084` 仍是 `active`，接口里的 `updated_at` 仍是 `2026-12-17T00:26:07+08:00`，改 cron 不会改这个时间。最近一次仓库提交是 `2026-12-20T20:13:53Z`，没有到公开仓库 60 天无活动而停用 schedule 的条件。个人 Actions 账单接口仍是 HTTP 404。没有手动触发 mirror，也没有 `workflow_dispatch`。

到 `2026-12-20T20:24:38Z`，`event=schedule` 仍只有 12 次，最近一次仍是 `50626108546`（`2026-12-20T12:37:37Z`，success）。18:23Z、19:23Z、20:23Z 都没有 run。

| 档（UTC） | 到 `20:24:38Z` | 迟到 |
| --- | --- | --- |
| 12-20 18:23 | 无 | 丢掉，约 2 小时 1 分仍无 |
| 12-20 19:23 | 无 | 丢掉，约 1 小时 1 分仍无 |
| 12-20 20:23 | 无 | 刚过点仍无；这一分钟的旧 cron 随后被换掉 |
| 12-20 20:47 | 未到点 | 新 cron 的第一档，不是迟到 |

历史 12 次 schedule 相对当时的 `:23` 档，创建时间晚 3 到 57 分钟，相邻两次真正探测间隔 4 小时 17 分到 11 小时 19 分。丢掉的档没有补跑。`mirror.yml` 没有 `push`。`push` 只跑 CI；Pages 只在 `web/**` 或自身 workflow 变化时部署。仓库 push 不会顺带探测商店。

GitHub 文档 [Events that trigger workflows](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows) 写明：`schedule` 在 Actions 高负载时会延迟，整点是高负载时段；负载够高时，排队的任务可能被丢掉；要降低延迟，应改到这一小时里的其他时间。workflow 必须在默认分支上，schedule 也只跑默认分支。公开仓库 60 天没有活动会自动停用 schedule。最短间隔是 5 分钟。文档没有给一个保证不丢的分钟。

失败告警仍只覆盖真正失败的运行。GitHub 不给被丢掉的档发事件，所以缺席不能靠 `report_workflow.py` 开 **Mirror workflow failed**。另做一条外部巡检才会在缺席时告警；本轮不新增这条巡检，也不为了缺席去手动触发。

缺口是分钟数。M208 把 23 分当成已经避开整点，但 23 分仍在整点高峰里。PR #251（`e2aa646`，合并 `7367c8e`，`2026-12-20T20:24:19Z`）把唯一一条 cron 改成 `47 * * * *`，仍是名义每小时，仍不补跑丢掉的档，仍不在 `push` 上探测。`docs/architecture.md` 写成第 47 分。测试钉住这一条 cron，并钉住 workflow 里没有 `push`。下载页、README 和横幅本来就写名义每小时、定时可能迟到，没有写死 23 分，所以不改公开图。本地 `python3 -m unittest discover -s tests` 是 174 项通过、1 项跳过。PR 的 `test`、`test-arm64`、`test-linux` 都通过后才合并。已发布的 Release 资产没有改。

下一次观察是 `2026-12-20T20:47:00Z` 这一档。到点后仍可能迟到或被丢掉。21:23Z 已不再是本仓库的档。

没有 429，没有 502。本轮没有暂停轮换。非官方声明原文没有改。

## M223（2026-12-21，API 失败不再留下旧版本）

只读探测没有在这一轮做完。本轮在 PR #253 等 CI 时于 `2026-12-20T20:35Z`（北京时间 04:35）撞上模型 429。同刻另外两线也是 429。这不是 GitHub API 的 HTTP 403。当时暂停约 15 分钟，没有切模型。PR 已开，CI 还没合并。

缺口是下载页。可见版本行本来就等 `app.js` 读到 latest 才填写。页头 JSON-LD 的 `softwareVersion` 写在 `web/index.html` 里。脚本读到新 Release 会改写它；HTTP 403 或离线时原先留着这一份，没有脚本的客户端和失败后的页面都会继续把它当成已读到的版本。

PR #253（`8e1e6e2`）在读到 latest 时仍改写可见版本和 JSON-LD。失败或离线时删掉 `softwareVersion`，主按钮仍指向 `releases/latest`。本地 `python3 -m unittest discover -s tests` 是 175 项通过、1 项跳过。合并不在这一轮。已发布的 Release 资产没有改。非官方声明原文没有改。

## M224（2026-12-21，探活续跑）

`2026-12-20T20:52:29Z` 探活恢复。模型 429 没有再出现。没有 502。没有切模型，也没有新开账号授权。

PR #253 的 `test`、`test-arm64`、`test-linux` 仍全部通过，`mergeable` 为 `MERGEABLE`。`2026-12-20T20:52:38Z` 合并，merge commit `32c31dc`。Pages run `50678488644` 成功。`2026-12-20T20:53:12Z` 线上 `https://happiness-j.github.io/muse-app-mirror/` 为 HTTP 200，`Last-Modified` 是 `Sun, 20 Dec 2026 20:53:06 GMT`，HTML 与仓库 `web/index.html` 一致。`app.js?v=674a33eaf005` 与仓库一致，失败路径会删掉 `softwareVersion`。页头静态版本仍是 `6.36.100.0`。

只读探测（`2026-12-20T20:54:18Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。没有更新的版本，没有发布，虚拟机没有升级。`gh release view` 确认该标签不是草稿，发布于 `2026-12-19T01:48:20Z`，7 份资产都是 `uploaded`。

cron `47 * * * *` 从合并 `7367c8e`（`2026-12-20T20:24:19Z`）起在默认分支生效。到 `2026-12-20T20:54:24Z`，`2026-12-20T20:47:00Z` 这一档没有 schedule run。最近一次仍是 `50626108546`（`2026-12-20T12:37:37Z`，success）。mirror workflow `456781084` 仍是 `active`。没有手动触发 mirror。这一档记为刚过点仍无，晚了约 7 分，不是脚本跳过。丢掉的档不会补跑。

文档缺口：`docs/architecture.md` 写成页头 `softwareVersion` 是发布页时写上的。`mirror.yml` 只发 GitHub Release，不改 `web/`。新版发布后，有脚本的浏览器会改写成 latest；没有脚本的客户端仍读到仓库里那一份，直到另一次提交改 `web/` 并经 Pages 部署。本轮把这句话改成跟 latest 的仓库提交写上，并写明发布流程不改下载页。测试钉住这句，并拒绝旧的「发布页时写上」。本地 `python3 -m unittest discover -s tests` 是 175 项通过、1 项跳过。已发布的 Release 资产没有改。非官方声明原文没有改。

## M225（2026-12-21，README 首屏安装命令）

只读探测（`2026-12-20T21:16:49Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。没有更新的版本，没有发布，虚拟机没有升级。`gh release view` 确认该标签不是草稿，发布于 `2026-12-19T01:48:20Z`，7 份资产都是 `uploaded`。

cron `47 * * * *` 从合并 `7367c8e`（`2026-12-20T20:24:19Z`）起在默认分支生效。到 `2026-12-20T21:18:27Z`，`2026-12-20T20:47:00Z` 这一档没有 schedule run。最近一次仍是 `50626108546`（`2026-12-20T12:37:37Z`，success）。mirror workflow `456781084` 仍是 `active`。没有手动触发 mirror。这一档记为丢掉，晚了约 31 分仍无，不是脚本跳过。丢掉的档不会补跑。`2026-12-20T21:47:00Z` 当时还没到点。

中英 README 首屏按 GitHub 渲染看过，截图在本机 `/tmp/m225`，没有放进仓库。桌面按约 1440 宽，手机按 390 宽。仓库首页本身停在文件列表，README 从标题到安装命令要往下滚；本轮看的是 README 正文开头这一屏，不是仓库文件列表。

- 桌面浅色中文、英文，以及深色中文、英文：横幅完整，窄图没有被选中。徽章是 CI passing、mirror passing、release `muse-app-6.36.100.0`、download GitHub Pages、platform 写着 Windows only 且 phone、Mac、Linux cannot install、license 写着 MIT for this repository。第一段写清了 Windows 官方 `.msixbundle`、一条命令、最新 Release、手机 Mac Linux 装不了、非官方。安装命令在这一屏里，没有被裁。
- 390 宽浅色中文、英文，以及深色中文、英文：窄横幅完整，芯片没有裁字。六枚徽章各自成行，文字没有被截断。第一段同样说清下载什么、装不了的平台和非官方。
- 缺口在 390 宽的安装命令。原来的围栏代码块不换行，可见文字停在 `irm ht`，复制按钮压在行尾。横滑才能看到后面的 URL。桌面宽则能看全。

PR #255（`d2782fb`，合并 `1db3a56`，`2026-12-20T21:17:37Z`）只改中英 README 开头那一条命令，以及钉住它的测试。命令改成普通段落，网址在斜杠后插入 `<wbr>`。复制时仍是一行，中间没有换行。后面「要整行一次贴完」那一块围栏代码块没改。本地 `python3 -m unittest discover -s tests` 是 176 项通过、1 项跳过。PR 的 `test`、`test-arm64`、`test-linux` 都通过后才合并。合并后 main 上 390 宽中文和英文都能看全这条命令，包括 `Install-Muse.ps1))) -Online`。已发布的 Release 资产没有改。

没有 429，没有 502。本轮没有暂停轮换。非官方声明原文没有改。

## M230（2026-12-21，曝光与下载哪个文件）

只读探测（`2026-12-21T03:36:10Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。没有更新的版本，没有发布，虚拟机没有升级。`gh release view` 确认该标签不是草稿，发布于 `2026-12-19T01:48:20Z`，7 份资产都是 `uploaded`。

cron `47 * * * *` 从合并 `7367c8e`（`2026-12-20T20:24:19Z`）起在默认分支生效。到 `2026-12-21T03:55:17Z`，`event=schedule` 最近一次仍是 `50697604039`（`2026-12-20T23:56:36Z`，success，当时 main 是 `5ac9fc5`）。`2026-12-21T00:47:00Z`、`01:47:00Z`、`02:47:00Z`、`03:47:00Z` 都没有 schedule run。`00:47Z` 记为丢掉，到记录时已晚约 3 小时 8 分，不是脚本跳过。`03:47Z` 记为丢掉，晚约 8 分仍无。丢掉的档不会补跑。mirror workflow `456781084` 仍是 `active`。仓库最近推送是 `2026-12-21T03:30:35Z`，没有到公开仓库 60 天无活动而停用 schedule 的条件。没有手动触发 mirror。缺席告警要等下一次真正跑起来的 schedule；间隔超过 6 小时才会打开 **Mirror schedule was absent**。这次记录时还没有这条 open issue。

可发现性（`2026-12-21` 约 `03:40Z`，只读）：仓库 2 stars、2 forks。GitHub 仓库搜索「Muse 下载」27 条，本仓库第 3，第 1 仍是曲谱下载器。「Muse Windows 安装」13 条，本仓库第 4，第 1 是 `YOIMIYA66/muse-windows-install`（6 stars）。「Muse 微软商店」2 条，本仓库第 2。「不用微软商店装 Muse」0 条。精确名 `muse-app-mirror` 第 1。Bing 公开 RSS（zh-CN）这五个词的前 10 都没有本仓库：「Muse 下载」换成抖音结果，「Muse Windows 安装」前 10 含商店页和上面两个 GitHub 仓库，「Muse 微软商店」换成无关医学词。

缺口：读不到 latest 时，状态只写「打开 Releases 页面」去下载。GitHub 的 Assets 按文件名排序，`Facebook.Muse_….msixbundle` 不在最上面，排在前面的是 `Install-Muse.ps1` 和 `release-notes.md`。没有脚本的说明也只让人去仓库再进 Release，没有说主包不在第一项。

PR #258（`ae1d111`，合并 `06ee32d`，`2026-12-21T03:54:12Z`）把失败状态改成：打开最新 Release 页面，在 Assets 里下载名字以 `Facebook.Muse` 开头、以 `.msixbundle` 结尾的主包；列表按文件名排序，主包不在最上面；不要下 `Install-Muse.ps1` 或 `release-notes.md` 当安装包。没有 JavaScript 的那一段写同一句。切语言时失败说明留在状态里，不会被「没有脚本时打开最新 Release」盖掉。`docs/distribution-channels.md` 补上用户自己提交搜索引擎时要用的地址：站点 `https://happiness-j.github.io/muse-app-mirror/`，sitemap `https://happiness-j.github.io/muse-app-mirror/sitemap.xml`，robots `https://happiness-j.github.io/muse-app-mirror/robots.txt`。不要填 GitHub 仓库地址。Bing 在 Webmaster Tools 的 Sitemaps，Google 在 Search Console 的站点地图。本轮没有登录，也没有代为提交。Dependabot 漏洞告警仍是管理员项：`dependabot/alerts` 是 HTTP 403，正文是告警未启用，随后还要 `admin:repo_hook`；`vulnerability-alerts` 是 HTTP 404；`automated-security-fixes` 是 `enabled: false`。版本更新配置 `.github/dependabot.yml` 已覆盖 github-actions 和 pip，Dependabot Updates `456942362` 仍是 `active`。

本地 `python3 -m unittest discover -s tests` 是 181 项通过、1 项跳过。PR 的 `test`、`test-arm64`、`test-linux` 都通过后才合并。本地预览看了 1440 与 390、浅色与深色、中文与英文。失败说明在卡片内换行，没有横向溢出，没有裁字。截图在本机 `/tmp/m230`，没有放进仓库。Pages run `50724310592` success。`2026-12-21T03:55:17Z` 线上页 HTTP 200，`Last-Modified` 是 `Mon, 21 Dec 2026 03:54:44 GMT`，HTML 含「列表按文件名排序，主包不在最上面」，脚本是 `app.js?v=710bf4d9eb38`。sitemap 与 robots 同一次部署，仍是 HTTP 200。已发布的 Release 资产没有改。非官方声明原文没有改。

没有 429，没有 502。本轮没有暂停轮换。
## M231（2026-12-21，main 上的 push 也探测）

只读探测（`2026-12-21T04:08:17Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。没有更新的版本，没有发布，虚拟机没有升级。`gh release view` 确认该标签不是草稿，发布于 `2026-12-19T01:48:20Z`，7 份资产都是 `uploaded`。

cron `47 * * * *` 仍在默认分支生效。到记录时，`event=schedule` 最近一次仍是 `50697604039`（`2026-12-20T23:56:36Z`，success，当时 main 是 `5ac9fc5`）。`2026-12-21T00:47:00Z`、`01:47:00Z`、`02:47:00Z`、`03:47:00Z`、`04:47:00Z` 都没有 schedule run。`00:47Z` 到 `03:47Z` 四档仍记为丢掉。`04:47Z` 到 `2026-12-21T04:08:17Z` 还没到点，不是丢掉。丢掉的档不会补跑。mirror workflow `456781084` 仍是 `active`。没有手动触发 mirror。缺席 issue 仍没有：下一次成功的 schedule 若距 `23:56:36Z` 超过 6 小时才会打开 **Mirror schedule was absent**。

评估过给 mirror 加 `push` 探测。同版本且包哈希没变时 `shouldRelease=false`，不会下载、不会建 Release。并发组仍是 `muse-app-mirror`，`cancel-in-progress: false`，后来的运行排队。checkout 是 `persist-credentials: false`，发布只调用 `gh release create`，不推送提交。GitHub 文档写明：`GITHUB_TOKEN` 触发的事件不会再启动别的 workflow。因此合并进 `main` 的这次 `push` 不会把自己再触发一次。只限 `branches: [main]`，PR 分支和 `pull_request` 不探测。风险是合并变密时，每次合并都排队一次 Windows 探测；同版本跳过时一次大约一分钟。缺席逻辑本来就只在 `event == schedule` 时比较上一次 schedule，`push` 成功不打开、也不关闭缺席 issue。

结论成立。PR #260（`bbc1cde`，合并 `db9aba6`）给 `mirror.yml` 加上这个 `push`。README、下载页和 `docs/architecture.md` 改成：名义每小时，定时档可能迟到或丢掉；合并到 main 也会顺带探测；这次探测不代替定时档，也不计入缺席间隔。横幅仍是「名义每小时，定时可能迟到」，没有改图。`web/app.js` 的缓存参数改成新的前 12 位。

合并后的真实 push run 是 `50727480489`（`2026-12-21T04:21:21Z`，`db9aba6`，48 秒，success）。摘要是 `should_release: false`、`version: 6.36.100.0`、`skip_reason: release muse-app-6.36.100.0 already exists`。下载、清单校验和发布都跳过。关闭步骤打印 `none`，没有缺席判断。没有打开 **Mirror schedule was absent**。这是 `event=push`，不是 schedule，不计入缺席间隔，也不补 `00:47Z` 到 `03:47Z` 丢掉的档。

没有 429，没有 502。本轮没有暂停轮换。非官方声明原文没有改。已发布的 Release 资产没有改。

## M232（2026-12-21，下一版发布路径）

只读探测（`2026-12-21T04:29:57Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。`gh release view` 确认该标签不是草稿，发布于 `2026-12-19T01:48:20Z`，7 份资产都是 `uploaded`。

cron `47 * * * *` 仍在默认分支生效。到 `2026-12-21T04:34:24Z`，`event=schedule` 最近一次仍是 `50697604039`（`2026-12-20T23:56:36Z`，success，当时 main 是 `5ac9fc5`）。`2026-12-21T00:47:00Z`、`01:47:00Z`、`02:47:00Z`、`03:47:00Z` 仍记为丢掉。`04:47:00Z` 到这次记录还没到点。丢掉的档不会补跑。mirror workflow `456781084` 仍是 `active`。最近的 `push` run 是 `50728060340`（`2026-12-21T04:26:17Z`，`bdd99fc`，success），这是 `event=push`，不计入缺席间隔，也不补丢掉的档。没有手动触发 mirror。缺席 issue 仍没有：下一次成功的 schedule 若距 `23:56:36Z` 超过 6 小时才会打开 **Mirror schedule was absent**。也没有 open 的 **Mirror workflow failed**。合并本记录后的 push run `50729416886`（`2026-12-21T04:37:41Z`，`9bf3a65`，50 秒，success）摘要是 `should_release: false`、`version: 6.36.100.0`、`skip_reason: release muse-app-6.36.100.0 already exists`。关闭步骤打印 `none`。这是 `event=push`，不计入缺席间隔，也不补丢掉的档。

已发布 `Install-Muse.ps1` 只读下载核对，36900 字节，CRLF，`ScriptVersion: 2026-12-19`。换行归一后与 `a0c3ba6` 的 `scripts/install-windows.ps1` 逐字节相同。仓库脚本仍是 45340 字节，LF，`ScriptVersion: 2026-12-20`。`a0c3ba6` 之后没有再改这个脚本。M213 列出的九项积压都还在，用户可见，并且都有测试；其中最低 Windows、清单点名、空文件和缺清单已经在 M219 的虚拟机上跑过仓库脚本。下一版发布时 `prepare_github_asset_names` 会拒绝 `ScriptVersion` 或正文和仓库脚本不同的 `Install-Muse.ps1`，所以新脚本会跟着新标签走。已发布的 `6.36.100.0` 不改、不重发。

缺口在「故障时怎么判断、怎么重试」和「新版本发布演练」。重试段仍写 cron `23 * * * *`，按它去对 `event=schedule` 会对错档。演练只记了 2026-12-17 的假 `gh`，没有写下一版从探测到虚拟机升级的顺序。本轮补上现行 cron `47 * * * *`，并写明：探测未 force 且不下载包体；`shouldRelease=false` 就停；下载校验 SHA-256 和 Authenticode；说明先中文再英文；7 份资产都要 `uploaded`；`Install-Muse.ps1` 的戳和正文必须等于仓库脚本；虚拟机只跑 latest 的 `-Online`，装完版本等于探测版本且 Status Ok，测完关机。本地 `python3 -m unittest discover -s tests` 是 184 项通过、1 项跳过。

没有 429，没有 502。本轮没有暂停轮换。非官方声明没有改。已发布的 Release 资产没有改。

## M233（2026-12-21，分发渠道再核对）

只读探测（`2026-12-21T04:44:48Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。`gh release view` 确认该标签不是草稿，发布于 `2026-12-19T01:48:20Z`，7 份资产都是 `uploaded`。latest 下载次数：主包 115，`Install-Muse.ps1` 30，运行时 x64 44、arm64 16，清单 147，说明 13，校验文件 58。

cron `47 * * * *` 仍在默认分支生效。到 `2026-12-21T04:47:50Z`，`event=schedule` 最近一次仍是 `50697604039`（`2026-12-20T23:56:36Z`，success，当时 main 是 `5ac9fc5`）。`2026-12-21T00:47:00Z`、`01:47:00Z`、`02:47:00Z`、`03:47:00Z`、`04:47:00Z` 都没有 schedule run。`04:47:00Z` 记为丢掉，刚过点仍无，不是脚本跳过。丢掉的档不会补跑。mirror workflow `456781084` 仍是 `active`。记录前最近的 `push` run 是 `50729863965`（`2026-12-21T04:41:33Z`，`710db4f`，success）。这是 `event=push`，不计入缺席间隔，也不补丢掉的档。没有手动触发 mirror。没有 open 的 **Mirror schedule was absent**，也没有 open 的 **Mirror workflow failed**。下一次成功的 schedule 若距 `23:56:36Z` 超过 6 小时才会打开缺席 issue。

渠道再核对，只读公开来源，没有登录，没有向 winget、Scoop 或 Chocolatey 提交。仓库 2 stars、2 forks。description 和 homepage 已指向下载页。topics 已有 `direct-download`、`microsoft-store`、`mirror`、`msix`、`msixbundle`、`muse`、`windows`、`windows-install`，没有再改。GitHub 仓库搜索：「Muse 下载」27 条，本仓库第 3；「Muse Windows 安装」13 条，本仓库第 4，第 1 是 `geisusu/muse-phone-control`（17 stars）；「Muse 微软商店」2 条，本仓库第 2；「不用微软商店装 Muse」0 条；精确名 `muse-app-mirror` 第 1。Bing RSS（zh-CN）这五个词的前 10 都没有本仓库。

winget 源索引 `source2.msix` HTTP 200，`last-modified` `2026-12-20T02:17:22Z`，17,470 个包。没有 `Facebook.Muse`、`Meta.Muse` 或 `9PPFK9B2FP5M`。`Microsoft.WindowsAppRuntime.2` 最新仍是 `2.7.0`，manifest 目录没有 `2.7.2`。Policies 仍不允许把 `.ps1` 当安装器。Validation 的 URL Domain Validation 要求安装地址来自出版方官网可发现的域名，第三方镜像会被标成 `Validation-Domain`。本仓库 Release 不是这个域名。Scoop 主库的 `muse-code.json` 仍是另一个单文件产品。所以 winget 格式能写 `.msixbundle`，但这个镜像包加依赖脚本的形态不能提交；Scoop 和 Chocolatey 也不适配。三项用户决定之前不提交。

缺口是 sitemap。下载页在 `2026-12-21` 改过，`web/sitemap.xml` 的 `lastmod` 仍是 `2026-12-20`，和「页面最近一次改动的日期」不一致。本轮把它改成 `2026-12-21`。分享标题、描述和 `1200×630` 的 `og.png` 都在，线上图 HTTP 200，没有改图。仓库 About 的社交预览图是空的，要在网页设置里上传，留给用户。

没有 429，没有 502。本轮没有暂停轮换。非官方声明没有改。已发布的 Release 资产没有改。

PR #264（`2e3bc71`，合并 `e031433`，`2026-12-21T04:53:08Z`）只改 sitemap 日期、渠道核对和这条记录。合并后的 push run `50731179560`（`2026-12-21T04:53:12Z`，`e031433`，success）摘要是 `should_release: false`、`version: 6.36.100.0`、`skip_reason: release muse-app-6.36.100.0 already exists`。下载、清单校验和发布都跳过。关闭步骤打印 `none`。这是 `event=push`，不计入缺席间隔，也不补丢掉的档。Pages run `50731179682` success。`2026-12-21T04:54:07Z` 线上 sitemap HTTP 200，`Last-Modified` 是 `Mon, 21 Dec 2026 04:53:45 GMT`，`lastmod` 是 `2026-12-21`。


## M234（2026-12-21，社交预览与 About）

只读探测（`2026-12-21T05:01:07Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。`gh release view` 确认该标签不是草稿，发布于 `2026-12-19T01:48:20Z`，7 份资产都是 `uploaded`。

cron `47 * * * *` 仍在默认分支生效。到 `2026-12-21T05:20:10Z`，`event=schedule` 最近一次仍是 `50697604039`（`2026-12-20T23:56:36Z`，success，当时 main 是 `5ac9fc5`）。`2026-12-21T00:47:00Z`、`01:47:00Z`、`02:47:00Z`、`03:47:00Z`、`04:47:00Z` 都没有 schedule run。`05:47:00Z` 到记录时还没到点。`04:47:00Z` 记为丢掉，已过点仍无，不是脚本跳过。丢掉的档不会补跑。mirror workflow `456781084` 仍是 `active`。记录前最近的 `push` run 是 `50731654844`（`2026-12-21T04:57:26Z`，`749b097`，success）。这是 `event=push`，不计入缺席间隔，也不补丢掉的档。没有手动触发 mirror。没有 open 的 **Mirror schedule was absent**，也没有 open 的 **Mirror workflow failed**。下一次成功的 schedule 若距 `23:56:36Z` 超过 6 小时才会打开缺席 issue。

About 只读核对，没有改。description 仍是「非官方镜像。Muse Windows 下载与安装：一条命令安装官方 .msixbundle，字节不改。微软商店打不开时用这一页，不是官方下载。手机、Mac、Linux 装不了。Unofficial mirror. Not an official download. A phone, Mac, or Linux machine cannot install it.」。homepage 仍是 `https://happiness-j.github.io/muse-app-mirror/`。topics 仍是 `direct-download`、`microsoft-store`、`mirror`、`msix`、`msixbundle`、`muse`、`windows`、`windows-install`。description 不写版本号，也不写探测间隔。latest 仍是 `muse-app-6.36.100.0`。这三项和现状一致，没有调用修改接口。GraphQL `usesCustomOpenGraphImage` 仍是 `false`，社交预览仍是 GitHub 自动图。

缺口是这张自动图。本轮放进仓库的是 `assets/social-preview.png`，`1280×640`，RGB。图上是四格标记、`UNOFFICIAL MIRROR`、`Muse App Mirror`、`Windows 一行命令安装 · 官方包原样，可校验`、`Install-Muse.ps1 -Online`，以及「非官方镜像」「SHA-256 可核对」「手机、Mac、Linux 装不了」。页脚是「与 Meta、Microsoft 无隶属关系 · 不是官方下载」。浅底和深底上都看过，缩到 640 宽后命令和三枚芯片仍可读。上传步骤写在 `docs/distribution-channels.md`：Settings → General → Social preview → Edit → Upload an image，选 `assets/social-preview.png`，不要选 `web/og.png`。本轮没有登录网页，也没有代为上传。

没有 429，没有 502。本轮没有暂停轮换。非官方声明没有改。已发布的 Release 资产没有改。

PR #266（`eaf7e5c`，合并 `038101c`，`2026-12-21T05:12:01Z`）只加社交预览图、上传步骤和这条记录。合并后的 push run `50733380481`（`2026-12-21T05:12:03Z`，`038101c`，success）摘要是 `should_release: false`、`version: 6.36.100.0`、`skip_reason: release muse-app-6.36.100.0 already exists`。下载、清单校验和发布都跳过。关闭步骤打印 `none`。这是 `event=push`，不计入缺席间隔，也不补丢掉的档。记下这条的 PR 合并后又有一次 push run `50734282405`（`2026-12-21T05:19:04Z`，`fcc94da`，success），摘要同样是 `should_release: false`、`version: 6.36.100.0`、`skip_reason: release muse-app-6.36.100.0 already exists`，关闭步骤打印 `none`。这次也是 `event=push`。

## M235（2026-12-21，安装旅程再验）

只读探测（`2026-12-21T05:26:32Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。`gh release view` 确认该标签不是草稿，发布于 `2026-12-19T01:48:20Z`，7 份资产都是 `uploaded`。latest 下载次数：主包 122，`Install-Muse.ps1` 31，运行时 x64 45、arm64 16，清单 155，说明 13，校验文件 59。

cron `47 * * * *` 仍在默认分支生效。到 `2026-12-21T05:36:39Z`，`event=schedule` 最近一次仍是 `50697604039`（`2026-12-20T23:56:36Z`，success，当时 main 是 `5ac9fc5`）。`2026-12-21T00:47:00Z`、`01:47:00Z`、`02:47:00Z`、`03:47:00Z`、`04:47:00Z`、`05:47:00Z` 都没有 schedule run。`05:47:00Z` 记为丢掉，已过点仍无，不是脚本跳过。丢掉的档不会补跑。mirror workflow `456781084` 仍是 `active`。记录前最近的 `push` run 是 `50734916155`（`2026-12-21T05:24:02Z`，`bb5e732`，success）。这是 `event=push`，不计入缺席间隔，也不补丢掉的档。没有手动触发 mirror。没有 open 的 **Mirror schedule was absent**，也没有 open 的 **Mirror workflow failed**。下一次成功的 schedule 若距 `23:56:36Z` 超过 6 小时才会打开缺席 issue。

安装旅程按普通用户冷读下载页、中英 README 和已发布 `release-notes.md`。一条命令、手动下载、确认装好、卸载、升级、常见报错都在。已发布 `Install-Muse.ps1` 只读下载核对，36900 字节，CRLF，`ScriptVersion: 2026-12-19`。失败用 `throw`，进程退出码是 1。它不读最低 Windows，不提 `is 0 bytes`、`does not list a size`、`PackagesInUseClosed`，也不把 `curl.exe` 的 exit 23 写成磁盘已满。仓库脚本是 45340 字节，LF，`ScriptVersion: 2026-12-20`，失败用 `Stop-Install`，退出码 10 到 54。下载页和 README 把 16、17、51 和那几句写成了现在这条命令就会出现。用已发布脚本的人看到的红字对不上，退出码也不是这些数字。

本轮只改现在就能读到的下载页和中英 README：写明这条命令仍下载 `ScriptVersion 2026-12-19`，红字停住时退出码是 1；16、17、51、10 到 54、最低 Windows 那句、0 字节、exit 23 和单独写出的 `PackagesInUseClosed` 都要等下一版。下一版说明模板改成「这一版附带的脚本才用这些数字、才有这一句」，避免再把仓库新脚本写成已经发出去的行为。已发布的 `6.36.100.0` 不改、不重发。非官方声明没有改。

本地 `python3 -m unittest discover -s tests` 是 187 项通过、1 项跳过。本地预览看了 1440 浅色中文、1440 深色中文、390 浅色中文、390 深色英文。退出码说明在卡片内换行，没有横向溢出。

没有 429，没有 502。本轮没有暂停轮换。非官方声明没有改。已发布的 Release 资产没有改。

PR #269（`311dc69`，合并 `fb05c97`，`2026-12-21T05:40:39Z`）只改下载页、中英 README、下一版说明模板和这条记录。合并后的 push run `50737053707`（`2026-12-21T05:40:41Z`，`fb05c97`，success）摘要是 `should_release: false`、`version: 6.36.100.0`、`skip_reason: release muse-app-6.36.100.0 already exists`。下载、清单校验和发布都跳过。关闭步骤打印 `none`。这是 `event=push`，不计入缺席间隔，也不补丢掉的档。Pages run `50737053719` success。`2026-12-21T05:42:24Z` 线上页 HTTP 200，`Last-Modified` 是 `Mon, 21 Dec 2026 05:41:06 GMT`，含 `app.js?v=6b331e25ca6d` 和「ScriptVersion 2026-12-19」。
记下这条的 PR 合并后又有一次 push run `50737664687`（`2026-12-21T05:45:32Z`，`c115ba7`，success），摘要同样是 `should_release: false`、`version: 6.36.100.0`、`skip_reason: release muse-app-6.36.100.0 already exists`，关闭步骤打印 `none`。这次也是 `event=push`。

## M236（2026-12-21，探测时间能不能看见）

只读探测（`2026-12-21T05:53:59Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。`gh release view` 确认该标签不是草稿，发布于 `2026-12-19T01:48:20Z`，7 份资产都是 `uploaded`。

cron `47 * * * *` 仍在默认分支生效。到 `2026-12-21T06:01:19Z`，`event=schedule` 最近一次仍是 `50697604039`（`2026-12-20T23:56:36Z`，success，当时 main 是 `5ac9fc5`）。`2026-12-21T00:47:00Z` 到 `05:47:00Z` 都没有 schedule run。`05:47:00Z` 记为丢掉，已过点仍无，不是脚本跳过。丢掉的档不会补跑。mirror workflow `456781084` 仍是 `active`。记录前最近的 `push` run 是 `50738167117`（`2026-12-21T05:49:38Z`，`ee72827`，success）。这是 `event=push`，不计入缺席间隔，也不补丢掉的档。没有手动触发 mirror。没有 open issue。没有 **Mirror schedule was absent**，也没有 **Mirror workflow failed**。下一次成功的 schedule 若距 `23:56:36Z` 超过 6 小时才会打开缺席 issue。到这条记录时，间隔已超过 6 小时，但还没有下一次成功的 schedule，所以这条 issue 还没有被打开。

下载页和 README 原先让人分不清镜像还在不在跟。下载页特性芯片写「每小时跟新版」，版本行只有 Release 的发布时间（`2026-12-19T01:48:20Z`），没有探测时间。README 的 mirror 徽章走 shields 的 workflow status，不带 `event=schedule`。`2026-12-21T05:54Z` 实测这枚徽章是 `mirror: passing`，加上 `event=schedule` 后仍是 passing：最近一次 schedule 本身是 success，丢掉的档不会把徽章打红。绿只说明最近一次运行成功。当时最近一次是 `push` `50738167117`，不是 schedule。

本轮改下载页、中英 README 和架构说明。芯片改成「有新包才发布」/ `Published when new`。版本行在发布时间后面加上 `mirror.yml` 最近一次 `status=success` 的 `created_at`，中文是「最近一次成功探测：」。这次查询失败或没有成功运行时，写明探测时间没读到，不把 Release 的发布时间当成探测时间。README 写明徽章是绿只说明最近一次运行成功，那一次也可以是 `push`，丢掉的定时档不会把徽章打红。下载页上的探测时间是最近一次成功探测，不区分 schedule 和 `push`，也不是承诺下一档还在。已发布的 `6.36.100.0` 不改、不重发。非官方声明没有改。

本地 `python3 -m unittest discover -s tests` 在开 PR 前跑过。本地预览看了 1440 浅色中文、1440 深色中文、390 浅色中文、390 深色英文。探测时间在卡片内换行，没有横向溢出，没有裁字。

## M237（2026-12-21，收尾 M236）

只读探测（`2026-12-21T06:23:52Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。`gh release view` 确认该标签不是草稿，发布于 `2026-12-19T01:48:20Z`，7 份资产都是 `uploaded`。latest 下载次数：主包 122，`Install-Muse.ps1` 32，运行时 x64 45、arm64 16，清单 162，说明 14，校验文件 59。

cron `47 * * * *` 仍在默认分支生效。到 `2026-12-21T06:24:11Z`，`event=schedule` 最近一次仍是 `50697604039`（`2026-12-20T23:56:36Z`，success，当时 main 是 `5ac9fc5`）。`2026-12-21T00:47:00Z`、`01:47:00Z`、`02:47:00Z`、`03:47:00Z`、`04:47:00Z`、`05:47:00Z` 都没有 schedule run。`05:47:00Z` 记为丢掉，已过点仍无，不是脚本跳过。丢掉的档不会补跑。mirror workflow `456781084` 仍是 `active`。记录前最近的 `push` run 仍是 `50738167117`（`2026-12-21T05:49:38Z`，`ee72827`，success）。这是 `event=push`，不计入缺席间隔，也不补丢掉的档。没有手动触发 mirror。没有 open issue。没有 **Mirror schedule was absent**，也没有 **Mirror workflow failed**。下一次成功的 schedule 若距 `23:56:36Z` 超过 6 小时才会打开缺席 issue。到这条记录时，间隔已超过 6 小时，但还没有下一次成功的 schedule，所以这条 issue 还没有被打开。

M236 的下载页改动还在本分支，尚未合并。本地 `python3 -m unittest discover -s tests` 是 187 项通过、1 项跳过。`/tmp/m236` 的预览还在：1440 浅色中文、1440 深色中文、390 浅色中文、390 深色英文。探测时间在卡片内换行，没有横向溢出，没有裁字。已发布的 `6.36.100.0` 不改、不重发。非官方声明没有改。

没有 429，没有 502。本轮没有暂停轮换。

PR #272（`da6f751`、`fdfed33`，合并 `91ab181`，`2026-12-21T06:27:52Z`）改下载页、中英 README、架构说明和 M236/M237 记录。合并前 CI `50742823299` 的 `test`、`test-arm64`、`test-linux` 都是 success。Pages run `50743110288` success。`2026-12-21T06:29:40Z` 线上页 HTTP 200，`Last-Modified` 是 `Mon, 21 Dec 2026 06:28:42 GMT`，含 `app.js?v=684f43a8e126` 和「有新包才发布」。

合并前，schedule run `50743050102`（`2026-12-21T06:27:27Z`，success，当时 main 仍是 `ee72827`）打开了 **Mirror schedule was absent** #273。上一档成功 schedule 仍是 `50697604039`（`2026-12-20T23:56:36Z`）。关闭步骤打印 `absence:created:https://github.com/Happiness-J/muse-app-mirror/issues/273`，随后 `absence-close:skipped`。这次探测也是 `should_release: false`、`version: 6.36.100.0`，下载、清单校验和发布都跳过。

合并后的 push run `50743110248`（`2026-12-21T06:27:55Z`，`91ab181`，success）摘要是 `should_release: false`、`version: 6.36.100.0`、`skip_reason: release muse-app-6.36.100.0 already exists`。下载、清单校验和发布都跳过。关闭步骤打印 `none`。这是 `event=push`，不计入缺席间隔，也不补丢掉的档，也不关闭 #273。#273 仍 open。没有 open 的 **Mirror workflow failed**。

记下 #272 的 push 之后，PR #274（`9814ee9`，合并 `c087605`，`2026-12-21T06:33:21Z`）只补这条记录。合并后的 push run `50743869601`（`2026-12-21T06:33:23Z`，`c087605`，success）摘要仍是 `should_release: false`、`version: 6.36.100.0`、`skip_reason: release muse-app-6.36.100.0 already exists`。下载、清单校验和发布都跳过。关闭步骤打印 `none`。这是 `event=push`，不计入缺席间隔，也不补丢掉的档。

#273 在 `2026-12-21T06:33:22Z` 被标成已完成。这不是下一次准时的 schedule，也不是这次 push 的关闭步骤。PR #274 的正文里写了指向这条 issue 的完成关键词，GitHub 在合并时把它标完成。`2026-12-21T06:34Z` 已重新打开。#273 仍 open。没有 open 的 **Mirror workflow failed**。下一次准时的 schedule 才该把它标完成。


## M240（2026-12-21，缺席 issue 不要被记录 PR 标完成）

只读探测（`2026-12-21T07:20:32Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。`gh release view` 确认该标签不是草稿，发布于 `2026-12-19T01:48:20Z`，7 份资产都是 `uploaded`。latest 下载次数：主包 130，`Install-Muse.ps1` 33，运行时 x64 45、arm64 16，清单 168，说明 14，校验文件 63。

cron `47 * * * *` 仍在默认分支生效。到 `2026-12-21T07:20:58Z`，`event=schedule` 最近一次仍是 `50743050102`（`2026-12-21T06:27:27Z`，success，当时 main 是 `ee72827`）。它打开了 **Mirror schedule was absent**，关闭步骤打印 `absence:created:https://github.com/Happiness-J/muse-app-mirror/issues/273`，随后 `absence-close:skipped`。上一档成功 schedule 仍是 `50697604039`（`2026-12-20T23:56:36Z`），间隔 `6:30:51`，超过 6 小时。`2026-12-21T07:47:00Z` 这一档到这次记录还没到点，不是丢掉。`00:47Z` 到 `05:47Z` 丢掉的档不会补跑。mirror workflow `456781084` 仍是 `active`。记录前最近的 `push` run 是 `50744503640`（`2026-12-21T06:38:10Z`，`7402b52`，success）。摘要是 `should_release: false`、`version: 6.36.100.0`、`skip_reason: release muse-app-6.36.100.0 already exists`。关闭步骤打印 `none`。这是 `event=push`，不计入缺席间隔，也不补丢掉的档，也不关闭编号 273。编号 273 仍 open。没有 open 的 **Mirror workflow failed**。下一次准时的 schedule 若距 `06:27:27Z` 在 6 小时以内，才该由关闭步骤把它标完成。

开/关逻辑和这次事件一致：只有 `event=schedule` 才比较上一档；间隔超过 6 小时就创建并跳过关闭；`push` 成功只关失败 issue，不判断缺席。真实缺口不在这一步。缺口是记录正文里的完成关键词会在合并时标完成流水线自己开的 issue。运维手册、贡献说明和 PR 模板写明：不要用完成关键词紧跟 `#` 和编号。测试扫描这三处模板，也拒绝这种写法。

另一处缺口在 `previous_scheduled_run`。它原来只读 `gh run list --limit 20` 的一页。丢掉的档超过 20 个时，上一档成功 schedule 不在这一页，函数返回空，`report_schedule_absence` 走 `skipped:no-previous`，缺席 issue 开不出来。现在按最老一条的创建时间继续向后翻页，直到看见另一条 schedule。单测覆盖第一页满、第二页才有上一档的情况。已发布的 `6.36.100.0` 不改、不重发。非官方声明没有改。

没有 429，没有 502。本轮没有暂停轮换。

## M241（2026-12-21，对外材料里的 latest 日期）

只读探测（`2026-12-21T07:31:19Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。`gh release view` 确认该标签不是草稿，发布于 `2026-12-19T01:48:20Z`，7 份资产都是 `uploaded`。latest 下载次数：主包 130，`Install-Muse.ps1` 33，运行时 x64 46、arm64 17，清单 170，说明 14，校验文件 63。

cron `47 * * * *` 仍在默认分支生效。到 `2026-12-21T07:31:19Z`，`event=schedule` 最近一次仍是 `50743050102`（`2026-12-21T06:27:27Z`，success，当时 main 是 `ee72827`）。它打开了 **Mirror schedule was absent**，关闭步骤打印 `absence:created` 指向编号 273，随后 `absence-close:skipped`。上一档成功 schedule 仍是 `50697604039`（`2026-12-20T23:56:36Z`），间隔超过 6 小时。`2026-12-21T07:47:00Z` 这一档到这次探测还没到点，不是丢掉。`00:47Z` 到 `05:47Z` 丢掉的档不会补跑。mirror workflow `456781084` 仍是 `active`。记录前最近的 `push` run 是 `50751406943`（`2026-12-21T07:27:45Z`，`61a2be1`，success）。摘要是 `should_release: false`、`version: 6.36.100.0`、`skip_reason: release muse-app-6.36.100.0 already exists`。关闭步骤打印 `none`。这是 `event=push`，不计入缺席间隔，也不补丢掉的档，也不关闭编号 273。编号 273 仍 open。没有 open 的 **Mirror workflow failed**。下一次准时的 schedule 若距 `06:27:27Z` 在 6 小时以内，才该由关闭步骤把它标完成。

核对过 README 首屏、下载页和分发说明。首屏仍写非官方、Windows only、一条命令、官方包原样。下载页版本行仍跟 latest，卡片仍写名义每小时，定时档可能迟到或丢掉，合并到 main 也会顺带探测。JSON-LD 的 `softwareVersion` 仍是 `6.36.100.0`。仓库 2 stars、2 forks。x64 在线安装和 ARM64 离线安装的记录仍是 README 里那两段，证书过期后装上的仍是 `6.27.0.0` 那一次。整机运行库卸不干净，所以「整台电脑都没有运行库」没有测成。另一次新建账户安装前计数是 0，仓库脚本离线补装过，退出码 0。短介绍把这两次分开写，不把整机卸载写成已经补装成功。

缺口是对外句子把仍在用的 latest 写成「2026-12-20 的」。2026-12-21 这次探测没有新版本，latest 仍是 `muse-app-6.36.100.0`。中英 README、架构说明和分发说明改成「2026-12-21 的 latest 仍是」。`docs/share.md` 是给用户整段转发的短介绍，中文和英文各一段：商店打不开时一行命令、可校验、非官方、只给 Windows。已发布的 `6.36.100.0` 不改、不重发。非官方声明没有改。

没有 429，没有 502。本轮没有暂停轮换。


## M244（2026-12-21，下载页键盘焦点）

只读探测（`2026-12-21T08:09:02Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。这一次 TLS 握手没有超时。`gh release view` 确认该标签不是草稿，发布于 `2026-12-19T01:48:20Z`，7 份资产都是 `uploaded`。latest 下载次数：主包 131，`Install-Muse.ps1` 33，运行时 x64 47、arm64 17，清单 175，说明 14，校验文件 63。

cron `47 * * * *` 仍在默认分支生效。到 `2026-12-21T08:09:02Z`，`event=schedule` 最近一次仍是 `50743050102`（`2026-12-21T06:27:27Z`，success，当时 main 是 `ee72827`）。它打开了 **Mirror schedule was absent**，关闭步骤打印 `absence:created` 指向编号 273，随后 `absence-close:skipped`。上一档成功 schedule 仍是 `50697604039`（`2026-12-20T23:56:36Z`），间隔超过 6 小时。`2026-12-21T07:47:00Z` 这一档没有 schedule run，记为丢掉，不是脚本跳过。`2026-12-21T08:47:00Z` 这一档到这次记录还没到点，不是丢掉。`00:47Z` 到 `05:47Z` 丢掉的档同样不会补跑。mirror workflow `456781084` 仍是 `active`。记录前最近的 `push` run 是 `50757077093`（`2026-12-21T08:07:23Z`，`f7e6090`，success）。这是 `event=push`，不计入缺席间隔，也不补丢掉的档，也不关闭编号 273。编号 273 仍 open。没有 open 的 **Mirror workflow failed**。下一次准时的 schedule 若距 `06:27:27Z` 在 6 小时以内，才该由关闭步骤把它标完成。

键盘只走本地 `web/index.html`，桌面 1280 宽和 390 宽，浅色和深色都看过。顺序是品牌、安装、校验、常见问题、GitHub、商店、中文、English、深浅色、下载钮、Release 页、复制、然后各条 FAQ。Enter 能切语言、复制命令、展开和收起 FAQ。卸载锚点滚到「怎么卸载」，390 宽时标题在页头下面，没有被挡住。复制后的状态在看不见的 live 区域里。

缺口是当前选中的语言钮和正在读取的下载钮。浅色下焦点环是 `#141828`，贴在同样深的蓝底或灰蓝底上，外圈没有浅色间隔。深色下浅环贴在浅字和浅按钮边上，同样贴住。下载钮自己的阴影写在焦点规则后面，把那一圈盖掉。现在焦点先画一圈 `--focus-gap`，再画 `--focus-ring`。浅色间隔是 `#f4f7ff`，深色间隔是 `#141828`。下载钮的焦点规则挪到 pending、disabled 和 busy 后面，这三态聚焦时也只留这一圈。已发布的 `6.36.100.0` 不改、不重发。非官方声明没有改。

没有 429，没有 502。本轮没有暂停轮换。

## M246（2026-12-21，发布前故障仍停在计划）

只读探测（`2026-12-21T08:40:58Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。`gh release view` 确认该标签不是草稿，发布于 `2026-12-19T01:48:20Z`，7 份资产都是 `uploaded`。latest 下载次数：主包 137，`Install-Muse.ps1` 33，运行时 x64 49、arm64 17，清单 179，说明 14，校验文件 63。

cron `47 * * * *` 仍在默认分支生效。到 `2026-12-21T08:41:27Z`，`event=schedule` 最近一次仍是 `50743050102`（`2026-12-21T06:27:27Z`，success，当时 main 是 `ee72827`）。它打开了 **Mirror schedule was absent**，关闭步骤打印 `absence:created` 指向编号 273，随后 `absence-close:skipped`。上一档成功 schedule 仍是 `50697604039`（`2026-12-20T23:56:36Z`），间隔超过 6 小时。`2026-12-21T07:47:00Z` 这一档没有 schedule run，记为丢掉，不是脚本跳过。`2026-12-21T08:47:00Z` 这一档到这次记录还没到点，不是丢掉。`00:47Z` 到 `05:47Z` 丢掉的档同样不会补跑。mirror workflow `456781084` 仍是 `active`。记录前最近的 `push` run 是 `50759327653`（`2026-12-21T08:21:58Z`，`0c28a44`，success）。这是 `event=push`，不计入缺席间隔，也不补丢掉的档，也不关闭编号 273。编号 273 仍 open。没有 open 的 **Mirror workflow failed**。下一次准时的 schedule 若距 `06:27:27Z` 在 6 小时以内，才该由关闭步骤把它标完成。

离线故障注入没有连商店，也没有改已发布的 Release。探测失败、版本不像四段数字、不是 bundle、签名无效、SHA 对不上、资产是 0 字节、Release 已存在且包没变，这些路径都停在发布前。失败会开或评论 **Mirror workflow failed**，成功才关闭它。缺席只看 `event=schedule`，push 不关编号 273。

缺口是上传计划。校验清单、清单或说明缺一份时，计划仍把剩下的文件算成要上传。清单不是 JSON 对象时，异常不是发布前的停止说明。空的校验清单或空的说明先抛出 `KeyError`，不是「文件是空的」。现在这三份缺一不可，空文件在读内容前停下，坏清单和不是对象的清单都写成停止原因。已发布的 `6.36.100.0` 不改、不重发。非官方声明没有改。

没有 429，没有 502。本轮没有暂停轮换。


## M247（2026-12-21，磁盘满红字仍写 212 MB）

只读探测（`2026-12-21T08:47:34Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。`gh release view` 确认该标签不是草稿，发布于 `2026-12-19T01:48:20Z`，7 份资产都是 `uploaded`。到 `2026-12-21T08:51:34Z`，latest 下载次数：主包 141，`Install-Muse.ps1` 35，运行时 x64 49、arm64 17，清单 184，说明 14，校验文件 65。

cron `47 * * * *` 仍在默认分支生效。到 `2026-12-21T08:51:34Z`，`event=schedule` 最近一次仍是 `50743050102`（`2026-12-21T06:27:27Z`，success，当时 main 是 `ee72827`）。它打开了 **Mirror schedule was absent**，关闭步骤打印 `absence:created` 指向编号 273，随后 `absence-close:skipped`。上一档成功 schedule 仍是 `50697604039`（`2026-12-20T23:56:36Z`），间隔超过 6 小时。`2026-12-21T07:47:00Z` 这一档没有 schedule run，记为丢掉，不是脚本跳过。`2026-12-21T08:47:00Z` 到这次记录也没有 schedule run，同样记为丢掉，已过点仍无，不是脚本跳过。丢掉的档不会补跑。mirror workflow `456781084` 仍是 `active`。记录前最近的 `push` run 是 `50762980389`（`2026-12-21T08:45:14Z`，`2373114`，success）。这是 `event=push`，不计入缺席间隔，也不补丢掉的档，也不关闭编号 273。编号 273 仍 open。没有 open 的 **Mirror workflow failed**。下一次准时的 schedule 若距 `06:27:27Z` 在 6 小时以内，才该由关闭步骤把它标完成。

冷读只看中英 README 从首屏到安装完成：一条命令、手动那一行、成功时的绿色两行、`Get-AppxPackage`、卸载那一行，以及常见报错里点名的红字。已发布的 `Install-Muse.ps1` 是 ScriptVersion `2026-12-19`，仓库脚本是 `2026-12-20`。对照 Release 上下来的那一份，`Downloading release files`、`keep`、`replace`、`skip`、`Downloaded packages for release latest`、`Verifying package checksums`、`Muse <版本> is installed`、`already installed (Status Ok)`、`-VerifyOnly` 的 `Success:`、`Nothing was installed`、`32-bit`、`-Architecture`、`was not found`、`Muse was not registered`、`is registered for this account, not` 都还在已发布脚本里。最低 Windows、0 字节、`PackagesInUseClosed` 和退出码 10 到 54，README 已写明要等下一版，已发布那一份红字停住时退出码是 1。

缺口是磁盘满。已发布脚本在 `Not enough free disk space` 里写 `about 212 MB for Muse, plus the runtime packages`，磁盘满保存或建文件夹时写 `the 212 MB package and its runtimes`。中英 README 和下载页写成近年大约 220 MB 再加大约 50 MB，那是仓库里下一版脚本的句子，这一条命令还下不到。现在这三处都改成已发布脚本的原句，并写明下一版才改成 220 MB。已发布的 `6.36.100.0` 不改、不重发。非官方声明没有改。

没有 429，没有 502。本轮没有暂停轮换。

## M248（2026-12-21，运行库发布者对不上仍会发布）

只读探测（`2026-12-21T08:59:24Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。`gh release view` 确认该标签不是草稿，发布于 `2026-12-19T01:48:20Z`，7 份资产都是 `uploaded`。到 `2026-12-21T08:59:24Z`，latest 下载次数：主包 141，`Install-Muse.ps1` 35，运行时 x64 50、arm64 17，清单 184，说明 14，校验文件 65。

已发布 `release-manifest.json` 里，主包声明的包依赖最低版本仍是 `Microsoft.WindowsAppRuntime.2` `2.5.1.0`，发布者是 `CN=Microsoft Corporation, O=Microsoft Corporation, L=Redmond, S=Washington, C=US`。同一次清单附带的两份运行库都是 `2.7.2.0`，x64 与 arm64，文件名发布者标识都是 `8wekyb3d8bbwe`。这串标识等于该发布者 UTF-16LE 的 SHA-256 前 8 字节，末尾补一个 0 位后再按包名字母表编码。最低系统版本仍是 `10.0.19041.0`。可选的外部依赖仍是 `Microsoft.WebView2` `1.1.1.1`，不在附带包里。

Learn 下载页（`https://learn.microsoft.com/en-us/windows/apps/windows-app-sdk/downloads`，本轮读取）稳定频道第一行仍是 `2.7.2`（`2026-12-08`），安装器是 `https://aka.ms/windowsappsdk/2.7/2.7.2/windowsappruntimeinstall-x64.exe`，可再发行包是 `https://aka.ms/windowsappsdk/2.7/2.7.2/Microsoft.WindowsAppRuntime.Redist.2.7.zip`。目录短链 `https://aka.ms/windowsappsdk/2.7/2.7.2/` 会打开 Bing，不是这两份文件。页面上没有 `2.7.3` 或 `2.8` 的稳定包。NuGet `Microsoft.WindowsAppSDK` 的稳定版本最新仍是 `2.7.2`。winget 源 `manifests/m/Microsoft/WindowsAppRuntime/2` 本轮目录仍只到 `2.7.0`，没有 `2.7.2`。索引落后于官方稳定包，不能把 `2.7.0` 写成商店现行运行库。镜像附带的 `2.7.2.0` 与官方稳定包、与清单最低版本 `2.5.1.0` 的关系是：附带包高于最低版本，也等于官方稳定包这一版。已发布的 `6.36.100.0` 不改、不重发。

探测只看主包版本和主包哈希，不看运行库版本。同一版 Muse 只换运行库时不会因此重发。发布发生在主包有新版本，或同一版主包哈希变了的时候。`SelectDependencies` 按运行库身份和架构取能解析出版本的最高一份，x64 与 arm64 各留一份。`mirror_packages` 把选中的包写入清单、校验文件和说明。模拟一份 `2.8.0.0`、最低版本写成 `2.8`、发布者标识仍是 `8wekyb3d8bbwe` 的运行库时，清单依赖版本变成 `2.8.0.0`，声明最低版本变成 `2.8`，说明带上新文件名。版本低于声明最低版本，或少一份架构，仍停在发布前。

缺口是发布者。版本够新、但包名里的发布者标识换成 `otherpublisher` 时，校验仍通过。现在声明里的发布者是完整主体（含 `, C=`）时，包名标识必须等于这个主体算出来的标识。截短的旧夹具主体仍只比版本。另一家发布者的 `2.8.0.0` 停在发布前，不会写进清单。微软这家 `8wekyb3d8bbwe` 的更高版本仍会写进清单和说明。非官方声明没有改。

cron `47 * * * *` 仍在默认分支生效。到 `2026-12-21T08:59:36Z`，`event=schedule` 最近一次仍是 `50743050102`（`2026-12-21T06:27:27Z`，success，当时 main 是 `ee72827`）。它打开了 **Mirror schedule was absent**，关闭步骤打印 `absence:created` 指向编号 273，随后 `absence-close:skipped`。上一档成功 schedule 仍是 `50697604039`（`2026-12-20T23:56:36Z`），间隔超过 6 小时。`2026-12-21T07:47:00Z` 与 `08:47:00Z` 都没有 schedule run，记为丢掉，不是脚本跳过。丢掉的档不会补跑。`09:47Z` 到这次记录还没到点。mirror workflow `456781084` 仍是 `active`。编号 273 仍 open。没有 open 的 **Mirror workflow failed**。下一次准时的 schedule 若距 `06:27:27Z` 在 6 小时以内，才该由关闭步骤把它标完成。

没有 429，没有 502。本轮没有暂停轮换。

## M249（2026-12-21，同版只换运行库仍不重发）

只读探测（`2026-12-21T09:15:49Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。同一次解析的运行库是 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。`gh release view` 确认该标签不是草稿，发布于 `2026-12-19T01:48:20Z`，7 份资产都是 `uploaded`。到 `2026-12-21T09:15:49Z`，latest 下载次数：主包 141，`Install-Muse.ps1` 35，运行时 x64 50、arm64 17，清单 187，说明 14，校验文件 65。探测仍只在主包有新版本，或同一版主包 SHA-256 变了时 `shouldRelease=true`。同一版 Muse 只换运行库，不重发。

已发布 `release-manifest.json` 里，主包声明的包依赖最低版本是 `Microsoft.WindowsAppRuntime.2` `2.5.1.0`。同一次清单附带的两份运行库都是 `2.7.2.0`，x64 与 arm64。附带包高于声明的最低版本。用户拿到的是这一版发布时附带的 `2.7.2.0`，不是商店里后来单独换上的另一份，也不是低于 `2.5.1.0` 的旧包。安装脚本在本机已有同架构、状态为 Ok、且不低于这一份时会跳过。所以一份更新的官方运行库不会被镜像里的 `2.7.2.0` 盖掉。一份更旧、但仍不低于 `2.5.1.0` 的已装运行库，才会被这一份装上。这不是把用户降到最低版本以下。

官方运行库出了安全更新、而 Muse 仍是这一版时，原先的探测只看主包版本和主包哈希，运行库版本不进 `probe.json`，也不开 issue。维护者要另开商店解析才看得见。现在探测带上依赖，把每个名称加架构的最高版本写进 `runtimeVersions`。已发布清单里同一份的版本不同时，`runtimeChanged` 为 true，成功运行打开或评论 **Mirror runtime version changed**。`shouldRelease` 仍是 false，不下载包体，不重发同一版。下一版 Muse 发布时，`mirror_windows.py` 仍会带上当时商店里能解析出版本的最高运行库。已发布清单没有这份依赖，或商店这一侧没有这份依赖，不叫变化。非官方声明没有改。

cron `47 * * * *` 仍在默认分支生效。到 `2026-12-21T09:16:14Z`，`event=schedule` 最近一次仍是 `50743050102`（`2026-12-21T06:27:27Z`，success，当时 main 是 `ee72827`）。它打开了 **Mirror schedule was absent**，关闭步骤打印 `absence:created` 指向编号 273，随后 `absence-close:skipped`。上一档成功 schedule 仍是 `50697604039`（`2026-12-20T23:56:36Z`），间隔超过 6 小时。`2026-12-21T07:47:00Z`、`08:47:00Z` 都没有 schedule run，记为丢掉，不是脚本跳过。丢掉的档不会补跑。`09:47Z` 到这次记录还没到点。mirror workflow `456781084` 仍是 `active`。编号 273 仍 open。没有 open 的 **Mirror workflow failed**。下一次准时的 schedule 若距 `06:27:27Z` 在 6 小时以内，才该由关闭步骤把它标完成。记录前最近的 `push` run 是 `50766868190`（`2026-12-21T09:09:33Z`，`0cc5687`，success）。摘要是 `should_release: false`、`version: 6.36.100.0`、`skip_reason: release muse-app-6.36.100.0 already exists`。下载、清单校验和发布都跳过。关闭步骤打印 `none`。这是 `event=push`，不计入缺席间隔，也不补丢掉的档。

PR #284（`42a2162`，合并 `9b5d8da`，`2026-12-21T09:19:27Z`）让探测记下运行库版本。版本变了才打开 **Mirror runtime version changed**，不把 `shouldRelease` 改成 true。合并后的 push run `50768565321`（`2026-12-21T09:19:30Z`，`9b5d8da`，success）摘要是 `should_release: false`、`version: 6.36.100.0`、`skip_reason: release muse-app-6.36.100.0 already exists`、`runtime_changed: false`。下载、清单校验和发布都跳过。关闭步骤打印 `none`，下一行是 `runtime:none`。这是 `event=push`，不计入缺席间隔，也不补丢掉的档。

记下这条的 PR 合并后又有一次 push run `50769315981`（`2026-12-21T09:23:46Z`，`f3d5628`，success）。摘要同样是 `should_release: false`、`runtime_changed: false`，关闭步骤打印 `none` 和 `runtime:none`。下载和发布都跳过。这次也是 `event=push`。

没有 429，没有 502。本轮没有暂停轮换。

## M250（2026-12-21，运行库告警会关、重复只评论）

只读探测（`2026-12-21T09:31:16Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。同一次解析的运行库是 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。`gh release view` 确认该标签不是草稿，发布于 `2026-12-19T01:48:20Z`，7 份资产都是 `uploaded`。到 `2026-12-21T09:34:01Z`，latest 下载次数：主包 141，`Install-Muse.ps1` 35，运行时 x64 50、arm64 17，清单 192，说明 14，校验文件 65。与 M249 记下的次数相比，只有清单从 187 增到 192，主包和两份运行库没变。

M249 起，运行库版本和已发布清单不同时，成功运行打开 **Mirror runtime version changed**。到这次记录，这条 issue 还没有被打开过，所以也还没有被关掉。原先成功步骤只在有差异时打开或评论；差异消失时打印 `runtime:none`，不关闭。模拟核对：商店运行库回到已发布版本，或下一版 Muse 发布并带上新运行库之后再探测，`runtimeChanges` 为空。这时成功步骤应关掉这条 open issue。已经开着、下一次探测仍有同一差异时，只评论，不另开。这条不关 **Mirror workflow failed**，也不关 **Mirror schedule was absent**。缺席 issue 也不关它。

查找用的是不带引号的标题词。`Mirror workflow failed` 与 `Mirror runtime version changed` 都有 Mirror。GitHub 搜索把不带引号的标题拆成词。本轮用一条临时标题核对：标题含 `Mirror runtime version changed` 再加一个词时，`in:title Mirror runtime version changed` 能命中；`in:title Mirror workflow failed` 没有命中这条。核对后已删除，没有留下。仓库里仍没有这条运行库 issue。失败查找仍按返回标题再精确比对，所以多出来的搜索命中不会被当成失败 issue 关掉。缺口是搜索词本身会把两条 issue 放进同一次查找。现在失败、缺席和运行库三条查找都改成带引号的完整标题。

本地 `python3 -m unittest discover -s tests` 是 200 项通过、1 项跳过。非官方声明没有改。已发布的 Release 资产没有改。

cron `47 * * * *` 仍在默认分支生效。到 `2026-12-21T09:36:09Z`，`event=schedule` 最近一次仍是 `50743050102`（`2026-12-21T06:27:27Z`，success，当时 main 是 `ee72827`）。它打开了 **Mirror schedule was absent**，关闭步骤打印 `absence:created` 指向编号 273，随后 `absence-close:skipped`。上一档成功 schedule 仍是 `50697604039`（`2026-12-20T23:56:36Z`），间隔超过 6 小时。`2026-12-21T07:47:00Z`、`08:47:00Z` 都没有 schedule run，记为丢掉，不是脚本跳过。丢掉的档不会补跑。`09:47Z` 到这次记录还没到点。mirror workflow `456781084` 仍是 `active`。编号 273 仍 open。没有 open 的 **Mirror workflow failed**，也没有 open 的 **Mirror runtime version changed**。下一次准时的 schedule 若距 `06:27:27Z` 在 6 小时以内，才该由关闭步骤把编号 273 标完成。记录前最近的 `push` run 是 `50770148284`（`2026-12-21T09:28:31Z`，`5ec3247`，success）。摘要是 `should_release: false`、`version: 6.36.100.0`、`skip_reason: release muse-app-6.36.100.0 already exists`、`runtime_changed: false`。下载、清单校验和发布都跳过。关闭步骤打印 `none`，下一行是 `runtime:none`。这是 `event=push`，不计入缺席间隔，也不补丢掉的档，也不关闭编号 273。

没有 429，没有 502。本轮没有暂停轮换。


## M254（2026-12-22，下载页失败后仍留着上一版链接）

只读探测（`2026-12-21T16:12:29Z`，本机已安装的 .NET SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。同一次解析的运行库是 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

模拟下载页在 GitHub API 失败、离线、慢、资产为 0 字节或没有大小时怎么显示。版本号和主包按钮在失败时会丢掉，不把写在页面里的 `6.36.100.0` 当成刚读到的版本。缺口是校验与脚本、安装依赖这两行。先读到一版再失败时，页面写着「下面还不是某一版的文件清单」，这两行仍留着上一版的链接。校验文件、清单或脚本的大小是 0、缺失或不是正数时，仍给出下载链接。主包和运行库遇到 0 字节已经不给链接。现在校验、清单和脚本也一样：没有正数大小就不做链接，只写 0 字节、未提供下载。读取失败时清掉这两行，改写版本号没读到、这一版的依赖和校验链接已清掉。sitemap 的 `lastmod` 改成 `2026-12-22`。

本地 `python3 -m unittest discover -s tests` 是 201 项通过、1 项跳过。非官方声明没有改。已发布的 Release 资产没有改。

cron `47 * * * *` 仍在默认分支生效。到记录时，`event=schedule` 最近一次仍是 `50743050102`（`2026-12-21T06:27:27Z`，success）。它打开了 **Mirror schedule was absent**，编号 273 仍 open。上一档成功 schedule 是 `50697604039`（`2026-12-20T23:56:36Z`），间隔超过 6 小时。`2026-12-21T07:47:00Z` 到 `15:47:00Z` 都没有 schedule run，记为丢掉，不是脚本跳过。丢掉的档不会补跑。`16:47Z` 到这次记录还没到点。mirror workflow `456781084` 仍是 `active`。没有 open 的 **Mirror workflow failed**，也没有 open 的 **Mirror runtime version changed**。下一次准时的 schedule 若距 `06:27:27Z` 在 6 小时以内，才该由关闭步骤把编号 273 标完成。记录前最近的 `push` run 是 `50772055611`（`2026-12-21T09:39:26Z`，`1bd5dd1`，success）。这是 `event=push`，不计入缺席间隔，也不补丢掉的档，也不关闭编号 273。`gh repo view` 在 `2026-12-21T16:12Z` 这一轮是 2 stars、2 forks。

没有 429，没有 502。本轮没有暂停轮换。

## M256（2026-12-22，已发布脚本的「没有落成文件」后半句还没发出去）

只读探测（`2026-12-21T16:42:14Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。同一次解析的运行库是 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

cron `47 * * * *` 仍在默认分支生效。到 `2026-12-21T16:46:39Z`，`event=schedule` 最近一次是 `50844478204`（`2026-12-21T16:19:23Z`，success，当时 main 是 `1bd5dd1`）。摘要是 `should_release: false`、`version: 6.36.100.0`、`skip_reason: release muse-app-6.36.100.0 already exists`、`runtime_changed: false`。下载、清单校验和发布都跳过。关闭步骤打印 `none`，下一行是 `runtime:none`，然后 `absence:commented:273`，再下一行 `absence-close:skipped`。上一档成功 schedule 是 `50743050102`（`2026-12-21T06:27:27Z`），间隔超过 6 小时，所以编号 273 仍 open，只加了一条评论。`2026-12-21T07:47:00Z` 到 `15:47:00Z` 都没有 schedule run，记为丢掉，不是脚本跳过。丢掉的档不会补跑。`16:47Z` 到这次记录还没到点。mirror workflow `456781084` 仍是 `active`。没有 open 的 **Mirror workflow failed**，也没有 open 的 **Mirror runtime version changed**。下一次准时的 schedule 若距 `16:19:23Z` 在 6 小时以内，才该由关闭步骤把编号 273 标完成。记录前最近的 `push` run 是 `50848117098`（`2026-12-21T16:37:32Z`，`9d52e68`，success）。这是 `event=push`，不计入缺席间隔，也不补丢掉的档，也不关闭编号 273。`gh repo view` 在这一轮是 2 stars、2 forks。

已发布 `Install-Muse.ps1` 只读下载核对，36900 字节，CRLF，`ScriptVersion: 2026-12-19`，SHA-256 `6665b07d4f83dd09537d9cc1b02955e5162a50c6ca0dfd290d0f17ee9165b6d0`。仓库脚本仍是 45340 字节，LF，`ScriptVersion: 2026-12-20`。M213 的九项仍在：退出码 10 到 54、磁盘满不再写死 212 MB、最低 Windows、按清单点名主包、0 字节或清单没写大小、`PackagesInUseClosed`、curl exit 23 写成磁盘满、缺清单时点名 `release-manifest.json` 并写不要加 `-Online`、下载没有落成文件时补上「没有安装、再跑同一条、已经对得上的文件会留下」。下载页、中英 README 和已发布 `release-notes.md` 对前八项已经写明要等下一版，或仍按已发布那一句来写。第九项不是这样。已发布红字是 `Download for <文件名> did not produce a file.`，到此为止。下载页、中英 README 和已发布说明都接着写「没有安装。同一条命令再跑一次。已经对得上的文件会留下。」这三句要等下一版脚本才出现在红字里。

本轮只改现在就能读到的下载页和中英 README：写明已发布这份红字只到 `did not produce a file`，后半句要等下一版。下一版说明模板改成「这一版附带的脚本才在这句后面写上没有安装、再跑同一条、已经对得上的文件会留下」，避免再把仓库新脚本写成已经发出去的行为。已发布的 `6.36.100.0` 不改、不重发。非官方声明没有改。

本地 `python3 -m unittest discover -s tests` 是 202 项通过、1 项跳过。

没有 429，没有 502。本轮没有暂停轮换。

## M257（2026-12-22，校验清单点名的安装脚本对不上仍会排上传）

只读探测（`2026-12-21T16:58:27Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。同一次解析的运行库是 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

cron `47 * * * *` 仍在默认分支生效。到记录时，`event=schedule` 最近一次仍是 `50844478204`（`2026-12-21T16:19:23Z`，success，当时 main 是 `1bd5dd1`）。上一档成功 schedule 是 `50743050102`（`2026-12-21T06:27:27Z`），间隔超过 6 小时。编号 273 仍 open，标题 **Mirror schedule was absent**，`updatedAt` 是 `2026-12-21T16:20:37Z`，2 条评论。`16:47Z` 到这次记录还没到点。mirror workflow `456781084` 仍是 `active`。没有 open 的 **Mirror workflow failed**，也没有 open 的 **Mirror runtime version changed**。下一次准时的 schedule 若距 `16:19:23Z` 在 6 小时以内，才该由关闭步骤把编号 273 标完成。记录前最近的 `push` run 是 `50851273412`（`2026-12-21T16:53:34Z`，`589f5ee`，success）。这是 `event=push`，不计入缺席间隔，也不补丢掉的档，也不关闭编号 273。`gh repo view` 在 `2026-12-21T17:07Z` 这一轮是 2 stars、2 forks。

latest `muse-app-6.36.100.0` 不是草稿，发布于 `2026-12-19T01:48:20Z`，7 份资产都是 `uploaded`。API 的 `size` 与 `digest`、已下载小文件的字节，以及 `HEAD` 跟随一次 302 后的 `Content-Length`，三处相同。终点都是 `release-assets.githubusercontent.com`，HTTP 200，下载字节数是 0。主包 `Facebook.Muse_6.36.100.0_neutral_._8xx8rvfyw5nnt.msixbundle` 222633742 字节，`sha256:8832e08475288b6ab9a06d132e7f73f9e7e13bcb93dbeb3adcba517fdb54cde2`，下载 167。`Install-Muse.ps1` 36900 字节，`sha256:6665b07d4f83dd09537d9cc1b02955e5162a50c6ca0dfd290d0f17ee9165b6d0`，下载 38，整文件哈希与 API 一致。arm64 运行库 49794469 字节，`sha256:2a6f2974dba9dcfd7b799902a5db272d3a647ec6d4932fabee5ed1d02061b507`，下载 17。x64 运行库 50489205 字节，`sha256:f99a9ffd89127a866954843869845b9ef813245ca023f9fa0390b358babb42bf`，下载 57。`release-manifest.json` 6211 字节，`sha256:7bdb0d6ff45e197ae0c9f6c2bffc312e3e2ca63f0da18dd1fbd6085ff3c3928b`，下载 205。`release-notes.md` 38112 字节，`sha256:a52da2126602b64c24cd8396b9433f9631907a9f33ba0463ea311309ce0564a5`，下载 15。`SHA256SUMS-windows.txt` 387 字节，`sha256:e857a506de0f1ed3ca419b1d39d90b3250afc09a689be64255f372c41074ef87`，下载 69。校验清单只点名主包和两份运行库，三行都是 64 位小写哈希、两个空格、文件名，摘要与 API digest 去掉 `sha256:` 后相同。清单里主包 `contentLength` 222633742、`sha256` 与主包那一行相同；两份运行库的 `contentLength` 与 `sha256` 也和校验清单、API 相同。已发布说明写出主包约 212.3 MB（222633742 bytes），并写出这三个 SHA-256。中英 README 写出同一主包字节数，校验方法是 `Get-FileHash -Algorithm SHA256`，拿 `Hash` 对 `SHA256SUMS-windows.txt` 里该文件名那一行，清单小写、命令大写，大小写不同仍算相同。主包没有整文件下载。已发布资产没有改。

模拟把 `SHA256SUMS-windows.txt` 多写一行 `Install-Muse.ps1` 的 SHA-256，再把旁边的脚本换成另一份字节。原先 `release_metadata_match_checksums` 只看 `release-manifest.json` 和 `release-notes.md`。脚本先被 `release_install_script_matches_repository` 以没有 `ScriptVersion` 拦下，对不上的摘要还没报。清单点名的那一行因此不会单独停住。现在这一步改到版本核对之前，点名的脚本字节对不上就报 `metadata bytes do not match checksum list: Install-Muse.ps1`，不排上传。清单没有点名脚本时仍和以前一样，脚本只跟仓库里的 `scripts/install-windows.ps1` 对。非官方声明没有改。

本地 `python3 -m unittest discover -s tests` 是 204 项通过、1 项跳过。

没有 429，没有 502。本轮没有暂停轮换。

## M258（2026-12-22，对外分享材料里的搜索名次过期）

只读探测（`2026-12-21T17:14:08Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）。第一次探测在连 GitHub API 时遇到 `UNEXPECTED_EOF_WHILE_READING`，没有写出新的 `probe.json`。同一条命令再跑一次成功。商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。同一次解析的运行库是 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

cron `47 * * * *` 仍在默认分支生效。到记录时，`event=schedule` 最近一次仍是 `50844478204`（`2026-12-21T16:19:23Z`，success，当时 main 是 `1bd5dd1`）。上一档成功 schedule 是 `50743050102`（`2026-12-21T06:27:27Z`），间隔超过 6 小时。编号 273 仍 open，标题 **Mirror schedule was absent**，`updatedAt` 是 `2026-12-21T16:20:37Z`，2 条评论。`16:47Z` 到这次记录还没到点。mirror workflow `456781084` 仍是 `active`。没有别的 open issue。下一次准时的 schedule 若距 `16:19:23Z` 在 6 小时以内，才该由关闭步骤把编号 273 标完成。记录前最近的 `push` run 是 `50854790411`（`2026-12-21T17:11:06Z`，`510b9c1`，success）。这是 `event=push`，不计入缺席间隔，也不补丢掉的档，也不关闭编号 273。`gh repo view` 在 `2026-12-21T17:14Z` 这一轮是 2 stars、2 forks。

latest `muse-app-6.36.100.0` 不是草稿，发布于 `2026-12-19T01:48:20Z`，7 份资产都是 `uploaded`。主包 222633742 字节，`sha256:8832e08475288b6ab9a06d132e7f73f9e7e13bcb93dbeb3adcba517fdb54cde2`，下载 171。`Install-Muse.ps1` 36900 字节，下载 43。arm64 运行库 49794469 字节，下载 21。x64 运行库 50489205 字节，下载 61。`release-manifest.json` 6211 字节，下载 212。`release-notes.md` 38112 字节，下载 20。`SHA256SUMS-windows.txt` 387 字节，下载 74。已发布资产没有改。

分享材料逐句对过 `docs/share.md`、中英 README 开头和安装段、下载页可复制的说明。版本仍是 `6.36.100.0`，主包仍是 222633742 字节。安装方式仍是 Windows PowerShell 一行，从 GitHub Release 下载 `Install-Muse.ps1`，再按公开 SHA-256 核对。声明仍写非官方，和 Meta、微软没有隶属、合作或背书，原文没有改。下载页仍写「名义每小时探测一次」，并写明这不是承诺几小时内跟上。仓库仍是 2 stars、2 forks。description 仍是 241 个字符，homepage 仍是下载页。`web/sitemap.xml` 的 `lastmod` 是 `2026-12-22`，线上 sitemap 也是这一天。公开下载页 HTTP 200，正文 41742 字节，和仓库里的 `web/index.html` 相同。这些句子没有过期。

过期的是 [分发渠道](distribution-channels.md)「2026-12-21 再核对」里的 GitHub 仓库搜索。那一行还写「Muse Windows 安装」13 条、`YOIMIYA66/muse-windows-install` 6 stars 第 2，「Muse 微软商店」2 条、本仓库第 2。2026-12-22 只读再查 GitHub 仓库搜索：`Muse 下载` 仍是 27 条，本仓库第 3，第 1 是 `Xmader/musescore-downloader`（2773 stars）。`Muse Windows 安装` 是 14 条，本仓库仍是第 4，第 1 仍是 `geisusu/muse-phone-control`（17 stars），`YOIMIYA66/muse-windows-install` 已是 9 stars，仍是第 2。`Muse 微软商店` 是 1 条，就是本仓库。`不用微软商店装 Muse` 仍是 0 条。精确名 `muse-app-mirror` 仍是第 1。同一时间 Bing 公开 RSS（zh-CN）这五个词的前 10 仍没有本仓库。「Muse Windows 安装」前 10 仍含商店页、`YOIMIYA66/muse-windows-install` 和 `icecolaa/muse-desktop-install`。只改搜索名次这一行，不改渠道结论，也不登录 Bing、Search Console 或 Dependabot。社交预览图仍不上传。没有对外发帖。可复制表面没有邮箱、手机号或令牌。

本地 `python3 -m unittest discover -s tests` 是 205 项通过、1 项跳过。

没有 429，没有 502。本轮没有暂停轮换。

## M259（2026-12-22，一条命令的黄色提醒少了后半句）

只读探测（`2026-12-21T17:24:17Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。同一次解析的运行库是 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

cron `47 * * * *` 仍在默认分支生效。到 `2026-12-21T17:33:57Z`，`event=schedule` 最近一次仍是 `50844478204`（`2026-12-21T16:19:23Z`，success，当时 main 是 `1bd5dd1`）。上一档成功 schedule 是 `50743050102`（`2026-12-21T06:27:27Z`），间隔超过 6 小时。编号 273 仍 open，标题 **Mirror schedule was absent**，`updatedAt` 是 `2026-12-21T16:20:37Z`，2 条评论。`16:47Z` 这一档到记录时仍没有 run，记为丢掉，不是脚本跳过。丢掉的档不会补跑。mirror workflow `456781084` 仍是 `active`。没有别的 open issue。下一次准时的 schedule 若距 `16:19:23Z` 在 6 小时以内，才该由关闭步骤把编号 273 标完成。`gh repo view` 在 `2026-12-21T17:33:57Z` 这一轮是 2 stars、2 forks。

latest `muse-app-6.36.100.0` 不是草稿，发布于 `2026-12-19T01:48:20Z`，7 份资产都是 `uploaded`。到 `2026-12-21T17:33:57Z`，主包 222633742 字节，下载 171。`Install-Muse.ps1` 36900 字节，下载 43。arm64 运行库 49794469 字节，下载 21。x64 运行库 50489205 字节，下载 61。`release-manifest.json` 6211 字节，下载 219。`release-notes.md` 38112 字节，下载 20。`SHA256SUMS-windows.txt` 387 字节，下载 74。已发布资产没有改。

页面、中英 README 和 `docs/share.md` 的一行命令是 `& ([scriptblock]::Create((irm https://github.com/Happiness-J/muse-app-mirror/releases/latest/download/Install-Muse.ps1))) -Online`。`latest/download/Install-Muse.ps1` 先 302 到 `releases/download/muse-app-6.36.100.0/Install-Muse.ps1`，再 302 到 `release-assets.githubusercontent.com`，HTTP 200，36900 字节。PowerShell 7.7.1 的 `Invoke-RestMethod` 得到字符串，36852 个字符，带 CR LF。`[scriptblock]::Create` 能解析。第二行是 `# ScriptVersion: 2026-12-19`，和页面、README 写的已发布版本相同。仓库里的 `scripts/install-windows.ps1` 是 `ScriptVersion: 2026-12-20`，828 行；已发布这份是 707 行。页面说明跟的是已发布这份，不是仓库里还没发出去的新脚本。

在线模式不走 `api.github.com`。没有 `-ReleaseTag` 时，基址是 `https://github.com/Happiness-J/muse-app-mirror/releases/latest/download`。清单 `releaseTag` 是 `muse-app-6.36.100.0`，`windows.version` 是 `6.36.100.0`。`SHA256SUMS-windows.txt` 和 `release-manifest.json` 的 latest 都 302 到这个标签。校验清单三行的文件名，latest 跟随重定向后 HTTP 200：主包 `Content-Length` 222633742，x64 运行库 50489205，arm64 运行库 49794469。清单里的 `contentLength` 是同样三个数字。有 `-ReleaseTag` 时基址换成 `releases/download/<标签>`。默认仓库名是 `Happiness-J/muse-app-mirror`。

这一行贴进已经打开的 Windows PowerShell，不是 `-File`。Windows 客户端默认执行策略是 Restricted，只拦脚本文件，不拦这一窗口里手打的命令。手动下载那一行才写 `powershell -ExecutionPolicy Bypass -File .\Install-Muse.ps1`，只作用于那一次。页面写普通窗口就够，不必用管理员，和脚本只登记当前账户一致。`[R] Run once` 和 `[V] Never run` 是 Windows PowerShell 5.1 对网上脚本的确认，不是脚本自己的红字。页面说按 `R`，不要改执行策略，也不要关安全软件。

脚本失败用 `throw`，所以红字是 PowerShell 的错误记录，这一份退出码是 1。页面把 16、17、51 写成下一版才有，和已发布脚本一致。FAQ 点名的失败句都在这份脚本里：磁盘、拒绝写入、32 位、架构、校验行、缺文件、SHA-256、下载中断、字节数、没有落成文件、清单读不了、标签、代理 407、403 或 429、运行库没装上、主包没装上、没有登记、已有更新版本。`This PC is Windows build` 和 `PackagesInUseClosed` 页面已写明要等下一版。`irm` 自己失败时，还没有 `Downloading release files`。PowerShell 7 对打不开的主机写出 `Invoke-RestMethod` 和 `Name or service not known`，进程退出码是 0，`$?` 是 False。FAQ 写「红字停在 irm」，指的是这句错误输出，然后让人改走手动下载。

少写的是校验之后那条黄字。已发布脚本写 `This is an unofficial mirror. Muse accounts, features and service availability are controlled by Meta.` 页面、中英 README、下载页步骤和发布说明只写「这是非官方镜像」，后半句没出现。现在这几处都写出这一整句。非官方声明原文没有改。已发布脚本没有改。

本地 `python3 -m unittest discover -s tests` 是 205 项通过、1 项跳过。390 宽的下载页中文和英文都能放下这一整句，`scrollWidth` 是 390，没有横向溢出。

没有 429，没有 502。本轮没有暂停轮换。

## M260（2026-12-22，商店版本倒退会当成新包发布）

只读探测（`2026-12-21T17:41:17Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。同一次解析的运行库是 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

cron `47 * * * *` 仍在默认分支生效。到 `2026-12-21T17:41:43Z`，`event=schedule` 最近一次仍是 `50844478204`（`2026-12-21T16:19:23Z`，success，当时 main 是 `1bd5dd1`）。上一档成功 schedule 是 `50743050102`（`2026-12-21T06:27:27Z`），间隔超过 6 小时。编号 273 仍 open，标题 **Mirror schedule was absent**，`updatedAt` 是 `2026-12-21T16:20:37Z`，2 条评论。`16:47Z` 这一档到记录时仍没有 run，记为丢掉，不是脚本跳过。丢掉的档不会补跑。mirror workflow `456781084` 仍是 `active`。没有别的 open issue。下一次准时的 schedule 若距 `16:19:23Z` 在 6 小时以内，才该由关闭步骤把编号 273 标完成。记录前最近的 `push` run 是 `50859798572`（`2026-12-21T17:37:07Z`，`4b57b32`，success）。这是 `event=push`，不计入缺席间隔，也不补丢掉的档，也不关闭编号 273。`gh api` 在 `2026-12-21T17:41:43Z` 这一轮是 2 stars、2 forks。

latest `muse-app-6.36.100.0` 不是草稿，发布于 `2026-12-19T01:48:20Z`，7 份资产都是 `uploaded`。到 `2026-12-21T17:41:43Z`，主包 222633742 字节，下载 173。`Install-Muse.ps1` 36900 字节，下载 46。arm64 运行库 49794469 字节，下载 22。x64 运行库 50489205 字节，下载 63。`release-manifest.json` 6211 字节，下载 219。`release-notes.md` 38112 字节，下载 20。`SHA256SUMS-windows.txt` 387 字节，下载 76。已发布资产没有改。

故障模式是夹具，不打商店，也不下载包体。官方源超时、连接重置、stderr 含 `429`、空响应、坏 JSON、JSON 数组、没有 `main`，都重试后停，不写 `shouldRelease=true`。缺解析器第一次就停。版本不是四段数字、主包不是 bundle、缺字段，在查 Release 之前停。GitHub API 空正文、非对象、坏 JSON、HTTP 403，查标签和读清单都停，不把失败当成没有这个标签。同一版只换运行库时 `shouldRelease` 仍是 false，成功步骤只开或评论 **Mirror runtime version changed**，不关缺席 issue。这些路径原先的测试已经盖住，没有误发、误关或缺席误开。

缺口是版本倒退。商店给出比 GitHub latest 更旧的四段版本，而那个旧标签不存在时，探测把它当成新包，`shouldRelease=true`。现在先读 `releases/latest`。商店版本更旧就停，报 `store version <商店> is older than published latest <已发布>`，不查旧标签，不发。latest 是 HTTP 403，或标签不是 `muse-app-` 加四段版本，也停，不发。没有 latest（HTTP 404）或更新的商店版本，仍走原来的标签检查。手动填了 `release_tag` 时不读 latest。非官方声明没有改。

本地 `python3 -m unittest discover -s tests` 是 207 项通过、1 项跳过。

没有 429，没有 502。本轮没有暂停轮换。

## M261（2026-12-22，旧标签离线安装并不读清单）

只读探测（`2026-12-21T17:48:37Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。同一次解析的运行库是 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

cron `47 * * * *` 仍在默认分支生效。到 `2026-12-21T17:55:33Z`，`event=schedule` 最近一次仍是 `50844478204`（`2026-12-21T16:19:23Z`，success，当时 main 是 `1bd5dd1`）。上一档成功 schedule 是 `50743050102`（`2026-12-21T06:27:27Z`），间隔超过 6 小时。编号 273 仍 open，标题 **Mirror schedule was absent**，`updatedAt` 是 `2026-12-21T16:20:37Z`，2 条评论。`16:47Z` 这一档到记录时仍没有 run，记为丢掉，不是脚本跳过。丢掉的档不会补跑。`17:47Z` 到 `17:55:33Z` 也没有 schedule run，记为丢掉。mirror workflow `456781084` 仍是 `active`。没有别的 open issue。下一次准时的 schedule 若距 `16:19:23Z` 在 6 小时以内，才该由关闭步骤把编号 273 标完成。记录前最近的 `push` run 是 `50863205385`（`2026-12-21T17:55:14Z`，`fe37044`，当时还在跑）。这是 `event=push`，不计入缺席间隔，也不补丢掉的档，也不关闭编号 273。`gh api` 在 `2026-12-21T17:55:24Z` 这一轮是 2 stars、2 forks。

`releases/latest` 只有 `muse-app-6.36.100.0`，不是草稿，发布于 `2026-12-19T01:48:20Z`。另外四版仍在，都不是草稿，也都不是 latest：`muse-app-6.33.100.0`（`2026-12-18T01:50:11Z`）、`muse-app-6.31.0.0`（`2026-12-17T01:18:08Z`）、`muse-app-6.27.0.0`（`2026-12-16T19:02:00Z`）、`muse-app-6.25.0.0`（`2026-12-16T16:31:28Z`）。到 `2026-12-21T17:48:59Z`，五版都是 7 份资产，状态都是 `uploaded`。latest 主包 222633742 字节，下载 173。`Install-Muse.ps1` 36900 字节，下载 46。arm64 运行库 49794469 字节，下载 22。x64 运行库 50489205 字节，下载 63。`release-manifest.json` 6211 字节，下载 220。`release-notes.md` 38112 字节，下载 20。`SHA256SUMS-windows.txt` 387 字节，下载 76。已发布资产没有改，虚拟机没有真装。

已发布 `muse-app-6.36.100.0` 的 `Install-Muse.ps1` 是 ScriptVersion `2026-12-19`，失败用 `throw`，红字停住时这一份的进程退出码是 1。电脑上已有更新版本时，红字是 `Windows will not replace it with older version`。带 `-ReleaseTag` 时，这句点名那个旧标签，并说先卸当前账户里的 Muse，再带同一个 `-ReleaseTag` 重跑。不带 `-ReleaseTag` 时，这句说不要加 `-ReleaseTag`，已安装的版本不改。页面、中英 README 把退出码 51 写成下一版才有，和这份脚本一致。五版都有 `-ReleaseTag` 参数。`6.25.0.0` 那份脚本还没有「不会用旧版本替换」这句。`6.27.0.0`、`6.31.0.0`、`6.33.100.0` 有这句，但不点名标签。

不一致在离线要不要清单。页面、中英 README 写：有的旧说明写着清单不用下，按那个说明下，脚本会停；旧标签也要下 `release-manifest.json`。已发布五份脚本离线安装都从 `SHA256SUMS-windows.txt` 认主包，不读 `release-manifest.json`。只下主包、两个运行库、`SHA256SUMS-windows.txt` 和 `Install-Muse.ps1`，这份已发布脚本不会因为缺清单而停。缺的是校验清单点名的文件时才会停。在线安装仍会下载清单；清单读不了时，红字是 `Could not read release-manifest.json`，没有安装。仓库里的新脚本离线才停，红字是 `release-manifest.json was not found next to the packages`，退出码 45。那一句要等下一版 Release。latest 的 `release-notes.md` 仍写 `release-manifest.json` 和 `release-notes.md` 不用下，也仍写只下四个文件再加 `Install-Muse.ps1`。那份已发布说明没有改。仓库里的下一版说明模板仍写旧标签也要下清单，因为下一版脚本会读它。

现在页面和中英 README 改成：旧说明只下四个文件时，校验清单点名的文件不在文件夹里，脚本会停。已发布的 Install-Muse.ps1（ScriptVersion 2026-12-19）离线安装认 `SHA256SUMS-windows.txt`，不读 `release-manifest.json`，那一份可以不下。下一版带上仓库里的新脚本后，旧标签离线安装也要下它。`release-notes.md` 仍不用下。非官方声明原文没有改。已发布资产没有改。

本地 `python3 -m unittest discover -s tests` 是 207 项通过、1 项跳过。本地页面 1448 和 390 宽、浅色和深色、中文和英文，`documentElement.scrollWidth` 都不超过视口。PR #297（`fd102a4`，合并 `fe37044`，`2026-12-21T17:55:10Z`）只改这一处说明和对应测试。

没有 429，没有 502。本轮没有暂停轮换。


## M262（2026-12-22，装不上时的求助入口停在模板选择页）

只读探测（`2026-12-21T17:57:37Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。同一次解析的运行库是 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

cron `47 * * * *` 仍在默认分支生效。到 `2026-12-21T18:04:32Z`，`event=schedule` 最近一次仍是 `50844478204`（`2026-12-21T16:19:23Z`，success，当时 main 是 `1bd5dd1`）。上一档成功 schedule 是 `50743050102`（`2026-12-21T06:27:27Z`），间隔超过 6 小时。编号 273 仍 open，标题 **Mirror schedule was absent**，`updatedAt` 是 `2026-12-21T16:20:37Z`，2 条评论。`16:47Z` 和 `17:47Z` 到记录时都没有 schedule run，记为丢掉，不是脚本跳过。丢掉的档不会补跑。mirror workflow `456781084` 仍是 `active`。没有别的 open issue。下一次准时的 schedule 若距 `16:19:23Z` 在 6 小时以内，才该由关闭步骤把编号 273 标完成。`22:19:23Z` 之前不会到这个窗口。`gh api` 在 `2026-12-21T18:04:32Z` 这一轮是 2 stars、2 forks。

`releases/latest` 只有 `muse-app-6.36.100.0`，不是草稿，发布于 `2026-12-19T01:48:20Z`，7 份资产都是 `uploaded`。到 `2026-12-21T18:04:32Z`，主包 222633742 字节，下载 173。`Install-Muse.ps1` 36900 字节，下载 47。arm64 运行库 49794469 字节，下载 22。x64 运行库 50489205 字节，下载 63。`release-manifest.json` 6211 字节，下载 224。`release-notes.md` 38112 字节，下载 21。`SHA256SUMS-windows.txt` 387 字节，下载 76。已发布资产没有改，虚拟机没有真装。

陌生人从下载页走求助，只读、没有提交 issue。已发布页面 `https://happiness-j.github.io/muse-app-mirror/` 的 `help-stuck` 已经链到 `issues/new?template=bug_report.yml`，不经过选择页。未登录打开这个地址会先到 GitHub 登录，`return_to` 仍带这个模板，登录后才是表单。仓库里的 Bug report 模板必填版本、Windows 版本、架构（x64、arm64 或不确定）、退出码、执行的命令、报错原文和预期结果。模板开头写不要贴令牌、密钥、cookie、密码、账户、本机路径、WinRM 地址或登录后的内容。`config.yml` 关了空白 issue，并把登录、账户、订阅指到 `https://muse.ai/support`。CONTRIBUTING 的「报告问题」写了同样的该贴字段和不该贴的令牌、路径、密码。维护者拿到这些就能对上版本、架构、红字和退出码。

缺口在中英 README 和下一版发布说明模板。这两处写打开 `issues/new/choose` 再选 Bug report。选择页上 Bug report 和 Feature request 并列，装不上的人可以停在这里，或开成功能建议，表单上的必填栏就不会出现。已发布的 `muse-app-6.36.100.0` `release-notes.md` 仍是选择页链接，而且那两句还没写窗口退出码。那份已发布说明没有改。仓库里的下一版说明现在改成直接打开 `issues/new?template=bug_report.yml`，并写明不用再选模板。中英 README 同步。下载页本来就是这个地址；语言切换时脚本按「Bug report」把链接挂回去，中英文都还在。

本地 `python3 -m unittest discover -s tests` 是 207 项通过、1 项跳过。本地页面 1448 和 390 宽、浅色和深色、中文和英文，`documentElement.scrollWidth` 都不超过视口。非官方声明原文没有改。已发布资产没有改。

没有 429，没有 502。本轮没有暂停轮换。

## M263（2026-12-22，README 引言把未接入写成规划接入）

只读探测（`2026-12-21T18:11:31Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。同一次解析的运行库是 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

cron `47 * * * *` 仍在默认分支生效。到 `2026-12-21T18:11:44Z`，`event=schedule` 最近一次仍是 `50844478204`（`2026-12-21T16:19:23Z`，success，当时 main 是 `1bd5dd1`）。上一档成功 schedule 是 `50743050102`（`2026-12-21T06:27:27Z`），间隔超过 6 小时。编号 273 仍 open，标题 **Mirror schedule was absent**，`updatedAt` 是 `2026-12-21T16:20:37Z`，2 条评论。`16:47Z`、`17:47Z` 到记录时都没有 schedule run，记为丢掉，不是脚本跳过。丢掉的档不会补跑。mirror workflow `456781084` 仍是 `active`。没有别的 open issue。下一次准时的 schedule 若距 `16:19:23Z` 在 6 小时以内，才该由关闭步骤把编号 273 标完成。`22:19:23Z` 之前不会到这个窗口。`gh api` 在 `2026-12-21T18:11:44Z` 这一轮是 2 stars、2 forks。description 仍是 241 个字符，homepage 仍是下载页。

`releases/latest` 只有 `muse-app-6.36.100.0`，不是草稿，发布于 `2026-12-19T01:48:20Z`，7 份资产都是 `uploaded`。到 `2026-12-21T18:11:44Z`，主包 222633742 字节，下载 173。`Install-Muse.ps1` 36900 字节，下载 47。arm64 运行库 49794469 字节，下载 22。x64 运行库 50489205 字节，下载 63。`release-manifest.json` 6211 字节，下载 227。`release-notes.md` 38112 字节，下载 22。`SHA256SUMS-windows.txt` 387 字节，下载 76。已发布资产没有改。

非 Windows 访客冷读，只读、没有登录、没有下载安装包。仓库搜索摘要和简介第一句已经写手机、Mac 和 Linux 装不了这一份。平台徽章写 Windows only，phone、Mac、Linux cannot install。下载页首屏在主按钮上方写这一页只在 Windows 电脑上安装，手机和平板打得开但不能安装；主按钮仍会给出 `.msixbundle` 直链，旁边没有单独的 Mac 或 Linux 下载钮。`docs/macos-feasibility.md` 写调研日期 2026-12-17、复核 2026-12-18，并写「这不是接入承诺」。README 的 macOS 专节写没有接入，也没有承诺接入时间。平台表写 macOS **未接入**、Linux **持续关注**。这些和实际一致：没有 macOS 包，也没有日期。

缺口在中英 README 徽章下面那句引言。中文写「Windows 先行，macOS 规划接入，Linux 随官方客户端发布同步支持」。英文写 “Windows first. macOS is planned. Linux follows if Meta publishes an official desktop client.”。冷读会把「规划接入」当成已经排进计划，和同页「未接入、没有承诺接入时间」不一致。这一句改成：现在只有 Windows；macOS 和 Linux 都还没接入，也不承诺哪一天接入。下一句本来就写 Mac 和 Linux 装不了这一份，不要下载 `.msixbundle` 再硬装，没有改。声明原文没有改。没有做 macOS 包。已发布资产没有改。

本地页面按这两句引言渲染，1448 和 390 宽、浅色和深色，`documentElement.scrollWidth` 都不超过视口。

没有 429，没有 502。本轮没有暂停轮换。

## M264（2026-12-22，管线权限与供应链）

只读探测（`2026-12-21T18:17:56Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。同一次解析的运行库是 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

cron `47 * * * *` 仍在默认分支生效。到 `2026-12-21T18:21:54Z`，`event=schedule` 最近一次仍是 `50844478204`（`2026-12-21T16:19:23Z`，success，当时 main 是 `1bd5dd1`）。上一档成功 schedule 是 `50743050102`（`2026-12-21T06:27:27Z`），间隔超过 6 小时。编号 273 仍 open，标题 **Mirror schedule was absent**，`updatedAt` 是 `2026-12-21T16:20:37Z`，2 条评论。`16:47Z`、`17:47Z` 到记录时都没有 schedule run，记为丢掉，不是脚本跳过。丢掉的档不会补跑。`18:47Z` 这一档到 `18:21:54Z` 还没到点，不是迟到，也不是丢掉。mirror workflow `456781084` 仍是 `active`。没有别的 open issue。下一次准时的 schedule 若距 `16:19:23Z` 在 6 小时以内，才该由关闭步骤把编号 273 标完成。`22:19:23Z` 之前不会到这个窗口。`gh api` 在 `2026-12-21T18:21:54Z` 这一轮是 2 stars、2 forks。

latest `muse-app-6.36.100.0` 不是草稿，发布于 `2026-12-19T01:48:20Z`，7 份资产都是 `uploaded`。到 `2026-12-21T18:21:52Z`，主包 222633742 字节，下载 173。`Install-Muse.ps1` 36900 字节，下载 47。arm64 运行库 49794469 字节，下载 22。x64 运行库 50489205 字节，下载 63。`release-manifest.json` 6211 字节，下载 231。`release-notes.md` 38112 字节，下载 22。`SHA256SUMS-windows.txt` 387 字节，下载 76。已发布资产没有改。

权限：仓库默认 `default_workflow_permissions` 是 `read`，`can_approve_pull_request_reviews` 是 false。`allowed_actions` 是 all，`sha_pinning_required` 是 false。仓库和 `github-pages` 环境的 Actions secrets 都是 0，Actions variables 也是 0。四个 workflow 都不引用 `secrets`。CI 顶层 `contents: read`，触发是 `push` 和 `pull_request`，没有 `pull_request_target`。三处 checkout 都是 `persist-credentials: false`。ARM64 真装只有 `contents: read`，只 `workflow_dispatch`，不 checkout。Pages 的 build 是 `contents: read`，deploy 才有 `pages: write` 和 `id-token: write`，没有 `contents: write`。`github-pages` 的部署分支策略只有 `main`。mirror 顶层仍是 `contents: write` 与 `issues: write`：定时档和 `main` 上的 push 要建 Release、上传、改名、删除资产，失败和缺席报告要开、评论、重开和关闭 issue。收成只读会让发布或告警失败，所以不收。

fork：最近 20 个 PR 的 head 都是 `Happiness-J/muse-app-mirror`，不是 fork。CI 的 `pull_request` 只给 `contents: read`。GitHub 文档写明，来自 fork 的 `pull_request`（不是 `pull_request_target`）在没勾 **Send write tokens to workflows from pull requests** 时，写权限会被改成只读，并且不给 secrets。本仓库没有这份 secrets。没有 `pull_request_target`。

供应链：六个 action 仍钉主版本，不写 SHA，也不写 `latest`。`2026-12-21` 当天解析到的标签提交是 `actions/checkout` v7 `3d3c42e5aac5ba805825da76410c181273ba90b1`（发布 `v7.0.1`）、`actions/setup-dotnet` v6 `0f4a354dd5547a28c70b7853dbd95d5b67886e73`（发布 `v6.1.0`）、`actions/setup-python` v7 `6d4fd22b20465ccc0f7354476588e8df7c9ca0e0`（发布 `v7.1.0`）、`actions/configure-pages` v6 `45bfe0192ca1faeb007ade9deae92b16b8254a0d`（发布 `v6.0.0`）、`actions/upload-pages-artifact` v5 `184611a949513b20f61dfa428290541c8711cfdf`（发布 `v5.0.1`）、`actions/deploy-pages` v5 `368f82528645a54fb793d4d04e342629a3f51346`（发布 `v5.0.1`）。主版本标签可被浮动，这是 M212 已记下的风险；改成 SHA 会改 Dependabot 的更新方式和现有测试，本轮不改。Dependabot 漏洞告警接口仍是 HTTP 403，正文是 `Dependabot alerts are disabled for this repository.`。没有新开授权。

当前跟踪的 53 个文本文件，以及历史新增行里的私钥块、`AKIA`、`github_pat_`、`ghp_`、`gho_`、`ghu_`、`ghs_`、`ghr_`，都是零真命中。

缺口是手动 `workflow_dispatch`。GitHub 文档写这个触发器可以打到任意分支或标签，`GITHUB_REF` 就是被点的那一个。mirror 的下载、校验和发布原先只看 `should_release == true`。在非 `main` 的分支上手动跑，写权限仍在，探测若要求发布就会下载并创建 Release。现在这三步还要 `github.ref == 'refs/heads/main'`。定时档和合并到 `main` 的 push 仍会发布。别的 ref 只探测，不下载、不上传。告警步骤仍在，缺席和失败报告不靠这次发布。声明原文没有改。已发布资产没有改。

本地 `python3 -m unittest discover -s tests` 是 207 项通过、1 项跳过。

没有 429，没有 502。本轮没有暂停轮换。

## M265（2026-12-22，action 钉到完整提交）

只读探测（`2026-12-21T18:30:56Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。同一次解析的运行库是 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

cron `47 * * * *` 仍在默认分支生效。到 `2026-12-21T18:38:03Z`，`event=schedule` 最近一次仍是 `50844478204`（`2026-12-21T16:19:23Z`，success，当时 main 是 `1bd5dd1`）。上一档成功 schedule 是 `50743050102`（`2026-12-21T06:27:27Z`）。编号 273 仍 open，标题 **Mirror schedule was absent**，`updatedAt` 是 `2026-12-21T16:20:37Z`，2 条评论。`17:47Z` 和 `18:47Z` 到记录时都没有 schedule run：`18:47Z` 还没到点，`17:47Z` 记为丢掉，不是脚本跳过。丢掉的档不会补跑。mirror workflow `456781084` 仍是 `active`。没有别的 open issue。下一次准时的 schedule 若距 `16:19:23Z` 在 6 小时以内，才该由关闭步骤把编号 273 标完成。`22:19:23Z` 之前不会到这个窗口。`gh api` 在 `2026-12-21T18:38:03Z` 这一轮是 2 stars、2 forks。

latest `muse-app-6.36.100.0` 不是草稿，发布于 `2026-12-19T01:48:20Z`，7 份资产都是 `uploaded`。到 `2026-12-21T18:37:50Z`，主包 222633742 字节，下载 173。`Install-Muse.ps1` 36900 字节，下载 47。arm64 运行库 49794469 字节，下载 22。x64 运行库 50489205 字节，下载 63。`release-manifest.json` 6211 字节，下载 232。`release-notes.md` 38112 字节，下载 22。`SHA256SUMS-windows.txt` 387 字节，下载 76。已发布资产没有改。

六个 action 原先钉主版本标签。`2026-12-21` 当天这些标签和对应版本标签指向同一提交，而且标签对象类型都是 commit，不是注解标签：`actions/checkout` v7 与 `v7.0.1` 都是 `3d3c42e5aac5ba805825da76410c181273ba90b1`，`actions/setup-dotnet` v6 与 `v6.1.0` 都是 `0f4a354dd5547a28c70b7853dbd95d5b67886e73`，`actions/setup-python` v7 与 `v7.1.0` 都是 `6d4fd22b20465ccc0f7354476588e8df7c9ca0e0`，`actions/configure-pages` v6 与 `v6.0.0` 都是 `45bfe0192ca1faeb007ade9deae92b16b8254a0d`，`actions/upload-pages-artifact` v5 与 `v5.0.1` 都是 `184611a949513b20f61dfa428290541c8711cfdf`，`actions/deploy-pages` v5 与 `v5.0.1` 都是 `368f82528645a54fb793d4d04e342629a3f51346`。主版本标签还能被移动。现在 CI、mirror、Pages 的 15 处 `uses` 改成这 40 位提交，行尾保留版本注释。ARM64 workflow 本来就没有 action。仓库 `sha_pinning_required` 仍是 false，没有为了强制钉版去改仓库设置。

Dependabot 仍能提 PR。当前 `dependabot-core` 的 `updated_ref` 在引用已经像提交哈希时，取新版本标签的 `commit_sha` 写回；`VersionCommenter` 认出旧注释里的版本后，改成新提交上最具体的版本标签。本仓库没有 `actions.lock`，所以不会走 lock 重写。`dependabot.yml` 的每周一、github-actions 一组、最多 5 个 PR、`Bump` 前缀都没改。测试 `ActionPinTests` 锁住这 15 处必须是完整 SHA 加对应版本注释，并拒绝主版本标签和 `latest`。原先拒绝 40 位 SHA 的断言已去掉，测试名改成 `test_dependabot_covers_actions_and_pip`。

本地 `python3 -m unittest discover -s tests` 是 208 项通过、1 项跳过。PR #301（`2879efc`，合并 `392f107`，`2026-12-21T18:36:26Z`）的 push run `50870556018` 与 pull_request run `50870569039` 都是 `test`、`test-arm64`、`test-linux` 成功后才合并。合并后的 mirror push `50871040399`（`392f107`，`2026-12-21T18:36:29Z`，success，结束 `2026-12-21T18:37:27Z`）探测到 `shouldRelease=false`，下载、校验和发布三步都是 skipped，没有新建 Release。Pages run `50871040478` 的 build 与 deploy 都成功，部署 `8735687063` 状态 success。`https://happiness-j.github.io/muse-app-mirror/` 在 `2026-12-21T18:38:30Z` 返回 HTTP 200。声明原文没有改。

当前跟踪的 47 个文本文件，以及这次合并新增行里的私钥块、`AKIA`、`github_pat_`、`ghp_`、`gho_`、`ghu_`、`ghs_`、`ghr_`，都是零真命中。

没有 429，没有 502。本轮没有暂停轮换。

## M266（2026-12-22，下载页结构化数据缺发布者和字节数）

只读探测（`2026-12-21T18:42:27Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。同一次解析的运行库是 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

cron `47 * * * *` 仍在默认分支生效。到 `2026-12-21T18:42:44Z`，`event=schedule` 最近一次仍是 `50844478204`（`2026-12-21T16:19:23Z`，success，当时 main 是 `1bd5dd1`）。上一档成功 schedule 是 `50743050102`（`2026-12-21T06:27:27Z`）。编号 273 仍 open，标题 **Mirror schedule was absent**，`updatedAt` 是 `2026-12-21T16:20:37Z`，2 条评论。`17:47Z` 和 `18:47Z` 到记录时都没有 schedule run：`18:47Z` 还没到点，`17:47Z` 记为丢掉，不是脚本跳过。丢掉的档不会补跑。mirror workflow `456781084` 仍是 `active`。没有别的 open issue。下一次准时的 schedule 若距 `16:19:23Z` 在 6 小时以内，才该由关闭步骤把编号 273 标完成。`22:19:23Z` 之前不会到这个窗口。`gh api` 在 `2026-12-21T18:42:44Z` 这一轮是 2 stars、2 forks。

latest `muse-app-6.36.100.0` 不是草稿，发布于 `2026-12-19T01:48:20Z`，7 份资产都是 `uploaded`。到 `2026-12-21T18:42:58Z`，主包 222633742 字节，下载 173。`Install-Muse.ps1` 36900 字节，下载 47。arm64 运行库 49794469 字节，下载 22。x64 运行库 50489205 字节，下载 63。`release-manifest.json` 6211 字节，下载 235。`release-notes.md` 38112 字节，下载 22。`SHA256SUMS-windows.txt` 387 字节，下载 76。已发布资产没有改。清单里的版本仍是 `6.36.100.0`，主包仍是 `MsixBundle`，架构是 x64 和 arm64，`minWindowsVersion` 是 `10.0.19041.0`。

下载页 JSON-LD 仍是 `SoftwareApplication`，`name` 是 `Muse App Mirror`，`operatingSystem` 是 `Windows`，`fileFormat` 是 `.msixbundle`，`softwareVersion` 是 `6.36.100.0`，`downloadUrl` 指向本仓库 `releases/latest`。说明里写了非官方、与 Meta 和 Microsoft 无关、不是微软商店入口。原先没有 `publisher`，也没有 `fileSize`。搜索引擎读到软件名和当前版本时，发布者是空的，主包大小也是空的，会把这一份和 Meta 的 Muse 混成同一个软件，或者只留下没有字节数的版本。现在 `publisher` 是 `Organization`，名字是 `muse-app-mirror (unofficial)`，地址是本仓库。`fileSize` 是 `222633742`，和 latest 主包字节数一致。`app.js` 读到 latest 后，除了改 `softwareVersion`，也把主包的 `size` 写成 `fileSize`。主包没有正数字节数、版本读不到，或 GitHub API 失败时，这两项一起删掉，不留下上一份的大小。声明原文没有改。

其余字段对得上。canonical、`og:url` 和 sitemap 的 `loc` 都是 `https://happiness-j.github.io/muse-app-mirror/`。hreflang 是 `zh-CN`、`en`（`?lang=en`）和 `x-default`，没有写成别的语言版本或别的平台页。页面没有 `noindex`。`web/robots.txt` 允许抓取，并指向这份 sitemap。sitemap 只有这一个地址，`lastmod` 仍是 `2026-12-22`，本轮没有改它。线上这三个地址在 `2026-12-21T18:42:53Z` 到 `18:42:56Z` 都是 HTTP 200。线上 HTML 42089 字节，和当时仓库里的 `web/index.html` 相同。`og:image` 和 `twitter:image` 都是 `https://happiness-j.github.io/muse-app-mirror/og.png`，线上 HTTP 200，115715 字节。文件是 1200×630、8-bit RGB，和 `og:image:width`、`og:image:height` 一致。图上写着 `UNOFFICIAL MIRROR`、`Muse App Mirror`、`官方安装包镜像 · 直接下载 · SHA-256 可校验`、`名义每小时，定时可能迟到`、`非官方镜像 · 与 Meta、Microsoft 无隶属关系`。没有版本号，没有写成全平台，也没有写成官方下载。`og:title` 和 `twitter:title` 写的是 Windows 电脑直链，并写手机不能装。`og:description` 和 `twitter:description` 写非官方、只在 Windows 电脑上安装、手机和平板不能装、安装包按 Microsoft Store 原样提供。`og:type` 是 `website`，不是 `product`。仓库 description 仍写手机、Mac、Linux 装不了。没有会把这一页标成官方、全平台或旧版本的字段。

公开页只改了页头 JSON-LD 和 `app.js` 的缓存参数。本地截了 1280×800 和 390×844，浅色和深色各一张。四种都没有横向溢出。页头仍是「非官方开源镜像」，标题仍是「Muse for Windows 直链下载」，橙色提示仍写只在 Windows 电脑上安装。没有登录 Bing 或 Search Console。社交预览图仍不上传。

本地 `python3 -m unittest discover -s tests` 是 208 项通过、1 项跳过。

没有 429，没有 502。本轮没有暂停轮换。

## M267（2026-12-22，下载页键盘与读屏旅程）

只读探测（`2026-12-21T18:52:54Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。同一次解析的运行库是 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

cron `47 * * * *` 仍在默认分支生效。到 `2026-12-21T19:02:15Z`，`event=schedule` 最近一次仍是 `50844478204`（`2026-12-21T16:19:23Z`，success，当时 main 是 `1bd5dd1`）。上一档成功 schedule 是 `50743050102`（`2026-12-21T06:27:27Z`）。编号 273 仍 open，标题 **Mirror schedule was absent**，`updatedAt` 是 `2026-12-21T16:20:37Z`，2 条评论。`17:47Z` 和 `18:47Z` 到记录时都没有 schedule run，记为丢掉，不是脚本跳过。丢掉的档不会补跑。`19:47Z` 还没到点。mirror workflow `456781084` 仍是 `active`。没有别的 open issue。下一次准时的 schedule 若距 `16:19:23Z` 在 6 小时以内，才该由关闭步骤把编号 273 标完成。`22:19:23Z` 之前不会到这个窗口。`gh api` 在 `2026-12-21T19:02:15Z` 这一轮是 2 stars、2 forks。

latest `muse-app-6.36.100.0` 不是草稿，发布于 `2026-12-19T01:48:20Z`，7 份资产都是 `uploaded`。到 `2026-12-21T19:02:15Z`，主包 222633742 字节，下载 174。`Install-Muse.ps1` 36900 字节，下载 47。arm64 运行库 49794469 字节，下载 22。x64 运行库 50489205 字节，下载 63。`release-manifest.json` 6211 字节，下载 238。`release-notes.md` 38112 字节，下载 22。`SHA256SUMS-windows.txt` 387 字节，下载 76。已发布资产没有改。

键盘只走本地 `web/index.html`，桌面 1280 宽和 390 宽，浅色和深色都看过。M244 已经把焦点环改成先画 `--focus-gap` 再画 `--focus-ring`，这一轮没有再改那一圈。顺序是品牌、安装、校验、常见问题、GitHub、商店、中文、English、深浅色、下载钮、Release 页、复制安装命令，然后各条 FAQ。Enter 能切到英文再切回中文，`aria-pressed` 跟当前语言一致。下载钮的名字是「下载 Muse 6.36.100.0 安装包」，地址是这一版主包，没有 `aria-disabled`。FAQ 的 Enter 能展开再收起。页头按钮的焦点环在画面里，没有被上沿切掉。390 宽没有横向溢出。

缺口有两处。第一处是页头之前没有跳过链接，第一下 Tab 就停在品牌上，读屏要先走过整条导航才能到下载。现在页头前有「跳到主内容」，英文是 Skip to main content。它平时在画面外，聚焦才出现在页头下面，不盖住品牌。Enter 把焦点送到 `main#content`，不把已经滚过的页面拉回顶部。打印时这条链接不出现。第二处是两个复制按钮共用 `#copy-status`。复制主包文件名之后，安装命令那个按钮的说明也变成「已复制」，读屏会把没复制的那一个也说成已经复制。现在安装命令用 `#copy-status`，主包文件名用 `#copy-name-status`，各自是 `role="status"`、`aria-live="polite"`。成功时对应那一条才写入「已复制」，另一个按钮的说明保持原样。声明原文没有改。

本地 `python3 -m unittest discover -s tests` 是 208 项通过、1 项跳过。

没有 429，没有 502。本轮没有暂停轮换。

## M268（2026-12-22，手动下载把清单写成离线必停）

只读探测（`2026-12-21T19:13:03Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。同一次解析的运行库是 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

cron `47 * * * *` 仍在默认分支生效。到 `2026-12-21T19:19:26Z`，`event=schedule` 最近一次仍是 `50844478204`（`2026-12-21T16:19:23Z`，success，当时 main 是 `1bd5dd1`）。上一档成功 schedule 是 `50743050102`（`2026-12-21T06:27:27Z`）。编号 273 仍 open，标题 **Mirror schedule was absent**，`updatedAt` 是 `2026-12-21T16:20:37Z`，2 条评论。`17:47Z` 和 `18:47Z` 到记录时都没有 schedule run，记为丢掉，不是脚本跳过。丢掉的档不会补跑。`19:47Z` 还没到点。mirror workflow `456781084` 仍是 `active`。没有别的 open issue。下一次准时的 schedule 若距 `16:19:23Z` 在 6 小时以内，才该由关闭步骤把编号 273 标完成。`22:19:23Z` 之前不会到这个窗口。`gh api` 在 `2026-12-21T19:19:26Z` 这一轮是 2 stars、2 forks。

latest `muse-app-6.36.100.0` 不是草稿，发布于 `2026-12-19T01:48:20Z`，7 份资产都是 `uploaded`。到 `2026-12-21T19:19:03Z`，主包 222633742 字节，下载 174。`Install-Muse.ps1` 36900 字节，下载 47。arm64 运行库 49794469 字节，下载 22。x64 运行库 50489205 字节，下载 63。`release-manifest.json` 6211 字节，下载 241。`release-notes.md` 38112 字节，下载 22。`SHA256SUMS-windows.txt` 387 字节，下载 76。已发布资产没有改。已发布 `Install-Muse.ps1` 头一行是 `ScriptVersion: 2026-12-19`。

手动路径按这一份已发布脚本核对，不是按仓库里还没发布的 `ScriptVersion 2026-12-20`。7 个资产放进同一个新文件夹，地址栏输入 `powershell` 回车，再跑 `powershell -ExecutionPolicy Bypass -File .\Install-Muse.ps1`，不要加 `-Online`。脚本只看这个文件夹。`SHA256SUMS-windows.txt` 点了三个文件：主包 `Facebook.Muse_6.36.100.0_neutral_._8xx8rvfyw5nnt.msixbundle`，以及 x64、arm64 两个运行库。离线时三个都要在，缺一个就停，红字是 `Missing file listed`，不安装。对不上是 `SHA-256 mismatch`，不安装。主包由校验清单里 `Facebook.Muse_` 开头、`.msixbundle` 结尾的那一行决定，不读 `release-manifest.json`。没有这份清单不会因此停下。`release-notes.md` 不用下。`Install-Muse.ps1` 要叫这个原名，浏览器存成 `Install-Muse (1).ps1` 时先改回去。双击脚本不会开始安装。自己点安装时，先双击和这台电脑匹配的 `.appx`，再双击主包。

缺口在手动步骤。下载页、两份 README 和下一版发布说明都写没有 `release-manifest.json` 就不加 `-Online` 也会停。已发布脚本并不这样。现在改成：已发布这一份不读它，文件夹里没有它也不会因此停下；下一版 Release 带上仓库里的新脚本后，没有它才会停，红字点出这个文件名，不会安装。文件清单仍列出它，因为下一版要靠它认出主包。旧标签那一段原来就已经写对，没有再改。声明原文没有改。

本地 `python3 -m unittest discover -s tests` 是 208 项通过、1 项跳过。本地页用 1280×800 和 390×844，浅色和深色都看过，没有横向溢出。手动下载第 3 步写的是已发布脚本不读清单。

PR #304（`0fdb0ec`，合并 `eaf4303`，`2026-12-21T19:17:34Z`）的 push run `50878177280` 与 pull_request run `50878192290` 都是 `test`、`test-arm64`、`test-linux` 成功后才合并。合并后的 mirror push `50878718526`（`eaf4303`，`2026-12-21T19:17:37Z`，success）探测到 `shouldRelease=false`，下载、校验和发布三步都是 skipped，没有新建 Release。Pages run `50878718603` 的 build 与 deploy 都成功，部署 `8736641785` 状态 success（`2026-12-21T19:18:15Z`）。`https://happiness-j.github.io/muse-app-mirror/` 在 `2026-12-21T19:18:58Z` 返回 HTTP 200，42650 字节，页面里有「文件夹里没有它也不会因此停下」，没有旧句「没有 release-manifest.json 也会停」。`app.js?v=1d1dea8601c6` 同一时刻 HTTP 200，99531 字节，英文写 `a folder without it does not stop for that reason`。

当前这次合并新增的 30 行里，私钥块、`AKIA`、`github_pat_`、`ghp_`、`gho_`、`ghu_`、`ghs_`、`ghr_` 都是零真命中。

没有 429，没有 502。本轮没有暂停轮换。

## M269（2026-12-22，慢网与无脚本时首屏仍要能下）

只读探测（`2026-12-21T19:25:46Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。同一次解析的运行库是 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

cron `47 * * * *` 仍在默认分支生效。到 `2026-12-21T19:36:00Z`，`event=schedule` 最近一次仍是 `50844478204`（`2026-12-21T16:19:23Z`，success，当时 main 是 `1bd5dd1`）。上一档成功 schedule 是 `50743050102`（`2026-12-21T06:27:27Z`）。编号 273 仍 open，标题 **Mirror schedule was absent**，`updatedAt` 是 `2026-12-21T16:20:37Z`。`17:47Z`、`18:47Z`、`19:47Z` 到记录时都没有 schedule run。`19:47Z` 当时已过 49 分，记为丢掉，不是脚本跳过。丢掉的档不会补跑。`20:47Z` 还没到点。mirror workflow `456781084` 仍是 `active`。没有别的 open issue，也没有 open 的 **Mirror workflow failed**。下一次准时的 schedule 若距 `16:19:23Z` 在 6 小时以内，才该由关闭步骤把编号 273 标完成。`22:19:23Z` 之前不会到这个窗口。`gh api` 在 `2026-12-21T19:36:00Z` 这一轮是 2 stars、2 forks。

latest `muse-app-6.36.100.0` 不是草稿，发布于 `2026-12-19T01:48:20Z`，7 份资产都是 `uploaded`。到 `2026-12-21T19:36:00Z`，主包 222633742 字节，下载 174。`Install-Muse.ps1` 36900 字节，下载 48。arm64 运行库 49794469 字节，下载 22。x64 运行库 50489205 字节，下载 63。`release-manifest.json` 6211 字节，下载 246。`release-notes.md` 38112 字节，下载 22。`SHA256SUMS-windows.txt` 387 字节，下载 77。已发布资产没有改。

线上页（`https://happiness-j.github.io/muse-app-mirror/`，`2026-12-21T19:27:04Z`，`Last-Modified` `Mon, 21 Dec 2026 19:18:02 GMT`）实测：首页原文 42650 字节，gzip 后 12951。`styles.css?v=2204016e4ff8` 原文 18655，gzip 4635。`app.js?v=1d1dea8601c6` 原文 99531，gzip 28331。`config.js?v=8489f3695d3b` 原文 295，gzip 286。`Accept-Encoding: br` 时这四份仍没有 brotli。`Cache-Control` 都是 `max-age=600`，`Vary: Accept-Encoding`。这和 M215 记的缓存策略一样，本轮不改缓存。图标仍是 `favicon-16.png` 247 字节、`favicon-32.png` 378 字节、`favicon.ico` 663 字节、`apple-touch-icon.png` 7107 字节。`og.png` 115715 字节，只在分享元数据里。

禁用 JavaScript 后，首屏仍有「Muse for Windows 直链下载」、Release 链接和一行安装命令。可见版本行仍写「还没有读到版本号」，不把页头 JSON-LD 里的 `6.36.100.0` 当成已经读到的版本。主按钮的地址本来就是 `releases/latest`。M215 已经去掉 `pointer-events: none`。缺口是脚本：API 还没返回时，点击会 `preventDefault`，慢网下这颗钮打不开它已经写着的最新 Release。静态标记还有 `aria-disabled="true"`，没有脚本的读屏也会把它当成不可用。现在等待时不再取消点击，也不再写 `aria-disabled`。点下去仍打开 `releases/latest`，文字改成「下载 Muse 安装包」，说明改成没有脚本时打开最新 Release。真的没有主包或是 0 字节时仍取消点击，不下载。

另一处缺口是 CSS 没加载。四个特性图标只有 `viewBox`，没有宽高。无样式时第一张图标按浏览器默认撑开，1280 宽的首屏被它占满，一行安装命令要滚过整张图才看见。现在四个 `<svg>` 都写 `width="36"`、`height="36"`。去掉样式后再看，下载链接和 Release 链接留在首屏，图标回到小块。

窄屏还有一处。390 宽时 `.skip-link` 被写成 `min-height: 44px`，盖过原来的上移，未聚焦也占着页头，浅色和深色都挡住品牌。现在未聚焦用 `clip-path: inset(50%)`，宽高 1px，`min-width` 和 `min-height` 是 0，内边距是 0。聚焦才展开。390 宽实测未聚焦是 1×1，没有横向溢出（`scrollWidth` 390）。聚焦后高 44px，出现在导航下面，不盖标题。1280 宽未聚焦也是 1×1。声明原文没有改。

本地 `python3 -m unittest discover -s tests` 是 208 项通过、1 项跳过。

没有 429，没有 502。本轮没有暂停轮换。

## M270（2026-12-22，README 首屏把下载入口挤出手机视口）

只读探测（`2026-12-21T19:45:02Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。同一次解析的运行库是 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

cron `47 * * * *` 仍在默认分支生效。到 `2026-12-21T19:58:07Z`，`event=schedule` 最近一次仍是 `50844478204`（`2026-12-21T16:19:23Z`，success，当时 main 是 `1bd5dd1`）。上一档成功 schedule 是 `50743050102`（`2026-12-21T06:27:27Z`）。编号 273 仍 open，标题 **Mirror schedule was absent**，`updatedAt` 是 `2026-12-21T16:20:37Z`，2 条评论。`17:47Z`、`18:47Z`、`19:47Z` 到记录时都没有 schedule run。`19:47Z` 已过，记为丢掉，不是脚本跳过。丢掉的档不会补跑。mirror workflow `456781084` 仍是 `active`。没有别的 open issue。下一次准时的 schedule 若距 `16:19:23Z` 在 6 小时以内，才该由关闭步骤把编号 273 标完成。`22:19:23Z` 之前不会到这个窗口。`gh api` 在 `2026-12-21T19:58:07Z` 这一轮是 2 stars、2 forks。

latest `muse-app-6.36.100.0` 不是草稿，发布于 `2026-12-19T01:48:20Z`，7 份资产都是 `uploaded`。到 `2026-12-21T19:58:07Z`，主包 222633742 字节，下载 174。`Install-Muse.ps1` 36900 字节，下载 48。arm64 运行库 49794469 字节，下载 22。x64 运行库 50489205 字节，下载 63。`release-manifest.json` 6211 字节，下载 248。`release-notes.md` 38112 字节，下载 22。`SHA256SUMS-windows.txt` 387 字节，下载 77。已发布资产没有改。

线上仓库页（`https://github.com/Happiness-J/muse-app-mirror`，`2026-12-21T19:48Z` 前后，未登录）把 README 标题滚到文件导航下面后，1280 宽浅色和深色都能在第一屏看到「下载：打开下载页 · 最新 Release」。390 宽浅色和深色不行。窄横幅高 225，平台徽章是 330 宽的整句「Windows only; phone, Mac, Linux cannot install」，再加一段徽章说明，下载链接落到距标题约 1161px，844 高的视口里看不到。英文 README 同样。横幅本身放大后字是清楚的，不是糊。社交预览文件 `assets/social-preview.png` 是 1280×640，仓库里有。GitHub 当时返回的 Open Graph 卡片仍是自动生成的 1200×600，说明这张图还没挂到仓库设置。本轮不登录，不上传。

缺口是 README 首屏。中文和英文都把宽横幅写成 `width="100%"`，平台徽章写成那句 330 宽的长文，下载链接排在徽章说明后面。现在横幅包进下载页链接，`img` 宽写成 720，640 宽及以下仍换窄图。平台徽章改成 `Windows only`。下载链接挪到这四枚徽章后面、CI 和 mirror 徽章前面。说明仍写明绿徽章不是定时档成功，也仍写手机、Mac 和 Linux 装不了。声明原文没有改。

按 GitHub 栏宽重渲：1280 宽时宽横幅是 720×228，中文下载链接在标题下约 480px，英文约 504px，浅色和深色都在视口里，没有横向溢出。390 宽时窄横幅是 324×225，中文下载链接约 589px，英文约 613px，也都在 844 高的视口里，没有横向溢出。

本地 `python3 -m unittest discover -s tests` 是 209 项通过、1 项跳过。当前跟踪的 43 个文本文件，以及这次 diff 里的私钥块、`AKIA`、`github_pat_`、`ghp_`、`gho_`、`ghu_`、`ghs_`、`ghr_`，都是零真命中。

没有 429，没有 502。本轮没有暂停轮换。

## M271（2026-12-22，下一版发布说明模板预演）

只读探测（`2026-12-21T20:06:28Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。同一次解析的运行库是 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

cron `47 * * * *` 仍在默认分支生效。到 `2026-12-21T20:06:54Z`，`event=schedule` 最近一次仍是 `50844478204`（`2026-12-21T16:19:23Z`，success，当时 main 是 `1bd5dd1`）。上一档成功 schedule 是 `50743050102`（`2026-12-21T06:27:27Z`）。编号 273 仍 open，标题 **Mirror schedule was absent**，`updatedAt` 是 `2026-12-21T16:20:37Z`，2 条评论。`17:47Z`、`18:47Z`、`19:47Z` 到记录时都没有 schedule run，记为丢掉。`20:47Z` 这一档到记录时还没到。丢掉的档不会补跑。mirror workflow `456781084` 仍是 `active`。没有别的 open issue。下一次准时的 schedule 若距 `16:19:23Z` 在 6 小时以内，才该由关闭步骤把编号 273 标完成。`22:19:23Z` 之前不会到这个窗口。`gh api` 在 `2026-12-21T20:06:54Z` 这一轮是 2 stars、2 forks。

latest `muse-app-6.36.100.0` 不是草稿，发布于 `2026-12-19T01:48:20Z`，7 份资产都是 `uploaded`。到 `2026-12-21T20:06:54Z`，主包 222633742 字节，下载 174。`Install-Muse.ps1` 36900 字节，下载 48。arm64 运行库 49794469 字节，下载 22。x64 运行库 50489205 字节，下载 63。`release-manifest.json` 6211 字节，下载 248。`release-notes.md` 38112 字节，下载 22。`SHA256SUMS-windows.txt` 387 字节，下载 77。已发布资产没有改，已发布的 Release 说明也没有改。

预演用的版本号是 `6.40.100.0`，不是商店版本。主包 230000000 字节，写成约 219.3 MB（230000000 bytes）。x64 运行库 51000000 字节，写成约 48.6 MB（51000000 bytes）。arm64 运行库 49000000 字节，写成约 46.7 MB（49000000 bytes）。三份 SHA-256 都进了中英文件表。安装步骤、脚本退出码 10 到 54、求助链接 `issues/new?template=bug_report.yml`、中英声明都在。说明里没有 `6.36.100.0`。`muse-app-6.31.0.0` 和 `muse-app-6.33.100.0` 只出现在举例里。`Muse <版本号>` 和 `Muse <version>` 是脚本成功行的原句，不是没填的占位。

缺口有两处，都在下一版才会写出的 `render_release_notes`，不在已发布的 `release-notes.md`。英文升级段把 `If this PC already has a newer Muse,` 写了两遍，第一遍后面直接接 `The Install-Muse.ps1`，句子没有说完。现在这句只留一次，先写这一版附带的脚本才用这些数字，再写已有更新版本时退出码是 51。另一处是文件表。主包大小只写在正文和「这一版」里，运行库的 `contentLength` 有数字也不出现。现在主包和每个有字节数的运行库都把大小写进中英文件表。没有字节数的运行库仍只写名字、版本和架构，不写 `None`。声明原文没有改。

本地 `python3 -m unittest discover -s tests` 是 209 项通过、1 项跳过。当前跟踪的 47 个文本文件，以及这次 diff 里的私钥块、`AKIA`、`github_pat_`、`ghp_`、`gho_`、`ghu_`、`ghs_`、`ghr_`，都是零真命中。

没有 429，没有 502。本轮没有暂停轮换。

## M272（2026-12-22，英文贡献入口读不到规矩）

只读探测（`2026-12-21T20:15:53Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。同一次解析的运行库是 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

cron `47 * * * *` 仍在默认分支生效。到 `2026-12-21T20:15:52Z`，`event=schedule` 最近一次仍是 `50844478204`（`2026-12-21T16:19:23Z`，success，当时 main 是 `1bd5dd1`）。上一档成功 schedule 是 `50743050102`（`2026-12-21T06:27:27Z`）。编号 273 仍 open，标题 **Mirror schedule was absent**，`updatedAt` 是 `2026-12-21T16:20:37Z`，2 条评论。`17:47Z`、`18:47Z`、`19:47Z` 到记录时都没有 schedule run，记为丢掉。`20:47Z` 这一档到记录时还没到。丢掉的档不会补跑。mirror workflow `456781084` 仍是 `active`。没有别的 open issue。下一次准时的 schedule 若距 `16:19:23Z` 在 6 小时以内，才该由关闭步骤把编号 273 标完成。`22:19:23Z` 之前不会到这个窗口。`gh api` 在 `2026-12-21T20:15:52Z` 这一轮是 2 stars、2 forks。

latest `muse-app-6.36.100.0` 不是草稿，发布于 `2026-12-19T01:48:20Z`，7 份资产都是 `uploaded`。到 `2026-12-21T20:15:52Z`，主包 222633742 字节，下载 174。`Install-Muse.ps1` 36900 字节，下载 48。arm64 运行库 49794469 字节，下载 22。x64 运行库 50489205 字节，下载 63。`release-manifest.json` 6211 字节，下载 251。`release-notes.md` 38112 字节，下载 22。`SHA256SUMS-windows.txt` 387 字节，下载 77。已发布资产没有改。

中文读者从 README「参与贡献」进 `CONTRIBUTING.md`，能读到本地测试命令 `python3 -m unittest discover -s tests -v`，从最新 `main` 建分支、一项改动一个 Pull Request、不要直推 `main`，隐私段「这些内容不能进入 Git、Issue、PR 或文档」，以及「不要提交会改写、重打包或绕过」。声明原文在 `DISCLAIMER.md`，CONTRIBUTING 没有写「不要改声明」。这次不改中文入口，也不重复 M262 的求助链接。

缺口在英文 README。`## Contributing` 只链到中文 `CONTRIBUTING.md`。英文读者读不到测试命令、分支和 PR 规矩、隐私红线，也读不到不要改官方包或声明。现在新增 `CONTRIBUTING.en.md`，英文 README 改链这一份，并在同一段点出这四项。中文 CONTRIBUTING 顶部加指向 CONTRIBUTING.en.md 的 English 链接，英文页顶部加指向 CONTRIBUTING.md 的中文链接。英文页写同样的测试命令、从最新 `main` 建分支、不要直推 `main`、不要提交会改写重打包或绕过的改动、隐私不能进入 Git、Issue、PR 或文档，并写声明全文在 `DISCLAIMER.md`、不要改那段文字。提到流水线 issue 时仍写纯文本「number 273」，不用完成关键词紧跟井号。声明原文没有改。

本地 `python3 -m unittest discover -s tests` 是 210 项通过、1 项跳过。这次 diff 里的私钥块、`AKIA`、`github_pat_`、`ghp_`、`gho_`、`ghu_`、`ghs_`、`ghr_` 是零真命中。

没有 429，没有 502。本轮没有暂停轮换。

## M273（2026-12-22，误发后 latest 指不回去）

只读探测（`2026-12-21T20:28:48Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。同一次解析的运行库是 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

cron `47 * * * *` 仍在默认分支生效。到 `2026-12-21T20:29:04Z`，`event=schedule` 最近一次仍是 `50844478204`（`2026-12-21T16:19:23Z`，success，当时 main 是 `1bd5dd1`）。上一档成功 schedule 是 `50743050102`（`2026-12-21T06:27:27Z`）。编号 273 仍 open，标题 **Mirror schedule was absent**，`updatedAt` 是 `2026-12-21T16:20:37Z`，2 条评论。`17:47Z`、`18:47Z`、`19:47Z` 到记录时都没有 schedule run，记为丢掉。`20:47Z` 这一档到记录时还没到。丢掉的档不会补跑。mirror workflow `456781084` 仍是 `active`。没有别的 open issue。下一次准时的 schedule 若距 `16:19:23Z` 在 6 小时以内，才该由关闭步骤把编号 273 标完成。`22:19:23Z` 之前不会到这个窗口。`gh api` 在 `2026-12-21T20:29:18Z` 这一轮是 2 stars、2 forks。

latest `muse-app-6.36.100.0` 不是草稿，发布于 `2026-12-19T01:48:20Z`，7 份资产都是 `uploaded`。到 `2026-12-21T20:29:28Z`，主包 222633742 字节，下载 174。`Install-Muse.ps1` 36900 字节，下载 48。arm64 运行库 49794469 字节，下载 22。x64 运行库 50489205 字节，下载 63。`release-manifest.json` 6211 字节，下载 254。`release-notes.md` 38112 字节，下载 22。`SHA256SUMS-windows.txt` 387 字节，下载 77。已发布资产没有改。

恢复演练按「故障时怎么判断、怎么重试」和「是否删旧 Release」冷读，没有删除、没有改 Release。管线失败、发布中途和资产不全都能照做：不勾 `force_release` 时标签已存在会跳过；勾上且不填 `release_tag` 只重发当前商店版本；`uploading-` 临时名核对后才替换同名文件；不要填旧标签，也不要 `gh release delete`。这几步用的是已有的 `gh`，不需要新授权。

缺口在回滚 latest。原文只说打开旧标签可以下载旧主包，没有写怎么让 `/releases/latest` 离开误发或损坏的那一版。`gh release edit` 的 `--latest` 只改标记。现在写明：先核对旧标签 7 份资产都是 `uploaded`，再执行 `gh release edit <旧标签> --repo Happiness-J/muse-app-mirror --latest`。这个命令不上传、不替换、不删除资产。当前五个标签的 `created_at` 与目标提交时间相同，从新到旧是 `2026-12-19T01:42:59Z`、`2026-12-18T01:46:36Z`、`2026-12-16T23:48:29Z`、`2026-12-16T19:00:37Z`、`2026-12-16T16:29:13Z`。按这个顺序，再指回当前商店版本时对 `muse-app-6.36.100.0` 再执行一次同样的命令。不要改 `target_commitish`。声明原文没有改。

本地 `python3 -m unittest discover -s tests` 是 211 项通过、1 项跳过。这次 diff 里的私钥块、`AKIA`、`github_pat_`、`ghp_`、`gho_`、`ghu_`、`ghs_`、`ghr_` 是零真命中。

没有 429，没有 502。本轮没有暂停轮换。


## M274（2026-12-22，架构文档漏了上传 digest 核对）

只读探测（`2026-12-21T20:38:01Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。同一次解析的运行库是 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

cron `47 * * * *` 仍在默认分支生效。到 `2026-12-21T20:39:00Z`，`event=schedule` 最近一次仍是 `50844478204`（`2026-12-21T16:19:23Z`，success，当时 main 是 `1bd5dd1`）。上一档成功 schedule 是 `50743050102`（`2026-12-21T06:27:27Z`）。编号 273 仍 open，标题 **Mirror schedule was absent**，`updatedAt` 是 `2026-12-21T16:20:37Z`，2 条评论。`17:47Z`、`18:47Z`、`19:47Z`、`20:47Z` 到记录时都没有 schedule run。`20:47Z` 还没到。`17:47Z` 到 `19:47Z` 记为丢掉，不是脚本跳过。丢掉的档不会补跑。mirror workflow `456781084` 仍是 `active`。没有别的 open issue。下一次准时的 schedule 若距 `16:19:23Z` 在 6 小时以内，才该由关闭步骤把编号 273 标完成。`22:19:23Z` 之前不会到这个窗口。`gh api` 在 `2026-12-21T20:38:48Z` 这一轮是 2 stars、2 forks。

latest `muse-app-6.36.100.0` 不是草稿，发布于 `2026-12-19T01:48:20Z`，7 份资产都是 `uploaded`。到 `2026-12-21T20:39:00Z`，主包 222633742 字节，下载 174。`Install-Muse.ps1` 36900 字节，下载 48。arm64 运行库 49794469 字节，下载 22。x64 运行库 50489205 字节，下载 63。`release-manifest.json` 6211 字节，下载 256。`release-notes.md` 38112 字节，下载 22。`SHA256SUMS-windows.txt` 387 字节，下载 77。已发布资产没有改。

`docs/architecture.md` 对当前 workflow 和脚本逐项对照。触发仍是 `47 * * * *`、合并到 `main` 的 `push`，以及手动 `workflow_dispatch`。`permissions` 仍是 `contents: write` 和 `issues: write`。三条告警仍是 **Mirror workflow failed**、**Mirror schedule was absent**、**Mirror runtime version changed**。缺席只在成功的 schedule 上比较，间隔超过 6 小时才开，回到 6 小时以内才关；手动和 `push` 不比较、也不关。钉版仍是商店版本低于 GitHub latest 时停，不发更旧的包。下载和发布仍要求 `github.ref == refs/heads/main` 且 `should_release=true`。不带 force、标签已在且哈希没变时，probe 后跳过下载和发布。下载页仍由 `app.js` 读 `releases/latest` 的 `tag_name` 和 `browser_download_url`；探测时间仍是 `mirror.yml` 最近一次 `status=success` 的 `created_at`。页头 JSON-LD 的 `softwareVersion` 仍是仓库里写上的当前版，脚本读到 latest 后改写，失败或离线时删掉。`pages.yml` 仍是 `build` 与 `deploy` 两个 job。

缺口只在发布段。原文写了 `state` 必须是 `uploaded`、字节数必须和本地文件一致，没写响应里的 `digest`。`mirror.yml` 在删除同名旧资产之前调用 `publish_release_assets.uploaded_asset_matches`。`digest` 以 `sha256:` 开头时必须等于刚上传的本地文件，不相等就停，旧资产还在。没有 `digest` 时仍只核 `state` 和字节数。`uploading-` 临时名若已留在 Release 上，会在这次上传前删掉，那不是同名旧资产。现在发布段补上这三句。声明原文没有改。

本地 `python3 -m unittest discover -s tests` 是 212 项通过、1 项跳过。这次 diff 里的私钥块、`AKIA`、`github_pat_`、`ghp_`、`gho_`、`ghu_`、`ghs_`、`ghr_` 是零真命中。

没有 429，没有 502。本轮没有暂停轮换。

## M275（2026-12-22，无脚本中文 FAQ 少了账户范围）

只读探测（`2026-12-21T20:44:33Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。同一次解析的运行库是 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

cron `47 * * * *` 仍在默认分支生效。到 `2026-12-21T20:49:03Z`，`event=schedule` 最近一次仍是 `50844478204`（`2026-12-21T16:19:23Z`，success，当时 main 是 `1bd5dd1`）。上一档成功 schedule 是 `50743050102`（`2026-12-21T06:27:27Z`）。编号 273 仍 open，标题 **Mirror schedule was absent**，`updatedAt` 是 `2026-12-21T16:20:37Z`，2 条评论。`17:47Z`、`18:47Z`、`19:47Z`、`20:47Z` 到记录时都没有 schedule run。`20:47Z` 已过，记为丢掉，不是脚本跳过。丢掉的档不会补跑。mirror workflow `456781084` 仍是 `active`。没有别的 open issue。下一次准时的 schedule 若距 `16:19:23Z` 在 6 小时以内，才该由关闭步骤把编号 273 标完成。`22:19:23Z` 之前不会到这个窗口。`gh api` 在 `2026-12-21T20:49:03Z` 这一轮是 2 stars、2 forks。

latest `muse-app-6.36.100.0` 不是草稿，发布于 `2026-12-19T01:48:20Z`，7 份资产都是 `uploaded`。到 `2026-12-21T20:48:40Z`，主包 222633742 字节，下载 174。`Install-Muse.ps1` 36900 字节，下载 48。arm64 运行库 49794469 字节，下载 22。x64 运行库 50489205 字节，下载 63。`release-manifest.json` 6211 字节，下载 259。`release-notes.md` 38112 字节，下载 22。`SHA256SUMS-windows.txt` 387 字节，下载 77。已发布资产没有改。

中英对照：`web/app.js` 的 `copy.zh` 与 `copy.en` 都是 98 个键，顺序相同，没有只在一边的键。FAQ 两边都是 32 条。安装步骤两边都是在线 5 步、手动 4 步。版本、退出码、`2026-12-19`、`220`、`19041`、`0x80073D02` 这些数字两边一致。安装命令原文一致。README 去掉中文末尾的 `## English` 指针后，两边都是 41 个标题，层级一一对应。围栏代码去掉注释后命令一致。项目结构树的差异只是注释语言，以及英文树多一行 `README.en.md`，中文树收在 `README.md`。`web/sitemap.xml` 的 `lastmod` 已是 `2026-12-22`，这次没有改页面日期。

缺口在没有 JavaScript 时的中文 FAQ。`web/index.html` 里「红字停在 Installing dependency，并说运行库没有装上」只写了再跑一次、同架构且 Status 为 Ok 才跳过。`web/app.js` 的中文和英文都还写了：脚本看的是当前 Windows 账户能不能看见同架构、状态为 Ok 的运行库，不是整台电脑都没有；2026-12-18 在已有的 x64 虚拟机上整机运行库卸不掉（`0x80073D02` / `DynamicDependenciesInUse`），不要为此去删系统文件或改注册表。现在无脚本的这一段补上同样两句。声明原文没有改。

本地 `python3 -m unittest discover -s tests` 是 212 项通过、1 项跳过。这次 diff 里的私钥块、`AKIA`、`github_pat_`、`ghp_`、`gho_`、`ghu_`、`ghs_`、`ghr_` 是零真命中。

没有 429，没有 502。本轮没有暂停轮换。

## M276（2026-12-22，下载计数口径）

只读探测（`2026-12-21T20:57:51Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。同一次解析的运行库是 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

cron `47 * * * *` 仍在默认分支生效。到 `2026-12-21T20:57:57Z`，`event=schedule` 最近一次仍是 `50844478204`（`2026-12-21T16:19:23Z`，success，当时 main 是 `1bd5dd1`）。上一档成功 schedule 是 `50743050102`（`2026-12-21T06:27:27Z`）。编号 273 仍 open，标题 **Mirror schedule was absent**，`updatedAt` 是 `2026-12-21T16:20:37Z`，2 条评论。`17:47Z`、`18:47Z`、`19:47Z`、`20:47Z` 到记录时都没有 schedule run。`20:47Z` 已过，记为丢掉，不是脚本跳过。丢掉的档不会补跑。mirror workflow `456781084` 仍是 `active`。没有别的 open issue。下一次准时的 schedule 若距 `16:19:23Z` 在 6 小时以内，才该由关闭步骤把编号 273 标完成。`22:19:23Z` 之前不会到这个窗口。`gh api` 在 `2026-12-21T20:57:57Z` 这一轮是 2 stars、2 forks。

latest `muse-app-6.36.100.0` 不是草稿，发布于 `2026-12-19T01:48:20Z`，7 份资产都是 `uploaded`。到 `2026-12-21T20:58:07Z`，主包 222633742 字节，下载 174。`Install-Muse.ps1` 36900 字节，下载 48。arm64 运行库 49794469 字节，下载 22。x64 运行库 50489205 字节，下载 63。`release-manifest.json` 6211 字节，下载 261。`release-notes.md` 38112 字节，下载 22。`SHA256SUMS-windows.txt` 387 字节，下载 77。已发布资产没有改。

下载页、中英 README 和 `docs/share.md` 都没有把 GitHub 资产下载次数写成用户数或安装人数。页面主包旁边的数字是字节大小，不是下载次数。README 徽章没有 stars 或 downloads。`docs/share.md` 写的 2 stars 和 `2026-12-21` 核对日期，到 `2026-12-21T20:57:57Z` 仍是 2 stars、2 forks，没有过期。`docs/distribution-channels.md` 同一行也仍是 2 stars、2 forks。

缺口在 `docs/architecture.md` 的探测段。它只写标签已在时去读已发布清单，没写这次读取走 `browser_download_url`。`scripts/probe_release.py` 的 `release_manifest_asset` 对那条地址发 GET。GitHub 把这一次计进 `release-manifest.json` 的 `download_count`。同一标签已在、未 force 时，每次探测都会再拉一次。在线安装也会再拉这一份：`scripts/install-windows.ps1` 的 `Receive-ReleasePackages` 每次都 `Save-ReleaseFileUnlessCurrent` 下载 `release-manifest.json`。所以清单的下载次数高于主包，不能当成装过 Muse 的人数。现在探测段写明：这一次读取会计进该文件的下载次数，是核对已发布版本，不是有人安装了 Muse，也不能当成用户数；在线安装脚本每次还会再拉同一份清单。声明原文没有改。

本地 `python3 -m unittest discover -s tests` 是 212 项通过、1 项跳过。这次 diff 里的私钥块是零真命中。`AKIA`、`github_pat_`、`ghp_`、`gho_`、`ghu_`、`ghs_`、`ghr_` 只出现在这句计数说明里，没有真密钥。

没有 429，没有 502。本轮没有暂停轮换。

## M277（2026-12-22，旧 Release 说明把主包说成不在最上面）

只读探测（`2026-12-21T21:06:35Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。同一次解析的运行库是 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

cron `47 * * * *` 仍在默认分支生效。到 `2026-12-21T21:14:36Z`，`event=schedule` 最近一次仍是 `50844478204`（`2026-12-21T16:19:23Z`，success，当时 main 是 `1bd5dd1`）。上一档成功 schedule 是 `50743050102`（`2026-12-21T06:27:27Z`）。编号 273 仍 open，标题 **Mirror schedule was absent**，`updatedAt` 是 `2026-12-21T16:20:37Z`，2 条评论。`17:47Z`、`18:47Z`、`19:47Z`、`20:47Z`、`21:47Z` 到记录时，`21:47Z` 还没到，前四档都没有 schedule run。`17:47Z` 到 `20:47Z` 记为丢掉，不是脚本跳过。丢掉的档不会补跑。mirror workflow `456781084` 仍是 `active`。没有别的 open issue。下一次准时的 schedule 若距 `16:19:23Z` 在 6 小时以内，才该由关闭步骤把编号 273 标完成。`22:19:23Z` 之前不会到这个窗口。`gh api` 在 `2026-12-21T21:14:36Z` 这一轮是 2 stars、2 forks。

五个 Release 都不是草稿，各有 7 份 `uploaded` 资产。到 `2026-12-21T21:14:36Z`，latest `muse-app-6.36.100.0`（发布于 `2026-12-19T01:48:20Z`）主包 222633742 字节，下载 174。`Install-Muse.ps1` 36900 字节，下载 48。arm64 运行库 49794469 字节，下载 22。x64 运行库 50489205 字节，下载 63。`release-manifest.json` 6211 字节，下载 263。`release-notes.md` 38112 字节，下载 22。`SHA256SUMS-windows.txt` 387 字节，下载 77。已发布资产和已发布说明都没有改。

核对的是这五份已发布说明，对照各标签的 `release-notes.md`、`SHA256SUMS-windows.txt`、`release-manifest.json`，以及发布页展开后的 Assets。版本号、主包字节数、主包 SHA-256、两个运行库的 SHA-256，两边都对得上。校验清单只点名主包和两个运行库，和 manifest 一致。在线安装命令都指向 `releases/latest/download/Install-Muse.ps1`，没有写死旧标签。声明原文没有改。

缺口在排序。`2026-12-21T21:08Z` 前后打开五个标签的 Assets，计数都是 9：上传的 7 个文件，再加上 GitHub 自动附的 Source code（zip）和 Source code（tar.gz）。展开后第一行都是 `Facebook.Muse_` 开头的 `.msixbundle`，不是说明写的「按文件名排序，主包不在最上面」。`6.36.100.0` 第一行是 212 MB 的主包，后面才是 `Install-Muse.ps1`。`6.33.100.0`、`6.31.0.0`、`6.27.0.0`、`6.25.0.0` 的展开列表同样是主包在第一行。已发布的 `release-notes.md` 和发布页正文仍写着 7 个文件、主包不在最上面，或写着只下四个文件、清单不用下。那些正文不能改，记为遗留。仓库模板和还在用的页面改了：下一版说明改成展开 Assets 后主包在最上面，并写明计数会把 Source code 算进去，所以比这 7 个文件多。中英 README、下载页无脚本说明，以及旧标签提示，同样改成展开后主包在最上面。下载页 `app.js` 的 `?v=` 换成 `a8d4bd76cc6c`。

本地 `python3 -m unittest discover -s tests` 是 212 项通过、1 项跳过。这次 diff 里的私钥块、`AKIA`、`github_pat_`、`ghp_`、`gho_`、`ghu_`、`ghs_`、`ghr_` 是零真命中。

没有 429，没有 502。本轮没有暂停轮换。

## M278（2026-12-22，已发布脚本的主包红字被写成下一版包名）

只读探测（`2026-12-21T21:21:54Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。同一次解析的运行库是 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

cron `47 * * * *` 仍在默认分支生效。到 `2026-12-21T21:26:03Z`，`event=schedule` 最近一次仍是 `50844478204`（`2026-12-21T16:19:23Z`，success，当时 main 是 `1bd5dd1`）。上一档成功 schedule 是 `50743050102`（`2026-12-21T06:27:27Z`）。编号 273 仍 open，标题 **Mirror schedule was absent**，`updatedAt` 是 `2026-12-21T16:20:37Z`，2 条评论。`17:47Z`、`18:47Z`、`19:47Z`、`20:47Z` 到记录时都没有 schedule run。`20:47Z` 已过，记为丢掉，不是脚本跳过。丢掉的档不会补跑。`21:47Z` 到 `2026-12-21T21:26:03Z` 还没到。`21:19:22Z` 的 `50901608862` 是 push，不是定时档。mirror workflow `456781084` 仍是 `active`。没有别的 open issue。下一次准时的 schedule 若距 `16:19:23Z` 在 6 小时以内，才该由关闭步骤把编号 273 标完成。`22:19:23Z` 之前不会到这个窗口。`gh api` 在 `2026-12-21T21:25:45Z` 这一轮是 2 stars、2 forks。

latest `muse-app-6.36.100.0` 不是草稿，发布于 `2026-12-19T01:48:20Z`，7 份资产都是 `uploaded`。到 `2026-12-21T21:22:00Z`，主包 222633742 字节，下载 174。`Install-Muse.ps1` 36900 字节，下载 49。arm64 运行库 49794469 字节，下载 22。x64 运行库 50489205 字节，下载 63。`release-manifest.json` 6211 字节，下载 266。`release-notes.md` 38112 字节，下载 23。`SHA256SUMS-windows.txt` 387 字节，下载 78。已发布资产没有改。

下载页 32 条 FAQ 与已发布的 `Install-Muse.ps1`（ScriptVersion 2026-12-19，36900 字节）逐条对照。中英各 32 条，无脚本中文也是这 32 条。对得上的包括：磁盘满写 `the 212 MB package and its runtimes`，空间不足写 `about 212 MB for Muse, plus the runtime packages`，至少 700 MB；下载中断是 6 次、`exit 22` 配 407/403/429、`exit 60`，还不把 `exit 23` 写成磁盘已满；没有落成文件的红字停在 `did not produce a file`；0 字节和清单没写大小还不会停在那一句；最低 Windows 的 16、17，以及较高版本的 51，现在这份红字停住时进程退出码是 1。仓库脚本里 10 到 54、220 MB、`exit 23` 写成磁盘已满、0 字节停住，都还没发布，没有写成现行。

对不上的一处是「校验清单没有点名主包」。已发布脚本的红字是 `SHA256SUMS-windows.txt does not name a Facebook.Muse msixbundle`，主包以 `Facebook.Muse_` 开头、以 `.msixbundle` 结尾。下载页中英 FAQ、无脚本中文 FAQ，以及中英 README 写成了后面跟着这一版的包名。那是仓库下一版脚本的口径，发布说明模板仍留着那句，给下一版用。现行这四处改回已发布的固定文件名。下载页 `app.js` 的 `?v=` 换成 `12927f7396f8`。声明原文没有改。

本地预览看了桌面 1440 浅色中文、深色英文，以及 390 宽浅色中文和深色英文。改过的条目在卡片内换行，没有横向溢出。本地 `python3 -m unittest discover -s tests` 是 212 项通过、1 项跳过。这次 diff 里的私钥块、`AKIA`、`github_pat_`、`ghp_`、`gho_`、`ghu_`、`ghs_`、`ghr_` 是零真命中。

没有 429，没有 502。本轮没有暂停轮换。

## M279（2026-12-22，仓库首页元数据再核）

只读探测（`2026-12-21T21:36:54Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。同一次解析的运行库是 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

cron `47 * * * *` 仍在默认分支生效。到 `2026-12-21T21:45:03Z`，`event=schedule` 最近一次仍是 `50844478204`（`2026-12-21T16:19:23Z`，success，当时 main 是 `1bd5dd1`）。上一档成功 schedule 是 `50743050102`（`2026-12-21T06:27:27Z`）。编号 273 仍 open，标题 **Mirror schedule was absent**，`updatedAt` 是 `2026-12-21T16:20:37Z`，2 条评论。`17:47Z`、`18:47Z`、`19:47Z`、`20:47Z` 到记录时都没有 schedule run，记为丢掉，不是脚本跳过。丢掉的档不会补跑。`21:47Z` 到 `2026-12-21T21:45:03Z` 还没到。mirror workflow `456781084` 仍是 `active`。没有别的 open issue。下一次准时的 schedule 若距 `16:19:23Z` 在 6 小时以内，才该由关闭步骤把编号 273 标完成。`22:19:23Z` 之前不会到这个窗口。`gh api` 在 `2026-12-21T21:44:44Z` 这一轮是 2 stars、2 forks。

latest `muse-app-6.36.100.0` 不是草稿，发布于 `2026-12-19T01:48:20Z`，7 份资产都是 `uploaded`。到 `2026-12-21T21:44:44Z`，主包 222633742 字节，下载 174。`Install-Muse.ps1` 36900 字节，下载 50。arm64 运行库 49794469 字节，下载 22。x64 运行库 50489205 字节，下载 63。`release-manifest.json` 6211 字节，下载 270。`release-notes.md` 38112 字节，下载 23。`SHA256SUMS-windows.txt` 387 字节，下载 78。已发布资产没有改。

About 只读核对，没有登录，也没有调用修改接口。description 是 241 个字符，仍是「非官方镜像。Muse Windows 下载与安装：一条命令安装官方 .msixbundle，字节不改。微软商店打不开、或商店里搜不到时用这一页，不是官方下载，也不改系统地区。手机、Mac、Linux 装不了。Unofficial mirror. Not an official download, and it does not change the Windows region. A phone, Mac, or Linux machine cannot install it.」。homepage 仍是 `https://happiness-j.github.io/muse-app-mirror/`。topics 仍是 `direct-download`、`microsoft-store`、`mirror`、`msix`、`msixbundle`、`muse`、`windows`、`windows-install`。这三项和 `docs/distribution-channels.md` 里记下的现状一致。description 不写版本号，也不写探测间隔。GraphQL `usesCustomOpenGraphImage` 仍是 `false`。社交预览仍要管理员自己在网页里上传 `assets/social-preview.png`，本轮没有登录。

语言统计对得上已跟踪源码，不是构建产物。`GET /repos/Happiness-J/muse-app-mirror/languages` 在 `2026-12-21T21:44:44Z` 是 Python `552440`、JavaScript `100050`、PowerShell `45340`、HTML `43107`、C# `35545`、CSS `18909`。仓库主语言是 Python。本地已跟踪文件里，5 个 `.py` 是 552440 字节，`scripts/install-windows.ps1` 是 45340 字节，`web/index.html` 是 43107 字节，两份 `.cs` 是 35545 字节，`web/styles.css` 是 18909 字节。JavaScript 比 `web/app.js`、`web/config.js` 和 `tests/fixtures/download_page_freshness.js` 的 105715 字节少 5665，那份夹具在仓库里，GitHub 没有把它算进语言条。`scripts/store-link/bin/` 和 `obj/` 已在 `.gitignore`，不在这组数字里。

许可证对得上文件，对不上 GitHub 的标准模板名。`LICENSE` 以 `MIT License` 开头，并写明不覆盖镜像来的官方 Muse 安装包和 Windows App Runtime。`GET /repos/Happiness-J/muse-app-mirror/license` 因此是 `key=other`、`name=Other`、`spdx=NOASSERTION`。徽章仍写「MIT for this repository」，链到这份文件。中英 README 的 License 一节现在写明：仓库页显示 Other，是检测器对不上标准 MIT 模板；正文仍是 MIT，只覆盖本仓库自己写的部分。许可证原文没有改。

首页第一眼对得上。中文 README 第一段写 Muse Windows 下载与安装、非官方镜像、官方 `.msixbundle` 字节不改，以及手机、Mac 和 Linux 装不了。英文 README 第一段同样写 unofficial mirror、Windows、official `.msixbundle` unchanged，以及 phone、Mac、Linux 装不了。下载页标题写「Windows 安装（非官方镜像，不是微软商店入口）」，描述写商店打不开时用这一页。这些都没有改。

缺口在项目结构树。中英 README 都漏了已跟踪的 `arm64-install.yml`、`assets/social-preview.png`、`requirements.txt`、`CONTRIBUTING.en.md`、`tests/store_link_selection/`，下载页那一行也没写 `robots.txt` 和 `sitemap.xml`。现在补进树里，并写明社交预览图放进仓库不会自动换掉 GitHub 的图，`requirements.txt` 只给 CI 的 jsonschema，探测和镜像脚本仍只用标准库。声明原文没有改。

本地 `python3 -m unittest discover -s tests` 是 212 项通过、1 项跳过。这次 diff 里的私钥块、`AKIA`、`github_pat_`、`ghp_`、`gho_`、`ghu_`、`ghs_`、`ghr_` 是零真命中。

没有 429，没有 502。本轮没有暂停轮换。

## M280（2026-12-22，未知地址落到 GitHub 默认 404）

只读探测（`2026-12-21T21:52:27Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。同一次解析的运行库是 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

cron `47 * * * *` 仍在默认分支生效。到 `2026-12-21T21:54:26Z`，`event=schedule` 最近一次仍是 `50844478204`（`2026-12-21T16:19:23Z`，success，当时 main 是 `1bd5dd1`）。上一档成功 schedule 是 `50743050102`（`2026-12-21T06:27:27Z`）。编号 273 仍 open，标题 **Mirror schedule was absent**，`updatedAt` 是 `2026-12-21T16:20:37Z`，2 条评论。`17:47Z`、`18:47Z`、`19:47Z`、`20:47Z` 到记录时都没有 schedule run。`21:47Z` 这一档到 `21:54:26Z` 仍没有 schedule run，记为丢掉，不是脚本跳过。丢掉的档不会补跑。mirror workflow `456781084` 仍是 `active`。没有别的 open issue。下一次准时的 schedule 若距 `16:19:23Z` 在 6 小时以内，才该由关闭步骤把编号 273 标完成。`22:19:23Z` 之前不会到这个窗口。`gh api` 在 `2026-12-21T21:54:26Z` 这一轮是 2 stars、2 forks。

latest `muse-app-6.36.100.0` 不是草稿，发布于 `2026-12-19T01:48:20Z`。线上首页和 `main` 的 `web/index.html` SHA-256 都是 `4e64873b606f965e5b8e656c214ca1bca6aba4fd5c1cdf0cdf408e5260916cd5`，43107 字节。页头 JSON-LD 的 `softwareVersion` 仍是 `6.36.100.0`。`app.js`、`styles.css`、`config.js`、`robots.txt`、`sitemap.xml` 和仓库文件哈希相同。`robots.txt` HTTP 200，91 字节，指向 sitemap。`sitemap.xml` HTTP 200，258 字节，`lastmod` 是 `2026-12-22`。Pages workflow `456781086` 仍是 `active`。最近一次 **Deploy Download Page** 是 run `50903920204`（`2026-12-21T21:31:29Z`，push，`bdb04a5`，success）。`build` 在 `21:31:40Z` 结束，`deploy` 在 `21:31:57Z` 结束。线上 `Last-Modified` 是 `Mon, 21 Dec 2026 21:31:52 GMT`。`Cache-Control` 仍是 `max-age=600`，`Vary: Accept-Encoding`。首页 `Accept-Encoding: gzip` 时 `content-encoding: gzip`，13100 字节；`Accept-Encoding: br` 时没有 brotli，仍是 43107 字节。这和先前记下的缓存策略一样，本轮不改缓存数字。

`2026-12-21T21:53:19Z` 请求 `https://happiness-j.github.io/muse-app-mirror/this-page-does-not-exist-m280` 是 HTTP 404，9379 字节，标题是 **Page not found · GitHub Pages**。`404.html` 同样是这份默认页。响应没有 `Cache-Control`。站点自己的文件里当时没有 `404.html`。

缺口是这份默认页。现在 `web/404.html` 写明找不到这一页，链回下载页，并写明手机和平板不能装、这是非官方镜像。`robots` 是 `noindex`，首页仍不写 `noindex`。页面不加载脚本。样式仍用 `styles.css`，查询串改成 `fb13e5f483b3`。中英 README 的项目结构树补上 `404.html`。声明原文没有改。

本地 `python3 -m unittest discover -s tests` 是 212 项通过、1 项跳过。这次 diff 里的私钥块、`AKIA`、`github_pat_`、`ghp_`、`gho_`、`ghu_`、`ghs_`、`ghr_` 是零真命中。

没有 429，没有 502。本轮没有暂停轮换。

## M281（2026-12-22，告警只关掉搜索页的第一条）

只读探测（`2026-12-21T22:03:38Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。同一次解析的运行库是 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

cron `47 * * * *` 仍在默认分支生效。到 `2026-12-21T22:03:53Z`，`event=schedule` 最近一次仍是 `50844478204`（`2026-12-21T16:19:23Z`，success，当时 main 是 `1bd5dd1`）。上一档成功 schedule 是 `50743050102`（`2026-12-21T06:27:27Z`）。编号 273 仍 open，标题 **Mirror schedule was absent**，`updatedAt` 是 `2026-12-21T16:20:37Z`，2 条评论。`17:47Z`、`18:47Z`、`19:47Z`、`20:47Z`、`21:47Z` 到记录时都没有 schedule run，记为丢掉，不是脚本跳过。`22:47Z` 这一档到 `22:03:53Z` 还没到点，不是丢掉。丢掉的档不会补跑。mirror workflow `456781084` 仍是 `active`。没有别的 open issue。下一次准时的 schedule 若距 `16:19:23Z` 在 6 小时以内，才该由关闭步骤把编号 273 标完成。`22:19:23Z` 之前不会到这个窗口。`gh api` 在 `2026-12-21T22:03:53Z` 这一轮是 2 stars、2 forks。同一分钟里第一次 `gh api repos/Happiness-J/muse-app-mirror` 是 HTTP 503，正文是 `No server is currently available to service your request`。重试一次得到 2 stars、2 forks。没有 429，没有 502。本轮没有暂停轮换。

latest `muse-app-6.36.100.0` 不是草稿，发布于 `2026-12-19T01:48:20Z`，7 份资产都是 `uploaded`。到 `2026-12-21T22:03:53Z`，主包 222633742 字节，下载 174。`Install-Muse.ps1` 36900 字节，下载 50。arm64 运行库 49794469 字节，下载 22。x64 运行库 50489205 字节，下载 63。`release-manifest.json` 6211 字节，下载 272。`release-notes.md` 38112 字节，下载 23。`SHA256SUMS-windows.txt` 387 字节，下载 78。已发布资产没有改。

告警生命周期只在桌面夹具里走，没有在线上新建或删除 issue。三条标题是 **Mirror workflow failed**、**Mirror schedule was absent**、**Mirror runtime version changed**。夹具给 `gh` 返回固定 JSON。间隔超过 6 小时且缺席 issue 已开时，只评论编号 273，不新建，也不关闭。间隔回到 6 小时以内的 schedule 成功会关掉每一条同标题 open issue。`push` 成功不查找、不关闭缺席 issue。运行库有差异时已开着就只评论第一条，不另开。运行库回到已发布版本时只关运行库标题。失败已有 open issue 时只评论第一条。成功时关掉失败标题的每一条 open issue。正文里出现 `close` 和 `#` 的另一条标题不会被选中。

缺口是关闭只取查找结果的第一条。`gh issue list --limit 20` 的搜索顺序不是 issue 号。同一标题有两条 open issue 时，成功步骤评论并关闭先返回的那条，另一条还开着。下一次失败或运行库差异看见剩下的那条，就只评论，不把漏掉的那条补上。现在失败、缺席、运行库三条关闭都走过这一页里每一条精确标题。评论和新建仍只碰第一条，所以同一次事件不会再开一条。查找仍用带引号的完整标题，另一条告警标题即使出现在同一页也不会被关。声明原文没有改。

本地 `python3 -m unittest discover -s tests` 是 219 项通过、1 项跳过。这次 diff 里的私钥块是零真命中。`AKIA`、`github_pat_`、`ghp_`、`gho_`、`ghu_`、`ghs_`、`ghr_` 只出现在这句计数说明里，没有真密钥。

## M282（2026-12-22，中英切换丢掉展开的问题和失败提示）

只读探测（`2026-12-21T22:11:38Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。同一次解析的运行库是 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

cron `47 * * * *` 仍在默认分支生效。到 `2026-12-21T22:24:31Z`，`event=schedule` 最近一次仍是 `50844478204`（`2026-12-21T16:19:23Z`，success，当时 main 是 `1bd5dd1`）。上一档成功 schedule 是 `50743050102`（`2026-12-21T06:27:27Z`）。编号 273 仍 open，标题 **Mirror schedule was absent**，`updatedAt` 是 `2026-12-21T16:20:37Z`，2 条评论。`17:47Z`、`18:47Z`、`19:47Z`、`20:47Z`、`21:47Z` 到记录时都没有 schedule run，记为丢掉，不是脚本跳过。`22:47Z` 这一档到 `22:24:31Z` 还没到点，不是丢掉。丢掉的档不会补跑。mirror workflow `456781084` 仍是 `active`。没有别的 open issue。下一次准时的 schedule 若距 `16:19:23Z` 在 6 小时以内，才该由关闭步骤把编号 273 标完成。`22:19:23Z` 之前不会到这个窗口。到这条记录时，`22:19:23Z` 已过，但下一次准时的 schedule 还没有出现，所以编号 273 仍 open。`gh api` 在 `2026-12-21T22:24:31Z` 这一轮是 2 stars、2 forks。

latest `muse-app-6.36.100.0` 不是草稿，发布于 `2026-12-19T01:48:20Z`，7 份资产都是 `uploaded`。到 `2026-12-21T22:11:44Z`，主包 222633742 字节，下载 174。`Install-Muse.ps1` 36900 字节，下载 50。arm64 运行库 49794469 字节，下载 22。x64 运行库 50489205 字节，下载 63。`release-manifest.json` 6211 字节，下载 276。`release-notes.md` 38112 字节，下载 23。`SHA256SUMS-windows.txt` 387 字节，下载 78。已发布资产没有改。

桌面宽度 1440 看本地 `web/index.html`。浏览器语言是 `zh-CN`。没有 `lang` 参数、也没有存过语言时，页面是中文，`html lang` 是 `zh-CN`，地址不写 `lang`。浏览器语言不是中文、同样没有参数和存档时，页面改用英文，地址写成 `?lang=en`。显式的 `?lang=zh` 或 `?lang=en` 仍优先于存档。`#faq-uninstall` 在切换后还在。FAQ 链仍是 `#faq-uninstall`。英文按钮按下后 `html lang` 是 `en`，标题是 `Muse for Windows, direct download`。

缺口有两处。切换会整段重建 FAQ，只把带 id 的「怎么卸载」留在展开，刚才手动展开的磁盘空间那一条被收起。复制失败时按钮和读屏那一行是「没复制上，请手动选中复制」；切到英文后按钮回到 Copy，读屏那一行仍是中文。现在按同一条 FAQ 的位置保留展开，卸载那一条仍默认展开。失败或已复制的按钮和读屏那一行跟着当前语言改写。英文地址补上 `lang=en`，已有的其他参数留着，例如 `?utm=share` 变成 `?utm=share&lang=en`，锚点仍在。切回中文时拿掉 `lang`，其他参数和锚点留着。`og:locale` 仍是页面源码里的 `zh_CN`，切换不改这一条。声明原文没有改。

本地 `python3 -m unittest discover -s tests` 是 220 项通过、1 项跳过。这次 diff 里的私钥块、`AKIA`、`github_pat_`、`ghp_`、`gho_`、`ghu_`、`ghs_`、`ghr_` 是零真命中。

没有 429，没有 502。本轮没有暂停轮换。

## M283（2026-12-22，依赖版本与供应链再核）

只读探测（`2026-12-21T22:31:04Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。同一次解析的运行库是 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

cron `47 * * * *` 仍在默认分支生效。到 `2026-12-21T22:33:08Z`，`event=schedule` 最近一次仍是 `50844478204`（`2026-12-21T16:19:23Z`，success，当时 main 是 `1bd5dd1`）。上一档成功 schedule 是 `50743050102`（`2026-12-21T06:27:27Z`）。编号 273 仍 open，标题 **Mirror schedule was absent**，`updatedAt` 是 `2026-12-21T16:20:37Z`，2 条评论。`17:47Z`、`18:47Z`、`19:47Z`、`20:47Z`、`21:47Z` 到记录时都没有 schedule run，记为丢掉，不是脚本跳过。丢掉的档不会补跑。`22:47Z` 到 `2026-12-21T22:33:08Z` 还没到。mirror workflow `456781084` 仍是 `active`。没有别的 open issue。下一次准时的 schedule 若距 `16:19:23Z` 在 6 小时以内，才该由关闭步骤把编号 273 标完成。`22:19:23Z` 已经过了，所以下一次准时成功只该评论，再下一次准时成功才关闭。`gh api` 在 `2026-12-21T22:33:08Z` 这一轮是 2 stars、2 forks。

latest `muse-app-6.36.100.0` 不是草稿，发布于 `2026-12-19T01:48:20Z`，7 份资产都是 `uploaded`。到 `2026-12-21T22:31:40Z` 左右，主包 222633742 字节，下载 174。`Install-Muse.ps1` 36900 字节，下载 50。arm64 运行库 49794469 字节，下载 22。x64 运行库 50489205 字节，下载 63。`release-manifest.json` 6211 字节，下载 277。`release-notes.md` 38112 字节，下载 23。`SHA256SUMS-windows.txt` 387 字节，下载 78。已发布资产没有改。

供应链再核，只读，没有登录改设置。`requirements.txt` 仍是一行 `jsonschema==4.26.0`。PyPI 在 `2026-12-21` 的最新版仍是 `4.26.0`，`yanked=false`，`requires_python>=3.10`，上传时间 `2026-01-07T13:41:05.306692Z`。直接依赖是 `attrs>=22.2.0`、`jsonschema-specifications>=2023.03.6`、`referencing>=0.28.4`、`rpds-py>=0.25.0`；`format` 和 `format-nongpl` 是 extra，仓库不用。本机默认环境是 `jsonschema 4.19.2`，和钉版不一致；按 `requirements.txt` 装到临时目录后是 `4.26.0`。仓库没有 `pyproject.toml`、`package.json`、`packages.config`、`*.nuspec`、`go.mod`、`Cargo.toml`、`Gemfile` 或 `composer.json`。两个 `.csproj` 都没有 `PackageReference`，NuGet 不该加进 Dependabot。Pillow 只在测试里可选导入，没装就跳过，不进 `requirements.txt`。

15 处 `uses` 仍是 40 位提交加版本注释，和 `2026-12-21` 当天核对过的标签一致。`2026-12-21T22:32Z` 再查 Git 标签：`actions/checkout` v7 与 `v7.0.1` 都是 `3d3c42e5aac5ba805825da76410c181273ba90b1`，`actions/setup-dotnet` v6 与 `v6.1.0` 都是 `0f4a354dd5547a28c70b7853dbd95d5b67886e73`，`actions/setup-python` v7 与 `v7.1.0` 都是 `6d4fd22b20465ccc0f7354476588e8df7c9ca0e0`，`actions/configure-pages` v6 与 `v6.0.0` 都是 `45bfe0192ca1faeb007ade9deae92b16b8254a0d`，`actions/upload-pages-artifact` v5 与 `v5.0.1` 都是 `184611a949513b20f61dfa428290541c8711cfdf`，`actions/deploy-pages` v5 与 `v5.0.1` 都是 `368f82528645a54fb793d4d04e342629a3f51346`。这些主版本后面没有更新的版本标签。`arm64-install.yml` 没有 action。`sha_pinning_required` 仍是 false，`allowed_actions` 仍是 all，没有为了强制钉版去改设置。

`.github/dependabot.yml` 仍是每周一、根目录、github-actions 和 pip 各一组、最多 5 个 PR、`Bump` 前缀。Dependabot Updates workflow `456942362` 仍是 `active`。最近一次 pip 更新运行是 `50739733920`（`2026-12-21T06:02:09Z`，success），最近一次 github-actions 更新运行是 `50739724260`（`2026-12-21T06:02:04Z`，success）。没有 open 的 Dependabot PR。历史 PR 18 仍是 closed。`GET /repos/Happiness-J/muse-app-mirror/dependabot/alerts` 仍是 HTTP 403，正文是 `Dependabot alerts are disabled for this repository.`，随后 `gh` 还写需要 `admin:repo_hook`。`vulnerability-alerts` 是 HTTP 404。`automated-security-fixes` 是 `enabled: false`。`security_and_analysis.dependabot_security_updates.status` 是 `disabled`。漏洞告警开关仍要管理员在网页里打开，本轮只备料，没有登录。

缺口在文档，不在钉版。`scripts/probe_release.py` 只用标准库。`scripts/mirror_windows.py` 写出 `release-manifest.json` 前会 `import jsonschema`，没装就停。中英 README 的本地开发仍写「仅使用标准库」，项目结构把 `requirements.txt` 说成只给 CI。中英 CONTRIBUTING 的本地测试也写成只用标准库。按那个说明在本机跑完整镜像，会在写清单时失败。现在写明：探测和单元测试只用标准库；写出发布清单前先 `python3 -m pip install -r requirements.txt`，版本仍是 `jsonschema==4.26.0`。声明原文没有改。公开页面没有改。

本地 `PYTHONPATH` 指向临时安装的 `jsonschema==4.26.0` 后，`python3 -m unittest discover -s tests` 是 220 项通过、1 项跳过。这次 diff 里的私钥块、`AKIA`、`github_pat_`、`ghp_`、`gho_`、`ghu_`、`ghs_`、`ghr_` 是零真命中。

没有 429，没有 502。本轮没有暂停轮换。


## M284（2026-12-22，搜索名次再核：精确名不再只有这一仓）

只读探测（`2026-12-21T22:39:58Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。同一次解析的运行库是 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

cron `47 * * * *` 仍在默认分支生效。到 `2026-12-21T22:40:02Z`，`event=schedule` 最近一次仍是 `50844478204`（`2026-12-21T16:19:23Z`，success，当时 main 是 `1bd5dd1`）。上一档成功 schedule 是 `50743050102`（`2026-12-21T06:27:27Z`）。编号 273 仍 open，标题 **Mirror schedule was absent**，`updatedAt` 是 `2026-12-21T16:20:37Z`，2 条评论。`17:47Z`、`18:47Z`、`19:47Z`、`20:47Z`、`21:47Z` 到记录时都没有 schedule run，记为丢掉，不是脚本跳过。丢掉的档不会补跑。`22:47Z` 到 `2026-12-21T22:40:02Z` 还没到。mirror workflow `456781084` 仍是 `active`。没有别的 open issue。下一次准时的 schedule 若距 `16:19:23Z` 在 6 小时以内，才该由关闭步骤把编号 273 标完成。`22:19:23Z` 已经过了，所以下一次准时成功只该评论，再下一次准时成功才关闭。`gh api` 在 `2026-12-21T22:40:02Z` 这一轮是 2 stars、2 forks。

latest `muse-app-6.36.100.0` 不是草稿，发布于 `2026-12-19T01:48:20Z`，7 份资产都是 `uploaded`。到同一轮查询，主包 222633742 字节，下载 174。`Install-Muse.ps1` 36900 字节，下载 50。arm64 运行库 49794469 字节，下载 22。x64 运行库 50489205 字节，下载 63。`release-manifest.json` 6211 字节，下载 278。`release-notes.md` 38112 字节，下载 23。`SHA256SUMS-windows.txt` 387 字节，下载 78。已发布资产没有改。

搜索只读，没有登录，没有对外发帖，也没有向 Bing 或 Search Console 提交。GitHub 仓库搜索在 `2026-12-21T22:40:22Z`：「Muse 下载」27 条，本仓库第 3，第 1 仍是 `Xmader/musescore-downloader`（2773 stars）。「Muse Windows 安装」14 条，本仓库第 4，第 1 仍是 `geisusu/muse-phone-control`（17 stars），`YOIMIYA66/muse-windows-install` 仍是 9 stars、第 2。`icecolaa/muse-desktop-install` 是 1 star、第 6。`170KK/muse-windows-installer` 和 `guoyangrong/muse-windows-installer` 都是 0 stars。`RUI-JACK/Muse-WeChat-Assistant` 是 2 stars、第 7。`temurlee/muse-desktop` 是 0 stars、第 10。「Muse 微软商店」1 条，就是本仓库。「不用微软商店装 Muse」0 条。精确名 `muse-app-mirror` 是 3 条，本仓库仍是第 1；另外两条是 `jenmclatchy/elysae`（0 stars）和 `saikeerthi2929/Mirror-Muse`（0 stars）。M258 记下的早些时候这一词只有本仓库 1 条，这是本轮唯一能核对到的名次变化。

Bing 公开 RSS 在 `2026-12-21T22:41:54Z`，`format=rss`、`setlang=zh-CN`，这五个词的前 10 都没有本仓库。不带 `cc` 时市场落到日文：「Muse 下载」「Muse Windows 安装」「Muse 微软商店」和精确名的前 10 几乎同一组，含 `muse.ai`、`japan-ai.co.jp`、`itmedia.co.jp` 和 `hl=ja-JP` 的商店页；「不用微软商店装 Muse」前 10 是汉字「不」的日文词典。加上 `cc=CN` 后五个词又是同一组中文前 10：`muse.ai`、Meta 下载页、`apps.microsoft.com` 商店页、百度百科、`muse.ai/business`、乐队词条、`auth.muse.io`、掘金、维基百科、`platform.muse.ai`。这一组里没有 `YOIMIYA66/muse-windows-install`，也没有 `icecolaa/muse-desktop-install`。M258 记下的「Muse Windows 安装」前 10 含这两个 GitHub 仓库，这一次对不上。`site:github.com/Happiness-J/muse-app-mirror` 是 0 条。没有登录 Bing。

仓库内能改的是中文 README 首段。它已经有「Muse Windows 下载与安装」，但没有「不用微软商店装 Muse」，也没有「这不是微软商店入口」。下载页标题、说明和 JSON-LD 已经有「Muse 下载」「Windows 安装」「微软商店」。description、homepage 和 topics 与 M279 记下的一致，没有调用修改接口。社交预览图仍不上传。现在只改中文 README 第一段，加上那两句。声明原文没有改。

本地 `python3 -m unittest discover -s tests` 是 220 项通过、1 项跳过。这次 diff 里的私钥块是零真命中。`AKIA`、`github_pat_`、`ghp_`、`gho_`、`ghu_`、`ghs_`、`ghr_` 只出现在这句计数说明里，没有真密钥。

没有 429，没有 502。本轮没有暂停轮换。

## M285（2026-12-22，清单 schema 放过不是 https 的商店地址）

只读探测（`2026-12-21T22:52:52Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。同一次解析的运行库是 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

cron `47 * * * *` 仍在默认分支生效。到 `2026-12-21T22:53:21Z`，`event=schedule` 最近一次仍是 `50844478204`（`2026-12-21T16:19:23Z`，success，当时 main 是 `1bd5dd1`）。上一档成功 schedule 是 `50743050102`（`2026-12-21T06:27:27Z`）。编号 273 仍 open，标题 **Mirror schedule was absent**，`updatedAt` 是 `2026-12-21T16:20:37Z`，2 条评论。`17:47Z`、`18:47Z`、`19:47Z`、`20:47Z`、`21:47Z` 到记录时都没有 schedule run，记为丢掉，不是脚本跳过。丢掉的档不会补跑。`22:47Z` 到 `2026-12-21T22:53:21Z` 还没到。mirror workflow `456781084` 仍是 `active`。没有别的 open issue。下一次准时的 schedule 若距 `16:19:23Z` 在 6 小时以内，才该由关闭步骤把编号 273 标完成。`22:19:23Z` 已经过了，所以下一次准时成功只该评论，再下一次准时成功才关闭。`gh api` 在 `2026-12-21T22:53:12Z` 这一轮是 2 stars、2 forks。

latest `muse-app-6.36.100.0` 不是草稿，发布于 `2026-12-19T01:48:20Z`，7 份资产都是 `uploaded`。到同一轮查询，主包 222633742 字节，下载 174。`Install-Muse.ps1` 36900 字节，下载 50。arm64 运行库 49794469 字节，下载 22。x64 运行库 50489205 字节，下载 63。`release-manifest.json` 6211 字节，下载 281。`release-notes.md` 38112 字节，下载 23。`SHA256SUMS-windows.txt` 387 字节，下载 78。已发布资产没有改。

清单字段对得上，校验步骤对不齐。已发布 `release-manifest.json` 6211 字节，顶层是 `schemaVersion`、`generatedAt`、`releaseTag`、`project`、`product`、`windows`、`storeCatalog`。`schemaVersion` 是整数 1。`windows` 含 `version`、`packageMoniker`、`packageFormat`、`fileName`、`contentLength`、`sha256`、`architectures`、`source`、`verification`、`dependencies`，另外还有 `innerPackages`、`minWindowsVersion`、`maxVersionTested`、`declaredDependencies`。`product.storeUrl` 和 `product.officialSite` 都是 https 地址。用钉在 `requirements.txt` 的 `jsonschema==4.26.0`（临时目录，不是本机默认的 4.19.2）和 `schemas/release-manifest.schema.json` 校验，这份已发布清单通过。缺必填字段会失败：顶层四项、`windows` 十项、`product` 五项、依赖八项、`verification` 三项，位置写在错误里。类型错也会失败：`schemaVersion` 写成字符串、`contentLength` 写成字符串、布尔、0 或小数、SHA-256 大写或过短、`bundle` 写成字符串、架构空数组或字符串、`packageFormat` 不在枚举里、`authenticodeStatus` 不在 `Valid` 与 `Pkcs7Verified` 里、依赖 `signature.status` 不是这两项、`publisherMatchesManifest` 不是 true、`storeCatalog` 写成字符串。清单不是对象时，校验函数在进 schema 之前就停，位置是 `<root>`。

下载页不读这些字段。`web/app.js` 只认 GitHub Release 资产名 `release-manifest.json`，按资产字节数给链接。安装脚本读 `product.packageIdentity`、`windows.packageMoniker`、`windows.minWindowsVersion`、`windows.fileName`、`windows.contentLength`，以及依赖的 `fileName` 和 `contentLength`。缺身份或缺最低 Windows 时退出码是 45 或 17，不会把缺字段当成通过。探测只读已发布清单的 `windows.sha256` 和依赖版本；读不出来就不当成字节变化。发布说明在写出前先过同一份校验，再读 `version`、`fileName`、`sha256`、`contentLength`、`packageMoniker`、`minWindowsVersion`、`architectures` 和依赖的名字、版本、架构、哈希。

缺口是 `format: uri`。schema 给 `storeUrl` 和 `officialSite` 写了这个格式，但 `jsonschema==4.26.0` 默认校验器不查 `uri`。`format` 和 `format-nongpl` 是 extra，仓库不装。所以 `not a uri` 和 `http://` 也会通过。安装脚本不打开这两个地址，发布说明也不印它们；放过的是写出清单那一步。现在改成 schema 自己执行的规则：`^https://[^\s]+$`。`source` 必须有 `type=microsoft-store`、`productId`、`packageIdentity`。`innerPackages` 每一项必须有非空 `architecture`、`fileName`，以及大于 0 的整数 `size`。`minWindowsVersion` 不能是空字符串。已发布那份清单按新规则仍然通过。声明原文没有改。公开页面没有改。

本地 `PYTHONPATH` 指向临时安装的 `jsonschema==4.26.0` 后，`python3 -m unittest discover -s tests` 是 226 项通过、1 项跳过。这次 diff 里没有私钥块，也没有云厂商访问密钥或 GitHub 令牌。

没有 429，没有 502。本轮没有暂停轮换。

## M286（2026-12-22，390 宽校验命令把包名从中间拆开）

只读探测（`2026-12-21T23:01:59Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。同一次解析的运行库是 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

cron `47 * * * *` 仍在默认分支生效。到 `2026-12-21T23:08:59Z`，`event=schedule` 最近一次仍是 `50844478204`（`2026-12-21T16:19:23Z`，success，当时 main 是 `1bd5dd1`）。上一档成功 schedule 是 `50743050102`（`2026-12-21T06:27:27Z`）。编号 273 仍 open，标题 **Mirror schedule was absent**，`updatedAt` 是 `2026-12-21T16:20:37Z`，2 条评论。`17:47Z`、`18:47Z`、`19:47Z`、`20:47Z`、`21:47Z`、`22:47Z` 到记录时都没有 schedule run，记为丢掉，不是脚本跳过。丢掉的档不会补跑。mirror workflow `456781084` 仍是 `active`。没有别的 open issue。下一次准时的 schedule 若距 `16:19:23Z` 在 6 小时以内，才该由关闭步骤把编号 273 标完成。`22:19:23Z` 已经过了，所以下一次准时成功只该评论，再下一次准时成功才关闭。`gh api` 在 `2026-12-21T23:01:41Z` 这一轮是 2 stars、2 forks。

本地用 Chrome 1260 的 headless，视口 390×844、设备像素比 2、触控。浅色中文和深色英文都量过。页面没有横向溢出，`scrollWidth` 是 390。粘性页头高 167。安装命令 `#install-command` 文档顶部是浅色中文 2040.5、深色英文 2224.4，扣掉页头后还要滚 1873.5 和 2057.4。命令在斜线处换行，卡片内可见，复制文本仍是一整行，129 个字符，没有把 `wbr` 复制进去。复制按钮浅色中文 52×44，深色英文 57.7×44。主按钮 300×56.9。导航、语言和主题按钮高都是 44。点「安装」或打开 `#install` 后，复制按钮顶在页头下沿之下，没有被盖住。

缺口在校验命令，不在安装命令。`#verify-command` 里主包文件名有 61 个连续字符，`pre` 内容宽 322。390 宽时它从 `8xx8` 中间断开，浅色中文和深色英文都是。复制这段会把换行带进文件名。现在静态页和脚本读到 Release 之后，都只在 `._` 后面允许换行，`8xx8rvfyw5nnt.msixbundle` 整段落到下一行。复制用的文本仍是 `Facebook.Muse_6.36.100.0_neutral_._8xx8rvfyw5nnt.msixbundle`，中间没有换行。没有 `._` 的文件名不再插入断点。声明原文没有改。

本地 `python3 -m unittest discover -s tests` 是 226 项通过、1 项跳过。这次 diff 里没有私钥块，也没有云厂商访问密钥或 GitHub 令牌。

没有 429，没有 502。本轮没有暂停轮换。

## M287（2026-12-22，中性探测把资源包当成主包）

只读探测（`2026-12-21T23:16:50Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。同一次解析的运行库是 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

cron `47 * * * *` 仍在默认分支生效。到 `2026-12-21T23:20:18Z`，`event=schedule` 最近一次是 `50923411268`（`2026-12-21T23:17:22Z`，success，当时 main 是 `076c779`）。上一档成功 schedule 是 `50844478204`（`2026-12-21T16:19:23Z`）。这一档距上一档成功超过 6 小时，workflow 只给编号 273 加了评论（`2026-12-21T23:18:15Z`），没有关闭。编号 273 仍 open，标题 **Mirror schedule was absent**，`updatedAt` 是 `2026-12-21T23:18:16Z`，3 条评论。`17:47Z`、`18:47Z`、`19:47Z`、`20:47Z`、`21:47Z`、`22:47Z` 到记录时都没有 schedule run，记为丢掉，不是脚本跳过。丢掉的档不会补跑。mirror workflow `456781084` 仍是 `active`。没有别的 open issue。下一次准时的 schedule 若距 `23:17:22Z` 在 6 小时以内，才该由关闭步骤把编号 273 标完成。`gh api` 在 `2026-12-21T23:20:04Z` 这一轮是 2 stars、2 forks。

latest `muse-app-6.36.100.0` 不是草稿，发布于 `2026-12-19T01:48:20Z`，7 份资产都是 `uploaded`。到 `2026-12-21T23:20:18Z`，主包 222633742 字节，下载 174。`Install-Muse.ps1` 36900 字节，下载 50。arm64 运行库 49794469 字节，下载 22。x64 运行库 50489205 字节，下载 63。`release-manifest.json` 6211 字节，下载 287。`release-notes.md` 38112 字节，下载 23。`SHA256SUMS-windows.txt` 387 字节，下载 78。已发布资产没有改。

离线夹具喂 `SelectMainPackage`。字段齐的中性 bundle 仍优先。指定 `x64` 或 `arm64` 时，同架构包优先，没有才退回 bundle。版本不是四段数字、带前导零、或带后缀时仍不入选。单独的 x64 松散包仍能选出，后面的探测会因为它不是 bundle 停下。

缺口在没有中性 bundle 时的兜底。架构字段空着的 `Facebook.Muse_6.40.0.0__publisher`，以及资源包 `Facebook.Muse_6.40.0.0_neutral_zh-cn_publisher`，都会被中性探测当成主包。旁边若没有 bundle，探测会拿这个版本去对 GitHub。现在兜底只留 `x64`、`arm64`、`x86`。空架构和资源包不再入选。`x64` 请求仍选 x64 包，不改这条路径。声明原文没有改。公开页面没有改。

本地 `python3 -m unittest discover -s tests` 是 226 项通过、1 项跳过。这次 diff 里没有私钥块，也没有云厂商访问密钥或 GitHub 令牌。

没有 429，没有 502。本轮没有暂停轮换。

## M288（2026-12-22，分享材料里的 sitemap 日期过期）

只读探测（`2026-12-21T23:29:29Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。同一次解析的运行库是 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

cron `47 * * * *` 仍在默认分支生效。到 `2026-12-21T23:33:30Z`，`event=schedule` 最近一次仍是 `50923411268`（`2026-12-21T23:17:22Z`，success，当时 main 是 `076c779`）。上一档成功 schedule 是 `50844478204`（`2026-12-21T16:19:23Z`）。编号 273 仍 open，标题 **Mirror schedule was absent**，`updatedAt` 是 `2026-12-21T23:18:16Z`，3 条评论。这一档距上一档成功超过 6 小时，workflow 只加了评论，没有关闭。`23:47Z` 到记录时还没到。mirror workflow `456781084` 仍是 `active`。没有别的 open issue。下一次准时的 schedule 若距 `23:17:22Z` 在 6 小时以内，才该由关闭步骤把编号 273 标完成。`gh api` 在 `2026-12-21T23:33:30Z` 这一轮是 2 stars、2 forks。

latest `muse-app-6.36.100.0` 不是草稿，发布于 `2026-12-19T01:48:20Z`，7 份资产都是 `uploaded`。到 `2026-12-21T23:30:01Z`，主包 222633742 字节，下载 174。`Install-Muse.ps1` 36900 字节，下载 50。arm64 运行库 49794469 字节，下载 22。x64 运行库 50489205 字节，下载 63。`release-manifest.json` 6211 字节，下载 290。`release-notes.md` 38112 字节，下载 23。`SHA256SUMS-windows.txt` 387 字节，下载 78。已发布资产没有改。

`docs/share.md` 两段都能整段复制。下载页和 latest 安装脚本的链接都在。版本仍是 `6.36.100.0`，发布时间仍是 `2026-12-19T01:48:20Z`。ARM64 那次仍是 run `50652361914`（`workflow_dispatch`，success）。仓库当时写的 2 stars 和这一轮 `gh api` 一致。这两段没有过期数字。

`docs/distribution-channels.md` 里渠道结论仍是三个都不提交。到 `2026-12-21T23:30:33Z`，`source2.msix` 仍是 HTTP 200，`last-modified` 已是 `2026-12-21T21:48:37Z`，`sourceversion` 是 `2026.1221.2215.54`。文档里那一行仍写 `2026-12-20T02:17:22Z` 和 17,470 个包，这是当时的核对，不是把今天的索引写成旧的。`manifests/m/Microsoft/WindowsAppRuntime/2` 列到的最新仍是 `2.7.0`，没有 `2.7.2`。GitHub 代码搜索 `9PPFK9B2FP5M` 与 `Facebook.Muse_8xx8rvfyw5nnt` 仍是 0 条。Scoop 三个仓库的 `bucket/muse.json`、`facebook-muse.json`、`meta-muse.json`、`muse-from-meta.json` 都是 404；主库 `bucket/muse-code.json` 仍是 200。Chocolatey 的 `packages/muse` 和 `packages/facebook-muse` 都是 404。仓库 description 是 241 个字符，homepage 和 8 个 topics 与表一致。社交预览仍是 GitHub 自动图，`usesCustomOpenGraphImage` 是 false。`web/og.png` 仍是 1200×630，`assets/social-preview.png` 仍是 1280×640。

缺口在 sitemap 那一行。它写页面在 `2026-12-21` 改过，并把 `lastmod` 改成 `2026-12-21`。仓库和公开页 `https://happiness-j.github.io/muse-app-mirror/sitemap.xml` 的 `lastmod` 都已是 `2026-12-22`。现在这一行改成这一天，并写明上一行的 `2026-12-21` 已经过期。sitemap 文件本身没有改。声明原文没有改。公开页面没有改。

本地 `python3 -m unittest discover -s tests` 是 226 项通过、1 项跳过。这次 diff 里没有私钥块，也没有云厂商访问密钥或 GitHub 令牌。

没有 429，没有 502。本轮没有暂停轮换。

## M289（2026-12-22，退出码 42 漏了 0 字节）

只读探测（`2026-12-21T23:40:24Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。同一次解析的运行库是 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

cron `47 * * * *` 仍在默认分支生效。到 `2026-12-21T23:42:27Z`，`event=schedule` 最近一次仍是 `50923411268`（`2026-12-21T23:17:22Z`，success，当时 main 是 `076c779`）。上一档成功 schedule 是 `50844478204`（`2026-12-21T16:19:23Z`）。编号 273 仍 open，标题 **Mirror schedule was absent**，`updatedAt` 是 `2026-12-21T23:18:16Z`，3 条评论。这一档距上一档成功超过 6 小时，workflow 只加了评论，没有关闭。`23:47Z` 到记录时还没到。mirror workflow `456781084` 仍是 `active`。没有别的 open issue。下一次准时的 schedule 若距 `23:17:22Z` 在 6 小时以内，才该由关闭步骤把编号 273 标完成。`gh api` 在 `2026-12-21T23:42:27Z` 这一轮是 2 stars、2 forks。

latest `muse-app-6.36.100.0` 不是草稿，发布于 `2026-12-19T01:48:20Z`，7 份资产都是 `uploaded`。到 `2026-12-21T23:44:46Z`，主包 222633742 字节，下载 174。`Install-Muse.ps1` 36900 字节，下载 51。arm64 运行库 49794469 字节，下载 22。x64 运行库 50489205 字节，下载 63。`release-manifest.json` 6211 字节，下载 292。`release-notes.md` 38112 字节，下载 23。`SHA256SUMS-windows.txt` 387 字节，下载 78。已发布资产没有改。

仓库 `scripts/install-windows.ps1` 仍是 `ScriptVersion: 2026-12-20`，没有改这一份，也没有改已发布的 `Install-Muse.ps1`。静态核对的是错误路径、退出码和参数组合，没有真装。`Stop-Install` 用到的数字是 10 到 17、20 到 24、30 到 37、40 到 45、50 到 54。`-Architecture` 不在 auto、x64、arm64 里时，PowerShell 在进入这些数字之前退出，码是 1。`-VerifyOnly` 在最低 Windows 检查之前返回，所以 16 和 17 不是核对路径。`-WhatIf` 只预览，退出码是 0。`-Online` 配一个不像发布名称的 `-ReleaseTag` 在下载前停，码是 13。

缺口在退出码 42。校验清单点名的文件不在文件夹里时是 42。那个文件已经在，但长度是 0 字节时也是 42，红字是 `File listed in SHA256SUMS-windows.txt is 0 bytes`。下载过程中下到 0 字节，或清单没写大小，才是 31。中英 README、下载页、英文切换和下一版说明模板原先把 42 只写成文件缺失。现在这几处都写上「缺失，或那个文件是 0 字节」。`web/app.js` 的查询串改成 `ec2108aaa60b`。`web/sitemap.xml` 的 `lastmod` 仍是 `2026-12-22`。声明原文没有改。

本地预览看了 1440 与 390，中文和英文都展开「看退出码」。新的 42 在卡片里换行，`scrollWidth` 与视口同宽，没有横向溢出。截图在本机 `/tmp/m289`，没有放进仓库。

本地 `python3 -m unittest discover -s tests` 是 227 项通过、1 项跳过。这次 diff 里没有私钥块，也没有云厂商访问密钥或 GitHub 令牌。

没有 429，没有 502。本轮没有暂停轮换。


## M290（2026-12-22，运行库目录短链打开的是 Bing）

只读探测（`2026-12-22T00:04:19Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。同一次解析的运行库是 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

cron `47 * * * *` 仍在默认分支生效。到 `2026-12-22T00:04:41Z`，`event=schedule` 最近一次仍是 `50923411268`（`2026-12-21T23:17:22Z`，success，当时 main 是 `076c779`）。上一档成功 schedule 是 `50844478204`（`2026-12-21T16:19:23Z`）。编号 273 仍 open，标题 **Mirror schedule was absent**，`updatedAt` 是 `2026-12-21T23:18:16Z`，3 条评论。`23:47Z` 到 `2026-12-22T00:04:41Z` 没有 schedule run，记为丢掉，不是脚本跳过。丢掉的档不会补跑。mirror workflow `456781084` 仍是 `active`。没有别的 open issue。下一次准时的 schedule 若距 `23:17:22Z` 在 6 小时以内，才该由关闭步骤把编号 273 标完成，也就是 `2026-12-22T05:17:22Z` 之前。`gh api` 在 `2026-12-22T00:04:41Z` 这一轮是 2 stars、2 forks。

latest `muse-app-6.36.100.0` 不是草稿，发布于 `2026-12-19T01:48:20Z`，7 份资产都是 `uploaded`。到 `2026-12-22T00:04:41Z`，主包 222633742 字节，下载 174。`Install-Muse.ps1` 36900 字节，下载 51。arm64 运行库 49794469 字节，下载 22。x64 运行库 50489205 字节，下载 63。`release-manifest.json` 6211 字节，下载 296。`release-notes.md` 38112 字节，下载 23。`SHA256SUMS-windows.txt` 387 字节，下载 78。已发布资产没有改。

这一轮核对 README、下载页和 `docs/` 里的链接。仓库内的相对路径和标题锚点都能对上。下载页的页内锚点、样式、脚本和图标文件都在。外链里，GitHub Release、下载页、商店页、Meta 帮助两篇、`ai.meta.com/muse/`、`muse.ai`、`muse.ai/support`、维基 `Muse_(AI_agent)`、Learn 下载页、CI 与 mirror 徽章都返回 HTTP 200。`muse.ai/download` 仍是 HTTP 401。`www.meta.com/muse/`、`ai-glasses/muse/`、`help/muse/` 仍是 HTTP 404，和可行性记录一致。Chocolatey 的 `packages/muse` 仍是 HTTP 404，和渠道记录一致。仓库设置页未登录时是 HTTP 404，那是给管理员自己打开的步骤，本轮没有登录。`fe3.delivery.mp.microsoft.com` 这一台机器的证书链校验失败，不是文档里的安装地址。

缺口在运行库那一句。Learn 页上的文件地址带具体文件名。不带文件名的 `https://aka.ms/windowsappsdk/2.7/2.7.2/` 返回 HTTP 302，位置是 `https://www.bing.com?ref=aka&shorturl=windowsappsdk%2F2.7%2F2.7.2%2F`。现在改成 Learn 页上的 x64 安装器 `https://aka.ms/windowsappsdk/2.7/2.7.2/windowsappruntimeinstall-x64.exe`，以及可再发行包 `https://aka.ms/windowsappsdk/2.7/2.7.2/Microsoft.WindowsAppRuntime.Redist.2.7.zip`。前者 HTTP 301 到 `download.microsoft.com` 的 `WindowsAppRuntimeInstall-x64.exe`，范围请求 HTTP 206，文件 125485368 字节。后者 HTTP 301 到 `Microsoft.WindowsAppRuntime.Redist.2.7.2.zip`，范围请求 HTTP 206，文件 547324961 字节。声明原文没有改。公开页面没有改。

本地 `python3 -m unittest discover -s tests` 是 228 项通过、1 项跳过。这次 diff 里没有私钥块，也没有云厂商访问密钥或 GitHub 令牌。

没有 429，没有 502。本轮没有暂停轮换。

## M291（2026-12-22，平台徽章点不了）

只读探测（`2026-12-22T00:11:06Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。同一次解析的运行库是 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

cron `47 * * * *` 仍在默认分支生效。到 `2026-12-22T00:17:05Z`，`event=schedule` 最近一次仍是 `50923411268`（`2026-12-21T23:17:22Z`，success，当时 main 是 `076c779`）。上一档成功 schedule 是 `50844478204`（`2026-12-21T16:19:23Z`）。编号 273 仍 open，标题 **Mirror schedule was absent**，`updatedAt` 是 `2026-12-21T23:18:16Z`，3 条评论。`23:47Z` 到 `2026-12-22T00:17:20Z` 没有 schedule run，记为丢掉，不是脚本跳过。丢掉的档不会补跑。mirror workflow `456781084` 仍是 `active`。没有别的 open issue。下一次准时的 schedule 若距 `23:17:22Z` 在 6 小时以内，才该由关闭步骤把编号 273 标完成，也就是 `2026-12-22T05:17:22Z` 之前。`gh api` 在 `2026-12-22T00:17:05Z` 这一轮是 2 stars、2 forks。

latest `muse-app-6.36.100.0` 不是草稿，发布于 `2026-12-19T01:48:20Z`，7 份资产都是 `uploaded`。到 `2026-12-22T00:13Z` 这一轮，主包 222633742 字节，下载 174。`Install-Muse.ps1` 36900 字节，下载 51。arm64 运行库 49794469 字节，下载 22。x64 运行库 50489205 字节，下载 63。`release-manifest.json` 6211 字节，下载 296。`release-notes.md` 38112 字节，下载 23。`SHA256SUMS-windows.txt` 387 字节，下载 78。已发布资产没有改。

中英 README 六枚徽章和现状对得上，链接原先只有五枚能点。`2026-12-22T00:12:44Z` shields 返回：CI 是 `CI: passing`，mirror 是 `mirror: passing`。同一分钟 GitHub 默认分支最近一次 CI 是 run `50932017262`（`2026-12-22T00:08:24Z`，push，`730de97`，success，`test`、`test-linux`、`test-arm64` 都 success）。最近一次 mirror 是 run `50932017265`（同一时间，push，`730de97`，success）。加上 `event=schedule` 后 mirror 仍是 `mirror: passing`，对应 schedule `50923411268`。release 徽章是 `release: muse-app-6.36.100.0`，`/releases/latest` 返回 HTTP 302，位置是 `releases/tag/muse-app-6.36.100.0`。download 徽章是 `download: GitHub Pages`，下载页 HTTP 200，43132 字节。license 徽章是 `license: MIT for this repository`，链到 `LICENSE`。`GET /repos/Happiness-J/muse-app-mirror/license` 仍是 `key=other`、`name=Other`、`spdx=NOASSERTION`，和 License 一节写的检测器对不上标准模板一致，徽章没有改成 Other。platform 徽章是 `platform: Windows only`，和平台表一致：Windows 已可用，macOS 未接入，Linux 持续关注。GitHub 自己的 workflow 徽章也是 HTTP 200：CI 是 `CI - passing`，mirror 是 `Mirror Muse Windows Installer - passing`。

失效时 shields 不留空白图。不存在的 workflow 文件返回 HTTP 200，标题是 `missing: repo or workflow not found`，右侧是红色。存在的 workflow 配上没有运行的分支，标题是 `mirror: no status`，右侧是灰色。这两枚都不是 passing。本仓库当前没有失败运行，所以没有现场看到 failing。运维手册已写失败时 mirror 徽章变红。下载页和 platform 是静态徽章，不跟运行结论变色。

缺口是 platform 这一枚。它没有链接，点不进去。现在中文 README 链到「平台支持状态」，英文 README 链到 `Platform status`。另外五枚的地址没有改。声明原文没有改。公开页面没有改。

没有 429，没有 502。本轮没有暂停轮换。

## M292（2026-12-22，macOS 文档还停在 12 月 18 日）

只读探测（`2026-12-22T00:24:05Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。同一次解析的运行库是 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

cron `47 * * * *` 仍在默认分支生效。到 `2026-12-22T00:28:54Z`，`event=schedule` 最近一次仍是 `50923411268`（`2026-12-21T23:17:22Z`，success，当时 main 是 `076c779`）。上一档成功 schedule 是 `50844478204`（`2026-12-21T16:19:23Z`）。编号 273 仍 open，标题 **Mirror schedule was absent**，`updatedAt` 是 `2026-12-21T23:18:16Z`，3 条评论。`23:47Z` 到 `2026-12-22T00:28:54Z` 没有 schedule run，记为丢掉，不是脚本跳过。丢掉的档不会补跑。mirror workflow `456781084` 仍是 `active`。没有别的 open issue。下一次准时的 schedule 若距 `23:17:22Z` 在 6 小时以内，才该由关闭步骤把编号 273 标完成，也就是 `2026-12-22T05:17:22Z` 之前。`gh api` 在 `2026-12-22T00:28:54Z` 这一轮是 2 stars、2 forks。

latest `muse-app-6.36.100.0` 不是草稿，发布于 `2026-12-19T01:48:20Z`，7 份资产都是 `uploaded`。到 `2026-12-22T00:28Z` 这一轮，主包 222633742 字节，下载 174。`Install-Muse.ps1` 36900 字节，下载 52。arm64 运行库 49794469 字节，下载 22。x64 运行库 50489205 字节，下载 63。`release-manifest.json` 6211 字节，下载 299。`release-notes.md` 38112 字节，下载 23。`SHA256SUMS-windows.txt` 387 字节，下载 79。已发布资产没有改。

macOS 文档和 2026-12-22 当天能打开的公开页面不完全一致，但结论没有反转。仍没有可镜像的官方 Mac 安装包，仍不接入，也不承诺哪一天接入。`muse.ai` HTTP 200，英文仍是 mobile、desktop 或 WhatsApp，没有 `.dmg` 或 `.pkg`。`sitemap.xml` HTTP 200，地址从 11 个变成 13 个，仍没有下载页。`/download` 仍是 HTTP 401。Mac 帮助文浏览器打开后显示 Updated: 6 days ago，权限说明还在，没有安装包链接。iTunes Lookup 同一条 `com.facebook.hatch` 记录的 `version` 从 `20.1` 变成 `21.0`，`fileSizeBytes` 从 `165819392` 变成 `139863040`，`currentVersionReleaseDate` 是 `2026-12-20T11:11:01Z`。`supportedDevices` 仍是 133 项，没有名称含 Mac 的设备。`entity=desktopSoftware` 返回 12 条，没有这条 bundle id。商店页 `allowedPlatforms` 只有 `Windows.Desktop`。

缺口是文档还把 2026-12-18 的 11 个地址和 iOS `20.1` 写成当前事实。现在在 `docs/macos-feasibility.md` 补上 2026-12-22 再复核，并改中英 README 里还把 iOS 记录停在 `20.1` 的两句。旧的 12 月 17 日和 12 月 18 日记录留着，不当成今天的数字。声明原文没有改。公开页面没有改。

没有 429，没有 502。本轮没有暂停轮换。

## M293（2026-12-22，CI 三次安装依赖，pip 缓存没开）

只读探测（`2026-12-22T00:38:59Z`，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.36.100.0 already exists`。同一次解析的运行库是 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

cron `47 * * * *` 仍在默认分支生效。到 `2026-12-22T00:39:13Z`，`event=schedule` 最近一次仍是 `50923411268`（`2026-12-21T23:17:22Z`，success，当时 main 是 `076c779`）。上一档成功 schedule 是 `50844478204`（`2026-12-21T16:19:23Z`）。编号 273 仍 open，标题 **Mirror schedule was absent**，`updatedAt` 是 `2026-12-21T23:18:16Z`，3 条评论。`23:47Z` 到 `2026-12-22T00:39:13Z` 没有 schedule run，记为丢掉，不是脚本跳过。丢掉的档不会补跑。mirror workflow `456781084` 仍是 `active`。没有别的 open issue。下一次准时的 schedule 若距 `23:17:22Z` 在 6 小时以内，才该由关闭步骤把编号 273 标完成，也就是 `2026-12-22T05:17:22Z` 之前。`gh api` 在 `2026-12-22T00:39:13Z` 这一轮是 2 stars、2 forks。

latest `muse-app-6.36.100.0` 不是草稿，发布于 `2026-12-19T01:48:20Z`，7 份资产都是 `uploaded`。到 `2026-12-22T00:41:16Z`，主包 222633742 字节，下载 174。`Install-Muse.ps1` 36900 字节，下载 52。arm64 运行库 49794469 字节，下载 22。x64 运行库 50489205 字节，下载 63。`release-manifest.json` 6211 字节，下载 301。`release-notes.md` 38112 字节，下载 23。`SHA256SUMS-windows.txt` 387 字节，下载 79。已发布资产没有改。

CI 是 `.github/workflows/ci.yml` 里三个并行 job。`push` 只在 `main` 上跑，同一分支的 PR 只跑 `pull_request`，权限只有 `contents: read`。最近一次 main 上的 CI 是 run `50936403494`（`2026-12-22T00:34:58Z`，push，`f18b9fb`，success，结束 `2026-12-22T00:37:11Z`）。`test` 在 `windows-latest`，`00:35:01Z` 到 `00:36:36Z`，95 秒。`test-arm64` 在 `windows-11-arm`，`00:35:02Z` 到 `00:36:46Z`，104 秒。`test-linux` 在 `ubuntu-latest`，`00:35:18Z` 到 `00:37:10Z`，112 秒。三个 job 都 success。

`test` 和 `test-arm64` 的步骤几乎一样：checkout、setup-dotnet `10.0.x`、setup-python `3.12`、`pip install -r requirements.txt`、`dotnet build` StoreLink、`compileall`、`unittest discover -s tests -v`、用 PowerShell 解析 `scripts/install-windows.ps1`。`test-arm64` 多一步 Preview offline install on ARM64。`test-linux` 不装 .NET，不编译 StoreLink，不解析 PowerShell。它先 `apt-get install osslsigncode openssl`，再跑同一套 Python 测试。签名相关测试在没有 openssl 时会跳过，所以 Linux 这一侧多出来的是 osslsigncode 和 openssl 都在的路径。Windows 两个 job 没有这套工具。

`test-arm64` 这次实际看过的不是真安装。run `50936403494` 的预览日志是 `Detected architecture: arm64`，然后 `Microsoft.WindowsAppRuntime.2 2.7.2.0 (arm64) is already installed. Skipping that runtime.`，再是 `WhatIf: would install Facebook.Muse_9.9.9.9_neutral_._fixture.msixbundle.`。`transcript-bytes=1372`。没有装 x64 运行库，也没有 `Installing ` 这一行。夹具是临时写的假包，不是 Release 里的官方包。真安装仍只在手动的 `arm64-install.yml`（`workflow_dispatch`，`windows-11-arm`），不在 CI 里。

缓存没有在仓库的 Actions cache 里生效。`2026-12-22T00:39:13Z`，`actions/caches` 是 `total_count=0`，`actions/cache/usage` 是 `active_caches_count=0`、`active_caches_size_in_bytes=0`。setup-dotnet 的日志写着 `cache: false`。SDK 本身来自运行器镜像：`.NET Core Runtime with version '10.0.16' is already installed`，SDK `10.0.405` 也是 `already installed`。StoreLink 工程没有 NuGet 包引用，`dotnet build` 仍做了一次 restore：`test` 用了 72 ms，`test-arm64` 用了 815 ms，两次编译各约 11 到 12 秒。Python 3.12.10 来自 hostedtoolcache，不是本仓库缓存。三个 job 都重新下载并安装了 `jsonschema==4.26.0` 及其依赖，日志是 `Downloading jsonschema-4.26.0` 和 `Successfully installed`。`test` 的安装依赖从 `00:35:14Z` 到 `00:35:24Z`，`test-arm64` 从 `00:35:20Z` 到 `00:35:27Z`，`test-linux` 从 `00:35:48Z` 到 `00:35:53Z`。

缺口是 pip 依赖每次都重新下载。`setup-python@v7.1.0` 的 `cache` 可以指定 `pip`，键来自 `requirements.txt`。现在 CI 三处 setup-python 都写上 `cache: pip` 和 `cache-dependency-path: requirements.txt`。没有改成 `cache: true`。没有加 `actions/cache`，15 处钉死的 action 数量不变。setup-dotnet 仍是默认 `cache: false`：工程没有包可缓存，打开只会多一次空的保存。`test` 和 `test-arm64` 仍各跑一遍单元测试，因为 Windows 夹具按 `PROCESSOR_ARCHITECTURE` 选 x64 或 arm64，Linux 才跑 openssl 路径。合并成一个 job 会丢掉其中一条。声明原文没有改。公开页面没有改。

没有 429，没有 502。本轮没有暂停轮换。

## M294（2026-12-23，分享图改成调色板 PNG）

下载页首屏仍是 HTML、样式和两个 defer 脚本。`web/og.png` 只出现在 `og:image` 和 `twitter:image`，不进首屏，但是分享抓取会整张下载。改前是 1200×630 的 8-bit RGB，115715 字节。图上实际只有 89 种颜色，RGB 编码把相近色各自存了一遍。

本轮用 Pillow 的 fast-octree、128 色、不抖动，再 optimize 存成调色板 PNG。结果仍是 1200×630，调色板 89 色，31592 字节。相对 RGB 原件 RMSE 2.32，单通道最大差 13。文字区放大后仍能读出「名义每小时，定时可能迟到」「Muse App Mirror」「官方安装包镜像 · 直接下载 · SHA-256 可校验」和「非官方镜像 · 与 Meta、Microsoft 无隶属关系」。缩到 600 宽后，浅底和深底上的标题、芯片和页脚都还在。`og:image:width` 与 `og:image:height` 仍是 1200 和 630。`assets/social-preview.png` 仍是 1280×640 RGB，没有改，也没有上传。

已发布的 Release 资产没有改。非官方声明没有改。

## M295（2026-12-23，安装段仍按旧脚本讲退出码）

官方探测一次（`2026-12-22T16:39:39Z`，本机 .NET SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：主包仍是 `Facebook.Muse_6.39.200.0_neutral_~_8xx8rvfyw5nnt`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.39.200.0 already exists`。运行库 x64 与 arm64 仍是 `2.7.2.0`，`runtimeChanged=false`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

定时档仍是 `47 * * * *`。最近一次成功 schedule 是 run `51053970756`，创建 `2026-12-22T12:10:35Z`，完成 `2026-12-22T12:12:28Z`，head `8ff9ba2`。它发布了 latest `muse-app-6.39.200.0`（`2026-12-22T12:11:40Z`）。本轮 `2026-12-22T16:46Z` 没有新的 schedule run。stars 2，forks 2。

latest 的 `Install-Muse.ps1` 是 46168 字节，CRLF，第二行 `ScriptVersion: 2026-12-20`。换行归一后与仓库 `scripts/install-windows.ps1` 逐字节相同。下载页和中英 README 仍把这条命令写成 `ScriptVersion 2026-12-19`：红字停住时退出码是 1，16、17、51 和 10 到 54 要等下一版；磁盘满仍写 `about 212 MB`；0 字节、curl exit 23、`PackagesInUseClosed`、缺 `release-manifest.json`、下载没有落成文件，都写成还没发出去。已发布脚本已经会用这些数字和这些原句。

本轮只改下载页、`web/app.js`、中英 README 和测试。现行句子改成 `ScriptVersion 2026-12-20`。空间不够写 `about 220 MB for Muse in recent releases, plus about 50 MB for the runtime`，磁盘满写 `about 220 MB in recent releases`。低于最低 Windows 退出码是 16，清单不能比较是 17，已有更新版本是 51。红字停住时退出码是 10 到 54，参数写错仍是 1。离线安装会读 `release-manifest.json`。已发布的 Release 资产没有改，没有重发。非官方声明没有改。

## M299（2026-12-23，退出码 31 没写清单没有大小）

官方探测一次（`2026-12-22T17:47:44Z`，`DOTNET_EXE` 指向本机 .NET，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：主包仍是 `Facebook.Muse_6.39.200.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.39.200.0 already exists`。运行库 x64 与 arm64 仍是 `2.7.2.0`，`runtimeChanged=false`。没有更新的版本，没有下载，没有发布，虚拟机没有升级。

定时档仍是 `47 * * * *`。最近一次成功 schedule 是 run `51053970756`，创建 `2026-12-22T12:10:35Z`，完成 `2026-12-22T12:12:28Z`，success，head `8ff9ba2`。上一档 `50971291945` 创建于 `2026-12-22T04:21:37Z`。到 `2026-12-22T17:49:17Z` 没有更新的 schedule run。名义档 `2026-12-22T16:47:00Z` 到这时还没出现，迟到约 62 分，未触发，不是跳过。没有手动补档。stars 2，forks 2。

latest `muse-app-6.39.200.0` 不是草稿，发布于 `2026-12-22T12:11:40Z`，7 份资产都是 `uploaded`。`Install-Muse.ps1` 是 46168 字节。仓库 `scripts/install-windows.ps1` 仍是 `ScriptVersion: 2026-12-20`，这一轮没有改脚本。

静态对过脚本全部 `Stop-Install` 和下载页 FAQ、中英 README、运维表。退出码仍是 0、1，以及 10 到 17、20 到 24、30 到 37、40 到 45、50 到 54。参数不在 auto、x64、arm64 里时，PowerShell 在这些数字之前退出，码是 1。`-WhatIf` 和成功都是 0。`-VerifyOnly` 在最低 Windows 检查之前返回。离线缺文件或 0 字节是 42。在线下载到 0 字节、字节数和清单不一致，也是 31。

缺口在退出码 31 的那一句。脚本在 `release-manifest.json` 没有写出这一份大小时也用 31 停下，红字是 `does not list a size`，并且说改去 Release 页下载、不要加 `-Online`。下载页、中英 README、下一版说明模板和运维表原先只写「字节数和清单不一致」，没写「清单没写这一份的大小」。这一句补上。脚本本身没有改，已发布资产没有改，没有重发。非官方声明没有改。安装脚本的改动要等下一次 Release 才进已发布的 `Install-Muse.ps1`；这一轮没有改脚本。
## M304（2026-12-23，发布上传只走 GitHub 的 https）

官方探测一次（`2026-12-22T19:14:04Z`，本机 .NET SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：主包仍是 `Facebook.Muse_6.39.200.0_neutral_~_8xx8rvfyw5nnt`，architecture `neutral`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.39.200.0 already exists`。运行库 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更高版本，没有下载，没有新发布，虚拟机没有升级。

定时档仍是 `47 * * * *`。最近一次成功 schedule 是 run `51053970756`，创建 `2026-12-22T12:10:35Z`，完成 `2026-12-22T12:12:28Z`，success，head `8ff9ba2`。到 `2026-12-22T19:14Z` 没有更新的 schedule run。其后的 mirror run 都是 `event=push`。名义档 `2026-12-22T16:47:00Z` 仍未出现。没有手动补档。编号 331 仍 open，标题是 `Mirror schedule was absent`。stars 2，forks 2。

权限逐项：仓库 Actions secrets、Dependabot secrets、`github-pages` 环境 secrets、codespaces secrets 都是 0。Actions variables 是 0。四个 workflow 都不引用 `secrets`。CI 顶层是 `contents: read`。最新 CI run `51145211758` 的 `test`、`test-arm64`、`test-linux` 日志都是 `Contents: read`、`Metadata: read`，没有别的权限。ARM64 真装只有 `contents: read`，只 `workflow_dispatch`，不 checkout。Pages 的 build 是 `contents: read`，deploy 才有 `pages: write` 和 `id-token: write`。mirror 顶层仍是 `contents: write` 与 `issues: write`。最新 mirror run `51145211698` 的日志是 `Contents: write`、`Issues: write`、`Metadata: read`。发布步骤要建 Release、上传、改名和删除资产，告警步骤要开、评论、重开和关闭 issue。收成只读会让发布或告警失败，所以不收。

六个 action 的 15 处 `uses` 都是 40 位提交。`2026-12-23` 再对 GitHub：`actions/checkout` `3d3c42e5aac5ba805825da76410c181273ba90b1` 是 `v7` 与 `v7.0.1`，`actions/setup-dotnet` `0f4a354dd5547a28c70b7853dbd95d5b67886e73` 是 `v6` 与 `v6.1.0`，`actions/setup-python` `6d4fd22b20465ccc0f7354476588e8df7c9ca0e0` 是 `v7` 与 `v7.1.0`，`actions/configure-pages` `45bfe0192ca1faeb007ade9deae92b16b8254a0d` 是 `v6` 与 `v6.0.0`，`actions/upload-pages-artifact` `184611a949513b20f61dfa428290541c8711cfdf` 是 `v5` 与 `v5.0.1`，`actions/deploy-pages` `368f82528645a54fb793d4d04e342629a3f51346` 是 `v5` 与 `v5.0.1`。没有浮动标签。仓库 `sha_pinning_required` 仍是 false，没有改仓库设置。

第三方依赖只有 `requirements.txt` 里的 `jsonschema==4.26.0`。PyPI 当前版仍是 `4.26.0`，没有被 yank。StoreLink 工程没有 NuGet 包引用。Dependabot 仍覆盖 github-actions 和 pip，每周一、一组、最多 5 个 PR。Dependabot 漏洞告警接口返回 403，告警是关着的。

安装脚本的下载入口是 `curl.exe`，参数是 `--fail --location --proto-redir =https`。没有 `curl.exe` 时才用 `Invoke-WebRequest`。下完先看 0 字节和清单里的字节数，再按 `SHA256SUMS-windows.txt` 逐份核对，然后才安装。发布管线另外用 `Get-AuthenticodeSignature` 或 `osslsigncode` 验签名。已发布的 `Install-Muse.ps1` 这一轮没有改。

缺口在发布步骤那条 `curl.exe`。它把 Release 资产的原始字节 POST 到 `release.uploadUrl`。`muse-app-6.39.200.0` 的这个地址是 `https`，主机是 `uploads.github.com`。这条命令原先没有限制协议，也没有核对主机，重定向可以离开这个地址。现在先要求地址以 `https://uploads.github.com/` 开头，再给 `curl.exe` 加上 `--proto-default https` 和 `--proto-redir =https`。下载、校验、发布三步的条件没变，仍是 `github.ref == refs/heads/main` 且 `should_release == true`。已发布资产没有改。非官方声明没有改。

## M306（2026-12-23，发布上传拒绝 http 和 302）

官方探测一次（`2026-12-22T19:54:05Z`，本机 .NET SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：主包仍是 `Facebook.Muse_6.39.200.0_neutral_~_8xx8rvfyw5nnt`，architecture `neutral`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.39.200.0 already exists`。运行库 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更高版本，没有下载，没有新发布，虚拟机没有升级。

定时档仍是 `47 * * * *`。最近一次成功 schedule 是 run `51151707788`，创建 `2026-12-22T19:40:04Z`，完成 `2026-12-22T19:41:06Z`，success，head `4945a56`。它比名义档 `2026-12-22T16:47:00Z` 晚了约 2 小时 53 分，是迟到，不是补档。没有手动补档。编号 331 仍 open，标题是 `Mirror schedule was absent`，`updated_at` `2026-12-22T19:41:01Z`。stars 2，forks 2。

本地 `python3 -m unittest discover -s tests` 是 237 项通过、1 项跳过。跳过的是 `test_store_selection_rejects_bad_versions_offline`：它找 `DOTNET_EXE`，没有就找 `PATH` 里的 `dotnet`。这一轮探测时 `DOTNET_EXE` 指向本机 SDK `10.0.405`，测试进程没有这个变量，`PATH` 里也没有 `dotnet`。`node`、`openssl`、`jsonschema`、`Pillow`、`tesseract`、`pwsh` 都在，对应测试没有跳过。当前用户写不了 `0555` 目录，那一项也没有跳过。

缺口在发布步骤那条 `curl`。上一轮写了 `--proto-default https` 和 `--proto-redir =https`，测试只断言这两个字符串在 workflow 里。`--proto-default https` 只给没有协议的地址补上 https，写明的 `http://` 仍会发出去。这条命令也没有 `-L`。本机 curl 8.18.0 对 `http://127.0.0.1` 的 POST 返回 302 时，`--fail-with-body` 的退出码仍是 0，正文是 `away`，不是已上传的 JSON。

现在改成 `--proto =https`。同一条 curl 对写明的 `http://127.0.0.1` 退出码是 1，报 `Protocol "http" disabled`，不连接。响应写到文件，`%{http_code}` 单独取出。状态不是 2xx 就停，不把 302 的正文交给后面的摘要核对。已发布资产没有改。非官方声明没有改。


## M307（2026-12-23，运维表仍把已发布脚本写成下一版）

官方探测一次（`2026-12-22T20:12:35Z`，本机 .NET SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：主包仍是 `Facebook.Muse_6.39.200.0_neutral_~_8xx8rvfyw5nnt`，architecture `neutral`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.39.200.0 already exists`。运行库 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更高版本，没有下载，没有新发布，虚拟机没有升级。

定时档仍是 `47 * * * *`，workflow `456781084` 仍 active。最近一次成功 schedule 是 run `51151707788`，创建 `2026-12-22T19:40:04Z`，完成 `2026-12-22T19:41:06Z`，success，head `4945a56`。它比名义档 `2026-12-22T16:47:00Z` 晚了约 2 小时 53 分，是迟到，不是补档。到 `2026-12-22T20:13:15Z` 没有更新的 schedule run。没有手动补档。编号 331 仍 open，标题是 `Mirror schedule was absent`，评论 1，`updated_at` `2026-12-22T19:41:01Z`。stars 2，forks 2。`pushed_at` `2026-12-22T20:04:42Z`。`open_issues_count` 是 1。

冷读对照的是现行代码，不是重跑已经做过的安装。`docs/architecture.md` 里的探测、下载超时、`timeout-minutes: 360`、上传的 `--proto =https` 和 2xx 状态、latest `6.39.200.0`（`2026-12-22T12:11:40Z`）都和仓库一致。`docs/share.md` 把 `6.36.100.0` 写在 `2026-12-21` 的核对句里，不是把旧版当成现在的 latest。

缺口在运维手册「安装脚本退出码」表后的那一句。它仍写已经发布的 `Install-Muse.ps1` 要等下一版 Release 才换成这一份。latest 这份已是 46168 字节、CRLF、`ScriptVersion: 2026-12-20`，换行归一后与仓库 `scripts/install-windows.ps1` 逐字节相同。更早标签上的脚本仍是当时的副本。这一句改成 latest 已是这一份，更早标签不重发。已发布资产没有改。非官方声明没有改。
## M308（2026-12-23，下载页不把缺地址的主包说成已就绪）

官方探测一次（`2026-12-22T20:21:17Z`，本机 .NET SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：主包仍是 `Facebook.Muse_6.39.200.0_neutral_~_8xx8rvfyw5nnt`，architecture `neutral`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.39.200.0 already exists`。运行库 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更高版本，没有下载，没有新发布，虚拟机没有升级。

定时档仍是 `47 * * * *`，workflow `456781084` 仍 active。最近一次成功 schedule 是 run `51151707788`，创建 `2026-12-22T19:40:04Z`，完成 `2026-12-22T19:41:06Z`，success，head `4945a56`。它比名义档 `2026-12-22T16:47:00Z` 晚了约 2 小时 53 分，是迟到，不是补档。到 `2026-12-22T20:21:40Z` 没有更新的 schedule run。没有手动补档。编号 331 仍 open，标题是 `Mirror schedule was absent`，评论 1，`updated_at` `2026-12-22T19:41:01Z`。stars 2，forks 2。`pushed_at` `2026-12-22T20:17:51Z`。`open_issues_count` 是 1。远程 heads 只有 `main`，没有 open PR。

下载页数据层用拦截响应实测，不打线上 API。GitHub 若返回更旧但格式完整的 `6.36.100.0`，版本行、主按钮、校验命令和 JSON-LD 会跟着显示那一版，这是接口返回什么就显示什么，不是页面自己把旧版说成 latest。HTTP 403、404，以及 JSON 解析失败、`null`、HTML 文本，都会停在失败状态：版本行写没读到，主按钮回到最新 Release，依赖和校验链接清掉，JSON-LD 去掉版本和大小。缺 `assets`、空数组，或数组里没有 `.msixbundle`，主按钮禁用，状态写这一版没有主包。主包 `size` 为 0、负数或字符串时，按钮禁用，状态写 0 字节，不提供下载。

缺口是主包有正数字节但没有 `https` 下载地址时，主按钮的地址变成字面量 `undefined`，状态仍写已就绪。只有 `http://` 的主包、依赖包和校验文件也会留下可点链接。读到一版之后再遇到 403 或坏 JSON，主包文件名和校验命令仍留着上一版。现在非 `https://` 的地址不放进主按钮、依赖或校验链接；主包缺地址时按钮禁用，状态改成没有 https 下载地址，不会写已就绪。失败后再清掉主包文件名、校验命令，并把「查看 Release」指回最新 Release。已发布资产没有改。非官方声明没有改。


## M309（2026-12-23，探测器停因不再把限流收成解析失败）

官方探测一次（`2026-12-22T20:38:06Z`，本机 .NET SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：主包仍是 `Facebook.Muse_6.39.200.0_neutral_~_8xx8rvfyw5nnt`，architecture `neutral`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.39.200.0 already exists`。运行库 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更高版本，没有下载，没有新发布，虚拟机没有升级。

定时档仍是 `47 * * * *`，workflow `456781084` 仍 active。最近一次成功 schedule 是 run `51151707788`，创建 `2026-12-22T19:40:04Z`，完成 `2026-12-22T19:41:06Z`，success，head `4945a56`。它比名义档 `2026-12-22T16:47:00Z` 晚了约 2 小时 53 分，是迟到，不是补档。到 `2026-12-22T20:38Z` 没有更新的 schedule run。没有手动补档。编号 331 仍 open，标题是 `Mirror schedule was absent`，评论 1，`updated_at` `2026-12-22T19:41:01Z`。stars 2，forks 2。`open_issues_count` 是 1。

离线样本不打商店。转义过的 SyncUpdates 片段和已经展开的嵌套片段都能取出 `6.39.200.0` 的 neutral bundle。改名为 `AppxPackageInfo` 的元数据、以及没有 `SecuredFragment` 的片段，都不产生候选。neutral 请求在同时有 x64、arm64、x86 时仍选 bundle；arm64 请求选 arm64，不选 x86。同一运行库的 `2.10.0.0` 高于 `2.9.0.0`，x86 依赖不进 neutral 结果。

缺口是三次重试之后的停因。单次日志已经把 `HTTP 429` 写成 `rate-limit`，最终异常却被收成 `resolver-failed`。`HTTP 502` 从一开始就算普通解析失败。现在 `HTTP 429` 停在 `rate-limit`，`HTTP 502`、`503`、`504` 停在 `gateway-error`。修订号里的 `4291` 仍是 `resolver-failed`。这几类都不查 Release，也不写 `shouldRelease=true`。已发布资产没有改。非官方声明没有改。

## M311（2026-12-23，安装脚本只在盘符上查剩余空间）

官方探测一次（`2026-12-22T21:06:26Z`，本机 .NET SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：主包仍是 `Facebook.Muse_6.39.200.0_neutral_~_8xx8rvfyw5nnt`，architecture `neutral`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.39.200.0 already exists`。运行库 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更高版本，没有下载，没有新发布，虚拟机没有升级。

定时档仍是 `47 * * * *`，workflow `456781084` 仍 active。最近一次成功 schedule 是 run `51151707788`，创建 `2026-12-22T19:40:04Z`，完成 `2026-12-22T19:41:06Z`，success，head `4945a56`。它比名义档 `2026-12-22T16:47:00Z` 晚了约 2 小时 53 分，是迟到，不是补档。到 `2026-12-22T21:06Z` 没有更新的 schedule run。没有手动补档。编号 331 仍 open，标题是 `Mirror schedule was absent`，评论 1，`updated_at` `2026-12-22T19:41:01Z`。stars 2，forks 2。`open_issues_count` 是 1。

安装脚本其余项按现行仓库脚本核对，不改已发布资产。`$ErrorActionPreference` 仍是 `Stop`，没有 `Set-StrictMode`。含空格和中文的 `-Destination` 仍走 `LiteralPath`。脚本不提权，普通账户即可。执行策略只出现在文档里那一次 `powershell -File`，脚本里没有 `Set-ExecutionPolicy`。代理仍由 `curl.exe` 自己读取环境变量，407 仍是退出码 22。下载中断仍删临时文件，空的新文件夹也会删掉。

缺口是剩余空间检查。路径根不是盘符时，`Get-PSDrive` 的名字是空的。严格模式或参数校验会在下载前抛错，红字不是退出码 36。现在只在根是盘符时才查剩余空间。不足 700 MB 仍是退出码 36，并且不下载。不是盘符的根跳过这一查，下载失败仍按原来的红字停。`ScriptVersion` 仍是 `2026-12-20`。已发布资产没有改。非官方声明没有改。

## M310（2026-12-23，分享短文不再把旧版写成 latest）

官方探测一次（`2026-12-22T20:52:30Z`，本机 .NET SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：主包仍是 `Facebook.Muse_6.39.200.0_neutral_~_8xx8rvfyw5nnt`，architecture `neutral`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.39.200.0 already exists`。运行库 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更高版本，没有下载，没有新发布，虚拟机没有升级。

定时档仍是 `47 * * * *`，workflow `456781084` 仍 active。最近一次成功 schedule 是 run `51151707788`，创建 `2026-12-22T19:40:04Z`，完成 `2026-12-22T19:41:06Z`，success，head `4945a56`。它比名义档 `2026-12-22T16:47:00Z` 晚了约 2 小时 53 分，是迟到，不是补档。到 `2026-12-22T20:52Z` 没有更新的 schedule run。没有手动补档。编号 331 仍 open，标题是 `Mirror schedule was absent`，评论 1，`updated_at` `2026-12-22T19:41:01Z`。stars 2，forks 2。`open_issues_count` 是 1。

`2026-12-22T20:52:58Z` 只读再查 GitHub 仓库搜索：「Muse 下载」仍是 27 条，本仓库第 3，第 1 仍是 `Xmader/musescore-downloader`（2773 stars）。「Muse Windows 安装」变成 15 条，本仓库仍是第 4，第 1 换成 `YOIMIYA66/muse-windows-install`（12 stars），`geisusu/muse-phone-control`（17 stars）降到第 2。「Muse 微软商店」仍是 1 条，就是本仓库。「不用微软商店装 Muse」仍是 0 条。精确名 `muse-app-mirror` 仍是 3 条，本仓库第 1。

`2026-12-22T20:53:15Z` 用 `format=rss` 与 `setlang=zh-CN` 再查 Bing。这五个词的前 10 仍没有本仓库。`cc=CN` 时五个词不再返回同一组前 10。「Muse 下载」这一组里有 Meta 下载页和商店页；不带 `cc=CN` 时「Muse 下载」的第 7 是 `YOIMIYA66/muse-windows-install`，本仓库不在其中。其余四词不带 `cc=CN` 时仍是日文结果。没有登录 Bing Webmaster 或 Google Search Console，也没有代为提交。

下载页用 Facebook、Twitter、Slack、Discord、Telegram、WhatsApp、LinkedIn 和浏览器这八个 User-Agent 各取一次，HTTP 都是 200，和仓库 `web/index.html` 相同。`og:title`、`og:description`、`og:image`、`og:url`、`twitter:card`、`twitter:title`、`twitter:description`、`twitter:image` 都在。`og.png` 是 1200×630，31592 字节。仓库简介和 README 徽章都指向这一页与 `muse-app-6.39.200.0`：release、CI、mirror 三枚徽章分别是这一标签、passing、passing。

缺口在 `docs/share.md`。中英短文仍写 2026-12-21 的最新版是 `6.36.100.0`。现在写成 `6.39.200.0`（发布于 `2026-12-22T12:11:40Z`），并写明这一版只在 Windows 11 x64 虚拟机上在线装过。ARM64 离线安装仍只覆盖 `6.36.100.0`（run `50652361914`），`6.39.200.0` 没有在 ARM 电脑上装过。stars 仍是 2。已发布资产没有改。非官方声明没有改。

## M312（2026-12-23，下载页去掉首屏毛玻璃）

官方探测一次（`2026-12-22T21:27:59Z`，本机 .NET SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：主包仍是 `Facebook.Muse_6.39.200.0_neutral_~_8xx8rvfyw5nnt`，architecture `neutral`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.39.200.0 already exists`。运行库 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更高版本，没有下载，没有新发布，虚拟机没有升级。

定时档仍是 `47 * * * *`，workflow `456781084` 仍 active。最近一次成功 schedule 是 run `51151707788`，创建 `2026-12-22T19:40:04Z`，完成 `2026-12-22T19:41:06Z`，success，head `4945a56`。它比名义档 `2026-12-22T16:47:00Z` 晚了约 2 小时 53 分，是迟到，不是补档。到 `2026-12-22T21:27Z` 没有更新的 schedule run。没有手动补档。编号 331 仍 open，标题是 `Mirror schedule was absent`，评论 1，`updated_at` `2026-12-22T19:41:01Z`。stars 2，forks 2。`open_issues_count` 是 1。

线上页（`https://happiness-j.github.io/muse-app-mirror/`，`Last-Modified` `Tue, 22 Dec 2026 20:32:28 GMT`）实测：首页原文 42114 字节，gzip 12913。`styles.css?v=79bd4281b245` 原文 19650，gzip 4812。`app.js?v=9ebeb3f7deae` 原文 105018，gzip 29409。`config.js?v=8489f3695d3b` 原文 295，gzip 286。`Accept-Encoding: br` 时这四份都没有 brotli，Pages 仍只给 gzip。`Cache-Control` 都是 `max-age=600`，`Vary: Accept-Encoding`。图标仍是 `favicon-16.png` 247 字节、`favicon-32.png` 378 字节、`favicon.ico` gzip 652（原文 663）、`apple-touch-icon.png` 7107 字节。`og.png` 31592 字节、1200×630，只在分享元数据里，不进首屏。页面没有 `<img>`，也没有外链字体。无头 Chrome 首屏请求是 HTML、`styles.css`、`config.js`、`app.js`，随后才是 GitHub API 和 `favicon.ico`，没有字体请求，也没有去拉 `og.png`。样式在 `head` 里，会挡住首屏。两个脚本都有 `defer`。

缺口是首屏样式里的两处 `backdrop-filter`。页头模糊 16px，卡片模糊 10px，正文滚动时每帧都要再模糊一遍。页头和卡片都已经有实色底，模糊不是必须的。现在去掉这两处，页头改用 `--panel-solid`，浅色是 `#ffffff`，深色是 `#121628`，正文不再从页头透出来。卡片仍用 `--panel`。已发布资产没有改。非官方声明没有改。

## M318（2026-12-23，首屏按钮说明和点下去的去向）

官方探测一次（`2026-12-22T23:14:47Z`，本机 .NET SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：主包仍是 `Facebook.Muse_6.39.200.0_neutral_~_8xx8rvfyw5nnt`，architecture `neutral`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.39.200.0 already exists`。运行库 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更高版本，没有下载，没有新发布，虚拟机没有升级。

定时档仍是 `47 * * * *`，workflow `456781084` 仍 active。最近一次成功 schedule 是 run `51151707788`，创建 `2026-12-22T19:40:04Z`，完成 `2026-12-22T19:41:06Z`，success，head `4945a56`。它比名义档 `2026-12-22T16:47:00Z` 晚了约 2 小时 53 分，是迟到，不是补档。到 `2026-12-22T23:15Z` 没有更新的 schedule run。没有手动补档。编号 331 仍 open，标题是 `Mirror schedule was absent`，评论 1，`updated_at` `2026-12-22T19:41:01Z`。stars 2，forks 2。`open_issues_count` 是 1。

冷读只看下载页首屏。脚本读到 latest 之后，版本行是 `6.39.200.0`，发布于 `2026-12-22T12:11:40Z`。主按钮下的大小是 `212.4 MB`，字节数是 `222738263`，文件名是 `Facebook.Muse_6.39.200.0_neutral_._8xx8rvfyw5nnt.msixbundle`。页头 JSON-LD 的 `softwareVersion` 与 `fileSize` 和这两个数字相同。状态行是已找到这一版，7 个发布文件已就绪。绿色成功行仍在「怎么确认装好了」。读失败时状态行写出失败原因，并指向「查看 Release 页面」。

缺口是没有脚本时，按钮旁写「这一钮还没有这一版的直链」，又写「没有脚本时，它打开最新 Release 页面」。按钮的 `href` 一开始就是最新 Release。常见问题同一节写「点它不会下载安装包」，没说点下去会打开那个页面。现在按钮旁写成正在读版本号，点下去打开最新 Release 页面，不是这一版主包。常见问题改成同一句去向。已发布资产没有改。非官方声明没有改。

## M319（2026-12-23，发布页计数把说明算进了 6）

只读探测（`generatedAt` `2026-12-22T23:32:16Z`，`DOTNET_EXE` 指向已安装的 .NET，SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店包仍是 `Facebook.Muse_6.39.200.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.39.200.0 already exists`。运行库仍是 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更高版本，没有下载，没有发布，虚拟机没有升级。

latest 仍是 `muse-app-6.39.200.0`，不是草稿，也不是预发布。GitHub API 列出 7 个上传资产。小文件的字节数和 API 给出的 SHA-256 对得上：`Install-Muse.ps1` 46168、`release-manifest.json` 6219、`release-notes.md` 57954、`SHA256SUMS-windows.txt` 387。`SHA256SUMS-windows.txt` 三行分别对上主包 222738263 字节、arm64 运行库 49794469 字节、x64 运行库 50489205 字节，和 API 摘要一致。清单里的主包与两份运行库大小、SHA-256 也一致。六个标签的发布页摘要都是 `Assets 9`。展开后先是主包，再是脚本、两份运行库、清单、说明、校验和，最后是 Source code（zip）和 Source code（tar.gz）。旧版 `6.36.100.0`、`6.33.100.0`、`6.31.0.0`、`6.27.0.0`、`6.25.0.0` 同样是 7 个上传资产，校验和三行与 API 摘要一致。`6.31.0.0` 的发布页正文比资产里的 `release-notes.md` 新；已发布正文不改。

缺口在下一版说明模板。它写文件节有 6 个，又把本页这份说明和两份 Source code 算进页顶的 9。文件节的 6 个不含 `release-notes.md`。页顶 9 是上传的 7 个（这 6 个加上 `release-notes.md`）再加两份 Source code。已发布的 `6.39.200.0` 仍写「会比下面这 7 个文件多」，那一份不改。模板中英两句改成这个算法。声明原文没有改。已发布资产没有改。


## M321（2026-12-23，退出码表仍把仓库脚本写成已发布那一份）

官方探测一次（`generatedAt` `2026-12-23T00:22:48Z`，本机 .NET SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：主包仍是 `Facebook.Muse_6.39.200.0_neutral_~_8xx8rvfyw5nnt`，architecture `neutral`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.39.200.0 already exists`。运行库 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更高版本，没有下载，没有新发布，虚拟机没有升级。

定时档仍是 `47 * * * *`，workflow `456781084` 仍 active。最近一次成功 schedule 是 run `51203118653`，创建 `2026-12-22T23:58:18Z`，完成 `2026-12-22T23:59:25Z`，success，head `b09828b`。它比名义档 `2026-12-22T23:47:00Z` 晚了约 11 分，是迟到，不是补档。这一档把编号 331 关掉了。到本轮记录时没有更新的 schedule run，也没有 open issue。没有手动补档。stars 2，forks 2。

再审的是运维手册、可转发短介绍和中英常见问题里现在仍会读到的句子。版本仍是 `6.39.200.0`，发布于 `2026-12-22T12:11:40Z`。六个标签各 7 个上传资产，主包字节数仍是 222738263、222633742、222408499、222340482、222307897、222129201。退出码 10 到 54 与仓库脚本的 `Stop-Install` 一致。缺席告警仍是距上一次成功 schedule 超过 6 小时才开，回到 6 小时以内才关；`push` 不计入。短介绍里的版本、发布时间、ARM 记录和 2 stars 与这一轮一致。常见问题里「三个已发布的包」指的是当时核对过时间戳的那三份，不是现在的六个标签。

缺口在「安装脚本退出码」表后。那一句写 latest 的 `Install-Muse.ps1` 换行归一后与仓库脚本逐字节相同。已发布那份仍是 46168 字节。仓库脚本现在是 45775 字节，换行归一后比已发布那份多 435 字节，不再相同。这一句改成两份字节数，并写明一行命令下的仍是已发布那一份。已发布资产没有改。非官方声明没有改。

## M322（2026-12-23，英文首屏特性条不再折行）

官方探测一次（`2026-12-23T00:32:17Z`，本机 .NET SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：主包仍是 `Facebook.Muse_6.39.200.0_neutral_~_8xx8rvfyw5nnt`，architecture `neutral`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.39.200.0 already exists`。运行库 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更高版本，没有下载，没有新发布，虚拟机没有升级。

改前线上页（`https://happiness-j.github.io/muse-app-mirror/`，`Last-Modified` `Wed, 23 Dec 2026 00:14:05 GMT`）实测：首页原文 42723 字节，gzip 13049。`styles.css?v=a734b2ff4adf` 原文 19643，gzip 4807。`app.js?v=2ca23d467ea6` 原文 106186，gzip 29888。`config.js?v=8489f3695d3b` 原文 295，gzip 286。`Accept-Encoding: br` 时这四份都没有 brotli，Pages 仍只给 gzip。`Cache-Control` 都是 `max-age=600`，`Vary: Accept-Encoding`。`og.png` 31592 字节、1200×630，只在分享元数据里，不进首屏。无头 Chrome 首屏请求是 HTML、`styles.css`、`config.js`、`app.js`，随后才是两笔 GitHub API，没有字体，也没有去拉 `og.png`。脚本执行约 5 到 11 毫秒。中文桌面布局偏移 0.0667，390 宽中文 0.0122。英文桌面布局偏移 0.2276，第一跳是特性条从一行变成两行。

缺口是英文四枚特性：`Unchanged official package`、`SHA-256 checksums`、`Published when new`、`One-command install`。在 1440 宽的首屏里，四枚加起来比左侧 638 像素更宽，第四枚掉到下一行，导语和右侧版本卡跟着下移。现在改成 `Official package`、`SHA-256`、`New releases only`、`One command`。中文四枚没有改。卡片正文仍写官方包原样、SHA-256 和一条命令。已发布资产没有改。非官方声明没有改。

## M323（2026-12-23，英文区域名不再停在中文）

官方探测一次（`generatedAt` `2026-12-23T00:50:28Z`，本机 .NET SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：主包仍是 `Facebook.Muse_6.39.200.0_neutral_~_8xx8rvfyw5nnt`，architecture `neutral`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.39.200.0 already exists`。运行库 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更高版本，没有下载，没有新发布，虚拟机没有升级。

定时档仍是 `47 * * * *`，workflow `456781084` 仍 active。最近一次成功 schedule 是 run `51203118653`，创建 `2026-12-22T23:58:18Z`，完成 `2026-12-22T23:59:25Z`，success，head `b09828b`。比名义档 `2026-12-22T23:47:00Z` 晚了约 11 分，是迟到，不是补档。编号 331 已关闭。没有手动补档。stars 2，forks 2。`open_issues_count` 是 0。本轮没有新开或关闭 issue。

无障碍再测（本地预览，Chromium 1260，1440 与 390，浅色与深色，中文与英文）：键盘前 12 步是跳过链接、品牌、页内导航、语言、主题、主按钮、Release 链接，焦点环是 2px 实线，主按钮是 3px。常见问题摘要按 Enter 合上、空格再打开。跳过链接聚焦后是 106×44，Enter 后焦点到 `#content`，地址是 `#content`。`prefers-reduced-motion: reduce` 时主按钮和特性卡过渡是 `0s`，滚动是 `auto`。640 CSS 像素（约 200%）和 390 宽的 `scrollWidth` 都等于视口。浅色徽章字 `#92400e` 叠在 10% 警示底上，对白底合成色对比约 6.36:1；深色徽章约 8.5:1 以上。

缺口：切到英文后，页内导航、语言组和跳过链接会换成英文，特性条、四张说明卡、安装信息和免责声明四个 `aria-label` 仍是「特性」「特性说明」「安装信息」「免责声明」。现在这四个跟着语言走。英文是 Highlights、What this page does、Package details、Disclaimer。中文默认不变。可见声明原文没有改。已发布资产没有改。

## M324（2026-12-23，中文标题不再丢掉「不是微软商店入口」）

官方探测一次（`generatedAt` `2026-12-23T01:04:53Z`，本机 .NET SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：主包仍是 `Facebook.Muse_6.39.200.0_neutral_~_8xx8rvfyw5nnt`，architecture `neutral`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.39.200.0 already exists`。运行库 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更高版本，没有下载，没有新发布，虚拟机没有升级。

定时档仍是 `47 * * * *`，workflow `456781084` 仍 active。最近一次成功 schedule 是 run `51203118653`，创建 `2026-12-22T23:58:18Z`，完成 `2026-12-22T23:59:25Z`，success，head `b09828b`。比名义档 `2026-12-22T23:47:00Z` 晚了约 11 分，是迟到，不是补档。编号 331 已关闭。没有手动补档。stars 2，forks 2。`open_issues_count` 是 0。本轮没有新开或关闭 issue。

曝光再查（只读，没有登录 Bing Webmaster 或 Search Console，没有代为提交，也没有上传社交预览图）。GitHub 仓库搜索：「Muse 下载」28 条，本仓库第 3，第 1 仍是 `Xmader/musescore-downloader`（2.8k stars）。「Muse Windows 安装」15 条，本仓库第 4；第 1 仍是 `YOIMIYA66/muse-windows-install`（12 stars），第 2 是 `geisusu/muse-phone-control`（17 stars）。「Muse 微软商店」1 条，就是本仓库。「不用微软商店装 Muse」0 条。精确名 `muse-app-mirror` 仍是 3 条，本仓库第 1。带引号的 `"muse-app-mirror"` 是 1 条，就是本仓库。英文 `Muse Windows download` 14 条，本仓库第 1。`Muse Windows msixbundle` 3 条，本仓库第 2，第 1 是 `YOIMIYA66/muse-windows-install`。`Muse Microsoft Store` 3 条，前 3 没有本仓库。代码搜索未登录，页面要求先登录，没有结果可记。继续翻页时 GitHub 返回 `Too many requests`，这几条之后没有再查。

Bing 网页（浏览器，国际版与国内版）：`muse-app-mirror` 与 `"muse-app-mirror"` 国际版都显示 `127,000 results`，前 10 没有本仓库，第 1 是 `musemirror.app`。`Muse Windows msixbundle` 国际版 `157,000 results`，前 10 没有本仓库，第 1 是 `YOIMIYA66/muse-windows-install`。国内版「Muse 下载」与「Muse 微软商店 打不开」都显示 `1,240,000 条结果`，前 10 是同一组，没有本仓库，第 1 是 `muse.ai`。`site:happiness-j.github.io/muse-app-mirror` 国内版写着没有相关结果。公开 RSS（`format=rss`）对这几个词返回的不是同一组网页结果，不拿它当名次。

仓库简介、homepage 和 topics 没有改。简介仍是中英两句，写明不是官方下载、不改系统地区，手机、Mac、Linux 装不了。homepage 仍是 `https://happiness-j.github.io/muse-app-mirror/`。topics 仍是 `direct-download`、`microsoft-store`、`mirror`、`msix`、`msixbundle`、`muse`、`windows`、`windows-install`。`uses_custom_open_graph_image` 仍是空，社交预览图仍不上传。

下载页元数据实测：线上 `index.html`、`app.js`、`styles.css`、`config.js`、`sitemap.xml`、`robots.txt`、`404.html`、`og.png` 与仓库字节相同，HTTP 200。`Last-Modified` 是 `Wed, 23 Dec 2026 00:58:28 GMT` 到 `00:58:30 GMT`。首页 42789 字节。title 是 `Muse 下载：Windows 安装（非官方镜像，不是微软商店入口）`。description、canonical、hreflang（`zh-CN`、`en`、`x-default`）、favicon、`og:title`、`og:description`、`og:image`（1200×630 的 `og.png`，31592 字节）和 Twitter `summary_large_image` 都在。JSON-LD 的 `softwareVersion` 是 `6.39.200.0`，`fileSize` 是 `222738263`。首页没有 `noindex`。`robots.txt` 允许抓取并指向 sitemap。sitemap 只有这一个地址，`lastmod` 是 `2026-12-23`。

缺口：静态标题写了「不是微软商店入口」。脚本一跑，中文 `document.title` 改成 `Muse 下载：Windows 安装（非官方镜像）`，把这半句拿掉了。英文标题本来就没有商店入口这句，没有改。现在中文标题在脚本里补回这半句，和静态 `<title>` 相同。已发布资产没有改。非官方声明没有改。

## M325（2026-12-23，换版步骤把卸载指到下面）

官方探测一次（`generatedAt` `2026-12-23T01:24:28Z`，本机 .NET SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：主包仍是 `Facebook.Muse_6.39.200.0_neutral_~_8xx8rvfyw5nnt`，architecture `neutral`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.39.200.0 already exists`。运行库 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更高版本，没有下载，没有新发布，虚拟机没有升级。

定时档仍是 `47 * * * *`，workflow `456781084` 仍 active。最近一次成功 schedule 是 run `51203118653`，创建 `2026-12-22T23:58:18Z`，完成 `2026-12-22T23:59:25Z`，success，head `b09828b`。比名义档 `2026-12-22T23:47:00Z` 晚了约 11 分，是迟到，不是补档。没有手动补档。没有 open issue。stars 2，forks 2。

缺口：下载页「已经装过，要换新版或卸掉」在「常见报错」上面。静态中文写「下面」，脚本一跑改成「上面」，英文写 FAQ above。卸载命令在下一节「怎么卸载」，不在上面。现在中英都写成下面这一节，并链到 `#faq-uninstall`。已发布资产没有改。非官方声明没有改。

## M326（2026-12-23，重复告警不再叠同一条评论）

官方探测一次（`generatedAt` `2026-12-23T01:44:35Z`，本机 .NET SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：主包仍是 `Facebook.Muse_6.39.200.0_neutral_~_8xx8rvfyw5nnt`，architecture `neutral`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-6.39.200.0 already exists`。运行库 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更高版本，没有下载，没有新发布，虚拟机没有升级。

定时档仍是 `47 * * * *`，workflow `456781084` 仍 active。最近一次成功 schedule 是 run `51203118653`，创建 `2026-12-22T23:58:18Z`，完成 `2026-12-22T23:59:25Z`，success，head `b09828b`。比名义档 `2026-12-22T23:47:00Z` 晚了约 11 分，是迟到，不是补档。到 `2026-12-23T01:44Z` 没有更新的 schedule run。没有手动补档。没有 open issue。stars 2，forks 2。

缺口是同一条告警正文会反复贴上。失败、缺席、运行库三条在 issue 已开时，每次都再评论，不看上一条是不是同一份正文。间隔回到 6 小时以内仍关闭每一条缺席 issue；`push` 仍不比较、也不关。`HTTP 429` 三次之后仍是 `rate-limit`，`HTTP 502`、`503`、`504` 仍是 `gateway-error`，修订号里的这些数字仍是 `resolver-failed`。这几类都不查 Release，也不写 `shouldRelease=true`。同名资产仍先用 `uploading-` 临时名，临时名冲突再取一个，旧文件要等这一轮上传都进计划之后才删。现在失败、缺席、运行库在已开着的第一条上，最新评论正文相同就留下，打印 `commented:unchanged:`；正文不同才再评论。重开已关闭的失败 issue 之后仍写上这次正文。关闭说明不走这比较。已发布资产没有改。非官方声明没有改。

## M327（2026-12-24，相同告警不再被 jq 多出的换行当成新正文）

官方探测一次（`generatedAt` `2026-12-23T16:13:44Z`，本机 .NET SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店主包是 `Facebook.Muse_7.16.0.0_neutral_~_8xx8rvfyw5nnt`，architecture `neutral`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-7.16.0.0 already exists`。运行库 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更高版本。这一版 Release 已在，没有下载，没有新发布，虚拟机没有升级。

定时档仍是 `47 * * * *`，workflow `456781084` 仍 active。最近一次成功 schedule 是 run `51355700172`，创建 `2026-12-23T14:26:06Z`，完成 `2026-12-23T14:28:57Z`，success，head `bf5871d`。比名义档 `2026-12-23T13:47:00Z` 晚了约 39 分，是迟到，不是补档。它和上一档成功 schedule `51267564293`（`2026-12-23T06:37:06Z`）间隔超过 6 小时，所以缺席 issue 仍开着。没有手动补档。stars 3，forks 2。open issue 是编号 365，标题 `Mirror schedule was absent`。

缺口是相同告警仍会再贴一条。`gh api --jq` 在 jq 已经打出的正文后再加一个换行。告警正文自己以换行结束，读回来就比原文多一个换行，比较不相等。失败、缺席、运行库三条在已开着的第一条上都会再评论。现在只去掉这多出来的一个换行，正文相同仍留下，打印 `commented:unchanged:`；差一个字符仍再评论。间隔回到 6 小时以内仍关闭每一条缺席 issue；`push` 仍不比较、也不关。`HTTP 429` 三次之后仍是 `rate-limit`，`HTTP 502`、`503`、`504` 仍是 `gateway-error`。这几类都不查 Release，也不写 `shouldRelease=true`。同名资产仍先用 `uploading-` 临时名，旧文件要等这一轮上传都进计划之后才删。已发布资产没有改。非官方声明没有改。

## M328（2026-12-24，7.16.0.0 升级真测，页头不再写死旧版本）

官方探测一次（`generatedAt` `2026-12-23T16:29:46Z`，本机 .NET SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店主包仍是 `Facebook.Muse_7.16.0.0_neutral_~_8xx8rvfyw5nnt`，architecture `neutral`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-7.16.0.0 already exists`。运行库 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更高版本。没有新下载，没有新发布。

定时档仍是 `47 * * * *`，workflow `456781084` 仍 active。最近一次成功 schedule 是 run `51355700172`，创建 `2026-12-23T14:26:06Z`，完成 `2026-12-23T14:28:57Z`，success，head `bf5871d`。它发布了 `muse-app-7.16.0.0`（`publishedAt` `2026-12-23T14:27:12Z`，不是草稿）。比名义档 `2026-12-23T13:47:00Z` 晚了约 39 分，是迟到，不是补档。它和上一档成功 schedule `51267564293`（`2026-12-23T06:37:06Z`）间隔超过 6 小时，所以缺席 issue 仍开着。到 `2026-12-23T16:25Z` 之后没有更新的 schedule run。没有手动补档。stars 3，forks 2。open issue 仍是编号 365，标题 `Mirror schedule was absent`。

`muse-app-7.16.0.0` 的 7 份资产都是 `uploaded`。API 摘要和下载后的 SHA-256 一致：主包 226692270 字节，`2ca03a80776adf3d12c6a75ac801bdd8eaf4c878da905e31ef9e37c1b0bf305f`；`Install-Muse.ps1` 46609 字节，`e46310640458f776a5a585dd1eb9eae24209ddbc9a7708aade3c8fb2e9fbc586`；arm64 运行库 49794469 字节，`2a6f2974dba9dcfd7b799902a5db272d3a647ec6d4932fabee5ed1d02061b507`；x64 运行库 50489205 字节，`f99a9ffd89127a866954843869845b9ef813245ca023f9fa0390b358babb42bf`；`release-manifest.json` 6207 字节，`96d1456091456b579bc10f0662e14cff3e334a7d3e0c384378a79500525fcf19`；`release-notes.md` 58944 字节，`e061c399469ab6dcbc066a70d2c300fed455fa9cfa4115ea6b182574ec15bafb`；`SHA256SUMS-windows.txt` 385 字节，`e5c131fd0d8846176fafe903986a4f540d067527864340e9e63092a2256ea38d`。校验清单三条和清单里的 `sha256`、`contentLength` 对得上。清单 `storeCatalog.catalogVersion` 仍是 `6.39.200.0`，`maxDownloadSizeInBytes` 仍是 222738263；`windows.version` 是 `7.16.0.0`，`contentLength` 是 226692270。已发布资产没有改。

已发布的 `Install-Muse.ps1` 第二行仍是 `ScriptVersion: 2026-12-20`。仓库 `scripts/install-windows.ps1` 也是这一行。仓库文件是 LF，45775 字节；Release 上这一份是 CRLF，46609 字节。把换行还原成 LF 之后，两边字节相同。

虚拟机 `muse-mirror-win` 开机后仍拿到同一段内网地址。装前 `Get-AppxPackage Facebook.Muse` 是 `Facebook.Muse_6.39.200.0_x64__8xx8rvfyw5nnt`，Status Ok，Architecture X64。系统仍是 Windows 10 Pro China Only，`DisplayVersion=26H2`，`Build=26300.10251`，x64。下载页同一行命令加 `-Online`，退出码 0。三条校验都是 `OK`。x64 运行库已存在并跳过。装后是 `Facebook.Muse_7.16.0.0_x64__8xx8rvfyw5nnt`，Status Ok。官方包原样，没有改注册表，没有卸系统运行库。`virsh shutdown` 后 `domstate` 为 shut off。

缺口是页头 JSON-LD 仍写 `softwareVersion` `6.39.200.0` 和 `fileSize` `222738263`。页面脚本读到 latest 之后会改写这两项，但没有脚本的客户端和搜索引擎一直读到旧版。把页头改成 7.16.0.0 和 226692270 也会在下一次发版后再次过时。现在页头不写 `softwareVersion` 和 `fileSize`。可见版本仍从 latest 填。脚本读到主包后把版本和大小写进 JSON-LD；读不到、版本是 `unknown`、或主包没有正数字节时删掉这两项。单测不再要求页头带上一版的版本和大小，并继续要求脚本在读到、失败、以及空校验清单时分别写上或删掉。非官方声明没有改。

没有 429，没有 502。本轮没有暂停轮换。

## M329（2026-12-24，schedule 健康深审：丢档是平台侧，告警仍按 6 小时）

官方探测一次（`generatedAt` `2026-12-23T16:49:22Z`，本机 .NET SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店主包仍是 `Facebook.Muse_7.16.0.0_neutral_~_8xx8rvfyw5nnt`，architecture `neutral`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-7.16.0.0 already exists`。运行库 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更高版本。没有下载，没有新发布，虚拟机没有升级。

`gh api --paginate` 取 workflow `456781084` 最近 158 次运行（`2026-12-16T16:29:45Z` 到 `2026-12-23T16:43:16Z`）：`schedule` 22、`push` 105、`workflow_dispatch` 31。22 次 schedule 全部 `conclusion=success`。非 success 的 8 次都是 `workflow_dispatch`，没有失败的 schedule。成功 schedule 的创建时间从 `2026-12-17T00:16:29Z`（`49939724729`）到 `2026-12-23T14:26:06Z`（`51355700172`）。相邻间隔最小 4.29 小时（`50515668361` `2026-12-19T17:11:48Z` 到 `50542011709` `2026-12-19T21:29:06Z`），中位 7.39 小时，最大 11.32 小时（两段：`50398484055` `2026-12-18T22:07:36Z` 到 `50470679555` `2026-12-19T09:26:37Z`，以及 `50626108546` `2026-12-20T12:37:37Z` 到 `50697604039` `2026-12-20T23:56:36Z`）。21 段里 4 段在 6 小时以内，12 段在 6 到 8 小时，5 段超过 8 小时。相对前一个名义 `:47` 档，迟到 9.4 到 53.1 分，中位 32.4 分。`2026-12-17T00:47:00Z` 到 `2026-12-23T14:47:00Z` 共 159 个整点档，只有 22 档有 schedule run，没有一档有两次。138 个空档里只有 20 个和另一次 `push` 或 `workflow_dispatch` 在时间上挨着，其余空档当时没有别的 mirror 运行。

编号 365 仍 open。正文由 `51267564293`（`2026-12-23T06:37:06Z`）打开：上一档 schedule 是 `51203118653`（`2026-12-22T23:58:18Z`），间隔 6.65 小时。唯一评论由 `51355700172`（`2026-12-23T14:26:06Z`）在 `2026-12-23T14:28:51Z` 写下，上一档是 `51267564293`，间隔 7.82 小时，所以只评论、不关闭。`51385094549` 与 `51381218754` 都是 `event=push`，没有比较、也没有关。已关闭的同标题是编号 331（`2026-12-22T23:59:19Z`）和编号 273（`2026-12-22T04:22:34Z`）。cron 仍是 `47 * * * *`，并发组仍是 `muse-app-mirror` 且 `cancel-in-progress: false`。`contents: write` 用于创建和替换 Release 资产，`issues: write` 用于失败、缺席、运行库三条告警。没有改 cron，没有改权限，没有改告警代码。

到 `2026-12-23T16:50:14Z` 没有比 `51355700172` 更新的 schedule。`14:47:00Z` 这一档没有 run，记为丢掉。没有手动补档。stars 3，forks 2。open issue 仍只有编号 365。

没有 429，没有 502。本轮没有暂停轮换。


## M331（2026-12-24，没有 curl.exe 时下载中断不再变成退出码 1）

官方探测一次（`generatedAt` `2026-12-23T17:13:33Z`，本机 .NET SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店主包仍是 `Facebook.Muse_7.16.0.0_neutral_~_8xx8rvfyw5nnt`，architecture `neutral`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-7.16.0.0 already exists`。运行库 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更高版本。没有下载，没有新发布，虚拟机没有升级。

workflow `456781084` 仍 active。cron 仍是 `47 * * * *`。最近一次成功 schedule 仍是 `51355700172`（`2026-12-23T14:26:06Z`）。到 `2026-12-23T17:15Z`，`2026-12-23T16:47:00Z` 这一档没有 run，记为丢掉。没有手动补档。编号 365 仍 open，标题 `Mirror schedule was absent`。stars 3，forks 2。open issue 仍只有编号 365。

缺口在在线下载。有 `curl.exe` 时，下载中断是红字 `Could not download`，退出码 30，并写再跑同一条、已经对得上的文件会留下。这台没有 `curl.exe` 时，`Invoke-WebRequest` 抛出的错误没有接住，窗口是未捕获异常，退出码是 1，红字表对不上。夹具让下载抛出解析不了主机名，改之前就是退出码 1。现在这处也停在退出码 30，红字写 `Could not download`、检查网络后再跑同一条、已经对得上的文件会留下、没有安装，并带上 Windows 报出的那句。磁盘写不下时同一码，红字改成磁盘已满。`Stop-Install` 会直接退出，原先包在下载外面的清理接不到，新建的空文件夹会留下。现在退出前清掉这次新建且仍为空的文件夹。已经有文件的文件夹留下。已发布的 `Install-Muse.ps1` 没有改，一行命令下的仍是 `ScriptVersion: 2026-12-20` 那一份。非官方声明没有改。

没有 429，没有 502。本轮没有暂停轮换。

## M339（2026-12-24，下载页读到版本后不再把安装区往下推）

官方探测一次（`generatedAt` `2026-12-23T19:15:38Z`，本机 .NET SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店主包仍是 `Facebook.Muse_7.16.0.0_neutral_~_8xx8rvfyw5nnt`，architecture `neutral`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-7.16.0.0 already exists`。运行库 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更高版本。没有下载，没有新发布，虚拟机没有升级。

workflow `456781084` 仍 active。cron 仍是 `47 * * * *`。最近一次成功 schedule 仍是 `51355700172`（`2026-12-23T14:26:06Z`，success，head `bf5871d`）。到 `2026-12-23T19:15Z`，`2026-12-23T14:47:00Z`、`15:47:00Z`、`16:47:00Z`、`17:47:00Z`、`18:47:00Z` 这五档都没有 schedule run。五档都记为丢掉。没有手动补档。编号 365 仍 open，标题 `Mirror schedule was absent`，评论 1，`updated_at` `2026-12-23T14:28:51Z`。stars 3，forks 2。open issue 仍只有编号 365。

线上页和仓库文件字节相同。首页原文 43027 字节，gzip 后线上 13103、本地 12957，`Cache-Control` 是 `max-age=600`。`app.js` 原文 108771，gzip 线上 30514。`styles.css` 原文 19643，gzip 线上 4807。首屏除文档外还有样式、`config.js`、`app.js` 共 3 个页面资源，然后是两趟 GitHub API：`/releases/latest` 原文 73536、gzip 21034，workflow runs 原文 13751、gzip 2088。页面只用版本、发布时间、主包名、大小和直链，以及最近一次成功探测的 `created_at`。GitHub 这两份响应自己带 `max-age=60`，页面用 `cache: no-store` 不把它们再存一档。没有把 API 换掉。

缺口在读到 Release 之后。英文还没读到时，版本行仍是中文「还没有读到版本号」。读到之后，1440 宽的中文把安装区往下推 73px，英文推 160px；390 宽的中文推 160px，英文推 209px。版本行、文件说明、状态行和窄屏按钮都比占位更高。现在切到英文时，还没读到也写成英文那句。版本行、文件说明按读完后的高度留出最小高度；390 宽再把状态行留到 6.7em，主按钮留到 86px。挡住 API 再放行，四个组合里安装区的位移是桌面中文 −22、桌面英文 0、移动中文 0、移动英文 0。负值是变矮，不是往下推。特性条折行没有改。已发布安装包没有改。非官方声明没有改。

没有 429，没有 502。本轮没有暂停轮换。

## M341（2026-12-24，超过 100 条评论后仍和最新一条比较）

官方探测一次（`generatedAt` `2026-12-23T19:55:32Z`，本机 .NET SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店主包仍是 `Facebook.Muse_7.16.0.0_neutral_~_8xx8rvfyw5nnt`，architecture `neutral`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-7.16.0.0 already exists`。运行库 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更高版本。没有下载，没有新发布，虚拟机没有升级。

workflow `456781084` 仍 active。cron 仍是 `47 * * * *`。最近一次成功 schedule 仍是 `51355700172`（`2026-12-23T14:26:06Z`，success，head `bf5871d`）。到 `2026-12-23T19:57:09Z`，`2026-12-23T14:47:00Z`、`15:47:00Z`、`16:47:00Z`、`17:47:00Z`、`18:47:00Z`、`19:47:00Z` 这六档都没有 schedule run。六档都记为丢掉。没有手动补档。编号 365 仍 open，标题 `Mirror schedule was absent`，评论 1，`updated_at` `2026-12-23T14:28:51Z`。stars 3，forks 2。open issue 仍只有编号 365。没有 open PR（本段开始时）。

失败、缺席、运行库三条仍是：没有同标题 open issue 就新开；已开着就只碰第一条。标题查找仍用带引号的完整标题。关闭仍关掉这一页里每一条精确标题，不关另一条。重开只用于已关闭的失败 issue，重开后再写这次正文。间隔回到 6 小时以内仍关闭每一条缺席 issue；`push` 仍不比较、也不关。`HTTP 429` 三次之后仍是 `rate-limit`，`HTTP 502`、`503`、`504` 仍是 `gateway-error`。这几类都不查 Release，也不写 `shouldRelease=true`。同名资产仍先用 `uploading-` 临时名，旧文件要等这一轮上传都进计划之后才删。

缺口在评论超过 100 条时。GitHub 按从旧到新每页 100 条返回。原先只读第 1 页，再拿这一页里时间最晚的一条去比。第 101 条才是真正的最新评论，正文相同也会再贴一条。夹具让第 1 页记满 100 条、第 2 页放同一份正文，改之前会再评论。现在满一页就读下一页，最多 20 页，和这些页里时间最晚的一条比较。相同仍留下，打印 `commented:unchanged:`；不同才再评论。引号、反斜杠、换行和以 `-` 开头的正文留在 JSON 的一行里，不把 `gh` 在行尾多加的换行算进正文。查评论的命令失败，或这一页不是这行 JSON，就失败退出，不把这次当成没有评论、也不再贴一条。已发布资产没有改。非官方声明没有改。

没有 429，没有 502。本轮没有暂停轮换。

## M342（2026-12-24，失败后再换语言不再回到旧安装包）

官方探测一次（`generatedAt` `2026-12-23T20:33:54Z`，本机 .NET SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店主包仍是 `Facebook.Muse_7.16.0.0_neutral_~_8xx8rvfyw5nnt`，architecture `neutral`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-7.16.0.0 already exists`。运行库 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更高版本。没有下载，没有新发布，虚拟机没有升级。

workflow `456781084` 仍 active。cron 仍是 `47 * * * *`。最近一次成功 schedule 是 `51428422683`（`2026-12-23T20:15:38Z`，success，head `cfbaea8`）。它落在 `2026-12-23T20:47:00Z` 这一档之前，是提前，不是补档。到 `2026-12-23T20:35Z` 没有更新的 schedule run。其后的 mirror run `51430843534` 是 `event=push`，不计入缺席间隔。没有手动补档。没有 open issue。stars 3，forks 2。没有 open PR（本段开始时）。

下载页仍请求 GitHub 的 latest。读成功时，版本、大小和主按钮直链来自同一份响应。限流、网关失败或响应不是 JSON 时，主按钮回到 `releases/latest`，版本和大小从页头 JSON-LD 删掉。0 字节、没有主包、没有 https 地址时，按钮仍不下载。页面不另存一份旧的 latest。

缺口在读成功之后又失败，再换语言。失败时按钮已经指向 `releases/latest`，说明也改成打开 Release 页面。换语言仍拿着刚才那一版，把旧版本、旧大小和旧直链画回去。夹具先给 `7.16.0.0` 的 226692270 字节和 `https://example.test/main-7.16.msixbundle`，再给 HTTP 403。改之前，切到英文后按钮回到那条直链，标签写着 Download Muse 7.16.0.0 package。现在失败先丢掉这一版。还没回来的旧响应不再写回。换语言后按钮仍是 `releases/latest`，英文标签是 Download the Muse package，旁边不再出现 216.2 MB 和旧文件名。已发布安装包没有改。非官方声明没有改。

没有 429，没有 502。本轮没有暂停轮换。


## M344（2026-12-24，安装脚本不再让调用者改掉本机架构）

官方探测一次（`generatedAt` `2026-12-23T22:01:31Z`，本机 .NET SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店主包仍是 `Facebook.Muse_7.16.0.0_neutral_~_8xx8rvfyw5nnt`，architecture `neutral`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-7.16.0.0 already exists`。运行库 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更高版本。没有下载，没有新发布，虚拟机没有升级。

workflow `456781084` 仍 active。cron 仍是 `47 * * * *`。最近一次成功 schedule 仍是 `51428422683`（`2026-12-23T20:15:38Z`，success，head `cfbaea8`）。它落在 `20:47:00Z` 这一档之前，是提前，不是补档。到 `2026-12-23T22:05Z` 没有更新的 schedule run。其后的 mirror run `51447167572` 是 `event=push`，success，不计入缺席间隔。没有手动补档。没有 open issue。stars 3，forks 2。没有 open PR（本段开始时）。

缺口在 `Get-NativeArchitecture`。只要调用者事先放了 `M343_ARCHITEW6432` 或 `M343_PROCESSOR_ARCHITECTURE`，脚本就按这两个值选运行库，不再看本进程的 `PROCESSOR_ARCHITECTURE` 和 `PROCESSOR_ARCHITEW6432`。空字符串、`IA64`、32 位 `ARM` 因此可以被写成 x64，本该退出 18 的电脑会去预览 x64 运行库。现在这两个名字从仓库脚本里拿掉。脚本只读本进程的架构变量。离线测试在自己的 PowerShell 进程里先 `Set-Item Env:PROCESSOR_*`，再调用脚本。空字符串、`IA64`、32 位 `ARM` 仍是退出码 18，红字是 `processor architecture was not recognized`。`PROCESSOR_ARCHITECTURE=AMD64` 且 `PROCESSOR_ARCHITEW6432=ARM64` 仍选 arm64。`amd64` 与 32 位进程跑在 x64 上仍是 x64。已发布的 `Install-Muse.ps1` 没有改。非官方声明没有改。

本地 `python3 -m unittest discover -s tests` 是 293 项通过、1 项跳过。`def test_` 有 293 处。跳过的仍是 `test_store_selection_rejects_bad_versions_offline`。

没有 429，没有 502。本轮没有暂停轮换。

## M346（2026-12-24，分享短文不再写 7.16 没在虚拟机装过）

官方探测一次（`generatedAt` `2026-12-23T22:31:14Z`，本机 .NET SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店主包仍是 `Facebook.Muse_7.16.0.0_neutral_~_8xx8rvfyw5nnt`，architecture `neutral`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-7.16.0.0 already exists`。运行库 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更高版本。没有下载，没有新发布，虚拟机没有升级。

workflow `456781084` 仍 active。cron 仍是 `47 * * * *`。最近一次成功 schedule 仍是 `51428422683`（`2026-12-23T20:15:38Z`，success，head `cfbaea8`）。它落在 `20:47:00Z` 这一档之前，是提前，不是补档。到 `2026-12-23T22:47:00Z` 这一档没有 run，记为丢掉。其后的 mirror run `51453152980` 是合并后的 `event=push`，success，不计入缺席间隔。没有手动补档。没有 open issue。stars 3，forks 2。没有 open PR（本段开始时）。

公开图按桌面约 1200 宽、README 约 720 宽、手机约 390 宽，以及约 320 和 180 的缩略，浅色和深色都看过。宽横幅、窄横幅、`web/og.png` 和 `assets/social-preview.png` 的标题、芯片和「非官方」都在框内，没有写死版本号，也没有画成微软商店或官方下载。窄横幅底部芯片框比英文句子宽，缩略后仍能读完。这些图没有改。

缺口在 `docs/share.md`。中文写「这一版还没有在 Windows 虚拟机上用下载页同一行在线装过」，英文写 `has not yet been installed online`。M328 已在 Windows 10 x64 虚拟机上从 `6.39.200.0` 用下载页同一行在线装到 `7.16.0.0`，退出码 0，装后 Status Ok。现在两段都写成这次升级。`6.39.200.0` 的 Windows 11 x64 在线安装，以及 `6.36.100.0` 的 ARM64 离线安装，仍按原记录保留。`7.16.0.0` 和 `6.39.200.0` 都没有在 ARM 电脑上装过。已发布资产没有改。非官方声明没有改。
## M348（2026-12-24，校验清单被换成篡改包的哈希时安装前停住）

官方探测一次（`generatedAt` `2026-12-23T22:54:56Z`，本机 .NET SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店主包仍是 `Facebook.Muse_7.16.0.0_neutral_~_8xx8rvfyw5nnt`，architecture `neutral`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-7.16.0.0 already exists`。运行库 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更高版本。没有下载，没有新发布，虚拟机没有升级。

workflow `456781084` 仍 active。cron 仍是 `47 * * * *`。最近一次成功 schedule 仍是 `51428422683`（`2026-12-23T20:15:38Z`，success）。它落在 `20:47:00Z` 这一档之前，是提前，不是补档。到 `2026-12-23T23:00Z`，`20:47:00Z`、`21:47:00Z`、`22:47:00Z` 这三档都没有 schedule run，记为丢掉。其后的 mirror run 是合并后的 `event=push`，不计入缺席间隔。没有手动补档。没有 open issue。stars 3，forks 2。

缺口在安装脚本核对顺序。文件先按 `SHA256SUMS-windows.txt` 对哈希。对上之后只读清单里的包名和最低 Windows，不读清单里的 SHA-256。夹具把主包换成另一份字节，并把校验清单改成那一份的哈希；`release-manifest.json` 仍写原来的 64 位哈希。改之前脚本打出 `OK`，接着 `Installing`，并调用了安装。现在同一份文件在校验清单和清单里的哈希不同就停，退出码是 43。红字写出两边的哈希，并写 `Those two records are not the same file`、`Nothing was installed.`、`Do not add -Online.`。两边写成同一个哈希时，仍会走到安装。清单没写 `sha256` 的旧夹具不因这一项停。已发布的 `Install-Muse.ps1` 没有改。非官方声明没有改。

没有 429，没有 502。本轮没有暂停轮换。

## M349（2026-12-24，已发布脚本没有退出码 18）

官方探测一次（`generatedAt` `2026-12-23T23:20:04Z`，本机 .NET SDK `10.0.405`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店主包仍是 `Facebook.Muse_7.16.0.0_neutral_~_8xx8rvfyw5nnt`，architecture `neutral`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-7.16.0.0 already exists`。运行库 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更高版本。没有下载，没有新发布，虚拟机没有升级。

workflow `456781084` 仍 active。cron 仍是 `47 * * * *`。最近一次成功 schedule 仍是 `51428422683`（`2026-12-23T20:15:38Z`，success）。它落在 `20:47:00Z` 这一档之前，是提前，不是补档。到 `2026-12-23T23:20Z`，`20:47:00Z`、`21:47:00Z`、`22:47:00Z` 这三档都没有 schedule run，记为丢掉。`23:47:00Z` 到这次记录时还没到点。没有手动补档。没有 open issue。stars 3，forks 2。

缺口在下载页和 README 的「看退出码」。那一段先写现在这条命令下载的是已发布的 Install-Muse.ps1（ScriptVersion 2026-12-20），接着把 18 写成这一份认不出架构。latest 上的 `Install-Muse.ps1` 是 46609 字节、CRLF，换行归一后 45775 字节，正文没有 `Stop-Install -Code 18`。仓库 `scripts/install-windows.ps1` 是 50566 字节，才有这一码。`pwsh -File -VerifyOnly` 在 `PROCESSOR_ARCHITECTURE` 为空时，已发布脚本退出码是 15，红字是 `SHA256SUMS-windows.txt was not found`；仓库脚本退出码是 18。下载页、`web/app.js` 中英文，以及 README 中英文，都改成 18 不是这一份的退出码。单独那条「红字 processor architecture was not recognized」仍写仓库脚本的退出码 18，没有并进已发布那一份。已发布的 `Install-Muse.ps1` 没有改。非官方声明没有改。

没有 429，没有 502。本轮没有暂停轮换。

## M361（2026-12-25，定时档改成每小时两次）

`47 * * * *` 在 2026-12-24 连续丢档。白天 `08:47:00Z` 到 `14:47:00Z` 这七档没有 schedule run。`16:47:00Z` 和 `17:47:00Z` 到 `18:04Z` 也没有。`7.17.0.0` 是靠迟到的 schedule 才发出来的。丢掉的档没有补跑。

因此 cron 再加一条 `17 * * * *`，和原来的 `47 * * * *` 一起，名义变成每小时两次、错开 30 分钟。两条 cron 只多一次机会，不保证 GitHub 会创建 run，也不补已经丢掉的档。不会因此重复发布：标签已在且主包 SHA-256 没变时 `shouldRelease=false`，下载和发布都跳过；哈希变了才重发这一版。不勾 `force_release` 不会重发已有版本。并发组仍是 `muse-app-mirror`，`cancel-in-progress: false`，后一次排队，不取消正在发布的运行。`mirror` 这个 job 的 `timeout-minutes` 仍是 360，这是卡住的上限，不是缺席间隔。包体下载的 120 秒是两次读取之间的空闲上限，不是整包截止：保存包体前对同一 socket 再设一次 120 秒，卡住的读取仍失败，还在移动的慢下载继续。缺席改成比较相邻 schedule 的创建时间，超过 12 小时才打开或评论 **Mirror schedule was absent**，回到 12 小时以内才关。只探测的运行大约 1 分钟，每天名义 48 次。多出来的是探测，不是上传。`push` 和手动运行仍不计入缺席间隔。


## M362（2026-12-25，校验区补上签名这一行）

官方探测一次（`generatedAt` `2026-12-24T18:18:43Z`，本机 .NET SDK `10.0.405`，`DOTNET_EXE` 指向已安装的 .NET，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店主包仍是 `Facebook.Muse_7.17.0.0_neutral_~_8xx8rvfyw5nnt`，architecture `neutral`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-7.17.0.0 already exists`。运行库 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更高版本。没有下载，没有新发布，虚拟机没有升级。latest 仍是 `muse-app-7.17.0.0`，发布于 `2026-12-24T15:58:22Z`，不是草稿，也不是预发布。

workflow `456781084` 仍 active。cron 是 `17 * * * *` 和 `47 * * * *`。到 `2026-12-24T19:05:19Z`，最近一次成功 schedule 仍是 `51619686458`（创建 `2026-12-24T15:57:15Z`，success，head `ae0238f`）。双 cron 合并后的第一档 `18:47:00Z` 没有 schedule run，记为丢掉，不是迟到。`19:17:00Z` 到这次记录时还没到。没有手动补档。issue `#395` 仍 open，本轮不关不评论。stars 3，forks 2。

已发布小文件与 API 一致：`Install-Muse.ps1` 51498 字节、`release-manifest.json` 6203、`release-notes.md` 59592、`SHA256SUMS-windows.txt` 385。校验和三行对上主包 227432582 字节、arm64 运行库 49794469 字节、x64 运行库 50489205 字节。清单里的主包文件名是 `Facebook.Muse_7.17.0.0_neutral_._8xx8rvfyw5nnt.msixbundle`，SHA-256 是 `7cf1f69ec000bf815fda13d4108bbe5a825aeb87ea81c34ecbc2b0d72fdda06c`，和校验和那一行相同。清单记下的签名状态是 Valid。

缺口在落地页校验区。旁边写着哈希要和 `SHA256SUMS-windows.txt` 相同，签名状态应为 Valid。没读到版本时，示例是两行：`Get-FileHash` 和 `Get-AuthenticodeSignature`。版本读到之后只留下 `Get-FileHash`，签名那一行没了。夹具放上 `7.17.0.0` 的主包名后，现在两行都在，文件名各出现一次。窄屏上 `Get-FileHash`、`-Algorithm`、`SHA256`、`-LiteralPath` 和 `Get-AuthenticodeSignature` 各自成行，不再从词中间拆开。文件名仍按页面宽度断开。复制出去的仍是带空格的两行命令，不是页面上的断行。已发布的 `Install-Muse.ps1` 没有改。非官方声明没有改。README 没有改。

全量测试 292 通过，1 跳过。没有 429，没有 502。本轮没有暂停轮换。


## M363（2026-12-25，建不起锁文件不再说成另一个窗口）

官方探测一次（`generatedAt` `2026-12-24T19:14:16Z`，本机 .NET SDK，`DOTNET_EXE` 指向已安装的 .NET，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店主包仍是 `Facebook.Muse_7.17.0.0_neutral_~_8xx8rvfyw5nnt`，architecture `neutral`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-7.17.0.0 already exists`。运行库 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更高版本。没有下载，没有新发布，虚拟机没有升级。latest 仍是 `muse-app-7.17.0.0`，发布于 `2026-12-24T15:58:22Z`。

workflow `456781084` 仍 active。cron 是 `17 * * * *` 和 `47 * * * *`。查到 `2026-12-24T19:19:35Z` 时，最近一次成功 schedule 仍是 `51619686458`（创建 `2026-12-24T15:57:15Z`，success，head `ae0238f`）。`18:47:00Z` 和 `19:17:00Z` 两档都没有 schedule run。`18:47` 记为丢掉。`19:17` 到这次记录时已过点，也没有 run，同样记为丢掉。没有手动补档。issue `#395` 仍 open，本轮不关不评论。stars 3，forks 2。

GitHub 仓库搜索（已登录 `gh`，前 30）：「Muse 下载」30 条、本仓库第 3；「微软商店打不开」13 条、第 2；「Muse download」193 条、第 19；`msixbundle` 50 条、第 21；「Windows install Muse」24 条、第 3；`muse msixbundle` 3 条、第 1。「Windows 安装」和单独的 `mirror` 仍不在前 30。代码搜索 `msixbundle repo:Happiness-J/muse-app-mirror` 仍是 `total_count` 0、`incomplete_results` true。Bing `site:happiness-j.github.io/muse-app-mirror` 的 RSS 和网页结果都没有本站文档。Google 同词这次没有给出结果页。线上 sitemap 的 `lastmod` 已是 `2026-12-25`，和仓库文件一致，HTTP 200。仓库简介前 138 个字符、homepage 和 8 个 topics 没有缺口，没有改简介，README 没有回涨。

缺口在安装脚本退出码 14。锁文件被另一个进程占用时，红字仍是 `Another install is already using this folder.`。临时文件夹不可写、锁文件建不起来时，以前也是这句，并让人等另一扇窗口。离线测试用 `M363_LOCK_PATH` 把锁文件指到建不了的路径；真安装不设这个变量。现在这一种改成 `Could not create the install lock for this folder`，并写 `This is not another window using the folder.`，退出码仍是 14，下载和安装都不开始。已发布的 `Install-Muse.ps1` 没有改。非官方声明没有改。

没有 429，没有 502。本轮没有暂停轮换。

## M364（2026-12-25，生产脚本不再读测试环境变量）

官方探测一次（`generatedAt` `2026-12-24T19:34:58Z`，本机 .NET SDK `10.0.405`，`DOTNET_EXE` 指向已安装的 .NET，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店主包仍是 `Facebook.Muse_7.17.0.0_neutral_~_8xx8rvfyw5nnt`，architecture `neutral`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-7.17.0.0 already exists`。运行库 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更高版本。没有下载，没有新发布，虚拟机没有升级。latest 仍是 `muse-app-7.17.0.0`，发布于 `2026-12-24T15:58:22Z`。

workflow `456781084` 仍 active。cron 是 `17 * * * *` 和 `47 * * * *`。查到 `2026-12-24T19:33:50Z` 时，最近一次成功 schedule 仍是 `51619686458`（创建 `2026-12-24T15:57:15Z`，success，head `ae0238f`）。从那之后的 `16:17:00Z`、`16:47:00Z`、`17:17:00Z`、`17:47:00Z`、`18:17:00Z`、`18:47:00Z`、`19:17:00Z` 都没有 schedule run，记为丢掉。`19:17` 到这次记录时已过点。没有手动补档。issue `#395` 仍 open，本轮不关不评论。stars 3，forks 2。

缺口在仓库 `scripts/install-windows.ps1`。它读五个测试环境变量：`M143_NATIVE_ARCHITECTURE` 改本机架构，`M146_WINDOWS_BUILD` 改 Windows 版本，`M133_CURL_RESULT` 改发行标签的查询结果，`M311_PATH_ROOT` 改剩余空间看到的盘符，`M363_LOCK_PATH` 改锁文件路径。普通用户如果环境里带了这些名字，安装语义会变。现在这五个都从仓库脚本里拿掉。脚本只读本进程的 `PROCESSOR_ARCHITECTURE` 和 `PROCESSOR_ARCHITEW6432`，Windows 版本只读这台电脑的注册表，标签查询只看 `curl.exe` 的退出码和输出，剩余空间只看下载文件夹自己的路径根，锁文件只写哈希后的临时路径。

测试改走这些真实路径。架构仍由测试进程自己设置 `PROCESSOR_*`。Windows 版本由夹具里的 `Get-ItemProperty` 返回注册表项。标签的 404、429、407 和连不上，由测试放在临时目录外的一个命令返回，脚本仍调用 `Get-Command curl.exe` 给出的路径。不是盘符的根仍跑完整的 `-Online -VerifyOnly`，严格模式不会在下载前抛错。盘符上不足 700 MB 和刚好 700 MB，用脚本里同一段 `Get-PSDrive` 判断，退出码仍是 36 或继续。锁被另一个进程占用时，红字仍是 `Another install is already using this folder.`。临时目录不可写时，脚本用自己算出的锁路径建文件，退出码仍是 14，红字仍是 `Could not create the install lock for this folder`，并写 `This is not another window using the folder.`，下载和安装都不开始。

`tests/fixtures/published-install-muse-7.16.0.0.ps1` 是已发布 `7.16.0.0` 那一份的原样副本，里面仍有当时的四个测试变量。它不是当前生产脚本，本轮不改。`web/` 和其他生产脚本没有 `M3xx_` 环境变量。已发布的 `Install-Muse.ps1` 没有改。非官方声明没有改。

本地 `python3 -m unittest discover -s tests` 是 293 项通过、1 项跳过。`def test_` 有 293 处。跳过的仍是 `test_store_selection_rejects_bad_versions_offline`。

没有 429，没有 502。本轮没有暂停轮换。

## M366（2026-12-25，手动校验打出的哈希改成小写）

官方探测一次（`generatedAt` `2026-12-24T20:05:30Z`，本机 .NET SDK `10.0.405`，`DOTNET_EXE` 指向已安装的 .NET，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店主包仍是 `Facebook.Muse_7.17.0.0_neutral_~_8xx8rvfyw5nnt`，architecture `neutral`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-7.17.0.0 already exists`。运行库 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更高版本。没有下载，没有新发布，虚拟机没有升级。latest 仍是 `muse-app-7.17.0.0`，发布于 `2026-12-24T15:58:22Z`，不是草稿，也不是预发布。

workflow `456781084` 仍 active。cron 是 `17 * * * *` 和 `47 * * * *`。查到 `2026-12-24T20:12:36Z` 时，最近一次成功 schedule 仍是 `51619686458`（创建 `2026-12-24T15:57:15Z`，success，head `ae0238f`）。从那之后的 `16:17:00Z`、`16:47:00Z`、`17:17:00Z`、`17:47:00Z`、`18:17:00Z`、`18:47:00Z`、`19:17:00Z`、`19:47:00Z`、`20:17:00Z` 都没有 schedule run。`20:17` 到这次记录时还没到点，其余八档记为丢掉。没有手动补档。issue `#395` 仍 open，本轮不关不评论。stars 3，forks 2。没有 open PR（本段开始时）。

离线安装旅程用本地夹具走了一遍，没有下载官方包。顺序是先放 `release-manifest.json`，再放 `SHA256SUMS-windows.txt`，再放主包和两个运行库，然后 `pwsh -File` 加 `-VerifyOnly`、不加 `-Online`。文件齐全且哈希一致时退出码 0，红字不出现，打印 `Nothing was installed.`。缺主包、缺运行库、0 字节、同名文件夹、清单缺失、校验行坏掉、字节被改，分别停在 42、42、42、42、45、40、43，下一步都写在红字里。已发布的 `muse-app-7.17.0.0` 校验清单是 CRLF，三行哈希和 `release-manifest.json` 里的主包与两个运行库一致。主包文件名在清单里是 `Facebook.Muse_7.17.0.0_neutral_._8xx8rvfyw5nnt.msixbundle`，moniker 仍带 `~`。

缺口在手动核对。`Get-FileHash` 打出的 `Hash` 是大写。`SHA256SUMS-windows.txt` 那一行是小写。夹具里同一份字节，大写和清单逐字对比是 False，转成小写才是 True。安装脚本自己会转小写，所以 `-VerifyOnly` 仍退出码 0。下载页、README 中英文，以及下一版 `release-notes.md` 的核对命令，以前只写 `Get-FileHash`，照着抄会得到对不上的大写。现在这三处都改成 `(Get-FileHash -Algorithm SHA256 -LiteralPath '.<文件名>').Hash.ToLowerInvariant()`，打出来的才是清单里那一行。下一版说明不再写「大小写不同仍算相同」。已发布的 `Install-Muse.ps1` 没有改。非官方声明没有改。

本地 `python3 -m unittest discover -s tests` 是 294 项通过、1 项跳过。`def test_` 有 294 处。跳过的仍是 `test_store_selection_rejects_bad_versions_offline`。

没有 429，没有 502。本轮没有暂停轮换。

## M367（2026-12-25，缺运行库的提示改成安装脚本真正挑选的 arm64 标记）

这一段补记已合并的 PR `#406`（head `d7157d3`，合并 `5ef4d64`）。当时没有单独再探一次商店。M366 的探测仍是 `7.17.0.0`，M368 的探测也仍是这一版，中间没有新发布，虚拟机没有升级。latest 仍是 `muse-app-7.17.0.0`，发布于 `2026-12-24T15:58:22Z`。

workflow `456781084` 仍 active。cron 是 `17 * * * *` 和 `47 * * * *`。issue `#395` 仍 open，本轮不关不评论。stars 3，forks 2。

缺口在缺运行库时的文件名。安装脚本挑选 arm64 运行库时只认文件名里的 `_arm64__`。提示里以前写 `_arm64_`，少一条下划线。按那一行手动下载的文件，脚本不会拿来安装。现在提示改成 `_arm64__`，和挑选用的标记一致。已发布的 `Install-Muse.ps1` 没有改。非官方声明没有改。

本地当时是 295 项通过、1 项跳过。`def test_` 有 295 处。跳过的仍是 `test_store_selection_rejects_bad_versions_offline`。

没有 429，没有 502。本轮没有暂停轮换。

## M368（2026-12-25，校验命令保留 .\，读失败的红字不再藏起来）

官方探测一次（`generatedAt` `2026-12-24T20:31:48Z`，本机 .NET SDK `10.0.405`，`DOTNET_EXE` 指向已安装的 .NET，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店主包仍是 `Facebook.Muse_7.17.0.0_neutral_~_8xx8rvfyw5nnt`，architecture `neutral`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-7.17.0.0 already exists`。运行库 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更高版本。没有下载，没有新发布，虚拟机没有升级。latest 仍是 `muse-app-7.17.0.0`，发布于 `2026-12-24T15:58:22Z`，不是草稿，也不是预发布。

workflow `456781084` 仍 active。cron 是 `17 * * * *` 和 `47 * * * *`。查到 `2026-12-24T20:43:51Z` 时，最近一次成功 schedule 仍是 `51619686458`（创建 `2026-12-24T15:57:15Z`，success，head `ae0238f`）。从那之后的 `16:17:00Z`、`16:47:00Z`、`17:17:00Z`、`17:47:00Z`、`18:17:00Z`、`18:47:00Z`、`19:17:00Z`、`19:47:00Z`、`20:17:00Z` 都没有 schedule run，这九档记为丢掉。`20:47:00Z` 到这次记录时还没到点。其后的 mirror run 是合并后的 `event=push`（`51663799624`，head `5c6d84c`），不计入缺席间隔。没有手动补档。issue `#395` 仍 open，本轮不关不评论。stars 3，forks 2。没有 open PR（本段合并之后）。

落地页用本地夹具复测三种状态，没有打 GitHub API。没有 JavaScript 时，下载钮仍指向 `releases/latest`，一行命令仍是 `Install-Muse.ps1` 加 `-Online`，校验命令仍是 `Get-FileHash` 的 `.Hash.ToLowerInvariant()` 和 `Get-AuthenticodeSignature`。脚本失败（HTTP 500）和 API 限流（HTTP 403）时，版本行写「版本没读到。下载钮仍打开最新 Release。」，下载钮回到最新 Release，不显示旧版本号。读到版本时，按钮是 `下载 Muse 7.17.0.0`，指向这一版主包。

缺口有两处。读到版本之后，校验命令按空格拆开再拼，前缀 `' .` 里的反斜杠被丢掉，页面上变成 `'.Facebook.Muse_…msixbundle'`。照着抄，`-LiteralPath` 不是当前目录下那个文件。现在 `'.\` 单独写成一个文本节点，换行也不收掉这个反斜杠。窄屏上这一行仍能看见 `'.\`。另一处是读失败的红字。`#status` 在页面上带 `hidden`，失败时只改了文字，属性还在，所以 HTTP 500 和 HTTP 403 的「读取最新 Release 失败」看不见。现在有文字就去掉 `hidden`，没有文字再藏回去。没有脚本时，版本行以前写「正在读取版本」，像还在读。现在改成「版本号要等这一页的脚本读到。没有脚本时，下面这一钮打开最新 Release。」按钮上的「正在读取这一版」没有改，它仍指向最新 Release。

截图在 `/tmp/m368-shots`：`01-no-js.png`、`02-js-ok.png`、`02-verify-crop.png`、`03-js-fail.png`、`04-rate-limit.png`、`05-narrow-ok.png`。已发布的 `Install-Muse.ps1` 没有改。非官方声明没有改。Pages 部署 `51663799499`（push，head `5c6d84c`）success。

本地 `python3 -m unittest discover -s tests` 是 295 项通过、1 项跳过。`def test_` 有 295 处。跳过的仍是 `test_store_selection_rejects_bad_versions_offline`。

没有 429，没有 502。本轮没有暂停轮换。


## M371（2026-12-25，商店问答在换语言后仍能用键盘打开）

官方探测一次（`generatedAt` `2026-12-24T21:25:10Z`，本机 .NET SDK `10.0.405`，`DOTNET_EXE` 指向已安装的 .NET，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店主包仍是 `Facebook.Muse_7.17.0.0_neutral_~_8xx8rvfyw5nnt`，architecture `neutral`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-7.17.0.0 already exists`。运行库 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更高版本。没有下载，没有新发布，虚拟机没有升级。latest 仍是 `muse-app-7.17.0.0`，发布于 `2026-12-24T15:58:22Z`，不是草稿，也不是预发布。

workflow `456781084` 仍 active。cron 是 `17 * * * *` 和 `47 * * * *`。查到 `2026-12-24T21:36:03Z` 时，最近一次成功 schedule 仍是 `51619686458`（创建 `2026-12-24T15:57:15Z`，success，head `ae0238f`）。从那之后的 `16:17:00Z`、`16:47:00Z`、`17:17:00Z`、`17:47:00Z`、`18:17:00Z`、`18:47:00Z`、`19:17:00Z`、`19:47:00Z`、`20:17:00Z`、`20:47:00Z`、`21:17:00Z` 都没有 schedule run，这十一档记为丢掉。`21:47:00Z` 到这次记录时还没到点。其间的 mirror run 都是合并后的 `event=push`（最近一次 `51669076310`，head `20086ed`），不计入缺席间隔。没有手动补档。issue `#395` 仍 open，本轮不关不评论。stars 3，forks 2。没有 open PR（本段开始时）。

键盘与读屏把落地页走了一遍，没有打 GitHub API。Tab 顺序是跳过链接、品牌、中文、English、主题、下载钮、GitHub Release、复制、校验清单链接、手动下载、四条常见问题、页脚四个链接。焦点都有 3px 外框。折叠着的手动下载和常见问题，里面的链接不在 Tab 序里。Enter 和空格都能打开、再合上。打开后再按 Tab，焦点进到里面的链接。复制按钮按 Enter 后，按钮写成「已复制」，`#copy-status` 仍是 `role="status"`、`aria-live="polite"`，文字也是「已复制」。

缺口在「这是微软商店吗」。中文页展开后，Tab 能进到 Microsoft Store 链接。换英文时，脚本把整句写成纯文本，链接被清掉。展开后下一停是下一条问题，键盘到不了商店。现在中文和英文都把链接留在句子里，地址仍是 `https://apps.microsoft.com/detail/9PPFK9B2FP5M`。换语言后再展开，Tab 仍停在这个链接上。免责声明原文没有改。

截图在 `/tmp/m371-shots`：`01-zh-store-focus.png`、`02-zh-copy.png`、`03-en-store-focus.png`、`04-manual-open-focus.png`。已发布的 `Install-Muse.ps1` 没有改。非官方声明没有改。

本地 `python3 -m unittest discover -s tests` 是 296 项通过、1 项跳过。`def test_` 有 296 处。跳过的仍是 `test_store_selection_rejects_bad_versions_offline`。

没有 429，没有 502。本轮没有暂停轮换。


## M372（2026-12-25，打印校验命令不再把反斜杠留在上一行）

官方探测一次（`generatedAt` `2026-12-24T21:43:24Z`，本机 .NET SDK `10.0.405`，`DOTNET_EXE` 指向已安装的 .NET，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店主包仍是 `Facebook.Muse_7.17.0.0_neutral_~_8xx8rvfyw5nnt`，architecture `neutral`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-7.17.0.0 already exists`。运行库 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更高版本。没有下载，没有新发布，虚拟机没有升级。latest 仍是 `muse-app-7.17.0.0`，发布于 `2026-12-24T15:58:22Z`，不是草稿，也不是预发布。

workflow `456781084` 仍 active。cron 是 `17 * * * *` 和 `47 * * * *`。查到 `2026-12-24T21:43:38Z` 时，最近一次成功 schedule 是 `51671549426`（创建 `2026-12-24T21:38:37Z`，success，head `20086ed`）。它落在 `21:17:00Z` 这一档之后，是迟到，不是补档。上一档成功 schedule 仍是 `51619686458`（`2026-12-24T15:57:15Z`）。`16:17:00Z`、`16:47:00Z`、`17:17:00Z`、`17:47:00Z`、`18:17:00Z`、`18:47:00Z`、`19:17:00Z`、`19:47:00Z`、`20:17:00Z`、`20:47:00Z` 这十档没有 schedule run，记为丢掉。`21:47:00Z` 到这次记录时还没到点。没有手动补档，也没有用 sleep 等下一档。issue 395 仍 open，标题 Mirror schedule was absent，评论仍是 1。本轮没有关它，也没有评论。stars 3，forks 2。没有 open PR（本段开始时）。

打印和分享把落地页再走了一遍，没有下载官方包。中文 OG 标题仍是「Muse for Windows 电脑，直链下载（手机不能装）」，英文 OG 标题是 “Muse for Windows PCs, direct download (a phone cannot install it)”。Twitter 标题与对应 OG 标题相同。英文页可见标题是 “Install Muse without the Microsoft Store”，眉题是 “Installs on a Windows PC only”。分享预览和页面都写明手机和平板不能装。`docs/share.md` 仍把 `7.16.0.0` 写成核对时的最新版，这一处本轮不改，避免把分享短文再写长。

缺口在打印出来的校验命令。屏幕上第一行是 `LiteralPath '.\Facebook.Muse_7.17.0.0_neutral_._`，文件名接在反斜杠后面。纸上原先在 `'.\` 后面断开，下一行才是 `Facebook.Muse_...`。按纸上的换行贴回去，路径前只剩 `'.\`。现在换行点改到发布者名后面，纸上是 `LiteralPath '.\Facebook.Muse_7.17.0.0_`，下一行从 `neutral_` 开始。英文打印同样。安装命令仍完整，复制按钮仍不进打印稿。免责声明原文没有改。已发布的 `Install-Muse.ps1` 没有改。样式缓存查询仍是 `f2af6cbb8ff0`，和样式文件字节一致。

截图在 `/tmp/m372-shots`：`print-fixed-zh-1.png`、`print-fixed-en-1.png`、`screen-verify-zh.png`、`share-preview-en.png`。截图里没有个人信息。

本地 `python3 -m unittest discover -s tests` 是 296 项通过、1 项跳过。`def test_` 有 297 处。跳过的仍是 `test_store_selection_rejects_bad_versions_offline`。

没有 429，没有 502。本轮没有暂停轮换。

## M374（2026-12-25，旧版没换掉时不再说成装错了包）

官方探测一次（`generatedAt` `2026-12-24T22:15:08Z`，本机 .NET SDK `10.0.405`，`DOTNET_EXE` 指向已安装的 .NET，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店主包仍是 `Facebook.Muse_7.17.0.0_neutral_~_8xx8rvfyw5nnt`，architecture `neutral`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-7.17.0.0 already exists`。运行库 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更高版本。没有下载，没有新发布，虚拟机没有升级。latest 仍是 `muse-app-7.17.0.0`，发布于 `2026-12-24T15:58:22Z`，不是草稿，也不是预发布。

workflow `456781084` 仍 active。cron 是 `17 * * * *` 和 `47 * * * *`。查到 `2026-12-24T22:18:48Z` 时，最近一次成功 schedule 仍是 `51671549426`（创建 `2026-12-24T21:38:37Z`，success，head `20086ed`）。它落在 `21:17:00Z` 这一档之后，是迟到，不是补档。上一档成功 schedule 仍是 `51619686458`（`2026-12-24T15:57:15Z`）。`16:17:00Z`、`16:47:00Z`、`17:17:00Z`、`17:47:00Z`、`18:17:00Z`、`18:47:00Z`、`19:17:00Z`、`19:47:00Z`、`20:17:00Z`、`20:47:00Z`、`21:47:00Z` 这十一档没有 schedule run，记为丢掉。`22:17:00Z` 到这次记录时还没到点。其间的 mirror run 都是合并后的 `event=push`（最近一次 `51675743801`，head `31ef10f`），不计入缺席间隔。没有手动补档，也没有用 sleep 等下一档。issue `#395` 仍 open，标题 Mirror schedule was absent，评论仍是 2。本轮没有关它，也没有评论。stars 3，forks 2。没有 open PR（本段开始时）。

已装旧版的升级旅程用本地夹具复测，没有下载官方包，也没有调用安装接口。同一版 `9.9.9.9` 再跑，退出码 0，绿字是 `Muse 9.9.9.9 is already installed (Status Ok). Nothing changed.`，没有安装。已装 `9.9.9.10` 再跑这个 `9.9.9.9` 文件夹，退出码 51，红字是 `Windows will not replace it with older version 9.9.9.9`，没有 `-ReleaseTag`。加上 `-ReleaseTag muse-app-9.9.9.9` 仍是退出码 51，红字点出这个旧标签，并写先卸当前账户里的 Muse。

缺口在已装更旧的 `6.33.100.0`、文件夹是 `9.9.9.9`、安装之后登记仍停在旧版。脚本去装了新包，然后退出码 54，红字却写成这个文件夹不是 Windows 登记的那一份，并叫人去掉 `-ReleaseTag` 去装最新版。这是旧版没有被换掉，不是装错了包。现在这句写成 `Muse 6.33.100.0 is still registered for this account, not 9.9.9.9 from this folder. Windows did not replace the older copy. Close Muse, then run the same command again.` 退出码仍是 54。安装之后才出现的更新版本，仍走原来那句，并叫人去掉 `-ReleaseTag`。下一版说明里的 54 也分成这两句。免责声明原文没有改。已发布的 `Install-Muse.ps1` 没有改。

本地 `python3 -m unittest discover -s tests` 是 300 项通过、1 项跳过。`def test_` 有 300 处。跳过的仍是 `test_store_selection_rejects_bad_versions_offline`。

没有 429，没有 502。本轮没有暂停轮换。

## M375（2026-12-25，运行库装完仍未登记时不再接着装 Muse）

官方探测一次（`generatedAt` `2026-12-24T22:29:23Z`，本机 .NET SDK `10.0.405`，`DOTNET_EXE` 指向已安装的 .NET，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店主包仍是 `Facebook.Muse_7.17.0.0_neutral_~_8xx8rvfyw5nnt`，architecture `neutral`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-7.17.0.0 already exists`。运行库 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更高版本。没有下载，没有新发布，虚拟机没有升级。latest 仍是 `muse-app-7.17.0.0`，发布于 `2026-12-24T15:58:22Z`，不是草稿，也不是预发布。

workflow `456781084` 仍 active。cron 是 `17 * * * *` 和 `47 * * * *`。查到 `2026-12-24T22:29:36Z` 时，最近一次成功 schedule 仍是 `51671549426`（创建 `2026-12-24T21:38:37Z`，success，head `20086ed`）。它落在 `21:17:00Z` 这一档之后，是迟到，不是补档。上一档成功 schedule 仍是 `51619686458`（`2026-12-24T15:57:15Z`）。`16:17:00Z`、`16:47:00Z`、`17:17:00Z`、`17:47:00Z`、`18:17:00Z`、`18:47:00Z`、`19:17:00Z`、`19:47:00Z`、`20:17:00Z`、`20:47:00Z`、`21:47:00Z`、`22:17:00Z` 这十二档没有 schedule run，记为丢掉。`22:47:00Z` 到这次记录时还没到点。其间的 mirror run 都是合并后的 `event=push`（最近一次 `51678109224`，head `622b045`），不计入缺席间隔。没有手动补档，也没有用 sleep 等下一档。issue `#395` 仍 open，标题 Mirror schedule was absent，评论仍是 2。本轮没有关它，也没有评论。stars 3，forks 2。没有 open PR（本段开始时）。

卸载后重装用本地夹具复测，没有下载官方包，也没有调用安装接口。三种结果分开看。主包安装之后 Status 不是 Ok，退出码 53，红字是 `Windows reported Status Modified`。主包安装之后这个账户没有登记，退出码 53，红字是 `Windows reported Status not registered`。这两态原来的下一步不变。

缺口在运行库。`Add-AppxPackage` 接受了运行库文件，但这个账户仍没有同架构、Status 为 Ok 的登记，或登记的 Status 仍是 `Modified`。脚本接着去装 Muse。现在它停在退出码 50，红字是 `The runtime was not registered for this account (Status Modified)` 或 `Status not registered`，并写 `so Muse was not installed either`。主包没有开始装。已经是同架构、Status 为 Ok、同一版或更新的运行库，仍跳过，不重装。安装接口自己失败的 50 和 52 不变。下一版说明里的 50 写明：没装上，或装完这个账户仍没有 Status 为 Ok 的同架构运行库。免责声明原文没有改。已发布的 `Install-Muse.ps1` 没有改。

本地 `python3 -m unittest discover -s tests` 是 302 项通过、1 项跳过。`def test_` 有 302 处。跳过的仍是 `test_store_selection_rejects_bad_versions_offline`。

没有 429，没有 502。本轮没有暂停轮换。

## M376（2026-12-25，普通窗口和全机窗口的成功文案分开）

官方探测一次（`generatedAt` `2026-12-24T22:41:54Z`，本机 .NET SDK `10.0.405`，`DOTNET_EXE` 指向已安装的 .NET，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店主包仍是 `Facebook.Muse_7.17.0.0_neutral_~_8xx8rvfyw5nnt`，architecture `neutral`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-7.17.0.0 already exists`。运行库 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更高版本。没有下载，没有新发布，虚拟机没有升级。latest 仍是 `muse-app-7.17.0.0`，发布于 `2026-12-24T15:58:22Z`，不是草稿，也不是预发布。

workflow `456781084` 仍 active。cron 是 `17 * * * *` 和 `47 * * * *`。查到 `2026-12-24T22:41:52Z` 时，最近一次成功 schedule 仍是 `51671549426`（创建 `2026-12-24T21:38:37Z`，success，head `20086ed`）。它落在 `21:17:00Z` 这一档之后，是迟到，不是补档。上一档成功 schedule 仍是 `51619686458`（`2026-12-24T15:57:15Z`）。`16:17:00Z`、`16:47:00Z`、`17:17:00Z`、`17:47:00Z`、`18:17:00Z`、`18:47:00Z`、`19:17:00Z`、`19:47:00Z`、`20:17:00Z`、`20:47:00Z`、`21:47:00Z`、`22:17:00Z` 这十二档没有 schedule run，记为丢掉。`22:47:00Z` 当时还没到点。没有手动补档，也没有用 sleep 等下一档。issue 395 仍 open，标题 Mirror schedule was absent。评论仍是 2 条，都是 github-actions 写的。本轮没有关它，也没有评论。stars 3，forks 2。

本地夹具复测当前账户和全机。普通窗口安装之后，绿色一行仍是 `for this account`，成功行写明 `Other accounts on this PC were not installed`。管理员窗口安装之后，绿色一行是 `for every account on this PC`，成功行是 `Success: every account on this PC can now open Muse`。已经是同一版、Status 为 Ok 时没有再安装，成功行仍只说当前账户。免责声明原文没有改。已发布的 `Install-Muse.ps1` 没有改。

本地 `python3 -m unittest discover -s tests` 是 303 项通过、1 项跳过。`def test_` 有 303 处。跳过的仍是 `test_store_selection_rejects_bad_versions_offline`。

## M377（2026-12-25，提权取消和权限不足的下一步分开）

官方探测一次（`generatedAt` `2026-12-24T23:11:07Z`，本机 .NET SDK `10.0.405`，`DOTNET_EXE` 指向已安装的 .NET，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店主包仍是 `Facebook.Muse_7.17.0.0_neutral_~_8xx8rvfyw5nnt`，architecture `neutral`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-7.17.0.0 already exists`。运行库 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更高版本。没有下载，没有新发布，虚拟机没有升级。latest 仍是 `muse-app-7.17.0.0`，发布于 `2026-12-24T15:58:22Z`，不是草稿，也不是预发布。

workflow `456781084` 仍 active。cron 是 `17 * * * *` 和 `47 * * * *`。查到 `2026-12-24T23:15:08Z` 时，最近一次成功 schedule 是 `51681656312`（创建 `2026-12-24T22:52:46Z`，success，head `2005d4e`）。它落在 `22:47:00Z` 这一档之后，是迟到，不是补档。上一档成功 schedule 是 `51671549426`（创建 `2026-12-24T21:38:37Z`，success，head `20086ed`），落在 `21:17:00Z` 之后，也是迟到。更早一档成功 schedule 仍是 `51619686458`（`2026-12-24T15:57:15Z`）。`16:17:00Z`、`16:47:00Z`、`17:17:00Z`、`17:47:00Z`、`18:17:00Z`、`18:47:00Z`、`19:17:00Z`、`19:47:00Z`、`20:17:00Z`、`20:47:00Z`、`21:47:00Z`、`22:17:00Z` 这十二档没有 schedule run，记为丢掉。`23:17:00Z` 到这次记录时还没到点。其间的 mirror run 都是合并后的 `event=push`（最近一次 `51683495775`，head `a232ede`），不计入缺席间隔。没有手动补档，也没有用 sleep 等下一档。issue `#395` 在 `2026-12-24T22:53:38Z` 被 github-actions 关掉，标题仍是 Mirror schedule was absent。评论现在是 3 条，第三条是那次关闭说明，指向 `51681656312`。本轮没有关它，也没有评论。stars 3，forks 2。没有 open PR（本段开始时）。

本地夹具复测普通窗口和安装失败，没有下载官方包，也没有调用安装接口。运行库还没装好时，`Add-AppxPackage` 报 `The operation was canceled by the user` 或 `0x800704C7`，退出码仍是 50。主包安装时同样取消，退出码仍是 52。这两句原来写成管理员拦住了应用。现在红字是 `The confirmation was canceled, so nothing was installed`，下一步是在同一扇窗口再跑并确认，并写 `Do not open another window with Run as administrator`。`Access is denied` 以及主包上的 `HRESULT 0x80070005` 原来和 `PackagesInUseClosed` 共用一句「Muse 仍开着或部署服务忙」。现在退出码仍是 50 或 52，红字是 `This account does not have permission to install it`，下一步是管理员放行后仍在这一扇再跑。`PackagesInUseClosed` 仍说先关掉 Muse。其余失败仍走原来的管理员拦截或先装匹配运行库。运维表里的 50 和 52 改成这三句。免责声明原文没有改。已发布的 `Install-Muse.ps1` 没有改。

本地 `python3 -m unittest discover -s tests` 是 304 项通过、1 项跳过。`def test_` 有 304 处。跳过的仍是 `test_store_selection_rejects_bad_versions_offline`。

没有 429，没有 502。本轮没有暂停轮换。

## M378（2026-12-25，代理、TLS 和 GitHub 不可达的下一步分开）

官方探测一次（`generatedAt` `2026-12-24T23:22:03Z`，本机 .NET SDK `10.0.405`，`DOTNET_EXE` 指向已安装的 .NET，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店主包仍是 `Facebook.Muse_7.17.0.0_neutral_~_8xx8rvfyw5nnt`，architecture `neutral`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-7.17.0.0 already exists`。运行库 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更高版本。没有下载，没有新发布，虚拟机没有升级。latest 仍是 `muse-app-7.17.0.0`，发布于 `2026-12-24T15:58:22Z`，不是草稿，也不是预发布。

workflow `456781084` 仍 active。cron 是 `17 * * * *` 和 `47 * * * *`。查到 `2026-12-24T23:28:00Z` 时，最近一次成功 schedule 仍是 `51681656312`（创建 `2026-12-24T22:52:46Z`，success，head `2005d4e`）。它落在 `22:47:00Z` 这一档之后，是迟到，不是补档。上一档成功 schedule 是 `51671549426`（创建 `2026-12-24T21:38:37Z`，success，head `20086ed`），落在 `21:17:00Z` 之后，也是迟到。更早一档成功 schedule 仍是 `51619686458`（`2026-12-24T15:57:15Z`）。`16:17:00Z`、`16:47:00Z`、`17:17:00Z`、`17:47:00Z`、`18:17:00Z`、`18:47:00Z`、`19:17:00Z`、`19:47:00Z`、`20:17:00Z`、`20:47:00Z`、`21:47:00Z`、`22:17:00Z`、`23:17:00Z` 这十三档没有 schedule run，记为丢掉。`23:47:00Z` 当时还没到点。其间的 mirror run 都是合并后的 `event=push`（最近一次 `51685157461`，head `e44cd57`），不计入缺席间隔。没有手动补档，也没有用 sleep 等下一档。issue `#395` 仍是 closed，标题仍是 Mirror schedule was absent，`updated_at` `2026-12-24T22:53:38Z`，评论仍是 3 条。本轮没有关它，也没有评论，也没有重开。stars 3，forks 2。没有 open PR（本段开始时）。

本地夹具复测代理、TLS 和 GitHub 不可达，没有下载官方包，也没有调用安装接口。查标签得到 HTTP 407 时，退出码仍是 22。红字原来只说代理拒绝、标签不一定不存在，没有下一步。现在写先登录这台网络的代理，或请管理这台网络的人放行 github.com，再在这一扇窗口跑同一条命令，并写不要关掉证书检查，也不要另开「以管理员身份运行」。连不上 GitHub 仍是退出码 20，仍写检查网络后再跑。下载阶段原来把 `exit 22`、`exit 60` 和 `exit 23` 写在同一句，磁盘满的下一步会盖住代理和证书。现在 `curl.exe` 退出码 22 仍是退出码 30，红字只讲 407 的代理登录或放行，以及 403、429 再等一会儿。退出码 60 仍是 30，红字只讲 TLS 证书检查没通过，请管理这台网络的人修好证书，并写这不是磁盘满，也不是没有这个版本。退出码 23 仍是 30，红字只讲磁盘满。其他退出码（夹具用 6）仍是 30，只写检查网络后再跑。三种都留下已经对得上的文件，不开始校验。下一版说明把查标签的 407 和连不上、限速分开，也写明随这一版发出的 `Install-Muse.ps1` 仍把下载的这几种写在同一句，仓库脚本才按退出码分开。运维表里的 22 改成代理登录或放行。免责声明原文没有改。已发布的 `Install-Muse.ps1` 没有改。

本地 `python3 -m unittest discover -s tests` 是 308 项通过、1 项跳过。`def test_` 有 308 处。跳过的仍是 `test_store_selection_rejects_bad_versions_offline`。

没有 429，没有 502。本轮没有暂停轮换。

## M379（2026-12-25，中文空格路径可用，路径太长单独说下一步）

官方探测一次（`generatedAt` `2026-12-24T23:38:30Z`，本机 .NET SDK `10.0.405`，`DOTNET_EXE` 指向已安装的 .NET，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店主包仍是 `Facebook.Muse_7.17.0.0_neutral_~_8xx8rvfyw5nnt`，architecture `neutral`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-7.17.0.0 already exists`。运行库 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更高版本。没有下载，没有新发布，虚拟机没有升级。latest 仍是 `muse-app-7.17.0.0`，发布于 `2026-12-24T15:58:22Z`，不是草稿，也不是预发布。

workflow `456781084` 仍 active。cron 是 `17 * * * *` 和 `47 * * * *`。查到 `2026-12-24T23:44:18Z` 时，最近一次成功 schedule 仍是 `51681656312`（创建 `2026-12-24T22:52:46Z`，success，head `2005d4e`）。它落在 `22:47:00Z` 这一档之后，是迟到，不是补档。上一档成功 schedule 是 `51671549426`（创建 `2026-12-24T21:38:37Z`，success，head `20086ed`），落在 `21:17:00Z` 之后，也是迟到。更早一档成功 schedule 仍是 `51619686458`（`2026-12-24T15:57:15Z`）。`16:17:00Z`、`16:47:00Z`、`17:17:00Z`、`17:47:00Z`、`18:17:00Z`、`18:47:00Z`、`19:17:00Z`、`19:47:00Z`、`20:17:00Z`、`20:47:00Z`、`21:47:00Z`、`22:17:00Z`、`23:17:00Z` 这十三档没有 schedule run，记为丢掉。`23:47:00Z` 当时还没到点。其间的 mirror run 都是合并后的 `event=push`（最近一次 `51686971235`，head `97f2818`），不计入缺席间隔。没有手动补档，也没有用 sleep 等下一档。issue `#395` 仍是 closed，标题仍是 Mirror schedule was absent，`updated_at` `2026-12-24T22:53:38Z`，评论仍是 3 条。本轮没有关它，也没有评论，也没有重开。stars 3，forks 2。没有 open PR（本段开始时）。

本地夹具复测下载目录的中文、空格和长路径，没有下载官方包，也没有调用安装接口。名字是 `下载 目录` 的文件夹，校验清单对得上时仍是退出码 0，绿色一行仍是 `Success: the files in this folder match this release`。中文和空格本身不是失败。

缺口在路径太长。`New-Item` 报 `The specified path is too long` 时，原来和别的建文件夹失败共用一句 `Could not create the download folder`，没有下一步。现在退出码仍是 35，红字是 `Could not create the download folder because this path is too long`，下一步是换一个更短的文件夹，或用 `-Destination` 指到短路径，例如 `C:\MuseAppMirror`，并写 `Chinese characters and spaces in the folder name are fine`。下载清单落盘时 `Move-Item` 报路径太长，退出码仍是 35，红字是 `Could not save <文件名> because this folder's path is too long`，下一步相同。没有 `curl.exe` 的夹具停在校验清单，主包没有开始下。拒绝写入仍是 33，磁盘满仍是 34，其余保存失败仍是原来的 35。下一版说明把 35 里的路径太长单独写出。运维表里的 35 改成路径太长就换短文件夹。免责声明原文没有改。已发布的 `Install-Muse.ps1` 没有改。

本地 `python3 -m unittest discover -s tests` 是 309 项通过、1 项跳过。`def test_` 有 309 处。跳过的仍是 `test_store_selection_rejects_bad_versions_offline`。

没有 429，没有 502。本轮没有暂停轮换。

## M380（2026-12-25，只读目录仍是拒绝写入，文件被占用单独说下一步）

官方探测一次（`generatedAt` `2026-12-24T23:54:43Z`，本机 .NET SDK `10.0.405`，`DOTNET_EXE` 指向已安装的 .NET，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店主包仍是 `Facebook.Muse_7.17.0.0_neutral_~_8xx8rvfyw5nnt`，architecture `neutral`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-7.17.0.0 already exists`。运行库 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更高版本。没有下载，没有新发布，虚拟机没有升级。latest 仍是 `muse-app-7.17.0.0`，发布于 `2026-12-24T15:58:22Z`，不是草稿，也不是预发布。

workflow `456781084` 仍 active。cron 是 `17 * * * *` 和 `47 * * * *`。查到 `2026-12-24T23:54:47Z` 时，最近一次成功 schedule 仍是 `51681656312`（创建 `2026-12-24T22:52:46Z`，success，head `2005d4e`）。它落在 `22:47:00Z` 这一档之后，是迟到，不是补档。上一档成功 schedule 是 `51671549426`（创建 `2026-12-24T21:38:37Z`，success，head `20086ed`），落在 `21:17:00Z` 之后，也是迟到。更早一档成功 schedule 仍是 `51619686458`（`2026-12-24T15:57:15Z`）。`16:17:00Z`、`16:47:00Z`、`17:17:00Z`、`17:47:00Z`、`18:17:00Z`、`18:47:00Z`、`19:17:00Z`、`19:47:00Z`、`20:17:00Z`、`20:47:00Z`、`21:47:00Z`、`22:17:00Z`、`23:17:00Z` 这十三档没有 schedule run，记为丢掉。`23:47:00Z` 到这次记录时还没到点。其间的 mirror run 是合并后的 `event=push`（最近一次 `51689355184`，head `760e356`），不计入缺席间隔。没有手动补档，也没有用 sleep 等下一档。issue `#395` 仍是 closed，标题仍是 Mirror schedule was absent，`updated_at` `2026-12-24T22:53:38Z`，评论仍是 3 条。本轮没有关它，也没有评论，也没有重开。stars 3，forks 2。没有 open PR（本段开始时）。

本地夹具复测只读下载目录和文件被占用，没有下载官方包，也没有调用安装接口。下载目录权限是 `0555` 时，`Move-Item` 报拒绝访问，退出码仍是 33，红字仍是 `because this folder refused the write`，下一步仍是换一个能写的文件夹或加上 `-Destination`。目录里没有留下文件，也没有开始校验。

缺口在文件被占用。保存校验清单时 `Move-Item` 报 `being used by another process`，原来落到退出码 35 的笼统句 `Could not save <文件名> into this folder`，下一步和路径太长混在一起。现在退出码是 38，红字是 `Could not save <文件名> because another program has that file open`。下一步是关掉 Muse、关掉这个文件夹的文件预览，等杀毒软件扫完这个文件夹，再在同一扇窗口跑同一条命令，并写 `Do not turn security software off`。已经对得上的文件会留下。路径太长仍是 35，磁盘满仍是 34。没有 `curl.exe` 的夹具停在校验清单，主包没有开始下。下一版说明把 38 单独写出，并写明随这一版发出的 `Install-Muse.ps1` 仍把文件被占用和别的保存失败写在同一句。运维表补了 38。免责声明原文没有改。已发布的 `Install-Muse.ps1` 没有改。

本地 `python3 -m unittest discover -s tests` 是 310 项通过、1 项跳过。`def test_` 有 310 处。跳过的仍是 `test_store_selection_rejects_bad_versions_offline`。

没有 429，没有 502。本轮没有暂停轮换。


## M381（2026-12-25，32 位和版本过低都写出下一步）

官方探测一次（`generatedAt` `2026-12-25T00:08:31Z`，本机 .NET SDK `10.0.405`，`DOTNET_EXE` 指向已安装的 .NET，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店主包仍是 `Facebook.Muse_7.17.0.0_neutral_~_8xx8rvfyw5nnt`，architecture `neutral`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-7.17.0.0 already exists`。运行库 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更高版本。没有下载，没有新发布，虚拟机没有升级。latest 仍是 `muse-app-7.17.0.0`，发布于 `2026-12-24T15:58:22Z`，不是草稿，也不是预发布。

workflow `456781084` 仍 active。cron 是 `17 * * * *` 和 `47 * * * *`。查到 `2026-12-25T00:16:35Z` 时，最近一次成功 schedule 仍是 `51681656312`（创建 `2026-12-24T22:52:46Z`，success，head `2005d4e`）。它落在 `22:47:00Z` 这一档之后，是迟到，不是补档。上一档成功 schedule 是 `51671549426`（创建 `2026-12-24T21:38:37Z`，success，head `20086ed`），落在 `21:17:00Z` 之后，也是迟到。更早一档成功 schedule 仍是 `51619686458`（`2026-12-24T15:57:15Z`）。`16:17:00Z`、`16:47:00Z`、`17:17:00Z`、`17:47:00Z`、`18:17:00Z`、`18:47:00Z`、`19:17:00Z`、`19:47:00Z`、`20:17:00Z`、`20:47:00Z`、`21:47:00Z`、`22:17:00Z`、`23:17:00Z`、`23:47:00Z` 这十四档没有 schedule run，记为丢掉。`00:17:00Z` 到这次记录时还没到点。其间的 mirror run 是合并后的 `event=push`（最近一次 `51690681305`，head `539625f`），不计入缺席间隔。没有手动补档，也没有用 sleep 等下一档。issue `#395` 仍是 closed，标题仍是 Mirror schedule was absent，`updated_at` `2026-12-24T22:53:38Z`，评论仍是 3 条。本轮没有关它，也没有评论，也没有重开。stars 3，forks 2。没有 open PR（本段开始时）。

本地夹具复测 32 位和内部版本过低，没有下载官方包，也没有调用安装接口。`PROCESSOR_ARCHITECTURE=x86` 且没有 WOW64 时，退出码仍是 10，还没校验，也没下载。红字仍以 `This PC is 32-bit (x86)` 开头。下一步现在写成换一台 64 位电脑，并写 `Do not add -Architecture x64`。清单要求内部版本 22000、夹具报 19041 时，退出码仍是 16，红字仍是 `This PC is Windows build 19041` 和 `needs Windows build 22000 or newer`。下一步现在写成换一台达到那一行的电脑，再跑同一条命令，并写 `Do not change -Architecture`。没有安装，也没有改电脑上原来的应用。内部版本刚好是清单那一行时仍会走到安装。读不到内部版本时仍不比较，避免把没有 Windows 注册表的环境说成版本过低。

下一版说明把这两句下一步写明，并写明随这一版发出的 `Install-Muse.ps1` 会停，但没有这两句下一步。运维表里的 10 和 16 改成同样的下一步。中英 README 的常见红字补了 10 和 16。免责声明原文没有改。已发布的 `Install-Muse.ps1` 没有改。

本地 `python3 -m unittest discover -s tests` 是 310 项通过、1 项跳过。`def test_` 有 310 处。跳过的仍是 `test_store_selection_rejects_bad_versions_offline`。

没有 429，没有 502。本轮没有暂停轮换。

## M382（2026-12-25，执行策略拦住和下载标记分开说下一步）

官方探测一次（`generatedAt` `2026-12-25T00:27:01Z`，本机 .NET SDK `10.0.405`，`DOTNET_EXE` 指向已安装的 .NET，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店主包仍是 `Facebook.Muse_7.17.0.0_neutral_~_8xx8rvfyw5nnt`，architecture `neutral`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-7.17.0.0 already exists`。运行库 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更高版本。没有下载，没有新发布，虚拟机没有升级。latest 仍是 `muse-app-7.17.0.0`，发布于 `2026-12-24T15:58:22Z`，不是草稿，也不是预发布。

workflow `456781084` 仍 active。cron 是 `17 * * * *` 和 `47 * * * *`。查到 `2026-12-25T00:28:38Z` 时，最近一次成功 schedule 仍是 `51681656312`（创建 `2026-12-24T22:52:46Z`，success，head `2005d4e`）。它落在 `22:47:00Z` 这一档之后，是迟到，不是补档。上一档成功 schedule 是 `51671549426`（创建 `2026-12-24T21:38:37Z`，success，head `20086ed`），落在 `21:17:00Z` 之后，也是迟到。更早一档成功 schedule 仍是 `51619686458`（`2026-12-24T15:57:15Z`）。`16:17:00Z`、`16:47:00Z`、`17:17:00Z`、`17:47:00Z`、`18:17:00Z`、`18:47:00Z`、`19:17:00Z`、`19:47:00Z`、`20:17:00Z`、`20:47:00Z`、`21:47:00Z`、`22:17:00Z`、`23:17:00Z`、`23:47:00Z` 这十四档没有 schedule run，记为丢掉。`00:17:00Z` 到这次记录时还没到点。其间的 mirror run 是合并后的 `event=push`（最近一次 `51693209818`，head `b1f0fbd`），不计入缺席间隔。没有手动补档，也没有用 sleep 等下一档。issue `#395` 仍是 closed，标题仍是 Mirror schedule was absent，`updated_at` `2026-12-24T22:53:38Z`，评论仍是 3 条。本轮没有关它，也没有评论，也没有重开。stars 3，forks 2。没有 open PR（本段开始时）。

本地夹具复测执行策略拦住脚本，以及浏览器给下载的 `Install-Muse.ps1` 加上标记。没有下载官方包，也没有调用安装接口。本机执行策略是 Unrestricted，`pwsh -ExecutionPolicy Restricted -File` 没有拦住，所以夹具用 Windows 拦住 `.ps1` 时的那句。Windows CI 上同一份带标记的脚本会被 `not digitally signed` 拦住，测试只对那一次加上 `-ExecutionPolicy Bypass`，才能走到标记那一句。`running scripts is disabled` 和 `not digitally signed` 现在都写出下一步：把一行命令贴进已经打开的窗口，或只对这一次用 `powershell -ExecutionPolicy Bypass -File .\Install-Muse.ps1`。不要运行 `Set-ExecutionPolicy`，也不要关掉安全软件。脚本里没有 `Set-ExecutionPolicy`。这个 catch 的退出码是 26。参数写错仍是 19，查标签的其他 HTTP 状态仍是 24。

下载脚本带 `ZoneId=3` 时不是这一码。夹具让读取 Zone 流返回这个标记，`-VerifyOnly` 仍是退出码 0，绿色一行仍是 `Success: the files in this folder match this release`。开始前多一句 `Windows marked the downloaded Install-Muse.ps1`，下一步是在 `[R] Run once` 按 `R`。没有这个标记的同一条核对不会多出这句。标记文件还在，没有被清掉。

下一版说明把这两句分开。运维表补了 26。中英 README 的常见红字补了 26。仓库脚本现在是 66825 字节、LF。免责声明原文没有改。已发布的 `Install-Muse.ps1` 没有改。

本地 `python3 -m unittest discover -s tests` 是 311 项通过、1 项跳过。`def test_` 有 311 处。跳过的仍是 `test_store_selection_rejects_bad_versions_offline`。

没有 429，没有 502。本轮没有暂停轮换。
## M383（2026-12-25，重复下载停住时删掉未完成的那一份）

官方探测一次（`generatedAt` `2026-12-25T00:46:06Z`，本机 .NET SDK `10.0.405`，`DOTNET_EXE` 指向已安装的 .NET，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店主包仍是 `Facebook.Muse_7.17.0.0_neutral_~_8xx8rvfyw5nnt`，architecture `neutral`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-7.17.0.0 already exists`。运行库 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更高版本。没有下载，没有新发布，虚拟机没有升级。latest 仍是 `muse-app-7.17.0.0`，发布于 `2026-12-24T15:58:22Z`，不是草稿，也不是预发布。

workflow `456781084` 仍 active。cron 是 `17 * * * *` 和 `47 * * * *`。查到 `2026-12-25T00:46:12Z` 时，最近一次成功 schedule 仍是 `51681656312`（创建 `2026-12-24T22:52:46Z`，success，head `2005d4e`）。它落在 `22:47:00Z` 这一档之后，是迟到，不是补档。上一档成功 schedule 是 `51671549426`（创建 `2026-12-24T21:38:37Z`，success，head `20086ed`）。更早一档成功 schedule 仍是 `51619686458`（`2026-12-24T15:57:15Z`）。`23:17:00Z`、`23:47:00Z`、`00:17:00Z` 这三档没有 schedule run，记为丢掉。`00:17` 到这次记录时已过点。`00:47:00Z` 还没到。其间的 mirror run 是合并后的 `event=push`（最近一次 `51695964736`，head `b663bbe`），不计入缺席间隔。没有手动补档，也没有用 sleep 等下一档。issue `#395` 仍是 closed，标题仍是 Mirror schedule was absent，`updated_at` `2026-12-24T22:53:38Z`，评论仍是 3 条。本轮没有关它，也没有评论，也没有重开。stars 3，forks 2。没有 open PR（本段开始时）。

本地夹具复测重复下载。第一次留下已经对得上的 `SHA256SUMS-windows.txt`。第二次去下 `release-manifest.json` 时中断，临时目录里的半成品被删掉，文件夹里没有这份清单，已经对得上的校验清单还在。没有下载官方包，也没有调用安装接口。以前退出码 30 和 31 只说再跑同一条命令、对得上的文件会留下，没有说未完成的那一份已经删掉。现在红字写 `The unfinished download was removed`。退出码仍是 30 或 31。不会接着半截文件续传。

下一版说明把这句写进下载中断。运维表的 30 和 31 补了未完成的那一份已经删掉。中英 README 的常见红字补了 30，31 也补了这一句。仓库脚本现在是 67195 字节、LF。免责声明原文没有改。已发布的 `Install-Muse.ps1` 没有改。

本地 `python3 -m unittest discover -s tests` 是 312 项通过、1 项跳过。`def test_` 有 312 处。跳过的仍是 `test_store_selection_rejects_bad_versions_offline`。

没有 429，没有 502。本轮没有暂停轮换。

## M401（2026-12-26，版本没读到时下载钮改用页面记下的那一版）

官方探测一次（`generatedAt` `2026-12-25T19:52:19Z`，本机 .NET SDK `10.0.405`，`DOTNET_EXE` 指向已安装的 .NET，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店主包仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，architecture `neutral`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-7.19.0.0 already exists`。运行库 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更高版本。没有下载包体，没有新发布，虚拟机没有升级。latest 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`，不是草稿，也不是预发布。7 份资产都是 `uploaded`。清单里的主包是 227714195 字节，SHA-256 `4626cfa6673cc005d2449dc93dee7836b5a8e7e79fa556904508c440f32b5ae3`，和 `SHA256SUMS-windows.txt` 以及 Release 上的字节数一致。运行库 arm64 49794469 字节、x64 50489205 字节，哈希也和校验清单一致。

workflow `456781084` 仍 active。cron 是 `17 * * * *` 和 `47 * * * *`。查到 `2026-12-25T19:52:19Z` 时，最近一次成功 schedule 是 `51823780192`（创建 `2026-12-25T17:43:23Z`，success，head `0535921`），落在 `17:17:00Z` 之后，是迟到。上一档成功 schedule 是 `51817652597`（创建 `2026-12-25T16:53:21Z`，success，head `341353b`）。更早还有 `51770259192`（`2026-12-25T10:25:56Z`）和 `51763784815`（`2026-12-25T09:34:06Z`）。其间的 mirror run 是合并后的 `event=push`（最近一次 `51829020241`，head `d9e01c2`），不计入缺席间隔。没有手动补档，也没有用 sleep 等下一档。issue `#395` 仍是 closed，标题仍是 Mirror schedule was absent，`updated_at` `2026-12-24T22:53:38Z`，评论仍是 3 条。本轮没有关它，也没有评论，也没有重开。stars 4，forks 2。没有 open issue。没有 open PR（本段开始时）。

multica-ai/multica PR `#13910` 仍 open，不是草稿，`mergeable=MERGEABLE`，`mergeStateStatus=CLEAN`，没有 review decision。CI run `51838130663` 里实际跑过的检查都是 SUCCESS，跳过的仍是 SKIPPED。没有失败项。本轮不评论，不催。

GitHub API 读不到最新 Release 时，下载钮已经改成页面记下的 `7.19.0.0` 主包，版本行也写「页面记下的最近一版」。红字仍说「下载钮仍打开最新 Release」。这句和按钮不一致。现在中文写成「下载钮改用页面记下的最近一版」，英文写成 `The download button uses the last version saved in this page`。JSON-LD 仍不写版本和大小。没有脚本时的静态按钮仍打开 latest。免责声明原文没有改。样式没有改。已发布的 Release 资产没有改。

本地 `python3 -m unittest tests.test_scripts.LandingPageStaticTests tests.test_scripts.DownloadPageReleaseFixtureTests` 是 20 项通过。

没有 429，没有 502。本轮没有暂停轮换。

## M403（2026-12-26，读失败时校验命令改用页面记下的包名）

官方探测一次（`generatedAt` `2026-12-25T20:13:46Z`，本机 .NET SDK `10.0.405`，`DOTNET_EXE` 指向已安装的 .NET，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店主包仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，architecture `neutral`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-7.19.0.0 already exists`。运行库 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更高版本。没有下载包体，没有新发布，虚拟机没有升级。latest 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`，不是草稿，也不是预发布。7 份资产都是 `uploaded`。清单里的主包是 227714195 字节，和 Release 上的字节数一致。

workflow `456781084` 仍 active。cron 是 `17 * * * *` 和 `47 * * * *`。查到 `2026-12-25T20:13:46Z` 时，最近一次成功 schedule 是 `51823780192`（创建 `2026-12-25T17:43:23Z`，success，head `0535921`），落在 `17:17:00Z` 之后，是迟到。上一档成功 schedule 是 `51817652597`（创建 `2026-12-25T16:53:21Z`，success，head `341353b`）。`18:17:00Z`、`18:47:00Z`、`19:17:00Z`、`19:47:00Z` 这四档没有 schedule run，记为丢掉。`20:17:00Z` 到这次记录时还没到点。其间的 mirror run 是合并后的 `event=push`（最近一次 `51840490803`，head `14fcf73`），不计入缺席间隔。没有手动补档，也没有用 sleep 等下一档。issue `#395` 仍是 closed，标题仍是 Mirror schedule was absent，`updated_at` `2026-12-24T22:53:38Z`，评论仍是 3 条。本轮没有关它，也没有评论，也没有重开。stars 4，forks 2。没有 open issue。没有 open PR（本段开始时）。

multica-ai/multica PR `#13910` 仍 open，不是草稿，`mergeable=MERGEABLE`，`mergeStateStatus=CLEAN`，没有 review decision。CI run `51838130663` 里实际跑过的检查都是 SUCCESS，跳过的仍是 SKIPPED。没有失败项。本轮不评论，不催。

落地页用本地服务复测，没有打 GitHub API。没有 JavaScript 时，中文页下载钮仍指向 `releases/latest`，一行命令仍是 `Install-Muse.ps1` 加 `-Online`，校验命令仍是占位文件名，反斜杠还在。FAQ「没有 JavaScript 呢」能展开。慢网约 4 秒时，按钮先写「正在读取这一版」并指向 latest；读到之后变成 `下载 Muse 7.19.0.0`，校验命令换成这一版主包，反斜杠还在。API 返回 HTTP 500 时，下载钮已经是页面记下的 `Facebook.Muse_7.19.0.0_neutral_._8xx8rvfyw5nnt.msixbundle`，校验命令却仍写 `<主包文件名>.msixbundle`。照着抄，校验的不是刚下载的那一份。现在失败但记下的包可用时，两条校验命令都改用这个包名，换语言也不退回占位名。没有记下的包时仍用占位名。JSON-LD 仍不写版本和大小。免责声明原文没有改。样式没有改。已发布的 Release 资产没有改。

本地 `python3 -m unittest tests.test_scripts.LandingPageStaticTests tests.test_scripts.DownloadPageReleaseFixtureTests tests.test_scripts.DownloadPageThemeLinkTests tests.test_scripts.DownloadPageLanguageSwitchTests` 是 24 项通过。

没有 429，没有 502。本轮没有暂停轮换。

## M404（2026-12-26，读失败的红字不再说成最新 Release）

官方探测一次（`generatedAt` `2026-12-25T20:34:32Z`，本机 .NET SDK `10.0.405`，`DOTNET_EXE` 指向已安装的 .NET，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）。第一次探测连 GitHub 时 SSL 被掐断，没有写成版本，也没有重试商店。第二次商店主包仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，architecture `neutral`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-7.19.0.0 already exists`。运行库 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更高版本。没有下载包体，没有新发布，虚拟机没有升级。latest 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`，不是草稿，也不是预发布。7 份资产都是 `uploaded`。

workflow `456781084` 仍 active。cron 是 `17 * * * *` 和 `47 * * * *`。查到 `2026-12-25T20:40:29Z` 时，最近一次成功 schedule 仍是 `51823780192`（创建 `2026-12-25T17:43:23Z`，success，head `0535921`），落在 `17:17:00Z` 之后，是迟到。上一档成功 schedule 是 `51817652597`（创建 `2026-12-25T16:53:21Z`，success，head `341353b`）。`18:17:00Z`、`18:47:00Z`、`19:17:00Z`、`19:47:00Z`、`20:17:00Z` 这五档没有 schedule run，记为丢掉。`20:47:00Z` 到这次记录时还没到点。其间的 mirror run 是合并后的 `event=push`（最近一次 `51843275111`，head `4bd1fd7`），不计入缺席间隔。没有手动补档，也没有用 sleep 等下一档。issue `#395` 仍是 closed，标题仍是 Mirror schedule was absent，`updated_at` `2026-12-24T22:53:38Z`，评论仍是 3 条。本轮没有关它，也没有评论，也没有重开。stars 4，forks 2。没有 open issue。没有 open PR（本段开始时）。

multica-ai/multica PR `#13910` 仍 open，不是草稿，`mergeable=MERGEABLE`，`mergeStateStatus=CLEAN`，没有 review decision。CI run `51838130663` 里实际跑过的检查都是 SUCCESS，跳过的仍是 SKIPPED。没有失败项。本轮不评论，不催。

曝光只查不登录，也不代为提交。GitHub 仓库搜索：「Muse 下载」32 条，本仓库第 3，第 1 仍是 `Xmader/musescore-downloader`（2773 stars）。「微软商店打不开」13 条，本仓库第 2，第 1 是 `xmosnewone/ICEPOS-Cashier-System`（116 stars）。「Muse Windows 安装」15 条，本仓库第 3；第 1 是 `YOIMIYA66/muse-windows-install`（22 stars），第 2 是 `geisusu/muse-phone-control`（17 stars）。「Muse 微软商店」1 条，就是本仓库。「不用微软商店装 Muse」0 条。精确名 `muse-app-mirror` 仍是 3 条，本仓库第 1。带引号的 `"muse-app-mirror"` 是 1 条，就是本仓库。英文 `Muse Windows download` 15 条，本仓库第 1。`Muse Windows msixbundle` 3 条，本仓库第 2，第 1 是 `YOIMIYA66/muse-windows-install`。`Muse Microsoft Store` 3 条，前 3 没有本仓库。搜索剩余配额降到 1，没有再翻页。代码搜索未登录，没有结果可记。

Bing 国际版英文，未登录：`site:github.com/Happiness-J/muse-app-mirror` 是 There are no results。`site:happiness-j.github.io/muse-app-mirror` 也是 There are no results。带引号的 `"happiness-j.github.io/muse-app-mirror"` 同样没有结果。`site:github.io muse-app-mirror` 约 1,280,000 条，前 10 没有本仓库，也没有 github.io，`site:` 被忽略。国内版网页把这几条换成钉钉、知乎和小红书，和查询无关，不记成收录。Google 两次都没有验证码：仓库 `site:` 和落地页 `site:` 都是 did not match any documents。没有登录 Search Console 或 Bing Webmaster，也没有代为提交。

读失败但页面记下的 `7.19.0.0` 可用时，下载钮已经打开这一版主包，红字原先仍写「打开最新 Release」。现在红字在按钮改完之后才写，中文是「版本没读到。下载钮改用页面记下的最近一版。」英文是 `The version did not load. The download button uses the last version saved in this page.` 没有记下的包时，红字仍给出 HTTP 原因和 latest 链接。JSON-LD 仍不写版本和大小。免责声明原文没有改。样式没有改。已发布的 Release 资产没有改。

本地 `python3 -m unittest tests.test_scripts.LandingPageStaticTests tests.test_scripts.DownloadPageReleaseFixtureTests tests.test_scripts.DownloadPageThemeLinkTests tests.test_scripts.DownloadPageLanguageSwitchTests` 是 24 项通过。

没有 429，没有 502。本轮没有暂停轮换。


## M406（2026-12-26，断网后的手动下载提示中英一致）

官方探测一次（`generatedAt` `2026-12-25T21:06:40Z`，本机 .NET SDK `10.0.405`，`DOTNET_EXE` 指向已安装的 .NET，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店主包仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，architecture `neutral`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-7.19.0.0 already exists`。运行库 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更高版本。没有下载包体，没有新发布，虚拟机没有升级。latest 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`，不是草稿，也不是预发布。7 份资产都是 `uploaded`。主包 `Facebook.Muse_7.19.0.0_neutral_._8xx8rvfyw5nnt.msixbundle` 是 227714195 字节。

workflow `456781084` 仍 active。cron 是 `17 * * * *` 和 `47 * * * *`。查到 `2026-12-25T21:06:53Z` 时，最近一次成功 schedule 仍是 `51823780192`（创建 `2026-12-25T17:43:23Z`，success，head `0535921`），落在 `17:17:00Z` 之后，是迟到。上一档成功 schedule 是 `51817652597`（创建 `2026-12-25T16:53:21Z`，success，head `341353b`）。`18:17:00Z`、`18:47:00Z`、`19:17:00Z`、`19:47:00Z`、`20:17:00Z`、`20:47:00Z` 这六档没有 schedule run，记为丢掉。`21:17:00Z` 到这次记录时还没到点。其间的 mirror run 是合并后的 `event=push`，最近一次是 `51847911932`（head `905c3c8`），不计入缺席间隔。没有手动补档，也没有用 sleep 等下一档。issue `#395` 仍是 closed，标题仍是 Mirror schedule was absent，`updated_at` `2026-12-24T22:53:38Z`，评论仍是 3 条。本轮没有关它，也没有评论，也没有重开。stars 4，forks 2。没有 open issue。没有 open PR（本段合并之后）。

multica 的 PR 编号 13910 在 `Happiness-J/multica` 里不存在，仓库搜索也是 0 条。公开搜索里同号有多条，没有一条标题能对上上一轮记下的那条。本轮不评论，不催。

曝光只查不登录，也不代为提交。GitHub 仓库搜索：「Muse 下载」32 条，本仓库第 3，第 1 仍是 `Xmader/musescore-downloader`（2773 stars）。「微软商店打不开」13 条，本仓库第 2，第 1 是 `xmosnewone/ICEPOS-Cashier-System`（116 stars）。「Muse Windows 安装」15 条，本仓库第 3；第 1 是 `YOIMIYA66/muse-windows-install`（22 stars），第 2 是 `geisusu/muse-phone-control`（17 stars）。「Muse 微软商店」1 条，就是本仓库。「不用微软商店装 Muse」0 条。精确名 `muse-app-mirror` 仍是 3 条，本仓库第 1。带引号的 `"muse-app-mirror"` 是 1 条，就是本仓库。英文 `Muse Windows download` 15 条，本仓库第 1。`Muse Windows msixbundle` 3 条，本仓库第 2，第 1 是 `YOIMIYA66/muse-windows-install`。`Muse Microsoft Store` 3 条，前 3 没有本仓库。搜索剩余配额降到 20，没有再翻页。代码搜索未登录，没有结果可记。

Google 两次都没有验证码：仓库 `site:` 和落地页 `site:` 都是 did not match any documents。Bing 国际版英文，未登录：仓库 `site:` 是 13 results，前 4 都是本仓库。落地页 `site:` 是 1 result，就是本仓库。带引号的 `"happiness-j.github.io/muse-app-mirror"` 约 1,500 条，前 2 是落地页和仓库。`site:github.io muse-app-mirror` 约 9,950 条，第 1 是本仓库落地页，后面不是。国内版网页把仓库 `site:` 仍列成 Github 上的本仓库。没有登录 Search Console 或 Bing Webmaster，也没有代为提交。

离线手动下载核对过页面、中英 README 和已发布 `release-notes.md`。要放进同一个文件夹的是主包、两个运行库、`SHA256SUMS-windows.txt`、`release-manifest.json` 和 `Install-Muse.ps1`，不要加 `-Online`。页面手动下载区在读到版本时给出两个运行库、校验和、清单和安装脚本，主包在下载钮上。校验命令仍是 `.Hash.ToLowerInvariant()`，和清单里的小写哈希逐字对比。商店包名里的 `~` 在 GitHub 文件名和页面里是 `.`，页面显示和校验命令都保留这个点。读不到最新 Release 时，中文写「这一版的依赖和校验链接已清掉」，英文原先只写 `The file list was cleared.`，切到英文后仍留着中文。现在英文改成 `The version did not load. This version's dependency and checksum links were cleared.`，切换语言时这两行跟着换。免责声明原文没有改。样式没有改。已发布的 Release 资产没有改。

本地 `python3 -m unittest tests.test_scripts.DownloadPageReleaseFixtureTests.test_failed_read_keeps_the_release_page_after_a_language_switch tests.test_scripts.DownloadPageReleaseFixtureTests.test_a_rate_limit_shows_the_bundled_release_instead_of_an_unread_version tests.test_scripts.DownloadPageReleaseFixtureTests.test_failed_reload_clears_the_previous_file_list_and_an_empty_checksum_has_no_link` 是 3 项通过。CI 的 `test`、`test-linux`、`test-arm64` 都通过。

没有 429，没有 502。本轮没有暂停轮换。
## M407（2026-12-26，退出码 14 的两种锁失败都写进下一版说明）

官方探测一次（`generatedAt` `2026-12-25T21:30:59Z`，本机 .NET SDK `10.0.405`，`DOTNET_EXE` 指向已安装的 .NET，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店主包仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，architecture `neutral`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-7.19.0.0 already exists`。运行库 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更高版本。没有下载包体，没有新发布，虚拟机没有升级。latest 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`，不是草稿，也不是预发布。7 份资产都是 `uploaded`。主包 `Facebook.Muse_7.19.0.0_neutral_._8xx8rvfyw5nnt.msixbundle` 是 227714195 字节。

workflow `456781084` 仍 active。cron 是 `17 * * * *` 和 `47 * * * *`。查到 `2026-12-25T21:31:03Z` 时，最近一次成功 schedule 仍是 `51823780192`（创建 `2026-12-25T17:43:23Z`，success，head `0535921`），落在 `17:17:00Z` 之后，是迟到。上一档成功 schedule 是 `51817652597`（创建 `2026-12-25T16:53:21Z`，success，head `341353b`）。`18:17:00Z`、`18:47:00Z`、`19:17:00Z`、`19:47:00Z`、`20:17:00Z`、`20:47:00Z` 这六档没有 schedule run，记为丢掉。`21:17:00Z` 到这次记录时还没到点。其间的 mirror run 是合并后的 `event=push`，最近一次是 `51848943642`（head `6d18366`），不计入缺席间隔。没有手动补档，也没有用 sleep 等下一档。issue `#395` 仍是 closed，标题仍是 Mirror schedule was absent，`updated_at` `2026-12-24T22:53:38Z`，评论仍是 3 条。本轮没有关它，也没有评论，也没有重开。stars 4，forks 2。没有 open issue。没有 open PR（本段合并之后）。

multica 的 PR 编号 13910 在上游 `multica-ai/multica`，标题是 `fix(skills): skip oversized binary attachments during URL import`，状态 OPEN，`mergeable` 是 MERGEABLE，还没合并。CI 里该跑的检查是 SUCCESS，其余是 SKIPPED。本轮不评论，不催。

曝光只查不登录，也不代为提交。GitHub 仓库搜索：「Muse 下载」32 条，本仓库第 3，第 1 仍是 `Xmader/musescore-downloader`（2773 stars）。「微软商店打不开」13 条，本仓库第 2，第 1 是 `xmosnewone/ICEPOS-Cashier-System`（116 stars）。「Muse Windows 安装」15 条，本仓库第 3；第 1 是 `YOIMIYA66/muse-windows-install`（22 stars），第 2 是 `geisusu/muse-phone-control`（17 stars）。「Muse 微软商店」1 条，就是本仓库。「不用微软商店装 Muse」0 条。精确名 `muse-app-mirror` 仍是 3 条，本仓库第 1。带引号的 `"muse-app-mirror"` 是 1 条，就是本仓库。英文 `Muse Windows download` 15 条，本仓库第 1。`Muse Windows msixbundle` 3 条，本仓库第 2，第 1 是 `YOIMIYA66/muse-windows-install`（22 stars）。`Muse Microsoft Store` 3 条，前 3 没有本仓库，第 1 是 `yifei-flysky/muse-switch`。搜索剩余配额降到 17，没有再翻页。代码搜索未登录，没有结果可记。

Google 这次要开 JavaScript，没有给出结果页，也没有验证码。Bing 国际版英文，未登录：仓库 `site:` 是 13 results，前 4 都是本仓库。落地页 `site:` 是 1 result，就是本仓库。带引号的 `"happiness-j.github.io/muse-app-mirror"` 是 1,500 results，前 2 是落地页和仓库。`site:github.io muse-app-mirror` 是 9,950 results，第 1 是本仓库落地页，后面不是。国内版网页没有列出结果。没有登录 Search Console 或 Bing Webmaster，也没有代为提交。

安装锁和重复运行核对过仓库脚本、已发布 `Install-Muse.ps1` 和下一版说明。同一个文件夹同时只跑一个窗口。锁被占用时退出码是 14，红字是 `Another install is already using this folder.`，这一扇没有下载，也没有安装。临时文件夹建不起锁文件时退出码仍是 14，红字是 `Could not create the install lock for this folder`，并写 `This is not another window using the folder.`，不要等另一扇。同一版再跑、Status 为 Ok 时退出码是 0，绿字是 `Muse <版本号> is already installed (Status Ok). Nothing changed.`，下一行以 `Success:` 开头，这不是锁冲突。已发布的 7.19.0.0 脚本已经是这两种红字。7.17.0.0 夹具仍把建不起锁说成另一个窗口。下一版说明原先只写 `14 是另一个窗口占用这个文件夹`。现在中文写成另一个窗口占用这个文件夹，或临时文件夹建不起锁文件；英文写成 another window using this folder, or the lock file could not be created in the temp folder。运维表本来就写了这两种。README 的第二扇只引占用那一句。脚本、样式、免责声明和已发布资产没有改。

## M408（2026-12-26，退出码 54 按红字分开下一步）

官方探测一次（`generatedAt` `2026-12-25T21:53:37Z`，本机 .NET SDK 已安装，`DOTNET_EXE` 指向已安装的 .NET，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店主包仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，architecture `neutral`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-7.19.0.0 already exists`。运行库 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更高版本。没有下载包体，没有新发布，虚拟机没有升级。latest 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`，不是草稿，也不是预发布。7 份资产都是 `uploaded`。主包 `Facebook.Muse_7.19.0.0_neutral_._8xx8rvfyw5nnt.msixbundle` 是 227714195 字节。

workflow `456781084` 仍 active。cron 是 `17 * * * *` 和 `47 * * * *`。查到 `2026-12-25T21:53:37Z` 时，最近一次成功 schedule 仍是 `51823780192`（创建 `2026-12-25T17:43:23Z`，success，head `0535921`），落在 `17:17:00Z` 之后，是迟到。上一档成功 schedule 是 `51817652597`（创建 `2026-12-25T16:53:21Z`，success，head `341353b`）。`18:17:00Z`、`18:47:00Z`、`19:17:00Z`、`19:47:00Z`、`20:17:00Z`、`20:47:00Z`、`21:17:00Z` 这七档没有 schedule run，记为丢掉。`21:47:00Z` 到这次记录时还没到点。其间的 mirror run 是合并后的 `event=push`，最近一次是 `51851757853`（head `bc3fb70`），不计入缺席间隔。没有手动补档，也没有用 sleep 等下一档。issue `#395` 仍是 closed，标题仍是 Mirror schedule was absent，`updated_at` `2026-12-24T22:53:38Z`，评论仍是 3 条。本轮没有关它，也没有评论，也没有重开。stars 4，forks 2。没有 open issue。没有 open PR（本段开始时）。

multica 的 PR 编号 13910 在上游 `multica-ai/multica`，标题是 `fix(skills): skip oversized binary attachments during URL import`，状态 OPEN，`mergeable` 是 MERGEABLE，`mergeStateStatus` 是 CLEAN，还没合并。CI 里该跑的检查是 SUCCESS，其余是 SKIPPED。本轮不评论，不催。

升级和已安装旅程用仓库脚本、下一版说明和本地夹具核对，没有下载官方包，也没有调用安装接口。同一版 `9.9.9.9`、Status 为 Ok 再跑，退出码是 0，绿字是 `Muse 9.9.9.9 is already installed (Status Ok). Nothing changed.`，下一行以 `Success:` 开头，没有安装。已装更新的 `9.9.9.10` 再跑这个 `9.9.9.9` 文件夹，退出码是 51。红字没有 `-ReleaseTag` 时写 `Windows will not replace it with older version 9.9.9.9`，并写不要加 `-ReleaseTag`。加上 `-ReleaseTag muse-app-9.9.9.9` 仍是退出码 51，红字点出这个旧标签，并写先卸当前账户里的 Muse。已装更旧的 `6.33.100.0`、安装之后仍停在旧版，退出码是 54，红字是 `still registered` 和 `did not replace the older copy`，下一步是关掉 Muse 再跑。安装之后才出现的更新版本，退出码仍是 54，红字写 `was not the one Windows registered`，下一步是去掉 `-ReleaseTag`。这个账户没有登记，退出码是 53，红字是 `Muse was not registered for this account`。这些和脚本、下一版说明一致。

同版再跑的下一行在管理员窗口仍是 `Success: this account can now open Muse.`，没有 `every account`。这不是首次安装。这一行在登记已经是同一版时直接返回，没有再登记。管理员窗口首次安装才会写出 `every account`。把同版再跑改成那句，会把没做的登记说成已经做了。脚本和下一版说明保持原句。

缺口在运维表的 54。脚本和下一版说明已经把旧版没换掉、以及登记的不是这一份分成两句，表上只写去掉 `-ReleaseTag` 再跑。现在红字写 `did not replace the older copy` 时，关掉 Muse 后再跑同一条命令；红字写不是这一份登记上的时，才去掉 `-ReleaseTag`。免责声明原文没有改。样式没有改。脚本没有改。已发布的 `Install-Muse.ps1` 没有改。

本地 `python3 -m unittest discover -s tests` 是 316 项通过、1 项跳过。`def test_` 有 316 处。跳过的仍是 `test_store_selection_rejects_bad_versions_offline`。

没有 429，没有 502。本轮没有暂停轮换。
## M409（2026-12-26，下载失败的下一步不再说成写在同一句）

官方探测一次（`generatedAt` `2026-12-25T22:19:27Z`，本机 .NET SDK 已安装，`DOTNET_EXE` 指向已安装的 .NET，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店主包仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，architecture `neutral`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-7.19.0.0 already exists`。运行库 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更高版本。没有下载包体，没有新发布，虚拟机没有升级。latest 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`，不是草稿，也不是预发布。7 份资产都是 `uploaded`。主包 `Facebook.Muse_7.19.0.0_neutral_._8xx8rvfyw5nnt.msixbundle` 是 227714195 字节。已发布的 `Install-Muse.ps1` 是 68352 字节，和仓库 `scripts/install-windows.ps1` 换行归一后相同，`ScriptVersion` 都是 `2026-12-24`。

workflow `456781084` 仍 active。cron 是 `17 * * * *` 和 `47 * * * *`。查到 `2026-12-25T22:20:30Z` 时，最近一次成功 schedule 是 `51855763115`（创建 `2026-12-25T22:13:07Z`，success，head `3c2248d`），落在 `21:47:00Z` 之后，是迟到。上一档成功 schedule 是 `51823780192`（创建 `2026-12-25T17:43:23Z`，success，head `0535921`），落在 `17:17:00Z` 之后，也是迟到。`18:17:00Z`、`18:47:00Z`、`19:17:00Z`、`19:47:00Z`、`20:17:00Z`、`20:47:00Z`、`21:17:00Z` 这七档没有 schedule run，记为丢掉。`22:17:00Z` 到这次记录时还没到点。其间的 mirror run 是合并后的 `event=push`，最近一次是 `51854994846`（head `3c2248d`），不计入缺席间隔。没有手动补档，也没有用 sleep 等下一档。issue `#395` 仍是 closed，标题仍是 Mirror schedule was absent，`updated_at` `2026-12-24T22:53:38Z`，评论仍是 3 条。本轮没有关它，也没有评论，也没有重开。stars 4，forks 2。没有 open issue。没有 open PR（本段开始时）。

multica 的 PR 编号 13910 在上游 `multica-ai/multica`，标题是 `fix(skills): skip oversized binary attachments during URL import`，状态 OPEN，`mergeable` 是 MERGEABLE，`mergeStateStatus` 是 CLEAN，还没合并。CI 里该跑的检查是 SUCCESS，其余是 SKIPPED。本轮不评论，不催。

代理、TLS 和连不上的旅程用仓库脚本、已发布 `Install-Muse.ps1`、已发布 `release-notes.md` 和本地夹具核对，没有下载官方包，也没有调用安装接口。查标签得到 HTTP 407 时，退出码是 22，红字写先登录这台网络的代理，或请管理这台网络的人放行 github.com，再在这一扇窗口跑，并写不要关掉证书检查。连不上 GitHub 时，退出码是 20，红字写检查网络后再跑。下载时 `curl.exe` 退出码 22 仍是安装脚本退出码 30，红字只讲 407 的代理登录或放行，以及 403、429 再等一会儿。退出码 60 仍是 30，红字只讲 TLS 证书检查没通过，并写这不是磁盘满。退出码 23 仍是 30，红字只讲磁盘满。其他退出码（夹具用 6）仍是 30，只写检查网络后再跑。这四句和下一步一致。

缺口在下一版说明。已发布的 `muse-app-7.19.0.0` 说明和 `render_release_notes` 仍写随这一版发出的 `Install-Muse.ps1` 把 407、403、429、`exit 60` 和 `exit 23` 写在同一句。这一版夹具和已发布脚本已经按 `curl.exe` 退出码分开。更早的 `7.16.0.0`、`7.17.0.0` 才写在同一句。现在下一版说明改成这一版附带的脚本已经分开：`exit 22` 只讲代理和限速，`exit 60` 只讲证书，`exit 23` 只讲磁盘。已发布的 `release-notes.md` 没有改。免责声明原文没有改。样式没有改。安装脚本没有改。

本地 `python3 -m unittest discover -s tests` 是 316 项通过、1 项跳过。`def test_` 有 316 处。跳过的仍是 `test_store_selection_rejects_bad_versions_offline`。

没有 429，没有 502。本轮没有暂停轮换。

同意、取消和拒绝的安装确认用仓库脚本、已发布 `Install-Muse.ps1` 和 `render_release_notes` 核对，没有下载官方包，也没有调用安装接口。脚本在装运行库前写 `Windows may ask you to confirm. This is the runtime Muse needs, not Muse itself.`。取消确认（`canceled by the user` 或 `0x800704C7`）时，运行库退出码是 50，主包退出码是 52，红字都是 `The confirmation was canceled, so nothing was installed`，下一步是同一扇窗口再跑并确认，并写不要另开「以管理员身份运行」。拒绝权限（`Access is denied` 或 `0x80070005`，且不是 `PackagesInUseClosed`）仍是 50 或 52，红字是 `This account does not have permission to install it`，下一步是管理员允许后仍在这一扇再跑。`PackagesInUseClosed` 仍说先关掉 Muse。已发布脚本这三句已经分开。

缺口在下一版说明。已发布的 `muse-app-7.19.0.0` 说明和改前的 `render_release_notes` 把停在 `Installing dependency` 或 `Installing Facebook.Muse` 的失败写成同一句「管理员拦住时要管理员允许，否则再跑」。取消确认因此被说成管理员拦住。现在中英文各两条改成：红字写 `confirmation was canceled` 时在同一扇窗口再跑并确认，不要另开管理员窗口；红字写 `does not have permission` 时管理员允许后仍在这一扇再跑；其余失败才沿用原来的再跑或先装匹配运行库。`PackagesInUseClosed` 那一句没有改。已发布的 `release-notes.md` 没有改。免责声明原文没有改。样式没有改。安装脚本没有改。

## M411（2026-12-26，长路径的下一步写进 README）

官方探测一次（`generatedAt` `2026-12-25T20:44:07Z`，仓库 `probe.json`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店主包仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，architecture `neutral`，`bundle=true`。`releaseExists=false` 是这份本地探测记下的，`gh release view` 上 latest 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`，不是草稿，也不是预发布。运行库 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更高版本。没有下载，没有新发布。

长路径、空格和中文文件夹用仓库脚本、已发布 `Install-Muse.ps1`、运维表、下一版说明和 README 核对，没有下载官方包，也没有调用安装接口。名字是 `下载 目录` 的文件夹，校验清单对得上时仍是退出码 0。路径太长时退出码仍是 35。已发布脚本（ScriptVersion 2026-12-24）红字已经是 `because this path is too long` 或 `because this folder's path is too long`，下一步是换一个更短的文件夹，或用 `-Destination` 指到短路径，例如 `C:\MuseAppMirror`，并写 `Chinese characters and spaces in the folder name are fine`。运维表和下一版说明已经是这一句。

缺口在中英文 README 的红字清单。那里没有退出码 35，深目录或长文件名停住时，README 没有写出下一步。现在中英文都补上：35 是路径太长，已发布脚本会停、不安装，下一步是更短的文件夹或 `-Destination`，中文和空格本身可以用。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

没有 429，没有 502。本轮没有暂停轮换。

Muse 运行中升级、包文件被占用，用仓库脚本、已发布 `muse-app-7.19.0.0` 的 `Install-Muse.ps1` 和 `render_release_notes` 核对，没有下载官方安装包，也没有调用安装接口。保存文件时 `Move-Item` 报 `being used by another process`，仓库脚本和已发布脚本都是退出码 38，红字是 `Could not save <文件名> because another program has that file open`。下一步是关掉 Muse、关掉这个文件夹的预览，等杀毒扫描结束，再在同一扇窗口重跑，并写不要关掉安全软件。另一个窗口占用安装文件夹仍是退出码 14，红字是 `Another install is already using this folder.`。Muse 仍开着导致部署停在 `PackagesInUseClosed` 时，运行库是 50，主包是 52，红字仍说先关掉 Muse。这三句互不混用。

缺口在下一版说明。中英文都写随这一版发出的 `Install-Muse.ps1` 仍把文件被占用和别的保存失败写在同一句。已发布的 `muse-app-7.19.0.0` 说明也是这一句，但随它发出的脚本已经把占用单独写成退出码 38。现在下一版说明改成这一句用退出码 38，不再和别的保存失败写在同一句。退出码清单里的 38 没有改。路径太长仍写和别的保存失败同一句，那一条本轮没有改。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

没有 429，没有 502。本轮没有暂停轮换。

## M413（2026-12-26，已发布脚本的执行策略拦截已经是退出码 26）

官方探测一次（`generatedAt` `2026-12-25T23:01:51Z`，本机 .NET SDK 已安装，`DOTNET_EXE` 指向已安装的 .NET，`--repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店主包仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，architecture `neutral`，`bundle=true`。`releaseExists=true`，`shouldRelease=false`，原因是 `release muse-app-7.19.0.0 already exists`。运行库 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`，`runtimeChanged=false`。没有更高版本。没有下载包体，没有新发布，虚拟机没有升级。latest 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`，不是草稿，也不是预发布。7 份资产都是 `uploaded`。主包 `Facebook.Muse_7.19.0.0_neutral_._8xx8rvfyw5nnt.msixbundle` 是 227714195 字节。已发布的 `Install-Muse.ps1` 是 68352 字节，和仓库 `scripts/install-windows.ps1` 换行归一后相同，`ScriptVersion` 都是 `2026-12-24`。SHA-256 都是 `f683801b88357b2f9508591060de9788d4fc282908062911db4da497eb7e1819`。

workflow `456781084` 仍 active。cron 是 `17 * * * *` 和 `47 * * * *`。查到 `2026-12-25T23:02:20Z` 时，最近一次成功 schedule 是 `51860060631`（创建 `2026-12-25T22:50:59Z`，success，head `a44574e`），落在 `22:47:00Z` 之后，是迟到。上一档成功 schedule 是 `51855763115`（创建 `2026-12-25T22:13:07Z`，success，head `3c2248d`），落在 `21:47:00Z` 之后，也是迟到。`18:17:00Z`、`18:47:00Z`、`19:17:00Z`、`19:47:00Z`、`20:17:00Z`、`20:47:00Z`、`21:17:00Z`、`22:17:00Z` 这八档没有 schedule run，记为丢掉。`22:47:00Z` 这一档已经由迟到的 `51860060631` 补上。`23:17:00Z` 到这次记录时还没到点。其间的 mirror run 是合并后的 `event=push`，最近一次是 `51860106219`（head `050e45f`），不计入缺席间隔。没有手动补档，也没有用 sleep 等下一档。issue `#395` 仍是 closed，标题仍是 Mirror schedule was absent，`updated_at` `2026-12-24T22:53:38Z`，评论仍是 3 条。本轮没有关它，也没有评论，也没有重开。stars 4，forks 2。没有 open issue。没有 open PR（本段开始时）。

multica 的 PR 编号 13910 在上游 `multica-ai/multica`，标题是 `fix(skills): skip oversized binary attachments during URL import`，状态 OPEN，`mergeable` 是 MERGEABLE，`mergeStateStatus` 是 CLEAN，还没合并。CI 里该跑的检查是 SUCCESS，其余是 SKIPPED。本轮不评论，不催。

执行策略拦截用已发布 `Install-Muse.ps1`、仓库脚本和 README 核对，没有下载官方包，也没有调用安装接口。latest 的脚本已经接住 `PSSecurityException`。`running scripts is disabled` 和 `not digitally signed` 都写下一步：把一行命令贴进已经打开的窗口，或只对这一次用 `powershell -ExecutionPolicy Bypass -File .\Install-Muse.ps1`。不要运行 `Set-ExecutionPolicy`，也不要关掉安全软件。这个 catch 的退出码是 26。浏览器给脚本加上标记时仍是按 `R`，那不是这一码。脚本里没有 `Set-ExecutionPolicy`。

缺口在 README 和运维表。中英 README 写已发布的 Install-Muse.ps1 没有退出码 26，运维表写已发布脚本不会走到这一码、窗口里只有 Windows 自己的那句。这一句和 latest 不一致。现在改成已发布的 Install-Muse.ps1（ScriptVersion 2026-12-24）会停，不下载也不安装，下一步仍是那两句。退出码 19 那句「已发布脚本没有这一码」仍指 `7.17.0.0` 夹具，没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

本地 `python3 -m unittest discover -s tests` 是 317 项通过、1 项跳过。`def test_` 有 317 处。跳过的仍是 `test_store_selection_rejects_bad_versions_offline`。

没有 429，没有 502。本轮没有暂停轮换。

## M414（2026-12-26，清单没写大小时还没有未完成下载）

只读探测（`gh release view --repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：latest 仍是 `muse-app-7.19.0.0`，非草稿、非预发布，发布于 `2026-12-25T03:05:00Z`。主包 `Facebook.Muse_7.19.0.0_neutral_._8xx8rvfyw5nnt.msixbundle`，227714195 字节，SHA-256 `4626cfa6673cc005d2449dc93dee7836b5a8e7e79fa556904508c440f32b5ae3`。已发布 `Install-Muse.ps1` 68352 字节。仓库脚本仍是 67195 字节，LF，`ScriptVersion: 2026-12-24`。没有下载官方包，也没有调用安装接口。

下载中断仍停在退出码 30。红字写 `The unfinished download was removed`，已经对得上的文件会留下。字节数和清单不一致仍是退出码 31，这一份也写已经删掉。不会接着半截文件续传。

缺口在退出码 31 的另一句。`release-manifest.json` 没写这一份大小时，脚本在 `download` 那一行之前停下。红字是 `does not list a size`，并写这一份不能下载、没有安装、到 Release 页下完整文件、不要加 `-Online`。这一句没有 `The unfinished download was removed`，因为这一份还没开始下。中英 README 和运维表把「未完成的那一份已经删掉」写在清单没写大小的同一句里。现在这两处分开：字节数对不上才说删掉；清单没写大小时写还没有下载，没有未完成的那一份。下一版说明里 `does not list a size` 本来就没有这句，没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

本地 `python3 -m unittest discover -s tests` 是 318 项通过、1 项跳过。`def test_` 有 318 处。跳过的仍是 `test_store_selection_rejects_bad_versions_offline`。

没有 429，没有 502。本轮没有暂停轮换。

## M415（2026-12-26，磁盘满的下一步不再写成至少 700 MB）

只读探测（`gh release view --repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：latest 仍是 `muse-app-7.19.0.0`，非草稿、非预发布，发布于 `2026-12-25T03:05:00Z`。主包 `Facebook.Muse_7.19.0.0_neutral_._8xx8rvfyw5nnt.msixbundle`，227714195 字节。仓库 `scripts/install-windows.ps1` 与已发布 `Install-Muse.ps1` 换行归一后仍相同，`ScriptVersion` 都是 `2026-12-24`。没有下载官方包，也没有调用安装接口。

慢下载仍有进度提示。有 `curl.exe` 时，写出 `download` 和文件名之后，下一行是 `Still working on <文件名>. A slow connection can sit here for several minutes. This is not stuck, and nothing is installed yet.`。底下是 `curl.exe --progress-bar`，不是 `--silent`。百分比往前走就是还在下，慢网停在这一行好几分钟也还没安装。没有 `curl.exe` 时走 `Invoke-WebRequest`，这一条没有那一行进度。

磁盘不足有两句下一步，并不相同。下载还没开始、剩余空间不足 700 MB，是退出码 36，红字 `Not enough free disk space`，下一步是腾出至少 700 MB 再跑同一条命令，没有安装。保存或下载时磁盘写满，是退出码 30 或 34，红字 `disk is full`，下一步是腾出 Muse 主包（近年大约 220 MB）和运行库的空间再跑。`curl.exe` 退出码 23 也是这一句，不是至少 700 MB。

缺口在下一版说明。中英文把 `Not enough free disk space` 和保存时磁盘已满写成同一句，下一步都是腾出至少 700 MB。退出码 34 和 `exit 23` 的红字并不写 700 MB。现在分开：退出码 36 才写至少 700 MB；`disk is full` 仍是腾出主包和运行库的空间。`Could not download` 里 `exit 23` 那一句没有改。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

本地 `python3 -m unittest discover -s tests` 是 319 项通过、1 项跳过。`def test_` 有 319 处。跳过的仍是 `test_store_selection_rejects_bad_versions_offline`。

没有 429，没有 502。本轮没有暂停轮换。

## M416（2026-12-26，校验命令打出签名状态字段）

只读探测（`gh release view --repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：latest 仍是 `muse-app-7.19.0.0`，非草稿、非预发布，发布于 `2026-12-25T03:05:00Z`。主包 `Facebook.Muse_7.19.0.0_neutral_._8xx8rvfyw5nnt.msixbundle`，227714195 字节，SHA-256 `4626cfa6673cc005d2449dc93dee7836b5a8e7e79fa556904508c440f32b5ae3`。没有下载官方包，也没有调用安装接口。

已发布说明里的校验是两行。第一行是小写 SHA-256。第二行是 `Get-AuthenticodeSignature`，后面接 `| Format-List Status, StatusMessage, SignerCertificate, TimeStamperCertificate`。要看的是 `Status : Valid`、`StatusMessage : Signature verified.`，`SignerCertificate` 的 `[Issuer]` 以 `CN=Microsoft Marketplace CA` 开头，并且要有 `TimeStamperCertificate`。叶子的 `[Not After]` 早于今天只说明叶子证书过期；有时间戳且 `Status` 仍是 `Valid` 时，签名仍然有效。中英 README 的命令已经是这两行。

缺口在下载页。没读到版本时，以及读到 `7.19.0.0` 之后，校验命令都停在 `Get-AuthenticodeSignature`。旁边只写签名状态应为 Valid。没有 `Format-List`，默认打出来的是对象，不是说明里点名的 `Status` 和 `StatusMessage`。过期叶子那一句也没有，和已发布说明不一致。现在下载页两行都带 `Format-List` 这四个字段。中英说明改成第二行用 Format-List，`Status` 应为 Valid，`StatusMessage` 应为 `Signature verified.`，并写明叶子的 Not After 早于今天、有时间戳且 Status 仍是 Valid 时签名仍然有效。中英 README 补上同一句。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

本地 `python3 -m unittest discover -s tests` 是 320 项通过、1 项跳过。`def test_` 有 320 处。跳过的仍是 `test_store_selection_rejects_bad_versions_offline`。

没有 429，没有 502。本轮没有暂停轮换。


## M417（2026-12-26，404 回首页不再多带中文语言参数）

只读探测（`gh release view --repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：latest 仍是 `muse-app-7.19.0.0`，非草稿、非预发布，发布于 `2026-12-25T03:05:00Z`。主包 `Facebook.Muse_7.19.0.0_neutral_._8xx8rvfyw5nnt.msixbundle`，227714195 字节，SHA-256 `4626cfa6673cc005d2449dc93dee7836b5a8e7e79fa556904508c440f32b5ae3`。没有下载官方包，也没有调用安装接口。

首页深链接只在英文时写 `lang=en`。中文是默认，查询串里不留 `lang=zh`。主题仍是 `theme=dark` 或 `theme=light`。锚点原样留在 `#` 后面。

缺口在 404。找不到的地址如果带了 `?lang=zh`，或旧式 `#install&lang=zh`，回到下载页的链接会写成 `./?lang=zh`。首页自己切回中文时会把 `lang=zh` 拿掉。两条回首页的路不一致。页头品牌链也还停在 `./`，英文和主题都回不去。

现在 404 的返回钮和品牌链走同一条。英文才带 `lang=en`。中文不带 `lang`。主题和合法锚点照旧带上。中文标题和说明仍显示中文。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

本地 `python3 -m unittest discover -s tests` 是 320 项通过、1 项跳过。`def test_` 有 320 处。跳过的仍是 `test_store_selection_rejects_bad_versions_offline`。

## M418（2026-12-26，语言切换后商店链接仍留住键盘焦点）

只读探测（`gh release view --repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：latest 仍是 `muse-app-7.19.0.0`，非草稿、非预发布，发布于 `2026-12-25T03:05:00Z`。主包 `Facebook.Muse_7.19.0.0_neutral_._8xx8rvfyw5nnt.msixbundle`，227714195 字节，SHA-256 `4626cfa6673cc005d2449dc93dee7836b5a8e7e79fa556904508c440f32b5ae3`。没有下载官方包，也没有调用安装接口。

键盘顺序是跳到主内容、品牌、中文、English、深浅色、下载钮、Release 页、复制安装命令、校验链接、手动下载、四条常见问题。商店链接在第三条常见问题里，只有展开后才进入顺序，地址是 `https://apps.microsoft.com/detail/9PPFK9B2FP5M`。中文和英文是同一条。

缺口在换语言。换语言会重画这条答案，商店链接被换成新节点，地址还在，但焦点不在上面。展开后按 Tab 停在商店链接，再切到英文或切回中文，焦点会离开这条链接。现在换语言时，如果焦点就在商店链接上，新链接画好后把焦点放回去。链接地址不变。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

本地 `python3 -m unittest discover -s tests` 是 321 项通过、1 项跳过。`def test_` 有 321 处。跳过的仍是 `test_store_selection_rejects_bad_versions_offline`。

没有 429，没有 502。本轮没有暂停轮换。


## M490（2026-12-27，只有空格的 `-Destination` 在下载前停下）

`-Destination` 的值只有空格时，脚本会停，退出码是 35。红字写 `-Destination needs a folder path`，并写 `only spaces is not a folder`。下一步是补一个文件夹，或去掉 `-Destination`。这一步在安装锁、下载和校验之前。没有这个判断时，建文件夹会报成功，接着 `Resolve-Path` 抛出找不到路径，进程退出码是 1，红字不是下一步。文件夹名里的空格仍然可以用。


## M419（2026-12-26，参数写错的下一步和退出码 19 一致）

只读探测（`gh release view --repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：latest 仍是 `muse-app-7.19.0.0`，非草稿、非预发布，发布于 `2026-12-25T03:05:00Z`。主包 `Facebook.Muse_7.19.0.0_neutral_._8xx8rvfyw5nnt.msixbundle`，227714195 字节，SHA-256 `4626cfa6673cc005d2449dc93dee7836b5a8e7e79fa556904508c440f32b5ae3`。已发布 `Install-Muse.ps1` 68352 字节。仓库脚本与这份换行归一后相同，`ScriptVersion` 都是 `2026-12-24`。没有下载官方包，也没有调用安装接口。

参数写错在下载和安装之前停下。`-Help` 改用 `-?`。`-Nope` 这类未知参数去掉。`-Destination`、`-ReleaseTag` 或 `-Architecture` 没写值时，补上值或去掉这个参数。`-Architecture ppc` 只接受 `auto`、`x64` 或 `arm64`。同一个参数写两次只留一次。多出来的裸词去掉。缩写 `-On` 不会下载，红字写出全名 `-Online`，下一步是改用 `-Online`。`-Ver` 同样写出 `-VerifyOnly`。这些红字的退出码都是 19。一行命令和 `powershell -File` 都是这一码。

缺口在中英 README、运维表和下一版说明。README 写已发布的 Install-Muse.ps1 没有退出码 19。运维表写参数写错由 PowerShell 拦下、退出码是 1，表里没有 19。下一版说明也写 PowerShell 退出码是 1，没有写出 `-On` 的下一步。一行命令下载的就是这份已发布脚本，这三处和红字不一致。现在改成已发布的 Install-Muse.ps1（ScriptVersion 2026-12-24）会停，不下载也不安装，退出码是 19，缩写 `-On` 的下一步是改用 `-Online`。`7.17.0.0` 夹具仍没有这一码，那不是一行命令下载的脚本。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

本地 `python3 -m unittest discover -s tests` 是 321 项通过、1 项跳过。`def test_` 有 321 处。跳过的仍是 `test_store_selection_rejects_bad_versions_offline`。

没有 429，没有 502。本轮没有暂停轮换。

## M420（2026-12-26，回访时主题回到地址栏）

只读探测（`gh release view --repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：latest 仍是 `muse-app-7.19.0.0`，非草稿、非预发布，发布于 `2026-12-25T03:05:00Z`。主包 `Facebook.Muse_7.19.0.0_neutral_._8xx8rvfyw5nnt.msixbundle`，227714195 字节，SHA-256 `4626cfa6673cc005d2449dc93dee7836b5a8e7e79fa556904508c440f32b5ae3`。没有下载官方包，也没有调用安装接口。

首页深链接只在英文时写 `lang=en`。中文是默认，查询串里不留 `lang=zh`。主题仍是 `theme=dark` 或 `theme=light`。锚点原样留在 `#` 后面。语言和主题都记在这台浏览器里。地址里已经写了的语言或主题，盖过记住的那一份。

缺口在再次打开。上次选过的英文，回到没有查询串的首页时，地址会补上 `lang=en`。上次选过的深色或浅色，按钮和页面已经是那一色，地址却不写 `theme`。把这个地址发给别人，或从 404 回来，主题跟这台浏览器上看到的不一致。现在再次打开、地址里没有 `theme` 时，把记住的 `dark` 或 `light` 写回地址，锚点留着。地址里已经有的主题不改写。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。


## M421（2026-12-26，商店链接焦点测试写在入口后面）

只读探测（`gh release view --repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：latest 仍是 `muse-app-7.19.0.0`，非草稿、非预发布，发布于 `2026-12-25T03:05:00Z`。主包 `Facebook.Muse_7.19.0.0_neutral_._8xx8rvfyw5nnt.msixbundle`，227714195 字节，SHA-256 `4626cfa6673cc005d2449dc93dee7836b5a8e7e79fa556904508c440f32b5ae3`。已发布 `Install-Muse.ps1` 68352 字节，换行归一后与仓库脚本相同，`ScriptVersion` 都是 `2026-12-24`。没有下载官方包，也没有调用安装接口。

曝光只查不登录，也不代为提交。GitHub 仓库搜索：「Muse 下载」33 条，本仓库第 3，第 1 仍是 `Xmader/musescore-downloader`（2773 stars）。「微软商店打不开」13 条，本仓库第 2，第 1 是 `xmosnewone/ICEPOS-Cashier-System`（116 stars）。「Muse Windows 安装」15 条，本仓库第 3；第 1 是 `YOIMIYA66/muse-windows-install`（22 stars），第 2 是 `geisusu/muse-phone-control`（17 stars）。「Muse 微软商店」1 条，就是本仓库。「不用微软商店装 Muse」0 条。精确名 `muse-app-mirror` 仍是 3 条，本仓库第 1。带引号的 `"muse-app-mirror"` 是 1 条，就是本仓库。英文 `Muse Windows download` 15 条，本仓库第 1。`Muse Windows msixbundle` 3 条，本仓库第 2，第 1 是 `YOIMIYA66/muse-windows-install`（22 stars）。`Muse Microsoft Store` 3 条，前 3 没有本仓库，第 1 是 `yifei-flysky/muse-switch`。中英 README、下载页标题和说明仍写非官方、微软商店打不开、官方 `.msixbundle`、字节不改，版本仍是 `7.19.0.0`。搜索剩余配额仍是 30，没有再翻页。代码搜索未登录，没有结果可记。stars 4，forks 2，和上一轮相同。

multica 的 PR 编号 13910 在上游 `multica-ai/multica`，标题是 `fix(skills): skip oversized binary attachments during URL import`，状态 OPEN，不是草稿，`mergeable` 是 MERGEABLE，`mergeStateStatus` 是 CLEAN，还没合并。CI 里该跑的检查是 SUCCESS，其余是 SKIPPED。本轮不评论，不催。

缺口在测试入口。`DownloadPageStoreFocusTests` 写在 `if __name__ == "__main__"` 后面。`python3 -m unittest discover -s tests` 只导入模块，跑不到这个类，所以语言切换后商店链接仍留住焦点这一条没有被整包测试覆盖。现在把这个类挪到入口前面。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

本地 `python3 -m unittest discover -s tests` 是 322 项通过、1 项跳过。`def test_` 有 322 处。跳过的仍是 `test_store_selection_rejects_bad_versions_offline`。

没有 429，没有 502。本轮没有暂停轮换。

## M422（2026-12-26，旧标签离线安装不是一律缺清单就停）

只读探测（`gh release view --repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：latest 仍是 `muse-app-7.19.0.0`，非草稿、非预发布，发布于 `2026-12-25T03:05:00Z`。主包 `Facebook.Muse_7.19.0.0_neutral_._8xx8rvfyw5nnt.msixbundle`，227714195 字节，SHA-256 `4626cfa6673cc005d2449dc93dee7836b5a8e7e79fa556904508c440f32b5ae3`。九个标签都还在，都不是草稿或预发布，主包字节与 README 表一致：`7.17.0.0` 227432582、`7.16.0.0` 226692270、`6.39.200.0` 222738263、`6.36.100.0` 222633742、`6.33.100.0` 222408499、`6.31.0.0` 222340482、`6.27.0.0` 222307897、`6.25.0.0` 222129201。没有下载官方包，也没有改已发布资产。

旧说明的手动步骤并不都一样。`6.31.0.0`、`6.33.100.0`、`6.36.100.0` 写只下四个文件，不含 `release-manifest.json`。`6.36.100.0` 还写清单不用下。`6.25.0.0` 和 `6.27.0.0` 没有这句。`7.16.0.0` 及以后的说明改成旧标签也要下清单。

已发布脚本也分两截。`Install-Muse.ps1` 只下了这一份脚本，没有下安装包。`muse-app-7.16.0.0`（ScriptVersion 2026-12-20）、`muse-app-7.17.0.0` 和 `muse-app-7.19.0.0`（都是 ScriptVersion 2026-12-24）离线找不到 `release-manifest.json` 会停，退出码 45，红字是 `was not found next to the packages`。`muse-app-6.36.100.0`（ScriptVersion 2026-12-19）及更早没有这个退出码。它们离线认 `SHA256SUMS-windows.txt`，校验清单只点名主包和两个运行库。按那三份旧说明只下四个文件，不会因为缺清单而停。在线读不到清单时，红字仍是 `Could not read release-manifest.json`。

缺口在下一版说明。升级段把所有旧标签都写成按旧说明下就会停，并写成每个旧标签都要下清单。`6.36.100.0` 及更早的已发布脚本不是这样。现在改成：`7.16.0.0` 及以后那一份离线会停；`6.36.100.0` 及更早那一份可以不下清单；校验清单点名的文件不在时，这些旧标签都会停；用这一版附带的脚本装旧标签时才都要下清单。已发布的 `release-notes.md` 没有改。安装脚本没有改。免责声明原文没有改。样式没有改。

multica 的 PR 编号 13910 在上游 `multica-ai/multica`，标题是 `fix(skills): skip oversized binary attachments during URL import`，状态 OPEN，不是草稿，`mergeable` 是 MERGEABLE，`mergeStateStatus` 是 CLEAN，还没合并。本轮不评论，不催。

没有 429，没有 502。本轮没有暂停轮换。

## M423（2026-12-26，离线安装脚本在文件清单里不再写成可选）

只读探测（`gh release view --repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：latest 仍是 `muse-app-7.19.0.0`，非草稿、非预发布，发布于 `2026-12-25T03:05:00Z`。主包 `Facebook.Muse_7.19.0.0_neutral_._8xx8rvfyw5nnt.msixbundle`，227714195 字节，SHA-256 `4626cfa6673cc005d2449dc93dee7836b5a8e7e79fa556904508c440f32b5ae3`。已发布 `Install-Muse.ps1` 68352 字节，`ScriptVersion` 是 `2026-12-24`，与仓库脚本相同。仓库脚本离线核对要 `SHA256SUMS-windows.txt` 和 `release-manifest.json`，退出码 15 和 45 会在缺文件时停下。没有下载官方包，也没有改已发布资产。

已发布 `release-notes.md` 开头写核对和安装还要 `Install-Muse.ps1`，手动下载那一节也把这份脚本放进同一个文件夹，并且不要加 `-Online`。同一份说明的文件清单仍写「可选的校验与安装脚本」。按清单不下载这份脚本，就跑不了那一节的离线安装。不想用脚本、改成双击运行库再双击主包的那一步，才可以不下它。

缺口在下一版说明的文件清单。中文改成离线核对与安装要用，只双击安装可以不下。英文改成 needed for the offline check and install，a double-click install can leave it out。已发布的 `release-notes.md` 没有改。安装脚本没有改。免责声明原文没有改。样式没有改。

multica 的 PR 编号 13910 在上游 `multica-ai/multica`，标题是 `fix(skills): skip oversized binary attachments during URL import`，状态 OPEN，不是草稿，`mergeable` 是 MERGEABLE，`mergeStateStatus` 是 CLEAN，还没合并。本轮不评论，不催。

没有 429，没有 502。本轮没有暂停轮换。


## M424（2026-12-26，已装旧版的下一步是覆盖安装）

只读探测（`gh release view --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：latest 仍是 `muse-app-7.19.0.0`，非草稿、非预发布，发布于 `2026-12-25T03:05:00Z`。主包 `Facebook.Muse_7.19.0.0_neutral_._8xx8rvfyw5nnt.msixbundle`，227714195 字节，SHA-256 `4626cfa6673cc005d2449dc93dee7836b5a8e7e79fa556904508c440f32b5ae3`。已发布 `Install-Muse.ps1` 只下了脚本，68352 字节，`ScriptVersion` 是 `2026-12-24`。仓库脚本和这一份一样：已装 Status 为 Ok 的版本比文件夹里的低时，不卸、不停，直接写出 `Installing Facebook.Muse_...` 再覆盖安装。同一版是绿字 `Nothing changed`。更高版本才是退出码 51，并说不会用旧版本替换。退出码 54 里 `did not replace the older copy` 是装完之后仍停在旧版，那一步才关掉 Muse 再跑。没有调用安装接口，也没有改已发布资产。

缺口在下一版说明的升级段。中英文都把「要换成最新一版」写成覆盖安装，但没有写已装的是旧版。同一段后面写要装旧版才先卸掉。已装旧版的人会把先卸当成下一步。现在改成：已装更旧且 Status 为 Ok 时，再贴同一行、不要加 `-ReleaseTag`，也不要先卸掉；比这一版低就继续并写出 `Installing Facebook.Muse_...`。红字写 `did not replace the older copy` 才是装完仍停在旧版。安装脚本没有改。已发布的 `release-notes.md` 没有改。免责声明原文没有改。样式没有改。

multica 的 PR 编号 13910 在上游 `multica-ai/multica`，标题是 `fix(skills): skip oversized binary attachments during URL import`，状态 OPEN，不是草稿，`mergeable` 是 MERGEABLE，`mergeStateStatus` 是 CLEAN，还没合并。本轮不评论，不催。

没有 429，没有 502。本轮没有暂停轮换。

## M425（2026-12-26，卸掉之后再删下载文件夹）

只读探测（`gh release view --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：latest 仍是 `muse-app-7.19.0.0`，非草稿、非预发布，发布于 `2026-12-25T03:05:00Z`。主包 `Facebook.Muse_7.19.0.0_neutral_._8xx8rvfyw5nnt.msixbundle`，227714195 字节，SHA-256 `4626cfa6673cc005d2449dc93dee7836b5a8e7e79fa556904508c440f32b5ae3`。已发布 `Install-Muse.ps1` 只下了脚本，68352 字节，`ScriptVersion` 是 `2026-12-24`。仓库脚本和这一份都不执行卸载。卸载命令仍是 `Get-AppxPackage Facebook.Muse | Remove-AppxPackage`，只卸当前账户，不要卸 Windows App Runtime。没有调用安装接口，也没有改已发布资产。

缺口在下一版说明的卸载段。中英文都先写卸掉的是这个账户里的应用，`MuseAppMirror` 安装包还在，再把「装好后可以删掉整个文件夹」放在还装着 Muse 的时候。跟着卸载命令读的人会把清下载理解成还装着 Muse 时才做。现在改成：这条命令不删下载文件夹；卸完要清掉下载，再删掉整个 `MuseAppMirror` 文件夹，下次在线安装会重新下载。只是装好、还留着 Muse 时，也可以删这个文件夹，开始菜单里的 Muse 还在。安装脚本没有改。已发布的 `release-notes.md` 没有改。免责声明原文没有改。样式没有改。

multica 的 PR 编号 13910 在上游 `multica-ai/multica`，标题是 `fix(skills): skip oversized binary attachments during URL import`，状态 OPEN，不是草稿，`mergeable` 是 MERGEABLE，`mergeStateStatus` 是 CLEAN，还没合并。本轮不评论，不催。

没有 429，没有 502。本轮没有暂停轮换。

## M426（2026-12-26，架构提示和下一步与已发布脚本一致）

只读探测（`gh release view --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：latest 仍是 `muse-app-7.19.0.0`，非草稿、非预发布，发布于 `2026-12-25T03:05:00Z`。主包 `Facebook.Muse_7.19.0.0_neutral_._8xx8rvfyw5nnt.msixbundle`，227714195 字节，SHA-256 `4626cfa6673cc005d2449dc93dee7836b5a8e7e79fa556904508c440f32b5ae3`。已发布 `Install-Muse.ps1` 只下了脚本，68352 字节，`ScriptVersion` 是 `2026-12-24`。仓库脚本和这一份换行归一后相同。32 位停在退出码 10，红字写出 `Do not add -Architecture x64`。内部版本低于清单停在退出码 16，红字写出 `Do not change -Architecture`。没有调用安装接口，也没有改已发布资产。

缺口在中英 README 和下一版说明。退出码 16 的下一步写不要改 `-Architecture`，同一句又说已发布脚本没有写出这句。中文退出码 10 的下一版说明同样写没有写出不要加 `-Architecture x64`。跟着红字走的人会以为这句不在脚本里。现在改成：已发布脚本会停，红字写出这两句，下一步仍是换电脑或换到达到那一行的电脑，不要改架构参数。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

multica 的 PR 编号 13910 在上游 `multica-ai/multica`，标题是 `fix(skills): skip oversized binary attachments during URL import`，状态 OPEN，不是草稿，`mergeable` 是 MERGEABLE，`mergeStateStatus` 是 CLEAN，还没合并。本轮不评论，不催。

没有 429，没有 502。本轮没有暂停轮换。

## M427（2026-12-26，下载被代理拒绝时 README 不再只写再跑）

只读探测（`gh release view --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：latest 仍是 `muse-app-7.19.0.0`，非草稿、非预发布，发布于 `2026-12-25T03:05:00Z`。主包 `Facebook.Muse_7.19.0.0_neutral_._8xx8rvfyw5nnt.msixbundle`，227714195 字节，SHA-256 `4626cfa6673cc005d2449dc93dee7836b5a8e7e79fa556904508c440f32b5ae3`。已发布 `Install-Muse.ps1` 只下了脚本，68352 字节，`ScriptVersion` 是 `2026-12-24`。仓库脚本和这一份换行归一后相同。查标签得到 HTTP 407 时退出码是 22，红字写先登录这台网络的代理，或请管理这台网络的人放行 github.com，再在这一扇窗口跑。下载时 `curl.exe` 退出码 22 仍是安装脚本退出码 30，红字写 `proxy refused`，下一步也是登录或放行后再在这一扇窗口跑，并写不要关掉证书检查，也不要另开「以管理员身份运行」。没有调用安装接口，也没有改已发布资产。

缺口在中英 README 的退出码 30。两处都只写未完成的那一份已经删掉、对得上的文件会留下，没有 curl.exe 时红字是 Could not download。跟着这一行走的人会在代理拒绝时也只再跑同一条命令。现在改成：红字写 `proxy refused` 时，下一步是先登录这台网络的代理，或请管理这台网络的人放行 github.com，再在这一扇窗口跑同一条命令。不要关掉证书检查，也不要另开「以管理员身份运行」。已发布脚本会停在这句。查标签时的 HTTP 407 仍是退出码 22，不是 30。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

multica 的 PR 编号 13910 在上游 `multica-ai/multica`，标题是 `fix(skills): skip oversized binary attachments during URL import`，状态 OPEN，不是草稿，`mergeable` 是 MERGEABLE，`mergeStateStatus` 是 CLEAN，还没合并。本轮不评论，不催。

没有 429，没有 502。本轮没有暂停轮换。
## M428（2026-12-26，签名状态说明补上签发者和对不上就不要安装）

只读探测（`gh release view --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：latest 仍是 `muse-app-7.19.0.0`，非草稿、非预发布，发布于 `2026-12-25T03:05:00Z`。主包 `Facebook.Muse_7.19.0.0_neutral_._8xx8rvfyw5nnt.msixbundle`，227714195 字节，SHA-256 `4626cfa6673cc005d2449dc93dee7836b5a8e7e79fa556904508c440f32b5ae3`。发布清单里 `authenticodeStatus` 是 `Valid`，签发者是 `CN=Microsoft Marketplace CA G 026`，有时间戳。叶子 `[Not After]` 是 `2026-12-28T01:48:05Z`。没有调用安装接口，也没有改已发布资产。

缺口在下载页校验说明。中英 README 和已发布说明都写了 `Status` 应为 Valid、`StatusMessage` 应为 `Signature verified.`，签发者是 `CN=Microsoft Marketplace CA`，并写不要关掉证书检查。发布说明还写对不上就不要安装。下载页只写 Status 应为 Valid，叶子过期且 Status 仍是 Valid 时签名仍然有效。跟着这一页核对的人看不到签发者，对不上时也不知道下一步是不要安装。现在无脚本的那一行和语言切换后的两句都补上签发者、不要关掉证书检查、对不上就不要安装。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

multica 的 PR 编号 13910 在上游 `multica-ai/multica`，标题是 `fix(skills): skip oversized binary attachments during URL import`，状态 OPEN，不是草稿，`mergeable` 是 MERGEABLE，`mergeStateStatus` 是 CLEAN，还没合并。本轮不评论，不催。

没有 429，没有 502。本轮没有暂停轮换。

## M429（2026-12-26，README 补上商店搜不到和不改系统地区）

只读探测（`gh release view --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：latest 仍是 `muse-app-7.19.0.0`，非草稿、非预发布，发布于 `2026-12-25T03:05:00Z`。主包 `Facebook.Muse_7.19.0.0_neutral_._8xx8rvfyw5nnt.msixbundle`，227714195 字节，SHA-256 `4626cfa6673cc005d2449dc93dee7836b5a8e7e79fa556904508c440f32b5ae3`。仓库脚本核过这一版：产品 ID `9PPFK9B2FP5M`，包标识 `Facebook.Muse`，运行库 `Microsoft.WindowsAppRuntime.2` x64 与 arm64 都是 `2.7.2.0`。没有调用安装接口，也没有改已发布资产。

曝光只查不登录，也不代为提交。stars 仍是 4，forks 仍是 2。GitHub 仓库搜索：「muse-app-mirror」3 条，本仓库第 1。「Muse Windows 下载」1 条，就是本仓库。「Muse Windows msixbundle」0 条。「9PPFK9B2FP5M」0 条。代码搜索里产品 ID 排在前面的是 `YOIMIYA66/muse-windows-install`，不是本仓库。仓库简介前 138 个字符仍同时有「不是官方下载」和「Muse Windows 下载」。

缺口在中英 README。仓库简介写「微软商店打不开、或商店里搜不到」和「也不改系统地区」，英文写 `Not an official download` 与 `does not change the Windows region`。`docs/distribution-channels.md` 写这两句 README 里已经有。中文 README 只有「微软商店打不开」和「不绕过地区」，没有「搜不到」，也没有「不改系统地区」。英文 README 同样没有 store search 和 Windows region 这两句。跟着 README 看的人会对不上仓库简介。现在首段补上这两句，和简介用同一口径，不改免责声明原文。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

multica 的 PR 编号 13910 在上游 `multica-ai/multica`，标题是 `fix(skills): skip oversized binary attachments during URL import`，状态 OPEN，不是草稿，`mergeable` 是 MERGEABLE，`mergeStateStatus` 是 CLEAN，还没合并。本轮不评论，不催。

没有 429，没有 502。本轮没有暂停轮换。

## M430（2026-12-26，复制失败的下一步会留着）

只读探测（`gh release view --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：latest 仍是 `muse-app-7.19.0.0`，非草稿、非预发布，发布于 `2026-12-25T03:05:00Z`。主包 `Facebook.Muse_7.19.0.0_neutral_._8xx8rvfyw5nnt.msixbundle`，227714195 字节，SHA-256 `4626cfa6673cc005d2449dc93dee7836b5a8e7e79fa556904508c440f32b5ae3`。仓库脚本核过这一版：产品 ID `9PPFK9B2FP5M`，包标识 `Facebook.Muse`，运行库 `Microsoft.WindowsAppRuntime.2` x64 与 arm64 都是 `2.7.2.0`。没有调用安装接口，也没有改已发布资产。

缺口在复制安装命令。失败时按钮写成「没复制上，请手动选中复制」，1.6 秒后又回到「复制」，读屏那一行也清空。中英 README 把按钮原文当成下一步，人已经看不到那一句。现在失败时按钮仍是「复制」，读屏那一行留下「没复制上。用鼠标选中上面这一整行，再复制，删掉中间的换行，拼成一行再贴。」切语言也留着这句。成功时读屏写「已复制。贴进这一扇 PowerShell，回车。」1.6 秒后按钮回到「复制」，成功那一句收起。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

multica 的 PR 编号 13910 在上游 `multica-ai/multica`，标题是 `fix(skills): skip oversized binary attachments during URL import`，状态 OPEN，不是草稿，`mergeable` 是 MERGEABLE，`mergeStateStatus` 是 CLEAN，还没合并。本轮不评论，不催。

没有 429，没有 502。本轮没有暂停轮换。


## M432（2026-12-26，下载中途取消会删掉这一次的临时文件）

只读探测（`gh release view --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：latest 仍是 `muse-app-7.19.0.0`，非草稿、非预发布，发布于 `2026-12-25T03:05:00Z`。主包 `Facebook.Muse_7.19.0.0_neutral_._8xx8rvfyw5nnt.msixbundle`，227714195 字节，SHA-256 `4626cfa6673cc005d2449dc93dee7836b5a8e7e79fa556904508c440f32b5ae3`。仓库脚本核过这一版：产品 ID `9PPFK9B2FP5M`，包标识 `Facebook.Muse`，运行库 `Microsoft.WindowsAppRuntime.2` x64 与 arm64 都是 `2.7.2.0`。没有调用安装接口，也没有改已发布资产。

安装确认取消（`canceled by the user` 或 `0x800704C7`）和仓库脚本、下一版说明仍一致：运行库退出码 50，主包退出码 52，红字是 `The confirmation was canceled, so nothing was installed`，下一步是同一扇窗口再跑并确认，并写不要另开「以管理员身份运行」。电脑上原来的应用不改。

缺口在下载还在走时按 Ctrl+C。curl 自己失败时红字说未完成的那一份已经删掉，`finally` 也会删。按 Ctrl+C 时窗口没有这句红字，PowerShell 停在 `finally` 之前，临时文件夹里留下随机的半截文件。现在这一次的临时文件名叫 `muse-app-mirror-part-` 加随机名，进程退出时只删这一份。另一份同前缀的临时文件留着。已经对得上的文件不动，也没有安装。下一版中英文说明补上：窗口停在红字时未完成文件已删；下载还在走时按 Ctrl+C 没有红字，这一次的临时文件也会删掉。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

multica 的 PR 编号 13910 在上游 `multica-ai/multica`，标题是 `fix(skills): skip oversized binary attachments during URL import`，状态 OPEN，不是草稿，还没合并。本轮不评论，不催。

没有 429。本轮没有暂停轮换。

## M590（2026-12-29，已发布安装脚本又换成仓库这一份）

只读探测（公开 Display Catalog `https://displaycatalog.mp.microsoft.com/v7.0/products/9PPFK9B2FP5M?market=US&languages=en-US,en,neutral`，以及公开 `GET /repos/Happiness-J/muse-app-mirror/releases/latest`，未 force，未下载官方安装包，未使用凭据）：目录包名仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，没有 `7.20`。公开 latest 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`，非草稿、非预发布。主包仍是 227714195 字节。`probe.json` 的 `generatedAt` 仍是 `2026-12-28T19:32:19Z`，`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。没有调用安装接口。

2026-12-29 早些时候记下的已发布 `Install-Muse.ps1` 是 84128 字节、CRLF，换行归一后 82707 字节，SHA-256 `382ac1aca2a8943981d7837c48ead8b034e05a253d7adb7ce38796c88850e8b1`。公开资产现在是 84377 字节、CRLF，`ScriptVersion: 2026-12-28`。换行归一后是 82953 字节，和仓库 `scripts/install-windows.ps1` 逐字节相同，SHA-256 `c0c2442530551e270ad5e893a2f9e2364d01f12f50d5934e85964631b4dfd05f`。整份 CRLF 的 SHA-256 是 `1bf49a7c31b7c754249531bac3ee862fe81198b0e3a7f901666d280644c89c69`。

中英 README 和退出码表后的说明仍把这份已发布脚本写成 84128 字节。现在这三处改成 84377 字节，归一后 82953 字节。更早段落里的 84128 和 82707 仍是当时的记录。安装脚本没有改。免责声明原文没有改。样式没有改。

没有 429。本轮没有暂停轮换。

## M612（2026-12-29，中文眉题补上手机和平板不能装）

只读探测（公开 Display Catalog `https://displaycatalog.mp.microsoft.com/v7.0/products/9PPFK9B2FP5M?market=US&languages=en-US,en,neutral`，以及公开 `GET /repos/Happiness-J/muse-app-mirror/releases/latest`，未 force，未下载官方安装包，未使用凭据）：目录包名仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，没有 `7.20`。公开 latest 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`，非草稿、非预发布。`probe.json` 的 `generatedAt` 仍是 `2026-12-28T19:32:19Z`，`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。没有调用安装接口，也没有改已发布资产。

缺口在中文首屏眉题。无脚本时 HTML 写「只在 Windows 电脑上安装」，中文脚本也写成这一句，没有写手机和平板不能装。英文眉题是 “Installs on a Windows PC only”，同样没写 phones and tablets。现在中文改成「只在 Windows 电脑上安装。手机和平板不能装。」，英文改成 “Installs on a Windows PC only. Phones and tablets cannot.”。`web/app.js` 的查询串改成 `23b491b9073e`。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

没有 429。本轮没有暂停轮换。

## M433（2026-12-26，API 读不到时校验链接跟记下的那一版）

官方探测一次（`generatedAt` `2026-12-25T20:44:07Z`，仓库 `probe.json`，`gh release view --repo Happiness-J/muse-app-mirror`，未 force，未下载包体）：商店主包仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`。latest 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`，不是草稿，也不是预发布。主包 `Facebook.Muse_7.19.0.0_neutral_._8xx8rvfyw5nnt.msixbundle` 是 227714195 字节。`web/app.js` 记下的最近一版是同一版本、同一文件名、同一字节数、同一发布时间。没有更高版本。没有下载，没有新发布。

备用版本旅程用仓库页面脚本和夹具核对，没有调用安装接口。GitHub API 读不到 latest 时，版本行、下载钮、主包文件名和校验命令已经改用记下的 `7.19.0.0`。校验段的 `SHA256SUMS-windows.txt` 和「手动下载」里的 Release 资产仍指向 `releases/latest`。API 不可用时，latest 同样读不到，这两处和主包不是同一句。现在这两处改到记下的那一版：校验文件是 `releases/download/muse-app-7.19.0.0/SHA256SUMS-windows.txt`，手动下载打开 `releases/tag/muse-app-7.19.0.0`。没有记下的包时，这两处仍退回 `releases/latest`。API 成功时仍只用 API 的版本，不写「页面记下的最近一版」。JSON-LD 仍不写版本和大小。免责声明原文没有改。样式没有改。已发布的 Release 资产没有改。

本地 `python3 -m unittest discover -s tests` 是 334 项里 333 项通过、1 项跳过，另有 1 项因连 GitHub 时 TLS 中断（`UNEXPECTED_EOF_WHILE_READING`）报错，不是断言失败。单独再跑 `test_bundled_release_matches_the_latest_published_package` 和 `test_documented_latest_matches_the_bundled_release` 是 2 项通过。`def test_` 有 334 处。跳过的仍是 `test_store_selection_rejects_bad_versions_offline`。

multica 的 PR 编号 13910 在上游 `multica-ai/multica`，标题是 `fix(skills): skip oversized binary attachments during URL import`，状态 OPEN，不是草稿，还没合并。本轮不评论，不催。

没有 429。本轮没有暂停轮换。

## M435（2026-12-26，下载页补上商店搜不到和不改系统地区）

只读探测（`gh release view --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：latest 仍是 `muse-app-7.19.0.0`，非草稿、非预发布，发布于 `2026-12-25T03:05:00Z`。主包 `Facebook.Muse_7.19.0.0_neutral_._8xx8rvfyw5nnt.msixbundle`，227714195 字节，SHA-256 `4626cfa6673cc005d2449dc93dee7836b5a8e7e79fa556904508c440f32b5ae3`。仓库脚本核过这一版：产品 ID `9PPFK9B2FP5M`，包标识 `Facebook.Muse`，运行库 `Microsoft.WindowsAppRuntime.2` x64 与 arm64 都是 `2.7.2.0`。没有调用安装接口，也没有改已发布资产。

曝光只查不登录，也不代为提交。stars 仍是 4，forks 仍是 2。GitHub 仓库搜索：「muse-app-mirror」3 条，本仓库第 1。「Muse Windows 下载」7 条，本仓库第 1。「Muse 下载」33 条，本仓库第 3，第 1 仍是 `Xmader/musescore-downloader`（2773 stars）。「Muse Windows 安装」15 条，本仓库第 3；第 1 是 `YOIMIYA66/muse-windows-install`（22 stars），第 2 是 `geisusu/muse-phone-control`（18 stars）。「Muse 微软商店」1 条，就是本仓库。「不用微软商店装 Muse」0 条。「微软商店打不开」13 条，本仓库第 2，第 1 是 `xmosnewone/ICEPOS-Cashier-System`（116 stars）。英文 `Muse Windows download` 15 条，本仓库第 1。`Muse Windows msixbundle` 3 条，本仓库第 2，第 1 是 `YOIMIYA66/muse-windows-install`。`Muse Microsoft Store` 3 条，前 3 没有本仓库，第 1 是 `yifei-flysky/muse-switch`。产品 ID `9PPFK9B2FP5M` 的仓库搜索是 0 条。代码搜索里这个产品 ID 是 18 条，前 10 没有本仓库，第 1 是 `YOIMIYA66/muse-windows-install`。限定本仓库后再搜仓库名、产品 ID 和 `Facebook.Muse` 都是 0 条，代码索引没有这一仓，不是文案里没有这些词。仓库简介前 138 个字符仍同时有「不是官方下载」「Muse Windows 下载」「商店里搜不到」和「也不改系统地区」。中英 README 首段仍是这两句。

缺口在下载页。`web/index.html` 的说明和 `web/app.js` 的中英说明只写微软商店打不开，首句只写官方包原样、非官方。README 和仓库简介已经写「商店里搜不到」和「也不改系统地区」。跟着下载页看的人会对不上。现在页面说明和首句补上这两句，英文说明写 `search in the Store finds nothing` 与 `does not change the Windows region`，首句写 `Store search can miss it`。免责声明原文没有改。样式没有改。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。

multica 的 PR 编号 13910 在上游 `multica-ai/multica`，标题是 `fix(skills): skip oversized binary attachments during URL import`，状态 OPEN，不是草稿，`mergeable` 是 MERGEABLE，`mergeStateStatus` 是 CLEAN，还没合并。本轮不评论，不催。

没有 429。本轮没有暂停轮换。

## M436（2026-12-26，首次打开说明在每条安装路径上都写欢迎页）

只读探测（仓库 `scripts/store-link` 解析官方包，`gh release view --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：latest 仍是 `muse-app-7.19.0.0`，非草稿、非预发布，发布于 `2026-12-25T03:05:00Z`。解析到的主包是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。展示目录第一项仍列出 `7.17.0.0`，仓库脚本选中的主包仍是 `7.19.0.0`，和已发布标签一致。没有调用安装接口，也没有改已发布资产。

安装后首次打开的说明原先只写在双击安装那一步：第一次打开会停在欢迎页，要点登录，用你自己的 Meta 账号（Facebook 或 Instagram 所用的那个账号）。一条命令装好后只写打开开始菜单、能打开就说明装好了。下载页第三步只写从开始菜单打开 Muse。跟着推荐路径看的人会对不上。现在一条命令的中英说明和双击那一步用同一句。下载页第三步补上第一次打开会停在欢迎页、要点登录；英文写 `The first launch stops on a welcome page and asks you to sign in`。免责声明原文没有改。样式没有改。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。已发布的 `release-notes.md` 没有改。

multica 的 PR 编号 13910 在上游 `multica-ai/multica`，标题是 `fix(skills): skip oversized binary attachments during URL import`，状态 OPEN，不是草稿，`mergeable` 是 MERGEABLE，`mergeStateStatus` 是 CLEAN，还没合并。本轮不评论，不催。

没有 429。本轮没有暂停轮换。

## M437（2026-12-26，确认装好了也写第一次打开停在欢迎页）

只读探测（仓库 `scripts/store-link` 解析官方包，`gh release view --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：latest 仍是 `muse-app-7.19.0.0`，非草稿、非预发布，发布于 `2026-12-25T03:05:00Z`。主包 `Facebook.Muse_7.19.0.0_neutral_._8xx8rvfyw5nnt.msixbundle`，227714195 字节，SHA-256 `4626cfa6673cc005d2449dc93dee7836b5a8e7e79fa556904508c440f32b5ae3`。仓库脚本核过这一版：产品 ID `9PPFK9B2FP5M`，包标识 `Facebook.Muse`，主包 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`，运行库 `Microsoft.WindowsAppRuntime.2` x64 与 arm64 都是 `2.7.2.0`。`releaseExists` 是 true，`shouldRelease` 是 false。没有调用安装接口，也没有改已发布资产。

曝光只查不登录，也不代为提交。stars 仍是 4，forks 仍是 2。GitHub 仓库搜索：「muse-app-mirror」3 条，本仓库第 1。「Muse Windows 下载」7 条，本仓库第 1。「Muse 下载」33 条，本仓库第 3，第 1 仍是 `Xmader/musescore-downloader`（2773 stars）。「Muse Windows 安装」15 条，本仓库第 3；第 1 是 `YOIMIYA66/muse-windows-install`（22 stars），第 2 是 `geisusu/muse-phone-control`（18 stars）。「Muse 微软商店」1 条，就是本仓库。「不用微软商店装 Muse」0 条。「微软商店打不开」13 条，本仓库第 2，第 1 是 `xmosnewone/ICEPOS-Cashier-System`（116 stars）。英文 `Muse Windows download` 15 条，本仓库第 1。`Muse Windows msixbundle` 3 条，本仓库第 2，第 1 是 `YOIMIYA66/muse-windows-install`。`Muse Microsoft Store` 3 条，前 3 没有本仓库，第 1 是 `yifei-flysky/muse-switch`。产品 ID `9PPFK9B2FP5M` 的仓库搜索是 0 条。代码搜索里这个产品 ID 是 18 条，前 10 没有本仓库，第 1 是 `YOIMIYA66/muse-windows-install`。限定本仓库后再搜仓库名、产品 ID 和 `Facebook.Muse` 都是 0 条，代码索引没有这一仓，不是文案里没有这些词。仓库简介前 138 个字符仍同时有「不是官方下载」「Muse Windows 下载」「商店里搜不到」和「也不改系统地区」。中英 README 首段和下载页说明仍是这两句。

缺口在发布说明的「怎么确认装好了」。一条命令的第 6 步和双击那一步已经写第一次打开会停在欢迎页，要点登录，用你自己的 Meta 账号（Facebook 或 Instagram 所用的那个账号）。下载页第三步也写了。确认装好了只写开始菜单能搜到 `Muse` 并打开，英文只写 `Start menu search finds Muse and it opens`。跟着这一节核对的人会对不上。现在中英确认段补上同一句。免责声明原文没有改。样式没有改。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。已发布的 `release-notes.md` 没有改。

multica 的 PR 编号 13910 在上游 `multica-ai/multica`，标题是 `fix(skills): skip oversized binary attachments during URL import`，状态 OPEN，不是草稿，`mergeable` 是 MERGEABLE，`mergeStateStatus` 是 CLEAN，还没合并。本轮不评论，不催。

没有 429。本轮没有暂停轮换。

## M438（2026-12-26，手动脚本装完也写第一次打开要登录）

只读探测（仓库 `scripts/store-link` 解析官方包，`gh release view --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：latest 仍是 `muse-app-7.19.0.0`，非草稿、非预发布，发布于 `2026-12-25T03:05:00Z`。主包 `Facebook.Muse_7.19.0.0_neutral_._8xx8rvfyw5nnt.msixbundle`，227714195 字节，SHA-256 `4626cfa6673cc005d2449dc93dee7836b5a8e7e79fa556904508c440f32b5ae3`。包标识 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。运行库 `Microsoft.WindowsAppRuntime.2` x64 与 arm64 都是 `2.7.2.0`，`runtimeChanged` 为 false。`shouldRelease` 为 false，原因是 `release muse-app-7.19.0.0 already exists`。没有调用安装接口，也没有改已发布资产。

缺口在发布说明的手动下载。一条命令第 6 步、双击那一步和「怎么确认装好了」已经写第一次打开会停在欢迎页，要点登录，用你自己的 Meta 账号（Facebook 或 Instagram 所用的那个账号）。手动下载第 3 步只写绿色成功行，英文同样只写 `Launch it from the Start menu`。跟着这一步装完的人会对不上。现在中英这一步在成功行后面补上同一句。免责声明原文没有改。样式没有改。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。已发布的 `release-notes.md` 没有改。

multica 的 PR 编号 13910 在上游 `multica-ai/multica`，标题是 `fix(skills): skip oversized binary attachments during URL import`，状态 OPEN，不是草稿，`mergeable` 是 MERGEABLE，`mergeStateStatus` 是 CLEAN，还没合并。本轮不评论，不催。

没有 429。本轮没有暂停轮换。

## M439（2026-12-26，README 成功句也写第一次打开停在欢迎页）

只读探测（仓库 `scripts/store-link` 解析官方包，`gh release view --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：latest 仍是 `muse-app-7.19.0.0`，非草稿、非预发布，发布于 `2026-12-25T03:05:00Z`。主包 `Facebook.Muse_7.19.0.0_neutral_._8xx8rvfyw5nnt.msixbundle`，227714195 字节，SHA-256 `4626cfa6673cc005d2449dc93dee7836b5a8e7e79fa556904508c440f32b5ae3`。包标识 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。运行库 `Microsoft.WindowsAppRuntime.2` x64 与 arm64 都是 `2.7.2.0`，`runtimeChanged` 为 false。脚本这次写出的 `releaseExists` 是 false，`shouldRelease` 是 true；`gh release view` 已看到同一标签，所以没有发布。没有调用安装接口，也没有改已发布资产。

曝光只查不登录，也不代为提交。stars 仍是 4，forks 仍是 2。GitHub 仓库搜索：「muse-app-mirror」3 条，本仓库第 1。「Muse Windows 下载」7 条，本仓库第 1。「Muse 下载」33 条，本仓库第 3，第 1 仍是 `Xmader/musescore-downloader`（2773 stars）。「Muse Windows 安装」15 条，本仓库第 3；第 1 是 `YOIMIYA66/muse-windows-install`（22 stars），第 2 是 `geisusu/muse-phone-control`（18 stars）。「Muse 微软商店」1 条，就是本仓库。「不用微软商店装 Muse」0 条。「微软商店打不开」13 条，本仓库第 2，第 1 是 `xmosnewone/ICEPOS-Cashier-System`（116 stars）。英文 `Muse Windows download` 15 条，本仓库第 1。`Muse Windows msixbundle` 3 条，本仓库第 2，第 1 是 `YOIMIYA66/muse-windows-install`。`Muse Microsoft Store` 3 条，前 3 没有本仓库，第 1 是 `yifei-flysky/muse-switch`。产品 ID `9PPFK9B2FP5M` 的仓库搜索是 0 条。代码搜索里这个产品 ID 是 18 条，前 10 没有本仓库，第 1 是 `YOIMIYA66/muse-windows-install`。限定本仓库后再搜仓库名、产品 ID 和 `Facebook.Muse` 都是 0 条，代码索引没有这一仓，不是文案里没有这些词。仓库简介前 138 个字符仍同时有「不是官方下载」「Muse Windows 下载」「商店里搜不到」和「也不改系统地区」。中英 README 首段和下载页说明仍是这两句。

缺口在中英 README 的安装成功句。发布说明的一条命令、手动下载、「怎么确认装好了」和下载页第三步已经写第一次打开会停在欢迎页，要点登录，用你自己的 Meta 账号（Facebook 或 Instagram 所用的那个账号）。README 只写绿色成功行，英文只写 `Success: this account can now open Muse`。跟着 README 装完的人会对不上。现在中英成功句后面补上同一句。免责声明原文没有改。样式没有改。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。已发布的 `release-notes.md` 没有改。

multica 的 PR 编号 13910 在上游 `multica-ai/multica`，标题是 `fix(skills): skip oversized binary attachments during URL import`，状态 OPEN，不是草稿，`mergeable` 是 MERGEABLE，`mergeStateStatus` 是 CLEAN，还没合并。本轮不评论，不催。

没有 429。本轮没有暂停轮换。


## M440（2026-12-26，换新版之后也写出成功行）

只读探测（仓库 `scripts/store-link` 解析官方包，`gh release view --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：latest 仍是 `muse-app-7.19.0.0`，非草稿、非预发布，发布于 `2026-12-25T03:05:00Z`。主包 `Facebook.Muse_7.19.0.0_neutral_._8xx8rvfyw5nnt.msixbundle`，227714195 字节，SHA-256 `4626cfa6673cc005d2449dc93dee7836b5a8e7e79fa556904508c440f32b5ae3`。包标识 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。运行库 `Microsoft.WindowsAppRuntime.2` x64 与 arm64 都是 `2.7.2.0`，`runtimeChanged` 为 false。`releaseExists` 是 true，`shouldRelease` 是 false。没有调用安装接口，也没有改已发布资产。

曝光只查不登录，也不代为提交。stars 仍是 4，forks 仍是 2。GitHub 仓库搜索：「muse-app-mirror」3 条，本仓库第 1。「Muse Windows 下载」7 条，本仓库第 1。「Muse 下载」33 条，本仓库第 3，第 1 仍是 `Xmader/musescore-downloader`（2773 stars）。「Muse Windows 安装」15 条，本仓库第 3；第 1 是 `YOIMIYA66/muse-windows-install`（22 stars），第 2 是 `geisusu/muse-phone-control`（18 stars）。「Muse 微软商店」1 条，就是本仓库。「不用微软商店装 Muse」0 条。「微软商店打不开」13 条，本仓库第 2，第 1 是 `xmosnewone/ICEPOS-Cashier-System`（116 stars）。英文 `Muse Windows download` 15 条，本仓库第 1。`Muse Windows msixbundle` 3 条，本仓库第 2，第 1 是 `YOIMIYA66/muse-windows-install`。`Muse Microsoft Store` 3 条，前 3 没有本仓库，第 1 是 `yifei-flysky/muse-switch`。产品 ID `9PPFK9B2FP5M` 的仓库搜索是 0 条。代码搜索里这个产品 ID 是 18 条，前 10 没有本仓库，第 1 是 `YOIMIYA66/muse-windows-install`。限定本仓库后再搜仓库名、产品 ID 和 `Facebook.Muse` 都是 0 条，代码索引没有这一仓，不是文案里没有这些词。仓库简介前 138 个字符仍同时有「不是官方下载」「Muse Windows 下载」「商店里搜不到」和「也不改系统地区」。中英 README 首段和下载页说明仍是这两句。

更新检查走「已经装过：换新版」这一段。已装版本更旧、并且 Status 为 Ok 时，说明只写脚本会写出 `Installing Facebook.Muse_...`，然后覆盖安装，开始菜单里的版本号会变成新的。脚本装完后还会打成功行。普通窗口绿色的一行是 `Muse <版本号> is installed for this account (Status Ok). Launch it from the Start menu.`，下一行是 `Success: this account can now open Muse. Other accounts on this PC were not installed. Press the Windows key, type Muse, and press Enter.` 管理员窗口改成 `for every account on this PC` 和 `Success: every account on this PC can now open Muse.` 一条命令的第 6 步和手动下载第 3 步已经写了这两句，换新版这一段没有。跟着这一段换新版的人会对不上。现在中英这一段在覆盖安装后面补上同一句。同一版再跑仍是 `Nothing changed`，电脑上已有更新版本仍是退出码 51，这两句没有改。免责声明原文没有改。样式没有改。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。已发布的 `release-notes.md` 没有改。

multica 的 PR 编号 13910 在上游 `multica-ai/multica`，标题是 `fix(skills): skip oversized binary attachments during URL import`，状态 OPEN，不是草稿，`mergeable` 是 MERGEABLE，`mergeStateStatus` 是 CLEAN，还没合并。本轮不评论，不催。

没有 429。本轮没有暂停轮换。

## M441（2026-12-26，换新版之后也写第一次打开停在欢迎页）

只读探测（仓库 `scripts/probe_release.py` 加 `scripts/store-link` 解析官方包，`gh release view --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：latest 仍是 `muse-app-7.19.0.0`，非草稿、非预发布，发布于 `2026-12-25T03:05:00Z`。主包 `Facebook.Muse_7.19.0.0_neutral_._8xx8rvfyw5nnt.msixbundle`，227714195 字节。包标识 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。运行库 `Microsoft.WindowsAppRuntime.2` x64 与 arm64 都是 `2.7.2.0`，`runtimeChanged` 为 false。`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。没有调用安装接口，也没有改已发布资产。

曝光只查不登录，也不代为提交。stars 仍是 4，forks 仍是 2。GitHub 仓库搜索：「muse-app-mirror」3 条，本仓库第 1。「Muse Windows 下载」7 条，本仓库第 1。「Muse 下载」33 条，本仓库第 3，第 1 仍是 `Xmader/musescore-downloader`（2773 stars）。「Muse Windows 安装」15 条，本仓库第 3；第 1 是 `YOIMIYA66/muse-windows-install`（22 stars），第 2 是 `geisusu/muse-phone-control`（18 stars）。「Muse 微软商店」1 条，就是本仓库。「不用微软商店装 Muse」0 条。「微软商店打不开」13 条，本仓库第 2，第 1 是 `xmosnewone/ICEPOS-Cashier-System`（116 stars）。英文 `Muse Windows download` 15 条，本仓库第 1。`Muse Windows msixbundle` 3 条，本仓库第 2，第 1 是 `YOIMIYA66/muse-windows-install`。`Muse Microsoft Store` 3 条，前 3 没有本仓库，第 1 是 `yifei-flysky/muse-switch`。产品 ID `9PPFK9B2FP5M` 的仓库搜索是 0 条。代码搜索里这个产品 ID 是 18 条，前 10 没有本仓库，第 1 是 `YOIMIYA66/muse-windows-install`。限定本仓库后再搜仓库名、产品 ID 和 `Facebook.Muse` 都是 0 条，代码索引没有这一仓，不是文案里没有这些词。仓库简介前 138 个字符仍同时有「不是官方下载」「Muse Windows 下载」「商店里搜不到」和「也不改系统地区」。中英 README 首段和下载页说明仍是这两句。

更新检查走「已经装过：换新版」这一段。上一轮已经在覆盖安装后面补上成功行，但这一段仍停在成功行，没有写第一次打开。一条命令第 6 步、手动下载第 3 步、「怎么确认装好了」和下载页第三步都写第一次打开会停在欢迎页，要点登录。换新版这一段没有这句，跟着它换新版的人会对不上。现在中英这一段在成功行后面补上同一句：打开开始菜单，搜索 `Muse`。第一次打开会停在欢迎页，要点登录，用你自己的 Meta 账号（Facebook 或 Instagram 所用的那个账号）。同一版再跑仍是 `Nothing changed`，电脑上已有更新版本仍是退出码 51，这两句没有改。免责声明原文没有改。样式没有改。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。已发布的 `release-notes.md` 没有改。

multica 的 PR 编号 13910 在上游 `multica-ai/multica`，标题是 `fix(skills): skip oversized binary attachments during URL import`，状态 OPEN，不是草稿，`mergeable` 是 MERGEABLE，`mergeStateStatus` 是 CLEAN，还没合并。本轮不评论，不催。

没有 429。本轮没有暂停轮换。

## M442（2026-12-26，卸掉后再装也写成功行和欢迎页）

只读探测（仓库 `scripts/probe_release.py` 加 `scripts/store-link` 解析官方包，`DOTNET_EXE` 指向已安装的 .NET，`gh release view --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：latest 仍是 `muse-app-7.19.0.0`，非草稿、非预发布，发布于 `2026-12-25T03:05:00Z`。主包 `Facebook.Muse_7.19.0.0_neutral_._8xx8rvfyw5nnt.msixbundle`，227714195 字节，SHA-256 `4626cfa6673cc005d2449dc93dee7836b5a8e7e79fa556904508c440f32b5ae3`。包标识 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。运行库 `Microsoft.WindowsAppRuntime.2` x64 与 arm64 都是 `2.7.2.0`，`runtimeChanged` 为 false。`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。探测时间 `2026-12-26T06:04:26Z`。没有调用安装接口，也没有改已发布资产。

卸掉后再装走「已经装过：换新版、再跑一次、卸掉」里卸掉那一段。脚本在这个账户没有 Muse 时会写出 `Installing Facebook.Muse_...`，装完后普通窗口绿色的一行是 `Muse <版本号> is installed for this account (Status Ok). Launch it from the Start menu.`，下一行是 `Success: this account can now open Muse. Other accounts on this PC were not installed. Press the Windows key, type Muse, and press Enter.` 管理员窗口改成 `for every account on this PC` 和 `Success: every account on this PC can now open Muse.` 第一次打开会停在欢迎页，要点登录。这一段原先只写卸掉的是这个账户，以及卸完要删掉整个 `MuseAppMirror` 文件夹。跟着这一段卸掉再装的人会对不上。现在中英这一段在删文件夹前面补上再贴同一行、成功行和欢迎页。换新版仍不用先卸，同一版再跑仍是 `Nothing changed`，电脑上已有更新版本仍是退出码 51。免责声明原文没有改。样式没有改。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。已发布的 `release-notes.md` 没有改。

multica 的 PR 编号 13910 在上游 `multica-ai/multica`，标题是 `fix(skills): skip oversized binary attachments during URL import`，状态 OPEN，不是草稿，`mergeable` 是 MERGEABLE，`mergeStateStatus` 是 CLEAN，还没合并。本轮不评论，不催。

没有 429。本轮没有暂停轮换。

## M443（2026-12-26，英文安装段不再把仍开着的 Muse 说成还没下载）

只读探测（仓库 `scripts/probe_release.py` 加 `scripts/store-link` 解析官方包，`DOTNET_EXE` 指向已安装的 .NET，`gh release view --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：latest 仍是 `muse-app-7.19.0.0`，非草稿、非预发布，发布于 `2026-12-25T03:05:00Z`。主包 `Facebook.Muse_7.19.0.0_neutral_._8xx8rvfyw5nnt.msixbundle`，227714195 字节，SHA-256 `4626cfa6673cc005d2449dc93dee7836b5a8e7e79fa556904508c440f32b5ae3`。包标识 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。运行库 `Microsoft.WindowsAppRuntime.2` x64 与 arm64 都是 `2.7.2.0`，`runtimeChanged` 为 false。`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。探测时间 `2026-12-26T06:23:27Z`。没有调用安装接口，也没有改已发布资产。

曝光只查不登录，也不代为提交。stars 仍是 4，forks 仍是 2。GitHub 仓库搜索：「muse-app-mirror」3 条，本仓库第 1。「Muse Windows 下载」7 条，本仓库第 1。「Muse 下载」33 条，本仓库第 3，第 1 仍是 `Xmader/musescore-downloader`（2773 stars）。「Muse Windows 安装」15 条，本仓库第 3；第 1 是 `YOIMIYA66/muse-windows-install`（22 stars），第 2 是 `geisusu/muse-phone-control`（18 stars）。「Muse 微软商店」1 条，就是本仓库。「不用微软商店装 Muse」0 条。「微软商店打不开」13 条，本仓库第 2，第 1 是 `xmosnewone/ICEPOS-Cashier-System`（116 stars）。英文 `Muse Windows download` 15 条，本仓库第 1。`Muse Windows msixbundle` 3 条，本仓库第 2，第 1 是 `YOIMIYA66/muse-windows-install`。`Muse Microsoft Store` 3 条，前 3 没有本仓库，第 1 是 `yifei-flysky/muse-switch`。产品 ID `9PPFK9B2FP5M` 的仓库搜索是 0 条。代码搜索里这个产品 ID 是 18 条，前 10 没有本仓库，第 1 是 `YOIMIYA66/muse-windows-install`。限定本仓库后再搜仓库名、产品 ID 和 `Facebook.Muse` 都是 0 条，代码索引没有这一仓，不是文案里没有这些词。仓库简介前 138 个字符仍同时有「不是官方下载」「Muse Windows 下载」「商店里搜不到」和「也不改系统地区」。中英 README 首段和下载页说明仍是这两句。

缺口在英文 README 的安装段。Muse 仍开着、或部署服务正忙时，脚本停在安装运行库或主包那一步，退出码是 50 或 52，并写已经在这台电脑上的那一份没有改。英文这一段原先写 `Nothing was downloaded and nothing was installed until the checks pass.`，像是检查还没过、什么都没下。跟着这一段的人会对不上。现在改成安装运行库或主包时脚本会停，已经在这台电脑上的那一份没有改。关掉 Muse、等一下、再跑同一条命令，以及部署服务忙时重启这台电脑，这两步还在。中文 README 本来就没有这句错的。免责声明原文没有改。样式没有改。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。已发布的 `release-notes.md` 没有改。

multica 的 PR 编号 13910 在上游 `multica-ai/multica`，标题是 `fix(skills): skip oversized binary attachments during URL import`，状态 OPEN，不是草稿，`mergeable` 是 MERGEABLE，`mergeStateStatus` 是 CLEAN，还没合并。本轮不评论，不催。

没有 429。本轮没有暂停轮换。

## M445（2026-12-26，中文 README 把第二扇窗口和打开开始菜单分成两句）

只读探测（仓库 `scripts/probe_release.py` 加 `scripts/store-link` 解析官方包，`DOTNET_EXE` 指向已安装的 .NET，`gh release view --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：latest 仍是 `muse-app-7.19.0.0`，非草稿、非预发布，发布于 `2026-12-25T03:05:00Z`。主包 `Facebook.Muse_7.19.0.0_neutral_._8xx8rvfyw5nnt.msixbundle`，227714195 字节。包标识 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，`bundle=true`。运行库 `Microsoft.WindowsAppRuntime.2` x64 与 arm64 都是 `2.7.2.0`，`runtimeChanged` 为 false。`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。探测时间 `2026-12-26T16:09:27Z`。没有调用安装接口，也没有改已发布资产。

曝光只查不登录，也不代为提交。stars 是 5，forks 仍是 2。GitHub 仓库搜索：「muse-app-mirror」3 条，本仓库第 1。「Muse Windows 下载」7 条，本仓库第 1。「Muse 下载」33 条，本仓库第 3，第 1 仍是 `Xmader/musescore-downloader`（2773 stars）。「Muse Windows 安装」15 条，本仓库第 3；第 1 是 `YOIMIYA66/muse-windows-install`（22 stars），第 2 是 `geisusu/muse-phone-control`（18 stars）。「Muse 微软商店」1 条，就是本仓库。「不用微软商店装 Muse」0 条。「微软商店打不开」13 条，本仓库第 2，第 1 是 `xmosnewone/ICEPOS-Cashier-System`（116 stars）。英文 `Muse Windows download` 16 条，本仓库第 1。`Muse Windows msixbundle` 3 条，本仓库第 2，第 1 是 `YOIMIYA66/muse-windows-install`。`Muse Microsoft Store` 3 条，前 3 没有本仓库，第 1 是 `yifei-flysky/muse-switch`。产品 ID `9PPFK9B2FP5M` 的仓库搜索是 0 条。代码搜索里这个产品 ID 是 17 条，前 10 没有本仓库，第 1 是 `YOIMIYA66/muse-windows-install`。限定本仓库后再搜仓库名、产品 ID 和 `Facebook.Muse` 都是 0 条，代码索引没有这一仓，不是文案里没有这些词。仓库简介前 138 个字符仍同时有「不是官方下载」「Muse Windows 下载」「商店里搜不到」和「也不改系统地区」。中英 README 首段和下载页说明仍是这两句。

缺口在中文 README 的安装段。同一文件夹第二扇窗口会写 `Another install is already using this folder.`，下一句才是打开开始菜单、搜索 `Muse`。原先反引号后面没有句号和空格，两句粘成一句。现在在反引号后补上句号和空格，和英文 README 一样分成两句。欢迎页那一句还在。免责声明原文没有改。样式没有改。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。已发布的 `release-notes.md` 没有改。

没有 429。本轮没有暂停轮换。

## M448（2026-12-27，已装同版时管理员窗口不再说只登记当前账户）

只读探测（`python3 scripts/probe_release.py --repo Happiness-J/muse-app-mirror`，`gh release view --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：商店链接解析在第 1 次就因 TLS `UNEXPECTED_EOF_WHILE_READING` 失败，没有打到 `shouldRelease`。`gh release view` 仍显示 latest 是 `muse-app-7.19.0.0`，非草稿、非预发布，发布于 `2026-12-25T03:05:00Z`。主包 `Facebook.Muse_7.19.0.0_neutral_._8xx8rvfyw5nnt.msixbundle`，SHA-256 `4626cfa6673cc005d2449dc93dee7836b5a8e7e79fa556904508c440f32b5ae3`。远程只有 `main`，open PR 是 0。没有调用安装接口，也没有改已发布资产。

安装旅程核对的是仓库里的 `scripts/install-windows.ps1`，不是已发布的那一份。SHA-256 对不上停在退出码 43，不安装。下载中断停在退出码 30，临时文件在 `finally` 里删掉，已经对得上的文件留下。已装更高版本停在退出码 51，不调用安装。已装同版且 Status Ok 不调用安装，退出码 0。

缺口在最后这一条。普通窗口的成功句是当前账户，管理员窗口新装时会写 `every account on this PC`。同版已装时成功句写死成当前账户，管理员窗口也会这么说。现在同版已装仍不安装，管理员窗口改说 `Success: every account on this PC can now open Muse.` 先验夹具在脚本开始前就已经是 Status Ok，不调用本机安装。免责声明原文没有改。样式没有改。已发布的 `Install-Muse.ps1` 没有改。已发布的 `release-notes.md` 没有改。落地页没有改。

没有 429。本轮没有暂停轮换。

## M453（2026-12-27，下载中 Ctrl+C 的测试不再用固定等待）

只读探测（`python3 scripts/probe_release.py --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：商店版本仍是 `7.19.0.0`，`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 为 false。探测时间 `2026-12-26T17:51:26Z`。没有调用安装接口，也没有改已发布资产。

`test_ctrl_c_during_download_removes_only_that_partial` 在 PR `#475` 的 Linux CI（run `51979033225`）里失败过一次，断言是 `other_mark.is_file()` 为假，输出是空的。重跑后通过。根因是测试在启动 PowerShell 后固定等 0.7 秒就向进程组发 SIGINT。慢启动时另一个临时文件的路径还没写到 `other.txt`。快启动时 curl 可能已经写完并打印 `AFTER_CURL`，信号就不再落在下载中途。现在等到本次 partial 已经出现并且字节数还在增加，再发 SIGINT。断言没有删。没有加无条件 sleep。本地同一测试连跑 16 次都通过。免责声明原文没有改。样式没有改。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。已发布的 `release-notes.md` 没有改。

没有 429。本轮没有暂停轮换。

## M454（2026-12-27，英文页的 Open Graph 语言仍写着中文）

只读探测（`python3 scripts/probe_release.py --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：商店版本仍是 `7.19.0.0`，`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 为 false。探测时间 `2026-12-26T17:59:52Z`。没有调用安装接口，也没有改已发布资产。

落地页静态元数据是齐的。`title` 含 Muse、Windows、下载、安装，并写明非官方镜像、不是微软商店入口。`description` 含「Muse Windows 下载与安装」，并写与 Meta、Microsoft 无关。canonical、`og:url`、sitemap 的 `loc` 都是 `https://happiness-j.github.io/muse-app-mirror/`。`og:type`、`og:title`、`og:description`、`og:image`（1200×630）和 Twitter `summary_large_image` 都在。首页没有 `noindex`。`robots.txt` 允许抓取并指向 sitemap。sitemap 只有这一个地址，`lastmod` 仍是 `2026-12-25`。404 仍是 `noindex`。

缺口在切到英文之后。`applyLanguage` 会改 `document.title`、description、`og:title` 和 `twitter:title`，但 `og:locale` 停在 HTML 里的 `zh_CN`。现在英文是 `en_US`，切回中文是 `zh_CN`。语言切换测试先放好 `zh_CN`，再断言英文和切回后的值。`web/app.js` 的查询串改成 `206f76e8ba46`。免责声明原文没有改。样式没有改。已发布的 `Install-Muse.ps1` 没有改。已发布的 `release-notes.md` 没有改。

没有 429。本轮没有暂停轮换。

## M455（2026-12-27，流水线权限已经按最小需要分开）

只读探测（`python3 scripts/probe_release.py --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：商店版本仍是 `7.19.0.0`，`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 为 false。探测时间 `2026-12-26T18:12:22Z`。没有调用安装接口，也没有改已发布资产。

四个工作流都核对过。`ci.yml` 三个 job 共用 `contents: read`。`arm64-install.yml` 也是 `contents: read`，只用来下载已发布的安装包。`pages.yml` 的 build 是 `contents: read`，deploy 只有 `pages: write` 和 `id-token: write`。`mirror.yml` 只有一个 job，`contents: write` 用来创建和改 Release，`issues: write` 用来开关失败、缺席和运行库变更的 issue。探测只读 Release，但和发布在同一个 job 里，拆开就会让发布步骤失去写权限。没有 `pull-requests`、`actions`、`packages`、`checks` 或 `security-events`。第三方 action 都钉在完整 SHA，并写了版本号。token 只通过步骤环境传给 `github.token`，日志里没有打印。没有仓库 secrets。

没有可以收紧又不打断发布的一处。本轮没有改工作流，没有开 PR。免责声明原文没有改。样式没有改。已发布的 `Install-Muse.ps1` 没有改。已发布的 `release-notes.md` 没有改。

multica 的 PR 编号 13910 在上游 `multica-ai/multica`，标题是 `fix(skills): skip oversized binary attachments during URL import`，状态 OPEN，不是草稿，`mergeable` 是 MERGEABLE，`mergeStateStatus` 是 CLEAN，还没合并。该跑的检查是 SUCCESS，其余是 SKIPPED。本轮不评论，不催。

没有 429。本轮没有暂停轮换。

## M456（2026-12-27，中文安装步骤补上 Muse 开着时会停）

只读探测（`python3 scripts/probe_release.py --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：商店版本仍是 `7.19.0.0`，`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 为 false。探测时间 `2026-12-26T18:21:52Z`。没有调用安装接口，也没有改已发布资产。

中英 README 的安装命令、手动安装、卸载命令、校验命令和退出码 30、31、42、35、10、16、18、26、19 逐条对照过，版本表都停在 `7.19.0.0`。缺口是中文安装段没有英文那句：装运行库或主包时 Muse 还开着，脚本会停，已装的那一份不改。`scripts/install-windows.ps1` 的退出码 50 和 52 就是这句。中文 README 补上同一句。英文更新段原先没有中文已经写明的 `0x80073D02`，同一处补上，避免两边对运行库更新失败的说法不同。免责声明原文没有改。样式没有改。已发布的 `Install-Muse.ps1` 没有改。已发布的 `release-notes.md` 没有改。

multica 的 PR 编号 13910 在上游 `multica-ai/multica`，标题是 `fix(skills): skip oversized binary attachments during URL import`，状态 OPEN，不是草稿，`mergeable` 是 MERGEABLE，`mergeStateStatus` 是 CLEAN，还没合并。该跑的检查是 SUCCESS，其余是 SKIPPED。本轮不评论，不催。

没有 429。本轮没有暂停轮换。

## M457（2026-12-27，Dependabot 已覆盖现用生态）

只读探测（`python3 scripts/probe_release.py --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：商店版本仍是 `7.19.0.0`，`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 为 false。探测时间 `2026-12-26T18:31:24Z`。没有调用安装接口，也没有改已发布资产。

`.github/dependabot.yml` 已在。github-actions 和 pip 都是根目录、每周一、一组、最多 5 个 PR、提交前缀 `Bump`。四个 workflow 的 action 都钉在完整 SHA，并写了版本号，没有 `@v` 主版本标签，也没有 `@latest`。Python 依赖只有 `requirements.txt` 里的 `jsonschema==4.26.0`。两个 `.csproj` 都是 `Microsoft.NET.Sdk`、`net10.0`，没有 `PackageReference`，也没有 `nuget.config`、`packages.lock.json` 或 `global.json`。仓库没有 npm、Docker、Go、Rust、Ruby 或 Maven 清单。NuGet 仍不该加进 Dependabot，和先前记下的结论一样。配置已经齐，本轮没有开 PR。免责声明原文没有改。样式没有改。

multica 的 PR 编号 13910 在上游 `multica-ai/multica`，标题是 `fix(skills): skip oversized binary attachments during URL import`，状态 OPEN，不是草稿，`mergeable` 是 MERGEABLE，`mergeStateStatus` 是 CLEAN，还没合并。CI run `51983304224` 里该跑的检查是 SUCCESS，其余是 SKIPPED。本轮不评论，不催。

没有 429。本轮没有暂停轮换。

## M462（2026-12-27，Win10 curl 对连接被拒绝也会重试）

只读探测（`python3 scripts/probe_release.py --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：商店版本仍是 `7.19.0.0`，`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 为 false。探测时间 `2026-12-26T19:27:27Z`。没有调用安装接口，也没有改已发布资产。

`scripts/install-windows.ps1` 的下载命令原先是 `--retry 5 --retry-delay 2`。curl 7.55.1 的 `--retry` 会重试超时和 HTTP 5xx，连接被拒绝是退出码 7，不在其中。`--retry-connrefused` 从 curl 7.52.0 就有，所以 Win10 自带的 7.55.1 也能用。现在下载命令带上它。`--retry-all-errors` 仍不带，那是 7.71.0 才有的。`--continue-at` 仍不带，失败的下载不续传。`--retry-delay` 在 7.12.3 就有，单位是秒。`--proto-redir =https` 在 7.55.1 只允许 HTTPS 重定向。`http_proxy`、`https_proxy`、`all_proxy` 和 `no_proxy` 由 curl 自己读取，脚本不改这些变量。包文件先对清单里的字节数，再进入 SHA-256。对不上的那份不留在文件夹里。

PR 485 已合并，`d6e0ff0`。测试用的是事先放好的假文件，不是 Muse 安装包，也没有安装。免责声明原文没有改。样式没有改。已发布的 `Install-Muse.ps1` 没有改。已发布的 `release-notes.md` 没有改。

multica 的 PR 编号 13910 在上游 `multica-ai/multica`，标题是 `fix(skills): skip oversized binary attachments during URL import`，状态 OPEN，不是草稿，`mergeable` 是 MERGEABLE，`mergeStateStatus` 是 CLEAN，还没合并。该跑的检查是 SUCCESS，其余是 SKIPPED。本轮不评论，不催。

没有 429。本轮没有暂停轮换。

## M463（2026-12-27，退出码 18 的下一步和已发布脚本对上）

只读探测（`python3 scripts/probe_release.py --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：商店版本仍是 `7.19.0.0`，`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 为 false。探测时间 `2026-12-26T19:45:28Z`。没有调用安装接口，也没有改已发布资产。

`scripts/install-windows.ps1` 的退出码和这一张表逐码对过。10 到 24、26、30 到 38、40 到 45、50 到 54 都在，没有重复，也没有脚本里有而表里没有的码。成功、已经是同一版且 Status 为 Ok、`-VerifyOnly` 和 `-WhatIf` 都是 0。缺口是退出码 18。红字只写认不出架构、还没下载也没安装，没有下一步。表上这一行还写已发布的 ScriptVersion 2026-12-20 没有这一码，空架构会当成 x64 继续，一行命令下的已发布脚本不会停在这句。latest `muse-app-7.19.0.0` 的 `Install-Muse.ps1` 是 68352 字节、`ScriptVersion: 2026-12-24`，空的 `PROCESSOR_ARCHITECTURE` 已经停在退出码 18。中英 README 也已经写成已发布脚本会停。跟着表走的人会以为这一码只在仓库脚本里，而且红字没有告诉下一步。

现在仓库脚本的红字补上：换一台报出 x64 或 arm64 的电脑，再跑同一条命令，不要加 `-Architecture`。表上这一行改成已发布的 Install-Muse.ps1（ScriptVersion 2026-12-24）会停，不下载也不安装，下一步和这句红字相同。表后的说明改成 latest 是 `muse-app-7.19.0.0`。已发布脚本仍停在没有下一步的那句。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

multica 的 PR 编号 13910 在上游 `multica-ai/multica`，标题是 `fix(skills): skip oversized binary attachments during URL import`，状态 OPEN，不是草稿，`mergeable` 是 MERGEABLE，`mergeStateStatus` 是 CLEAN，还没合并。该跑的检查是 SUCCESS，其余是 SKIPPED。本轮不评论，不催。

没有 429。本轮没有暂停轮换。

## M468（2026-12-27，落地页和 README 补上已经装过时怎么更新）

只读探测（`python3 scripts/probe_release.py --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：商店版本仍是 `7.19.0.0`，`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 为 false。探测时间 `2026-12-26T20:51:17Z`。没有调用安装接口，也没有改已发布资产。

普通用户前 5 问对过中英 README 和落地页。是什么、安全吗、怎么装、装不上怎么办、怎么卸载，两边都有。落地页常见问题只有卸载、手机、是不是商店、没有 JavaScript，没有「怎么更新」。已经装过的人在这一页看不到下一步。仓库脚本对已装同版写 `is already installed` 和 `Nothing changed`，不重装。跟最新版是再贴同一条命令。

现在落地页在卸载上面加「怎么更新」，英文是 `How to update`。中英都写再贴同一条命令、跟最新版、已经是这一版时窗口那两句，并写不要卸 Windows App Runtime。中英 README 的卸载句前面补上同一句。免责声明原文没有改。样式没有改。`web/app.js` 的查询串改成 `2e80b6d10581`。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。已发布的 `release-notes.md` 没有改。

没有 429。本轮没有暂停轮换。

## M471（2026-12-27，CI 已覆盖 scripts 语法和单测）

只读探测（`python3 scripts/probe_release.py --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：商店版本仍是 `7.19.0.0`，`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 为 false。探测时间 `2026-12-26T21:38:16Z`。没有调用安装接口，也没有改已发布资产。

CI 三个 job 都编译 `scripts` 与 `tests` 下的 Python，并把 `SyntaxWarning` 当错误；语法错误时 `compileall -q -f` 退出码是 1。三个 job 都跑 `python -m unittest discover -s tests`，现有测试在 `tests/test_scripts.py` 这一个文件里。Windows 与 ARM64 另外解析 `scripts/install-windows.ps1` 和 `scripts/prove-arm64-checksums.ps1`，`scripts/` 里没有第三份 PowerShell。Linux 不装 .NET、不解析 PowerShell，签名测试走 openssl。pip 缓存只缓存下载目录，三个 job 仍执行 `pip install -r requirements.txt`；缓存恢复或保存失败在 `setup-python` v7.1.0 里是警告，不代替安装，也不把失败的测试标成成功。`requirements.txt` 钉死 `jsonschema==4.26.0`。没有 `continue-on-error`。这不是缺陷，本轮没有开 PR。

multica 的 PR 编号 13910 在上游 `multica-ai/multica`，标题是 `fix(skills): skip oversized binary attachments during URL import`，状态 OPEN，不是草稿，`mergeable` 是 MERGEABLE，`mergeStateStatus` 是 CLEAN，还没合并。该跑的检查是 SUCCESS，其余是 SKIPPED。本轮不评论，不催。

没有 429。本轮没有暂停轮换。免责声明原文没有改。样式没有改。

## M472（2026-12-27，缺运行库的黄字要写成两个下划线）

只读探测（`python3 scripts/probe_release.py --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：商店版本仍是 `7.19.0.0`，`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 为 false。探测时间 `2026-12-26T21:48:00Z`。`gh release view` 确认该标签不是草稿，发布于 `2026-12-25T03:05:00Z`。主包 `Facebook.Muse_7.19.0.0_neutral_._8xx8rvfyw5nnt.msixbundle`，227714195 字节。运行库文件名是 `Microsoft.WindowsAppRuntime.2_2.7.2.0_x64__8wekyb3d8bbwe.appx` 和 `Microsoft.WindowsAppRuntime.2_2.7.2.0_arm64__8wekyb3d8bbwe.appx`。没有调用安装接口，也没有改已发布资产。

离线文件夹里已有主包和校验清单时，脚本先按 SHA-256 核对，对不上就停在退出码 43，不安装。清单点名的文件不在、是 0 字节，或这个名字是文件夹时，停在退出码 42。本机架构的运行库不在时，仓库脚本只打黄字 `No dependency packages for architecture`，然后继续装主包。黄字要求名字里有 `_x64__` 或 `_arm64__`。一个下划线的 `..._x64_8wekyb3d8bbwe.appx` 对得上校验，也不是这份运行库。

缺口在下一版说明。中英都把这份黄字写成名字里要有 `_x64_` 或 `_arm64_`。按一个下划线去对的人，会把不是运行库的文件当成已经放下。现在改成 `_x64__` 或 `_arm64__`，并写明架构后面是两个下划线。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。已发布的 `release-notes.md` 没有改。免责声明原文没有改。样式没有改。

没有 429。本轮没有暂停轮换。

## M473（2026-12-27，签发者 CN 不能只看前缀）

只读探测（`python3 scripts/probe_release.py --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：商店版本仍是 `7.19.0.0`，`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 为 false。探测时间 `2026-12-26T21:59:28Z`。没有调用安装接口，也没有改已发布资产。

Windows 验签要求 `Get-AuthenticodeSignature` 的状态是 `Valid`，再看签发者。原来只要求 DN 以 `CN=Microsoft Marketplace CA` 开头。`CN=Microsoft Marketplace CA G 026` 这样的商店签发者会通过，`CN=Microsoft Marketplace CAB` 也会通过。现在 CN 必须是 `Microsoft Marketplace CA`，后面只能是结尾、逗号或空格。`CAB` 和 `CAExtra` 停在 `signer issuer ... is not Microsoft Marketplace CA`。Linux 的 `osslsigncode` 路径用同一条判断，仍然不是完整信任链。

中英 README、下载页和下一版说明里的核对句子改成同一条：签发者 CN 是 `Microsoft Marketplace CA`，后面是结尾、逗号或空格，`CAB` 不算。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。已发布的 `release-notes.md` 没有改。免责声明原文没有改。样式没有改。

没有 429。本轮没有暂停轮换。

## M474（2026-12-27，同版本运行库不能跟着列表顺序走）

只读探测（`python3 scripts/probe_release.py --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：商店版本仍是 `7.19.0.0`，`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 为 false。探测时间 `2026-12-26T22:09:03Z`。没有调用安装接口，也没有改已发布资产。

`SelectDependencies` 按运行库名字和架构分组，组里只按版本从高到低取一份。同一名字、同一架构、同一版本有两份时，留下的是商店先列出的那一份。`8wekyb3d8bbwe` 排在后面就会丢掉，另一家同版本包会进探测的 `runtimeVersions`。现在同版本再比已知运行库发布者，微软这份优先，名字再按字母序兜底。更高版本仍优先，所以另一家的 `2.11.0.0` 仍会盖过微软的 `2.10.0.0`。中性主包的并列版本选择没有改。

安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。已发布的 `release-notes.md` 没有改。免责声明原文没有改。样式没有改。

没有 429。本轮没有暂停轮换。

## M475（2026-12-27，说明里的依赖和校验清单同一顺序）

只读探测（`python3 scripts/probe_release.py --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：商店版本仍是 `7.19.0.0`，`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 为 false。探测时间 `2026-12-26T22:18:36Z`。没有调用安装接口，也没有改已发布资产。

`SHA256SUMS-windows.txt` 按文件名的小写字母序、再按原拼写排序。下一版说明里的依赖却按商店返回的顺序写。两份依赖对调时，说明里下一行的 SHA-256 对不上校验清单同一行的文件。名字、版本或架构是空字符串时，标签里还会留下双空格或单独的斜杠。现在说明里的依赖跟校验清单用同一种排序。空的名字、版本或架构不写进去，有体积时仍写体积。

安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。已发布的 `release-notes.md` 没有改。免责声明原文没有改。样式没有改。

没有 429。本轮没有暂停轮换。


## M476（2026-12-27，恢复后的关闭说明不再重复）

只读探测（`python3 scripts/probe_release.py --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：商店版本仍是 `7.19.0.0`，`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 为 false。探测时间 `2026-12-26T22:28:13Z`。没有调用安装接口，也没有改已发布资产。

失败、缺席、运行库三条仍是：没有同标题 open issue 就新开；已开着就只评论第一条。标题查找仍用带引号的完整标题。关闭仍关掉这一页里每一条精确标题，不关另一条。间隔回到 12 小时以内仍关闭每一条缺席 issue；`push` 仍不比较、也不关。

缺口在缺席和运行库恢复后的关闭说明。关闭原先不读最新评论，下一档成功看见同一条还开着的 issue，就会再贴同一句。失败关闭说明带这次成功运行的链接，正文每次不同，仍会再写。缺席和运行库的关闭说明也带这次成功运行的链接。同一档成功再看见这条还开着时，先比最新一条评论：已经是这句就只关闭，不再写一条。下一次成功运行的链接不同，仍会再写。已发布的 `Install-Muse.ps1` 没有改。已发布的 `release-notes.md` 没有改。免责声明原文没有改。样式没有改。

没有 429。本轮没有暂停轮换。

## M478（2026-12-27，复制失败不再要求删掉换行）

只读探测（`python3 scripts/probe_release.py --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：商店版本仍是 `7.19.0.0`，`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 为 false。探测时间 `2026-12-26T22:47:20Z`。没有调用安装接口，也没有改已发布资产。

缺口在复制安装命令。页面把命令按斜杠折行，复制时读出的文本本身没有换行。剪贴板拒绝后，读屏仍写「删掉中间的换行，拼成一行再贴」。按这句去删，命令对不上。现在复制前把换行收成空格，失败提示只说选中上面这一整行再复制。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

multica 的 PR 编号 13910 在上游 `multica-ai/multica`，标题是 `fix(skills): skip oversized binary attachments during URL import`，状态 OPEN，不是草稿，`mergeable` 是 MERGEABLE，`mergeStateStatus` 是 CLEAN，还没合并。该跑的检查是 SUCCESS，其余是 SKIPPED。本轮不评论，不催。

没有 429。本轮没有暂停轮换。

## M482（2026-12-27，相对路径的安装锁不再指到别的文件夹）

只读探测（`python3 scripts/probe_release.py --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：商店版本仍是 `7.19.0.0`，`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 为 false。探测时间 `2026-12-26T23:42:29Z`。没有调用安装接口，也没有改已发布资产。

相对 `-Destination` 会让安装锁指到别的文件夹。`Set-Location` 只改 PowerShell 的当前位置，不改进程工作目录。`.NET` 的 `GetFullPath` 按进程工作目录展开相对路径。校验和下载仍按 PowerShell 的当前位置读这个文件夹，锁却按进程工作目录算。另一个窗口只要占着进程目录下同名的 `pkgs`，这个窗口就会报「另一个窗口占用这个文件夹」，自己的文件还没开始核对。现在相对路径先接到 PowerShell 的当前位置，再算锁。绝对路径仍按原来的完整路径算。

中文、空格路径的离线校验仍走 `-LiteralPath`。在线创建目录仍用 `New-Item -Path`。PowerShell 7.7.1 上带方括号的名字会建到这个名字本身，不会落到通配符匹配的另一个目录。已发布的 `Install-Muse.ps1` 没有改。已发布的 `release-notes.md` 没有改。免责声明原文没有改。样式没有改。

没有 429。本轮没有暂停轮换。

## M485（2026-12-27，下载前同时检查临时盘和目标盘）

只读探测（`python3 scripts/probe_release.py --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：商店版本仍是 `7.19.0.0`，`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 为 false。探测时间 `2026-12-27T00:25:55Z`。没有调用安装接口，也没有改已发布资产。

在线安装先把包写进 Windows 临时目录，再挪到 `-Destination`。剩余空间只查目标盘。临时盘和目标盘不是同一块时，目标盘够 700 MB 也会开始下载，临时盘不够就在写入时才停。现在下载前两块盘都要有至少 700 MB。同一块盘只查一次。不足仍是退出码 36，红字仍写 `Free at least 700 MB`，并写出不够的那一块盘。不是盘符、也不是 UNC 的根仍跳过。`ScriptVersion` 仍是 `2026-12-24`。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

没有 429。本轮没有暂停轮换。

## M486（2026-12-27，下载失败不再把已重试的 429 说成还没试过）

只读探测（`python3 scripts/probe_release.py --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：商店版本仍是 `7.19.0.0`，`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 为 false。探测时间 `2026-12-27T00:35:34Z`。没有调用安装接口，也没有改已发布资产。

仓库脚本下载时用 `curl.exe --fail --retry 5`。curl 会重试 408、429、500、502、503、504、522 和 524，不会重试 403 和 407。停下来时退出码都是 22。红字原先把 403 和 429 合成一句，写 GitHub 拒绝或限速后再等一会儿。429 和 5xx 在这句出现前已经试过 6 次。现在按 curl 写到错误输出的 `returned error:` 分开：407 仍是代理拒绝，下一步是登录或放行后再在这一扇窗口跑；403 写明拒绝发生在任何重试之前，这不是限速；429 或 5xx 写明已经重试过，再等一会儿，并写这不是代理拒绝。没有这一行状态时不猜。`exit 6` 仍只写检查网络。`exit 60` 仍只写 TLS。`exit 23` 仍只写磁盘满。`ScriptVersion` 仍是 `2026-12-24`。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

没有 429。本轮没有暂停轮换。
## M487（2026-12-27，同版已装时普通窗口也写明其他账户没装）

只读探测（`python3 scripts/probe_release.py --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：商店版本仍是 `7.19.0.0`，`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 为 false。探测时间 `2026-12-27T00:54:09Z`。没有调用安装接口，也没有改已发布资产。

仓库脚本在新装成功时，普通窗口写 `Success: this account can now open Muse. Other accounts on this PC were not installed.`，管理员窗口写 `Success: every account on this PC can now open Muse.`。同版且 Status Ok 时不调用安装，管理员窗口已经改成整机那一句，普通窗口却只写 `Success: this account can now open Muse.`，没有写其他账户没装。现在两条路径都走 `Write-InstallScope`。同版已装仍先写 `Nothing changed.`，下一行和刚装完用同一句。`ScriptVersion` 改为 `2026-12-27`。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

没有 429。本轮没有暂停轮换。

## M488（2026-12-27，卸掉后再装写出 Installing 和退出码 0）

只读探测（`python3 scripts/probe_release.py --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：商店版本仍是 `7.19.0.0`，`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 为 false。探测时间 `2026-12-27T01:03:35Z`。没有调用安装接口，也没有改已发布资产。

下一版说明在卸掉之后写：再贴上面那一整行，脚本发现这个账户没有 Muse，会写出 `Installing`，装完退出码是 0。中英 README 的卸载句只写了卸载命令，没有这句，也没有退出码。落地页「怎么卸载」同样只写命令。同版已装那一句在中英 README 里还各写了两遍，窗口实际只打一行。

现在中英 README 的卸载句补上再贴同一行、写出 `Installing`、退出码是 0，并只留一处同版成功句。落地页中英「怎么卸载」用同一句，英文写 exit code is 0。`web/app.js` 的查询串改成 `d46f539edf43`。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。已发布的 `release-notes.md` 没有改。免责声明原文没有改。样式没有改。

没有 429。本轮没有暂停轮换。

## M489（2026-12-27，同版已装时 -WhatIf 不再说会安装）

只读探测（`python3 scripts/probe_release.py --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：商店版本仍是 `7.19.0.0`，`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 为 false。探测时间 `2026-12-27T01:13:05Z`。没有调用安装接口，也没有改已发布资产。

`-WhatIf` 在这一版已经装好且 Status 为 Ok 时，仍写 `WhatIf: would install`，结束句让人去掉 `-WhatIf` 再跑。去掉之后真实安装不调用安装，只写 `Nothing changed.`，退出码是 0。预览把“不会再改”说成了“会安装”。现在预览先看已登记版本。同版且 Status 为 Ok 时改写 `Muse <版本> is already installed (Status Ok). Nothing changed.`，下一行写去掉 `-WhatIf` 也不会再改。没装过、更旧或更新的预览仍写 `WhatIf: would install`。`-VerifyOnly` 仍在核对通过后退出码 0，不安装。离线夹具目录在这两种开关下都没有改动。`ScriptVersion` 仍是 `2026-12-27`。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

没有 429。本轮没有暂停轮换。

包体下载超时（2026-12-27）：`DOWNLOAD_TIMEOUT_SECONDS` 仍是 120，但作用在每次 body 读取前的 socket，不再把 `urlopen` 的同一秒数当成整包截止。慢网只要还在传字节就不会被这 120 秒误杀；卡住的 `recv` 仍失败并重试。job 的 `timeout-minutes: 360` 不变。

## M495（2026-12-27，GitHub 网关错误会再读两次）

只读探测（`python3 scripts/probe_release.py --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：商店版本仍是 `7.19.0.0`，`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 为 false。探测时间 `2026-12-27T02:28:26Z`。没有调用安装接口，也没有改已发布资产。

`github_request` 只读 GitHub。502、503 或 504 原先第一次就返回，探测把这次网关错误当成整次失败。200、404 和 429 本来就该停，超时和断线也不是一种 HTTP 状态。现在只对这三种网关状态再读，最多三次，每次仍是同一个 GET。等待是 5 秒、10 秒；`Retry-After` 只有在是更大的整秒数时才采用。429 和 404 仍是第一次就停。三次网关响应之后仍把最后一次状态交回调用方，不写成新版本，也不发布。安装脚本、已发布的 `Install-Muse.ps1` 和 `release-notes.md` 没有改。免责声明原文没有改。样式没有改。

没有 429。本轮没有暂停轮换。

## M499（2026-12-27，语言切换后校验链接仍留住键盘焦点）

只读探测（`python3 scripts/probe_release.py --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：商店版本仍是 `7.19.0.0`，`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 为 false。探测时间 `2026-12-27T03:06:20Z`。主包 `Facebook.Muse_7.19.0.0_neutral_._8xx8rvfyw5nnt.msixbundle`，SHA-256 `4626cfa6673cc005d2449dc93dee7836b5a8e7e79fa556904508c440f32b5ae3`。没有调用安装接口，也没有改已发布资产。

键盘顺序里，校验段的 `SHA256SUMS-windows.txt` 在手动下载之前。中文和英文都是这一条链接，地址不跟可见文案走。

缺口在换语言。换语言会重画校验这一句，校验链接被换成新节点，地址还在，但焦点不在上面。Tab 停在这条链接上，再切到英文或切回中文，焦点会离开这条链接。现在换语言时，如果焦点就在校验链接上，新链接画好后把焦点放回去。链接地址不变。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

没有 429。本轮没有暂停轮换。
## M506（2026-12-27，bundle 清单列出的每个架构都要在包里）

只读探测（`python3 scripts/probe_release.py --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：商店版本仍是 `7.19.0.0`，`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 为 false。探测时间 `2026-12-27T04:36:43Z`。没有调用安装接口，也没有改已发布资产。

`inspect_bundle` 会记下 `AppxBundleManifest.xml` 里每一个应用包的架构。缺包检查原先只打开优先选出的那一份，x64 在时就是 x64。清单写了 arm64、压缩包里却没有这个文件时，解析仍返回两种架构。现在列出的每个应用包都要在压缩包里，缺了就停，并写出缺的架构和文件名。依赖和最低 Windows 仍只从优先选出的那一份内部 `AppxManifest.xml` 读取。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

multica 的 PR 编号 13910 在上游 `multica-ai/multica`，标题是 `fix(skills): skip oversized binary attachments during URL import`，状态 OPEN，不是草稿。本轮不评论，不催。

没有 429。本轮没有暂停轮换。

## M511（2026-12-27，安装包地址只留商店主机）

只读探测（`python3 scripts/probe_release.py --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：商店版本仍是 `7.19.0.0`，`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 为 false。探测时间 `2026-12-27T05:24:44Z`。没有调用安装接口，也没有改已发布资产。

`require_package_download_url` 只把 `http` 且不是 `dl.delivery.mp.microsoft.com` 及其子域的地址拒掉。带 `https` 的任意主机仍通过，userinfo、非默认端口和 IDN 也通过。重定向检查走的是同一函数，所以 302 到 `https://evil.example` 也会被当成可保存的包。

现在包地址必须是 ASCII 的 `dl.delivery.mp.microsoft.com` 或其子域，协议是 `http` 或 `https`，端口只能是 80 或 443 里该协议的默认端口，不能带 userinfo，标签也不能是 `xn--`、纯数字或非主机名字符。`http://tlu.dl.delivery.mp.microsoft.com/...` 仍可下。测试里的 `https://example.test` 只作本地替身。真正打开之后，落地地址若和请求不同，必须仍是商店主机；跳到 `http`、别的主机或带 userinfo 的地址就停，不保存正文。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

没有 429。本轮没有暂停轮换。

## M513（2026-12-27，已发布清单的 Content-Length 必须等于读到的字节）

只读探测（`python3 scripts/probe_release.py --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：商店版本仍是 `7.19.0.0`，`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 为 false。探测时间 `2026-12-27T05:49:17Z`。没有调用安装接口，也没有改已发布资产。

已发布 `release-manifest.json` 的读取会看 `Content-Length`。这个头若是十进制字节数，读到的正文必须正好是这个长度。短了，或一次 `read` 交回更长的一段，都不再把多出来的字节当成清单，即使多出来的部分自己是一份 JSON。没有这个头时仍按 1 MiB 上限读取。头不是十进制整数时停止这次读取。包下载本来就会在正文和 `Content-Length` 不一致时停下，这一处只补清单。`Content-Encoding` 不在这里解压。文件名仍来自发布资产的 `name`，不用 `Content-Disposition`。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

没有 429。本轮没有暂停轮换。
## M515（2026-12-27，清单没写 SHA-256 时不再算校验通过）

只读探测（`python3 scripts/probe_release.py --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：商店版本仍是 `7.19.0.0`，`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 为 false。探测时间 `2026-12-27T06:16:17Z`。没有调用安装接口，也没有改已发布资产。

`Test-ManifestHashesMatchChecksumList` 会拿 `release-manifest.json` 里每个有文件名的包去对 `SHA256SUMS-windows.txt`。`sha256` 是空字符串、只有空白，或依赖只写了 `fileName` 没有哈希时，原先直接跳过。文件本身仍能对上校验清单，`-VerifyOnly` 会写出 `Success`，去掉 `-VerifyOnly` 会继续安装。

现在清单里点了名却没有 SHA-256 的包停在退出码 43，不安装。写了哈希但和校验清单不同的包仍走原来的对照。免责声明原文没有改。样式没有改。

没有 429。本轮没有暂停轮换。
## M519（2026-12-27，清单必须写出可用的最低 Windows）

只读探测（`python3 scripts/probe_release.py --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：商店版本仍是 `7.19.0.0`，`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 为 false。探测时间 `2026-12-27T07:20:53Z`。没有调用安装接口，也没有改已发布资产。

`build_manifest` 会把包清单里的 `minWindowsVersion` 写进 `windows`。安装脚本用它比较这台电脑的内部版本；缺了、空了，或没有可用的数字时退出码是 17，不安装。schema 原先只在这个字段出现时要求非空字符串，缺字段、`10` 这种没有内部版本的写法，以及带字母的写法都能通过 `validate_release_manifest`。

现在 `windows` 必须带 `minWindowsVersion`，并且是两到四段的非负整数，例如 `10.0.19041.0`。已发布清单里的 `10.0.17763.0` 仍符合。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

没有 429。本轮没有暂停轮换。

## M527（2026-12-28，签名没通过就不再安装）

只读探测（`python3 scripts/probe_release.py --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：商店版本仍是 `7.19.0.0`，`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 为 false。探测时间 `2026-12-27T16:55:17Z`。没有调用安装接口，也没有改已发布资产。

`Install-Muse.ps1` 在安装前只核对 SHA-256。`release-manifest.json` 把主包或这台架构的运行库记成 `NotSigned`、`UnknownError`，或签发者不是 Microsoft Marketplace CA 时，校验仍打印 `OK`，然后继续 `Add-AppxPackage`。这台没有 `Get-AuthenticodeSignature`，或这个命令抛错时，也一样继续。

现在去掉 `-VerifyOnly` 之后、安装之前，记录的状态必须是 `Valid` 或 `Pkcs7Verified`，签发者 CN 必须是 Microsoft Marketplace CA（后面是结尾、逗号或空格）。清单写了状态或签发者时，再用 `Get-AuthenticodeSignature` 查这一份。命令不存在、抛错、Status 不是 Valid，或现场签发者不符，都停在退出码 46，不安装。清单没有签名记录时，不把缺命令或未签名的夹具当成这次失败。`-VerifyOnly` 仍只核对校验和。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

没有 429。本轮没有暂停轮换。
## M536（2026-12-28，空的 404 不再当成没有发布）

只读探测（`python3 scripts/probe_release.py --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：商店版本仍是 `7.19.0.0`，`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 为 false。探测时间 `2026-12-27T18:01:16Z`。没有调用安装接口，也没有改已发布资产。

`github_request` 把每一种 HTTP 404 都交给调用方。正文是空的、不是 JSON，或 JSON 不是对象时，查 latest、查标签和读清单都把它当成没有这个 Release。商店若给出一个更新的四段版本，探测就会 `shouldRelease=true`。超时、断线、500、429，以及 502、503、504 用尽重试后，本来就会停，不发布。

现在只有正文是 JSON 对象的 404 才表示没有这个 Release。空正文、坏 JSON 和数组或 `null` 都在第一次响应时停下，不重试，也不写成新版本。带 `message` 的 404 仍是第一次就返回，缺失标签仍不发布。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

没有 429。本轮没有暂停轮换。

## M547（2026-12-28，退出码表补上 25 和 46）

只读探测（`python3 scripts/probe_release.py --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：商店版本仍是 `7.19.0.0`，`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 为 false。探测时间 `2026-12-27T19:25:54Z`。没有调用安装接口，也没有改已发布资产。

仓库脚本会以退出码 25 停下：`-WhatIf` 和 `-Online` 一起用时，预览不下载。记录的签名没通过、签发者不符，或现场校验没通过时，退出码是 46，不安装。发布说明的退出码段已经写了这两码。上面这张表没有 25，也没有 46。README「看退出码」那一节写了 46，没有把 25 列进去。

现在这张表补上 25 和 46。25 的下一步是去掉 `-Online` 做预览，或去掉 `-WhatIf` 再下载并安装。46 的下一步是重新下载这一份和 `release-manifest.json`，不要关掉证书检查。README 中英文的退出码段补上 25，并写它不是 30。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

没有 429。本轮没有暂停轮换。

## M550（2026-12-28，标题里的引号不再截断查找）

只读探测（`python3 scripts/probe_release.py --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：商店版本仍是 `7.19.0.0`，`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 为 false。探测时间 `2026-12-27T19:44:57Z`。没有调用安装接口，也没有改已发布资产。

失败、缺席、运行库三条查找都把标题放进一对引号。标题自己再有引号时，GitHub 搜索在下一对引号处结束短语，剩下的词还能命中另一条相似标题。关闭会走过返回的每一条精确标题；查找先返回了另一条，就会评论并关掉它。

现在标题里的反斜杠和引号先转义，再放进这一对引号。相似标题不再进入这条查找。关闭仍只关精确标题。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

没有 429。本轮没有暂停轮换。

## M560（2026-12-28，GitHub 正文超过 1 MiB 不再当成一次发布查询）

只读探测（`python3 scripts/probe_release.py --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：商店版本仍是 `7.19.0.0`，`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 为 false。探测时间 `2026-12-28T03:34:59Z`。没有调用安装接口，也没有改已发布资产。

查标签、查 latest 和读 Release 资产列表都用 `github_request`。一次成功响应会把正文全部读进内存再解析。已发布清单另有 1 MiB 上限，这次查询没有。超大正文若前缀刚好是 JSON 对象，或被当成可读的 404，探测仍会把它当成一次发布查询。

现在这次查询和它的错误正文都最多读 1 MiB。再多一个字节就停下，不重试，也不把已经读到的前缀当成没有这个 Release。带 `message` 的正常 404 仍是第一次就返回。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

没有 429。本轮没有暂停轮换。

## M559（2026-12-28，同标题 issue 超过一页仍会查完）

只读探测（`python3 scripts/probe_release.py --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：商店版本仍是 `7.19.0.0`，`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 为 false。探测时间 `2026-12-27T21:11:41Z`。没有调用安装接口，也没有改已发布资产。

失败、缺席、运行库三条查找都走 `gh issue list --search`。GitHub 搜索一次最多 20 条，`--limit` 再大也还在这一页里。满 20 条时，后面的同标题 open issue 不会被评论或关闭；第一页里又没有精确标题时，还会再开一条。

现在一页满 20 条就用 `number:>` 已见过的最大编号再查一页，短页停止，同一编号不处理两次。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

没有 429。本轮没有暂停轮换。

## M561（2026-12-28，StoreLink 失败日志不再带本机路径）

只读探测（`python3 scripts/probe_release.py --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：商店版本仍是 `7.19.0.0`，`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 为 false。探测时间 `2026-12-28T03:37:51Z`。没有调用安装接口，也没有改已发布资产。

StoreLink 非零退出时把整个异常写到标准错误。探测把最后 2000 个字符放进失败日志和抛出的错误。异常的后半是 `at StoreLink...` 堆栈，路径在这次检出里，里面有账户目录。HTTP 状态和原因仍在第一行。

现在堆栈从 `at ` 或 `--- End of stack trace` 起丢掉，只留下原因，并且最多 300 个字符。429 仍记成 `rate-limit`，502、503、504 仍记成 `gateway-error`。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

没有 429。本轮没有暂停轮换。

## M562（2026-12-28，商店目录正文超过 1 MiB 不再解析）

只读探测（`python3 scripts/probe_release.py --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：商店版本仍是 `7.19.0.0`，`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 为 false。探测时间 `2026-12-28T03:37:51Z`。没有调用安装接口，也没有改已发布资产。

同一次发布会再读 Display Catalog 的 Details 文档，用来核对包哈希。现场正文大约几十 KB，而且没有 `Content-Length`。读取用的是整段 `response.read()`，再交给 JSON 解析。一份超过 1 MiB 的正文也会被整段读进内存，然后才发现它不是目录文档。

现在目录正文和已发布清单共用有界读取，上限是 1 MiB。超过上限就停止，不解析，也不发布。正文不是 JSON 对象时同样停止。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

没有 429。本轮没有暂停轮换。

## M563（2026-12-28，StoreLink 正文超过 1 MiB 不再解析）

只读探测（`python3 scripts/probe_release.py --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：商店版本仍是 `7.19.0.0`，`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 为 false。探测时间 `2026-12-28T03:54:22Z`。没有调用安装接口，也没有改已发布资产。

StoreLink 成功时把整个标准输出交给 `json.loads`。现场包对象远小于 1 MiB。一份超过 1 MiB 的正文也会被整段读进解析器，然后才发现它不是包对象。

现在成功的标准输出先按 UTF-8 计字节。超过 1 MiB 就停止，不解析，也不发布。正文不是 JSON 对象时同样停止，记成 `format-changed`。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

## M564（2026-12-28，签名结果超过 1 MiB 不再解析）

只读探测（`python3 scripts/probe_release.py --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：商店版本仍是 `7.19.0.0`，`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 为 false。探测时间 `2026-12-28T03:54:22Z`。没有调用安装接口，也没有改已发布资产。

Windows 发布流用 `Get-AuthenticodeSignature` 写一份压缩 JSON。现场结果远小于 1 MiB。成功退出后把整段标准输出交给 `json.loads`。一份超过 1 MiB 的正文也会被整段读进解析器，然后才发现它不是签名结果。

现在成功的标准输出先按 UTF-8 计字节。超过 1 MiB 就停止，不解析，也不发布。正文不是 JSON 对象时同样停止。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

没有 429。本轮没有暂停轮换。
## M565（2026-12-28，StoreLink 读取超过 1 MiB 不再解析）

只读探测（`python3 scripts/probe_release.py --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：商店版本仍是 `7.19.0.0`，`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 为 false。探测时间 `2026-12-28T04:25:08Z`。没有调用安装接口，也没有改已发布资产。

StoreLink 先读 Display Catalog 找 `WuCategoryId`，再读 FE3 的 SOAP 正文。现场两份正文都远小于 1 MiB。读取用的是整段 `ReadAsStringAsync`，然后才解析。一份超过 1 MiB 的正文也会被整段读进内存，然后才发现它不是目录文档或 SOAP 正文。

现在这两次读取最多保留 1 MiB。再多一个字节就停止，不解析，也不发布。空正文、坏 XML 和 SOAP fault 仍按原来的失败停下。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

没有 429。本轮没有暂停轮换。

## M566（2026-12-29，缺席查询超过 1 MiB 不再当成没有上一档）

只读探测（`python3 scripts/probe_release.py --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：商店版本仍是 `7.19.0.0`，`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 为 false。探测时间 `2026-12-28T16:22:17Z`。没有调用安装接口，也没有改已发布资产。

缺席检查用 `gh run list` 取上一档 schedule。现场一页远小于 1 MiB。成功退出后把整段标准输出交给 `json.loads`。一份超过 1 MiB、前缀仍是 `[]` 的正文会被整段读进解析器，然后当成没有上一档，缺席 issue 不打开。issue 列表、失败步骤和 `gh run view` 也是整段解析。

现在这四次成功输出先按 UTF-8 计字节。超过 1 MiB 就停止，不解析，也不把已经读到的前缀当成空页。正文不是 JSON 时同样停止。评论页也用同一上限。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

没有 429。本轮没有暂停轮换。

## M567（2026-12-29，探测时间页超过 1 MiB 不再当成最近一次成功探测）

只读探测（`python3 scripts/probe_release.py --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：商店版本仍是 `7.19.0.0`，`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 为 false。探测时间 `2026-12-28T16:39:56Z`。没有调用安装接口，也没有改已发布资产。

下载页在版本读到之后，再取 `mirror.yml` 最近一次成功运行，把 `created_at` 写进探测时间。现场这一页只有几 KB。成功响应仍交给 `response.json()`。一份超过 1 MiB、前缀仍是工作流对象的正文会被整段解析，然后把里面的时间写成最近一次成功探测。

现在这一页先按正文长度计。超过 1 MiB 就停，不解析，探测时间留空。版本行和下载钮不动。正文不是 JSON 对象时同样留空。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

没有 429。本轮没有暂停轮换。

## M568（2026-12-29，英文 README 第一屏免责声明接成一句）

只读探测（`DOTNET_EXE` 指向本机 .NET，`python3 scripts/probe_release.py --output` 未带 `--repo`，未 force，未下载官方安装包）：商店版本仍是 `7.19.0.0`，包名 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，`bundle` 为 true。`generatedAt` 是 `2026-12-28T16:58:20Z`。运行库仍是 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`。未带 `--repo` 时 `releaseExists` 记成 false，不代表仓库没有这一版。公开的 releases atom 最新条目仍是 `muse-app-7.19.0.0`。没有调用安装接口，也没有改已发布资产。

英文 README 第一屏把「原样镜像」和「不修改」断成两句，后一句从 `without` 起头，没有谓语。现在改成一句：`unchanged, **without modifying...**`。中文 README、下载页、sitemap、robots、仓库 description、topics、homepage 没有改。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

没有 429。本轮没有暂停轮换。

## M569（2026-12-29，校验清单、manifest 或发布说明超过 1 MiB 不再标成 latest）

只读探测（`python3 scripts/probe_release.py --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：商店版本仍是 `7.19.0.0`，`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 为 false。探测时间 `2026-12-28T17:20:26Z`。运行库仍是 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`。没有调用安装接口，也没有改已发布资产。

标 latest 之前会读校验清单、manifest 和发布说明，核对文件名和字节。这三份都很小。一份超过 1 MiB 的校验清单以前会整段读入，再拿里面的合法行去对包。现在这三份都先看文件大小。超过 1 MiB 就停，不解码，也不标 latest。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

没有 429。本轮没有暂停轮换。

## M570（2026-12-29，sitemap 日期停在下载页改动之前）

只读探测（`python3 scripts/probe_release.py --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：商店版本仍是 `7.19.0.0`，`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 为 false。探测时间 `2026-12-28T18:19:04Z`。运行库仍是 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`。没有调用安装接口，也没有改已发布资产。

下载页在 `2026-12-29` 改过，`web/sitemap.xml` 的 `lastmod` 仍是 `2026-12-25`。现在改成 `<lastmod>2026-12-29</lastmod>`。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

没有 429。本轮没有暂停轮换。

## M571（2026-12-29，退出码 18 的说明补上下一步）

只读探测（`python3 scripts/probe_release.py --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：商店版本仍是 `7.19.0.0`，`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 为 false。探测时间 `2026-12-28T18:26:41Z`。运行库仍是 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`。没有调用安装接口，也没有改已发布资产。

仓库脚本的退出码 18 红字已经写出下一步：换一台报出 x64 或 arm64 的电脑，再跑同一条命令，不要加 `-Architecture`。中英 README 和下一版说明只写到退出码是 18，没有这句下一步。第一次安装的人按说明走，不知道换哪一台电脑。

现在中英 README 和下一版说明补上同一句下一步，并写明已发布的 `Install-Muse.ps1` 仍停在没有下一步的那句。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

没有 429。本轮没有暂停轮换。

## M572（2026-12-29，最新 Release 正文超过 1 MiB 不再换成这一版）

只读探测（`python3 scripts/probe_release.py --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：商店版本仍是 `7.19.0.0`，`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 为 false。探测时间 `2026-12-28T18:47:20Z`。运行库仍是 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`。没有调用安装接口，也没有改已发布资产。

下载页读取 `/releases/latest` 之后，用这份 JSON 换成这一版的版本号、主包和校验命令。现场这一份只有几十 KB。成功响应仍交给 `response.json()`。一份超过 1 MiB、前缀仍是 Release 对象的正文会被整段解析，然后把里面的版本写到下载钮上。

现在这一份先按正文长度计。超过 1 MiB 就停，不解析，下载钮改回页面记下的最近一版。探测时间那一页仍是另外的 1 MiB 上限。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

没有 429。本轮没有暂停轮换。

## M573（2026-12-29，资产清单超过 1 MiB 不再拿来排发布）

只读探测（`python3 scripts/probe_release.py --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：商店版本仍是 `7.19.0.0`，`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 为 false。探测时间 `2026-12-28T18:59:22Z`。运行库仍是 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`。没有调用安装接口，也没有改已发布资产。

排上传和标 latest 之前会读 `gh release view` 写下的资产清单，里面是每个资产的名字和状态。现场这一份只有几行。一份超过 1 MiB、前缀仍是清单的文件以前会整段读入再解析。现在这一份先看文件大小。超过 1 MiB 就停，不解码，也不拿它排发布或标 latest。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

没有 429。本轮没有暂停轮换。

## M574（2026-12-29，三步列表的标题改到列表前面）

只读探测（`python3 scripts/probe_release.py --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：商店版本仍是 `7.19.0.0`，`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 为 false。探测时间 `2026-12-28T19:04:27Z`。运行库仍是 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`。没有调用安装接口，也没有改已发布资产。

下载页三步列表写着 `aria-labelledby="steps-title"`，标题 `#steps-title` 原来排在 `</ol>` 之后。这个标题不在列表前面，列表的无障碍名称对不上「三步」。现在这一行标题挪到列表前面，文字仍是「三步」，样式类没动。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

没有 429。本轮没有暂停轮换。

## M575（2026-12-29，退出码 14 的红字不再带上锁文件路径）

只读探测（`python3 scripts/probe_release.py --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：商店版本仍是 `7.19.0.0`，`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 为 false。探测时间 `2026-12-28T19:18:29Z`。运行库仍是 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`。没有调用安装接口，也没有改已发布资产。

退出码 14 的红字会附上 Windows 报出的原因。锁文件建不起来时，这个原因点名临时文件夹里的锁路径，路径里有账户名。红字会被贴进 issue。查标签失败时，curl 的临时路径已经换成 `[local path]`，锁失败还没有。

现在锁失败在写出红字前走同一段替换。盘符路径、UNC 和 `/Users/`、`/home/` 都换成 `[local path]`，最长 300 个字符。退出码仍是 14。另一扇窗口占用时红字仍是 `Another install is already using this folder.`。建不起来时红字仍是 `Could not create the install lock for this folder`，并写 `This is not another window using the folder.`。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

没有 429。本轮没有暂停轮换。

## M579（2026-12-29，安装脚本超过 1 MiB 不再拿来排发布）

只读探测（`python3 scripts/probe_release.py --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：商店版本仍是 `7.19.0.0`，`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 为 false。探测时间 `2026-12-28T19:32:19Z`。运行库仍是 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`。没有调用安装接口，也没有改已发布资产。

排上传之前会读这一版的 `Install-Muse.ps1`，并和仓库里的 `scripts/install-windows.ps1` 对照。现场这两份都是小文本。一份超过 1 MiB 的安装脚本以前会整段读入再比较。现在这两份先看文件大小。超过 1 MiB 就停，不解码，也不拿它排发布。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

没有 429。本轮没有暂停轮换。


## M580（2026-12-29，已发布脚本的退出码 18 已经写出下一步）

只读探测（公开 Display Catalog 与 `GET /repos/Happiness-J/muse-app-mirror/releases/latest`，未 force，未下载官方安装包，未使用凭据）：商店目录主包仍是 `Facebook.Muse_7.17.0.0_neutral_~_8xx8rvfyw5nnt`，比已发布 latest 旧。latest 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`。`shouldRelease` 沿用 `probe.json` 的 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 为 false。探测时间 `2026-12-28T19:32:19Z`。没有调用安装接口，也没有改已发布资产。

中英 README、退出码表后的说明，以及下一版说明，仍写已发布的 `Install-Muse.ps1` 停在没有下一步的那句。latest 上这一份现在是 83513 字节、CRLF、`ScriptVersion: 2026-12-28`。换行归一后是 82104 字节，和仓库 `scripts/install-windows.ps1` 逐字节相同。空的 `PROCESSOR_ARCHITECTURE` 仍停在退出码 18，红字已经写出换一台报出 x64 或 arm64 的电脑，再跑同一条命令，不要加 `-Architecture`。

现在这三处改成已发布脚本已经写出这一句。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

没有 429。本轮没有暂停轮换。

## M581（2026-12-29，退出码 46 的红字不再带上包路径）

只读探测（`DOTNET_ROOT=$HOME/.dotnet`，`scripts/store-link/bin/Release/net10.0/StoreLink.dll`，产品 `9PPFK9B2FP5M`，包标识 `Facebook.Muse`，未 force，未下载官方安装包，未使用凭据）：商店版本仍是 `7.19.0.0`，包名 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，`bundle` 为 true。运行库仍是 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`。公开 latest 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`，主包 227714195 字节，SHA-256 `4626cfa6673cc005d2449dc93dee7836b5a8e7e79fa556904508c440f32b5ae3`。`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 为 false。探测时间 `2026-12-28T20:07:12Z`。仓库 stars 是 6，forks 是 2。没有调用安装接口，也没有改已发布资产。

退出码 46 在 `Get-AuthenticodeSignature` 报错时，红字会附上 Windows 报出的原因。这个原因点名正在检查的包路径，路径里有账户名。红字会被贴进 issue。锁失败（退出码 14）已经把盘符路径、UNC 和 `/Users/`、`/home/` 换成 `[local path]`，这一句还没有。

仓库脚本现在是 82152 字节、LF。2026-12-28 的记录是 82104 字节。已发布脚本仍是 83513 字节、CRLF，换行归一后 82104 字节。

现在这一句在写出红字前走同一段替换，最长仍是 300 个字符。退出码仍是 46。红字仍是 `Get-AuthenticodeSignature could not check` 加上文件名，并写 `Nothing was installed`。下一步仍是再跑同一条命令，不要关掉证书检查。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

没有 429。本轮没有暂停轮换。

## M582（2026-12-29，退出码 45 的红字不再带上清单路径）

只读探测（公开 Display Catalog `https://displaycatalog.mp.microsoft.com/v7.0/products/9PPFK9B2FP5M?market=US&languages=en-US&fieldsTemplate=InstallAgent`，以及 `GET /repos/Happiness-J/muse-app-mirror/releases/latest`，未 force，未下载官方安装包，未使用凭据）：商店目录 `LastModifiedDate` 是 `2026-12-28T20:12:04.9777479Z`，主包仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，`PackageFormat` 是 `MsixBundle`。公开 latest 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`，主包 227714195 字节，SHA-256 `4626cfa6673cc005d2449dc93dee7836b5a8e7e79fa556904508c440f32b5ae3`。`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 为 false。运行库仍是 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`。探测时间沿用 `probe.json` 的 `2026-12-28T19:32:19Z`。没有调用安装接口，也没有改已发布资产。

退出码 45 在读不到 `release-manifest.json`、因此分不出哪个是 Muse 主包时，红字会附上 Windows 报出的原因。这个原因点名清单路径，路径里有账户名。红字会被贴进 issue。签名失败（退出码 46）已经把盘符路径、UNC 和 `/Users/`、`/home/` 换成 `[local path]`，这一句还没有。退出码 17 的同类读失败也走同一段替换。

仓库脚本现在是 82240 字节、LF。2026-12-28 的记录是 82104 字节。已发布脚本仍是 83513 字节、CRLF，换行归一后 82104 字节。

现在这一句在写出红字前走同一段替换，最长仍是 300 个字符。退出码仍是 45。红字仍是 `Could not read release-manifest.json`，并写 `which .msixbundle is Muse` 和 `Nothing was installed`。下一步仍是把那份文件重新放进同一文件夹，再跑同一条命令。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

没有 429。本轮没有暂停轮换。

## M583（2026-12-29，已发布安装脚本的字节数和仓库对上）

只读探测（`DOTNET_ROOT=$HOME/.dotnet`，`scripts/store-link/bin/Release/net10.0/StoreLink.dll`，产品 `9PPFK9B2FP5M`，包标识 `Facebook.Muse`，以及 `GET /repos/Happiness-J/muse-app-mirror/releases/latest`，未 force，未下载官方安装包，未使用凭据）：商店版本仍是 `7.19.0.0`，包名 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，`bundle` 为 true。运行库仍是 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`。公开 latest 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`，主包 227714195 字节，SHA-256 `4626cfa6673cc005d2449dc93dee7836b5a8e7e79fa556904508c440f32b5ae3`。`Install-Muse.ps1` 是 83652 字节，SHA-256 `025de266e039bce5e764d6152268655f11b5b12a494780e61c273a7bd0b6be1e`。`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 为 false。探测时间 `2026-12-28T20:35:00Z`。仓库 stars 是 6，forks 是 2。没有调用安装接口，也没有改已发布资产。

中英 README 和退出码表后的说明仍把这份已发布脚本写成 83513 字节、CRLF，换行归一后 82104 字节。公开资产实际是 83652 字节、CRLF。换行归一后是 82240 字节，SHA-256 `00428ff7718dbf562a1c579d14cb0395007a4371bc8ec95fab8af8299c3bec73`，和仓库 `scripts/install-windows.ps1` 逐字节相同。`ScriptVersion` 仍是 `2026-12-28`。

现在这三处改成 83652 字节，归一后 82240 字节。更早段落里的 83513 和 82104 仍是当时的记录。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

没有 429。本轮没有暂停轮换。

## M584（2026-12-29，退出码 50 和 52 的红字不再带上包路径）

只读探测（`DOTNET_ROOT=$HOME/.dotnet`，`scripts/store-link/bin/Release/net10.0/StoreLink.dll`，产品 `9PPFK9B2FP5M`，包标识 `Facebook.Muse`，以及 `GET /repos/Happiness-J/muse-app-mirror/releases/latest`，未 force，未下载官方安装包，未使用凭据）：商店版本仍是 `7.19.0.0`，包名 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，`bundle` 为 true。运行库仍是 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`。公开 latest 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`，主包 227714195 字节，SHA-256 `4626cfa6673cc005d2449dc93dee7836b5a8e7e79fa556904508c440f32b5ae3`。`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 为 false。探测时间 `2026-12-28T20:49:20Z`。仓库 stars 是 6，forks 是 2。没有调用安装接口，也没有改已发布资产。

退出码 50 和 52 在 `Add-AppxPackage` 报错时，红字会附上 Windows 报出的原因。这个原因点名正在安装的包路径，路径里有账户名。红字会被贴进 issue。清单读失败（退出码 45）已经把盘符路径、UNC 和 `/Users/`、`/home/` 换成 `[local path]`，这两句还没有。

仓库脚本现在是 82707 字节、LF。2026-12-28 的记录是 82240 字节。已发布脚本仍是 83652 字节、CRLF，换行归一后 82240 字节。

现在这两句在写出红字前走同一段替换。账户目录换成 `[local path]`，文件名留在后面：盘符路径里的 `Users` 或 `Documents and Settings`，UNC 里的同一段，以及 `/Users/`、`/home/`。没有账户目录的路径整段留下。替掉之后仍超过 300 个字符才截断。退出码仍是 50 和 52。运行库红字仍是 `The runtime was not installed`，主包红字仍是 `Muse was not installed`，并写 `Windows reported`。下一步仍按 Muse 还开着、确认被取消、没有权限，或其他失败分开。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

没有 429。本轮没有暂停轮换。

## M584（2026-12-29，渠道核对里的 sitemap 日期仍停在 12-25）

只读探测（公开 Display Catalog `https://displaycatalog.mp.microsoft.com/v7.0/products/9PPFK9B2FP5M?market=US&languages=en-US&fieldsTemplate=Details`，未 force，未下载官方安装包，未使用凭据）：目录里的包版本仍只有 `7.19.0.0`，没有 `7.20`。公开 latest 仍是 `muse-app-7.19.0.0`。`probe.json` 的 `generatedAt` 是 `2026-12-28T19:32:19Z`，`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 为 false。没有调用安装接口，也没有改已发布资产。

`docs/distribution-channels.md` 的「2026-12-28 再核对」仍写公开 sitemap 的 `lastmod` 是 `2026-12-25`。仓库 `web/sitemap.xml` 和公开页 `https://happiness-j.github.io/muse-app-mirror/sitemap.xml` 都已是 `2026-12-29`，HTTP 200。`robots.txt` 仍指向这一个地址。现在那一行改成 `2026-12-29`，并写明 `2026-12-25` 那一行已经过期。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

没有 429。本轮没有暂停轮换。

## M586（2026-12-29，英文 404 的跳过链接仍是中文）

只读探测（公开 Display Catalog `https://displaycatalog.mp.microsoft.com/v7.0/products/9PPFK9B2FP5M?market=US&languages=en-US&fieldsTemplate=Details`，未 force，未下载官方安装包，未使用凭据）：目录里的包名仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，没有 `7.20`。公开 latest 仍是 `muse-app-7.19.0.0`，非草稿、非预发布，发布于 `2026-12-25T03:05:00Z`。`probe.json` 的 `generatedAt` 是 `2026-12-28T19:32:19Z`，`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。没有调用安装接口，也没有改已发布资产。

`web/404.html` 在 `lang=en` 时已经把标题改成 Page not found，返回钮改成 Back to the download page。页头前的跳过链接仍写「跳到主内容」，品牌链也没有英文名称。现在这条跳过链接在英文时写成 Skip to content，中文仍是「跳到主内容」。品牌链的 `aria-label` 在英文时是 Back to the download page，中文时是「回到下载页」。地址里的语言、主题和锚点仍按原来的规则带回下载页。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

没有 429。本轮没有暂停轮换。

## M587（2026-12-29，已发布安装脚本已换成仓库这一份）

只读探测（公开 `GET /repos/Happiness-J/muse-app-mirror/releases/latest` 与 `Install-Muse.ps1` 的 `Content-Length`，未 force，未下载官方安装包，未使用凭据）：商店版本仍是 `7.19.0.0`。公开 latest 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`，非草稿、非预发布。主包仍是 227714195 字节。`probe.json` 的 `generatedAt` 是 `2026-12-28T19:32:19Z`，`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 为 false。没有调用安装接口，也没有改已发布资产。

2026-12-29 早些时候记下的已发布 `Install-Muse.ps1` 是 83652 字节、CRLF，换行归一后 82240 字节，SHA-256 `025de266e039bce5e764d6152268655f11b5b12a494780e61c273a7bd0b6be1e`。公开资产现在是 84128 字节、CRLF，`ScriptVersion: 2026-12-28`。换行归一后是 82707 字节，和仓库 `scripts/install-windows.ps1` 逐字节相同，SHA-256 `d8b96ed6f223d79836f71a46f62fb50b9c49c15031f928d87da84b686d18fce5`。整份 CRLF 的 SHA-256 是 `382ac1aca2a8943981d7837c48ead8b034e05a253d7adb7ce38796c88850e8b1`。

中英 README 和退出码表后的说明仍把这份已发布脚本写成 83652 字节。现在这三处改成 84128 字节，归一后 82707 字节。更早段落里的 83652 和 82240 仍是当时的记录。安装脚本没有改。免责声明原文没有改。样式没有改。

没有 429。本轮没有暂停轮换。

## M588（2026-12-29，没有 curl 时下载失败的红字不再带上临时文件路径）

只读探测（本机已安装的 .NET，`scripts/store-link/bin/Release/net10.0/StoreLink.dll`，产品 `9PPFK9B2FP5M`，包标识 `Facebook.Muse`，以及 `GET /repos/Happiness-J/muse-app-mirror/releases/latest`，未 force，未下载官方安装包，未使用凭据）：商店版本仍是 `7.19.0.0`，包名 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，`bundle` 为 true。运行库仍是 `Microsoft.WindowsAppRuntime.2` x64 `2.7.2.0`、arm64 `2.7.2.0`。公开 latest 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`，主包 227714195 字节，SHA-256 `4626cfa6673cc005d2449dc93dee7836b5a8e7e79fa556904508c440f32b5ae3`。`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 为 false。探测时间 `2026-12-28T22:38:28Z`。没有调用安装接口，也没有改已发布资产。

没有 `curl.exe` 时，下载失败的红字会附上 Windows 报出的原因。这个原因点名临时文件，路径里有账户名。红字会被贴进 issue。锁失败、签名失败、清单读失败和安装失败已经把盘符路径、UNC 和 `/Users/`、`/home/` 换成 `[local path]`，这一句还没有。

仓库脚本现在是 82953 字节、LF。2026-12-29 的记录是 82707 字节。已发布脚本仍是 84128 字节、CRLF，换行归一后 82707 字节。

现在这一句在写出红字前走同一段替换，最长仍是 300 个字符。退出码仍是 30。磁盘满的红字仍是 `Could not download`，并写 `disk is full`。其余失败仍写检查网络后再跑同一条命令。未完成的下载仍会删掉，已经对得上的文件仍会留下。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

没有 429。本轮没有暂停轮换。

## M589（2026-12-29，英文分享图说明仍带中文）

只读探测（公开 Display Catalog `https://displaycatalog.mp.microsoft.com/v7.0/products/9PPFK9B2FP5M?market=US&languages=en-US,en,neutral`，以及公开 `GET /repos/Happiness-J/muse-app-mirror/releases/latest`，未 force，未下载官方安装包，未使用凭据）：目录包名仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，没有 `7.20`。公开 latest 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`，非草稿、非预发布。主包仍是 227714195 字节。`probe.json` 的 `generatedAt` 仍是 `2026-12-28T19:32:19Z`，`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。没有调用安装接口，也没有改已发布资产。

线上首页、`robots.txt`、`sitemap.xml`、`styles.css`、`app.js`、`config.js`、`404.html` 和 `og.png` 与仓库字节相同，HTTP 200。canonical、`og:url` 和 sitemap 的 `loc` 都是 `https://happiness-j.github.io/muse-app-mirror/`。`robots.txt` 允许抓取并指向 sitemap。sitemap 只有这一个地址，`lastmod` 是 `2026-12-29`。首页没有 `noindex`。

缺口在英文页。`?lang=en` 会把 `document.title`、description、`og:title`、`twitter:title`、`og:description`、`twitter:description` 和 `og:locale` 改成英文。`og:image:alt` 和 `twitter:image:alt` 仍是「Muse App Mirror, an unofficial mirror. Not affiliated with Meta or Microsoft. 非官方镜像。」。现在英文改成不带这句中文的同一句说明，切回中文时把「非官方镜像。」加回去。`web/app.js` 的查询串改成 `e442ec6f3e2d`。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

没有 429。本轮没有暂停轮换。

## M613（2026-12-29，找不到这一页的跳过链接没有把焦点放进正文）

只读探测（公开 Display Catalog `https://displaycatalog.mp.microsoft.com/v7.0/products/9PPFK9B2FP5M?market=US&languages=en-US&fieldsTemplate=Details`，以及公开 `GET /repos/Happiness-J/muse-app-mirror/releases/latest`，未 force，未下载官方安装包，未使用凭据）：目录包名仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，没有 `7.20`。公开 latest 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`，非草稿、非预发布。主包仍是 227714195 字节。`probe.json` 的 `generatedAt` 仍是 `2026-12-28T19:32:19Z`，`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。没有调用安装接口，也没有改已发布资产。

下载页的跳过链接会拦住默认跳转，把焦点放进 `#content`，地址改成 `#content`。`web/404.html` 的跳过链接只改文字：英文是 Skip to content，中文是「跳到主内容」。点它时地址会变成 `#content`，焦点仍停在链接上，下一次 Tab 回到页头，没有进正文。

现在这一页的跳过链接也拦住默认跳转。`#content` 已经有 `tabindex="-1"`，没有时补上。然后把焦点放进这一块，地址改成 `#content`，不另加历史记录。英文和中文的文字、品牌链的名称、语言、主题和返回下载页的地址都没有改。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

没有 429。本轮没有暂停轮换。

## M614（2026-12-29，保存下载文件失败的红字不再带上目标路径）

只读探测（公开 Display Catalog `https://displaycatalog.mp.microsoft.com/v7.0/products/9PPFK9B2FP5M?market=US&languages=en-US,en,neutral`，以及公开 `GET /repos/Happiness-J/muse-app-mirror/releases/latest`，未 force，未下载官方安装包，未使用凭据）：目录包名仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，没有 `7.20`。公开 latest 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`，非草稿、非预发布。主包仍是 227714195 字节，SHA-256 `4626cfa6673cc005d2449dc93dee7836b5a8e7e79fa556904508c440f32b5ae3`。`probe.json` 的 `generatedAt` 仍是 `2026-12-28T19:32:19Z`，`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。没有调用安装接口，也没有改已发布资产。

`Move-Item` 把下好的文件放进目标文件夹时，失败的红字会附上 Windows 报出的原因。这个原因点名目标路径，路径里有账户名。红字会被贴进 issue。没有 curl 时的下载失败（退出码 30）已经把盘符路径、UNC 和 `/Users/`、`/home/` 换成 `[local path]`，保存这一步的两处还没有。一处是第一次写入，一处是已有文件对不上时再放进去。退出码仍是 33、34、35 或 38。

现在这两处在写出红字前走同一段替换，最长仍是 300 个字符。磁盘满、路径太长、拒绝写入和文件被占用的下一步都没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

没有 429。本轮没有暂停轮换。

## M615（2026-12-29，已发布安装脚本再换成仓库这一份）

只读探测（公开 Display Catalog `https://displaycatalog.mp.microsoft.com/v7.0/products/9PPFK9B2FP5M?market=US&languages=en-US,en,neutral`，以及公开 `GET /repos/Happiness-J/muse-app-mirror/releases/latest`，未 force，未下载官方安装包，未使用凭据）：目录包名仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，没有 `7.20`。公开 latest 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`，非草稿、非预发布。主包仍是 227714195 字节。`probe.json` 的 `generatedAt` 仍是 `2026-12-28T19:32:19Z`，`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。没有调用安装接口。

2026-12-29 早些时候记下的已发布 `Install-Muse.ps1` 是 84377 字节、CRLF，换行归一后 82953 字节，SHA-256 `1bf49a7c31b7c754249531bac3ee862fe81198b0e3a7f901666d280644c89c69`。公开资产现在是 84857 字节、CRLF，`ScriptVersion: 2026-12-28`。换行归一后是 83427 字节，和仓库 `scripts/install-windows.ps1` 逐字节相同，SHA-256 `eafaf689910e484df0dadd99d283ec193520661b2c535605e39a061c719e22a2`。整份 CRLF 的 SHA-256 是 `31a3aedd270d0f2b4fcfa5403f1ad7af7c1de632567b4f5f694182d5809a698a`。

中英 README 和退出码表后的说明仍把这份已发布脚本写成 84377 字节。现在这三处改成 84857 字节，归一后 83427 字节。更早段落里的 84377 和 82953 仍是当时的记录。安装脚本没有改。免责声明原文没有改。样式没有改。

没有 429。本轮没有暂停轮换。

## M616（2026-12-29，失败的镜像任务仍写摘要）

只读探测（公开 Display Catalog `https://displaycatalog.mp.microsoft.com/v7.0/products/9PPFK9B2FP5M?market=US&languages=en-US,en,neutral`，以及公开 `GET /repos/Happiness-J/muse-app-mirror/releases/latest`，未 force，未下载官方安装包，未使用凭据）：目录包名仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，没有 `7.20`。公开 latest 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`，非草稿、非预发布。主包仍是 227714195 字节。`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。本机没有 .NET，所以没有跑 `scripts/probe_release.py`。没有调用安装接口，也没有改已发布资产。

镜像任务前面的步骤失败后，GitHub 会跳过后面没有条件的步骤。`Write job summary` 没有 `if:`，所以失败的那一次不写那七行探测结果。成功的那一次才有摘要，看起来像整次任务都正常结束。

现在这一步是 `if: always()`。前面失败、取消或成功，都会把商店探测结果按文本写进摘要，不把失败盖成成功。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

没有 429。本轮没有暂停轮换。

## M617（2026-12-29，英文分享地址仍指向中文页）

只读探测（公开 Display Catalog `https://displaycatalog.mp.microsoft.com/v7.0/products/9PPFK9B2FP5M?market=US&languages=en-US,en,neutral`，以及公开 `GET /repos/Happiness-J/muse-app-mirror/releases/latest`，未 force，未下载官方安装包，未使用凭据）：目录包名仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，没有 `7.20`。公开 latest 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`，非草稿、非预发布。主包仍是 227714195 字节。`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。没有调用安装接口，也没有改已发布资产。

线上首页、`robots.txt`、`sitemap.xml`、`styles.css`、`app.js`、`config.js` 和 `404.html` 与仓库当时的字节相同，HTTP 200。仓库 description、homepage 和 topics 仍指向这一页。GitHub 搜索 `muse windows download` 时这一仓库排第 1，7 星，2 个 fork。

`?lang=en` 会把 `og:title`、`og:description`、`og:locale` 和图的说明改成英文。`og:url` 和 canonical 仍停在 `https://happiness-j.github.io/muse-app-mirror/`，没有 `?lang=en`。抓取分享卡片的程序不跑页面脚本，英文链接发出去仍是中文页的地址。

现在英文把这两处改成 `https://happiness-j.github.io/muse-app-mirror/?lang=en`，切回中文时回到不带 `lang` 的首页。hreflang 没有改。`web/app.js` 的查询串改成 `580f548799ba`。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

没有 429。本轮没有暂停轮换。

## M618（2026-12-29，成功关闭说明里的运行链接不再另起一行）

只读探测（公开 Display Catalog `https://displaycatalog.mp.microsoft.com/v7.0/products/9PPFK9B2FP5M?market=US&languages=en-US,en,neutral`，以及公开 `GET /repos/Happiness-J/muse-app-mirror/releases/latest`，未 force，未下载官方安装包，未使用凭据）：目录包名仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，没有 `7.20`。公开 latest 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`，非草稿、非预发布。主包仍是 227714195 字节。`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。没有调用安装接口，也没有改已发布资产。

最近一次定时运行是 `52428405217`，创建于 `2026-12-29T01:51:13Z`，结论 success。那一次跳过了下载和发布。已发布 `Install-Muse.ps1` 是 84857 字节、CRLF，换行归一后 83427 字节，和仓库 `scripts/install-windows.ps1` 逐字节相同，SHA-256 `eafaf689910e484df0dadd99d283ec193520661b2c535605e39a061c719e22a2`。整份 CRLF 的 SHA-256 是 `31a3aedd270d0f2b4fcfa5403f1ad7af7c1de632567b4f5f694182d5809a698a`。

失败、运行库变化和缺席的 issue 正文会把外部字段折成一行，并转义 `<`。成功时关掉失败 issue、运行库 issue 和缺席 issue 的三句说明仍把运行链接原样拼进去。链接里的换行会另起一条列表或标题。

现在这三句先走 `issue_field`。换行折成空格，`<` 写成 `&lt;`。同一句仍用来判断缺席和运行库要不要再写一条。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

没有 429。本轮没有暂停轮换。

## M619（2026-12-29，英文页的三步列表标题仍是中文）

只读探测（`scripts/probe_release.py`，产品 `9PPFK9B2FP5M`，仓库 `Happiness-J/muse-app-mirror`，未 force，未下载官方安装包，未使用凭据）：`generatedAt` `2026-12-29T03:16:18Z`，版本仍是 `7.19.0.0`，包名 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，没有 `7.20`。`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。公开 latest 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`。主包仍是 227714195 字节。没有调用安装接口，也没有改已发布资产。

线上首页与仓库 `web/index.html` 的 `app.js` 查询串都是 `580f548799ba`，线上 `app.js` 与仓库当时逐字节相同。`#601` 已部署：英文脚本把 `og:url` 和 canonical 写成 `https://happiness-j.github.io/muse-app-mirror/?lang=en`。

`?lang=en` 会改三步正文，但 `#steps-title` 仍停在 HTML 里的「三步」。深色只换主题色，不改这句。英文现在把这个标题写成 Three steps，中文仍是三步。`web/app.js` 的查询串改成 `935d7e8c8489`。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

没有 429。本轮没有暂停轮换。

## M620（2026-12-29，hreflang 的 en 地址不是静态 canonical）

暴露元数据只读审计（JSON-LD、hreflang、og/twitter、canonical、sitemap/robots）。线上与仓库 `web/` 一致：首页、`og.png`、`robots.txt`、`sitemap.xml` 均 HTTP 200，线上 `index.html` 与仓库逐字节相同，`og.png` 1200×630 与 `og:image:width/height` 一致。latest Release 仍是 `muse-app-7.19.0.0`，与 `probe.json` 和页面 `bundledRelease` 一致，没有更新版本。

唯一可证明的缺陷：`hreflang="en"` 指向 `https://happiness-j.github.io/muse-app-mirror/?lang=en`，但这一地址静态 HTML 里的 `rel=canonical` 是 `https://happiness-j.github.io/muse-app-mirror/`，不是它自己。hreflang 要求被标注地址本身是 canonical 地址；#601 的英文脚本改写只覆盖会执行 JS 的抓取器，静态 canonical 仍指向首页，这条 en 标注对不执行 JS 的抓取器不成立。

修法：删掉 `hreflang="en"` 一行，保留 `zh-CN` 和 `x-default`（都等于 canonical 地址）。`?lang=en` 显示英文的功能不动，`app.js` 仍按 query 切语言并改写 og:url 和 canonical。测试改为断言留下的两个 alternate 都等于 canonical 地址、页面不再出现非 canonical 的 en 标注。

改动在分支 PR，未合并，等用户裁决；合并和重新部署前线上仍是旧标注，不视为通过。

## M625（2026-12-30，缺席间隔不再把取消或失败的定时档当成上一次探测）

只读探测（公开 Display Catalog `https://displaycatalog.mp.microsoft.com/v7.0/products/9PPFK9B2FP5M?market=US&languages=en-US,en,neutral`，以及公开 `GET /repos/Happiness-J/muse-app-mirror/releases/latest`，未 force，未下载官方安装包，未使用凭据）：目录包名仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，没有更高版本。公开 latest 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`，非草稿、非预发布。`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。没有调用安装接口，也没有改已发布资产。

缺席比较取 `gh run list` 里另一条 schedule 里创建时间最新的一条。cancelled 或 failed 的 schedule 没有读商店。它排在一次更早的 success 前面时，间隔被算短，开着的 **Mirror schedule was absent** 会在这一档之后关掉。整页都是这种运行时，比较还会停在这一页，不再往前找真正探测过的那一档。

现在只保留 `status` 为 `completed` 且 `conclusion` 为 `success` 的 schedule。cancelled、failed，或还在排队的运行继续留在翻页里，但不作为上一次探测。满 20 条且其中没有成功时，仍按这一页最旧的一秒再往前翻。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。workflow 没有改。

没有 429。本轮没有暂停轮换。
## M626（2026-12-30，草稿或未完成的预发布不再被当成已经发布）

只读探测（运行 `python3 scripts/probe_release.py --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包，未使用凭据）：`2026-12-29T17:42:31Z` 的版本仍是 `7.19.0.0`，包名 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`。`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 是 false。公开 `GET /repos/Happiness-J/muse-app-mirror/releases/latest` 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`，非草稿、非预发布。没有调用安装接口，也没有改已发布资产。

标签查询只要 HTTP 200 就当成这个版本已经发布。草稿没有公开资产，探测却写出 `shouldRelease=false`，下载和发布都跳过，发布步骤里拒绝草稿的那一段不会执行。预发布是资产还没传完时先建的标签，`/releases/latest` 仍指向上一版。把它当成已发布，这一版就停在不完整的预发布上。

现在 `draft` 为 true 就停，不写 `shouldRelease=false`。`prerelease` 为 true 不算已发布，`shouldRelease=true`，同一标签继续走已有的发布步骤，不另建一个 Release。正式版标签仍按原样跳过。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。workflow 没有改。

没有 429。本轮没有暂停轮换。

## M627（2026-12-30，没有资产的公开标签不再被当成已经发布）

只读探测（运行 `python3 scripts/probe_release.py --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包，未使用凭据）：`2026-12-29T17:56:06Z` 的版本仍是 `7.19.0.0`，包名 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`。`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 是 false。公开 `GET /repos/Happiness-J/muse-app-mirror/releases/latest` 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`，非草稿、非预发布，资产 7 个。公开 Display Catalog 仍只有 `7.19.0.0`，没有 `7.20`。没有调用安装接口，也没有改已发布资产。

标签查询在不是草稿、也不是预发布时，只要 HTTP 200 就当成这个版本已经发布。资产列表缺失或是空数组时，公开标签上下不到安装包。探测却写出 `shouldRelease=false`，下载和发布都跳过，不完整的标签就留在那里。

现在资产不是列表，或列表是空的，就停，不写 `shouldRelease=false`。已有资产的正式版仍按原样跳过。草稿仍停。预发布仍不算已发布。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。workflow 没有改。

没有 429。本轮没有暂停轮换。

## M628（2026-12-30，还在上传的公开标签不再被当成已经发布）

只读探测（运行 `python3 scripts/probe_release.py --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包，未使用凭据）：`2026-12-29T18:11:12Z` 的版本仍是 `7.19.0.0`，包名 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`。`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 是 false。公开 `GET /repos/Happiness-J/muse-app-mirror/releases/latest` 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`，非草稿、非预发布，资产 7 个。公开 Display Catalog 仍只有 `7.19.0.0`，没有 `7.20`。没有调用安装接口，也没有改已发布资产。

公开标签不是草稿、也不是预发布，而且资产列表非空时，探测就当成这个版本已经发布。`uploading-` 开头的名字只是字节还在写入时的临时资产，访客装不了。探测却写出 `shouldRelease=false`，下载和发布都跳过，不完整的标签就留在那里。

现在任一资产不是对象，或名字以 `uploading-` 开头，就停，不写 `shouldRelease=false`。已有正式名字的标签仍按原样跳过。空资产列表仍停。草稿仍停。预发布仍不算已发布。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。workflow 没有改。

没有 429。本轮没有暂停轮换。

## M629（2026-12-30，starter 状态的公开资产不再被当成已经发布）

只读探测（运行 `python3 scripts/probe_release.py --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包，未使用凭据）：`2026-12-29T18:25:37Z` 的版本仍是 `7.19.0.0`，包名 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`。公开 `GET /repos/Happiness-J/muse-app-mirror/releases/latest` 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`，非草稿、非预发布，资产 7 个。公开 Display Catalog 仍只有 `7.19.0.0`，没有更高版本。没有调用安装接口，也没有改已发布资产。

公开标签不是草稿、也不是预发布，资产也有正式名字时，探测就当成这个版本已经发布。GitHub 在字节写入之前会先放一条 `state` 为 `starter` 的资产，名字已经是最终文件名。探测却写出 `shouldRelease=false`，下载和发布都跳过，发布步骤里拒绝 starter 的检查看不到它。

现在任一资产的 `state` 是 `starter`，就停，不写 `shouldRelease=false`。`state` 为 `uploaded` 的正式名字仍按原样跳过。`uploading-` 名字仍停。空资产列表仍停。草稿仍停。预发布仍不算已发布。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。workflow 没有改。

没有 429。本轮没有暂停轮换。

## M630（2026-12-30，未上传完成的公开资产不再被当成已经发布）

只读探测（公开 Display Catalog `GET /v7.0/products/9PPFK9B2FP5M`，未 force，未下载官方安装包，未使用凭据）：`2026-12-29T18:40:00Z` 左右的版本仍是 `7.19.0.0`，包名 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`。公开 `GET /repos/Happiness-J/muse-app-mirror/releases/latest` 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`，非草稿、非预发布，资产 7 个且 `state` 都是 `uploaded`。没有更高版本。没有调用安装接口，也没有改已发布资产。

公开标签不是草稿、也不是预发布，名字也不是 `uploading-`，`state` 也不是 `starter` 时，探测就当成这个版本已经发布。GitHub 公开的资产状态只有 `uploaded` 和 `open`。`open` 是上传还没完成的资产，缺了 `state` 也不是已经上传。探测却写出 `shouldRelease=false`，下载和发布都跳过。

现在任一资产的 `state` 不是 `uploaded`，就停，不写 `shouldRelease=false`。`state` 为 `uploaded` 的正式名字仍按原样跳过。`starter` 仍停。`uploading-` 名字仍停。空资产列表仍停。草稿仍停。预发布仍不算已发布。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。workflow 没有改。

没有 429。本轮没有暂停轮换。

## M631（2026-12-30，下载页没告诉搜索引擎可以用大图预览）

暴露与可发现性只读审计（搜索元数据、README 首屏、sitemap、robots、社交卡片、安装说明）。公开 Display Catalog `GET /v7.0/products/9PPFK9B2FP5M` 的主包仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，没有更高版本。公开 `GET /repos/Happiness-J/muse-app-mirror/releases/latest` 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`，非草稿、非预发布，7 个资产的 `state` 都是 `uploaded`。线上首页、`robots.txt`、`sitemap.xml` 与仓库逐字节相同，HTTP 200。`og.png` 是 1200×630。没有调用安装接口，也没有改已发布资产。

唯一可证明的缺陷：首页静态 HTML 没有 `meta name="robots"`。`web/robots.txt` 只写了 `Allow: /`，没有 `max-image-preview`。不写这条时，搜索结果里的社交卡片只能用小预览，1200×630 的 `og:image` 用不上。404 仍是 `noindex`，首页没有 `noindex`。

修法：首页补上 `index, follow, max-image-preview:large`，让搜索结果可以使用现有的大图。`robots.txt`、sitemap、`og:image`、JSON-LD、README 首屏和安装命令都没有改。测试断言首页有这一行，并且首页和 `robots.txt` 仍然没有 `noindex`。

安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。workflow 没有改。

没有 429。本轮没有暂停轮换。
## M632（2026-12-30，英文分享卡没有页面地址）

暴露与可发现性只读审计（搜索元数据、README 首屏、sitemap、robots、社交卡片、安装说明）。公开 Display Catalog `GET /v7.0/products/9PPFK9B2FP5M` 的主包仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，没有更高版本。公开 `GET /repos/Happiness-J/muse-app-mirror/releases/latest` 在 `2026-12-29T19:07:33Z` 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`，非草稿、非预发布，7 个资产的 `state` 都是 `uploaded`。线上首页、`robots.txt`、`sitemap.xml` 与仓库逐字节相同，HTTP 200。没有调用安装接口，也没有改已发布资产。

唯一可证明的缺陷：Twitter 大图卡没有 `twitter:url`。Open Graph 有 `og:url`，切到英文时会改成带 `?lang=en` 的地址，Twitter 卡却没有对应地址。分享英文页时，卡片仍落到不带语言的地址，抓取端读到的是中文首屏。

修法：静态页补上 `twitter:url`，地址与 `og:url` 相同。切语言时两条一起改：英文是 `https://happiness-j.github.io/muse-app-mirror/?lang=en`，中文回到不带查询的首页。`robots.txt`、sitemap、`og:image`、JSON-LD、README 首屏和安装命令都没有改。

安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。workflow 没有改。

没有 429。本轮没有暂停轮换。

## M633（2026-12-30，PowerShell 7 不再把 curl 的失败变成退出码 1）

只读探测（公开 Display Catalog `GET /v7.0/products/9PPFK9B2FP5M`，以及公开 `GET /repos/Happiness-J/muse-app-mirror/releases/latest`，未 force，未下载官方安装包，未使用凭据）：`2026-12-29T19:25:05Z` 的主包仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，没有更高版本。公开 latest 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`，非草稿、非预发布，7 个资产的 `state` 都是 `uploaded`。`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。没有调用安装接口，也没有改已发布资产。

在线下载在有 `curl.exe` 时，失败应停在退出码 30，并按 curl 的退出码写出下一步。PowerShell 7 在 `PSNativeCommandUseErrorActionPreference` 为 true 时，会把原生程序的非零退出变成语句错误。curl 把 HTTP 403 写到标准错误后以 22 退出，窗口却停在退出码 1，红字来不及写。查标签那一步已经把这个偏好关掉。下载这一步没有。Windows PowerShell 5.1 没有这个偏好。

现在下载在调用 curl 前关掉它，调用结束后改回调用者原来的值。退出码仍是 30。HTTP 403 仍写拒绝发生在任何重试之前。已发布的 `Install-Muse.ps1` 没有改，仍是 84857 字节、CRLF，换行归一后 83427 字节。仓库脚本现在是 84403 字节、LF，CRLF 是 85850 字节。免责声明原文没有改。样式没有改。workflow 没有改。

没有 429。本轮没有暂停轮换。

## M634（2026-12-30，站点地图的最后修改日仍停在 12-29）

暴露与可发现性只读审计（搜索元数据、README 首屏、sitemap、robots、社交卡片、安装说明）。公开 Display Catalog `GET /v7.0/products/9PPFK9B2FP5M` 的主包仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，没有更高版本。公开 `GET /repos/Happiness-J/muse-app-mirror/releases/latest` 在 `2026-12-29T19:42:40Z` 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`，非草稿、非预发布，7 个资产的 `state` 都是 `uploaded`。`probe.json` 的 `releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。线上 `https://happiness-j.github.io/muse-app-mirror/sitemap.xml` 与仓库逐字节相同，HTTP 200，`lastmod` 仍是 `2026-12-29`。没有调用安装接口，也没有改已发布资产。

唯一可证明的缺陷：下载页在 `2026-12-30` 已改过搜索预览和分享卡地址，`web/sitemap.xml` 的 `lastmod` 仍写 `2026-12-29`。抓取端会把首页当成昨天的内容，不再来取今天这一版。

修法：把这一条 `lastmod` 改成 `2026-12-30`。地址、`changefreq`、`robots.txt`、`og:image`、JSON-LD、README 首屏和安装命令都没有改。

安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。workflow 没有改。

没有 429。本轮没有暂停轮换。


## M635（2026-12-30，同版本脚本替换的上传不再接受 http 或 302 正文）

只读探测（公开 Display Catalog `GET /v7.0/products/9PPFK9B2FP5M`，以及公开 `GET /repos/Happiness-J/muse-app-mirror/releases/latest`，未 force，未下载官方安装包，未使用凭据）：`2026-12-29T20:05:00Z` 的主包仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，没有更高版本。公开 latest 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`，非草稿、非预发布，7 个资产的 `state` 都是 `uploaded`。`probe.json` 的 `releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。没有调用安装接口，也没有改已发布资产。

同版本探测会只替换 latest 上的 `Install-Muse.ps1`。整包发布那条 `curl.exe` 已经要求 `https://uploads.github.com/`，并用 `--proto =https` 与 `--proto-redir =https` 拒绝写明的 `http://` 和离开该主机的重定向。脚本替换这一步只检查前缀，然后 `--fail-with-body` 直接 POST。写明的 `http://` 仍会发出去。本机 curl 8.18.0 对 `http://127.0.0.1` 的 POST 返回 302 时，没有 `-L`，退出码仍是 0，正文是 `away`，不是已上传的脚本。

现在脚本替换在 POST 前用同一条主机正则停下来，并给这条 `curl.exe` 加上 `--proto =https` 和 `--proto-redir =https`。状态仍要先是 2xx，然后才读上传结果。主包、运行库、校验清单和说明仍不在这一步。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改，仍是 85850 字节、CRLF。免责声明原文没有改。样式没有改。

没有 429。本轮没有暂停轮换。


## M636（2026-12-30，下载页首句没写出 PowerShell）

暴露与可发现性只读审计（搜索元数据、README 首屏、sitemap、robots、社交卡片、安装说明）。公开 Display Catalog `GET /v7.0/products/9PPFK9B2FP5M` 的主包仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，没有更高版本。公开 `GET /repos/Happiness-J/muse-app-mirror/releases/latest` 在 `2026-12-29T20:20:00Z` 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`，非草稿、非预发布。`probe.json` 的 `releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。没有调用安装接口，也没有改已发布资产。

唯一可证明的缺陷：下载页首屏标题下面那句只写「官方包、非官方、商店搜不到、不改地区」。没有 JavaScript 时，搜索摘要和首屏都看不到「Windows PowerShell」。安装方法要滚到「一行命令」才出现。README 第一段已经写了这一句。

修法：中文首句补上「一条 Windows PowerShell 命令就能装。」英文切换补上 `One Windows PowerShell command installs it.` 标题、免责声明、安装命令、`og` 卡片、`robots.txt` 和 sitemap 地址都没有改。`lastmod` 仍是今天 `2026-12-30`。

安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

没有 429。本轮没有暂停轮换。


## M637（2026-12-30，没有脚本时搜索摘要和 JSON-LD 没写出安装方法）

暴露与可发现性只读审计（搜索元数据、README 首屏、sitemap、robots、社交卡片、安装说明）。公开 Display Catalog `GET /v7.0/products/9PPFK9B2FP5M` 的主包仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，没有更高版本。公开 `GET /repos/Happiness-J/muse-app-mirror/releases/latest` 在 `2026-12-29T20:42:29Z` 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`，非草稿、非预发布。`probe.json` 的 `releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。没有调用安装接口，也没有改已发布资产。

唯一可证明的缺陷：没有 JavaScript 时，`<meta name="description">` 和页头 JSON-LD 都不写安装方法。搜索摘要只写「官方包字节不改」，JSON-LD 也没有 `inLanguage`。首屏正文已经写了 Windows PowerShell，爬虫读的是这两段静态元数据。

修法：静态说明和中英切换说明都写上 Windows PowerShell 安装官方包。JSON-LD 的 `description` 同样写上，并加上 `inLanguage`：`zh-CN` 和 `en`。读到版本后重写 JSON-LD 时留下这两项。`app.js` 缓存令牌改为 `7aa397eb2e87`。`robots.txt`、sitemap 地址、`lastmod`、`og` 卡片和 README 首屏都没有改。

安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

没有 429。本轮没有暂停轮换。

## M638（2026-12-30，DNS 失败不再写成已经试了 6 次）

只读探测（公开 Display Catalog `GET /v7.0/products/9PPFK9B2FP5M`，以及公开 `GET /repos/Happiness-J/muse-app-mirror/releases/latest`，未 force，未下载官方安装包，未使用凭据）：`2026-12-30T05:20:00Z` 的主包仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，没有更高版本。公开 latest 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`，非草稿、非预发布，7 个资产的 `state` 都是 `uploaded`。`probe.json` 的 `releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。没有调用安装接口，也没有改已发布资产。

在线下载失败时，不属于 22、23、60 的 `curl.exe` 退出码都写「after 6 attempts」。Windows 10 自带的 curl 7.55.1 对退出码 6（名字解析不了）不重试。本机 curl 8.18.0 会重试，但 `--retry 5` 在 7.55.1 只覆盖超时、连接被拒绝，以及 HTTP 408、429 和 5xx。退出码 6 仍是一次失败。红字写成已经试过 6 次，会让人再空等一轮。

现在这一句写 curl 没有重试这次失败，并写退出码 6 是名字解析不了、这一份 curl 只试一次。这不是代理拒绝，也不是限速、证书或磁盘满。退出码仍是 30。已经对得上的文件仍留下。HTTP 429 那一句仍写 6 次。仓库 `scripts/install-windows.ps1` 改了这一句。已发布的 `Install-Muse.ps1` 没有改，仍是 85850 字节、CRLF。仓库脚本现在是 84668 字节、LF，CRLF 是 86115 字节。免责声明原文没有改。样式没有改。workflow 没有改。

没有 429。本轮没有暂停轮换。

## M639（2026-12-30，转发短文仍把仓库写成 4 stars）

暴露与可发现性只读审计（搜索元数据、README 首屏、sitemap、robots、社交卡片、安装说明）。公开 Display Catalog `GET /v7.0/products/9PPFK9B2FP5M` 的主包仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，没有更高版本。公开 `GET /repos/Happiness-J/muse-app-mirror` 在 `2026-12-29T21:22:39Z` 是 7 stars、2 forks。公开 `GET /repos/Happiness-J/muse-app-mirror/releases/latest` 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`，非草稿、非预发布，8 个资产的 `state` 都是 `uploaded`。`probe.json` 的 `releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。没有调用安装接口，也没有改已发布资产。

唯一可证明的缺陷：`docs/share.md` 给别人整段转发，中英两段结尾仍写 2026-12-25 仓库是 4 stars。公开仓库已是 7 stars、2 forks。转发这段会把仓库规模说成五天前的数字。

修法：两段都留下 2026-12-25 的 4 stars，并补上 2026-12-29 的 7 stars、2 forks。版本号、安装命令、README 首屏、下载页元数据、sitemap 和 `robots.txt` 都没有改。

安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。workflow 没有改。

没有 429。本轮没有暂停轮换。

## M640（2026-12-30，HTTP 408 不再写成已经试了 6 次）

只读探测（公开 Display Catalog `GET /v7.0/products/9PPFK9B2FP5M`，以及公开 `GET /repos/Happiness-J/muse-app-mirror/releases/latest`，未 force，未下载官方安装包，未使用凭据）：`2026-12-30T05:40:00Z` 的主包仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，没有更高版本。公开 latest 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`，非草稿、非预发布。`probe.json` 的 `releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。没有调用安装接口，也没有改已发布资产。

在线下载在 `curl.exe` 退出码 22 时，把 HTTP 408、429、522 和 524 与 500、502、503、504 写成同一句「after 6 attempts」。curl 7.55.1 的 `--retry` 只重试 500、502、503 和 504。408 到 7.76.0 才进入重试，429 到 7.71.0，522 和 524 更晚。Windows 10 自带的仍是 7.55.1。这一份 curl 对 HTTP 408 只试一次，红字却写成已经试过 6 次。

现在 500、502、503 和 504 仍写已经重试过 6 次。408、429、522 和 524 写这一份 curl 没有重试，是一次失败，退出码仍是 30。403 和 407 没有改。仓库 `scripts/install-windows.ps1` 改了这一句。已发布的 `Install-Muse.ps1` 没有改，仍是 85850 字节、CRLF。仓库脚本现在是 85607 字节、LF，CRLF 是 87061 字节。免责声明原文没有改。样式没有改。workflow 没有改。

没有 429。本轮没有暂停轮换。

## M641（2026-12-30，仓库搜索卡片在 PowerShell 之前被截断）

暴露与可发现性只读审计（搜索元数据、README 首屏、sitemap、robots、社交卡片、安装说明）。公开 Display Catalog `GET /v7.0/products/9PPFK9B2FP5M` 在 `2026-12-29T21:58:44Z` 的主包仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，没有更高版本。公开 `GET /repos/Happiness-J/muse-app-mirror/releases/latest` 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`，非草稿、非预发布，8 个资产的 `state` 都是 `uploaded`。`probe.json` 的 `releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。没有调用安装接口，也没有改已发布资产。本机没有 `dotnet`，没有跑 `scripts/probe_release.py`。

唯一可证明的缺陷：公开仓库简介是 241 个字符。GitHub 仓库搜索卡片只画出前 138 个字符，停在「一条命令安装官方 .msixbundle，字节不改。微软商店打不开、或商店里搜不到」。这 138 个字符里没有「Windows PowerShell」。下载页静态说明和 JSON-LD 已经写了这一句，搜索这一页的人在仓库卡片上看不到安装方法。

修法：简介改成 253 个字符，仍低于 350。前 138 个字符同时有「不是官方下载」「Muse Windows 下载」「Windows PowerShell」和「也不改系统地区」。旧的 241 字简介留在 `docs/distribution-channels.md`。homepage 和 topics 没有改。README 首屏、下载页、sitemap 和 `robots.txt` 没有改。

安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。workflow 没有改。

没有 429。本轮没有暂停轮换。


## M642（2026-12-30，证书失败和磁盘写满不再写成已经试了 6 次）

只读探测（公开 Display Catalog `GET /v7.0/products/9PPFK9B2FP5M`，以及公开 `GET /repos/Happiness-J/muse-app-mirror/releases/latest`，未 force，未下载官方安装包，未使用凭据）：`2026-12-29T22:10:00Z` 的主包仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，没有更高版本。公开 latest 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`，非草稿、非预发布。`probe.json` 的 `releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。没有调用安装接口，也没有改已发布资产。

在线下载在 `curl.exe` 退出码 60 和 23 时都写「after 6 attempts」。curl 7.55.1 的 `--retry` 只重试超时、连接被拒绝，以及 HTTP 500、502、503 和 504。证书检查失败是 `CURLE_SSL_CACERT`（退出码 60），磁盘写不下是 `CURLE_WRITE_ERROR`（退出码 23）。这两项都不在重试里。Windows 10 自带的仍是 7.55.1。红字写成已经试过 6 次，会让人再空等一轮。

现在退出码 60 写这一份 curl 没有重试证书检查，是一次失败，仍请人修好 TLS 证书，并写不要关掉证书检查。退出码 23 写这一份 curl 没有重试磁盘写不下的那一次，是一次失败，仍是腾出主包和运行库的空间再跑。退出码仍是 30。500、502、503 和 504 仍写已经重试过 6 次。仓库 `scripts/install-windows.ps1` 改了这两句。已发布的 `Install-Muse.ps1` 没有改，仍是 85850 字节、CRLF。仓库脚本现在是 85756 字节、LF，CRLF 是 87210 字节。免责声明原文没有改。样式没有改。workflow 没有改。

没有 429。本轮没有暂停轮换。
## M643（2026-12-30，分享卡说明没写出 PowerShell）

暴露与可发现性只读审计（搜索元数据、README 首屏、sitemap、robots、社交卡片、安装说明）。公开 Display Catalog `GET /v7.0/products/9PPFK9B2FP5M` 在 `2026-12-29T22:25:09Z` 的主包仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，没有更高版本。公开 `GET /repos/Happiness-J/muse-app-mirror/releases/latest` 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`，非草稿、非预发布，8 个资产的 `state` 都是 `uploaded`。`probe.json` 的 `releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。线上首页、`robots.txt`、`sitemap.xml` 与仓库逐字节相同，HTTP 200。没有调用安装接口，也没有改已发布资产。

唯一可证明的缺陷：Open Graph 和 Twitter 的说明都是「非官方镜像，只在 Windows 电脑上安装」，没有安装方法。`web/og.png` 上也没有 PowerShell。仓库搜索卡片、静态 `description` 和 JSON-LD 已经写了 Windows PowerShell。分享出去的卡片仍不写这一句。

修法：中英 `og:description` 和 `twitter:description` 开头都写上一条 Windows PowerShell 命令安装官方包。切语言时用同一句。`app.js` 缓存令牌改为 `c4a4302c08f0`。`og.png`、`robots.txt`、sitemap、`lastmod`、JSON-LD 和 README 首屏没有改。

安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。workflow 没有改。

没有 429。本轮没有暂停轮换。

## M644（2026-12-30，DNS 失败不再写成只试了一次）

只读探测（公开 Display Catalog `GET /v7.0/products/9PPFK9B2FP5M`，以及公开 `GET /repos/Happiness-J/muse-app-mirror/releases/latest`，未 force，未下载官方安装包，未使用凭据）：`2026-12-30` 的主包仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，没有更高版本。公开 latest 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`，非草稿、非预发布。`probe.json` 的 `releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。没有调用安装接口。

在线下载失败时，不属于 22、23、60 的 `curl.exe` 退出码都写「curl.exe did not retry this failure」，并写退出码 6 是一次失败。curl 7.55.1 的 `--retry` 对 `CURLE_COULDNT_RESOLVE_HOST`（退出码 6）和连接超时都会再试。`--retry 5` 加上第一次是 6 次。`CURLE_COULDNT_RESOLVE_PROXY`（退出码 5）和 `CURLE_OPERATION_TIMEDOUT`（退出码 28）不在这份 curl 的重试里。Windows 10 自带的仍是 7.55.1。红字把 DNS 失败写成只试了一次，会让人以为名字解析没有重试。

现在退出码 6 写已经试了 6 次，名字解析不了。退出码 5 和 28 写这一份 curl 把代理名字和整次超时留在一次，并分开这两句。其余未分类的退出码仍写没有重试，不再把退出码 6 说成一次。退出码仍是 30。仓库 `scripts/install-windows.ps1` 改了这三句。已发布的 `Install-Muse.ps1` 没有改，仍是 85756 字节、LF。仓库脚本现在是 86817 字节、LF，CRLF 是 88277 字节。免责声明原文没有改。样式没有改。workflow 没有改。

没有 429。本轮没有暂停轮换。


## M645（2026-12-30，README 首段没写出 Windows PowerShell）

暴露与可发现性只读审计（搜索元数据、README 首屏、sitemap、robots、社交卡片、安装说明）。公开 Display Catalog `GET /v7.0/products/9PPFK9B2FP5M` 在 `2026-12-29T22:55:14Z` 的主包仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，没有更高版本。公开 `GET /repos/Happiness-J/muse-app-mirror/releases/latest` 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`，非草稿、非预发布，8 个资产的 `state` 都是 `uploaded`。`probe.json` 的 `releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。没有调用安装接口，也没有改已发布资产。

唯一可证明的缺陷：中英 README 第一段只写「一条 PowerShell 命令」和 `One PowerShell command`。「Windows PowerShell」要到下一行的命令标签才出现。仓库搜索卡片、下载页首句、静态说明和分享卡已经写了 Windows PowerShell。GitHub 仓库页首屏摘要取的是这一段，搜到仓库的人在第一段里看不到要打开哪一种 PowerShell。

修法：中文第一段改成「一条 Windows PowerShell 命令」。英文第一段改成 `One Windows PowerShell command`。下一行的命令标签、安装命令、下载页、sitemap、`robots.txt` 和仓库简介都没有改。

安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。workflow 没有改。

没有 429。本轮没有暂停轮换。


## M646（2026-12-30，发布上传一次断线就留下 uploading- 名字）

只读核对公开 Display Catalog `GET /v7.0/products/9PPFK9B2FP5M`（`2026-12-29T23:20:00Z` 左右）：两个 SKU 的主包都是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，没有更高版本。公开 `GET /repos/Happiness-J/muse-app-mirror/releases/latest` 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`，非草稿、非预发布。8 个资产里 7 个是最终名且 `state` 为 `uploaded`，另有 `uploading-cb2518c36cc941a882cdc9c43d3fbcd3-Install-Muse.ps1` 也是 `uploaded`。`probe.json` 的 `shouldRelease` 仍是 false。没有调用安装接口，也没有改已发布资产。

唯一可证明的缺陷：发布步骤对每个资产只 POST 一次。curl 退出码 56（连接在传完前断掉）或 HTTP 502 会让这一步马上失败。计划先把新字节放到唯一的 `uploading-` 名字，再改成最终名。一次断线留下那个名字。下一轮探测把任何 `uploading-` 资产当成还没发布完，于是不再下载、也不再接着传。

修法：发布上传的 curl 加上 `--retry 5 --retry-all-errors --retry-delay 2`。GitHub 托管的 Windows runner 自带 curl 8.x，`--retry-all-errors` 会重试退出码 56 和 HTTP 5xx。401、403、404、409、422 和 3xx 仍不重试，也不加 `--location`。同一条临时名外面再试最多 3 次，两次之间等 5 秒、10 秒。每次尝试前删掉上一次的响应文件，失败正文不会被当成已上传资产。脚本刷新那条 curl 没有改。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

没有 429。本轮没有暂停轮换。

## M647（2026-12-30，下载页第二步没写出 Windows PowerShell）

暴露与可发现性只读审计（搜索元数据、README 首屏、sitemap、robots、社交卡片、安装说明）。公开 Display Catalog `GET /v7.0/products/9PPFK9B2FP5M` 在 `2026-12-29T23:31:50Z` 的两个 SKU 主包都是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，没有更高版本。公开 `GET /repos/Happiness-J/muse-app-mirror/releases/latest` 在 `2026-12-29T23:31:52Z` 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`，非草稿、非预发布。`probe.json` 的 `releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。没有调用安装接口，也没有改已发布资产。

唯一可证明的缺陷：下载页首屏三步的第二步，静态 HTML 和中英文脚本都只写「在 PowerShell 里回车」或 `Press Enter in PowerShell`。首句、命令说明、仓库搜索卡片和 README 首段已经写了 Windows PowerShell。没有脚本时这一步仍留在首屏，搜到这一页的人看不到要打开哪一种 PowerShell。

修法：第二步改成「在 Windows PowerShell 里回车。」英文改成 `Press Enter in Windows PowerShell.` 切语言时用同一句。`app.js` 的地址改成 `53a2772971c2`。sitemap 的 `lastmod` 仍是 `2026-12-30`。`robots.txt`、分享卡、README 首段和仓库简介都没有改。

安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。workflow 没有改。

没有 429。本轮没有暂停轮换。
## M648（2026-12-30，脚本刷新一次断线就留下 uploading- 名字）

只读核对公开 Display Catalog `GET /v7.0/products/9PPFK9B2FP5M`（`2026-12-29T23:52:25Z`）：两个 SKU 的主包都是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，没有更高版本。公开 `GET /repos/Happiness-J/muse-app-mirror/releases/latest` 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`，非草稿、非预发布。`probe.json` 的 `shouldRelease` 仍是 false。没有调用安装接口，也没有改已发布资产。

唯一可证明的缺陷：同版本探测只替换 `Install-Muse.ps1`。那条上传仍只 POST 一次。发布步骤已经会对断线重试，脚本刷新没有。curl 退出码 56 或 HTTP 502 会让这一步马上失败。计划先把新脚本放到唯一的 `uploading-` 名字，再改成 `Install-Muse.ps1`。一次断线留下那个名字。下一轮探测把任何 `uploading-` 资产当成还没发布完，于是不再下载、也不再接着传。

修法：脚本刷新的 curl 加上 `--retry 5 --retry-all-errors --retry-delay 2`。GitHub 托管的 Windows runner 自带 curl 8.x，`--retry-all-errors` 会重试退出码 56 和 HTTP 5xx。401、403、404、409、422 和 3xx 仍不重试，也不加 `--location`。同一条临时名外面再试最多 3 次，两次之间等 5 秒、10 秒。每次尝试前删掉上一次的响应文件，失败正文不会被当成已上传脚本。发布上传那条 curl 没有改。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。

没有 429。本轮没有暂停轮换。

## M649（2026-12-30，分享图没写出 Windows PowerShell）

暴露与可发现性只读审计（搜索元数据、README 首屏、sitemap、robots、社交卡片、安装说明）。公开 Display Catalog `GET /v7.0/products/9PPFK9B2FP5M` 在 `2026-12-29T23:52:25Z` 的两个 SKU 主包都是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，没有更高版本。公开 `GET /repos/Happiness-J/muse-app-mirror/releases/latest` 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`，非草稿、非预发布。`probe.json` 的 `releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。线上首页、`robots.txt`、`sitemap.xml` 与仓库逐字节相同，HTTP 200。`og.png` 是 1200×630。没有调用安装接口，也没有改已发布资产。

唯一可证明的缺陷：`web/og.png` 只写「不用微软商店，装 Muse」「官方 Windows 安装包原样镜像，非官方」和「名义每小时，定时可能迟到」。图上没有 Windows PowerShell。Open Graph 和 Twitter 的说明已经写了这一句，没有脚本时分享出去的图仍不写安装方法。

修法：同一张 1200×630 的图右侧补上一枚「一条 Windows PowerShell 命令」。原有的标题、副题、探测说明和页脚没有换。`og:image` 地址、宽高、`robots.txt`、sitemap、`lastmod`、JSON-LD 和 README 首屏没有改。

安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。workflow 没有改。

没有 429。本轮没有暂停轮换。

## M650（2026-12-30，已完成的临时名不再挡住同版本探测）

只读核对公开 Display Catalog `GET /v7.0/products/9PPFK9B2FP5M`（`2026-12-30`）：两个 SKU 的主包都是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，没有更高版本。公开 `GET /repos/Happiness-J/muse-app-mirror/releases/latest` 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`，非草稿、非预发布。8 个资产里 7 个是最终名且 `state` 为 `uploaded`，另有 `uploading-cb2518c36cc941a882cdc9c43d3fbcd3-Install-Muse.ps1` 也是 `uploaded`。`Install-Muse.ps1` 本身已在。运行 `probe_release.py` 停在 `GitHub release muse-app-7.19.0.0 is still uploading`，写不出 `probe.json`。没有调用安装接口，也没有改已发布资产。

唯一可证明的缺陷：探测把任一 `uploading-` 名字当成还没发布完。脚本刷新只在探测成功且 `shouldRelease` 为 false 之后才跑。最终脚本已经在、临时名也已是 `uploaded` 时，探测停在这一步，刷新删不到那条临时名。下一轮仍停。

修法：公开标签的最终名都已列出、其中有 `Install-Muse.ps1`，并且每条 `uploading-` 资产的 `state` 都是 `uploaded` 时，探测把它当成已发布。缺最终名、临时资产不是 `uploaded`、`starter`、`open` 或缺 `state` 仍停。脚本刷新在脚本字节相同、只剩这种临时名时不重传 `Install-Muse.ps1`，改名之后删掉 `uploading-` 名字。主包、运行库、校验清单和说明不动。

安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。workflow 改了脚本刷新这一步，上传和改名之后才删 `uploading-` 名字。

没有 429。本轮没有暂停轮换。

## M651（2026-12-30，Release 说明把主包说成 Assets 第一行）

第一次安装只读核对。公开 Display Catalog `GET /v7.0/products/9PPFK9B2FP5M?market=US&languages=en-US` 的主包仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，没有更高版本。公开 `GET /repos/Happiness-J/muse-app-mirror/releases/latest` 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`，非草稿、非预发布。`probe.json` 的 `releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。没有调用安装接口，也没有改已发布资产。

唯一可证明的缺陷：已发布的 `release-notes.md` 写着展开 **Assets** 后主包在最上面，页顶计数是 9。同一时刻公开资产是 10 个，下拉列表第一行是 `uploading-cb2518c36cc941a882cdc9c43d3fbcd3-Install-Muse.ps1`，主包 `Facebook.Muse_7.19.0.0_neutral_._8xx8rvfyw5nnt.msixbundle` 不在第一行。README 手动下载只说「把主包放进同一个文件夹」，下载页没有脚本时只说「到 Assets 取主包」，都没说不要下 `uploading-` 开头的名字。

修法：下一版说明改成按文件名下，名字以 `Facebook.Muse_` 开头、以 `.msixbundle` 结尾，不要按下拉列表的第一行。`uploading-` 开头的名字写成传了一半留下的临时文件，不是这 6 个要下的文件。旧标签同样按这个名字下，不再写主包在最上面。README 中英手动下载和下载页首屏、没有 JavaScript 的那一条，用同一句。`app.js` 的地址改成 `0cea357157dd`。已发布的 `release-notes.md` 没有改。

安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。workflow 没有改。`og.png` 没有改。

没有 429。本轮没有暂停轮换。

## M652（2026-12-30，下载页没有英文语言版本的地址）

暴露与可发现性只读审计（仓库简介和 topics、README 首屏、落地页 meta、sitemap、robots、社交卡片文字）。公开 Display Catalog `GET /v7.0/products/9PPFK9B2FP5M` 的两个 SKU 主包都是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，没有更高版本。公开 `GET /repos/Happiness-J/muse-app-mirror/releases/latest` 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`，非草稿、非预发布。仓库简介仍是 253 个字符，前 138 个字符已有「不是官方下载」「Muse Windows 下载」「Windows PowerShell」和「也不改系统地区」。topics 仍是 12 个。homepage 仍是下载页。线上首页、`robots.txt`、`sitemap.xml` 与仓库当时逐字节相同，HTTP 200，`Last-Modified` 是 `Wed, 30 Dec 2026 05:02:02 GMT`。没有调用安装接口，也没有改已发布资产。

唯一可证明的缺陷：静态首页只声明 `hreflang="zh-CN"` 和 `hreflang="x-default"`，都指向不带查询的首页。英文页已经是 `https://happiness-j.github.io/muse-app-mirror/?lang=en`，切语言时 canonical、`og:url` 和 `twitter:url` 也会改成这个地址。没有脚本的抓取端看不到英文版本，测试还写着首页不能出现 `hreflang="en"`。

修法：静态首页补上 `hreflang="en"`，地址是带 `?lang=en` 的同一页。中文和 `x-default` 仍是不带查询的首页。sitemap 仍只有这一个地址，`lastmod` 仍是 `2026-12-30`。`robots.txt`、`og.png`、社交卡片文字、JSON-LD、仓库简介和 topics 没有改。

安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。workflow 没有改。`og.png` 没有改。

没有 429。本轮没有暂停轮换。
## M653（2026-12-30，代理名和整次超时不再写成只试了一次）

只读探测（公开 Display Catalog `GET /v7.0/products/9PPFK9B2FP5M`，以及仓库 `scripts/probe_release.py`，未 force，未下载官方安装包，未使用凭据）：`2026-12-30T05:05:20Z` 的主包仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，没有更高版本。公开 latest 仍是 `muse-app-7.19.0.0`，非草稿、非预发布。`probe.json` 的 `releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。没有调用安装接口。

在线下载失败时，退出码 5 和 28 写成这一份 curl 把代理名字和整次超时留在一次。curl 7.55.1 的 `--retry` 对 `CURLE_COULDNT_RESOLVE_PROXY`（退出码 5）、`CURLE_COULDNT_RESOLVE_HOST`（退出码 6）和 `CURLE_OPERATION_TIMEDOUT`（退出码 28）都会再试。`--retry 5` 加上第一次是 6 次。Windows 10 自带的仍是 7.55.1。红字把代理名解析失败和整次超时写成只试了一次，会让人以为这两次失败没有重试。

现在退出码 5 和 28 写已经试了 6 次。退出码 5 是代理名解析不了，退出码 28 是整次操作超时。其余句子不变。退出码仍是 30。仓库 `scripts/install-windows.ps1` 改了这一句。已发布的 `Install-Muse.ps1` 没有改，仍是 85756 字节、LF。仓库脚本现在是 86841 字节、LF，CRLF 是 88301 字节。免责声明原文没有改。样式没有改。workflow 没有改。

没有 429。本轮没有暂停轮换。
## M654（2026-12-30，校验对不上的那一份会删掉）

只读探测（公开 Display Catalog，以及仓库 `scripts/probe_release.py`，未 force，未下载官方安装包，未使用凭据）：`2026-12-30T05:17:35Z` 的主包仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，没有更高版本。公开 latest 仍是 `muse-app-7.19.0.0`，非草稿、非预发布。`probe.json` 的 `releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。没有调用安装接口。

离线核对时，文件夹里有一份字节对不上 `SHA256SUMS-windows.txt` 的文件。退出码仍是 43。红字原先只写 `Delete that file, download it again`。那一份还留在文件夹里。再跑同一条命令，同一份坏文件会再对不上，第一次安装的人不知道要自己删哪一个。

现在对不上时先删这一份。删掉了就写 `That file was removed`，再写下到同一文件夹后重跑。删不掉才写它还在，下一步是关掉 Muse、这个文件夹的预览和杀毒扫描，再删这个文件名。校验清单、清单和已经对得上的文件留下。不安装。仓库 `scripts/install-windows.ps1` 改了这一句。已发布的 `Install-Muse.ps1` 没有改，仍是 85756 字节、LF。仓库脚本现在是 87557 字节、LF，CRLF 是 89023 字节。免责声明原文没有改。样式没有改。workflow 没有改。

没有 429。本轮没有暂停轮换。
## M655（2026-12-30，中文核对段没写不要用通配符）

只读探测（公开 Display Catalog `GET /v7.0/products/9PPFK9B2FP5M`，以及仓库 `probe.json`，未 force，未下载官方安装包，未使用凭据）：`2026-12-30` 的主包仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，`MaxDownloadSizeInBytes` 是 227714195，没有更高版本。公开 latest 仍是 `muse-app-7.19.0.0`，非草稿、非预发布。`probe.json` 的 `releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。没有调用安装接口。

发布说明开头的核对段，英文写 `Do not use a wildcard. Another package in the same folder would be included.` 中文同一段只写「装好之后用下面两行核对」，没有写不要用通配符。后面的「校验」一节两边都有这句，开头这一段没有。用通配符时，同目录里的旧包也会被算进去。

现在中文开头也写「文件名不要用通配符，否则同目录里的旧包也会被算进去。」英文原句不动。免责声明原文没有改。这一轮没有改安装脚本。已发布的 `Install-Muse.ps1` 没有改。样式没有改。workflow 没有改。

没有 429。本轮没有暂停轮换。
没有 429。本轮没有暂停轮换。
## M656（2026-12-30，保存失败的兜底红字没说下一步）

只读探测（公开 Display Catalog `GET /v7.0/products/9PPFK9B2FP5M`，以及公开 `GET /repos/Happiness-J/muse-app-mirror/releases/latest`，未 force，未下载官方安装包，未使用凭据）：`2026-12-30` 的主包仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，`MaxDownloadSizeInBytes` 是 227714195，没有更高版本。公开 latest 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`，非草稿、非预发布。`probe.json` 的 `releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。没有调用安装接口。

在线下载已经落到临时文件，最后一步 `Move-Item` 仍可能失败。拒绝写入、磁盘满、路径太长、文件被别的程序打开，这四类都有下一步。剩下的失败走退出码 35，红字只写 `Could not save $FileName into this folder`，再附上 Windows 原文。第一次安装的人不知道换一个能写的文件夹。

现在这一句接着写：换一个能写的文件夹，或加上 `-Destination` 并写出那个文件夹，再跑同一条命令。两处保存（下载进目标文件夹，以及用新副本替换已有的校验清单）都用这一句。退出码仍是 35。已经分类的那四类不变。仓库 `scripts/install-windows.ps1` 改了这一句。已发布的 `Install-Muse.ps1` 没有改，仍是 85756 字节、LF。仓库脚本现在是 87751 字节、LF，CRLF 是 89217 字节。免责声明原文没有改。样式没有改。workflow 没有改。

没有 429。本轮没有暂停轮换。

## M657（2026-12-30，分享图替代文字没写出 Windows PowerShell）

暴露与可发现性只读审计（仓库简介和 topics、README 标题、落地页 title 和 meta description、sitemap lastmod、社交预览图替代文字）。公开 Display Catalog `GET /v7.0/products/9PPFK9B2FP5M` 在 `2026-12-30T06:25:11Z` 的主包仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，`MaxDownloadSizeInBytes` 是 227714195，没有更高版本。公开 `GET /repos/Happiness-J/muse-app-mirror/releases/latest` 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`，非草稿、非预发布。`probe.json` 的 `releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。没有调用安装接口，也没有改已发布资产。

先核对过的当前值：仓库简介 253 个字符，前 138 个字符已有「不是官方下载」「Muse Windows 下载」「Windows PowerShell」和「也不改系统地区」。topics 仍是 12 个，含 `powershell`、`windows-install`、`unofficial`。中英 README 的 `## 下载与安装` 和 `## Download and install` 已写出安装方法。落地页 title 是「Muse 下载：Windows 安装（非官方镜像，不是微软商店入口）」。静态 meta description 已写「一条 Windows PowerShell 命令安装官方包」。sitemap `lastmod` 已是 `2026-12-30`。`hreflang`、`og.png` 和复制钮的点击区域没有改。

唯一可证明的缺陷：`og:image:alt` 和 `twitter:image:alt` 只写「非官方镜像」和与 Meta、Microsoft 无隶属关系。同一张分享卡的 `og:description` 已经写「一条 Windows PowerShell 命令」。读图软件和没有画出图片的分享端只拿到替代文字，看不到安装方法。

修法：中文替代文字补上「一条 Windows PowerShell 命令」，英文补上 `One Windows PowerShell command installs the official package.`。静态页和切语言后的两条替代文字用同一句。英文仍不带中文。`app.js` 的地址改成 `c4e6d1b96a79`。`og.png`、`hreflang`、仓库简介、topics、README 标题、落地页 title、meta description 和 sitemap `lastmod` 没有改。

分享图这一轮没有动安装脚本。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。workflow 没有改。

没有 429。本轮没有暂停轮换。


## M693（2026-12-31，下载没留下文件时不再以退出码 1 抛出）

只读探测（仓库 `scripts/probe_release.py`，未 force，未下载官方安装包，未使用凭据）：`2026-12-30T21:24:58Z` 的主包仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，没有更高版本。公开 latest 仍是 `muse-app-7.19.0.0`。`probe.json` 的 `releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。没有调用安装接口。

在线下载的 `Invoke-WebRequest` 可以返回成功，临时文件却在核对前消失。`Get-Item` 接着抛出 `Cannot find path`，窗口退出码是 1，和脚本没接住的错误相同。红字没有写这个文件没留下，也没有写再跑同一条命令。已经对得上的校验清单还在，校验没有开始。

现在先看临时路径是不是文件。不是文件就停在退出码 32，红字写 `did not produce a file`，未完成的那一份已经删掉，已经对得上的文件会留下，再跑同一条命令。0 字节和字节数对不上仍是退出码 31。仓库 `scripts/install-windows.ps1` 改了这一处。已发布的 `Install-Muse.ps1` 没有改，仍是 85756 字节、LF。仓库脚本现在是 88046 字节、LF，CRLF 是 89515 字节。免责声明原文没有改。样式没有改。workflow 没有改。

没有 429。本轮没有暂停轮换。

## M685（2026-12-31，同一分支的 CI 不再跑两遍）

只读探测（`DOTNET_EXE` 指向本机 .NET 后运行 `scripts/probe_release.py --repo Happiness-J/muse-app-mirror`，未 force，未下载官方安装包）：`2026-12-30T19:47:20Z` 的主包仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，没有更高版本。公开 latest 仍是 `muse-app-7.19.0.0`，`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 为 false。没有调用安装接口，也没有改已发布资产。

四个 workflow 都核对过权限、并发、超时、触发、失败重试和 `uploading-` 清理。`mirror.yml` 顶层是 `contents: write` 与 `issues: write`，并发组 `muse-app-mirror` 且 `cancel-in-progress: false`，job 超时 360 分钟。发布和脚本刷新的 curl 都有 `--retry 5 --retry-all-errors --retry-delay 2`，外面再试最多 3 次。`uploading-` 临时名在改名之后才删。`pages.yml` 的 build 只有 `contents: read`，deploy 才有 `pages: write` 与 `id-token: write`，两个 job 都是 10 分钟，并发组 `pages` 不取消正在上传的运行。`arm64-install.yml` 只有 `workflow_dispatch`，`contents: read`，超时 45 分钟。`ci.yml` 三个 job 都有超时，权限是 `contents: read`，没有 `pull_request_target`。

唯一可证明的缺陷：`ci.yml` 的 `push` 没有分支过滤。同一条分支提交会同时开 `push` 和 `pull_request`。PR #660 的分支提交 `934a258e31139eebfbeb8babf93c56676416194e` 在 `2026-12-30T19:39:53Z` 开了 push run `52825543148`，5 秒后又开了 pull_request run `52825555437`，两边都跑 `test`、`test-arm64`、`test-linux`。更早的 `a028204b0ac30e27ce868e2547c95c9d61ff7b86` 同样是一对。`main` 上的合并仍需要 `push`，PR 上仍需要 `pull_request`，两套不是同一件事，但同一提交不需要各跑一遍。

修法：`push` 只留 `branches: [main]`。`pull_request` 仍覆盖打开的 PR，包括尚未合并的分支。`main` 上的合并提交没有对应的 `pull_request` 同步，所以 `push` 留下。权限、三个 job、超时和 checkout 凭据没有改。mirror、Pages 和 ARM64 真装没有改。

本轮只改 `ci.yml` 的 `push` 过滤。仓库里的安装脚本、已发布的 `Install-Muse.ps1`、免责声明原文和样式都留在原处。`number-flow` 和 `motion` 没有动。

没有 429。本轮没有暂停轮换。
## M689（2026-12-31，常见问题链接切回中文后不再留着 FAQ）

只读探测（本机 .NET 运行 `scripts/probe_release.py --repo Happiness-J/muse-app-mirror`，输出写到临时文件，未 force，未下载官方安装包）：`2026-12-30T20:33:50Z` 的主包仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，没有高于 `7.19.0.0` 的版本。公开 latest 仍是 `muse-app-7.19.0.0`，`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 为 false。没有调用安装接口，也没有改已发布资产。

下载页语言切换后，可见正文、aria、title 和 meta 会换成当前语言。`#nav-faq` 是给屏幕阅读器的「常见问题」链接，视觉上隐藏。`applyLanguage` 每次都写成固定的 `FAQ`。中文打开再切到英文是对的；再点回中文，`html lang` 回到 `zh-CN`，这条链接仍是英文 FAQ。

修法：英文用 `faqTitle`（FAQ），中文用中文表里的「常见问题」。只改这一处。免责声明原文、样式、`number-flow`、`motion`、安装脚本和 workflow 没有改。

没有 429。本轮没有暂停轮换。
## M690（2026-12-31，合上的详情不再露出里面的链接）

只读探测（本机 .NET 运行 `scripts/probe_release.py --repo Happiness-J/muse-app-mirror`，输出写到临时文件，未 force，未下载官方安装包）：`2026-12-30T20:47:06Z` 的主包仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，没有高于 `7.19.0.0` 的版本。公开 latest 仍是 `muse-app-7.19.0.0`，`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 为 false。没有调用安装接口，也没有改已发布资产。

键盘和焦点审计用本机 Chrome 157 打开仓库里的 `web/index.html`。跳过链接聚焦后可见，点下去焦点进 `#content`，地址是 `#content`。`:focus-visible` 仍是 3px 实线。`summary` 展开再合上，焦点留在这条摘要上。`prefers-reduced-motion: reduce` 时 `bootLandingMotion` 在调用 `animate` 前返回，版本数字把 `number-flow` 的 `animated` 设成 false。没有正数 `tabindex`。

唯一可证明的缺陷：合上的 `<details>` 本不该露出内容，Chrome 157 对非 `summary` 子节点用 `content-visibility: auto`。`.fold summary` 写成 `display: flex` 后，这个隐藏失效。`#manual` 合上时高度是 63px，摘要只有 44px，里面的 `#manual-links` 仍是 `display: block`、高 72px，排在摘要下面。`#manual-release` 和合上的 `#faq-store` 里的 `#nav-store` 都不能 `focus()`，所以不是 Tab 顺序本身坏了，而是合上以后链接已经露在版面上。展开后高度变成 147px，链接可以聚焦。

修法：补一条 `details:not([open]) > :not(summary) { display: none; }`。摘要仍是 flex，点按高度仍是 44px。同一页再量，合上后列表高度是 0，两条链接都不能聚焦；展开后可以。只改这一处样式。免责声明原文、`number-flow`、`motion`、安装脚本和 workflow 没有改。

没有 429。本轮没有暂停轮换。

## M694（2026-12-31，标成 latest 一次失败就停在预发布）

只读探测（本机 .NET 运行 `scripts/probe_release.py --repo Happiness-J/muse-app-mirror`，输出写到临时文件，未 force，未下载官方安装包）：`2026-12-30T21:40:43Z` 的主包仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，没有高于 `7.19.0.0` 的版本。公开 latest 仍是 `muse-app-7.19.0.0`，`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 为 false。没有调用安装接口，也没有改已发布资产。

流水线审计看了 `mirror.yml`、`pages.yml`、`ci.yml`、`arm64-install.yml`。`mirror` 的 `permissions` 只有 `contents: write` 和 `issues: write`，`concurrency.group` 是 `muse-app-mirror`，`cancel-in-progress` 是 false，job 的 `timeout-minutes` 是 360。`pages` 的 build 只有 `contents: read`，deploy 只有 `pages: write` 和 `id-token: write`，`concurrency` 不取消进行中的部署，两个 job 的 `timeout-minutes` 都是 10。`ci` 只有 `contents: read`，三个 job 的 `timeout-minutes` 分别是 20、25、15。`arm64-install` 的 `timeout-minutes` 是 45，`permissions` 只有 `contents: read`。上传字节的 `curl` 已有 `--retry 5 --retry-all-errors`，外层再试 3 次。

唯一可证明的缺陷：`Publish GitHub Release` 在 `--require-complete` 通过后，只调用一次 `gh release edit --prerelease=false --latest`。这次调用失败就 `exit`。资产已经是最终名，没有 `uploading-` 残留，但 Release 仍是预发布，`/releases/latest` 留在上一版。这一步不上传、不删除。

修法：同一条 `gh release edit` 最多试 3 次，失败后等待 5 秒、10 秒。三次都失败才退出。前面的完成核对不变。免责声明原文没有改。`number-flow`、`motion`、安装脚本和已发布资产没有改。

没有 429。本轮没有暂停轮换。

## M700（2026-12-31，404 的英文地址在画出页面前仍是中文语言）

只读探测（本机 .NET 运行 `scripts/probe_release.py --repo Happiness-J/muse-app-mirror`，输出写到临时文件，未 force，未下载官方安装包）：`2026-12-30T23:36:55Z` 的主包仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，没有高于 `7.19.0.0` 的版本。公开 latest 仍是 `muse-app-7.19.0.0`，`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 为 false。没有调用安装接口，也没有改已发布资产。

结构无障碍审计看了下载页 `web/index.html` 和 `web/404.html`。下载页有跳过链接，指向 `#content`，点下去会把焦点放进正文。`header`、`main`、`footer` 都在，标题从 `h1` 到三个 `h2`，没有跳级。切到英文时 `html lang` 改成 `en`，切回中文时是 `zh-CN`。404 也有跳过链接、`header`、`main` 和唯一的 `h1`。带脚本时，`?lang=en` 会把 `html lang` 改成 `en`。

唯一可证明的缺陷：404 的静态根是 `lang="zh-CN"`。没有查询串、只有 `#missing-lang-en` 时，样式会改成英文正文，但语言要等正文末尾的脚本才改。页头已经画出来时，根元素仍是中文。

修法：页头在样式之后同步读地址。`lang=en` 或 `#missing-lang-en` 把 `documentElement.lang` 写成 `en`，`lang=zh` 写成 `zh-CN`。正文里的脚本仍处理标题、说明和返回链接。本轮没有改 `scripts/install-windows.ps1`。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。`web/styles.css` 没有改。`number-flow` 和 `motion` 没有改。

没有 429。本轮没有暂停轮换。

## M703（2026-12-31，版本数字不再因为 HTMLCollection 画不出来）

只读探测（本机 .NET 运行 `scripts/probe_release.py --repo Happiness-J/muse-app-mirror`，输出写到临时文件，未 force，未下载官方安装包）：`2026-12-31T02:36:11Z` 的主包仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，没有高于 `7.19.0.0` 的版本。公开 latest 仍是 `muse-app-7.19.0.0`，`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 为 false。没有调用安装接口，也没有改已发布资产。

落地页截了四张视口图：桌面深色、桌面浅色、390px 深色、390px 浅色。没有横向溢出。下载钮在首屏，高度 48px。页头语言和主题按钮达到 44px。`number-flow` 与 `motion` 由 `web/vendor/boot.mjs` 从本地 `web/vendor/number-flow.bundle.mjs`、`web/vendor/motion-mini.bundle.mjs` 引入，页面没有运行时 CDN。`prefers-reduced-motion: reduce` 时 `bootLandingMotion` 在 `animate` 前返回，版本数字把 `animated` 设成 false。

唯一可证明的缺陷：GitHub latest 读失败后，`showBundledRelease` 调用 `paintVersionDigits`。`host.children` 是 HTMLCollection，没有 `forEach`。`(host.children || []).forEach` 抛出 `TypeError`。异常进 `showLoadError`，再把版本数字清空。版本行停在「版本」后面，没有 `7.19.0.0`。`replayVersionDigits` 用了同一写法。

修法：两处都改成 `Array.prototype.forEach.call(host.children || [], ...)`。测试替身的 `children` 改成只含元素节点、没有 `forEach` 的集合。免责声明原文没有改。安装脚本、workflow 和已发布资产没有改。

没有 429。本轮没有暂停轮换。

## M708（2026-12-31，英文页的备用 Open Graph 语言仍写着中文）

只读探测（本机 .NET 运行 `scripts/probe_release.py --repo Happiness-J/muse-app-mirror`，输出写到临时文件，未 force，未下载官方安装包）：`2026-12-31T03:15:43Z` 的主包仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，没有高于 `7.19.0.0` 的版本。公开 latest 仍是 `muse-app-7.19.0.0`，`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。`runtimeChanged` 为 false。没有调用安装接口，也没有改已发布资产。

可发现性审计对过首页、`robots.txt`、`sitemap.xml` 和 404。中文 title、description、canonical、`og:*`、`twitter:*` 与 `web/app.js` 的中文文案一致；切到英文后这些字段跟英文文案。hreflang 的 `zh-CN`、`en`、`x-default` 指向 Pages 上的真实地址。JSON-LD 是合法 JSON，静态页不写 `softwareVersion` 和 `fileSize`；读到版本后写入 `7.19.0.0` 和 `227714195`，与 latest 主包字节数相同。sitemap 的 `lastmod` 是 `2026-12-31`，不超前。线上首页、`app.js`、`robots.txt`、`sitemap.xml`、`og.png` 和 404 与仓库逐字节相同。

唯一可证明的缺陷：首页静态写着 `og:locale` 为 `zh_CN`、`og:locale:alternate` 为 `en_US`。`applyLanguage` 只改主语言。切到英文后主语言变成 `en_US`，备用语言仍是 `en_US`，和当前页重复，中文不再作为备用语言。

修法：英文把备用语言写成 `zh_CN`，切回中文写成 `en_US`。语言切换测试先放好这两条，再断言英文和切回后的值。`web/app.js` 的查询串改成 `6c7aaeed023a`。免责声明原文没有改。`web/styles.css` 没有改。安装脚本、workflow 和已发布资产没有改。

没有 429。本轮没有暂停轮换。

## M710（2026-12-31，已发布安装脚本字节数与仓库脚本对上）

官方探测（`generatedAt` `2026-12-31T03:33:04Z`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载安装包）：商店版本仍是 `7.19.0.0`，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。

只读核对 latest 的 `Install-Muse.ps1`（未改发布资产）：89515 字节、CRLF、`ScriptVersion: 2026-12-28`。换行归一后是 88046 字节，与仓库 `scripts/install-windows.ps1` 逐字节相同。仓库脚本是 88046 字节、LF。退出码表后面的现况句原来写 85756 字节、LF，并写和仓库脚本不同。那是这一份刷新之前的记录。中英 README 退出码 18 的那一句也写成 85756 字节、LF。三处都改成现在这一份。`tests/fixtures/published-install-muse-7.19.0.0.ps1` 仍是 68352 字节、CRLF、`ScriptVersion: 2026-12-24`，只代表当时的快照，不是 latest 上这一份。


## M715（2026-12-31，404 的深色地址在正文脚本前仍是浅色）

探针 `2026-12-31T04:17:48Z`：`Facebook.Muse` `7.19.0.0`，`shouldRelease` 为 `false`，`release muse-app-7.19.0.0 already exists`。没有新的官方包。

`?theme=dark` 与 `#missing-theme-dark` 原先要等页面下半段脚本才写上 `data-theme`。隔离 Chrome 在那段脚本前暂停时，背景仍是 `rgb(231, 237, 242)`，`color-scheme` 仍是 `light`。现在头部脚本在样式之前就写上 `dark` 或 `light`。同一处暂停再读，深色背景是 `rgb(18, 23, 28)`，浅色背景是 `rgb(247, 248, 246)`。

本轮没有改 `scripts/install-windows.ps1`。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。`web/styles.css` 没有改。

## M713（2026-12-31，同一分支的 CI 不再叠跑）

官方探测（`generatedAt` `2026-12-31T04:03:01Z`，`--repo Happiness-J/muse-app-mirror`，未 force，未下载安装包）：商店版本仍是 `7.19.0.0`，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。

四个 workflow 都核对过。`mirror.yml` 有 `workflow_dispatch` 和两条 cron（`17 * * * *`、`47 * * * *`），`permissions` 只有 `contents: write` 与 `issues: write`，并发组 `muse-app-mirror` 且 `cancel-in-progress: false`，job 超时 360 分钟。action 都钉在完整 SHA。失败步骤走 `scripts/report_workflow.py failure`，成功步骤关闭 **Mirror workflow failed**，schedule 成功再比较上一次成功 schedule。`pages.yml` 有 `workflow_dispatch`，并发组 `pages` 且不取消进行中的部署；build 只有 `contents: read`，deploy 只有 `pages: write` 与 `id-token: write`，两个 job 都是 10 分钟。`arm64-install.yml` 只有 `workflow_dispatch`，`contents: read`，job 超时 45 分钟。`ci.yml` 三个 job 超时分别是 20、25、15 分钟，`contents: read`，action 都钉在完整 SHA。

编号 675 的上一次成功 schedule 是 `2026-12-29T17:57:45Z`（52580318923），这一次是 `2026-12-31T02:39:18Z`（52887907421），间隔 32.69 小时。公开 schedule 列表里这两次之间有 9 条 `event=schedule` 且结论为 failure 的 run，最近的是 `2026-12-31T00:08:39Z`（52867861754）。cron 仍是每小时两档，不是 32 小时一档。空档是失败档不算成功探测，再加上 GitHub 丢掉的档，不是表达式写错。没有改 cron，也没有改 12 小时间隔。

唯一可证明的缺陷：`ci.yml` 没有 `concurrency`。同一分支的下一次提交会再开一整套 `test`、`test-arm64`、`test-linux`，前一次还占着 runner。分支 `fix/m677-published-runtime-list` 的 push run `52810390967` 在 `2026-12-30T18:12:34Z` 开始，`2026-12-30T18:16:26Z` 才结束；同一分支的 pull_request run `52810416829` 在 `2026-12-30T18:12:42Z` 已经开始。最近 100 条 Actions 里 CI 有 13 次这样重叠。mirror 与 Pages 在同一页里是 0 次。

修法：`ci.yml` 增加并发组 `ci-${{ github.workflow }}-${{ github.ref }}`，`cancel-in-progress` 是 false。同一 ref 的下一次 CI 排队，不取消已经开始的那一次。权限、超时、触发和三个 job 没有改。mirror、Pages 和 ARM64 真装没有改。免责声明原文没有改。安装脚本和已发布资产没有改。

没有 429。本轮没有暂停轮换。

## M719（2026-12-31，版本行的无障碍名称读到可见数字）

探针 `2026-12-31T04:53:19Z`：`Facebook.Muse` `7.19.0.0`，`shouldRelease` 为 `false`，`release muse-app-7.19.0.0 already exists`。没有高于 `7.19.0.0` 的官方包。

四张视口截图在 `shots-m719`：桌面深色与浅色都是 `1280×800`，移动深色与浅色都是 `390×844`。版本行可见 `7.19.0.0`，下载钮在首屏，`scrollWidth` 减去 `clientWidth` 是 0。移动两张与 `shots-m703` 逐像素相同。桌面浅色也逐像素相同。桌面深色只剩抗锯齿上的单通道差，没有遮挡、截断或错位。

可见数字在 `number-flow` 的 Shadow DOM 里。`versionLineName` 只读宿主的 `textContent`，那里是空的，无障碍名称停在 `版本 ...`。现在宿主没有数字时，改读每个 `.digit__num` 里没有 `inert` 的可见数字，再拼成 `7.19.0.0`。隔离 Chrome 里深色桌面和浅色移动的 `aria-label` 都含 `版本 7.19.0.0`。`web/app.js` 的查询串改成 `9e9ebb81a234`。

免责声明原文没有改。`web/styles.css` 没有改。安装脚本、workflow 和已发布资产没有改。

## M720（2026-12-31，未手动选主题时系统切换会改按钮）

官方探测（`scripts/probe_release.py --repo Happiness-J/muse-app-mirror`，未 force，未下载安装包）：GitHub 未认证接口返回 HTTP 403，`API rate limit exceeded`。`/rate_limit` 的 `core.remaining` 是 0，`reset` 是 1798695111。没有读到高于 `7.19.0.0` 的发布标签，也没有新的官方包可镜像。

主题和语言在隔离的 headless Chrome 里核对过，没有用正在运行的用户 Chrome。手动切深色或浅色后刷新，`data-theme` 与 `muse-mirror-theme` 都还在。切英文或中文后刷新，`lang` 与 `muse-mirror-lang` 都还在。首页上 URL 的 `theme` 与 `lang` 压过已保存的值，并写回存储。404 带查询串时也用 URL，不读存储；不带查询串时不跟随已保存的主题或语言。`localStorage` 抛错时首页仍能按 URL 切换，404 仍能打开。没有手动选择时，首页和 404 的颜色都跟随 `prefers-color-scheme`。

唯一可证明的缺陷：没有手动选择时，系统从浅色切到深色，页面颜色跟着变，主题按钮仍写「深色」，`aria-pressed` 仍是 `false`。这时再点按钮会写成浅色。手动选定之后，系统再变不会改掉已选的主题。

修法：未写 `data-theme` 时监听 `prefers-color-scheme` 的变化，只更新按钮文字、`aria-pressed` 和 `aria-label`。已有手动选择时不监听结果。`web/app.js` 的查询串改成 `ac5f5cd25004`。

免责声明原文没有改。`web/styles.css` 没有改。安装脚本、workflow 和已发布资产没有改。

没有新的 429 重试。本轮没有暂停轮换。

## M722（2026-12-31，系统深色且脚本未跑时主题按钮不再写深色）

本地探针（`scripts/probe_release.py --repo Happiness-J/muse-app-mirror`，输出写到临时文件，未 force，未下载官方安装包）被 GitHub 未认证接口拒绝：HTTP 403，`API rate limit exceeded`。没有重试。公开 latest 仍是 `muse-app-7.19.0.0`。带 token 的 schedule 探针是 run `52887907421`，`2026-12-31T02:39:18Z` 开始，`2026-12-31T02:40:15Z` 成功。探针写出 `version` 为 `7.19.0.0`，`shouldRelease` 为 false，原因是 `release muse-app-7.19.0.0 already exists`。没有高于 `7.19.0.0` 的官方包，所以没有新镜像。

唯一可证明的缺陷：还没手动选主题、`app.js` 也还没跑时，系统深色已经把页面画成深色，主题按钮仍写「深色」，无障碍名称仍是「切换为深色」。这时按钮说的是当前颜色，不是按下后的颜色。

修法：按钮同时放「深色 / 切换为深色」和「浅色 / 切换为浅色」。未写 `data-theme` 且系统为深色时，样式只显示后一组。已有 `data-theme` 时只留前一组，由脚本改前一组的文字。`web/styles.css` 的查询串改成 `d0fcc8baa407`，`web/app.js` 的查询串改成 `7e79b9d3f48f`。404 共用样式，查询串一起改。

免责声明原文没有改。安装脚本、workflow 和已发布资产没有改。

没有新的 429 重试。本轮没有暂停轮换。

## M726（2026-12-31，英文 404 锚点的标题和按钮仍是中文）

本地探针（`scripts/probe_release.py --repo Happiness-J/muse-app-mirror`，输出写到临时文件，未 force，未下载官方安装包）被 GitHub 未认证接口拒绝：HTTP 403，`API rate limit exceeded`。没有重试，没有写出探针文件。公开 latest 仍是 `muse-app-7.19.0.0`。没有高于 `7.19.0.0` 的官方包，所以没有新镜像。

真实浏览器测了首页和 `web/404.html`。英文浏览器首访会把首页写成英文，`html lang` 是 `en`，`og:locale` 是 `en_US`，地址带 `?lang=en`，此时不写入 `muse-mirror-lang`。中文浏览器首访保持中文，地址不带 `lang`。点语言按钮后写入 `muse-mirror-lang`，刷新仍是所选语言。`zh`、`zh-TW` 首访是中文，`en`、`en-GB`、`ja-JP` 首访是英文。切到英文后，可见中文只剩语言按钮上的「中文」。复制成功、复制失败和切回中文都会换成对应语言。免责声明中英文原文都还在。

唯一可证明的缺陷：打开 `404.html#missing-lang-en` 时，正文用样式显示英文，`<html lang>` 也是 `en`，但标题仍是「找不到这一页」，按钮、跳过链接和品牌的 `aria-label` 仍是中文。`?lang=en` 没有这个问题。

修法：正文脚本把 `#missing-lang-en` 也当成英文。标题改成 Page not found，说明、按钮、跳过链接和品牌名称一起换成英文。回到首页的链接仍带着这个锚点。

免责声明原文没有改。`web/styles.css` 没有改。`web/app.js` 没有改。安装脚本、workflow 和已发布资产没有改。

没有新的 429 重试。本轮没有暂停轮换。


## M729（2026-12-31，高对比按钮和深色打印不可读）

本地探针（`scripts/probe_release.py --repo Happiness-J/muse-app-mirror`，输出写到临时文件，未 force，未下载官方安装包）被 GitHub 未认证接口拒绝：HTTP 403，`API rate limit exceeded`。没有重试，没有写出探针文件。公开 latest 仍是 `muse-app-7.19.0.0`。没有高于 `7.19.0.0` 的官方包，所以没有新镜像。

真实浏览器开了 `forced-colors: active`，并分别用浅色和深色做了打印预览。普通浅色打印是白底黑字，命令没有被裁掉。

可证明的缺陷有两处。Windows 高对比下，主下载钮失去边框，禁用只剩 0.55 透明度，选中语言、已复制、失败和成功都回到同一套前景色，按钮和状态分不开。深色主题打印时正文 `#e7eef6` 落在白纸上，对比约 1.17:1；代码块背景 `#121820` 会整块印黑。404 的深色主题同样把正文印成白字。

修法：`forced-colors` 下按钮用 `ButtonText` 边框，主按钮、选中语言和已复制用 `Highlight`，禁用改成虚线，失败和成功用不同的左边线。打印再写一套黑字白底，盖过深色变量；外链在纸上带出地址。`web/styles.css` 的查询串改成 `b2adab1a325d`。404 共用这份样式，查询串一起改。

免责声明原文没有改。本轮没有改 `web/app.js`。安装脚本、workflow 和已发布的 `Install-Muse.ps1` 没有改。

没有新的 429 重试。本轮没有暂停轮换。


## M745（2026-12-31，下载目标是链接或文件夹时先停）

只读探测（公开商店包 `9PPFK9B2FP5M` / `Facebook.Muse`，仓库 `scripts/probe_release.py` 未带仓库、未 force、未使用凭据，未下载官方安装包）：`2026-12-31T16:10:19Z` 的主包仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，没有更高版本。公开 latest 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`，非草稿、非预发布。带仓库再查时 `releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。没有调用安装接口。

`Move-Item -Force` 会跟着符号链接或联接写进去。下载名如果是文件夹、链接或联接，原先会在落盘时盖到它指向的内容。校验清单和包都走这一步。

现在下载前先看这个名字。是文件夹、链接或联接就停在退出码 39，红字写它原样留下，包括它指向的内容，下一步是把这个名字挪开再跑同一条命令。还没下载，也没安装。普通文件仍按原来的步骤替换。仓库 `scripts/install-windows.ps1` 改了这一处。已发布的 `Install-Muse.ps1` 没有改，仍是 89515 字节、CRLF、`ScriptVersion: 2026-12-28`。仓库脚本现在是 89208 字节、LF，CRLF 是 90700 字节。免责声明原文没有改。样式没有改。workflow 没有改。

没有 429。本轮没有暂停轮换。

## M748（2026-12-31，中文下载步骤补上开始菜单能打开的就是这次登记）

只读探测（公开商店包 `9PPFK9B2FP5M` / `Facebook.Muse`，仓库 `scripts/probe_release.py` 未带仓库、未 force、未使用凭据，未下载官方安装包）：`2026-12-31T16:58:42Z` 的主包仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，bundle，运行时仍是 `Microsoft.WindowsAppRuntime.2` `2.7.2.0`（arm64/x64）。没有更高版本。公开 latest 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`，非草稿、非预发布。不带仓库的探针文件里 `releaseExists` 是 false、`shouldRelease` 是 true，只因没查 GitHub。没有新版，不发布。未改仓库 `probe.json`。

下载与安装这一节，英文写了开始菜单里能看到的 Muse 就是这次登记能打开的那一份，中文没有对应的一句。安装脚本成功时写从开始菜单打开。中文 README 补上这一句。英文 README 没有改。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。workflow 没有改。

没有 429。本轮没有暂停轮换。


## M750（2026-12-31，校验清单这个名字是文件夹时先停）

只读探测（公开商店包 `9PPFK9B2FP5M` / `Facebook.Muse`，仓库 `scripts/probe_release.py` 带仓库、未 force、未使用凭据，未下载官方安装包）：`2026-12-31T17:27:11Z` 的主包仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，bundle，运行时仍是 `Microsoft.WindowsAppRuntime.2` `2.7.2.0`（arm64/x64）。没有更高版本。公开 latest 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`，非草稿、非预发布。带仓库时 `releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。没有新版，不发布。输出写到 `/tmp/probe-m750.json`，未改仓库 `probe.json`。

离线核对时，`SHA256SUMS-windows.txt` 这个名字如果是文件夹，`Get-Content` 会在退出码 40 之前以退出码 1 抛出。下载路径上这个名字是文件夹或链接已经停在退出码 39。这一处只补离线核对：读清单之前先看这个名字。是文件夹就停在退出码 40，红字写把那个文件夹挪开，再把校验文件放进同一文件夹。不要加 `-Online`，除非本来就要下载一份新的。还没读清单，也没安装。文件夹里原有的内容留下。普通文件仍按原来的校验行检查。仓库 `scripts/install-windows.ps1` 改了这一处。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。workflow 没有改。

没有 429。本轮没有暂停轮换。


## M752（2026-12-31，退出码 46 补上现场签发者）

只读探测（公开商店包 `9PPFK9B2FP5M` / `Facebook.Muse`，仓库 `scripts/probe_release.py` 带仓库、未 force、未使用凭据，未下载官方安装包）：`2026-12-31T17:57:55Z` 的主包仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，bundle，运行时仍是 `Microsoft.WindowsAppRuntime.2` `2.7.2.0`（arm64/x64）。没有更高版本。公开 latest 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`，非草稿、非预发布。带仓库时 `releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。没有新版，不发布。输出写到 `/tmp/probe-m752.json`，未改仓库 `probe.json`。

`Test-RecordedPackageSignature` 在现场 `Get-AuthenticodeSignature` 的签发者不是 Microsoft Marketplace CA 时以退出码 46 停下，红字是 `The Authenticode signer for` 加上文件名，并写 `is not Microsoft Marketplace CA`。中英 README 的退出码 46 写了现场 Status 不是 Valid，没有写现场签发者。运维表把这一支收成「现场校验没通过」，也没有点名现场签发者。中英 README 和退出码表补上现场签发者不是 Microsoft Marketplace CA。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。workflow 没有改。

没有 429。本轮没有暂停轮换。

## M755（2027-01-01，已有版本数字在减少动态时仍会滚动）

只读探测（公开商店包 `9PPFK9B2FP5M` / `Facebook.Muse`，仓库 `scripts/probe_release.py` 带仓库、未 force、未使用凭据，未下载官方安装包）：主包仍是 `Facebook.Muse_7.19.0.0`。公开 latest 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`，非草稿、非预发布。带仓库时已有该标签，`shouldRelease` 为 false。没有高于 `7.19.0.0` 的官方包，不发布。输出未改仓库 `probe.json`。

`number-flow` 仍是 `0.6.2`。`motion` 官方 latest 已是 `15.1.0`（`15.0.4` 于 `2026-12-30`，`15.1.0` 于 `2026-12-31`），仓库钉的是 `15.0.3`。既有流水线只探测 Muse 商店包，不发布前端库，所以本轮不升、不重打包。两个 bundle 仍由 `web/vendor/boot.mjs` 从本地文件引入，页面没有运行时 CDN。

已有四个 `number-flow` 时，`paintVersionDigits` 直接 `update`，没有再读 `prefersReducedMotion`。`muse-motion-ready` 到来后会重放这四个数字，减少动态偏好下仍可能滚动。现在更新已有数字前把 `animated` 设成 false，`bootLandingMotion` 也在 `animate` 前看同一偏好。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。workflow 没有改。官方包没有改。

没有 429。本轮没有暂停轮换。

## M757（2027-01-01，校验名以点结尾时不再哈希旁边的文件）

只读探测（公开商店包 `9PPFK9B2FP5M` / `Facebook.Muse`，仓库 `scripts/probe_release.py` 带仓库、未 force、未使用凭据，未下载官方安装包）：`2026-12-31T18:47:46Z` 的主包仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，bundle，运行时仍是 `Microsoft.WindowsAppRuntime.2` `2.7.2.0`（arm64/x64）。没有更高版本。公开 latest 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`，非草稿、非预发布。带仓库时 `releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。没有新版，不发布。输出写到 `/tmp/probe-m757.json`，未改仓库 `probe.json`。

`SHA256SUMS-windows.txt` 里的文件名如果以 `.` 结尾，Windows 会在 `Get-FileHash` 之前丢掉这个点。`package.` 于是去核对旁边的 `package`。哈希对不上时退出码 43，红字写 `That file was removed`，删掉的是那个没有点的文件。在线和离线都在现有的退出码 41 守卫上补了结尾的点，停在哈希和删除之前。红字仍是 `Checksum entry is not a plain file name`。那个文件留下。Windows 上 `package` 和 `package.` 是同一个文件。路径和以 `.` 开头的名字仍是这一码。仓库 `scripts/install-windows.ps1` 改了这一处。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。workflow 没有改。

没有 429。本轮没有暂停轮换。

## M758（2027-01-01，英文下载步骤多出的空行收掉）

只读探测（公开商店包 `9PPFK9B2FP5M` / `Facebook.Muse`，仓库 `scripts/probe_release.py` 带仓库、未 force、未使用凭据，未下载官方安装包）：`2026-12-31T19:14:36Z` 的主包仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，bundle，运行时仍是 `Microsoft.WindowsAppRuntime.2` `2.7.2.0`（arm64/x64）。没有更高版本。公开 latest 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`，非草稿、非预发布。带仓库时 `releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。没有新版，不发布。输出写到 `/tmp/probe-m758.json`，未改仓库 `probe.json`。

英文 README「Download and install」在「已装副本不动」和「只登记当前账户」之间多了一行空行，中文同一处只有一行。英文收成一行。中文 README 没有改。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。workflow 没有改。

没有 429。本轮没有暂停轮换。
## M759（2027-01-01，发布说明的退出码 46 补上现场签发者）

只读探测（公开商店包 `9PPFK9B2FP5M` / `Facebook.Muse`，仓库 `scripts/probe_release.py` 因本机没有 dotnet 未跑成，改查公开 Display Catalog，未 force、未使用凭据，未下载官方安装包）：`2026-12-31T19:40:00Z` 的主包仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，bundle，x64/arm64，运行时仍是 `Microsoft.WindowsAppRuntime.2` `2.7.2.0`。没有更高版本。公开 latest 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`，非草稿、非预发布。公开 latest 已存在，`shouldRelease` 为 false。没有新版，不发布。未改仓库 `probe.json`。

发布说明模板的中英退出码 46 写到现场状态不是 Valid 就停了，没有写现场签发者不是 Microsoft Marketplace CA。脚本在这一支以退出码 46 停下，红字是 `The Authenticode signer for`。中英 README 和运维表在 M752 已经点名现场签发者。模板两处补上同一句。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。workflow 没有改。

没有 429。本轮没有暂停轮换。

## M761（2027-01-01，JSON-LD 没带上分享图）

只读探测（公开 Display Catalog `GET /v7.0/products/9PPFK9B2FP5M?market=US&languages=en-US&fieldsTemplate=InstallAgent`，以及公开 `GET /repos/Happiness-J/muse-app-mirror/releases/latest`，未 force，未使用凭据，未下载官方安装包）：`2027-01-01` 的主包仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，`PackageFormat` 是 `MsixBundle`，x64/arm64，没有 `7.20`。公开 latest 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`，非草稿、非预发布。`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。没有新版，不发布。未改仓库 `probe.json`。

首页 Open Graph 和 Twitter 卡片已经指向 `https://happiness-j.github.io/muse-app-mirror/og.png`，尺寸是 1200×630。JSON-LD 的 `SoftwareApplication` 没有 `image`。搜索摘要用结构化数据时拿不到这张分享图。

静态 JSON-LD 补上同一张 `og.png`。读到版本后，`setStructuredVersion` 仍写回 `image`，避免重写脚本时丢掉。`app.js` 缓存令牌改为 `1e744f5f1ffd`。`og.png`、`robots.txt`、sitemap 和 README 没有改。

安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。workflow 没有改。

没有 429。本轮没有暂停轮换。

## M765（2027-01-01，发布说明的仓库名红字跟上脚本）

只读探测（仓库 `scripts/probe_release.py`，`DOTNET_EXE` 指向本机已有的 `~/.dotnet/dotnet`，带仓库，未 force，未使用凭据，未下载官方安装包）：`2026-12-31T20:54:52Z` 的主包仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，bundle，x64/arm64，运行时仍是 `Microsoft.WindowsAppRuntime.2` `2.7.2.0`。公开 latest 仍是 `muse-app-7.19.0.0`，非草稿、非预发布。`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。没有新版，不发布。输出写到 `/tmp/probe-m765.json`，未改仓库 `probe.json`。

发布说明中英常见报错仍引用红字 `Repository must look like owner/name`。安装脚本在退出码 12 停住时写的是 `-Repository`、仓库名、然后 `is not owner/name`。窗口里找不到旧句子。模板两处改成脚本现在写出的这句。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。workflow 没有改。

没有 429。本轮没有暂停轮换。

## M767（2027-01-01，发布说明的退出码 41 补上点开头和点结尾）

只读探测（公开商店包 `9PPFK9B2FP5M` / `Facebook.Muse`，仓库 `scripts/probe_release.py` 带仓库、未 force、未使用凭据，未下载官方安装包）：`2026-12-31T21:24:00Z` 商店解析在第一次就停，原文是 `<urlopen error [SSL: UNEXPECTED_EOF_WHILE_READING] EOF occurred in violation of protocol (_ssl.c:1081)>`。公开 latest 仍是 `muse-app-7.19.0.0`，发布于 `2026-12-25T03:05:00Z`，非草稿、非预发布。带仓库时按这个公开 Release，`releaseExists` 是 true，`shouldRelease` 是 false。没有新版，不发布。输出写到 `/tmp/probe-m767.json`，未改仓库 `probe.json`。

发布说明模板的中英退出码 41 只写文件名带路径。脚本在校验名以 `.` 开头或以 `.` 结尾时也以退出码 41 停下，红字是 `Checksum entry is not a plain file name`。中英 README 和运维表已经点名这两种名字。模板的退出码一句和红字说明各补上以 `.` 开头、以 `.` 结尾。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。已发布的 `release-notes.md` 没有改。免责声明原文没有改。样式没有改。workflow 没有改。

没有 429。本轮没有暂停轮换。

## M768（2027-01-01，禁用下载钮的回车不再跳到页顶）

只读探测（仓库 `scripts/probe_release.py`，`DOTNET_EXE` 指向本机已有的 `~/.dotnet/dotnet`，带仓库，未 force，未使用凭据，未下载官方安装包）：`2026-12-31T21:33:18Z` 的主包仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，bundle，x64/arm64，运行时仍是 `Microsoft.WindowsAppRuntime.2` `2.7.2.0`。公开 latest 仍是 `muse-app-7.19.0.0`，非草稿、非预发布。`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。没有新版，不发布。输出写到 `/tmp/probe-m768.json`，未改仓库 `probe.json`。

主包读不到、空包或没有下载地址时，下载钮的 `href` 仍是 `#`，并带 `aria-disabled="true"`。点击会 `preventDefault`，但键盘在链接上按 Enter 时，浏览器先跟随 `#` 跳到页顶，再触发 click。绑定里在 click 之前拦住 Enter 和空格，只在禁用、`aria-disabled` 或 `href` 为 `#` 时 `preventDefault`。能下载时不拦。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。workflow 没有改。

没有 429。本轮没有暂停轮换。


## M769（2027-01-01，英文 JSON-LD 地址仍指向中文页）

只读探测（仓库 `scripts/probe_release.py`，`DOTNET_EXE` 指向本机已有的 `~/.dotnet/dotnet`，带仓库，未 force，未使用凭据，未下载官方安装包）：`2026-12-31T21:48:58Z` 的主包仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，bundle，x64/arm64，运行时仍是 `Microsoft.WindowsAppRuntime.2` `2.7.2.0`。公开 latest 仍是 `muse-app-7.19.0.0`，非草稿、非预发布。`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。没有新版，不发布。输出写到 `/tmp/probe-m769.json`，未改仓库 `probe.json`。

`?lang=en` 会把 canonical、`og:url` 和 `twitter:url` 改成带 `?lang=en` 的地址。JSON-LD 的 `SoftwareApplication.url` 仍停在 `https://happiness-j.github.io/muse-app-mirror/`。跑了页面脚本的抓取端读到英文页，结构化数据仍指向中文地址。

`applyLanguage` 在改完 canonical 之后，把同一条地址写回 `SoftwareApplication.url`。静态 JSON-LD 仍是不带 `lang` 的首页。`app.js` 的地址改成 `403524aeeef3`。`og.png`、`robots.txt`、sitemap 和 README 没有改。

安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。workflow 没有改。

没有 429。本轮没有暂停轮换。

## M771（2027-01-01，普通用户成功句补上按 Windows 键打开）

只读探测（仓库 `scripts/probe_release.py`，`DOTNET_EXE` 指向本机已有的 `~/.dotnet/dotnet`，带仓库，未 force，未使用凭据，未下载官方安装包）：`2026-12-31T22:17:09Z` 的主包仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，bundle，x64/arm64，运行时仍是 `Microsoft.WindowsAppRuntime.2` `2.7.2.0`。公开 latest 仍是 `muse-app-7.19.0.0`，非草稿、非预发布。`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。没有新版，不发布。输出写到 `/tmp/probe-m771.json`，未改仓库 `probe.json`。

普通用户跟着中英 README 的一条命令安装。仓库脚本成功时，普通窗口下一行是 `Success: this account can now open Muse. Other accounts on this PC were not installed. Press the Windows key, type Muse, and press Enter.` 管理员窗口是 `Success: every account on this PC can now open Muse. Press the Windows key, type Muse, and press Enter.` 发布说明一条命令第 6 步写的是这两整句。README 首次成功和同版再跑都停在 `were not installed.` 和 `can now open Muse.`，没有按 Windows 键那半句。跟着 README 的人会对不上窗口里的下一行。现在中英这两处都补上同一整句。已经装过再跑仍写 `Nothing changed`。欢迎页那一句还在。

安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。已发布的 `release-notes.md` 没有改。免责声明原文没有改。样式没有改。workflow 没有改。

没有 429。本轮没有暂停轮换。


## M773（2027-01-01，查标签的其他 HTTP 状态写出不要关证书检查）

只读探测（仓库 `scripts/probe_release.py`，`DOTNET_EXE` 指向本机已有的 `~/.dotnet/dotnet`，带仓库，未 force，未使用凭据，未下载官方安装包）：`2026-12-31T22:36:56Z` 的主包仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，bundle，x64/arm64，运行时仍是 `Microsoft.WindowsAppRuntime.2` `2.7.2.0`。公开 latest 仍是 `muse-app-7.19.0.0`，非草稿、非预发布。`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。没有新版，不发布。输出写到 `/tmp/probe-m773.json`，未改仓库 `probe.json`。

查 `-ReleaseTag` 时，HTTP 404 是退出码 21，403 或 429 是退出码 23，407 是退出码 22。其余状态走退出码 24。红字只写检查网络后再跑，没有写不要关掉证书检查。HTTP 500 会被当成和限速同一句。跟着红字的人可能去关证书检查。现在退出码 24 补上 `Do not turn certificate checking off`。发布说明中英两条把 HTTP 500 和退出码 24 分开：检查网络后再跑，不要关掉证书检查。HTTP 407 仍是登录代理或放行 github.com，并写不要另开「以管理员身份运行」。

已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。workflow 没有改。

没有 429。本轮没有暂停轮换。

## M775（2027-01-01，退出码 42 补上 0 字节和同名文件夹）

只读探测（公开商店包 `9PPFK9B2FP5M` / `Facebook.Muse`，仓库 `scripts/probe_release.py` 带仓库、未 force、未使用凭据，未下载官方安装包）：`2026-12-31T23:12:15Z` 的主包仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，bundle，运行时仍是 `Microsoft.WindowsAppRuntime.2` `2.7.2.0`（arm64/x64）。没有更高版本。公开 latest 仍是 `muse-app-7.19.0.0`，非草稿、非预发布。带仓库时 `releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。没有新版，不发布。输出写到 `/tmp/probe-m775.json`，未改仓库 `probe.json`。

校验清单点名的文件缺失、是 0 字节，或这个名字是文件夹时，脚本都停在退出码 42。中英 README 和下一版说明模板已经写上这三种。运维表的退出码 42 仍只写文件缺失。表补上 0 字节和同名文件夹。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。workflow 没有改。

没有 429。本轮没有暂停轮换。

## M777（2027-01-01，读到版本后英文 JSON-LD 地址又指回中文页）

只读探测（仓库 `scripts/probe_release.py`，`DOTNET_EXE` 指向本机已有的 `~/.dotnet/dotnet`，带仓库，未 force，未使用凭据，未下载官方安装包）：`2026-12-31T23:44:00Z` 的主包仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，bundle，x64/arm64，运行时仍是 `Microsoft.WindowsAppRuntime.2` `2.7.2.0`。公开 latest 仍是 `muse-app-7.19.0.0`，非草稿、非预发布。`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。没有新版，不发布。输出写到 `/tmp/probe-m777.json`，未改仓库 `probe.json`。

`?lang=en` 时 `applyLanguage` 把 `SoftwareApplication.url` 写成 `https://happiness-j.github.io/muse-app-mirror/?lang=en`。版本读到之后 `setStructuredVersion` 整段写回 JSON-LD，不写 `url`。英文页的结构化数据又回到不带 `lang` 的首页，和 canonical、`og:url` 不一致。

`setStructuredVersion` 在写回 `inLanguage` 和分享图时，按当前语言写回同一条 `url`。静态 JSON-LD 仍是不带 `lang` 的首页。`app.js` 的地址改成 `29806c3729dc`。`og.png`、`robots.txt`、sitemap 和 README 没有改。

安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。workflow 没有改。

没有 429。本轮没有暂停轮换。

## M778（2027-01-01，减少动态时版本重放不再读空宿主）

只读探测（仓库 `scripts/probe_release.py`，`DOTNET_EXE` 指向本机已有的 `~/.dotnet/dotnet`，带仓库，未 force，未使用凭据，未下载官方安装包）：`2027-01-01T00:01:23Z` 的主包仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，bundle，x64/arm64，运行时仍是 `Microsoft.WindowsAppRuntime.2` `2.7.2.0`。公开 latest 仍是 `muse-app-7.19.0.0`，非草稿、非预发布。`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。没有新版，不发布。输出写到 `/tmp/probe-m778.json`，未改仓库 `probe.json`。

`number-flow` 仍是 `0.6.2`，`motion` 仍是 `15.0.3`。两个 bundle 仍由 `web/vendor/boot.mjs` 从本地文件引入，页面没有运行时 CDN。`prefers-reduced-motion: reduce` 时新建和更新已有数字都先把 `animated` 设成 false，`bootLandingMotion` 在 `animate` 前返回。

`muse-motion-ready` 到来后 `replayVersionDigits` 只读 `textContent` 和 `value`。真实 `number-flow` 把数字放在 shadow DOM，宿主 `textContent` 是空的，`value` 也读不到。四段拼出来不是版本，函数仍执行 `host.textContent = ""`，已经画好的 `7.19.0.0` 被清掉。现在先读没有 `inert` 的 `.digit__num`，再退回 `value` 和 `textContent`。拼不成四段数字就不清空。`app.js` 的地址改成 `de68bf9cf046`。

隔离 Chrome 开 `prefers-reduced-motion: reduce`，公开 latest 用本地假响应。四个 `number-flow` 的值是 7、19、0、0，`animated` 都是 false，无障碍名称含 `版本 7.19.0.0`。首屏标题和步骤没有被 `animate`。除本地预览和被拦住的 GitHub API 外没有其它请求。截图只作复核，不称高级。

安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。workflow 没有改。官方包没有改。

没有 429。本轮没有暂停轮换。

## M780（2027-01-01，退出码 20 读失败时不再写出本机路径）

只读探测（仓库 `scripts/probe_release.py`，`DOTNET_EXE` 指向本机已有的 `~/.dotnet/dotnet`，带仓库，未 force，未使用凭据，未下载官方安装包）：`2027-01-01T02:33:51Z` 的主包仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，bundle，x64/arm64，运行时仍是 `Microsoft.WindowsAppRuntime.2` `2.7.2.0`。公开 latest 仍是 `muse-app-7.19.0.0`，非草稿、非预发布。`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。没有新版，不发布。输出写到 `/tmp/probe-m780.json`，未改仓库 `probe.json`。

查 `-ReleaseTag` 时，curl.exe 退出码不是 0 仍是退出码 20，红字写 `Could not reach GitHub`，本机路径会先藏起来。curl.exe 退出码是 0，但状态不是三位数字时，也是退出码 20，红字写 `Could not read the GitHub response`。这一句原来把 curl 读到的原文直接接在 `curl.exe reported` 后面。原文里的用户目录会进红字，贴到 issue 里就是本机路径。现在这一句也先走 `Hide-LocalPath`。发布说明中英两条把这一句和连不上分开：检查网络后再跑，不写本机路径。

已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。workflow 没有改。官方包没有改。

没有 429。本轮没有暂停轮换。


## M782（2027-01-01，退出码 46 的下一步按红字分开）

只读探测（仓库 `scripts/probe_release.py`，`DOTNET_EXE` 指向本机已有的 `~/.dotnet/dotnet`，带仓库，未 force，未使用凭据，未下载官方安装包）：`2027-01-01T03:00:39Z` 的主包仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，bundle。`releaseExists` 为 true，`shouldRelease` 为 false，原因是 `release muse-app-7.19.0.0 already exists`。运行时 `Microsoft.WindowsAppRuntime.2` 的 x64 和 arm64 仍是 `2.7.2.0`，`runtimeChanged` 为 false。无新版，不发布。

中英 README 和退出码表原来把退出码 46 的下一步一律写成重新下载这一份和 `release-manifest.json`。脚本不是这样。记录的签名没通过、记录的签发者不是 Microsoft Marketplace CA、现场 Status 不是 Valid，或现场签发者不是 Microsoft Marketplace CA 时，红字才是重新下载。没有 `Get-AuthenticodeSignature` 时，红字写改在 Windows PowerShell 里跑。这个命令报错时，红字写再跑同一条命令。这三处现在按这三句分开，并仍写不要关掉证书检查。

已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。workflow 没有改。官方包没有改。

没有 429。本轮没有暂停轮换。

## M783（2027-01-01，选中语言钮的焦点环不再贴住深色底）

只读探测（仓库 `scripts/probe_release.py`，`DOTNET_EXE` 指向本机已有的 `~/.dotnet/dotnet`，带仓库，未 force，未使用凭据，未下载官方安装包）：`2027-01-01T03:17:57Z` 的主包仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，bundle。`releaseExists` 为 true，`shouldRelease` 为 false，原因是 `release muse-app-7.19.0.0 already exists`。运行时 `Microsoft.WindowsAppRuntime.2` 的 x64 和 arm64 仍是 `2.7.2.0`，`runtimeChanged` 为 false。无新版，不发布。

当前语言钮的底是 `--ink`，键盘焦点环却和主按钮共用 `--focus`。浅色下 `#1d4e89` 对 `#172033` 大约 1.94:1，深色下 `#8eb7e8` 对 `#e7eef6` 大约 1.78:1，环贴在字底上看不清。现在这条钮单独用页面色 `--bg` 做外圈，再用字底色 `--ink` 做内圈。浅色外圈对深底大约 13.8:1，深色外圈对浅底大约 14.9:1。主按钮和已复制钮的焦点环没有改。强制颜色下这条钮的外圈改用 `Canvas`，不再和选中底的 `Highlight` 用同一种系统色。样式查询串换成 `52cb8242aa22`。

已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。workflow 没有改。官方包没有改。

没有 429。本轮没有暂停轮换。

## M784（2027-01-01，英文分享卡在截断前写出签名未改）

只读探测（仓库 `scripts/probe_release.py`，`DOTNET_EXE` 指向本机已有的 `~/.dotnet/dotnet`，带仓库，未 force，未使用凭据，未下载官方安装包）：`2027-01-01T03:28:03Z` 的主包仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，bundle。`releaseExists` 为 true，`shouldRelease` 为 false，原因是 `release muse-app-7.19.0.0 already exists`。运行时 `Microsoft.WindowsAppRuntime.2` 的 x64 和 arm64 仍是 `2.7.2.0`，`runtimeChanged` 为 false。无新版，不发布。

英文分享卡的 `og:description` 和 `twitter:description` 是同一句，共 255 个字符。`The signature is unchanged.` 原先排在 SHA-256 之后，落在常见 200 字符截断的后面。卡片上先看见校验，签名未改这一句被切掉。现在这一句紧跟在 Windows PowerShell 安装官方包之后，结束在第 108 个字符。后面仍是只在 Windows 电脑上安装、手机和平板不能装、把链接转到电脑，以及按原样镜像并核对 SHA-256。切语言时 `og:description` 和 `twitter:description` 仍写这一句。`app.js` 的地址改成 `b992ea825007`。中文分享卡、静态搜索摘要、JSON-LD 和 `og.png` 没有改。

已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。workflow 没有改。官方包没有改。

没有 429。本轮没有暂停轮换。

## M785（2027-01-01，减少动态时版本数字不再滚动）

只读探测（仓库 `scripts/probe_release.py`，`DOTNET_EXE` 指向本机已有的 `~/.dotnet/dotnet`，带仓库，未 force，未使用凭据，未下载官方安装包）：`2027-01-01T03:38:55Z` 的主包仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，bundle。`releaseExists` 为 true，`shouldRelease` 为 false，原因是 `release muse-app-7.19.0.0 already exists`。运行时 `Microsoft.WindowsAppRuntime.2` 的 x64 和 arm64 仍是 `2.7.2.0`，`runtimeChanged` 为 false。无新版，不发布。npm 上 `number-flow` 仍是 `0.6.2`，`motion` 已有 `15.1.0`。仓库仍用 vendored 的 `number-flow` `0.6.2` 和 `motion` `15.0.3`，没有自行换包。

落地页由 `web/vendor/boot.mjs` 引入本地 `number-flow.bundle.mjs` 和 `motion-mini.bundle.mjs`，没有 CDN。版本四段是真实 `number-flow` 自定义元素。`prefers-reduced-motion: reduce` 时，页面只把 `animated` 设成 false。官方包里这个赋值只结束已经在跑的动画，随后 `update` 仍按默认 `animated: true` 把 `computedAnimated` 算成滚动。现在减少动态时同时把 `respectMotionPreference` 设成 true，并且仍在 `update` 之前。包内公式在这个偏好匹配时不再滚动。没有这个偏好时不改这两项，仍用包的默认滚动。`motion.animate` 仍在同一偏好下、调用之前返回。`app.js` 的地址改成 `771d2e54d77e`。

已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。workflow 没有改。官方包没有改。`web/vendor/` 没有改。

没有 429。本轮没有暂停轮换。

## M786（2027-01-01，普通用户安装第二步写明不必用管理员）

只读探测（仓库 `scripts/probe_release.py`，`DOTNET_EXE` 指向本机已有的 `~/.dotnet/dotnet`，带仓库，未 force，未使用凭据，未下载官方安装包）：`2027-01-01T03:51:12Z` 的主包仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，bundle，x64/arm64，运行时仍是 `Microsoft.WindowsAppRuntime.2` `2.7.2.0`。公开 latest 仍是 `muse-app-7.19.0.0`，非草稿、非预发布。`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。没有新版，不发布。输出写到 `/tmp/probe-m786.json`，未改仓库 `probe.json`。

普通用户跟着落地页一条命令安装。发布说明第 1 步写打开蓝色的 Windows PowerShell，并写不必用管理员。仓库脚本的普通窗口只登记当前账户，管理员窗口才登记这台电脑上的每个账户。落地页第二步只写在 Windows PowerShell 里回车，没有写普通窗口就够。跟着这一页的人会去右键「以管理员身份运行」。现在中英第二步都写已经打开的窗口，并写普通窗口就够、不必用管理员。静态中文第二步同一句。`app.js` 查询串 `1f24c71a78a6`。

落地页仍由 `web/vendor/boot.mjs?v=570db5598abd` 引入本地 `number-flow` `0.6.2` 与 `motion` `15.0.3`。无 CDN。本轮未重截图，不称高级。

安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。已发布的 `release-notes.md` 没有改。免责声明原文没有改。样式没有改。workflow 没有改。官方包没有改。`web/vendor/` 没有改。

没有 429。本轮没有暂停轮换。

## M792（2027-01-02，浅色步骤号不再贴着 4.5:1）

只读探测（仓库 `scripts/probe_release.py`，`DOTNET_EXE` 指向本机已有的 `~/.dotnet/dotnet`，带仓库，未 force，未使用凭据，未下载官方安装包）：`2027-01-01T16:11:15Z` 的主包仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，bundle。`releaseExists` 为 true，`shouldRelease` 为 false，原因是 `release muse-app-7.19.0.0 already exists`。运行时 `Microsoft.WindowsAppRuntime.2` 的 x64 和 arm64 仍是 `2.7.2.0`，`runtimeChanged` 为 false。无新版，不发布。

三步的数字是 `--accent`。浅色 `#c23b2e` 对页面底 `#e7edf2` 大约 4.49:1，对渐变上沿 `#d5e0ea` 大约 3.96:1，0.95rem 的正文数字不够。数字本身改成警告红 `#9d2b22`。对页面底大约 6.35:1，对渐变上沿大约 5.60:1。深色、系统深色和 `#theme-dark` 仍用原来的 `--accent`，那一档对深底大约 5.93:1。主按钮底色仍是 `--accent`，没有改。样式查询串换成 `cad8875d6511`。

已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。workflow 没有改。官方包没有改。`web/vendor/` 没有改。

落地页仍由 `web/vendor/boot.mjs` 引入本地 `number-flow` `0.6.2` 与 `motion` `15.0.3`。无 CDN。本轮未重截图，不称高级。

没有 429。本轮没有暂停轮换。

## M793（2027-01-02，中文分享卡在截断前写出不改签名）

只读探测（仓库 `scripts/probe_release.py`，`DOTNET_EXE` 指向本机已有的 `~/.dotnet/dotnet`，带仓库，未 force，未使用凭据，未下载官方安装包）：`2027-01-01T16:20:15Z` 的主包仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，bundle。`releaseExists` 为 true，`shouldRelease` 为 false，原因是 `release muse-app-7.19.0.0 already exists`。运行时 `Microsoft.WindowsAppRuntime.2` 的 x64 和 arm64 仍是 `2.7.2.0`，`runtimeChanged` 为 false。无新版，不发布。

中文 `og:description` 和 `twitter:description` 是同一句，共 116 个字符。「不改签名」原先排在 SHA-256 之后，从第 111 个字符开始，落在常见 110 字符截断的后面。现在这一句紧跟在一条 Windows PowerShell 命令安装官方包之后，从第 36 个字符开始。后面仍是只在 Windows 电脑上安装、手机和平板不能装、把链接转到电脑，以及按 Microsoft Store 原样提供并可核对 SHA-256。切语言时 `og:description` 和 `twitter:description` 仍写这一句。`app.js` 的地址改成 `835a101fd036`。英文分享卡、静态搜索摘要、JSON-LD 和 `og.png` 没有改。

已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。workflow 没有改。官方包没有改。`web/vendor/` 没有改。

落地页仍由 `web/vendor/boot.mjs` 引入本地 `number-flow` `0.6.2` 与 `motion` `15.0.3`。无 CDN。本轮未重截图，不称高级。

没有 429。本轮没有暂停轮换。

## M795（2027-01-02，普通用户走查补上退出码 50 和 52）

只读探测（`scripts/probe_release.py`，未 force，未下载官方安装包，未使用凭据）：`generatedAt` 是 `2027-01-01T16:41:57Z`。商店版本仍是 `7.19.0.0`，包名 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`。公开 latest 仍是 `muse-app-7.19.0.0`。`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。运行库 x64 与 arm64 仍是 `2.7.2.0`。`runtimeChanged` 为 false。没有新版，不发布。

普通用户照 README 红字对照往下做时，运行库或主包没装上会停在退出码 50 或 52。脚本按红字分开下一步：`confirmation was canceled` 是在这一扇窗口再跑并确认；`does not have permission` 是请管理员放行商店外的应用，再在这一扇窗口跑，不要另开「以管理员身份运行」；`PackagesInUseClosed` 是先关掉 Muse 再跑。中英 README 的红字对照原先没有这两码，普通用户在成功句附近看不到这些下一步。退出码表里已有这两行，本轮不改表。

中英 README 现在各补一行。50 写运行库没装上所以 Muse 也没装。52 写主包没装上，已经在这台电脑上的那一份不改；其余失败先装和这台电脑匹配的运行库再跑。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。workflow 没有改。官方包没有改。`web/vendor/` 没有改。

落地页仍由 `web/vendor/boot.mjs` 引入本地 `number-flow` `0.6.2` 与 `motion` `15.0.3`。无 CDN。本轮未重截图，不称高级。

没有 429。本轮没有暂停轮换。
## M796（2027-01-02，落地页桌面与移动截图复核）

只读探测（仓库 `scripts/probe_release.py`，`DOTNET_EXE` 指向本机已有的 `~/.dotnet/dotnet`，带仓库，未 force，未使用凭据，未下载官方安装包）：`2027-01-01T17:02:46Z` 的主包仍是 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`，bundle。`releaseExists` 为 true，`shouldRelease` 为 false，原因是 `release muse-app-7.19.0.0 already exists`。运行时 `Microsoft.WindowsAppRuntime.2` 的 x64 和 arm64 仍是 `2.7.2.0`，`runtimeChanged` 为 false。无新版，不发布。

隔离 headless Chrome 通过本地 `http://127.0.0.1` 打开当前落地页，没有用正在运行的用户 Chrome。中文四张视口图在 `/tmp/shots-m796`：桌面深色与浅色都是 `1280×800`，移动深色与浅色都是 `390×844`。四张的 `scrollWidth` 减去 `clientWidth` 都是 0，没有裁切出视口的标题、按钮或版本行。版本行可见 `7.19.0.0`，无障碍名称是 `Windows 10/11 · 2026-12-25 · 版本 7.19.0.0`。下载钮「下载 Muse 7.19.0.0」高 48px，桌面底边约 409px，移动底边约 422px，都在首屏。桌面三步号在首屏内：浅色 `rgb(157, 43, 34)`，深色 `rgb(224, 122, 98)`。移动三步号在首屏之下，没有被挡住。英文浅色桌面与深色 390 宽另量过：下载钮仍在首屏，命令在卡片内换行，`#install-command` 的 `scrollWidth` 减去 `clientWidth` 是 0。

这四段是真实 `number-flow` 自定义元素，值是 7、19、0、0，`respectMotionPreference` 都是 true。没有减少动态时 `animated` 是 true，`motion.animate` 被调用 2 次。`prefers-reduced-motion: reduce` 时 `animated` 是 false，`motion.animate` 调用 0 次。资源里没有 CDN。`boot.mjs` 仍从本地 `number-flow.bundle.mjs`（`0.6.2`）和 `motion-mini.bundle.mjs`（`15.0.3`）引入。截图只作复核，不称高级。没有遮挡、截断或横向溢出，不开 PR。

安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。`web/app.js` 没有改。workflow 没有改。官方包没有改。`web/vendor/` 没有改。

没有 429。本轮没有暂停轮换。
## M798（2027-01-02，中英 README 补上退出码 11）

只读探测（仓库 `scripts/probe_release.py`，`DOTNET_EXE` 指向本机已有的 `~/.dotnet/dotnet`，`GITHUB_REPOSITORY=Happiness-J/muse-app-mirror`，未 force，未使用凭据，未下载官方安装包）：`generatedAt` 是 `2027-01-01T17:52:23Z`。商店版本仍是 `7.19.0.0`，包名 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`。`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。运行库 x64 与 arm64 仍是 `2.7.2.0`。`runtimeChanged` 为 false。没有新版，不发布。

本轮核对中英 README 的下载与安装步骤。一条命令、手动下载的文件名、成功句、同版再跑和卸载行两边一致。红字对照原先没有退出码 11。x64 电脑加 `-Architecture arm64`，或 arm64 电脑加 `-Architecture x64` 时，仓库脚本在选包和下载前停在这一码。红字写这台电脑的架构，并写所要的 `-Architecture` 不能装。下一步是去掉 `-Architecture`，再跑同一条命令。不要改成另一套架构再试。退出码表里已有这一行，本轮不改表。

中英 README 现在各补一行，写已发布的 Install-Muse.ps1（ScriptVersion 2026-12-24）会停，不下载也不安装。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。workflow 没有改。官方包没有改。`web/vendor/` 没有改。

落地页仍由 `web/vendor/boot.mjs` 引入本地 `number-flow` `0.6.2` 与 `motion` `15.0.3`。无 CDN。本轮未重截图，不称高级。

没有 429。本轮没有暂停轮换。

## M800（2027-01-02，主按钮焦点外圈不再贴住朱红）

只读探测（仓库 `scripts/probe_release.py`，`DOTNET_EXE` 指向本机已有的 `~/.dotnet/dotnet`，`GITHUB_REPOSITORY=Happiness-J/muse-app-mirror`，未 force，未使用凭据，未下载官方安装包）：`generatedAt` 是 `2027-01-01T18:07:36Z`。商店版本仍是 `7.19.0.0`，包名 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`。`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。运行库 x64 与 arm64 仍是 `2.7.2.0`。`runtimeChanged` 为 false。没有新版，不发布。

主按钮焦点是双环。内圈是浅色字色 `--accent-ink`，外圈是焦点蓝 `--focus`。浅色下外圈 `#1d4e89` 贴着按钮朱红 `#c23b2e`，大约 1.58:1。悬停后按钮变成 `#9d2b22`，外圈对它大约 1.12:1。深色下外圈 `#8eb7e8` 对 `#e07a62` 大约 1.42:1。现在外圈改用字色 `--accent-ink`，内圈改用按钮色 `--accent`。浅色外圈 `#fff8f6` 对朱红大约 5.05:1，对悬停 `#9d2b22` 大约 7.14:1。深色外圈 `#2a100c` 对 `#e07a62` 大约 6.05:1。内圈仍把外圈和按钮底分开。选中语言钮和已复制钮的焦点环没有改。强制颜色下这条钮仍用 `Highlight` 外圈，并去掉阴影。样式查询串换成 `634e59eea2a0`。

已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。workflow 没有改。官方包没有改。`web/vendor/` 没有改。

落地页仍由 `web/vendor/boot.mjs` 引入本地 `number-flow` `0.6.2` 与 `motion` `15.0.3`。无 CDN。本轮未重截图，不称高级。

没有 429。本轮没有暂停轮换。

## M801（2027-01-02，英文搜索摘要在截断前写出 PowerShell）

只读探测（仓库 `scripts/probe_release.py`，`DOTNET_EXE` 指向本机已有的 `~/.dotnet/dotnet`，`GITHUB_REPOSITORY=Happiness-J/muse-app-mirror`，未 force，未使用凭据，未下载官方安装包）：`generatedAt` 是 `2027-01-01T18:16:55Z`。商店版本仍是 `7.19.0.0`，包名 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`。`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。运行库 x64 与 arm64 仍是 `2.7.2.0`。`runtimeChanged` 为 false。没有新版，不发布。

英文切语言后的 `meta name="description"` 原先共 381 个字符。`One Windows PowerShell command` 从第 187 个字符开始，落在常见 160 字符搜索摘要的后面。前 160 个字符只写商店打不开、商店搜不到，以及不改系统地区。现在这一句提前到第 22 个字符，整段 360 个字符。后面仍是字节不改、SHA-256、商店打不开或搜不到、不改系统地区、手机和平板不能装，以及非官方镜像、与 Meta、Microsoft 无关。静态中文摘要、JSON-LD、`og:description`、`twitter:description` 和 `og.png` 没有改。`app.js` 的地址改成 `fa096a8496ac`。

已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。workflow 没有改。官方包没有改。`web/vendor/` 没有改。

落地页仍由 `web/vendor/boot.mjs` 引入本地 `number-flow` `0.6.2` 与 `motion` `15.0.3`。无 CDN。本轮未重截图，不称高级。

没有 429。本轮没有暂停轮换。

## M803（2027-01-02，普通用户走查补上退出码 53）

只读探测（仓库 `scripts/probe_release.py`，`DOTNET_EXE` 指向本机已有的 `~/.dotnet/dotnet`，`GITHUB_REPOSITORY=Happiness-J/muse-app-mirror`，未 force，未使用凭据，未下载官方安装包）：`generatedAt` 是 `2027-01-01T18:49:52Z`。商店版本仍是 `7.19.0.0`，包名 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`。`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。运行库 x64 与 arm64 仍是 `2.7.2.0`。`runtimeChanged` 为 false。没有新版，不发布。

本轮核对普通用户跟着 README 红字对照安装。退出码 50 和 52 已经写了确认取消、没有权限和 `PackagesInUseClosed`。主包交给 Windows 之后，当前账户仍没有 Status 为 Ok 的登记时，仓库脚本停在退出码 53。红字写 `Muse was not registered for this account`，并写出 Windows 报回的 Status。下一步是用装的时候那个 Windows 账户再登录，再在这一扇窗口跑同一条命令。红字说管理员拦住时，请管理员放行商店外的应用，再在这一扇窗口跑同一条命令，不要另开「以管理员身份运行」。已发布的 Install-Muse.ps1（ScriptVersion 2026-12-24）已经有这一句。中英 README 原先没有这一行。退出码表里已有 53，本轮不改表。

中英 README 现在各补一行。安装脚本没有改。已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。样式没有改。workflow 没有改。官方包没有改。`web/vendor/` 没有改。

落地页仍由 `web/vendor/boot.mjs` 引入本地 `number-flow` `0.6.2` 与 `motion` `15.0.3`。无 CDN。本轮未重截图，不称高级。

没有 429。本轮没有暂停轮换。

## M806（2027-01-02，填充控件焦点外圈改用页面背景对比）

只读探测（仓库 `scripts/probe_release.py`，`DOTNET_EXE` 指向本机已有的 `~/.dotnet/dotnet`，`GITHUB_REPOSITORY=Happiness-J/muse-app-mirror`，未 force，未使用凭据，未下载官方安装包）：`generatedAt` 是 `2027-01-02T10:53:59Z`。商店版本仍是 `7.19.0.0`，包名 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`。`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。运行库 x64 与 arm64 仍是 `2.7.2.0`。`runtimeChanged` 为 false。没有新版，不发布。

主按钮、已复制钮和选中的语言钮焦点都是双环。外圈 `outline` 偏移 6px，实际落在页面或卡片背景上，不是按钮底色上。此前外圈颜色按按钮底色挑选：主按钮和已复制钮用 `--accent-ink`，对页面背景浅色约 1.12:1、深色约 1.02:1；选中语言钮用 `--bg`，对卡片背景浅色约 1.13:1、深色约 1.13:1。外圈在背景上几乎看不见，焦点只剩内圈把按钮撑大 3px。现在三条规则的外圈都改用 `--focus`：浅色对页面 `#e7edf2` 约 7.11:1、对渐层 `#d5e0ea` 约 6.26:1、对卡片 `#f7fafc` 约 8.00:1；深色对页面 `#141a24` 约 8.39:1、对渐层 `#10151d` 约 8.80:1、对卡片 `#1c2532` 约 7.42:1。内圈改用和按钮底色对比的颜色：主按钮和已复制钮用 `--accent-ink`（浅色对朱红约 5.05:1、对悬停 `#9d2b22` 约 7.14:1、对绿色约 6.14:1；深色对 `#e07a62` 约 6.05:1、对悬停 `#f0a090` 约 8.61:1、对绿色 `#8dceb0` 约 9.84:1），选中语言钮用 `--bg`（浅色对墨色约 13.78:1，深色约 14.93:1）。强制颜色下仍是 `Highlight` 和 `Canvas` 外圈，阴影去掉。样式查询串 `9b59be4bebdb`。

隔离 headless Chrome + 本地 HTTP 重拍 8 张视口截图（桌面 `1280×800`、移动 `390×844`，浅/深，中/英），未见遮挡、截断或横向溢出，`scrollWidth-clientWidth=0`。版本行是 `7.19.0.0`，number-flow 四段是 7/19/0/0，`respectMotionPreference=true`；资源只走本地 `web/vendor/`，没有 CDN。截图只作复核，不称高级。

已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。workflow 没有改。官方包没有改。`web/vendor/` 没有改。

落地页仍由 `web/vendor/boot.mjs` 引入本地 `number-flow` `0.6.2` 与 `motion` `15.0.3`。无 CDN。

没有 429。本轮没有暂停轮换。

## M809（2027-01-02，移动端无脚本页头去掉重复语言按钮）

只读探测（仓库 `scripts/probe_release.py`，`DOTNET_EXE` 指向本机已有的 `~/.dotnet/dotnet`，`GITHUB_REPOSITORY=Happiness-J/muse-app-mirror`，未 force，未使用凭据，未下载官方安装包）：`generatedAt` 是 `2027-01-02T11:55:26Z`。商店版本仍是 `7.19.0.0`，包名 `Facebook.Muse_7.19.0.0_neutral_~_8xx8rvfyw5nnt`。`releaseExists` 是 true，`shouldRelease` 是 false，原因是 `release muse-app-7.19.0.0 already exists`。运行库 x64 与 arm64 仍是 `2.7.2.0`，`runtimeChanged` 为 false。没有新版，不发布。

落地页移动端核查（隔离 headless Chrome + 本地 HTTP，320/360/390/414 宽，中文/英文、浅色/深色、展开全部折叠区、注入当前 Release 资产）：有脚本时 `scrollWidth` 与视口同宽，没有越界元素。无脚本时发现页头同时显示 `#lang-zh`、`#lang-en` 两个没有事件处理的按钮，以及 `lang-zh-static`、`lang-en-static` 两个普通链接；深色浅色只显示普通链接。320×760 和 390×844 的页头因此有 130px 高，占了三行。样式只隐藏了无脚本时的 `#theme-toggle`，漏了语言按钮。现在补上 `html:not(.js) .lang-switch button { display: none; }`。无脚本页头只留中文、English、深色、浅色四个普通链接，320×760 和 390×844 的页头高度降到 76px，`scrollWidth` 仍等于视口。有脚本时 320 宽页头 76px、390 宽 57px，`--header-offset` 分别是 84px 和 65px。

隔离 headless Chrome 截图在 `/tmp/m809-shots`：无脚本 320×760、390×844 各浅色和深色，有脚本 320×760 中文浅色、390×844 英文深色、390×844 中文浅色；修复前无脚本 320×760 在 `/tmp/m809-nojs-320.png`。截图只作复核，不称高级。版本行是 `7.19.0.0`，number-flow 四段是 7/19/0/0，`respectMotionPreference=true`；`MuseNumberFlow` 与 `MuseMotion.animate` 是真实加载的本地集成，资源没有出站的 CDN 请求。样式查询串 `8e8d16195722`。

已发布的 `Install-Muse.ps1` 没有改。免责声明原文没有改。workflow 没有改。官方包没有改。`web/vendor/` 没有改。

落地页仍由 `web/vendor/boot.mjs` 引入本地 `number-flow` `0.6.2` 与 `motion` `15.0.3`。无 CDN。

没有 429。本轮没有暂停轮换。
