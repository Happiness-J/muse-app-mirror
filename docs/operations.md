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
