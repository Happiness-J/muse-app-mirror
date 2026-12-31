# 流水线原理

只记录到 2026-12-18 已经跑通的 Windows 镜像路径。macOS 和 Linux 还没有接入。

## 探测

`scripts/store-link`（.NET 10）先请求 DisplayCatalog：

`https://displaycatalog.mp.microsoft.com/v7.0/products/9PPFK9B2FP5M`

从产品 JSON 取出唯一的 `WuCategoryId`。目录 JSON 里没有安装包直链。随后对 `https://fe3.delivery.mp.microsoft.com` 依次调用 `GetCookie`、`SyncUpdates`、`GetExtendedUpdateInfo2`。这三步各自最多等 30 秒，超时、空正文、非 XML 或 SOAP Fault 都失败，不把那次响应当成包。整次 HttpClient 的 120 秒上限仍在。包地址只接受 `dl.delivery.mp.microsoft.com` 及其子域上的 `http` 或 `https` URL。

主包身份是 `Facebook.Muse`。同一次 SyncUpdates 里、身份不是 `Facebook.Muse`、架构为 x64 或 arm64 的最新包当作依赖。实测依赖是 `Microsoft.WindowsAppRuntime.2` 的 x64 与 arm64。

`scripts/probe_release.py` 调用 StoreLink，并带上 `--include-dependencies`。版本号来自 FE3 返回的主包，标签默认是 `muse-app-<version>`。它用 GitHub API 查看这个标签是否已有 Release。`draft` 为 true 时停，不把草稿当成已发布，也不写 `shouldRelease=false`。`prerelease` 为 true 时这个标签还没标成 latest，不算已发布，`shouldRelease=true`，同一标签继续走已有的发布步骤。资产 `state` 为 `starter` 时也停：名字可以已经是最终文件名，字节还没写完，不算已发布。最终名都已是 `uploaded`、其中有 `Install-Muse.ps1`，并且 `uploading-` 名字也都是 `uploaded` 时，这是脚本刷新留下的临时名，不算还在上传，`shouldRelease=false` 之后由脚本刷新删掉它。最终名还没有、或临时资产不是 `uploaded`，仍停。没有这个标签，或手动加了 `--force` / `force_release`，才 `shouldRelease=true`。标签已在、且既不是草稿也不是预发布时，只再比主包 SHA-256：已发布清单 `windows.sha256` 和 Display Catalog 对这个包名给出的 SHA-256 都有、且不同，才重发。商店 `updateId` 变了、哈希相同，不重发。任一边没有这份哈希，或目录包名对不上，仍跳过。清单资产不在、下载不是 200、或 JSON 读不出来，也跳过。这一次读取走清单的 `browser_download_url`，GitHub 把它计进 `release-manifest.json` 的下载次数。那是探测在核对已发布版本，不是有人安装了 Muse，也不能当成用户数。在线安装脚本每次也会再拉同一份清单，所以这个次数还会继续涨。GitHub 没有列出资产，或清单地址不是 https，探测停，不发。同一版本出现多条 neutral bundle 时，发行者是 `8xx8rvfyw5nnt` 的那条优先；版本更高的另一条仍优先于更低的已知发行者。返回顺序不再决定选哪一条。版本不是正好四段、且每段都是不带前导零的数字时，StoreLink 不拿它当候选；探测再见到这种版本、缺 `version` 或 `packageMoniker`、或主包不是 bundle，就停，不发。StoreLink 的标准输出超过 1 MiB，或成功退出后不是一份 JSON 对象，同样停，不发。SyncUpdates 里包片段可以是转义文本，也可以是同级元素；没有 `AppxMetadata` 或没有 `SecuredFragment` 的片段不当成包。依赖在同一身份和架构里按四段数字比较，`2.10` 高于 `2.9`。商店返回 `HTTP 429` 时，三次重试后的停因仍是 `rate-limit`；`HTTP 502`、`503`、`504` 仍是 `gateway-error`。修订号里出现这些数字不算这种状态。这两种停因都不查 Release，也不写 `shouldRelease=true`。
商店版本低于 GitHub latest 的 `muse-app-<version>` 时也停，不把这个更旧、且标签可能不存在的版本当成新包发布。latest 读失败，或它的标签不是这种版本，同样停，不发。GitHub 的 404 只有在正文是 JSON 对象时才表示没有这个 Release；空正文、坏 JSON，或 JSON 不是对象，都停，不发。手动填了 `release_tag` 时不读 latest，三处版本仍要一致才发。

