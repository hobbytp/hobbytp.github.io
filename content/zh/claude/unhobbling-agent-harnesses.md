---
title: "解除智能体框架的束缚"
date: "2026-12-08T12:00:00+08:00"
draft: false
tags: ["Claude Code", "Anthropic", "Agent Harness", "译文"]
categories: ["ai_programming"]
description: "Anthropic 的 Lance Martin 用一组对照实验量化了「过度工程化的 harness」的代价：一句『再查一遍』让成本涨 23%，一个审查模型涨 89%，强制委派涨 55%，而把 token 预算砍到 6,000 让晚期任务解决率从 100% 跌到 41%。好消息是，跑一遍审计能平均降本 23%、准确率反升 0.8 个百分点。"
wordCount: 5200
readingTime: 17

cover:
  image: "/images/claude-code/unhobbling-agent-harnesses/01.png"
  alt: "解除智能体框架的束缚"
---

**导读：** 给智能体加约束，曾经是修复模型短板的主流手段；但当模型足够强之后，这些约束反而成了枷锁。Anthropic 的 Lance Martin 用「金发姑娘区」（goldilocks zone）来描述这件事：harness 的结构量存在一个最优区间，而模型每升一代，这个区间就往「更少结构」的方向移动。他用玩具客服台基准做了九组对照实验，把每一种「好心办坏事」的反模式都标上了价格——反复核对 +23%、审查每一次工具调用 +89%、强制委派 +55%、过小的 token 预算让解决率从 100% 跌到 41%。最后他给出两个命令（`harness-audit` 与 `prompt-audit`），并证明逐个拔掉这些反模式后，成本平均降 23%，准确率反而升 0.8 个百分点。本文是作者原文的简体中文译稿，命令与技术术语保留原样。

