# 安全问题

本仓库镜像官方安装包，不修改、不重打包。下面只说明怎么报告这个镜像仓库自身的问题。

## 报告渠道

镜像脚本、下载页、工作流或本仓库文档里的安全问题，寄到 GitHub 的安全邮箱，标题写上本仓库名 `Happiness-J/muse-app-mirror`：

https://github.com/Happiness-J/muse-app-mirror/security

`security@github.com`

私密漏洞报告当前是关的。上面的安全页会说明这一点，不会打开一份私密报告。不要开公开 Issue，也不要开 Pull Request 来描述漏洞。仓库重新打开私密漏洞报告之前，不要改回 `security/advisories/new`。

## 不要公开贴出的内容

报告里不要写令牌、密钥、cookie、密码、私钥，也不要写本机路径、WinRM 地址或个人访问地址。不要附利用步骤。只写影响范围，以及复现所需的公开信息。

## 安装包本身

Muse 安装包、Windows App Runtime，以及登录、账户、订阅和官方客户端功能的问题，不由本镜像处理。这些找官方。本仓库只原样保存已经发布的包，不改写这些包。

## 本政策不承诺

这里不承诺回复时间，也不承诺处理结果。