探测结果写到仓库根的 `probe.json`。这是这一次运行的本地输出，不是随发布更新的快照，也不进 Git。版本只属于写出它的那一次；文件留着时可以比 GitHub latest 更旧，不能拿它当当前版。Actions 每次探测另写一份，用完即弃。

同一次解析里的依赖按名称和架构记下版本，写进 `probe.json` 的 `runtimeVersions`。已发布清单里同一名称、同一架构的版本不同时，`runtimeChanged` 为 true，`runtimeChanges` 写成 `Name/architecture 已发布版本 -> 商店版本`。这份差异不把 `shouldRelease` 改成 true，也不下载包体、不重发同一版 Muse。已发布清单没有这份依赖、或这一侧商店没有这份依赖时，不叫变化。依赖不是一份列表时探测停，不把这次商店返回记成运行库没变。成功的运行把 `runtime_changes` 交给 `report_workflow.py`。有变化时打开或评论 **Mirror runtime version changed**。已经开着时，下一次仍有差异只评论，不另开。没有变化时关掉每一条同标题的 open issue，没有则打印 `runtime:none`。关掉它的两种情况是商店运行库回到已发布清单的版本，或下一版 Muse 发布并带上新运行库之后再探测。这条 issue 不关缺席 issue，成功步骤关失败 issue 时也不关它。

DisplayCatalog 的包版本可以落后于 FE3。2026-12-16 实测目录仍是 `6.22.0.0`，FE3 已是 `6.25.0.0`。目录里的 SHA-256 只在 `PackageFullName` 与解析出的 moniker 相同时才拿来比对，版本不同时不拿旧哈希否决新包。

## 下载、验签、哈希

`scripts/mirror_windows.py` 只在 `shouldRelease=true` 时运行。它再次解析主包和依赖，下载到 `dist/windows`，计算 SHA-256。Microsoft Store 包地址只接受 ASCII 的 `dl.delivery.mp.microsoft.com` 及其子域，协议是 `http` 或 `https`，端口只能是该协议的默认端口，不能带 userinfo，也不能是 IDN 或 `xn--` 标签（FE3 给出的是不带端口的 `http`，该主机名的证书对不上，不能改成 `https`）。别的主机不是安装包地址。测试里的本地替身可以是 `https`，真正打开网络时下一跳和落地地址仍必须是这个商店主机。过期的商店链接会回 302。跟随重定向时，下一跳和最终落地的地址仍要过同一条主机检查；跳到别的主机就停，不把那一页正文存成安装包。同一商店主机上的新地址可以继续下。每个尝试写入带进程号和时间的 `.part`，失败就删掉，不复用上一次的半截文件。

发布流固定 `windows-latest`。签名用 `Get-AuthenticodeSignature`，状态必须是 `Valid`。这条命令的标准输出超过 1 MiB，或成功退出后不是一份 JSON 对象，就停，不发布。签发者 CN 必须是 `Microsoft Marketplace CA`，后面只能是结尾、逗号或空格，所以 `CN=Microsoft Marketplace CA G 026` 通过，`CN=Microsoft Marketplace CAB` 不通过。Linux 上如果有 `osslsigncode` 和 `openssl`，只抽出 PKCS#7 看结构，并核对签发者名字；`authenticodeStatus` 记为 `Pkcs7Verified`，不是完整信任链。发布流没有走这条 Linux 路径。主包和每个运行库都要留下 `Valid` 或 `Pkcs7Verified`。运行库签名是 `NotSigned` 或其他状态时，发布停在写 `release-manifest.json` 之前，清单 schema 同样拒绝这个状态。

通过签名后解析 `AppxBundleManifest.xml` 和内部 `AppxManifest.xml`，核对版本、发布者、架构，以及声明的 `Microsoft.WindowsAppRuntime.2` 最低版本是否被下载到的依赖满足。bundle 清单里列出的每个应用包都要在压缩包里，缺了就停。依赖和最低 Windows 仍只读优先选出的那一份内部清单，x64 在时先读 x64。probe 版本、`muse-app-<version>` 标签和包内版本必须一致，否则停止，不写发布文件之后的发布步骤。

产出：