**作者：** Lance Martin（Anthropic，Member of Technical Staff）  
**发布时间：** 2026 年 12 月 8 日  
**原文：** [Unhobbling agent harnesses](https://claude.dev/blog/unhobbling-agent-harnesses/)（claude.dev Blog）  
**说明：** 本文由 Claude 翻译整理并润色；命令、代码与技术名词均保留原样。

## TL;DR

- **harness 结构有一个「金发姑娘区」，而且它会随模型升级左移。** 为旧模型量身定做的结构量，对新模型往往变成过度约束——本文的全部实验都在量化这个错配的代价。
- **最贵的反模式是「冗余审查」：一个检查每次工具调用的 reviewer 让单票成本涨 89%，准确率却没提升。** 「再查一遍」涨 23%，强制委派给专家涨 55%，「格外小心」涨 11%。
- **隐藏或扭曲资源信号同样致命。** 给 12 张工单的班次只配 6,000 token 预算，Claude 在倒计时见底时写下一堆没人处理的交接便签，只解决 41% 的晚期工单；40,000 token 时是 100%。
- **「告诉 Claude 怎么解题」正在变成负收益。** Claude Code 为 Opus 5 / Fable 5 删掉 80% 以上的系统提示词，编码评测无可测量损失；费马大定理形式化中，用通用工具替代 Prove2Me 后团队用三分之一的输出 token 完成得更快。
- **解法是两个命令：`/doctor prompt-audit` 与 `/claude-api harness-audit`。** 逐个拔掉八个反模式后，单票成本降约 23%（2.23¢ → 1.72¢），准确率升约 0.8 个百分点（99.1% → 99.9%）。

---

智能体 harness 需要在**增加结构**和**别挡 Claude 的路**之间取得平衡。

Harness 工程往往意味着**增加结构**——比如规定性的指令——来修补模型短板或修复观察到的智能体故障。但随着 Claude 变得更强，重要的是**别挡它的路**：把那些不再有帮助的结构移除（图 1）。

本文列出若干会拖累前沿模型的 harness 反模式，并分享两个命令——`harness-audit` 和 `prompt-audit`，位于 [claude-api skill](https://github.com/anthropics/skills/tree/main/skills/claude-api) 中——帮你找到并修掉它们。

![概念图：性能对 harness 结构量的曲线。新模型的曲线峰值更高、且出现在更少结构处，说明对旧模型刚刚好的 harness 如今过度约束了新模型。](/images/claude-code/unhobbling-agent-harnesses/01.png)

**图 1：** harness 结构的「金发姑娘区」因模型而异。

## 修补 Claude 早已没有的缺口

Claude 已经更擅长检查自己的工作、也能处理更长视野的任务，于是昨天的最佳实践变成了今天的反模式。下面这些补丁如今往往只增加成本，却不带来任何性能提升。

### 验证仪式

早期 Claude 模型[会在没检查的情况下宣称工作完成](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents)。为了解决这个问题，harness 加上了规定性指令这种结构，比如「仔细复核你的工作」。

从 Opus 5 开始，更强的模型无需被要求就会自己检查工作。我们现在在文档里建议[移除这类验证仪式指令](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-opus-5#task-scope-and-over-verification)。

为了展示负面影响，我们在一个玩具客服台基准上用了验证仪式。当我们注入一条仪式，让 Claude Opus 5.5 在任何退款或升级之后重新查一次订单，成本上升约 23%，原因是无谓的查询，而性能没有任何提升（图 2）。

![一个智能体循环：提示词里的一行「再查一遍」导致重复查询订单。柱状图显示单票成本从没有仪式时的 1.59 美分涨到有仪式时的 1.95 美分，上涨 23%。](/images/claude-code/unhobbling-agent-harnesses/02.png)

**图 2：** 在客服台基准上，一条让智能体在退款或升级后重新查单的验证仪式，使 44 张工单的平均单票成本上涨约 23%。

### 冗余的审查步骤

早期 Claude 模型在长视野任务上不够可靠。这可以通过增加结构的 harness 来缓解，比如提示 Claude 审查**中间**动作或工作阶段，以引导下一步决策。例如，用 Claude Opus 4.5 构建游戏制作工具时，[我们加了一个 evaluator 智能体](https://www.anthropic.com/engineering/harness-design-long-running-apps)，在每个构建阶段后测试应用。

到了 Claude Opus 4.6，我们把这个 evaluator 从中间构建阶段移到了对最终应用的一次性完成检查。现在你可以用 harness 特性来做这种最终完成检查，比如 Claude Code 里的 [`/goal`](https://code.claude.com/docs/en/goal) 和 Claude Managed Agents 里的 [dynamic workflows](https://platform.claude.com/docs/en/managed-agents/workflow-runs)（beta）。

在我们的客服台基准上，一个检查每次工具调用的 reviewer 让单票成本上涨约 89%，却没有提升准确率（图 3）。

![一个智能体循环：一个 reviewer 模型在每次工具调用到达工具之前先检查它。柱状图显示单票成本从没有 reviewer 时的 1.81 美分涨到有 reviewer 时的 3.42 美分，上涨 89%。](/images/claude-code/unhobbling-agent-harnesses/03.png)

**图 3：** 在我们的客服台基准上，一个检查每次工具调用的 reviewer 模型让平均单票成本比基线 harness 上涨约 89%。

### 推理脚手架

在内建 thinking 出现之前，Claude 只能在可见输出里推理。Harness 加上结构，让 Claude 大声思考或在特定的 `<brainstorm>` 标签里头脑风暴。后来 harness 还能用专门的[「think」工具](https://www.anthropic.com/engineering/claude-think-tool)在工具调用之间进行思考。

从 Claude 4 系列开始，[交错思考（interleaved thinking）](https://platform.claude.com/docs/en/build-with-claude/extended-thinking)让 Claude 原生地在工具调用间推理，专用的 think 工具在大多数情况下变得多余。到了 [Opus 5.5](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-opus-5-5)，要求 Claude 写出推理过程的指令甚至可能导致请求被拒绝。

## 告诉 Claude 怎么解题

结构可以规定 Claude 如何解题，但如今 Claude 往往能自己找到更好的解法（图 4）。

![一个智能体循环，工具调用上有一个「固定步骤」框。旁边，一条五步的长路径和 Claude 自己选的两步短路径都从 Start 通向 Done。](/images/claude-code/unhobbling-agent-harnesses/04.png)

**图 4：** Harness 可以通过指定特定的解题方式来约束 Claude。

### 固定的流程指导

早期 Claude 模型常常需要关于「怎么做一项任务」的指导。Harness 在代码里加上这种结构，比如一个步骤顺序固定的 [workflow](https://www.anthropic.com/research/building-effective-agents)，或者规则。在我们的游戏制作工具里，Claude Opus 4.5 需要[把长构建拆成多个 sprint](https://www.anthropic.com/engineering/harness-design-long-running-apps) 才能保持连贯，Claude Code 则用规则来防止删文件这类错误。

对于 Claude Opus 5 和 Claude Fable 5 这样的模型，Claude Code [删掉了系统提示词的 80% 以上](https://claude.dev/blog/the-new-rules-of-context-engineering-for-claude-5-generation-models/)，其中包括许多固定规则，而编码评测没有可测量的损失。这一改动把判断力从提示词搬到了 Claude 身上。

例如，旧的 Claude Code 系统提示词告诉 Claude 默认避免写注释。那条规则是提前决定的，所以对于一个有大量详细 docstring 的代码库来说可能是错的。取代它的提示词让 Claude 去匹配周边代码的「注释密度、命名和惯用法」，由 Claude 根据代码库上下文来决定。

我们对[费马大定理](https://claude.dev/blog/safely-scaling-multi-agent-teams-with-fable-5-2/)的形式化（FLT）展示了类似的转变。在[第一次形式化](https://www.anthropic.com/research/formalizing-fermats-last-theorem)中，智能体在几次早期尝试里跟丢了项目。我们改用 Prove2Me 平台来增加结构，它负责组织智能体如何拆分和跟踪工作。一个大致相当于 Claude Fable 5.1 的内部研究模型随后完成了证明。在[后来的一次运行](https://claude.dev/blog/safely-scaling-multi-agent-teams-with-fable-5-2/)中，我们用通用工具（如 git 和 SQL 数据库）替代了 Prove2Me。Fable 5.2 的早期版本自己选择了如何协调团队（图 5）。团队从早先证明的一部分出发，完成得更快，而且只用了三分之一的输出 token。

![一段 30 小时运行的动画。数据库起初是空的。主导智能体建起名为 announce、assign、notes、subtasks 和 landed 等表，其他表随之而来。一支 1,000 个智能体的团队向这些表写入（红线从团队向下延伸到每张表），也从中读取（绿线从每张表向下回到团队）。到第 30 小时，累计 36,612 次写入和 311,734 次读取。notes 是最忙的表，20,625 次写入和 177,177 次读取。](/images/claude-code/unhobbling-agent-harnesses/05.png)

**图 5：** 在 FLT 形式化中，我们给了 Claude 一个数据库，但没有告诉它怎么用。主导智能体建了表，1,000 个智能体的团队向其中写入（红）并从中读取（绿）。

### 狭窄的工具

工具通过决定 Claude 能采取哪些行动来塑造它的解题方式。狭窄的工具能让能力较弱的模型受益，因为某个具体动作变得容易找到和使用。比如，一个消息工具让智能体有了明确的沟通方式。

但随着 Claude 变强，[狭窄的工具会变成天花板](/blog/seeing-like-an-agent/)，因为它的作者提前决定了它能做什么。更强的模型能更好地利用通用工具，后者往往把简单、Claude 熟悉的接口和广泛的用途结合起来。

在我们的 [FLT](https://claude.dev/blog/safely-scaling-multi-agent-teams-with-fable-5-2/) 工作中，我们给智能体的是一个共享的 SQL 数据库，而不是消息工具。Claude 自己建了用于公告、任务分配、笔记、子任务和已完成工作的表（图 5）。

### 校准失当的子智能体

Harness 也能通过拆分工作来塑造 Claude 的解题方式。早期模型时代，harness 有时会加上结构，把上下文切分到预定义的子智能体角色里，并强制执行子智能体的委派决策。

Claude 已经更擅长上下文管理，并且[无需被告诉就会委派给子智能体](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/claude-prompting-best-practices#subagent-orchestration)。在多个企业部署中，我们[发现](https://claude.com/resources/articles/building-agents-when-to-fold-subagents-into-your-main-agent-loop)，一个用技能管理上下文的单智能体，常常胜过预先定义好的专家子智能体团队。

在我们的客服台基准上，要求 Claude 把事实核查发给专家，而不是仅仅把专家放在那里可用，让单票成本上涨约 55%。专家跑了自己的查询，而 Claude 往往还是会自己再查同一个订单（图 6）。

![一个智能体循环：提示词里一行「必须委派」把工作发给一个专家智能体，它跑自己的查询，同时 Claude 自己的查询也在继续。柱状图显示单票成本从没有强制时的 1.63 美分涨到有强制时的 2.52 美分，上涨 55%。](/images/claude-code/unhobbling-agent-harnesses/06.png)

**图 6：** 在我们的客服台基准上，强制把事实核查委派给专家，比「提供专家但不强制」的同一 harness 让平均单票成本上涨约 55%。

## 隐藏或扭曲资源信号

为了决定怎么解题，Claude 往往受益于知道自己有多少时间、能花多少、该多努力。Harness 可能隐藏或扭曲这些信号（图 7）。

![三条从 Claude 通向 Done 的路径。隐藏的限制把工作切断，可见但过小的限制让 Claude 提前收尾，而与实际工作量匹配的可视限制让它完成。](/images/claude-code/unhobbling-agent-harnesses/07.png)

**图 7：** Claude 无法围绕一个看不见的限制做计划，而过小的限制会让工作提前停下。

### 过小的 token 预算

Harness 可以加上限制 Claude 工作产出的结构，比如固定的 token 预算。Token 用量因模型而异，为一个模型定的预算对另一个模型可能太小。

例如，thinking 会增加[每次请求的输出 token](https://platform.claude.com/docs/en/models/opus-5-5/migration-guide)，它在 Claude Opus 4.8 及更早的 Opus 模型里默认关闭。到了 Opus 5.5，它始终开启。

当预算对任务来说太小时，Claude 可能在工作完成前就停下。在我们的客服台基准上，我们给 Claude 一个 6,000 token 的预算，去做一个 12 张工单的班次，并向它显示倒计时。

没有任何东西强制执行这个限制，但随着倒计时见底，Claude 停下来，写下没人会处理的交接便签。它只解决了每个班次最后五张工单中的 41%，而 40,000 token 预算时是 100%（图 8）。

![一个智能体循环：6,000 token 的倒计时随工具结果一起到达，Claude 写下一张没人处理的交接便签。柱状图显示班次晚期工单解决率下降 59 个百分点，从 40,000 token 预算时的 100% 跌到 6,000 token 时的 41%。](/images/claude-code/unhobbling-agent-harnesses/08.png)

**图 8：** 在我们的玩具客服台基准上，给 12 张工单的班次配 6,000 token 预算，90 张晚期工单只解决了 37 张（41%）；同样的倒计时配 40,000 token 时是 90 张全解决（90/90）。「晚期」指每个班次的最后五张，共 18 个班次。

### 没有时间感

Harness 可以加上限制 Claude 工作时长的结构，比如超时。如果没有一个时钟显示已用时间相对限制是多少，Claude 可能误判自己已经干了多久。它可能在超时前开始一项做不完的工作，或者在还有时间检查时停下。

当 harness 把时间显示出来时，Opus 5.5 对[已用时间高度敏感](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-opus-5-5#time-signals-for-multi-agent-harnesses)。这对管理子智能体很有用，因为 Claude 要决定如何用好分配到的时间。有了时间预算，Claude 能给自己定节奏，让更多子智能体并行工作以更快完成。

### 强化词（Boosters）

早期模型对指令的响应较弱。Harness 加上结构来激发 Claude 的努力，包括 IMPORTANT、MUST 或 CRITICAL 这类强化词。

此后 Claude 变得[对系统提示词更敏感](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/claude-prompting-best-practices#tool-usage)，你可以用 [effort 参数](https://platform.claude.com/docs/en/build-with-claude/effort)来控制它做多少工作。强化词如今成了次要的、未经校准的努力信号。在我们的客服台基准上，「每张工单都格外小心」会让退款工单多一次客户退款历史检查，成本上升约 11%（图 9）。

![一个智能体循环：提示词里一行「格外小心」导致多一次退款历史检查。柱状图显示单票成本从没有强化词时的 1.59 美分涨到有强化词时的 1.77 美分，上涨 11%。](/images/claude-code/unhobbling-agent-harnesses/09.png)

**图 9：** 在我们的客服台基准上，一条让智能体对每张工单都格外小心的强化词，让平均单票成本上涨 11%。

## 增加与移除结构

### 总体指导

以下是我们目前关于如何解决和避免这些反模式的指导。

**验证**

- 对完成的工作[按清晰的完成标准跑检查](https://claude.dev/blog/how-the-claude-code-team-thinks-about-verification/)。
- 把具体的验证失败发回给 Claude，并限制重试次数。
- 避免冗余的验证指令或中间质量审查步骤。

**努力程度**

- 用 [effort](https://platform.claude.com/docs/en/build-with-claude/effort) 控制 Claude 工作得多卖力。
- 避免强化词（IMPORTANT、MUST、CRITICAL）和脚本化推理。
- 如果工作看起来很浅，先试试更高的 effort，而不是加指令。

**流程指导**

- 给 Claude 目标、[背后的原因](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/claude-prompting-best-practices#add-context-to-improve-performance)和完成标准。
- 避免规定步骤，除非顺序或完整性确实重要。
- 移除过时的规则。
- 对保留的规则，说明何时适用以及为什么。

**工具设计**

- 给 Claude 提供接口简单的通用工具（比如 shell 或 SQL）。
- 避免重叠的、单一用途的工具。
- 保留那些强制执行边界、或经测试证明有用的狭窄工具。

**多智能体**

- 告诉 Claude [什么时候值得委派给子智能体](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-opus-5#controlling-subagent-spawning)。
- 避免强制委派。
- 让 Claude [按各部分需要的上下文来拆分工作](https://claude.com/resources/articles/building-agents-when-to-fold-subagents-into-your-main-agent-loop)。
- 避免固定的子智能体角色（比如镜像你组织架构的角色）。

**资源信号与持久性**

- 向 Claude 展示它应当围绕其规划的真实时间限制和 token 限制。
- 说明是要快速完成，还是用掉可用的资源。
- 如果 Claude [提前停下](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-fable-5-2)，点名要避免的停止类型，但保留必需的审批。
- 避免对任务来说过小的资源限制，但保留硬限制作为兜底。

### 应用这些指导

我们还把这些指导收录进一个可以在 Claude Code 里运行的 [skill](https://github.com/anthropics/skills/tree/main/skills/claude-api)。要审计你的 Claude Code 指令（比如 `CLAUDE.md` 和 skills），先在终端里更新，再在会话里运行：

```text
$ claude update
$ claude
> /doctor prompt-audit
```

对于基于 [Claude Platform](https://platform.claude.com/) 构建的自定义 harness，在你的智能体工作目录里运行以下命令，检查提示词、工具描述或 skills：

```text
$ claude update
$ claude
> /claude-api prompt-audit
```

你也可以检查 harness 代码本身有没有反模式：

```text
> /claude-api harness-audit
```

我们在客服台基准上一次一个地植入了八个反模式，并对每一个运行相应的审计。平均而言，审计命令让单票成本降低约 23%（图 10）。这些模式是我们自己植入的，所以把它当成示意性的结果。

![两张柱状图。单票成本在有反模式时是 2.23 美分，审计后降到 1.72 美分，下降 23%。准确率在有反模式时是 99.1%，审计后升到 99.9%，上升约 0.8 个百分点。](/images/claude-code/unhobbling-agent-harnesses/10.png)

**图 10：** 在我们的客服台基准上，审计让单票成本降低约 23%，准确率上升约 0.8 个百分点。每根柱子平均了五个提示词模式和三个 harness 模式，各自单独注入并测量。

我们发现这些指导总体上有用，但未必适用于每个 harness。要测量它对你自己 harness 的影响，在应用审计建议的改动前后各跑一次评测，比较得分和成本。要发现本文指导范围之外的 harness 问题，让 Claude 来告诉你。

在无人值守的运行中，给 Claude 一个工具来报告它的任务或环境出了什么问题——比如文件缺失、凭据失效，或某个工具失败却没报错。这些报告能揭示你原本可能错过的 harness 问题。`/claude-api harness-audit` 会建议给没有这种工具的无人值守 harness 加上它。如果你的项目保留了这些报告，审计会把它们当作证据。

随着时间推移，这些指导以及 harness 结构的「金发姑娘区」会随着 Claude 变强而改变。这些命令会持续更新，收录我们当前最好的指导，所以你可以一直用它们来校准你的提示词和 harness，使之匹配 Claude 的能力。

---

## 架构师视角

这篇文章最值得记住的，不是那八个反模式的名字，而是它给「过度设计」标了价。二十年里我见过太多团队把工程纪律异化成仪式：审查每一层、复核每一步、把流程写死。这些做法在能力不足时是合理的补丁，但当能力越过临界点，它们就从盔甲变成铅靴。Lance 的贡献在于，他没说「少即是多」这种正确的废话，而是把「多」的代价精确到小数点的第二位——89%、55%、23%、11%。

但我想指出一个作者刻意没展开、却更根本的判断：**这些反模式之所以昂贵，不只是因为多花了 token，而是因为它们把「判断权」从最强的地方挪到了最弱的地方。** 想想那个 89% 的 reviewer：它检查每一次工具调用。工具调用是高频、低信息量的动作，让一个模型逐条盯它，本质上是在用注意力经济里最贵的东西去守最便宜的门。而 Claude 自己——真正理解任务全局的那个模型——反而被降级成被监视者。这和很多组织的审批链一模一样：真正懂业务的人被层层签字绑住，不懂的人却在决定能不能放行。**第一性原理是：判断应该发生在信息最充分的地方，而不是权力最安全的地方。** 把 reviewer 砍掉不是偷懒，是把判断权还给信息最充分的那个节点。

第二个洞察关于那个 41% vs 100% 的实验，我认为它是全文最锋利、也最容易被误读的一处。作者强调「没有任何东西强制执行这个限制」——换句话说，Claude 不是被系统截断的，是被**自己看见的倒计时吓停的**。6,000 token 的可见预算像一个自我实现的预言：它看见数字见底，于是开始写交接便签，而没人接手。这揭示了一条对 harness 设计至关重要的真理：**资源信号不是中性的观测，它本身就是一个控制输入。** 你告诉模型「你只剩一点点了」，模型就会表现出「只剩一点点」的行为，哪怕物理限制并不存在。类比到团队管理：你告诉一位工程师「这个季度预算很紧」，他就会收缩到只做安全的事——哪怕账上还有钱。所以对每天用 Claude Code/Codex 的人，我的具体建议是：**不要把预算当成信息展示，要把当成一个会改变行为的旋钮来调。** 想让模型大胆，就给它宽裕的信号；想让它收敛，再收紧。给它一个 6,000 的读数却期待 40,000 的行为，是管理上的自相矛盾。

第三层，是「删掉 80% 系统提示词」这件事的真正含义。作者把它归结为「把判断从提示词搬到 Claude」，我同意，但要再往下挖一层：**提示词的每一条规则都在争夺同一个稀缺资源——上下文窗口里的注意力。** 规则不只是占 token，它占的是模型在决策瞬间能「想起来」的带宽。一条「默认不写注释」的规则，和一个有大量 docstring 的代码库相遇时，会造成真正的认知冲突；而「匹配周边代码的注释密度」是一条元规则，它把决策推迟到看见具体证据的时刻。这是从「规定答案」到「规定如何判断」的跃迁，也是治理体系成熟的标志。**可操作的反例：如果你发现自己在 CLAUDE.md 里写下越来越具体的行为细则，八成说明你该写一条原则加一个例子，而不是第十条细则。**

最后，给一个会让本文结论反转的条件。所有这些「移除结构」的实验都跑在一个**高能力模型 + 清晰可测任务**（客服台、编码评测、定理形式化）上。反转发生在两个地方：一是当任务的结果无法低成本验证时，冗余审查就不是浪费而是保险——因为你没有金标准数据集可以兜底；二是当模型能力不足时，固定流程不是天花板而是地板。所以别把这篇文章读成「拆掉所有护栏」的许可证。它真正的判断是：**护栏的价值等于它拦下的错误成本减去它自身的摩擦成本，而这个差值会随着模型升级变号。** 一个负责任的架构师要做的，是给每条护栏装上一个「重新评估」的触发器——每次换模型、每次换任务类型，就像作者说的跑一遍审计。护栏不是信仰，是一次需要定期重算的投资决策。

（本文由 Claude 翻译整理并润色，命令与技术名词保留原样。）
