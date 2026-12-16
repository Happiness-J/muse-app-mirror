# 参与贡献

本仓库镜像官方原包。贡献脚本、文档和测试即可，不要提交安装包。

## 报告问题

用 GitHub Issue，并选择对应模板。

- 安装或下载失败：选 **Bug report**。写上 Windows 版本、脚本版本、完整命令，以及去掉个人信息后的脚本输出。
- 功能或平台建议：选 **Feature request**。说明要解决的使用场景；macOS 只记录已核实的公开来源，不把设想写成已支持。
- 流水线自己开出的 **Mirror workflow failed** 由维护者处理。不要为同一次失败再开同名 issue。

报告安全问题时，不要附带利用步骤、凭据或私人数据。只需要说明影响和复现所需的公开信息。

## 提交改动

1. 从最新 `main` 建分支。
2. 改动保持在问题范围内。首个提交之后，改动经 Pull Request 进入 `main`。
3. PR 说明改了什么、怎么验证。涉及工作流时写明是否需要 `workflow` 权限的 SSH key 推送。
4. 等待 CI 的 `test` 与 `test-linux` 通过后再合并。

## 本地测试

Python 3.12 或更新版本，只用标准库：

```bash
python3 -m unittest discover -s tests -v
```

改了 `scripts/install-windows.ps1` 时，在 PowerShell 7 里检查语法：

```powershell
$errors = $null
[System.Management.Automation.Language.Parser]::ParseFile("scripts/install-windows.ps1", [ref]$null, [ref]$errors)
$errors
```

改了 `scripts/store-link` 时再用 .NET 10 SDK 编译：

```bash
dotnet build scripts/store-link/StoreLink.csproj -c Release
```

不要为了跑测试去下载 Muse 安装包。探测脚本会访问微软的公开接口，那一步不是单元测试的必需项。

## 隐私

这些内容不能进入 Git、Issue、PR 或文档：

- 虚拟机账户、密码、WinRM 地址和个人访问地址
- GitHub token、SSH 私钥、cookie、邮箱和电话
- 安装后 Muse 里的登录身份、聊天、文件或截图中的个人信息

提交前搜索自己新增的改动。`dist/`、`probe.json` 和安装包已经在 `.gitignore` 里，不要强行加入。上游安装包的版权归原权利人，本仓库的 MIT License 不覆盖这些二进制。