- 主包 `.msixbundle` 和依赖 `.appx`
- `SHA256SUMS-windows.txt`（64 位十六进制、两个空格、文件名）
- `release-manifest.json`
- `release-notes.md`
- 从 `scripts/install-windows.ps1` 复制的 `Install-Muse.ps1`

## 发布

`.github/workflows/mirror.yml` 创建或编辑 `muse-app-<version>`。新建时先标成预发布，`/releases/latest` 仍指向上一版；这一版每个文件都是 `uploaded` 的最终名、没有残留的 `uploading-`、并且校验清单每一行都是 64 位哈希、两个空格和一个文件名，manifest 和发布说明一致、文件字节也对得上之后，才取消预发布并标成 latest。标成 latest 的 `gh release edit` 最多试 3 次；这一步不上传、不删除，三次都失败才停。不是 64 位哈希的校验行也停，不标 latest。校验清单、manifest 或发布说明超过 1 MiB 也停，不解码，不标 latest。已经是正式版时不改回预发布。资产仍按下面的同名替换上传；全部是最终名且没有 `uploading-` 残留之后才标成 latest。GitHub 资产名不能保留 `~`，上传前把文件名里的 `~` 换成 `.`，并同步改校验清单、manifest 和发布说明里的同一字符串。已完成的同名资产先用 `uploading-` 临时名上传；临时名若和现有资产、或这一轮另一个文件的最终名相同，就再取一个；弃用的名字不当成已占用。失败留下的 `starter` 占着最终名时，先删这份未完成资产，再按最终名上传。核对之后才删旧名并改成最终名；上传失败时旧文件还在。上一轮留下的 `uploading-` 名字要等这一轮的上传和改名都做完之后才删。中途再停时，这些临时文件还在。上传用 `curl` 把原始字节 POST 到 Release 的 upload URL。这个地址必须是 `https://uploads.github.com`。`curl` 用 `--proto =https` 拒绝写明的 `http`，`--proto-redir =https` 拒绝改走别的协议。没有 `-L`，不跟随重定向；响应状态不是 2xx 就停，不把 302 的正文当成已上传的资产。不走会把 multipart 正文存成资产的方式。响应里的 `digest` 若是 `sha256:`，还必须等于刚上传的本地文件。不相等就停在这一步，不删除同名的旧资产。没有 `digest` 时仍只核 `state` 和字节数。本地模拟会在全部上传、删除和改名完成后再留下新的 `release-notes.md`；中途失败则上一组文件、上一轮的 `uploading-` 文件和说明都还在。说明、manifest 和校验清单必须写出同一组文件名与 SHA-256，否则不排上传。没有 `~` 要改时也做这一次核对。`publish_release_assets.py` 先把文件名里的 `~` 换成 `.`，再给每个上传动作附上本地文件路径。包标识里的 `~` 不动。

## 定时与失败

定时是两条 cron：`17 * * * *` 和 `47 * * * *`（UTC 每小时的第 17 分和第 47 分）。这是名义每小时两次：GitHub 仍可能让某一档迟到，负载高时也可能整档丢掉，丢掉的档不补跑。两条 cron 只是多一次机会，不保证 GitHub 会创建 run。合并到 `main` 的 `push` 也会探测一次。这个 `push` 不代表某一档 schedule 已经跑过。也可以手动 `workflow_dispatch`。`concurrency.group` 是 `muse-app-mirror`，`cancel-in-progress: false`，后来的运行排队，不取消正在发布的运行。同版本标签已在且主包 SHA-256 没变时 `shouldRelease=false`，两条 cron 不会各发一次。`mirror` 这个 job 的 `timeout-minutes` 是 360。包体下载的 120 秒是两次读取之间的空闲上限，不是整包截止：`urlopen` 的 timeout 不会在 `HTTPResponse.read` 每次 `recv` 前刷新，慢网仍在传字节时会把没下完的包判失败并重试。保存包体前对同一 socket 再设一次 120 秒，卡住的读取仍失败，还在移动的慢下载继续。下载或签名校验卡住时，到点就失败，并打开 **Mirror workflow failed**，不会一直占住这条队列。360 分钟是卡住的上限，不是缺席间隔。缺席比较的是相邻 schedule 创建时间，超过 12 小时才告警。依据是 2026-12-17 至 2026-12-25 的 33 段相邻 schedule 间隔，最大 679 分钟，中位约 418 分钟；12 小时盖过这段正常丢槽，再长才当管线停摆。只探测的运行大约 1 分钟，用不到这个上限。发布只创建 GitHub Release，不推送提交；探测用的 `GITHUB_TOKEN` 也不能再触发 workflow，所以这次 `push` 不会把自己再触发一次。

