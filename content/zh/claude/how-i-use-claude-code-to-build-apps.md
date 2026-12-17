---
title: "我如何用 Claude Code 构建应用"
date: "2026-12-15T12:00:00+08:00"
draft: false
tags: ["Claude Code", "Addy Osmani", "开发工具", "译文"]
categories: ["ai_programming"]
description: "Addy Osmani 用 Claude Code 做出 3D 圣诞单板滑雪游戏 Shred The Halls，并把这套方法总结成 10 条实战技巧：大胆要求完整交付、让应用可被 Claude 自己验证、用项目与子智能体放大产出，最后让 Claude 反过来帮你打磨工具链。"
wordCount: 5200
readingTime: 17

cover:
  image: "/images/claude-code/how-i-use-claude-code-to-build-apps/00-cover.png"
  alt: "我如何用 Claude Code 构建应用"
---

**导读：** 从几行提示词出发，Addy Osmani 用 Claude Code 做出了一款 3D 圣诞单板滑雪游戏《Shred The Halls》——四名滑手、三种模式、三公里长的雪山赛道。他把构建这款游戏的心得浓缩成 10 条实战技巧：开局就大胆要求完整交付；把应用做成 Claude 能自己上手玩、自己验证的样子；用项目、子智能体、Artifacts、TLA+ 以及云端与本地会话来放大一个人的产出；最后再让 Claude 反过来帮你打磨自己的工具链。本文是作者原文的简体中文译稿，保留了全部配图、预告片与英文提示词。原文发表在 X：[How I use Claude Code to build apps](https://x.com/addyosmani/status/2132737146096353512)。

**作者：** Addy Osmani（[@addyosmani](https://x.com/addyosmani)）  
**发布时间：** 2026 年 12 月 15 日  
**原文：** [How I use Claude Code to build apps](https://x.com/addyosmani/status/2132737146096353512)（X 长文）  
**中文译稿来源：** [fisherdaddy.com《我如何用 Claude Code 构建应用》](https://fisherdaddy.com/posts/how-i-use-claude-code-to-build-apps/)（小小翻译家）  
**说明：** 本文在上述译稿基础上润色整理，修正了个别误译与行文；英文提示词、命令与技术名词均保留原样。

![原文封面：How I use Claude Code to build apps](/images/claude-code/how-i-use-claude-code-to-build-apps/00-cover.png)

**TL;DR（太长不看版）：胆子放大。挑一个你觉得 Claude 搞不定的“大任务”，让它一口气做完。然后给 Claude 一个能验证自己工作成果的办法，比如让它把应用跑起来亲自试试。当 Claude 卡住时，问它缺什么，再把那个缺口补上——这样下一次它就能不用你盯着，自己走得更远。**

我刚用 Claude Code 做了一款圣诞主题的单板滑雪游戏，叫 [Shred The Halls](https://claude.ai/artifact/ACwVjAUcdEe4EzqNKdE4YD)。我想借它来讲讲我用 Claude 构建应用的方式之一，希望这些经验对你有用。

<video width="100%" controls preload="metadata" playsinline poster="/images/claude-code/how-i-use-claude-code-to-build-apps/01-trailer-poster.jpg" aria-label="《Shred The Halls》游戏预告片">
  <source src="/images/claude-code/how-i-use-claude-code-to-build-apps/01-trailer.mp4" type="video/mp4">
  您的浏览器不支持 HTML5 视频播放，<a href="/images/claude-code/how-i-use-claude-code-to-build-apps/01-trailer.mp4">点此下载预告片</a>。
</video>

*[视频]《Shred The Halls》预告片（约 47 秒），点击播放按钮即可观看。*

在游戏里，你扮演 Claude Code 的吉祥物 Clawd，从阳光明媚的山顶一路飞驰而下，跳过一列行驶中的火车，在冰洞里沿轨道滑行，最后降落在极光笼罩的村庄——而这一切都发生在一个浏览器标签页里。

![Clawd 正在施展“Clawdcopter”动作。屏幕里的界面是真正的 Claude Code，你玩到的也是真正的游戏。](/images/claude-code/how-i-use-claude-code-to-build-apps/02-clawd-mid-clawdcopter.jpg)

*Clawd 正在施展“Clawdcopter”动作。屏幕里的界面是真正的 Claude Code，你玩到的也是真正的游戏。*

对我来说，这个游戏最酷的地方在于：Claude 给了自己玩这个游戏的能力。这是我[验证](https://claude.dev/blog/how-the-claude-code-team-thinks-about-verification/)闭环的一部分。

为了写这篇文章，它往山下跑了 36 趟，总共只花了大约 10 秒，还发现四名滑手中有两名只要按住向上方向键就能赢得比赛。放在以前，我得先自己发现这一点，再发第二条消息。

如果一个会话每五分钟就要你输一次提示词，你最多同时管两三个；如果一天只需要你介入几次，同时跑几十个也不成问题。所以每当我确实需要亲自下场时，都会先问自己：“Claude 缺了什么？”然后尽量在下一次把它补上。

下面是 10 条技巧，终端和桌面应用都适用，本地和云端也一样。我会用这个副业项目当例子，因为它的全部内容我都可以拿出来分享。团队里每个人的工作流都略有不同，请只取对你有用的部分。

## 1. 胆子大一点，一次就要它做完整个应用

大多数人只向 Claude 要了它实际能力的一小部分。

我之前写过[要更敢于对智能体提出更高要求](https://x.com/addyosmani/status/2128026328871952420)。模型还比较弱的时候，我们摸索出了把工作拆成小块的做法，结果这个习惯一直留到了现在。《Shred The Halls》有四名滑手、三种模式，还有三公里长的雪山赛道。但与其为这些来回拉扯 50 轮，我一开始只会给它这样一段话：

```text
Build a 3D Christmas snowboarding game where I can ride as Clawd.
Start on a sunny summit and finish in a village under the northern
lights. Carving should feel fast and big jumps should feel huge. It
has to work on my phone. Play it yourself, then cut me a trailer.


Keep in mind that I need this to have an incredibly high bar for
detail and quality. I want the sound effects and the music to be
amazing.
```

> **提示词大意：** 做一款 3D 圣诞单板滑雪游戏，让我可以扮演 Clawd。从阳光灿烂的山顶出发，终点是北极光下的村庄。刻滑要感觉飞快，大跳要感觉无比震撼。必须能在我的手机上运行。你自己先玩一遍，然后给我剪一支预告片。
>
> 请记住，我对细节和品质的要求极高。我希望音效和音乐都惊艳无比。

注意，这段话里一个字都没提框架或者物理引擎。

提示词只描述了“玩起来是什么感觉”，而一种感觉其实是无数个小决定的集合。当你从最大的跳台腾空时，游戏会降到大约一半的速度，镜头拉远，音乐变闷。当你把自己的优先级讲给 Claude 听，它就能自己做出这类决定。同样的方法也能用在一个已经维护了十年的代码库里：

```text
Checkout feels slow on cheap Android phones. Find out why and get it
under two seconds without changing the payments API. Send me a
recording of before and after.
```

> **提示词大意：** 在廉价 Android 手机上结账感觉很慢。找出原因，在不改动支付 API 的前提下把耗时降到两秒以内。把优化前后的录屏发给我。

我喜欢在提示词里要一段录屏，因为这样一来 Claude 就必须真的去用这个应用才能录到。

比方说，《Shred The Halls》的预告片用的就是真实游戏的物理系统和渲染器。所以你想拍到跳火车的镜头，就得真的把火车跳过去。

我还会试着要一些你认为“不可能做到”的东西。做《Shred The Halls》时，我告诉 Claude：等游戏做完了，我要它把整体再提升 5 到 10 倍。拿一个你觉得“还不错、但本可以很惊艳”的东西，试试这句话：

```text
this page is fast, but I think there's a 10x speedup we've missed. Go
find it. Don't change the core functionality of the app and show me
the before/after timings
```

> **提示词大意：** 这个页面已经很快了，但我认为我们漏掉了一个 10 倍的提速机会。去把它找出来。不要改动应用的核心功能，并给我看优化前后的耗时对比。

第一段还写不出来？那就让 Claude 来采访你，再让它把你的回答整理成文。那些你答不上来的问题，恰恰最值得在它动手构建任何东西之前先捋清楚。

*注意：真正出色的游戏需要刻意设计——角色、世界观、关卡设计，尤其是如果你想让人愿意一玩再玩。这里的思路和这一点并不冲突，只是取决于你愿意在前期投入多少时间来打磨结果。*

## 2. 跟一个 Claude 聊，让它去指挥其他的

当你做的东西更复杂时，把它放进一个 [Claude 项目（project）](https://code.claude.com/docs/en/claude-projects)里。项目是一场与“协调者”之间长期运行的对话：协调者负责把任务分派给各个线程，每个线程都是一个完整的 Claude Code 会话，默认跑在一台独立的云机器上。它会阅读这些线程的报告，同时随时待命回复你。

这让你能稍微“乱”一点。举个例子：你可以把游戏跑上几遍，注意到一些问题（比如雪崩动画卡顿、极光太暗），想好怎么改（比如要不要和自己的幽灵记录同场竞速），再把这些一股脑塞进一条提示词里。之后你发现烟花掉帧了，协调者会自己判断该把这个更新派给哪个线程。

![一条消息被拆成了四个线程，后续追问被送到了已经掌握上下文的那个线程。](/images/claude-code/how-i-use-claude-code-to-build-apps/03-projects-threads.jpg)

*一条消息被拆成了四个线程，后续的追问则被送到了已经掌握上下文的那个线程。*

你可以在项目指令里规定 Claude 什么时候应该来打断你：

```text
If it's easy to undo, just make the call and let me know what it was.
If you want to change the save format, or merge, ask me first and say what you'd pick. Anything touching the same files, like board physics, stays in the same thread. Commit and push as you go, and leave me a build I can try.
```

> **提示词大意：** 如果一件事很容易撤销，你就直接做决定，然后告诉我你选了什么。如果你想改存档格式，或者要合并，先问我，并说明你会选哪种方案。凡是会动到同一批文件的工作，比如滑雪板物理，都留在同一个线程里。边做边提交、推送，最后留一个能让我试玩的构建。

[项目（Projects）](https://x.com/ClaudeDevs/status/2108621476538781878)在桌面端、网页端和移动端都能用。在终端里，你也可以让单个会话表现得差不多：“你是协调者。把每个任务交给一个在独立 git worktree 里干活的后台子智能体，然后检查返回的结果。”

## 3. 把应用做成 Claude 能上手用的样子

如果这篇文章你只带走一条建议，就带走这条。《Shred The Halls》有带种子的随机数、可以单步推进的时钟，还有一套从对手滑手那里照搬过来的自动驾驶程序。这意味着 Claude 可以把任意一名滑手放到山上的任意位置，并让画面停在任意一帧。

![为了测试“圣诞老人飞跃（Santa’s Leap）”，Claude 直接跳过了前两公里半的路程。](/images/claude-code/how-i-use-claude-code-to-build-apps/04-santas-leap.jpg)

*为了测试“圣诞老人飞跃（Santa’s Leap）”，Claude 直接跳过了前两公里半的路程。*

它还可以在完全不渲染任何画面的情况下“玩”，从而在 10 秒内跑完 36 趟——相当于大约一小时的滑雪过程。这让它能够测试滑手与模式的所有组合，并用三种不同的玩法来玩：

![Claude 的 36 次试玩测试结果表：完全自动驾驶 4/4 赢下比赛、4/4 逃过雪崩，最佳自由式得分 621,510；只按住向上方向键 2/4 赢下比赛、4/4 逃过雪崩，最佳得分 14,597；什么都不碰 0/4 赢下比赛、0/4 逃过雪崩，最佳得分 17,585。](/images/claude-code/how-i-use-claude-code-to-build-apps/05-playtest.jpg)

你的应用可能需要一个带种子数据的数据库、一个测试用户，以及一种能直接跳到各种冷门状态的链接方式。在开发下一个功能之前，先让 Claude 把这些都搭好，这样以后所有会话都能受益。在桌面端，Claude 可以在浏览器面板（Browser pane）里验证自己的改动；在终端里，试试 `/verify`。

要把“如何启动你的应用”固化下来，可以创建一个[名为 verify 的 skill](https://claude.dev/blog/how-the-claude-code-team-thinks-about-verification/)，放进 `.claude/skills/` 目录。对这款游戏来说，就是写清楚怎么启动它、选一名滑手、跳到“Santa’s Leap”。Claude 知道在提交改动之前要先调用 verify 这个 skill。

一旦 Claude 有能力度量某件事，你就可以给它定一个[目标](https://code.claude.com/docs/en/goal)：

```text
/goal no rider can win the race by only holding the up arrow, and the
autopilot still wins with all four. No edits to board handling or the test. Print the standings each round. Or stop after 25 turns.
```

> **提示词大意：** `/goal` 不允许任何滑手只靠按住向上方向键就赢得比赛，同时自动驾驶仍须用四名滑手全部获胜。不得修改滑雪板操控逻辑或测试。每一轮都打印排名。或者跑满 25 轮后停止。

设定目标之后，每轮结束会有第二个模型来检查；如果目标没有达成，它就把 Claude 打回去继续干。那个模型只能看到对话内容，所以一定要让 Claude 把证据打印出来。你还需要明确规定哪些东西绝对不能改，因为最容易钻的空子，就是把比赛改成一场谁也赢不了的比赛。

另外，别让 Claude 碰测试。如果一项改动能够修改评判它自己的检查，那这个检查就已经失效了。

![信息图：Claude 之所以能测试这款游戏，是因为游戏允许它来玩。第一步，给它入口——带种子的随机性、可单步推进的时钟、自动驾驶；第二步，玩遍所有组合——3 种模式、每种 3 种玩法、4 名滑手，10 秒约 36 趟；第三步，看谁赢下比赛——自动驾驶 4/4、只按向上键 2/4、什么键都不按 0/4，只按一个键就能赢。设定 /goal、修改游戏、再玩一遍。](/images/claude-code/how-i-use-claude-code-to-build-apps/06-goal.jpg)

## 4. 用 Artifacts 来做决定

一份计划书没法告诉我，镜头应该放在 Clawd 身后 3.4 米还是 7 米。让我踩着板子滑上大约五秒钟，答案自然就有了。

所以每当遇到品味问题时，就让它做一个 [Artifact](https://code.claude.com/docs/en/artifacts)——一个由 Claude 从终端或桌面端发布到私有链接的实时页面。

```text
Make an artifact with three cameras for Aurora Woods. Add sliders
for anything you had to guess, and a button that copies my choices
as a prompt.
```

> **提示词大意：** 给 Aurora Woods 做一个 Artifact，放三个机位。凡是你不得不靠猜的地方，都加上滑块；再加一个按钮，能把我调好的选择复制成一段提示词。

有些 Artifact 可以长期存在：你一边构建，Claude 一边自动更新它；另一些则可能是用完即弃的临时工具，只为了快速拍板。

![一个只为单个决定而生的一次性工具：游戏里的三个机位，取自同一次滑行的同一时刻。](/images/claude-code/how-i-use-claude-code-to-build-apps/07-cameras-artifact.jpg)

*一个只为单个决定而生的一次性工具。这是游戏里的三个机位，取自同一次滑行的同一时刻。*

我的同事 Felix Rieseberg [重新设计他的个人网站](https://felixrieseberg.com/made-by-mechanical-means/)时，一共做了大约 25 个原型，又对喜欢的几个额外要了 5 个变体。整个项目用了大约 60 个线程，而且他大部分工作都是在手机上完成的。

但你仍然得亲自玩。Claude 可以告诉你，只按一个键就能跑赢雪崩。可这到底是太简单了，还是对一个圣诞早晨的五岁小孩来说刚刚好——这得由你来判断。

如果是全新的应用，先让它做一个页面，让你可以把主要界面的交互体验从头到尾点一遍，一直改到你满意为止，然后再让 Claude 照着它做出真正的应用。

## 5. 让子智能体互相辩论

我不需要一张智能体的组织架构图。Claude 自己就能搞定任务拆分，而且通常一个智能体就足以把活干完。这篇文章里所有的试玩测试，都是在一个没用任何子智能体的会话里跑完的。当你确实想用多个智能体时，先想清楚该告诉每一个多少信息：

- **如果是支线任务，就给它完整的上下文。** 在终端里，`/subtask` 会启动一个子智能体，它对你整个对话了如指掌，干完活会把结果带回来。或者，如果你想挑战更陡的 U 型池，用 `/fork` 把当前对话克隆成一个新会话。
- **如果是做审查，就几乎什么都别给它。** 一个全新的子智能体完全不知道你的代码为什么“应该”能正常工作，所以直接把应用丢给它，让它想办法弄坏。有一个从没见过我构建过程对话的 Claude 发现：按下 V 切换到 Wide 视角后，暂停菜单里显示的仍然是“Chase camera（追尾镜头）”。`/code-review` 可以帮你在 diff 上做这件事。只是别让它没完没了地跑下去。我们自己的一个 PR 曾在一夜之间经历了[五十多轮](https://claude.dev/blog/solving-code-review-at-anthropic/)审查与修复，最后是作者手动叫停的。如果审了三轮还在挑出问题，就该退后一步，重新考虑方案本身了。
- **如果是大范围普查，就只给它一小片。** 说一句“Use a workflow（使用工作流）”，Claude 就会[写一个脚本](https://code.claude.com/docs/en/workflows)去调度这些智能体，这样山脚下的村庄和山顶就能得到同等的关注。（使用 Pro 的话，在 `/config` 里打开 Dynamic workflows。）

```text
Use a workflow to stress test all nine zones of the mountain: land
upside down, hit rails sideways, pause in midair. Delegate each finding
to a new agent that attempts to disprove it. Output only findings that
can be reproduced.
```

> **提示词大意：** 用一个 workflow 对雪山的全部九个区域做压力测试：倒着落地、横着撞护栏、在半空中暂停。把每一条发现都交给一个新的智能体，让它设法反驳这条发现。只输出能够复现的问题。

最后那两句千万留着，否则你整个下午都会用来核实一堆听起来头头是道的 bug 报告。

![信息图：每个子智能体需要知道多少，取决于它的工作类型。支线任务——把一切告诉它（/subtask 从你当前进度接着干）；审查——几乎什么都别告诉它（全新的子智能体不会轻信你的说法，只看应用本身）；大范围普查——给每个智能体分一片（九个区域各配一个智能体，其他智能体交叉核查每条发现）。](/images/claude-code/how-i-use-claude-code-to-build-apps/08-workflow.png)

## 6. 把 TLA+ 对准你的状态机

有些 bug 只在某种特定的事件顺序下才会出现，而那种顺序之前根本没人试过。

用 TLA+，你只需要定义系统的各种状态，模型检查器就会穷举所有可能的事件顺序。我们很多人没时间学 TLA+，但现在你可以让 Claude 替你写。

Claude Code 的创造者 Boris Cherny 曾用证明语言 Lean 为 Claude Agent SDK 做过类似的事。寥寥几段简短的提示词，就[产出了 16 个带 bug 修复的 PR](https://x.com/bcherny/status/2102543349102338309)。

为了写这篇文章，Claude 用 TLA+ 检查了《Shred The Halls》。它发现“完成一局”和“保存成绩”之间存在一个空档，于是写了一个 18 行的模型，里面立了一条规则：完成的每一局都必须计入成绩。检查器只用了四步就打破了这个规则。

![终端截图：Claude 用 TLA+ 为游戏的画面和存档建模，模型检查器报告不变式 FinishedRunsCount 被违反。随后在浏览器中复现：拿到 496,682 分，保存的最佳成绩却是 0。](/images/claude-code/how-i-use-claude-code-to-build-apps/09-tla-model.png)

当玩家冲过终点线时，会先有三秒钟的庆祝动画，然后才保存分数。如果你在这段时间里暂停并点击“重新开始”，分数就会被删掉。Claude 在浏览器里复现了这个问题：它拿了 496,682 分赢了比赛，结果个人最佳成绩却变成了零。

![示意图：庆祝期间重新开始，成绩从未被保存。预期流程是起点 → 终点线 → 三秒庆祝 → 保存 → 496,682 分；Claude 发现的实际流程是：终点线后暂停并重新开始，保存流程根本没有运行，新的一局在保存之前就开始了，于是最佳成绩为 0。](/images/claude-code/how-i-use-claude-code-to-build-apps/10-score-zero.jpg)

修复它只需要一行代码。这个 bug 在 36 次测试里一次都没出现，因为自动驾驶程序永远不会不耐烦。如果你正在写自动保存、重试或者同步之类的逻辑：

```text
Model the sync logic in TLA+. State the invariants in English.
Reproduce each counterexample in the actual implementation, and only then fix it.
```

> **提示词大意：** 用 TLA+ 为同步逻辑建模。用英文陈述不变式。在真实实现里复现每一个反例，确认能够复现之后再进行修复。

用 TLA+ 处理与顺序有关的问题，用 Lean 证明对所有输入都成立的性质（比如：连击倍率永远不会超过 10，退款金额永远不会超过扣款金额）。不管用哪一种，你测试的都是代码的一个模型，所以模型本身可能是错的。要读懂规则，并且坚持索要复现步骤。

如果你不想碰 TLA+，[属性测试（property tests）](https://claude.dev/blog/how-the-claude-code-team-thinks-about-verification/)也是让智能体保持老实的好办法。写一条你认为不可能失败的断言（“完成的每一局都计入成绩”），然后用 fast-check 或 Hypothesis 这类库生成成千上万组输入，千方百计证明它不成立——包括中途暂停再重新开始的情况。

## 7. 合上笔记本电脑

《Shred The Halls》的预告片一共有 17 个镜头、1,400 帧，是一帧一帧画出来的。这活不需要有人在旁边盯着。这篇文章的所有试玩测试都是在云端跑的。

[云端会话](https://claude.dev/blog/claude-code-in-the-cloud/)的好处在于：你合上笔记本，它们照样继续跑，而且你在任何地方都能回复它们。我很喜欢这种能出门、还能用手机继续推进游戏的感觉。在你还需要对已构建出来的东西不断做出反应时，就用这种方式继续干活；而一旦你清楚“做完”意味着什么，就可以把它交出去了。

![调好刻滑手感，然后把预告片渲染丢到云端。](/images/claude-code/how-i-use-claude-code-to-build-apps/11-cloud-trailer.jpg)

*调好刻滑手感，然后把预告片渲染丢到云端。*

只要你的电脑保持唤醒，本地开发同样可以让你抽身离开。

![对照表：把事情交给云端——终端里先 push，再运行 claude --cloud "render the trailer"；桌面端在会话的 ⋯ 菜单里选择 Continue in cloud。从手机启动本地任务——终端命令 claude remote-control --spawn worktree；桌面端在 Settings → Code 中打开 Let your phone and claude.ai start sessions here。保持本地任务持续运行——macOS 上给命令加 caffeinate -i 前缀；桌面端默认勾选 Keep computer awake while Claude works。](/images/claude-code/how-i-use-claude-code-to-build-apps/12-local.jpg)

![Claude 桌面端设置截图：Settings → Code 中的远程控制、文件夹权限和睡眠相关开关。](/images/claude-code/how-i-use-claude-code-to-build-apps/13-machine-connected.jpg)

把你的机器连接好之后，同一个项目就可以同时使用两种环境。比如，某项任务需要走你的 VPN，或者需要模拟器来验证触控输入，你就可以要求把那个线程放到本机上来跑。

走开之前，务必保护好你的主分支，并配置好自动模式。云端的项目线程不会应用你仓库里的 hooks 或权限规则，所以要把必需的检查放进 CI，并尽量减少共享的密钥数量。关于如何配置，可以先看看 Claude Code 的[最佳实践](https://code.claude.com/docs/en/best-practices)。

对于本地会话，你可以更进一步：给任何无法挽回的操作加上[拒绝规则（deny rules）](https://code.claude.com/docs/en/permissions)，比如丢弃尚未提交的改动。Claude Code 会先检查这些规则，然后才轮到自动模式。

## 8. 把本地会话当作收件箱来管理

有时候，有些事最好在本地跑。我那个没有 GPU 的云端会话里，《Shred The Halls》每渲染一帧要花一到三秒。截个图是够用了，但它没法告诉我雪崩看起来到底流不流畅。

在终端里，运行 `claude agents` 就能看到[所有后台会话的列表](https://code.claude.com/docs/en/agent-view)。你也可以直接输入一项任务来启动一个新会话，它会在动手改动之前先切换到一个全新的 worktree。

![终端截图：Claude Code 的 claude agents 列表。Ready for review：aurora 已提交带前后对比画面的 PR；Needs input：ghost rider 正在问你要最快单圈还是最高分；Working：avalanche stutter 正在分析 GPU 上的雪粒，ios touch 正在模拟器里测试刻滑和抓板，rival pace 正在和一个只按向上键的玩家竞速；Completed：pause menu 复现了 2 个 bug 并添加了失败测试。](/images/claude-code/how-i-use-claude-code-to-build-apps/14-claude-agents.png)

在[桌面应用](https://code.claude.com/docs/en/desktop)里，Claude 可以读取你的其他本地桌面会话，并给它们发消息。所以你可以问其中一个：“我有哪些会话需要我出手？幽灵滑手和对手配速这两项改动会不会冲突？”然后按住 Option 点击某个会话（Windows 和 Linux 上是 Alt），把它在分屏视图里打开。

![桌面应用截图：Aurora 会话回答了问题，旁边又打开了负责 iOS 触控的会话，里面也有它自己的问题在等着你。](/images/claude-code/how-i-use-claude-code-to-build-apps/15-aurora-ios-touch.jpg)

*“Aurora”回答完问题，旁边又打开了负责“iOS 触控”的会话，它的问题正在那儿等着你。*

下面这些做法能让本地体验更上一层楼：

- 把开发用的 `.env` 文件列进 `.worktreeinclude`，这样[新的 worktree](https://code.claude.com/docs/en/worktrees)在首次创建时就会自带这个文件。
- 让 Claude 给每个 worktree 分配独立的端口和数据库，免得某个会话开开心心地跑到另一个会话里“验证雪崩”。
- 如果你希望新的 worktree 基于你尚未推送的提交、而不是远端的默认分支，就把 `worktree.baseRef` 设为 `"head"`。
- 如果你在一个信得过的仓库里，可以在前台终端会话里运行 `/ship` 来收尾。Claude 会[创建一个 PR](https://code.claude.com/docs/en/ship-command)、审查它，一路摆平 CI 失败和评审意见，直到它准备好由你合并。

我仍然希望[由人来阅读](https://claude.dev/blog/solving-code-review-at-anthropic/)或核实（借助 Claude 提供的证据）任何有风险的东西，以及任何会被其他代码照搬的模式。

![信息图：改动风险越高，越需要人来把关。菜单里的错别字——容易撤销：Claude 用测试、/verify 和 /code-review 检查，无人需要过目，检查通过即可合并。新的刻滑手感——会改变游戏手感：Claude 同样全部检查，但合并前需要你亲自上手滑一滑——还够快吗？新的存档格式——可能抹掉所有玩家的滑雪板：Claude 同样全部检查，合并前需要你阅读代码——旧存档还能加载吗？](/images/claude-code/how-i-use-claude-code-to-build-apps/16-worktree.jpg)

## 9. 放手让它压缩上下文

当对话变得很长时，Claude 会用一份摘要替换掉原有内容，然后继续干活。在目前的 100 万 token 模型上，这默认会在[大约 40 万 token 的时候](https://code.claude.com/docs/en/model-config#compaction-near-400k-on-a-1m-model)发生，我建议这块保持默认，别去动它。

摘要的问题在于会丢掉一些细节——不过大多数情况下问题不大。所以你要问自己：一个全新的会话能不能仅凭磁盘上现有的东西接着干？我是偶然测到这一点的。那个试玩《Shred The Halls》的会话手上有全部游戏文件，却没有我们的任何对话记录，它几分钟之内就能上手滑起来。

它找不回来的是背后的原因。游戏存档用的键名是 `clawdmus`，但没有人记录过为什么叫这个。可如果你为了跟游戏标题对齐而把它“清理干净”，所有玩家已经解锁的滑雪板都会丢失。根目录的 `CLAUDE.md` 在每次压缩之后都会被重新加载，所以我会在里面留一条备注：

```text
On long tasks, keep a NOTES.md with the goal, what we decided and why, what didn't work, and what's next. Go read it after you compact.
Don't rename the clawdmus save key. Existing saves depend on it.
```

> **提示词大意：** 做长任务时，维护一个 NOTES.md，写清目标、我们做了哪些决定以及为什么、哪些路没走通、下一步是什么。上下文压缩之后先去读它。不要重命名 `clawdmus` 这个存档键，现有存档全靠它。

这些笔记在你切换到云端时、或者周一回来上班时同样帮得上忙。如果你从一开始就不想把局面搞乱，可以用 `/btw` 问支线问题，用 `/rewind` 撤销一段跑偏的弯路，而不是跟它争辩。你还可以告诉 Claude 你接下来打算做什么：`/compact keep the carving and camera decisions, the trailer is next.`（压缩时保留关于刻滑和镜头的决定，下一步是预告片。）

有时候弯路走得太远，已经撤不回来了。那我就把这个构建扔掉：让 Claude 把学到的东西写下来，然后带着一段更好的开头提示词开启一个新会话。

## 10. 让 Claude 帮你打造自己的配置

当你希望 Claude Code 还能多做点什么时，把想法描述出来，[向它要一个 mod](https://claude.dev/blog/getting-started-with-claude-code-mods/)。Mod 在终端和桌面端都能用。

比如，我让 Claude 做了 Blast Radius：它会在执行一条危险命令之前按下暂停，并展示这条命令将会改动什么；还有 Token Weather，它是我的上下文窗口的“天气预报”。（对，我知道自己刚说过要让上下文自己压缩。我只是喜欢在上路之前先看看天气而已。）

![终端截图：Token Weather 显示在提示词输入框上方。三个子智能体接手雪崩问题，它们的工作不会进入主上下文。](/images/claude-code/how-i-use-claude-code-to-build-apps/17-token-weather.png)

*Token Weather，显示在提示词输入框上方。三个子智能体接手雪崩问题，它们的工作不会留在主上下文里。*

如果你同一件事要做好几遍，那就把它自动化。同一个问题你已经纠正过两次？那就写一条 lint 规则。当一个 bug 从你眼皮底下溜过去时，问问自己：本该是哪项检查抓住它？然后让 Claude 在修复的同时把这项检查也加上。发现自己翻来覆去发同一段提示词？那就用定时任务，连第一条提示词都不用你亲手发。这是给《Shred The Halls》安排的“滑雪巡逻队”：

```text
/schedule every night, ride Shred The Halls with every rider in every
mode. If anyone gets stuck or a high score doesn't save, open a PR
with a repro and a fix. Otherwise stop.
```

> **提示词大意：** `/schedule` 每天晚上，用每一名滑手、每一种模式去玩《Shred The Halls》。如果有人卡住，或者高分没能保存，就开一个 PR，附上复现步骤和修复方案。否则就停止。

Claude 不可能把每个修复都做对。如果你一早醒来看到一个自己绝不会合并的 PR，就把 Claude 缺的东西补到上面的提示词里，好让它第二天晚上知道该怎么做。另外，每当有新模型发布，就运行 `/doctor prompt-audit`，找出那些可以从你的配置里删掉的过时指令。

## 今晚就试试

胆子大一点！挑那个你一直拖着没做的大任务。

给它一段话解释清楚你要什么，要它录一段演示视频，然后你就可以去睡了。第二天早上，想想你原本打算发的第二条消息是什么，然后问 Claude：它当初需要什么，才能不用你出手、自己走到那一步。

![Pangram 文本分析徽章：Human-Written（人类撰写）——AI 占 3%，AI 辅助占 0%，人类占 97%。分析表明本文大部分内容由人类撰写。](/images/claude-code/how-i-use-claude-code-to-build-apps/18-try-tonight.png)

* * *

译稿说明：原文配图中的界面文字为原图自带，未作改动；英文提示词代码块保留原文，下方附中文大意供阅读参考。本文译稿来自 [fisherdaddy.com](https://fisherdaddy.com/posts/how-i-use-claude-code-to-build-apps/)（小小翻译家），在此基础润色整理；原作者为 [Addy Osmani](https://x.com/addyosmani)，原文见 [How I use Claude Code to build apps](https://x.com/addyosmani/status/2132737146096353512)。
