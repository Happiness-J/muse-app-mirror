(function () {
  "use strict";

  var config = window.MUSE_MIRROR_CONFIG || {};
  var reportHref = "https://github.com/Happiness-J/muse-app-mirror/issues/new?template=bug_report.yml";
  var lang = "zh";
  var latestRelease = null;
  var latestRepo = "";
  var loadError = null;
  var lastProbeAt = "";
  var placeHeaderOffset = function () {};

  var copy = {
    zh: {
      repo: "GitHub 仓库",
      navInstall: "安装",
      navVerify: "校验",
      navFaq: "常见问题",
      navStore: "Microsoft Store",
      badge: "非官方开源镜像",
      theme: "深色",
      themeOn: "浅色",
      themeLabel: "切换为深色",
      themeLabelOn: "切换为浅色",
      feat1: "官方原样",
      feat2: "SHA-256 校验",
      feat3: "有新包才发布",
      checkedLabel: "最近一次成功探测：",
      checkedMissing: "最近一次成功探测时间没读到。上面的发布时间是这一版 Release，不是探测时间。",
      feat4: "一条命令安装",
      card1t: "官方原样",
      card1b: "安装包从 Microsoft Store 原样下载，字节不改，数字签名还在。",
      card2t: "SHA-256 可校验",
      card2b: "每个文件都有公开的 SHA-256。对不上就不要安装。",
      card3t: "自动跟新版",
      card3b: "名义每小时探测一次。GitHub 定时档可能迟到或丢掉，这不是承诺几小时内跟上。合并到 main 也会顺带探测。版本行上的探测时间是最近一次成功的探测，不是承诺下一档还在。有新包才发布，旧版本仍保留。",
      card4t: "一条命令安装",
      card4b: "PowerShell 里贴一行：先核对，再装运行库，最后装 Muse。",
      hashLabel: "主包文件名",
      hashWaiting: "读取 Release 后显示主包文件名。SHA-256 在下方校验文件里，一行一个。",
      verifyPlaceholder: "<主包文件名>.msixbundle",
      title: "Muse for Windows\n直链下载",
      phoneNote: "这一页只在 Windows 电脑上安装。手机和平板打得开，但不能安装。把链接转到电脑再打开。",
      lead: "Muse Windows 下载与安装：原样镜像 Microsoft Store 中的官方安装包。微软商店打不开时用这一页，不是微软商店入口。保留原始签名，提供可直接下载的 .msixbundle、依赖包、SHA-256 校验与机器可读版本清单。",
      downloadTitle: "最新版本",
      releasePage: "查看 Release 页面",
      loading: "还没有读到版本号。正在读取 GitHub Release，读到之前这不是某一版。",
      loadingFailed: "版本号没读到，下面还不是某一版的文件清单。上面的按钮仍打开最新 Release，安装命令也还在这一页。",
      downloadPending: "正在读取这一版",
      pendingMeta: "这一钮先等版本号，读到之后才换成这一版主包的直链。要先看文件，用下面的「查看 Release 页面」。",
      downloadWaiting: "下载 Muse 安装包",
      waitingMeta: "没有脚本时，这一钮打开最新 Release。有脚本时会换成这一版主包的直链。",
      neutralNote: "文件名里的 neutral 不是第三种电脑：这一份主包同时装着 x64 和 arm64。普通电脑还要装下面名字里带 x64 的运行库；ARM 电脑改用带 arm64 的那一个。一条命令会按这台电脑自己选，不必自己指定架构。",
      missingBundleMeta: "这一版没有主包，这一钮不会下载。请用下面的「查看 Release 页面」。",
      missingDownloadMeta: "这一版主包没有 https 下载地址，这一钮不会下载。请用下面的「查看 Release 页面」。",
      missingDownload: "这一版的主包没有 https 下载地址，按钮没有链接，不会下载。到 Release 页面看 Assets。",
      depLabel: "安装依赖：",
      verifyLabel: "校验与脚本：",
      commandLabel: "一行安装（Windows PowerShell）",
      copy: "复制",
      copyCommandLabel: "复制安装命令",
      copyNameLabel: "复制主包文件名",
      copied: "已复制",
      copyFailed: "没复制上，请手动选中复制",
      skip: "跳到主内容",
      featureRowLabel: "特性",
      featureCardsLabel: "特性说明",
      installInfoLabel: "安装信息",
      noticeAriaLabel: "免责声明",
      downloadBusy: "正在打开下载…",
      downloadFail: "下载还没准备好。请点「查看 Release 页面」，到 Assets 里下载名字以 Facebook.Muse 开头、以 .msixbundle 结尾的文件。本页按钮还没有链接。",
      commandNote: "复制上面这一整行，贴到蓝色的 Windows PowerShell 里，按回车。这一行从本仓库的 GitHub Release 下载 Install-Muse.ps1，不是从商店直接下。脚本再从同一个 Release 下载安装包，按 SHA256SUMS-windows.txt 核对每个文件，对不上就不安装。文件在你的用户文件夹里的 MuseAppMirror。安装包本身仍由 Microsoft Store 签名，签发者是 Microsoft Marketplace CA，状态应为 Valid。本仓库的脚本没有那份签名。绿色的一行 Muse 版本号 is installed for this account (Status Ok). Launch it from the Start menu. 就是装好了，下一行以 Success: 开头。这是非官方镜像，不修改官方包。不想跑脚本时，用下面的手动下载，顺序一样：先核对，再装运行库，最后装主包。",
      guideTitle: "第一次安装，照着做",
      guideOnlineTitle: "推荐：一条命令",
      guideOfflineTitle: "或者：手动下载",
      stepsOnline: [
        "按键盘上的 Windows 键，输入 PowerShell。点开名字是 Windows PowerShell 的蓝色图标。不要选 ISE，也不用右键以管理员身份运行。只支持 64 位的 Windows 10 和 Windows 11。32 位 Windows 装不了。最低内部版本看这一版主包清单里的「最低 Windows」，近年是 19041。现在这条命令下载的是已发布的 Install-Muse.ps1（ScriptVersion 2026-12-20）。低于那一行时脚本会停，退出码是 16，文件已经在文件夹里，但不会安装。清单缺失、读不了，或没有可用的最低 Windows 时，退出码是 17，这一次没有拿来比较。",
        "点一下蓝色窗口，看到一行以 PS 开头、末尾是 > 的提示符。点本页上面的「复制」，在窗口里按 Ctrl+V，再按回车。如果红字出现 [R] Run once 和 [V] Never run，按 R 再回车。这是 Windows 自己的确认。不要去改执行策略，也不要关掉安全软件。",
        "不要关窗口。近年主包大约 220 MB，下到你的用户文件夹里的 MuseAppMirror。下载页上这一版主包旁边的数字才是这一版的大小。你会先看到 Downloading release files from Happiness-J/muse-app-mirror (latest)...。下一行是 This step saves the checksum list, then each package. A finished file that already matches is kept.，意思是先存校验清单，再存每个安装包，已经对得上的文件会留下。写出 download 和文件名后，下一行是 Still working on 和文件名，说慢网会停在这里好几分钟，没有卡住，也还没安装。底下的进度往前走就是还在下。另一套架构的运行库还没在文件夹里时，会先写 skip 和 this PC is，这不是失败，那一份不下载。文件夹里已有、但对不上的文件会写 replace 和文件名，再重新下载。这一步最后一行是绿色的 Downloaded packages for release latest. Next: checksums. 中途红字停住，就看下面「常见报错」。",
        "下一行是 Verifying package checksums...。下下来的每个文件一行 OK。另一套架构的运行库会写 skip，这不是失败。有一行不是 OK，就停在这里，不会安装。看下面「常见报错」。接着是黄色提醒 This is an unofficial mirror. Muse accounts, features and service availability are controlled by Meta.，这是非官方镜像，账号、功能和能不能用由 Meta 管。这台电脑还没有登记状态为 Ok 的同架构运行库，或已装的比这一版低时，会写 Installing dependency ...，下一行是 Windows may ask you to confirm. This is the runtime Muse needs, not Muse itself.，这是在装运行库，不是 Muse 本身，窗口弹出确认时要点允许。只有同架构、状态为 Ok、并且是同一版或更新的，才写 <运行库名> <版本> (x64 或 arm64，跟这台电脑一致) is already installed. Skipping that runtime.。另一套架构即使更新，也不算这台电脑已经有了。状态不是 Ok 的，会重新安装。然后才写 Installing Facebook.Muse_... 开始装 Muse。",
        "绿色的一行是 Muse 版本号 is installed for this account (Status Ok). Launch it from the Start menu.，下一行以 Success: 开头。再按 Windows 键，输入 Muse，回车打开。第一次停在欢迎页，用你自己的 Meta 账号登录。登录失败、地区限制、窗口一片白，或开始菜单找不到，都是官方应用或这台 Windows 的行为，这个镜像改不了，也不能绕过。"
      ],
      stepsOffline: [
        "点本页「查看 Release 页面」，在 Assets 里把这些文件下到同一个新建文件夹：名字以 Facebook.Muse 开头、以 .msixbundle 结尾的主包；两个 Windows App Runtime（文件名里分别有 x64 和 arm64）；SHA256SUMS-windows.txt；release-manifest.json；Install-Muse.ps1。release-notes.md 不用下。浏览器如果把脚本存成 Install-Muse (1).ps1，先改回 Install-Muse.ps1。不要只下主包。",
        "打开这个新文件夹，点窗口顶部的地址栏，输入 powershell，按回车。出现蓝色窗口后，把下面这一整行贴进去再回车。行尾不要自己加上 -Online。",
        "脚本会先核对每个文件。有一个对不上就停，屏幕上会写文件名，这时不会安装。已发布的 Install-Muse.ps1（ScriptVersion 2026-12-20）会读 release-manifest.json。文件夹里没有它就会停，红字点出这个文件名，不会安装。核对通过后，它只安装和这台电脑匹配的那个运行库，再安装 Muse。",
        "不想用脚本：普通电脑先双击文件名里有 x64 的 .appx，装完再双击 .msixbundle。ARM 电脑改用文件名里有 arm64 的 .appx。只双击主包，Windows 会拒绝。双击 Install-Muse.ps1 不会开始安装，窗口一闪就关，或用记事本打开。用上面那一行。"
      ],
      doneTitle: "怎么确认装好了",
      done: "一次成功只出现一句绿色。新装上，或卸掉后再装上这一版时，绿色的一行是 Muse 版本号 is installed for this account (Status Ok). Launch it from the Start menu.，下一行以 Success: 开头。已经是同一版、并且 Status 为 Ok 时，绿色的一行换成 Muse <版本号> is already installed (Status Ok). Nothing changed.，下一行同样以 Success: 开头，不会再写 is installed。这两句不会同时出现。Status 不是 Ok 的会重新安装。按 Windows 键能搜到 Muse 并打开。在同一个窗口输入 Get-AppxPackage Facebook.Muse 后回车，Status 是 Ok。只跑了 -VerifyOnly 时，下一行是 Success: the files in this folder match this release. Nothing was installed. 这只说明文件对得上，还没装。装好只对你刚才使用的这个 Windows 账户有效。换一个 Windows 账户要用，就用那个账户自己的窗口再跑一次同一条命令。右键「以管理员身份运行」也只登记开着这个窗口的那个账户，不是给所有账户安装。",
      upgradeTitle: "已经装过，要换新版或卸掉",
      upgrade: [
        "本页不会在后台替你更新，也不会在电脑上留下计划任务。页面上方读出数字版本（例如 6.33.100.0）后，那一行才是最新版。正在读取，或写着没读到，都还不是版本号。主按钮下的文件名以 Facebook.Muse_ 加同一串数字开头，才是这一版的包。这个数字比开始菜单里的新，才是有新版。要卸掉，用下面「常见问题」里的「怎么卸载」。",
        "要换成最新一版，把上面那一整行再贴一次，不要加 -ReleaseTag。已经对得上的文件会留下，然后装上最新一版。开始菜单里的版本号会变成新的。旧 Release 仍留在仓库里。那些旧标签的 Assets 展开后，主包也在最上面。有的旧说明写着只下四个文件。按那个说明下，校验清单点名的文件不在这个文件夹里，脚本会停，不会安装。已发布的 Install-Muse.ps1（ScriptVersion 2026-12-20）离线安装会读 release-manifest.json。旧标签也要下这一份，不能只下 SHA256SUMS-windows.txt。release-notes.md 不用下。要装旧版，先卸掉当前账户里的 Muse，再在同一行末尾加上 -ReleaseTag 和那个旧标签（例如 -ReleaseTag muse-app-6.31.0.0）。电脑上已有更新的版本时，脚本会停，退出码是 51，并说不会用旧版本替换。现在这条命令下载的是已发布的 Install-Muse.ps1（ScriptVersion 2026-12-20）。红字停住时，这一份的进程退出码是 51。红字没有 -ReleaseTag 时，已安装的版本不会被改掉。红字里有 -ReleaseTag 和那个旧标签时，先只卸当前账户里的 Muse，再把带同一个 -ReleaseTag 的那一行再跑一次。",
        "再跑一次、版本没变、并且 Status 为 Ok 时，绿色的一行是 Muse <版本号> is already installed (Status Ok). Nothing changed.，下一行同样以 Success: 开头。这是成功，不用再装。Status 不是 Ok 的会重新安装。同一个文件夹同时只跑一个窗口。第二个窗口会停，并写 Another install is already using this folder，这一扇没有下载，也没有安装。等第一扇结束，再把同一行命令跑一次。",
        "要卸掉，打开下面「常见问题」里的「怎么卸载」。卸载命令写在那一条里。"
      ],
      errorsTitle: "常见报错",
      errors: [
        { id: "faq-uninstall", q: "怎么卸载", a: "只卸当前这个 Windows 账户里的 Muse 时，在同一个窗口粘贴 Get-AppxPackage Facebook.Muse | Remove-AppxPackage 再回车。不要去卸 Windows App Runtime，别的软件也在用它。卸掉的是这个账户里的应用，别的 Windows 账户不受影响。用户文件夹里的 MuseAppMirror 安装包还在。在线安装会留下主包和这一台电脑的运行库，近年主包大约 220 MB，运行库大约 50 MB，两份合计大约 270 MB。下载页上这一版主包旁边的数字才是这一版的大小。装好后可以删掉整个 MuseAppMirror 文件夹，开始菜单里的 Muse 还在。删掉后，下次在线安装会重新下载。下载中断时，半截文件在 Windows 临时文件夹，不在 MuseAppMirror 里；脚本失败后会删掉它，不会接着续传。" },
        { pair: "It says Not enough free disk space", q: "提示磁盘空间不够，或 Not enough free disk space", a: "已发布的 Install-Muse.ps1（ScriptVersion 2026-12-20）在空间不够时写 about 220 MB for Muse in recent releases, plus about 50 MB for the runtime。磁盘满时写 about 220 MB in recent releases。腾出至少 700 MB 后，把同一条命令再跑一次。已经核对通过的文件会留下。没有任何包被安装。" },
        { q: "提示这个文件夹拒绝写入", a: "当前账户写不了下载目录。换一个你能写入的文件夹，或在命令末尾加上 -Destination 并写上那个文件夹。本页不能绕过文件夹权限。" },
        { q: "红字 Repository must look like owner/name", a: "-Repository 后面要写成两段，中间只有一个斜杠，像本仓库这样。带空格、写成网址，或多出一截，都不是。脚本会停，还没下载，也没安装。要装这个镜像，再跑时不要带仓库名参数。" },
        { q: "红字 -ReleaseTag 后面不是发布名称", a: "标签要和 Release 页上的一样，例如 -ReleaseTag muse-app-6.33.100.0。带空格、斜杠或问号的不是标签。脚本会停，还没下载，也没安装。要装最新版就去掉 -ReleaseTag 再跑。" },
        { q: "红字 -ReleaseTag 并写 was not found", a: "名字是标签的样子，但这个仓库没有这一版。还没下载，也没安装。到 Release 页对一下标签，例如 -ReleaseTag muse-app-6.33.100.0，或去掉 -ReleaseTag 装最新版。红字是 does not mean the tag is missing 时，是网络、代理或 GitHub 限速，标签不一定不存在，过一会儿再跑同一条命令。" },
        { q: "红字 This PC is Windows build，并说 needs Windows build", a: "已发布的 Install-Muse.ps1（ScriptVersion 2026-12-20）会打出这句红字。这台电脑的内部版本低于这一版清单里的最低 Windows。退出码是 16。文件已经在文件夹里，但不会安装，电脑上原来的应用也不改。换一台达到那一行的电脑再跑。清单缺失、读不了，或没有可用的最低 Windows 时，退出码是 17，这一次没有拿来比较，同样不会安装。" },
        { q: "红字 This PC is 32-bit (x86)", a: "这台电脑是 32 位 Windows。这一份只有 x64 和 arm64，这里装不了。不写 -Architecture 也会停在这句。还没下载，也没安装。" },
        { q: "看退出码", a: "窗口最后是 Success: 时，进程退出码是 0。这包括装好、已经是同一版且 Status 为 Ok，以及 -VerifyOnly 核对通过。-WhatIf 只预览，退出码也是 0。红字停住时不是 0。现在这条命令下载的是已发布的 Install-Muse.ps1（ScriptVersion 2026-12-20）。红字停住时，这一份的进程退出码是下面这些数字，不是 1。参数写错时退出码仍是 1。这些数字是：10 是 32 位；11 是另一套架构；12 是地址不是 https 或仓库名不对；13 是标签不像发布名称；14 是另一个窗口占用这个文件夹；15 是找不到校验文件；16 是内部版本低于清单；17 是清单不能用来比较；18 不是这一份的退出码，认不出架构时已发布脚本会当成 x64 继续，仓库脚本才会停；20 是查标签连不上；21 是没有这个标签；22 是代理 407；23 是 GitHub 403 或 429；24 是查标签的其他状态；30 是下载中断；31 是字节数和清单不一致，或清单没写这一份的大小；32 是没有落成文件；33 是拒绝写入；34 是磁盘已满；35 是保存或建文件夹的其他失败；36 是空间不足 700 MB；37 是读不到文件清单；40 是校验行格式不对；41 是文件名带路径；42 是文件缺失、是 0 字节，或这个名字是文件夹；43 是 SHA-256 对不上，或校验清单和清单给同一份文件写下不同的哈希；44 是清单没有点名主包；45 是清单缺失、读不了，或没有可用的包名，所以分不出哪个是主包；50 是运行库没装上；51 是已有更新的版本；52 是主包没装上；53 是没登记到这个账户；54 是登记的不是这一份。参数写错时退出码是 1。认不出这台电脑是 x64 还是 arm64 时，这一份没有退出码 18。空的 PROCESSOR_ARCHITECTURE 会走到退出码 15，红字是 SHA256SUMS-windows.txt was not found。仓库脚本才会停在 processor architecture was not recognized，退出码才是 18。看红字仍以这一节为准。" },
        { q: "提示 This PC is x64, so -Architecture arm64 cannot be installed（或相反）", a: "你指定了另一套架构。去掉 -Architecture 再跑，脚本会按这台电脑自己选。" },
        { q: "最后一行 Nothing was installed. Run the same command again without -WhatIf.", a: "这是 -WhatIf 的预览，只打印会安装什么，没有安装。要装就去掉 -WhatIf 再跑。" },
        { q: "提示找不到 SHA256SUMS，或 Missing file", a: "清单点名的文件没有全部放在同一个文件夹。回到 Release，把主包、两个运行库、SHA256SUMS-windows.txt 和 release-manifest.json 重新下到同一个新文件夹，再运行脚本，不要加 -Online。" },
        { q: "红字 Invalid checksum line", a: "校验清单里有一行不是 64 位哈希、两个空格、一个文件名，这份清单不能用。在线安装会停在下载安装包之前，离线核对也会停，都不会安装。把同一条命令再跑一次。还是这一行，就重新下载 SHA256SUMS-windows.txt，放进同一个文件夹，不要加 -Online。" },
        { q: "红字 Checksum entry is not a plain file name", a: "校验清单里的文件名带了路径，不是这个文件夹里的一个文件名，这份清单不能用。在线安装会停在下载安装包之前，离线核对也会停，都不会下载、也不会安装。重新下载 SHA256SUMS-windows.txt，放进同一个文件夹，不要加 -Online。" },
        { q: "红字说校验清单没有点名主包", a: "已发布的 Install-Muse.ps1（ScriptVersion 2026-12-20）红字是 SHA256SUMS-windows.txt does not name a Facebook.Muse msixbundle。主包名字以 Facebook.Muse_ 开头，以 .msixbundle 结尾。这份清单不能用来安装。核对会停，不会安装。从 Release 页把 SHA256SUMS-windows.txt、release-manifest.json 和那个主包下到同一个文件夹，运行 Install-Muse.ps1 时不要加 -Online。" },
        { q: "红字 SHA-256 mismatch，或 Missing file listed 点出的名字和 Release 页不一样", a: "红字会点出文件名。先看这个文件夹里有没有这个原名，以及有没有多出一段，例如浏览器的 (1)，或安全软件加上的隔离标记。那不是这份文件。不要去关安全软件，也不要改执行策略。停在这里。从 Release 页把红字点名的那一份按原名重新下载到同一个文件夹，再跑同一条命令。对不上时脚本不会安装。" },
        { q: "提示 Could not download", a: "安装包下载中断。脚本已经重试过 6 次，每次都从头下，不会接着半截文件续传。同一条命令再跑一次。已经对得上的文件会写 keep，不会重下。同一段红字会点出 curl.exe 的退出码：exit 22 且上面有 407，是这台电脑的代理拒绝了这次下载；exit 22 且上面有 403 或 429，是 GitHub 拒绝或限速；exit 60 是 TLS 证书检查没通过。停在这里。不要关掉证书检查，也不要绕过这台网络的策略。exit 23 是磁盘写不下这一份。已发布的 Install-Muse.ps1（ScriptVersion 2026-12-20）会把 curl.exe 的 exit 23 写成磁盘已满。腾出 Muse 主包（近年大约 220 MB）和运行库的空间，再跑同一条命令。" },
        { q: "红字 Downloaded，并点出文件名，说字节数和 the release lists 不一样", a: "这一份下短了或下多了，没有安装。同一条命令再跑一次。已经对得上的文件会留下。" },
        { q: "红字说 Downloaded 的文件是 0 bytes，或清单没有列出大小", a: "已发布的 Install-Muse.ps1（ScriptVersion 2026-12-20）会因为 0 字节或清单没写大小而停在这句。这一份是空的，或这一版清单没写它有多大，所以不能安装。同一条命令再跑一次。还是这样，就到 Release 页面下完整文件，运行 Install-Muse.ps1 时不要加 -Online。0 字节的文件不要安装。" },
        { q: "红字 Download for，并点出文件名，说 did not produce a file", a: "已发布的 Install-Muse.ps1（ScriptVersion 2026-12-20）在 did not produce a file 后面写上没有安装、再跑同一条、已经对得上的文件会留下。这一份没有落成文件。没有安装。把同一条命令再跑一次。已经对得上的文件会留下。" },
        { q: "红字出现 [R] Run once 和 [V] Never run", a: "这是 Windows 在问要不要运行这一次网上的脚本。按 R 再回车，只放行这一次。不要去改执行策略，也不要关掉安全软件。按 V 会记住，下次不再问。本页不能替你关掉这道确认。" },
        { q: "浏览器把 .msixbundle 或 .ps1 标成已阻止，或 Windows 弹出 Windows protected your PC", a: "这是浏览器或 Windows 安全提示拦下了这份从网页来的文件。停在这里，不要安装，也不要去关安全软件。改用上面那一行命令。命令从本仓库的 GitHub Release 下载，安装包仍由 Microsoft Store 签名。" },
        { q: "复制按钮写着没复制上，或这一行被拆成两行", a: "按钮写「没复制上，请手动选中复制」时，这一行还在页面上，用鼠标拖过它，再按 Ctrl+C。聊天或浏览器把它拆成两行时，删掉中间那个换行，拼回一行再贴。贴进蓝色的 Windows PowerShell 或 PowerShell 7 都可以。不要改引号，也不要自己加空格。还是红字，就改用上面的手动下载，不要加 -Online。" },
        { q: "还没有 Downloading release files，红字停在 irm", a: "安装脚本这一步就没下下来，安装还没开始。检查网络后，把同一整行再贴一次。仍然停在这里，就改用上面的手动下载，不要加 -Online。" },
        { q: "提示 Could not read release-manifest.json", a: "这一版的文件清单没读到，没有安装。同一条命令再跑一次，或改用上面的手动下载，不要加 -Online。" },
        { q: "黄色提醒 No dependency packages for architecture", a: "核对已经通过，但这个文件夹里没有和这台电脑匹配的运行库（名字里要有 _x64_ 或 _arm64_）。这条黄字不是失败，脚本没有停，接着会装主包。只留下主包时，Windows 随后会说缺少组件。从 Release 页把对应的 .appx 下到同一个文件夹，再跑一次，不要加 -Online。" },
        { q: "红字停在 Installing dependency，并说运行库没有装上", a: "Muse 还没开始装，电脑上原来的应用也不改。管理员拦住时要管理员允许。否则同一条命令再跑一次。脚本看的是当前 Windows 账户能不能看见同架构、状态为 Ok 的运行库，不是整台电脑都没有。这个账户看不见时仍会写 Installing dependency，即使别的账户已经装过。2026-12-18 在已有的 x64 虚拟机上，整机运行库卸不掉（部署日志 0x80073D02 / DynamicDependenciesInUse）。那不是这一步的失败，也不要为此去删系统文件或改注册表。同架构、状态为 Ok、并且是同一版或更新的，才会跳过这一步。只有另一套架构，或状态不是 Ok，都会重新安装这一份。红字里有 HRESULT 0x80070005 或 PackagesInUseClosed 时，是 Muse 还开着，或 Windows 的部署服务正忙，不是缺组件。已发布的 Install-Muse.ps1（ScriptVersion 2026-12-20）会单独写出 PackagesInUseClosed，并把 Windows 的原句附在红字后面。关掉 Muse，等一会儿，再跑同一条命令。还不行就重启电脑后再跑同一条命令。不要关掉安全软件，也不要关掉证书检查。原始 HRESULT 留在红字里。" },
        { q: "红字停在 Installing Facebook.Muse，并说 Muse was not installed", a: "主包这一步没有装上，电脑上原来的 Muse 也不改。管理员拦住时要管理员允许。否则先把名字里带这台电脑架构的 .appx 装上，再跑同一条命令。红字里有 HRESULT 0x80070005 或 PackagesInUseClosed 时，是 Muse 还开着，或 Windows 的部署服务正忙。已发布的 Install-Muse.ps1（ScriptVersion 2026-12-20）会单独写出 PackagesInUseClosed，并把 Windows 的原句附在红字后面。关掉 Muse，等一会儿，再跑同一条命令。还不行就重启电脑后再跑同一条命令。不要关掉安全软件，也不要关掉证书检查。原始 HRESULT 留在红字里。" },
        { q: "提示管理员阻止，或这是公司、学校电脑", a: "需要这台电脑的管理员允许。本页不能绕过公司或学校的限制。" },
        { q: "提示 Muse was not registered for this account", a: "安装没有登记到当前这个 Windows 账户。用同一个账户再跑一次。如果 Windows 说被管理员拦住，需要管理员允许。本页不能绕过这个限制。" },
        { q: "红字 Muse 较高版本 is already installed，并说不会用旧版本替换", a: "这台电脑上的 Muse 比这一份新。退出码是 51。现在这条命令下载的是已发布的 Install-Muse.ps1（ScriptVersion 2026-12-20）。红字停住时，这一份的进程退出码是 51。红字没有 -ReleaseTag 时，想装最新版就不要加 -ReleaseTag，已安装的版本不会被改掉。红字里有 -ReleaseTag 和那个旧标签时，先只卸当前账户里的 Muse，再把带同一个 -ReleaseTag 的那一行再跑一次。" },
        { q: "红字 is registered for this account, not，并说不是这一份登记上的", a: "这个账户上登记的 Muse 版本，和这个文件夹里的安装包不是同一个。电脑上原来的应用不改。去掉 -ReleaseTag，再跑一次，装最新一版。" },
        { q: "窗口打开了，里面却是白的", a: "这种情况多见于只有虚拟显卡的虚拟机。同一份已经装好的包，在普通电脑上会显示欢迎页。" }
      ],
      helpStuck: "上面这些对不上、窗口停住，或红字不在上面时：打开本仓库的 Bug report。这一步直接打开安装失败表单，不用再选模板。写上这一版的版本号（例如 muse-app-6.33.100.0）、窗口退出码、红字原句、Windows 版本，以及这台电脑是 x64 还是 arm64。不要贴账号、密码、令牌、聊天记录，也不要贴用户文件夹的完整路径。登录、账号和订阅问题不在这里处理。这里不承诺回复时间。",
      infoTitle: "安装包信息",
      factId: "包标识",
      factArchLabel: "架构",
      factArch: "主包是 neutral，里面同时有 x64 和 arm64。ARM 电脑另装名字里带 arm64 的运行库。",
      factOsLabel: "系统要求",
      factOs: "64 位 Windows 10 / Windows 11。最低内部版本看这一版清单，近年是 19041",
      factDep: "依赖",
      factSrcLabel: "来源",
      factSrc: "Microsoft Store（原样镜像）",
      stepsTitle: "第一次安装，照着做",
      verifyTitle: "如何验证",
      verifyNote: "上面的 <主包文件名> 不是文件名。读到这一版后会换成主包全名；还没读到时，到 Release 的 Assets 复制以 Facebook.Muse 开头、以 .msixbundle 结尾的那一个，整段换掉，不要用星号。同一文件夹里若还有旧包，星号会把旧包一起算进去。Get-FileHash 先打表头，下一行的 Hash 要和 SHA256SUMS-windows.txt 里该文件名那一行的 64 位哈希相同，大小写不同仍算相同，不同就不要安装。不要只看第二条命令的默认表。默认表的列是指纹、Status 和 Path。加上 Format-List 后，Status 应为 Valid，StatusMessage 应为 Signature verified.，SignerCertificate 的 Issuer 以 CN=Microsoft Marketplace CA 开头，并且要有 TimeStamperCertificate。Issuer 里的 Not After 早于今天，只说明叶子证书过期；有时间戳且 Status 仍是 Valid 时，签名仍然有效。不要关掉证书检查。这只说明这份安装包仍是商店签过的，不说明本仓库的安装脚本也有这份签名。本项目不修改官方安装包，也不绕过账号、地区或组织策略限制。脚本源码在本仓库的 scripts/install-windows.ps1，Release 里的 Install-Muse.ps1 是同一次发布带上的那一份。",
      noticeLabel: "声明：",
      notice: "本项目与 Meta、Microsoft 无关联，仅提供公开可下载的官方安装包镜像。Muse 的账号、服务地区与功能可用性由 Meta 官方决定；若你的地区可直接使用 Microsoft Store，请优先使用官方商店。",
      footer: "Muse App Mirror · 代码以 MIT 许可开源，安装包版权归其各自权利人所有。",
      sitemap: "站点地图",
      official: "Muse 官网",
      version: "版本 ",
      published: "发布于 ",
      downloadLabel: "下载 Muse ",
      downloadSuffix: " 安装包",
      noBundle: "这一版的 Release 里没有 .msixbundle 主包，按钮打不开安装包。请点「查看 Release 页面」看 Assets。",
      emptyBundle: "这一版的主包是 0 字节，按钮没有链接，不会下载。到 Release 页面看 Assets，不要安装 0 字节的文件。",
      emptyAsset: "0 字节，未提供下载",
      fileListCleared: "版本号没读到，这一版的依赖和校验链接已清掉。",
      noDeps: "此 Release 未附带依赖包",
      checksum: "SHA-256 校验和",
      ready: "已找到 ",
      readyMid: "：安装包与 ",
      readyEnd: " 个发布文件已就绪。",
      noRepo: "尚未配置 GitHub 仓库。请在 web/config.js 中填写 repo（例如 \"yourname/muse-app-mirror\"），或通过 GitHub Pages 访问本页面。",
      fetchFail: "读取最新 Release 失败：",
      fetchFailMid: "。请打开 ",
      openReleases: "最新 Release 页面",
      fetchFailEnd: "，在 Assets 里下载名字以 Facebook.Muse 开头、以 .msixbundle 结尾的主包。展开 Assets 后主包在最上面。不要下 Install-Muse.ps1 或 release-notes.md 当安装包。",
      locale: "zh-CN"
    },
    en: {
      repo: "GitHub repo",
      navInstall: "Install",
      navVerify: "Verify",
      navFaq: "FAQ",
      navStore: "Microsoft Store",
      badge: "Unofficial open-source mirror",
      theme: "Dark",
      themeOn: "Light",
      themeLabel: "Switch to dark",
      themeLabelOn: "Switch to light",
      feat1: "Official package",
      feat2: "SHA-256",
      feat3: "New releases only",
      checkedLabel: "Last successful probe: ",
      checkedMissing: "The last successful probe time did not load. The published time above is this Release, not a probe time.",
      feat4: "One command",
      card1t: "Unchanged bytes",
      card1b: "The installer is the Microsoft Store package as published. The signature stays intact.",
      card2t: "SHA-256 you can check",
      card2b: "Every file has a published SHA-256. If it does not match, do not install.",
      card3t: "Follows new versions",
      card3b: "The catalog is checked on a nominal hourly schedule. A GitHub scheduled run can arrive late or be dropped. That is not a promise to publish within a set number of hours. A merge to main also probes. The probe time on the version line is the last successful probe, not a promise that the next slot ran. A release is published only when the package is new.",
      card4t: "One command",
      card4b: "Paste one line in PowerShell. It checks the files, installs the runtime, then installs Muse.",
      hashLabel: "Main package file name",
      hashWaiting: "The main package file name appears after the Release loads. SHA-256 is in the checksum file below, one line per file.",
      verifyPlaceholder: "<package file name>.msixbundle",
      title: "Muse for Windows\ndirect download",
      phoneNote: "This page installs only on a Windows PC. A phone or tablet can open it, but cannot install it. Send the link to the PC, then open it there.",
      lead: "Mirrors the official Microsoft Store package unchanged, keeps the original signature, and offers a direct .msixbundle, dependency packages, SHA-256 checksums, and a machine-readable manifest.",
      downloadTitle: "Latest version",
      releasePage: "View the Release",
      loading: "The version is not loaded yet. Reading the GitHub Release. Until it loads, this is not a version.",
      loadingFailed: "The version did not load, so this is not that version's file list yet. The button above still opens the latest Release, and the install command is still on this page.",
      downloadPending: "Reading this version",
      pendingMeta: "This button waits for the version, then becomes this version's package link. To see the files first, use View the Release page below.",
      downloadWaiting: "Download the Muse package",
      waitingMeta: "Without a script, this button opens the latest Release. With a script, it becomes the direct link for this version's main package.",
      neutralNote: "neutral in the file name is not a third kind of PC. This one main package contains both x64 and arm64. A normal PC also installs the runtime below whose name contains x64. An ARM PC uses the one whose name contains arm64. The one-line command picks that from this PC. You do not name the architecture yourself.",
      missingBundleMeta: "This version has no main package, so this button does not download. Use View the Release below.",
      missingDownloadMeta: "This version's main package has no https download address, so this button does not download. Use View the Release below.",
      missingDownload: "This version's main package has no https download address, so the button has no link and does not download. Open the Release page and look at Assets.",
      depLabel: "Dependencies:",
      verifyLabel: "Checksums and script:",
      commandLabel: "One-line install (Windows PowerShell)",
      copy: "Copy",
      copyCommandLabel: "Copy the install command",
      copyNameLabel: "Copy the main package file name",
      copied: "Copied",
      copyFailed: "Not copied. Select the text and copy it yourself.",
      skip: "Skip to main content",
      featureRowLabel: "Highlights",
      featureCardsLabel: "What this page does",
      installInfoLabel: "Package details",
      noticeAriaLabel: "Disclaimer",
      downloadBusy: "Opening the download…",
      downloadFail: "The download is not ready yet. Open View the Release, then in Assets download the file whose name starts with Facebook.Muse and ends in .msixbundle. The button on this page has no link yet.",
      commandNote: "Copy the whole line above, paste it into the blue Windows PowerShell window, and press Enter. That line downloads Install-Muse.ps1 from this repository's GitHub Release, not from the Store. The script then downloads the packages from that same Release and checks each file against SHA256SUMS-windows.txt. A mismatch does not install. Files go in MuseAppMirror inside your user folder. The packages themselves stay signed by the Microsoft Store. The issuer is Microsoft Marketplace CA, and the status should be Valid. This repository's script does not carry that signature. The green line Muse <version> is installed for this account (Status Ok). Launch it from the Start menu. means it finished, and the next line starts with Success:. This is an unofficial mirror and it does not modify the official package. If you do not want to run the script, use the manual download below. The order is the same: check the files, install the runtime, then install the main package.",
      guideTitle: "First install, step by step",
      guideOnlineTitle: "Recommended: one command",
      guideOfflineTitle: "Or: download the files yourself",
      stepsOnline: [
        "Press the Windows key, type PowerShell, and open the blue icon named Windows PowerShell. Do not open ISE, and do not choose Run as administrator. This package needs 64-bit Windows 10 or Windows 11. 32-bit Windows cannot install it. The minimum build is the Minimum Windows line in this package's manifest. Recent packages say 19041. The command on this page downloads the published Install-Muse.ps1 (ScriptVersion 2026-12-20). Below that line, the script stops with exit code 16. The files are already in the folder, and nothing is installed. If the manifest is missing, unreadable, or has no usable minimum Windows version, the exit code is 17 and this run did not compare the build.",
        "Click the blue window so you see a prompt that starts with PS and ends with >. Click Copy above, press Ctrl+V in the window, then press Enter. If red text shows [R] Run once and [V] Never run, press R and then Enter. That prompt is from Windows. Do not change the execution policy, and do not turn security software off.",
        "Leave the window open. Recent Muse packages are about 220 MB and are saved in MuseAppMirror inside your user folder. The number next to this version's package on the download page is this version's size. You first see Downloading release files from Happiness-J/muse-app-mirror (latest).... The next line is This step saves the checksum list, then each package. A finished file that already matches is kept. That line means it saves the checksum list first, then each package, and keeps a file that already matches. After download and a file name, the next line is Still working on and the file name. It says a slow connection can sit there for several minutes. That is not stuck, and nothing is installed yet. The progress underneath moves forward while the download continues. When the other architecture's runtime is not already in that folder, it first prints skip and this PC is. That is not a failure, and that file is not downloaded. A file already in the folder that does not match prints replace and the file name, then downloads again. That step ends with the green line Downloaded packages for release latest. Next: checksums. If red text stops the script, use Common errors below.",
        "The next line is Verifying package checksums.... Each downloaded file gets one OK. The other architecture's runtime prints skip, and that is not a failure. If a line is not OK, it stops there and does not install. Use Common errors below. Then a yellow warning says This is an unofficial mirror. Muse accounts, features and service availability are controlled by Meta. It prints Installing dependency ... when this PC has no same-architecture runtime with Status Ok, or the installed copy is older, then Windows may ask you to confirm. This is the runtime Muse needs, not Muse itself. That line is the runtime, not Muse. Allow the prompt if Windows shows one. Only the same architecture, with Status Ok, and the same version or a newer one, prints <runtime name> <version> (x64 or arm64, matching this PC) is already installed. Skipping that runtime. A newer runtime of the other architecture does not count. A copy whose Status is not Ok is installed again. Only then does it print Installing Facebook.Muse_... and start installing Muse.",
        "The green line is Muse <version> is installed for this account (Status Ok). Launch it from the Start menu., and the next line starts with Success:. Then press the Windows key, type Muse, and press Enter. The first launch stops on a welcome page. Sign in with your own Meta account. A failed sign-in, a region limit, a white window, or Muse missing from the Start menu is the official app or this Windows install. This mirror cannot change that, and it cannot bypass it."
      ],
      stepsOffline: [
        "Open View the Release on this page. In Assets, download these files into one new folder: the main package whose name starts with Facebook.Muse and ends in .msixbundle; both Windows App Runtime files (one name contains x64, the other arm64); SHA256SUMS-windows.txt; release-manifest.json; Install-Muse.ps1. You do not need release-notes.md. If the browser saved the script as Install-Muse (1).ps1, rename it back to Install-Muse.ps1. Do not download only the main package.",
        "Open that new folder, click the address bar at the top, type powershell, and press Enter. In the blue window, paste the whole line below and press Enter. Do not add -Online at the end.",
        "The script checks every file first. If one does not match, it stops, prints that file name, and does not install. The published Install-Muse.ps1 (ScriptVersion 2026-12-20) reads release-manifest.json. A folder without it stops the script. The red text names that file, and nothing is installed. After the check, it installs only the runtime that matches this PC, then Muse.",
        "To click instead of using the script, double-click the .appx whose name contains x64 (arm64 on an ARM PC), then double-click the .msixbundle. Windows refuses the main package if you double-click only that. Double-clicking Install-Muse.ps1 does not start the install. The window flashes closed, or the file opens in Notepad. Use the line above."
      ],
      doneTitle: "How to tell it installed",
      done: "One success prints one green line. A new install, or an install after this account's Muse was removed, prints Muse <version> is installed for this account (Status Ok). Launch it from the Start menu., and the next line starts with Success:. When this same version is already installed with Status Ok, that green line is instead Muse <version> is already installed (Status Ok). Nothing changed., and the next line also starts with Success:. It does not also print is installed. Those two lines do not appear together. A registered copy whose Status is not Ok is installed again. The Windows key finds Muse and it opens. In the same window, Get-AppxPackage Facebook.Muse shows Status Ok. If you only ran -VerifyOnly, the next line is Success: the files in this folder match this release. Nothing was installed. That means the files match, and Muse is not installed yet. The install applies only to the Windows account you just used. To use it from another Windows account, run the same command again in a window signed in as that account. Run as administrator still registers Muse only for the account that opened that window, not for every account.",
      upgradeTitle: "Already installed: a newer version, or removing it",
      upgrade: [
        "This page does not update Muse in the background, and it does not leave a scheduled task on your PC. The line above is the latest version only after it shows a numeric version (for example 6.33.100.0). Still reading, or a line that says it did not load, is not a version yet. The file name under the main button starts with Facebook.Muse_ and that same number only for this version's package. There is a newer version only when that number is higher than the one in the Start menu. To remove it, use How to uninstall under Common errors below.",
        "To switch to the latest version, paste the same whole line again and do not add -ReleaseTag. Files that already match stay, then the latest version is installed. The Start menu version changes. Older Releases stay in this repository. Open Assets on those older tags and the Muse package is the first file there too. Some older notes say to download only four files. Following that stops the script when a file named by the checksum list is not in that folder, and nothing is installed. The published Install-Muse.ps1 (ScriptVersion 2026-12-20) reads release-manifest.json for an offline install. An older tag also needs that file. SHA256SUMS-windows.txt alone is not enough. You do not need release-notes.md. To install an older one, remove Muse for this account first, then add -ReleaseTag and that older tag at the end of the same line (for example -ReleaseTag muse-app-6.31.0.0). If this PC already has a newer Muse, the script stops with exit code 51 and says it will not replace it with an older version. The command on this page downloads the published Install-Muse.ps1 (ScriptVersion 2026-12-20). When red text stops that copy, the process exit code is 51. When the red text has no -ReleaseTag, the installed copy is left as it is. When the red text includes -ReleaseTag and that older tag, remove Muse for this account only, then run the same line again with that same -ReleaseTag.",
        "Run it again on the same version with Status Ok and the green line is Muse <version> is already installed (Status Ok). Nothing changed. The next line also starts with Success:. That is success. Do not install again. A registered copy whose Status is not Ok is installed again. Run only one window for the same folder at a time. A second window stops and says Another install is already using this folder. That window did not download or install anything. Wait until the first window finishes, then run the same command again.",
        "To remove it, open How to uninstall under Common errors below. The uninstall command is in that entry."
      ],
      errorsTitle: "Common errors",
      errors: [
        { id: "faq-uninstall", q: "How to uninstall", a: "To remove Muse for this Windows account only, paste Get-AppxPackage Facebook.Muse | Remove-AppxPackage in the same window and press Enter. Do not remove Windows App Runtime. Other apps use it. This removes the app for this account. Other Windows accounts are left as they are. The MuseAppMirror packages in your user folder stay. An online install leaves the Muse package and this PC's runtime. Recent Muse packages are about 220 MB, and one runtime is about 50 MB, so the two together are about 270 MB. The number next to this version's package on the download page is this version's size. After Muse is installed, you can delete the whole MuseAppMirror folder. Muse in the Start menu stays. The next online install downloads the files again. A stopped download leaves its partial file in the Windows temp folder, not in MuseAppMirror. The script deletes that partial file when it fails, and it does not resume it." },
        { pair: "提示磁盘空间不够，或 Not enough free disk space", q: "It says Not enough free disk space", a: "The published Install-Muse.ps1 (ScriptVersion 2026-12-20) says about 220 MB for Muse in recent releases, plus about 50 MB for the runtime, when there is not enough free space. When the disk is full it says about 220 MB in recent releases. Free at least 700 MB, then run the same command again. Files that already matched stay. Nothing was installed." },
        { q: "It says this folder refused the write", a: "This account cannot write the download folder. Use a folder you can write, or add -Destination and name that folder. This page cannot bypass folder permissions." },
        { q: "Red text says Repository must look like owner/name", a: "-Repository has to be two pieces with one slash between them, as this repository is. A space, a web address, or an extra piece is not that form. The script stops. Nothing was downloaded and nothing was installed. To install this mirror, run the same command again and leave the repository parameter off." },
        { q: "Red text says -ReleaseTag is not a release name", a: "The tag has to match the Release page, for example -ReleaseTag muse-app-6.33.100.0. A space, slash, or question mark is not a tag. The script stops. Nothing was downloaded and nothing was installed. To install the latest, run the same command again without -ReleaseTag." },
        { q: "Red text says -ReleaseTag and was not found", a: "The name is allowed, but this repository has no release with that tag. Nothing was downloaded and nothing was installed. Use the tag from the Release page, for example -ReleaseTag muse-app-6.33.100.0, or run the same command again without -ReleaseTag. Red text that says does not mean the tag is missing is the network, a proxy, or a GitHub limit. The tag may still exist. Wait, then run the same command again." },
        { q: "Red text says This PC is Windows build and needs Windows build", a: "The published Install-Muse.ps1 (ScriptVersion 2026-12-20) prints this red text. This PC's Windows build is older than the minimum Windows version in this package's manifest. The exit code is 16. The files are already in the folder, nothing is installed, and apps already on this PC stay as they are. Use a PC that meets that line, then run the same command again. If the manifest is missing, unreadable, or has no usable minimum Windows version, the exit code is 17, this run did not compare the build, and nothing is installed." },
        { q: "Red text This PC is 32-bit (x86)", a: "This PC is 32-bit Windows. This package only has x64 and arm64, so it cannot be installed here. Leaving off -Architecture stops on this same line. Nothing was downloaded and nothing was installed." },
        { q: "Red text processor architecture was not recognized", a: "The script could not tell whether this PC is x64 or arm64. This package only has those two, so an unrecognized PC is not installed. Leaving off -Architecture stops on this same line. Nothing was downloaded and nothing was installed. The exit code is 18." },
        { q: "Read the exit code", a: "When the window ends with Success:, the process exit code is 0. That includes a finished install, the same version already installed with Status Ok, and a -VerifyOnly check that passed. -WhatIf only previews, and its exit code is also 0. When red text stops the script, the code is not 0. The command on this page downloads the published Install-Muse.ps1 (ScriptVersion 2026-12-20). When red text stops that copy, the process exit code is one of the numbers below, not 1. A bad parameter is still 1. The numbers are: 10 is 32-bit Windows; 11 is the other architecture; 12 is a URL that is not https or a repository name that is not owner/name; 13 is a tag that is not a release name; 14 is another window using this folder; 15 is the checksum file was not found; 16 is this PC's build is below the manifest; 17 is the manifest could not be compared; 18 is not an exit code of this copy; an unrecognized architecture is treated as x64 and the script continues, and only the repository script stops; 20 is the tag check could not reach GitHub; 21 is no such tag; 22 is proxy HTTP 407; 23 is GitHub HTTP 403 or 429; 24 is another HTTP status for the tag check; 30 is a download that stopped; 31 is a byte count that does not match, or the manifest lists no size; 32 is a download that did not land as a file; 33 is a folder that refused the write; 34 is a full disk; 35 is another save or folder failure; 36 is less than 700 MB free; 37 is the file list could not be read; 40 is a checksum line in the wrong shape; 41 is a checksum name with a path; 42 is a missing file, that file is 0 bytes, or that name is a folder; 43 is a SHA-256 mismatch, or the checksum list and release-manifest.json give different hashes for the same file; 44 is a checksum list that does not name the main package; 45 is the manifest is missing, unreadable, or has no usable package name, so this script cannot tell which file is the main package; 50 is the runtime was not installed; 51 is a newer Muse already installed; 52 is the main package was not installed; 53 is not registered for this account; 54 is the registered copy is not this package. A bad parameter exits 1 from PowerShell. This copy has no exit code 18 when it cannot tell x64 from arm64. An empty PROCESSOR_ARCHITECTURE continues and reaches exit code 15, and the red text is SHA256SUMS-windows.txt was not found. Only the repository script stops on processor architecture was not recognized, and only then is the exit code 18. Follow the red text in this section." },
        { q: "It says This PC is x64, so -Architecture arm64 cannot be installed (or the reverse)", a: "You named the other architecture. Run the command again without -Architecture. The script picks from this PC." },
        { q: "The last line is Nothing was installed. Run the same command again without -WhatIf.", a: "That was a -WhatIf preview. It only printed what would be installed. Nothing was installed. Run the same command again without -WhatIf." },
        { q: "SHA256SUMS was not found, or it says Missing file", a: "A file named by the checksum list is not in the same folder. From the Release, download the main package, both runtimes, SHA256SUMS-windows.txt, and release-manifest.json into one new folder, then run the script again and do not add -Online." },
        { q: "Red text Invalid checksum line", a: "One line in the checksum list is not a 64-character hash, two spaces, and one file name, so this list cannot be used. An online install stops before the packages download. An offline check stops too. Nothing is installed. Run the same command again. If the same line comes back, download SHA256SUMS-windows.txt into the same folder and do not add -Online." },
        { q: "Red text Checksum entry is not a plain file name", a: "A file name in the checksum list includes a path, instead of naming one file in this folder, so this list cannot be used. An online install stops before the packages download. An offline check stops too. Nothing is downloaded and nothing is installed. Download SHA256SUMS-windows.txt into the same folder and do not add -Online." },
        { q: "Red text says the checksum list does not name the main package", a: "The published Install-Muse.ps1 (ScriptVersion 2026-12-20) says SHA256SUMS-windows.txt does not name a Facebook.Muse msixbundle. The main package name starts with Facebook.Muse_ and ends with .msixbundle. This list cannot be used to install. The check stops and nothing is installed. Download SHA256SUMS-windows.txt, release-manifest.json, and that main package into the same folder and do not add -Online." },
        { q: "Red text says SHA-256 mismatch, or Missing file listed names a file that is not the name on the Release page", a: "The red text names the file. Look in this folder for that original name, and for an extra piece such as the browser's (1) or a mark added when security software held the file aside. That is not this file. Do not turn security software off, and do not change the execution policy. Stop there. Download the file named in the red text again from the Release page, under its original name, into the same folder, then run the same command again. The script does not install when the check fails." },
        { q: "It says Could not download", a: "A package download stopped. The script already tried 6 times, and each try starts over. It does not resume a partial file. Run the same command again. A file that already matches is marked keep and is not downloaded again. The same red text names the curl.exe exit code: exit 22 with 407 above it means this PC's proxy refused the download; exit 22 with 403 or 429 above it means GitHub refused or limited it; exit 60 means the TLS certificate check failed. Stop there. Do not turn certificate checking off, and do not bypass this network's policy. Exit 23 means the download could not be written because the disk is full. The published Install-Muse.ps1 (ScriptVersion 2026-12-20) describes curl.exe exit 23 as a full disk. Free space for the Muse package (about 220 MB in recent releases) and its runtime, then run the same command again." },
        { q: "Red text says Downloaded and a file name, then says the byte count is not what the release lists", a: "That file is shorter or longer than this release, and nothing was installed. Run the same command again. Files that already match stay." },
        { q: "Red text says a downloaded file is 0 bytes, or the manifest does not list a size", a: "The published Install-Muse.ps1 (ScriptVersion 2026-12-20) stops on a 0-byte file or a missing size with this sentence. That file is empty, or this release's manifest does not say how big it is, so it cannot be installed. Run the same command again. If it stays that way, download the complete files from the Release page and run Install-Muse.ps1 without -Online. Do not install a 0-byte file." },
        { q: "Red text says Download for and a file name, then says did not produce a file", a: "The published Install-Muse.ps1 (ScriptVersion 2026-12-20) adds, after did not produce a file, that nothing was installed, to run the same command again, and that matching files stay. That file was not saved. Nothing was installed. Run the same command again. Matching files stay." },
        { q: "Red text shows [R] Run once and [V] Never run", a: "Windows is asking whether to run this internet script once. Press R and then Enter. That allows this one time. Do not change the execution policy, and do not turn security software off. Pressing V remembers the choice and skips the question later. This page cannot turn that prompt off for you." },
        { q: "The browser marks .msixbundle or .ps1 as blocked, or Windows says Windows protected your PC", a: "The browser or Windows security stopped this file from the web. Stop there. Do not install it, and do not turn security software off. Use the one-line command above instead. That command downloads from this repository's GitHub Release, and the package is still signed by the Microsoft Store." },
        { q: "The copy button says it was not copied, or the line was split in two", a: "When the button says Not copied. Select the text and copy it yourself., the line is still on the page. Drag across it and press Ctrl+C. If a chat app or the browser split it into two lines, delete that line break and paste it as one line. Windows PowerShell and PowerShell 7 both accept that one line. Do not change the quotes, and do not add spaces. If the window is still red, use the manual download above and do not add -Online." },
        { q: "Red text stops on irm before Downloading release files", a: "The install script itself was not downloaded, so the install has not started. Check the network and paste the same line again. If it still stops there, use the manual download above and do not add -Online." },
        { q: "It says Could not read release-manifest.json", a: "The file list for this release was not read, and nothing was installed. Run the same command again, or use the manual download above and do not add -Online." },
        { q: "A yellow warning says No dependency packages for architecture", a: "The check already passed, but this folder has no runtime whose name matches this PC (_x64_ or _arm64_). That yellow line is not a failure, and the script does not stop: it continues and installs the main package. If only the main package is left, Windows later says a component is missing. Download that .appx from the Release into the same folder, then run the command again and do not add -Online." },
        { q: "Red text stops on Installing dependency and says the runtime was not installed", a: "Muse was not installed either, and the apps already on this PC stay as they are. If an administrator blocked it, an administrator has to allow it. Otherwise run the same command again. The script looks at whether this Windows account can see a same-architecture runtime with Status Ok. That is not the same as this whole PC having no runtime. It still prints Installing dependency when this account cannot see one, even if another account already has it. On 2026-12-18 the existing x64 virtual machine could not remove the machine-wide runtime (deployment log 0x80073D02 / DynamicDependenciesInUse). That is not a failure of this step. Do not delete system files or edit the registry to force it. The script skips this step only for the same architecture, with Status Ok, at the same version or a newer one. Only the other architecture, or a Status other than Ok, installs this copy again. When the red text includes HRESULT 0x80070005 or PackagesInUseClosed, Muse is still open, or the Windows deployment service is busy. That is not a missing component. The published Install-Muse.ps1 (ScriptVersion 2026-12-20) names PackagesInUseClosed by itself and appends Windows' own sentence. Close Muse, wait a moment, and run the same command again. If it still fails, restart this PC and run the same command again. Do not turn security software off, and do not turn certificate checking off. The original HRESULT stays in the red text." },
        { q: "Red text stops on Installing Facebook.Muse and says Muse was not installed", a: "The main package was not installed in this step, and the Muse already on this PC stays as it is. If an administrator blocked it, an administrator has to allow it. Otherwise install the .appx whose name matches this PC, then run the same command again. When the red text includes HRESULT 0x80070005 or PackagesInUseClosed, Muse is still open, or the Windows deployment service is busy. The published Install-Muse.ps1 (ScriptVersion 2026-12-20) names PackagesInUseClosed by itself and appends Windows' own sentence. Close Muse, wait a moment, and run the same command again. If it still fails, restart this PC and run the same command again. Do not turn security software off, and do not turn certificate checking off. The original HRESULT stays in the red text." },
        { q: "Windows says an administrator blocked it", a: "A work or school PC needs an administrator to allow the install. This page cannot bypass that." },
        { q: "It says Muse was not registered for this account", a: "The install did not register Muse for this Windows account. Run the command again from that same account. If an administrator blocked it, an administrator has to allow it. This page cannot bypass that." },
        { q: "It says Muse <newer version> is already installed and will not replace it with an older one", a: "This PC already has a newer Muse than this package. The exit code is 51. The command on this page downloads the published Install-Muse.ps1 (ScriptVersion 2026-12-20). When red text stops that copy, the process exit code is 51. When the red text has no -ReleaseTag, do not add -ReleaseTag to install the latest, and the installed copy is left as it is. When the red text includes -ReleaseTag and that older tag, remove Muse for this account only, then run the same line again with that same -ReleaseTag." },
        { q: "It says is registered for this account, not the package in this folder", a: "The Muse version registered for this account is not the package in this folder. Apps already on this PC stay as they are. Run the command again without -ReleaseTag to install the latest release." },
        { q: "The window opens, but the inside stays white", a: "That showed up on a virtual machine with only a basic virtual display. On a normal PC the same installed package shows the welcome page." }
      ],
      helpStuck: "If none of the notes above match, the window stays still, or the red text is not listed: open this repository's Bug report. That opens the install-failure form directly. There is no template list to choose from. Include this release version (for example muse-app-6.33.100.0), the window exit code, the red text as printed, the Windows version, and whether this PC is x64 or arm64. Do not include an account, a password, a token, chat history, or the full path of your user folder. Sign-in, account, and subscription questions are not handled here. This page does not promise a reply time.",
      infoTitle: "Package",
      factId: "Identity",
      factArchLabel: "Architecture",
      factArch: "The main package is neutral and contains both x64 and arm64. An ARM PC also installs the runtime whose name contains arm64.",
      factOsLabel: "Requires",
      factOs: "64-bit Windows 10 / Windows 11. The minimum build is this package's manifest; recent packages say 19041",
      factDep: "Dependency",
      factSrcLabel: "Source",
      factSrc: "Microsoft Store (unmodified mirror)",
      stepsTitle: "First install, step by step",
      verifyTitle: "Verify",
      verifyNote: "The <package file name> above is not a file name. After this version loads, it becomes the full package name. Before that, copy the Assets name that starts with Facebook.Muse and ends in .msixbundle, replace the whole placeholder. Do not use a star. A star also includes an older package in the same folder. Get-FileHash prints a header, then a Hash. That Hash has to match the 64-character hash on that file's line in SHA256SUMS-windows.txt. Different case still matches. If it does not, do not install. Do not read the second command's default table. Its columns are the thumbprint, Status, and Path. With Format-List, Status must be Valid, StatusMessage must be Signature verified., the SignerCertificate Issuer must start with CN=Microsoft Marketplace CA, and TimeStamperCertificate must be present. A Not After date before today only means the leaf certificate expired. With a timestamp and Status still Valid, the signature is still good. Do not turn certificate checks off. That only says this package is still the one the Store signed. It does not say this repository's install script carries that signature. This project does not modify the official package and does not bypass account, region, or organization policy. The script source is scripts/install-windows.ps1 in this repository. Install-Muse.ps1 on the Release is the copy published with that release.",
      noticeLabel: "Notice:",
      notice: "Not affiliated with Meta or Microsoft. This page only mirrors a publicly downloadable official installer. Muse accounts, regions, and features are decided by Meta. If the Microsoft Store works where you are, use the Store.",
      footer: "Muse App Mirror · code is MIT; installer copyrights stay with their owners.",
      sitemap: "Sitemap",
      official: "Muse website",
      version: "Version ",
      published: "Published ",
      downloadLabel: "Download Muse ",
      downloadSuffix: " package",
      noBundle: "This Release has no .msixbundle main package, so the button does not open an installer. Use View the Release and look at Assets.",
      emptyBundle: "This version's main package is 0 bytes, so the button has no link and does not download. Open the Release page and look at Assets. Do not install a 0-byte file.",
      emptyAsset: "0 bytes, no download",
      fileListCleared: "The version did not load, so this version's dependency and checksum links were cleared.",
      noDeps: "This Release has no dependency packages",
      checksum: "SHA-256 checksums",
      ready: "Found ",
      readyMid: ": the package and ",
      readyEnd: " release files are ready.",
      noRepo: "No GitHub repository is configured. Set repo in web/config.js (for example \"yourname/muse-app-mirror\"), or open this page on GitHub Pages.",
      fetchFail: "Could not read the latest Release: ",
      fetchFailMid: ". Open ",
      openReleases: "the latest Release page",
      fetchFailEnd: ", then in Assets download the main package whose name starts with Facebook.Muse and ends in .msixbundle. Open Assets and the main package is the first file. Do not download Install-Muse.ps1 or release-notes.md as the installer.",
      locale: "en-US"
    }
  };

  function t() {
    return copy[lang] || copy.zh;
  }

  function textOf(id, value) {
    var element = byId(id);
    if (element) element.textContent = value;
  }

  function inferRepo() {
    if (typeof config.repo === "string" && config.repo.trim()) {
      return config.repo.trim();
    }
    var host = window.location.hostname || "";
    if (host.endsWith(".github.io")) {
      var owner = host.slice(0, -".github.io".length);
      var segments = window.location.pathname.split("/").filter(Boolean);
      if (segments.length > 0) {
        return owner + "/" + segments[0];
      }
    }
    return "";
  }

  function byId(id) {
    return document.getElementById(id);
  }

  function setStatus(message, kind) {
    var element = byId("status");
    if (!element) return;
    element.textContent = message;
    element.className = "status" + (kind ? " " + kind : "");
  }

  function formatBytes(bytes) {
    if (bytes === 0) return "0 B";
    if (typeof bytes !== "number" || !isFinite(bytes) || bytes < 0) return "";
    var units = ["B", "KB", "MB", "GB"];
    var value = bytes;
    var index = 0;
    while (value >= 1024 && index < units.length - 1) {
      value = value / 1024;
      index += 1;
    }
    return value.toFixed(index === 0 ? 0 : 1) + " " + units[index];
  }

  function formatDate(value) {
    if (!value) return "";
    var date = new Date(value);
    if (isNaN(date.getTime())) return value;
    return date.toLocaleString(t().locale, { dateStyle: "medium", timeStyle: "short", hourCycle: "h23" });
  }

  function createAssetLink(asset, label) {
    var link = document.createElement("a");
    link.className = "asset-link";
    link.href = asset.browser_download_url;
    link.target = "_blank";
    link.rel = "noreferrer";
    link.textContent = label || asset.name;
    return link;
  }

  function positiveSize(value) {
    return typeof value === "number" && isFinite(value) && value > 0;
  }

  function downloadUrl(value) {
    return typeof value === "string" && /^https:\/\//i.test(value) ? value : "";
  }

  function blockMainDownload(mainButton, mainLabel, mainMeta, note) {
    mainButton.href = "#";
    mainButton.classList.remove("is-pending", "is-busy");
    mainButton.classList.add("disabled");
    mainButton.removeAttribute("aria-busy");
    mainButton.setAttribute("aria-disabled", "true");
    mainButton.removeAttribute("target");
    mainLabel.textContent = t().downloadWaiting;
    mainMeta.textContent = note;
  }

  function placeholderVerifyCommand(node) {
    node.textContent = "";
    node.appendChild(document.createTextNode("Get-FileHash -Algorithm SHA256 -LiteralPath .\\"));
    node.appendChild(document.createTextNode(t().verifyPlaceholder));
    node.appendChild(document.createTextNode("\nGet-AuthenticodeSignature -LiteralPath .\\"));
    node.appendChild(document.createTextNode(t().verifyPlaceholder));
    node.appendChild(document.createTextNode(" |\n  Format-List Status, StatusMessage, SignerCertificate, TimeStamperCertificate"));
  }

  function clearPackageIdentity() {
    textOf("hash-value", t().hashWaiting);
    var verifyCommand = byId("verify-command");
    if (verifyCommand) placeholderVerifyCommand(verifyCommand);
  }

  function architectureFromName(name) {
    var match = /_(x64|arm64|arm)__/i.exec(name);
    if (!match) return "";
    var arch = match[1].toLowerCase();
    return arch === "arm" ? "arm64" : arch;
  }

  function clearElement(element) {
    while (element.firstChild) {
      element.removeChild(element.firstChild);
    }
  }

  function setRepoLinks(repo) {
    var repoUrl = "https://github.com/" + repo;
    ["repo-link", "repo-link-footer"].forEach(function (id) {
      var element = byId(id);
      if (element) element.href = repoUrl;
    });
    var report = byId("help-stuck-link");
    if (report) report.href = repoUrl + "/issues/new?template=bug_report.yml";
    reportHref = repoUrl + "/issues/new?template=bug_report.yml";
    var releaseLink = byId("release-page-link");
    if (releaseLink && !latestRelease) releaseLink.href = repoUrl + "/releases/latest";
  }


  function breakableName(name) {
    var frag = document.createDocumentFragment();
    String(name).split(/([._])/).forEach(function (part) {
      frag.appendChild(document.createTextNode(part));
      if (part === "." || part === "_") {
        frag.appendChild(document.createElement("wbr"));
      }
    });
    return frag;
  }

  function fillBreakable(element, name) {
    if (!element) return;
    element.textContent = "";
    element.appendChild(breakableName(name));
  }

  function renderRelease(repo, release) {
    var assets = Array.isArray(release.assets) ? release.assets.filter(function (asset) {
      return asset && typeof asset === "object";
    }) : [];
    var mainAsset = assets.find(function (asset) {
      return /\.msixbundle$/i.test(asset.name || "");
    });
    var version = String(release.tag_name || "").replace(/^muse-app-/, "") || release.tag_name || "unknown";

    var meta = byId("release-meta");
    if (meta) {
      var parts = [t().version + version];
      if (release.published_at) parts.push(t().published + formatDate(release.published_at));
      if (lastProbeAt) parts.push(t().checkedLabel + formatDate(lastProbeAt));
      else parts.push(t().checkedMissing);
      meta.textContent = parts.join(" · ");
    }

    var mainButton = byId("main-download");
    var mainLabel = byId("main-download-label");
    var mainMeta = byId("main-download-meta");
    var mainBlocked = false;
    var mainUnlinked = false;
    if (mainAsset && mainButton && mainLabel && mainMeta) {
      var mainSize = typeof mainAsset.size === "number" ? mainAsset.size : -1;
      var mainUrl = downloadUrl(mainAsset.browser_download_url);
      mainBlocked = !positiveSize(mainSize);
      mainUnlinked = !mainBlocked && !mainUrl;
      if (mainBlocked) {
        blockMainDownload(mainButton, mainLabel, mainMeta, "");
        mainMeta.appendChild(document.createTextNode(t().emptyAsset + " · "));
        mainMeta.appendChild(breakableName(mainAsset.name));
      } else if (mainUnlinked) {
        blockMainDownload(mainButton, mainLabel, mainMeta, t().missingDownloadMeta);
        var nameNote = document.createElement("span");
        nameNote.className = "arch-note";
        nameNote.appendChild(breakableName(mainAsset.name));
        mainMeta.appendChild(nameNote);
      } else {
        mainButton.href = mainUrl;
        mainButton.classList.remove("disabled", "is-busy", "is-pending");
        mainButton.removeAttribute("aria-disabled");
        mainButton.removeAttribute("aria-busy");
        mainButton.setAttribute("target", "_blank");
        mainButton.setAttribute("rel", "noreferrer");
        mainLabel.textContent = t().downloadLabel + version + t().downloadSuffix;
        mainMeta.textContent = "";
        mainMeta.appendChild(document.createTextNode(formatBytes(mainSize) + " · "));
        mainMeta.appendChild(breakableName(mainAsset.name));
        var archNote = document.createElement("span");
        archNote.className = "arch-note";
        archNote.textContent = t().neutralNote;
        mainMeta.appendChild(archNote);
        fillBreakable(byId("hash-value"), mainAsset.name);
        var verifyCommand = byId("verify-command");
        if (verifyCommand) {
          verifyCommand.textContent = "";
          verifyCommand.appendChild(document.createTextNode("Get-FileHash -Algorithm SHA256 -LiteralPath .\\"));
          appendBrokenPackageName(verifyCommand, mainAsset.name);
          verifyCommand.appendChild(document.createTextNode("\nGet-AuthenticodeSignature -LiteralPath .\\"));
          appendBrokenPackageName(verifyCommand, mainAsset.name);
          verifyCommand.appendChild(document.createTextNode(" |\n  Format-List Status, StatusMessage, SignerCertificate, TimeStamperCertificate"));
        }
      }
    } else if (mainButton && mainLabel && mainMeta) {
      mainBlocked = true;
      blockMainDownload(mainButton, mainLabel, mainMeta, t().missingBundleMeta);
    } else {
      setStatus(t().noBundle, "error");
      return;
    }

    var dependencies = byId("dependencies");
    if (dependencies) {
      clearElement(dependencies);
      var runtimeAssets = assets.filter(function (asset) {
        return /^Microsoft\.WindowsAppRuntime\./i.test(asset.name || "");
      });
      if (runtimeAssets.length === 0) {
        var none = document.createElement("span");
        none.className = "muted";
        none.textContent = t().noDeps;
        dependencies.appendChild(none);
      } else {
        runtimeAssets.forEach(function (asset) {
          var arch = architectureFromName(asset.name || "");
          var sizeLabel = formatBytes(asset.size);
          if (!sizeLabel) sizeLabel = t().emptyAsset;
          if (positiveSize(asset.size) && !downloadUrl(asset.browser_download_url)) sizeLabel = t().emptyAsset;
          var label = "Windows App Runtime" + (arch ? " (" + arch + ")" : "") + " · " + sizeLabel;
          if (positiveSize(asset.size) && downloadUrl(asset.browser_download_url)) {
            dependencies.appendChild(createAssetLink(asset, label));
          } else {
            var blocked = document.createElement("span");
            blocked.className = "muted";
            blocked.textContent = label;
            dependencies.appendChild(blocked);
          }
        });
      }
    }

    var verification = byId("verification-links");
    if (verification) {
      clearElement(verification);
      var wanted = [
        { test: /^SHA256SUMS.*\.txt$/i, label: t().checksum },
        { test: /^release-manifest\.json$/i, label: "release-manifest.json" },
        { test: /^Install-Muse\.ps1$/i, label: "Install-Muse.ps1" }
      ];
      wanted.forEach(function (item) {
        var asset = assets.find(function (candidate) {
          return item.test.test(candidate.name || "");
        });
        if (!asset) return;
        if (positiveSize(asset.size) && downloadUrl(asset.browser_download_url)) {
          verification.appendChild(createAssetLink(asset, item.label));
          return;
        }
        var blocked = document.createElement("span");
        blocked.className = "muted";
        blocked.textContent = item.label + " · " + t().emptyAsset;
        verification.appendChild(blocked);
      });
      if (!verification.firstChild) {
        var none = document.createElement("span");
        none.className = "muted";
        none.textContent = "—";
        verification.appendChild(none);
      }
    }

    var releaseLink = byId("release-page-link");
    if (releaseLink && release.tag_name) {
      releaseLink.href = "https://github.com/" + repo + "/releases/tag/" + encodeURIComponent(release.tag_name);
    }

    if (!mainAsset) setStatus(t().noBundle, "error");
    else if (mainUnlinked) setStatus(t().missingDownload, "error");
    else if (mainBlocked) setStatus(t().emptyBundle, "error");
    else setStatus(t().ready + version + t().readyMid + assets.length + t().readyEnd, "ok");
    setStructuredVersion(version, mainAsset && positiveSize(mainAsset.size) ? mainAsset.size : 0);
    if (!mainAsset || mainBlocked || mainUnlinked) clearPackageIdentity();
  }

  function setStructuredVersion(version, byteSize) {
    var blocks = document.querySelectorAll('script[type="application/ld+json"]');
    Array.prototype.forEach.call(blocks, function (block) {
      var data;
      try {
        data = JSON.parse(block.textContent || "");
      } catch (error) {
        return;
      }
      if (!data || data["@type"] !== "SoftwareApplication") return;
      if (!version || version === "unknown") {
        delete data.softwareVersion;
        delete data.fileSize;
      } else {
        data.softwareVersion = version;
        if (typeof byteSize === "number" && byteSize > 0) {
          data.fileSize = String(byteSize);
        } else {
          delete data.fileSize;
        }
      }
      block.textContent = JSON.stringify(data, null, 2);
    });
  }


  function fillList(id, sentences) {
    var list = byId(id);
    if (!list || !sentences) return;
    clearElement(list);
    sentences.forEach(function (sentence) {
      var item = document.createElement("li");
      var uninstallMark = "「怎么卸载」";
      var uninstallAt = sentence.indexOf(uninstallMark);
      if (uninstallAt === -1) {
        uninstallMark = "How to uninstall";
        uninstallAt = sentence.indexOf(uninstallMark);
      }
      if (uninstallAt === -1) {
        item.textContent = sentence;
      } else {
        item.appendChild(document.createTextNode(sentence.slice(0, uninstallAt)));
        var uninstallLink = document.createElement("a");
        uninstallLink.href = "#faq-uninstall";
        uninstallLink.textContent = uninstallMark;
        item.appendChild(uninstallLink);
        item.appendChild(document.createTextNode(sentence.slice(uninstallAt + uninstallMark.length)));
      }
      if (sentence.indexOf("不要加 -Online") !== -1 || sentence.indexOf("Do not add -Online") !== -1) {
        var code = document.createElement("code");
        code.id = "offline-command";
        code.className = "command-inline";
        code.textContent = "powershell -ExecutionPolicy Bypass -File .\\Install-Muse.ps1";
        item.appendChild(code);
      }
      list.appendChild(item);
    });
  }

  function fillFaq(items) {
    var list = byId("guide-errors");
    if (!list || !items) return;
    if (!fillFaq.openByQuestion) fillFaq.openByQuestion = {};
    var openByQuestion = fillFaq.openByQuestion;
    Array.prototype.forEach.call(list.querySelectorAll("details"), function (node) {
      var summary = node.querySelector("summary");
      var question = summary ? summary.textContent || "" : "";
      if (!question) return;
      openByQuestion[question] = node.open === true || node.getAttribute("open") !== null;
    });
    clearElement(list);
    items.forEach(function (item) {
      var details = document.createElement("details");
      if (item.id) details.id = item.id;
      var paired = false;
      var storedQuestion = "";
      for (storedQuestion in openByQuestion) {
        if (storedQuestion !== item.q && openByQuestion[storedQuestion] && item.pair === storedQuestion) paired = true;
      }
      if (item.id || openByQuestion[item.q] || paired) details.open = true;
      var summary = document.createElement("summary");
      summary.textContent = item.q;
      var body = document.createElement("p");
      var command = "Get-AppxPackage Facebook.Muse | Remove-AppxPackage";
      var at = item.a.indexOf(command);
      if (at === -1) {
        body.textContent = item.a;
      } else {
        body.appendChild(document.createTextNode(item.a.slice(0, at)));
        var code = document.createElement("code");
        code.textContent = command;
        body.appendChild(code);
        body.appendChild(document.createTextNode(item.a.slice(at + command.length)));
      }
      details.appendChild(summary);
      details.appendChild(body);
      list.appendChild(details);
    });
  }

  function fillSteps() {
    var strings = t();
    fillList("steps-online", strings.stepsOnline);
    fillList("steps-offline", strings.stepsOffline);
    fillFaq(strings.errors);
  }

  function applyLanguage() {
    var strings = t();
    document.documentElement.lang = lang === "en" ? "en" : "zh-CN";
    document.title = lang === "en"
      ? "Muse for Windows, direct download"
      : "Muse 下载：Windows 安装（非官方镜像，不是微软商店入口）";
    var description = document.querySelector('meta[name="description"]');
    if (description) {
      description.setAttribute("content", lang === "en"
        ? "A direct download page for Muse on a Windows PC. A phone or tablet cannot install it. The package comes from the Microsoft Store and is not modified. SHA-256 is published. Unofficial, and not affiliated with Meta or Microsoft."
        : "Muse Windows 下载与安装页。微软商店打不开时，用这一页安装官方包，字节不改，带 SHA-256。手机和平板不能装。这是非官方镜像，与 Meta、Microsoft 无关。");
    }
    ["og:title", "twitter:title"].forEach(function (key) {
      var node = document.querySelector(key.indexOf("og:") === 0
        ? 'meta[property="' + key + '"]'
        : 'meta[name="' + key + '"]');
      if (!node) return;
      node.setAttribute("content", lang === "en"
        ? "Muse for Windows PCs, direct download (a phone cannot install it)"
        : "Muse for Windows 电脑，直链下载（手机不能装）");
    });
    ["og:description", "twitter:description"].forEach(function (key) {
      var node = document.querySelector(key.indexOf("og:") === 0
        ? 'meta[property="' + key + '"]'
        : 'meta[name="' + key + '"]');
      if (!node) return;
      node.setAttribute("content", lang === "en"
        ? "Unofficial mirror. Installs only on a Windows PC. A phone or tablet cannot install it. Send the link to the PC, then open it there. The package is the Microsoft Store file unchanged, with SHA-256, and the signature is not modified."
        : "非官方镜像，只在 Windows 电脑上安装。手机和平板不能装，把链接转到电脑再打开。安装包按 Microsoft Store 原样提供，可核对 SHA-256，不改签名。");
    });
    textOf("repo-link", strings.repo);
    textOf("nav-install", strings.navInstall);
    textOf("nav-verify", strings.navVerify);
    textOf("nav-faq", strings.navFaq);
    var nav = byId("site-nav");
    if (nav) nav.setAttribute("aria-label", lang === "en" ? "On this page" : "页内导航");
    var langGroup = document.querySelector(".lang-switch");
    if (langGroup) langGroup.setAttribute("aria-label", lang === "en" ? "Language" : "语言");
    [
      [".feature-row", "featureRowLabel"],
      [".grid.four", "featureCardsLabel"],
      [".grid.two", "installInfoLabel"],
      [".notice", "noticeAriaLabel"]
    ].forEach(function (pair) {
      var region = document.querySelector(pair[0]);
      if (region) region.setAttribute("aria-label", strings[pair[1]]);
    });
    var skipLink = document.querySelector(".skip-link");
    if (skipLink) {
      skipLink.textContent = strings.skip;
      if (skipLink.dataset && !skipLink.dataset.bound) {
        skipLink.dataset.bound = "1";
        var placeSkipLink = placeHeaderOffset = function () {
          var header = document.querySelector(".site-header");
          if (!header) return;
          var narrow = window.matchMedia && window.matchMedia("(max-width: 720px)").matches;
          var gap = narrow ? 8 : 7;
          document.documentElement.style.setProperty("--header-offset", Math.ceil(header.getBoundingClientRect().height + gap) + "px");
        };
        placeSkipLink();
        window.addEventListener("resize", placeSkipLink);
        if (window.matchMedia) {
          var narrowQuery = window.matchMedia("(max-width: 720px)");
          if (narrowQuery.addEventListener) narrowQuery.addEventListener("change", placeSkipLink);
          else if (narrowQuery.addListener) narrowQuery.addListener(placeSkipLink);
        }
        skipLink.addEventListener("click", function (event) {
          var target = document.getElementById("content");
          if (!target || !event || typeof event.preventDefault !== "function") return;
          event.preventDefault();
          if (target.getAttribute("tabindex") === null) target.setAttribute("tabindex", "-1");
          target.focus({ preventScroll: true });
          if (window.history && window.history.replaceState) {
            window.history.replaceState(null, "", "#content");
          }
        });
      }
    }
    textOf("nav-store", strings.navStore);
    textOf("badge", strings.badge);
    textOf("feat-1", strings.feat1);
    textOf("feat-2", strings.feat2);
    textOf("feat-3", strings.feat3);
    textOf("feat-4", strings.feat4);
    textOf("card-1-title", strings.card1t);
    textOf("card-1-body", strings.card1b);
    textOf("card-2-title", strings.card2t);
    textOf("card-2-body", strings.card2b);
    textOf("card-3-title", strings.card3t);
    textOf("card-3-body", strings.card3b);
    textOf("card-4-title", strings.card4t);
    textOf("card-4-body", strings.card4b);
    textOf("hash-label", strings.hashLabel);
    if (!latestRelease) {
      textOf("hash-value", strings.hashWaiting);
      var waitingVerify = byId("verify-command");
      if (waitingVerify) placeholderVerifyCommand(waitingVerify);
    }
    var themeButton = byId("theme-toggle");
    if (themeButton && themeButton.dataset.mode !== "busy") {
      var darkNow = document.documentElement.getAttribute("data-theme") === "dark"
        || (!document.documentElement.hasAttribute("data-theme") && window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches);
      themeButton.textContent = darkNow ? strings.themeOn : strings.theme;
      themeButton.setAttribute("aria-pressed", darkNow ? "true" : "false");
      themeButton.setAttribute("aria-label", darkNow ? strings.themeLabelOn : strings.themeLabel);
    }
    var heroTitle = byId("hero-title");
    if (heroTitle) {
      heroTitle.textContent = "";
      var parts = String(strings.title).split("\n");
      parts.forEach(function (part, index) {
        if (index) heroTitle.appendChild(document.createElement("br"));
        var span = document.createElement("span");
        span.textContent = part;
        heroTitle.appendChild(span);
      });
    }
    textOf("phone-note", strings.phoneNote);
    textOf("hero-lead", strings.lead);
    textOf("download-title", strings.downloadTitle);
    textOf("release-page-link", strings.releasePage);
    if (loadError) showLoadError(loadError);
    else if (!latestRelease) {
      textOf("main-download-label", strings.downloadPending);
      textOf("main-download-meta", strings.pendingMeta);
      var pendingButton = byId("main-download");
      if (pendingButton && !loadError) {
        pendingButton.classList.add("is-pending");
        pendingButton.setAttribute("aria-busy", "true");
        pendingButton.removeAttribute("aria-disabled");
      }
    }
    textOf("dep-label", strings.depLabel);
    textOf("verify-label", strings.verifyLabel);
    textOf("command-label", strings.commandLabel);
    var copyButton = byId("copy-command");
    if (copyButton) {
      if (copyButton.classList.contains("is-copied")) copyButton.textContent = strings.copied;
      else if (copyButton.textContent === strings.copyFailed || copyButton.dataset.copyState === "failed") copyButton.textContent = strings.copyFailed;
      else copyButton.textContent = strings.copy;
      copyButton.setAttribute("aria-label", strings.copyCommandLabel);
    }
    var copyName = byId("copy-hash");
    if (copyName) {
      if (copyName.classList.contains("is-copied")) copyName.textContent = strings.copied;
      else if (copyName.textContent === strings.copyFailed || copyName.dataset.copyState === "failed") copyName.textContent = strings.copyFailed;
      else copyName.textContent = strings.copy;
      copyName.setAttribute("aria-label", strings.copyNameLabel);
    }
    ["copy-status", "copy-name-status"].forEach(function (id) {
      var live = byId(id);
      if (!live || !live.textContent) return;
      var owner = document.querySelector('[aria-describedby="' + id + '"]');
      if (!owner && id === "copy-status") owner = byId("copy-command");
      if (!owner && id === "copy-name-status") owner = byId("copy-hash");
      if (owner && owner.classList.contains("is-copied")) live.textContent = strings.copied;
      else if (owner && owner.dataset.copyState === "failed") live.textContent = strings.copyFailed;
    });
    textOf("command-note", strings.commandNote);
    textOf("info-title", strings.infoTitle);
    textOf("fact-id-label", strings.factId);
    textOf("fact-arch-label", strings.factArchLabel);
    textOf("fact-arch", strings.factArch);
    textOf("fact-os-label", strings.factOsLabel);
    textOf("fact-os", strings.factOs);
    textOf("fact-dep-label", strings.factDep);
    textOf("fact-src-label", strings.factSrcLabel);
    textOf("fact-src", strings.factSrc);
    textOf("steps-title", strings.guideTitle || strings.stepsTitle);
    textOf("guide-online-title", strings.guideOnlineTitle);
    textOf("guide-offline-title", strings.guideOfflineTitle);
    textOf("guide-done-title", strings.doneTitle);
    textOf("guide-done", strings.done);
    textOf("guide-upgrade-title", strings.upgradeTitle);
    fillList("guide-upgrade", strings.upgrade);
    textOf("guide-errors-title", strings.errorsTitle);
    var stuck = byId("help-stuck");
    if (stuck) {
      stuck.textContent = strings.helpStuck;
      var mark = "Bug report";
      var at = strings.helpStuck.indexOf(mark);
      if (at >= 0) {
        stuck.textContent = "";
        stuck.appendChild(document.createTextNode(strings.helpStuck.slice(0, at)));
        var link = document.createElement("a");
        link.id = "help-stuck-link";
        link.href = reportHref;
        link.textContent = mark;
        stuck.appendChild(link);
        stuck.appendChild(document.createTextNode(strings.helpStuck.slice(at + mark.length)));
      }
    }
    fillSteps();
    textOf("verify-title", strings.verifyTitle);
    textOf("verify-note", strings.verifyNote);
    textOf("notice-label", strings.noticeLabel);
    textOf("notice-text", strings.notice);
    textOf("footer-note", strings.footer);
    textOf("sitemap-link", strings.sitemap);
    textOf("official-link", strings.official);
    var zh = byId("lang-zh");
    var en = byId("lang-en");
    if (zh) zh.setAttribute("aria-pressed", lang === "zh" ? "true" : "false");
    if (en) en.setAttribute("aria-pressed", lang === "en" ? "true" : "false");
    var status = byId("status");
    if (status && !latestRelease && !loadError) status.textContent = strings.loading;
    if (!latestRelease && !loadError) textOf("release-meta", strings.loading);
    if (latestRelease && latestRepo) renderRelease(latestRepo, latestRelease);
    placeHeaderOffset();
    keepHashInView();
  }

  function keepHashInView() {
    var hash = "";
    try { hash = window.location.hash || ""; } catch (error) { hash = ""; }
    if (!hash || hash === "#content") return;
    var target = document.getElementById(hash.slice(1));
    if (!target) return;
    var align = function () {
      var header = document.querySelector(".site-header");
      var headerBottom = header ? header.getBoundingClientRect().bottom : 0;
      var box = target.getBoundingClientRect();
      var gap = 8;
      var top = window.scrollY + box.top - headerBottom - gap;
      var next = Math.max(0, top);
      var room = Math.max(0, document.documentElement.scrollHeight - window.innerHeight);
      if (next > room) next = room;
      var short = next < top - 1;
      var hidden = box.top < headerBottom + gap - 1 || box.top >= window.innerHeight;
      if ((hidden || short) && Math.abs(window.scrollY - next) > 1) window.scrollTo(0, next);
    };
    align();
    if (window.requestAnimationFrame) {
      window.requestAnimationFrame(function () {
        window.requestAnimationFrame(align);
      });
    }
  }

  function themeFromLocation() {
    var query = "";
    try { query = window.location.search || ""; } catch (error) { query = ""; }
    var match = /(?:^|[?&])theme=(dark|light)(?:&|$)/.exec(query);
    return match ? match[1] : "";
  }

  function writeThemeLocation(code) {
    if (!window.history || !window.history.replaceState || !window.location) return;
    var search = "";
    var hash = "";
    try {
      search = window.location.search || "";
      hash = window.location.hash || "";
    } catch (error) {
      return;
    }
    var next = search.replace(/^[?]/, "");
    next = next
      .replace(/(?:^|&)theme=(?:dark|light)(?=&|$)/g, "")
      .replace(/^&/, "")
      .replace(/&&+/g, "&")
      .replace(/&$/, "");
    if (code === "dark" || code === "light") next = next ? next + "&theme=" + code : "theme=" + code;
    var query = next ? "?" + next : "";
    if ((search || "") === query) return;
    window.history.replaceState(null, "", query + hash);
  }

  function bindTheme() {
    var root = document.documentElement;
    var button = byId("theme-toggle");
    var fromLink = themeFromLocation();
    var stored = "";
    try { stored = window.localStorage.getItem("muse-mirror-theme") || ""; } catch (error) { stored = ""; }
    if (fromLink === "dark" || fromLink === "light") {
      root.setAttribute("data-theme", fromLink);
      try { window.localStorage.setItem("muse-mirror-theme", fromLink); } catch (error) {}
    } else if (stored === "dark" || stored === "light") {
      root.setAttribute("data-theme", stored);
    }
    function syncLabel() {
      if (!button) return;
      var darkNow = root.getAttribute("data-theme") === "dark"
        || (!root.hasAttribute("data-theme") && window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches);
      button.textContent = darkNow ? t().themeOn : t().theme;
      button.setAttribute("aria-pressed", darkNow ? "true" : "false");
      button.setAttribute("aria-label", darkNow ? t().themeLabelOn : t().themeLabel);
    }
    syncLabel();
    if (button && !button.dataset.bound) {
      button.dataset.bound = "1";
      button.addEventListener("click", function () {
        var darkNow = root.getAttribute("data-theme") === "dark"
          || (!root.hasAttribute("data-theme") && window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches);
        var next = darkNow ? "light" : "dark";
        root.setAttribute("data-theme", next);
        try { window.localStorage.setItem("muse-mirror-theme", next); } catch (error) {}
        writeThemeLocation(next);
        syncLabel();
        placeHeaderOffset();
        keepHashInView();
      });
    }
  }


  function appendBrokenPackageName(node, name) {
    var pieces = String(name).split("_");
    if (pieces.length < 3) {
      node.appendChild(document.createTextNode(String(name)));
      return;
    }
    var tail = pieces.slice(2).join("_");
    var mark = "._";
    var at = tail.lastIndexOf(mark);
    if (at < 0) {
      node.appendChild(document.createTextNode(pieces[0] + "_" + pieces[1] + "_" + tail));
      return;
    }
    node.appendChild(document.createTextNode(pieces[0] + "_" + pieces[1] + "_" + tail.slice(0, at + mark.length)));
    node.appendChild(document.createElement("wbr"));
    node.appendChild(document.createTextNode(tail.slice(at + mark.length)));
  }

  function fillWrapped(node, text) {
    node.textContent = "";
    node.setAttribute("data-copy", "line");
    String(text).split(/([\/])/).forEach(function (part) {
      node.appendChild(document.createTextNode(part));
      if (part === "/") node.appendChild(document.createElement("wbr"));
    });
  }

  function copyText(text, button) {
    var liveId = button && button.getAttribute("aria-describedby");
    var flash = function (message, ok) {
      button.textContent = message;
      button.classList.toggle("is-copied", !!ok);
      if (ok) delete button.dataset.copyState;
      else button.dataset.copyState = "failed";
      var live = liveId ? byId(liveId) : null;
      if (live) live.textContent = message;
      window.setTimeout(function () {
        button.textContent = t().copy;
        button.classList.remove("is-copied");
        delete button.dataset.copyState;
        if (live && live.textContent === message) live.textContent = "";
      }, 1600);
    };
    var fallback = function () {
      var area = document.createElement("textarea");
      area.value = text;
      area.setAttribute("readonly", "");
      area.setAttribute("aria-hidden", "true");
      area.tabIndex = -1;
      area.style.position = "fixed";
      area.style.top = "0";
      area.style.left = "0";
      area.style.opacity = "0";
      document.body.appendChild(area);
      area.select();
      var ok = false;
      try { ok = document.execCommand("copy"); } catch (error) { ok = false; }
      document.body.removeChild(area);
      if (document.activeElement !== button) button.focus();
      flash(ok ? t().copied : t().copyFailed, ok);
    };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function () { flash(t().copied, true); }).catch(fallback);
    } else {
      fallback();
    }
  }

  function bindHashCopy() {
    var button = byId("copy-hash");
    var target = byId("hash-value");
    if (!button || !target || button.dataset.bound) return;
    button.dataset.bound = "1";
    button.addEventListener("click", function () {
      copyText(target.textContent || "", button);
    });
  }

  function languageFromLocation() {
    var query = "";
    try { query = window.location.search || ""; } catch (error) { query = ""; }
    var match = /(?:^|[?&])lang=(en|zh)(?:&|$)/.exec(query);
    return match ? match[1] : "";
  }

  function rememberLanguage(code) {
    try { window.localStorage.setItem("muse-mirror-lang", code); } catch (error) {}
  }

  function writeLanguageLocation(code) {
    if (!window.history || !window.history.replaceState || !window.location) return;
    var search = "";
    var hash = "";
    try {
      search = window.location.search || "";
      hash = window.location.hash || "";
    } catch (error) {
      return;
    }
    var next = search.replace(/^[?]/, "");
    next = next
      .replace(/(?:^|&)lang=(?:en|zh)(?=&|$)/g, "")
      .replace(/^&/, "")
      .replace(/&&+/g, "&")
      .replace(/&$/, "");
    if (code === "en") next = next ? next + "&lang=en" : "lang=en";
    else if (code === "zh") next = next ? next + "&lang=zh" : "lang=zh";
    var query = next ? "?" + next : "";
    if ((search || "") === query) return;
    window.history.replaceState(null, "", query + hash);
  }

  function bindLanguage() {
    var fromLink = languageFromLocation();
    var stored = "";
    try { stored = window.localStorage.getItem("muse-mirror-lang") || ""; } catch (error) { stored = ""; }
    if (fromLink === "en" || fromLink === "zh") {
      lang = fromLink;
      rememberLanguage(fromLink);
    } else if (stored === "en" || stored === "zh") {
      lang = stored;
    } else {
      var browser = "";
      try { browser = (window.navigator.language || "").toLowerCase(); } catch (error) { browser = ""; }
      if (browser && browser.indexOf("zh") !== 0) lang = "en";
    }
    if (lang === "en") writeLanguageLocation(lang);
    ["zh", "en"].forEach(function (code) {
      var button = byId("lang-" + code);
      if (!button || button.dataset.bound) return;
      button.dataset.bound = "1";
      button.addEventListener("click", function () {
        lang = code;
        rememberLanguage(code);
        writeLanguageLocation(code);
        applyLanguage();
      });
    });
    applyLanguage();
  }


  function showLoadError(failure) {
    latestRelease = null;
    latestRepo = "";
    lastProbeAt = "";
    var fallback = "https://github.com/" + failure.repo + "/releases/latest";
    var link = document.createElement("a");
    link.href = fallback;
    link.target = "_blank";
    link.rel = "noreferrer";
    var status = byId("status");
    if (status) {
      status.className = "status error";
      status.textContent = "";
      status.appendChild(document.createTextNode(t().fetchFail + failure.message + t().fetchFailMid));
      link.textContent = t().openReleases;
      status.appendChild(link);
      status.appendChild(document.createTextNode(t().fetchFailEnd));
    }
    var mainLabel = byId("main-download-label");
    if (mainLabel) mainLabel.textContent = t().downloadWaiting;
    var failedButton = byId("main-download");
    if (failedButton) {
      failedButton.classList.remove("is-pending", "is-busy", "disabled");
      failedButton.removeAttribute("aria-busy");
      failedButton.removeAttribute("aria-disabled");
      failedButton.href = fallback;
      failedButton.setAttribute("target", "_blank");
      failedButton.setAttribute("rel", "noreferrer");
    }
    var failedMeta = byId("main-download-meta");
    if (failedMeta) failedMeta.textContent = t().waitingMeta;
    var meta = byId("release-meta");
    if (meta) meta.textContent = t().loadingFailed;
    ["dependencies", "verification-links"].forEach(function (id) {
      var list = byId(id);
      if (!list) return;
      clearElement(list);
      var note = document.createElement("span");
      note.className = "muted";
      note.textContent = t().fileListCleared;
      list.appendChild(note);
    });
    clearPackageIdentity();
    var failedRelease = byId("release-page-link");
    if (failedRelease) failedRelease.href = fallback;
    setStructuredVersion("");
  }


  function loadProbeTime(repo) {
    return fetch(
      "https://api.github.com/repos/" + repo + "/actions/workflows/mirror.yml/runs?status=success&per_page=1",
      { cache: "no-store", headers: { Accept: "application/vnd.github+json" } }
    ).then(function (response) {
      if (!response.ok) return null;
      return response.json();
    }).catch(function () {
      return null;
    }).then(function (payload) {
      var runs = payload && Array.isArray(payload.workflow_runs) ? payload.workflow_runs : [];
      lastProbeAt = runs[0] && runs[0].created_at ? String(runs[0].created_at) : "";
    });
  }

  function load() {
    var repo = inferRepo();
    if (!repo) {
      setStatus(t().noRepo, "error");
      return;
    }
    var pending = byId("release-meta");
    if (pending && !latestRelease) pending.textContent = t().loading;

    setRepoLinks(repo);

    var mainButton = byId("main-download");
    if (mainButton && !latestRelease && !loadError) {
      mainButton.classList.add("is-pending");
      mainButton.setAttribute("aria-busy", "true");
      mainButton.removeAttribute("aria-disabled");
      var pendingLabel = byId("main-download-label");
      if (pendingLabel) pendingLabel.textContent = t().downloadPending;
      var pendingMeta = byId("main-download-meta");
      if (pendingMeta) pendingMeta.textContent = t().pendingMeta;
    }
    if (mainButton && !mainButton.dataset.bound) {
      mainButton.dataset.bound = "1";
      mainButton.addEventListener("click", function (event) {
        if (mainButton.classList.contains("is-pending")) {
          mainButton.classList.remove("is-pending");
          mainButton.removeAttribute("aria-busy");
          mainButton.removeAttribute("aria-disabled");
          var waitingLabel = byId("main-download-label");
          if (waitingLabel) waitingLabel.textContent = t().downloadWaiting;
          var waitingMeta = byId("main-download-meta");
          if (waitingMeta) waitingMeta.textContent = t().waitingMeta;
          return;
        }
        if (mainButton.classList.contains("disabled") || mainButton.getAttribute("aria-disabled") === "true" || mainButton.getAttribute("href") === "#") {
          event.preventDefault();
          if (mainButton.classList.contains("disabled") && latestRelease) {
            var releasedAssets = Array.isArray(latestRelease.assets) ? latestRelease.assets : [];
            var releasedMain = releasedAssets.filter(function (asset) {
              return asset && /\.msixbundle$/i.test(asset.name || "");
            })[0];
            if (!releasedMain) setStatus(t().noBundle, "error");
            else if (downloadUrl(releasedMain.browser_download_url) && positiveSize(releasedMain.size)) setStatus(t().downloadFail, "error");
            else if (downloadUrl(releasedMain.browser_download_url)) setStatus(t().emptyBundle, "error");
            else setStatus(positiveSize(releasedMain.size) ? t().missingDownload : t().emptyBundle, "error");
          } else setStatus(t().downloadFail, "error");
          return;
        }
        mainButton.classList.add("is-busy");
        var label = byId("main-download-label");
        var previous = label ? label.textContent : "";
        if (label) label.textContent = t().downloadBusy;
        window.setTimeout(function () {
          mainButton.classList.remove("is-busy");
          if (label) label.textContent = previous;
        }, 1600);
      });
    }

    var command = byId("install-command");
    if (command) {
      fillWrapped(
        command,
        "& ([scriptblock]::Create((irm https://github.com/" +
          repo +
          "/releases/latest/download/Install-Muse.ps1))) -Online"
      );
    }
    var copyButton = byId("copy-command");
    if (copyButton && command && !copyButton.dataset.bound) {
      copyButton.dataset.bound = "1";
      copyButton.addEventListener("click", function () {
        copyText(command.textContent || "", copyButton);
      });
    }

    fetch("https://api.github.com/repos/" + repo + "/releases/latest", {
      cache: "no-store",
      headers: { Accept: "application/vnd.github+json" }
    })
      .then(function (response) {
        if (!response.ok) {
          throw new Error("GitHub API HTTP " + response.status);
        }
        return response.json();
      })
      .then(function (release) {
        if (loadError) return;
        latestRelease = release;
        latestRepo = repo;
        renderRelease(repo, release);
        loadProbeTime(repo).then(function () {
          if (!loadError && latestRelease === release) renderRelease(repo, release);
        });
      })
      .catch(function (error) {
        loadError = { repo: repo, message: error && error.message ? error.message : String(error) };
        latestRelease = null;
        latestRepo = "";
        showLoadError(loadError);
      });
  }

  bindTheme();
  bindHashCopy();
  bindLanguage();
  load();
})();
