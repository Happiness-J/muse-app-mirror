# 参与贡献

[English](CONTRIBUTING.en.md)

本仓库镜像官方原包。贡献脚本、文档和测试即可，不要提交安装包。

## 报告问题

用 GitHub Issue，并选择对应模板。

- 安装或下载失败：选 **Bug report**。写上版本、Windows 版本、架构、退出码、报错原文，以及商店页面打不开时的说明。不要贴令牌、路径或密码。
- 功能或平台建议：选 **Feature request**。说明要解决的使用场景；macOS 只记录已核实的公开来源，不把设想写成已支持。
- 流水线自己开出的 **Mirror workflow failed** 由维护者处理。不要为同一次失败再开同名 issue。

安全问题按 [SECURITY.md](SECURITY.md) 寄到 `security@github.com`，标题写上 `Happiness-J/muse-app-mirror`。私密漏洞报告当前是关的，不要开公开 Issue。不要附带利用步骤、令牌、路径或私人数据。

## 提交改动

1. 从最新 `main` 建分支。
2. 改动保持在问题范围内。一项改动一个 Pull Request，经 Pull Request 进入 `main`，不要直推 `main`。
3. 打开 PR 时用仓库里的 PR 模板。说明改了什么、怎么验证，并确认没有改写、重打包或绕过官方包。不要把已发布的 Release 资产改掉或重发。
   PR 正文和提交说明不要写 GitHub 完成关键词再接 `#` 和 issue 号。`close`、`closes`、`closed`、`fix`、`fixes`、`fixed`、`resolve`、`resolves`、`resolved` 后面紧跟 `#编号`，合并进默认分支会把那条 issue 标成已完成。流水线开的 **Mirror workflow failed** 和 **Mirror schedule was absent** 只能由对应的成功步骤关闭。要提到编号时写纯文本，例如「编号 273」。
4. 改了下载页、README 横幅或其他公开页面时，在 PR 里附上截图：桌面约 1440 宽至少一张，手机约 390 宽至少一张，浅色和深色各看一次。截图里不要出现账户、地址、令牌或 Muse 登录后的内容。只改脚本、测试或非公开文档时，写明没有公开页面需要截图。
5. 改 `.github/workflows/` 时，当前 `gh` token 只有 `gist`、`read:org`、`repo`，没有 `workflow`，HTTPS 推送会被拒绝。不要为了推工作流去刷新授权或新建设备登录。把分支留在本地，等维护者补上 `workflow` 范围后再推。
6. 等待 CI 的 `test`、`test-arm64` 与 `test-linux` 通过后再合并。只改文档、脚本或测试、不动工作流文件的分支可以正常推送。

## 本地测试

Python 3.12 或更新版本。单元测试和探测只用标准库。要本地跑完整镜像、写出 `release-manifest.json`，先执行 `python3 -m pip install -r requirements.txt`（`jsonschema==4.26.0`）。

```bash
python3 -m unittest discover -s tests -v
```

改了 `scripts/install-windows.ps1` 或 `scripts/prove-arm64-checksums.ps1` 时，在 PowerShell 7 里检查语法。CI 的 `test` 和 `test-arm64` 会解析这两份脚本：

```powershell
$errors = $null
foreach ($script in @('scripts/install-windows.ps1', 'scripts/prove-arm64-checksums.ps1')) {
  [System.Management.Automation.Language.Parser]::ParseFile($script, [ref]$null, [ref]$errors)
  $errors
}
```

改了 `scripts/store-link` 时再用 .NET 10 SDK 编译：

```bash
dotnet build scripts/store-link/StoreLink.csproj -c Release
```

不要为了跑测试去下载 Muse 安装包。探测脚本会访问微软的公开接口，那一步不是单元测试的必需项。

## 安全说明

本仓库只原样镜像官方安装包。不要提交会改写、重打包或绕过签名、账号、地区、授权和组织策略的改动。

报告安全问题时，按 [SECURITY.md](SECURITY.md) 寄到 `security@github.com`。私密漏洞报告当前是关的，不要开公开 Issue 或 Pull Request。不要附利用步骤、令牌、密钥、cookie、密码、私钥、本机路径或个人访问地址。安装包本身的问题找官方，不在本镜像处理。流水线失败仍由 **Mirror workflow failed** 处理，不要另开同名 issue。

工作流文件目前推不上去：维护者的 `gh` token 没有 `workflow` 范围。这不是让贡献者改用别的账号或绕过 GitHub 检查。不含 `.github/workflows/` 的改动不受这个限制。

## 隐私

这些内容不能进入 Git、Issue、PR 或文档：

- 虚拟机账户、密码、WinRM 地址和个人访问地址
- GitHub token、SSH 私钥、cookie、邮箱和电话
- 安装后 Muse 里的登录身份、聊天、文件或截图中的个人信息

提交前搜索自己新增的改动。`dist/`、`probe.json` 和安装包已经在 `.gitignore` 里，不要强行加入。`probe.json` 只是这次探测的本地输出，版本会过期，不是当前 Release。上游安装包的版权归原权利人，本仓库的 MIT License 不覆盖这些二进制。

免责声明全文是 [DISCLAIMER.md](DISCLAIMER.md)。不要改那段原文。