任一步失败时，`scripts/report_workflow.py failure` 开一个标题固定为 `Mirror workflow failed` 的 Issue，正文含 run 链接、workflow、event、ref、sha 和失败步骤名。已有同名 open issue 就评论，不新建。整次运行成功时 `success` 评论并关闭每一条同标题 open issue，搜索满 20 条就按更大的编号再取一页；没有时打印 `none` 并退出 0。维护者靠这条 issue 的通知和 README 上的 mirror 徽章看见失败；徽章在下一次成功后恢复。徽章是绿只说明最近一次运行成功，那一次也可以是合并进 `main` 的 `push`；定时档整档丢掉时徽章仍可以是绿。连续失败留在同一条还开着的 issue 里。报告或关闭步骤自己失败时，同一次运行改走 `step-failure`：重开最近一条已关闭的同名 issue 再评论，没有则新开，避免这一步失败变成静默。被取消的运行不写这条 issue。同一次成功的 schedule 运行还会比较上一次结论为 success 的 schedule 的创建时间。cancelled 或 failed 的 schedule 没有探测商店，不拿来计算间隔，也不据此关掉缺席 issue；整页都是这种运行时继续往前翻，直到看见一次成功，或这一页不满 20 条。`gh run list`、`gh run view`、issue 列表和失败步骤的标准输出超过 1 MiB，或成功退出后不是 JSON，就停，不把这一页当成没有上一档、没有 issue 或没有失败步骤。评论页超过 1 MiB 同样停，不把这一页当成没有评论：间隔超过 12 小时时打开或评论 **Mirror schedule was absent**，间隔回到 12 小时以内时关闭每一条同标题的 open issue。手动运行和合并到 `main` 的 `push` 运行都不比较、也不关这条 issue。丢掉的档当时没有事件，所以告警出现在下一次真正执行的 schedule 上。运行库版本变了时，同一次成功运行另开或评论 **Mirror runtime version changed**。重复探测到同一差异只评论。运行库回到已发布版本，或下一版 Muse 带上新运行库之后再探测，才关掉每一条同标题的 open issue。它不因缺席间隔关闭，也不因主包没变而重发。查找失败 issue、缺席 issue 和运行库 issue 都用带引号的完整标题，标题里的引号和反斜杠先转义，避免短语被截断后用剩下的词命中另一条。关闭时关掉这一页里每一条精确标题，不关另一条告警。评论和新开仍只碰第一条，避免同一次失败再开一条。这条评论若和该 issue 最新一条正文相同，就不再写一条；正文变了才再评论。评论按每页 100 条从旧到新列出，满一页就继续读下一页，最多 20 页；比的是这些页里时间最晚的一条，不是第一页里最晚的那条。每一页用 `gh api --jq` 打出一行 JSON，正文里的引号、反斜杠和换行都留在这行里，`gh` 在行尾多加的换行不进正文。查评论失败，或这一页不是这行 JSON，就停下并失败，不把这次当成没有评论。失败关闭说明带这次成功运行的链接，正文每次不同，不走这比较。链接里的换行先折成空格，`<` 写成 `&lt;`，不另起一条。缺席和运行库的关闭说明也带这次成功运行的链接，同样先折成一行；同一档成功再看见这条还开着、最新一条已经是这句时只关闭，不再写一条。下一次成功运行的链接不同，仍会再写。

不带 force 的运行在 probe 后跳过下载和发布，关闭步骤输出 `none`。2026-12-28 的 latest 是 `muse-app-7.19.0.0`（published `2026-12-25T03:05:00Z`）。`muse-app-7.17.0.0`（published `2026-12-24T15:58:22Z`）与 `muse-app-7.16.0.0`（published `2026-12-23T14:27:12Z`）仍保留，但已不是 latest。`muse-app-6.39.200.0`（published `2026-12-22T12:11:40Z`）也还在，同样已不是 latest。某一版的 `release-notes.md` 是发布当时从仓库复制的，仓库里后来改过的说明要等下一次发版才写进 Release。`Install-Muse.ps1` 也从当时的 `scripts/install-windows.ps1` 复制。同版本探测不再整包重发，但 latest 上这一份脚本在换行归一后仍和仓库不同时，只替换 `Install-Muse.ps1`。脚本字节相同、只剩 `uploaded` 的 `uploading-` 临时名时，不重传脚本，只删这些临时名。主包、运行库、校验清单和说明不动。上传计划只有一项时仍按数组走上传、删除和改名；单项被拆成对象时上传循环不会跑，旧脚本会留在 latest。

