# 运维手册

仓库 `Happiness-J/muse-app-mirror`。凭据、虚拟机密码和 WinRM 地址不写在这里。

## 手动触发

GitHub 上打开 **Actions → Mirror Muse Windows Installer → Run workflow**。

- 不勾选 `force_release`、不填 `release_tag`：探测当前商店包。标签 `muse-app-<探测到的版本>` 已存在就跳过下载和发布。2026-12-17 对已存在的 `6.27.0.0` 就是这样跳过的，已有资产没有被替换。
- `force_release` 会重新下载并上传这个标签的资产。只在要替换同一次发布里的脚本或元数据时使用。

## force 时版本必须一致

手动填写 `release_tag` 时，它必须等于本次 probe 得到的 `muse-app-<version>`。`mirror_windows.py` 会比较三处：probe 输出版本、标签去掉 `muse-app-` 之后的版本、下载包清单里的版本。有一处不同就停止，不发布。

因此不能用 `force_release` 配一个旧标签去“重发旧版本”。probe 看的是商店当前包；标签指向另一个版本时，流水线在发布前退出。不填 `release_tag` 时，标签由 probe 版本生成，force 只会重发当前商店版本。

## 失败 Issue

失败运行会打开或评论 **Mirror workflow failed**。正文里的 run 链接是入口。处理后看同一次 workflow 的成功运行：成功步骤会评论并关闭这个 issue。没有 open 的同名 issue 时，成功步骤不做任何事。

不要为同一次失败再手工开一个同名 issue，脚本会把后续失败评论到已有的那条上。

## 虚拟机真测

安装验证用本机已有的 Windows 11 虚拟机 `muse-mirror-win`，不要再下载 ESD。镜像文件是本机的 Windows 11 Pro China Only ISO（build 26300.9457，zh-CN）。虚拟机使用 4 vCPU、8 GB 内存、64 GB 磁盘、UEFI、TPM，以及名为 `muse-nat` 的 NAT 网络。

开机后用 `virsh net-dhcp-leases muse-nat` 看当前地址，再用 WinRM 执行安装脚本。一行在线安装、`-VerifyOnly`、`-WhatIf`，以及从 `6.25.0.0` 覆盖升级到 `6.27.0.0`，都在这台 x64 虚拟机上跑过。装完用 `Get-AppxPackage Facebook.Muse` 看版本和 `Status`。交互桌面启动过 `Muse.Root`，窗口能画出登录界面；这台虚拟机的显卡是基本虚拟 GPU，窗口也可能只剩白屏，这不等于安装失败。

arm64 依赖在 Release 里，脚本会按 `PROCESSOR_ARCHITECTURE` 选择它。没有在 ARM64 实机上安装过。

测完关掉 Muse 进程，再 `virsh shutdown muse-mirror-win`。账户和 WinRM 信息留在本机运维记录里，不进仓库。

## 旧版本保留

下载页和一行安装命令都读 GitHub 的 latest，不读取旧 Release。

- `web/app.js` 请求 `https://api.github.com/repos/<owner>/<repo>/releases/latest`，再用返回的 `browser_download_url` 填链接。
- 页面上的一行命令使用 `https://github.com/<owner>/<repo>/releases/latest/download/Install-Muse.ps1`。
- `scripts/install-windows.ps1` 在 `-Online` 时请求同一个 `/releases/latest` API。

2026-12-17 复核时，仓库有两个非草稿、非预发布 Release：`muse-app-6.27.0.0`（Latest，发布于 2026-12-16T19:02:00Z）和 `muse-app-6.25.0.0`（发布于 2026-12-16T16:31:28Z）。`/releases/latest/download/Install-Muse.ps1` 返回 HTTP 302，`Location` 指向 `muse-app-6.27.0.0`。6.25 的 Release 仍在。

`mirror.yml` 只对本次 `RELEASE_TAG` 调用 `gh release view`、`gh release create` 或 `gh release edit`。上传前只删除这个标签里与新文件同名的资产，不删除其他标签，也没有 `gh release delete`。新商店版本会新建 `muse-app-<version>`。因此版本增加不会清掉旧 Release。

`force_release` 仍会替换它选中的那一个标签里的同名资产。不填 `release_tag` 时，这个标签是当前商店版本，不是旧版本。填了旧标签则会在版本一致性检查处停止，不会把旧 Release 重写成新包。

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

结论：叶子证书过期后，这几个已发布的包仍能通过 Authenticode 验证。没有在主包叶子证书过期之后再执行一次 `Add-AppxPackage`；6.27.0.0 是在其叶子证书过期之前装上的。依赖叶子证书在 2026-12-11 过期，而 2026-12-16 的安装脚本在这台虚拟机上仍把主包装上（依赖当时已存在，脚本跳过了依赖的 `Add-AppxPackage`）。不要把 `signerNotAfter` 当成安装截止日期。新商店版本仍由定时镜像另外发布；这一节不要求为此重发当前包。

## 虚拟机磁盘

2026-12-17 记录，未删除快照。`muse-mirror-win` 为 shut off。当前磁盘是外部快照 `disk.pre-m4-deps`，backing file 是 `disk.qcow2`。

- `disk.qcow2`：virtual size 64 GiB，file length 22286106624 字节（约 20.8 GiB）。
- `disk.pre-m4-deps`：virtual size 64 GiB，file length 23058251776 字节（约 21.5 GiB）。快照名 `pre-m4-deps`，描述是 before M4 dependency uninstall test，`snapshot-info` 为 external、shutoff、无父无子，且是 current。
- 所在文件系统当时已用 283G、可用 1.5T。两份 qcow2 合计约 42 GiB，保留这份可回滚的快照是合理的。
