# 可转发的短介绍

给想把这一页转给别人的人。两段都可以整段复制。版本号写到 2026-12-25 已核对过的 latest，下一版发布后要以 [下载页](https://happiness-j.github.io/muse-app-mirror/) 和 [最新 Release](https://github.com/Happiness-J/muse-app-mirror/releases/latest) 为准，不要继续转发旧版本号。

## 中文

微软商店打不开、搜不到，或只想要一个能核对的安装包时，可以试这一页：https://happiness-j.github.io/muse-app-mirror/

这是非官方镜像，和 Meta、微软都没有隶属、合作或背书。它不改官方包。Windows PowerShell 里贴下面这一行，回车后会从 GitHub Release 下载安装脚本，再下载官方 `.msixbundle`，按公开的 SHA-256 核对，对不上就不装：

```powershell
& ([scriptblock]::Create((irm https://github.com/Happiness-J/muse-app-mirror/releases/latest/download/Install-Muse.ps1))) -Online
```

只给 Windows。手机、Mac 和 Linux 装不了这一份。2026-12-25 核对时，最新版是 `7.19.0.0`（发布于 `2026-12-25T03:05:00Z`）。这一版还没有在 Windows 虚拟机上用下载页同一行在线装过。上一版 `7.16.0.0`（发布于 `2026-12-23T14:27:12Z`）在 Windows 10 x64 虚拟机上，从已安装的 `6.39.200.0` 用下载页同一行在线装过，退出码 0，装后 Status Ok。`6.39.200.0`（发布于 `2026-12-22T12:11:40Z`）也曾在 Windows 11 x64 虚拟机上用同一行在线装过，退出码 0。ARM64 离线安装仍只覆盖更早的 `6.36.100.0`（GitHub Actions 的 `windows-11-arm`，run `50652361914`），运行库当时已经在，安装脚本跳过了它；`7.19.0.0`、`7.16.0.0` 和 `6.39.200.0` 都没有在 ARM 电脑上装过。商店签名的叶子证书大约三天就过期；2026-12-20 在同一台 Windows 11 x64 虚拟机上，叶子已过期的 `6.27.0.0` 仍然装上了，签名检查仍是 Valid。这只说明那一版当时如此，不是以后每一版都保证能装。这台虚拟机卸不掉整机运行库（部署日志 `0x80073D02` / `DynamicDependenciesInUse`），所以「整台电脑都没有运行库」没有测成。另一次是新建的 Windows 账户：安装前这个账户看不到运行库（计数 0），仓库里的安装脚本离线补装了 x64 运行库和 `6.36.100.0`，退出码 0。那不是在线安装，也不是把整机运行库卸掉再装。探测是名义上每小时一次，GitHub 可能迟到或整档丢掉；合并进 main 也会顺带探测一次，那一次不代替定时档。2026-12-25 再看时仓库是 4 stars。2026-12-29 再看时是 7 stars、2 forks。

## English

If the Microsoft Store will not open, search finds nothing, or you want an installer you can check, use this page: https://happiness-j.github.io/muse-app-mirror/

This is an unofficial mirror. It is not affiliated with, partnered with, or endorsed by Meta or Microsoft. It does not change the official package. Paste this line into Windows PowerShell and press Enter. It downloads the install script from the GitHub Release, then the official `.msixbundle`, and checks the published SHA-256. A mismatch stops the install:

```powershell
& ([scriptblock]::Create((irm https://github.com/Happiness-J/muse-app-mirror/releases/latest/download/Install-Muse.ps1))) -Online
```

Windows only. A phone, a Mac, or a Linux machine cannot install this copy. On 2026-12-25 the latest build was `7.19.0.0` (published `2026-12-25T03:05:00Z`). That build has not yet been installed online on a Windows virtual machine with the download page's one-line command. The previous build, `7.16.0.0` (published `2026-12-23T14:27:12Z`), was installed online on a Windows 10 x64 virtual machine with that command, upgrading an already installed `6.39.200.0`. The exit code was 0, and the status after install was Ok. `6.39.200.0` (published `2026-12-22T12:11:40Z`) was also installed online on a Windows 11 x64 virtual machine with that same command, and the exit code was 0. The ARM64 offline install still covers only the older build, `6.36.100.0`, on a GitHub Actions `windows-11-arm` runner (run `50652361914`), where the runtime was already present and the script skipped it. Neither `7.19.0.0`, `7.16.0.0`, nor `6.39.200.0` has been installed on an ARM PC. The Store signing leaf lasts about three days. On 2026-12-20, on that same Windows 11 x64 virtual machine, `6.27.0.0` still installed after its leaf had expired, and the signature check was still Valid. That is that one build, not a promise for every later build. That virtual machine could not remove the machine-wide runtime (deployment log `0x80073D02` / `DynamicDependenciesInUse`), so "this whole PC has no runtime" was not completed. A separate new Windows account saw no runtime before install (count 0). The install script from this repository then installed the x64 runtime and `6.36.100.0` offline, and the exit code was 0. That was not the online install, and it was not "remove the machine-wide runtime, then install it". Probes are nominal hourly. GitHub can delay or drop a slot. A merge to main also probes once, and that probe does not stand in for a scheduled slot. On 2026-12-25 the repository had 4 stars. On 2026-12-29 it had 7 stars and 2 forks.