## 下载页

`web/` 是静态页。打开后由 `app.js` 请求 `https://api.github.com/repos/Happiness-J/muse-app-mirror/releases/latest`，把返回的 `tag_name` 和 `browser_download_url` 填进页面。可见的版本行在 API 成功时来自 latest Release，不是写死在 HTML 里的。API 读不到时，页面改用 `app.js` 里记下的最近一版（版本、发布日、GitHub 上的主包名和字节数），下载钮指向这一版的主包，不再只写「版本没读到」。这条记录必须和 GitHub latest 的主包一致，单测直接比对；发布管线仍只发 Release，不改 `web/`。API 成功时仍只用 API 的版本、直链和大小。同一行后面的探测时间来自 `mirror.yml` 最近一次 `status=success` 的 `created_at`，不区分 schedule 和 `push`。这次查询失败时，版本行写明探测时间没读到，不把 Release 的发布时间当成探测时间。页头 JSON-LD 不写 `softwareVersion` 和 `fileSize`。这两项会在下一次发版后立刻过时，没有脚本的客户端和搜索引擎会把旧版本、旧大小当成当前包。可见版本仍由脚本从 latest 填进页面。`mirror.yml` 只发 GitHub Release，不改 `web/`。脚本读到 latest 后把版本和大小写进 JSON-LD，GitHub API 失败或离线时删掉这两项，不把页头里没有的旧数字继续当成已读到的版本。主按钮在失败时指向记下的那一版主包；没有这条记录时才退回 `releases/latest`。这次失败会先丢掉刚才读到的那一版。还没回来的旧响应不再写回按钮。换语言也不会把旧版本、旧大小和旧直链画回去。2026-12-28 的 latest 是 `7.19.0.0`。API 成功时主按钮指向 `releases/download/muse-app-7.19.0.0/Facebook.Muse_7.19.0.0_neutral_._8xx8rvfyw5nnt.msixbundle`，不再指向旧的 latest。`app.js` 记下的回退主包也是这一份，227,714,195 字节，发布日 `2026-12-25T03:05:00Z`。窄屏页头会换成两行或三行。滚动留白用 `--header-offset`，宽屏和窄屏都按当时页头高度加一点空隙，不再固定 84 或 176 像素。页头换行或字号变高后，`ResizeObserver` 会再量一次高度，200% 字号下锚点不会停在页头后面。点语言或主题后，若地址里的锚点不在页头下面，页面把它滚回页头下沿。矮视口里浏览器按固定滚动留白对准锚点后，若页尾没有足够空白，会把滚动拉回，标题会靠近页头；页面在字体就绪后再量一次页头下沿，能滚到的位置就停在那里。选中文也会把地址写成 `lang=zh`，刷新不会被剩下的 `lang=en` 拉回英文。`styles.css`、`config.js` 和 `app.js` 的 `?v=` 是该文件 SHA-256 的前 12 位。样式在 `head` 里，页头和卡片不再用 `backdrop-filter`，页头底色是 `--panel-solid`。`config.js` 和 `app.js` 都带 `defer`，先解析完页面再按这个顺序执行。改了文件却不改这一段，浏览器会继续用旧副本；单测会比对这两边。

`pages.yml` 分成 `build` 和 `deploy` 两个 job。`build` 用 `actions/upload-pages-artifact` 上传 `web/`，`deploy` 等它结束后再用 `actions/deploy-pages`。并发组仍是 `pages`，`cancel-in-progress: false`：正在部署的运行不取消，后来的运行排队。2026-12-18 两次失败都出在同一个 job 里先上传再立刻部署：run `50101186599` 上传成功后部署查到 0 份 `github-pages`；重跑失败步骤又上传一份，run `50120400502` 查到 2 份后拒绝部署。`deploy-pages` 只按固定名字查找，不接受 artifact id。分开 job 是为了让上传先结束再查找，不是给 artifact 加锁。
