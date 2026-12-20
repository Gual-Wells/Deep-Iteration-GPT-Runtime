# DIGR Codex 6.2.0 · 2026-12-20

- 主线按需直接使用论文池、多联数据库、论文海选、OpenAI Delegate 和 Vultr。任务预览与统一入口提供同一份目录，免去逐项点名。未使用的项目不增加凭据检查和网络请求。
- 新增 Vultr 区域与价格查询、临时作业、并行槽位、结果回传、任务预算、到期看守和销毁回查。创建结果不明时先对账，旧机器不纳入新任务。
- 版本执行器校验附属项目文件。历史任务继续使用原固定版本。

# DIGR Codex 6.1.0 · 2026-12-20

- 正式任务授权 Main 按需选择每个未指定参数和相应分工。用户指定的值、预算、撤销与停止优先。普通对话、帮助、无效输入及历史任务保留各自边界。
- 复合任务按各职能实际需要安排。开放研究默认启用独立挑战、异质探索、意图审视和争点复审。已选 D、V 各自核对真实返回与 Main 的处置。独立条件受限保留欠项。
- 支持无副作用预览、逐项选择来源、工作和来源时长、第二层按模型设额、登记本人文件出口。计划变化与用户原话分开保存。独立 0 仅禁第一层。

# DIGR Codex 6.0.1 · 2026-12-20

- 默认在线获取使用固定完整 SHA 的 GitHub Contents API。网络中断、服务临时不可用时可通过同 SHA 的 Raw 取得同一文件。分支不一致、来源不可信或内容验证失败直接报错。修复本机 Raw 连接不可用造成的启动失败。已经启动的任务仍按原 pin 执行。

# DIGR Codex 6.0.0 · 2026-12-20

- 现行入口仅 L4。退役单 Chat、新建套件和 Chat MCP。原版按精确 pin 继续。
- 由实际选择、竞争解释和区分依据安排研究。用户明确数量独立核对，计划估计可修正。新增盲派发包、Main 采纳依据、按问题选择来源深度和社区失败案例。移除推算硬时长。
- 观察员可为真实动作写解读，编辑范围只传选定公开稿。独立返回待处置，正式交付前读回未播原文，开始探索与补转不使原回执失效。

# 3.0.0 — Continuous Main / L4 / L1.4 (2026-12-01)

- Default continuous Main research and production, qualitative intensity tiers, explicit numeric/time requirements preserved, source independence stated separately.
- Complete standalone single-Chat L1.4, public research checkpoints, source-bound Main handoff and real artifact application/reconciliation bridge.
- Task-selected external authors, Main-owned Paper Pool research, issue-based responsive review with bounded routine supplements/reconsiderations and decisive-evidence/inference reopening.
- Schema-4 task-sized result bodies and material progress; retained original pin, resource, stop, file-delivery and unknown-outcome boundaries.
- Frozen pre-3.0 parsers, L3 workflows, original courts and return schemas keep their version semantics. Local behavior tests do not claim model-quality gains.

# Changelog

## Codex / Chat 5.0.0 · 2026-12-17

- Codex 通道保留连续 Main，按工作线核对有效决定、实际候选与最终提交。版本选择、外部费用与旧任务沿原边界。
- L4 引入宿主派发和真实公开返回核对，S 按问题分面，F 按项目与采用材料，计划检查实际委托并支持原子批量登记。
- L1.4 合并正式提交入口，区分研究、处置、等待、补转及确认，恢复同源 Chat 规约与五档参考。
- 主线观察按片接续，外部原文由宿主逐批投递。恢复、补转与迟到确认共用原内容游标。

## Codex / Chat 4.0.1

- 实际原生工作阶段和外部公开增量进入同一任务的宿主发布队列。真实会话的公开评论经回读才推进游标，已结束的外部原文按实际状态补转。
- 正式正文与正常关闭等待可验证的公开投递。读取、保存批次和补转回执独立于成品指纹。真实用户停止和取消仍可立即生效。
- `host run` 用已取得的完整 pin 选择经过文件核验的执行器。旧分发缺少相应规则时无法替新版任务发起协作。Main 继续决定主线研究和成果取舍。
- 候选合入现行通道的多数据库、容量分配和资源归属。

## Codex / Chat 4.0.0

- 恢复任务推导与量化档位参考，显式要求、宿主实际能力与授权仍分别按来源决定。
- L4 保留连续 Main，由独立工作者承担 D/V、专门协调外部调用，并经实际返回及 Main 处置后收敛。
- L1.4 提供绑定的正式正文门槛、命令行与 MCP 入口，支持有真实回调的宿主续接。时间只接受显式硬下限。
- 正常正文与结束检查当前任务责任、候选、协作处置、复审及交付。降级或异常按保留证据和真实执行状态处理。

## Codex / Chat 3.2.0

- 调用头新增独立 `0`，只关闭第一层外部协作。首发、U1 外部意图审视、议会以及已准备请求在实际发送前均使用当前权限。
- 第二层模型授权仍由同一调用头中的模型参数决定。普通补充沿用当前选择，旧任务沿原 pin 恢复。

## Codex / Chat 3.1.0

- 重写完整 L1.4，把下一项实际工作、当前候选、关键欠项及结束条件纳入执行主干；手机/网页短核与全文同源，不依赖旧 3.0 或 A1 叠加。
- 明确 F 的机制与使用依据、D/V/R 实质工作、C1 对已知责任缺口的修复，以及执行事实与自述的区别；保持连续 Main，不恢复固定隔离或庭审形式。
- 正常恢复、Main packet、Chat packet 与 return close 共用既有工作状态。3.1+ 的已知 pending/unhandled 和过时检查点阻止正常关闭；旧 pin 不追溯改变。
- 增加无账户写入的配置导出与可选、限定任务/宿主会话的有限 Stop 反馈，重复事件不重放，无观察变化则退出；不安装全局回调，不调用模型，不认证研究品质。
- 软件、文本与构造场景验证和 Chat 行为效果分别报告。旧根协议及原配置保留历史来源。

## Codex Stable 2.4.2

- 两层 API 协作者明确自身责任与充裕 Codex 支持。第二层主导复杂任务及成果，第一层主导咨询、质疑、建议和方向引导，均主动组织资料、计算、调研、交互和实现等宿主工作。
- 补齐 Neon、Grok 的第一层工作请求识别及 U0 事实支持回传。第二层新增可核对公开工作 ID 的请求读取与同模型结果回传，保留原公开历史、实际结果和来源。
- 请求辅助工作的中间回复不当作完整正式候选。原模型、推理档位、Flex、费用与时间限制保持现有设置，旧任务按冻结版本恢复。

## Codex Stable 2.4.1

- Gemini 协作者更新为 Neon，固定使用 Google AI Studio Flex；成员注册、正式内容授权、公开返回身份与端点报价同步更新。
- Claude 默认使用 xhigh，Neon 与 Grok 默认使用 high。各入口按模型选择默认值，续答沿用已保存的实际设置。历史任务保留其冻结版本的协作者与默认档位。

## Codex Stable 2.4.0

- 统一使用单冒号调用。第二层由 `Claude`、`Gemini`、`Grok` 分别授权，默认每个模型独享每任务 1.25 美元，可用 `Claude=2.41` 等写法覆盖对应上限。撤销与恢复沿用已有账目。
- 第一层每任务共享 0.25 美元。第二层费用和预留按模型累计，仍受真实钱包和更窄的任务总限额约束。已有任务沿原 pin 执行。
- 额度不足时优先保障第二层，两层内都依 Claude → Gemini → Grok 分配。付费请求按现有余额缩减输出，付不起最小请求时停止相应调用，Codex 用已得结果继续完成任务。

## Codex Stable 2.3.0

- 建立 Student Study。真实作品的可迁移做法经过对照、试用和范围核对后登记为技能。当前任务以同一 pin 的目录和原文选用相关条目。
- 首个技能为开卷考试与速成资料，记录了从题面识别到第一行的解题路径、真实例题保留和印刷页码检查。可用 `profile student-study` 查看并读取。

## Codex Stable 2.1.0

- Paper Pool 采用本机可追加全文索引。每批保留来源与库指纹，默认检索当前库，已有任务访问此前绑定的快照。
- 初始 5,000 篇从旧绑定无损导入。新批支持先录入作者摘要，冲突批次原子拒绝。

## Codex Stable 2.0.0

- 论文、学术与科研任务在理解真实委托时进入独立 Paper Pool 工作。原环境、路由和访问、搜索及调研继续执行。正常收口核对原工作结果、PP 实质产物、所用私有库证据以及真正返回的正文和文件。
- Paper Pool 可私有绑定同批 5,000 篇作者摘要、逐篇机制提取和九维亲本，支持有出处的中英文查找及 P 编号回读。
- 退役原五项附属的当前入口。其历史工具、资料和执行身份沿冻结 pin 恢复。

## Codex Stable 1.9.0

- U1、正式指导、独立候选及复审按证据、用户要求与验收标准同权比较。Main 绑定实际决定及交付。外部复审按需执行。论文增量 0.6.3 对齐同一路径。
- 正式正文新增「执行报错」，按首次发生顺序列阶段、问题、影响、状态和处理。恢复更新原条目，当前报错在封存返回时附入。
- 新任务选择新版，已经冻结的任务沿原 pin 与回执运行。

## Codex Stable 1.7.0

- 纳入社区的批量论文去重、证据定位、筛选状态、并行研究交接与版本归并，沿现有 S、D、V、F 和工作笔记执行。
- Gemini 4 Carbon 与 Claude Sonnet 5.5 同等参与前置意图、独立首发、议会研究、正式内容指导、候选和裁决及论文内容。对同一实际输入保持三份独立的 U0，完整外部稿共同主导重组。
- 两模型共同占用第一层每任务 0.25 美元、第二层每任务 1.25 美元。既有任务继续使用冻结 pin。
- 成功对接后逐项流式展示两模型的公开目录价。实际请求的授权、费用估计和保留余额继续按自己的入口核验。

## Codex Stable 1.6.1

- Reuse confirmed charge revisions for the same wallet when pricing a Claude first opinion from OpenRouter's current credits. Deduct uncovered cost changes and unresolved reservations from that balance before sending.

## Codex Stable 1.6.0

- Align HELP with every named N/T/R/B/S(n,t,r,b)/D/V/L/M/X/F/C call. Add task-scoped binary C: new Max tasks default to 1, others to 0; explicit C wins and later omitted C inherits. Bind changes to actual user sources, preserve history, and retain old-pin semantics.
- Reduce avoidable court work: accumulate latest responses per role/charge in the same material, fingerprint public content instead of submission metadata, scope black-police reading to real duties, and provide compact CLI receipts plus original-source role packets. Preserve every role, current prosecution and genuine new-argument reentry.
- Require a short adherence reminder after every actual U0 at any layer, including revisions/recovery. Do not recursively initialize new tasks to perform the reminder.
- Explain observed repeated-context growth and dependency tails using anonymous native aggregates. Keep raw input, cached input, output, effective timing and billing claims separate; no unmeasured performance percentage.

## Codex Stable 1.5.2

- Keep prosecutors actively investigating the entire intent-to-process-to-product chain after handing charges to prosecution counsel. File new grounds, open issues and supporting material promptly; do not require prosecutors to withdraw, narrow or pre-screen the defence's case. Defendants and defence counsel rebut; judges decide admissibility, dismissal and guilt.
- Require real post-handoff prosecution research on the latest party returns before judgment. Preserve incremental public statements and response opportunities; new party arguments make an older prosecution review stale without imposing a fixed round count.
- Bind prosecutor submissions to the current public party context. Clerical bookkeeping and police notices alone do not force empty review rounds. Keep research and role execution host-owned, and preserve all earlier frozen pins and completed cases.

## Codex Stable 1.5.1

- Correct Max court to seven actual roles: separate prosecution and defence lawyers, an active evidence/retrieval clerk, and violent black-police intimidation applied equally to all participants rather than justice oversight.
- Require prosecution to trace original prompt intent through interpretations, goal/result tendencies, proposed/maintained/executed/judged choices and default omissions; judges address intent and both sides' strongest arguments.
- Preserve actual clerk source indexes, evidence consistency, retrieval sources and complete public proceedings across remand cycles. Bind the current verdict into the clerk record before closure or delivery.
- Keep frozen 1.5.0 court contracts and prior X/F behavior unchanged.

## Codex Stable 1.5.0

- Add a post-production Max court with actual judge, clerk, prosecutor, defendant, counsel and court monitor responsibilities, source-bound public arguments, reasoned verdicts and same-task custom re-execution until acquittal or immaterial error.
- Bind court results to current task conditions and actual final products, preserve remand obligations across recovery, and check the applicable court at normal return closure. Existing method, permission, budget and stop boundaries continue to apply.
- Promote binary X and task-scoped F into formal parameter groups, named preference baselines and custom configurations. Preserve legacy X syntax and old pinned task behavior. Explicit X controls delivery authority; F baselines remain task-inference references.
- Keep actual file transmission after final-candidate review, followed by existing Gmail read-back and deduplication.

## Codex Stable 1.4.1

- Keep the F project floor and qualification rules; require source-specific transfer and continued production use after the floor is reached.
- Carry useful source material, constructions, conditions and current artifacts through delegation, feedback and recovery; allow revision and retirement without recounting projects.
- Keep generic norm restatements, saved notes and adoption claims separate from actual use. Add no mandatory cards, scoring, per-project agents or effect-evaluation gates.
- Preserve historical task pins and route-only local installation.

## Codex Stable 1.4.0

- Add the opt-in, task-wide F floor for studying well-rated, distinctive public-community projects before decisions that depend on the findings.
- Count distinct projects using community evidence, project materials, and an actual decision. Report shortfalls and the affected tentative decisions alongside independently completed work.

## Codex Stable 1.3.0

- Use the current DIGR delimiter as standing authority within the applicable Claude layer and wallet limits. The council has USD 0.20 per task. Double-colon formal content adds a separate USD 1.00 ceiling. Current user limits and historical pin behavior remain enforceable.
- Let a Claude council member request concrete native work and continue from the actual Codex result on the same research line. Bind the request to the member's public exchange and keep the continuation at high effort or above, within the first-layer budget.

## Codex Stable 1.2.2

- Favor early, bounded collaboration when independent Claude input can improve an open decision. Use the current question, evidence and expected contribution to decide when another exchange is worth the cost.
- Actively consider deeper native work before initialization and after material changes. Set higher parameters by the work they take on and show that reason with the effective settings.

## Codex Stable 1.2.1

- Set cumulative per-task double-colon ceilings of $0.20 for the Claude council and $1.00 for formal guidance, production, and arbitration combined. Check each layer in the scoped budget preview and in the atomic shared-wallet reservation.
- Carry settled costs and open reservations across revisions and mode changes. Preserve single-colon wallet authority and historical task pins.

## Codex Stable 1.2.0

- Give each new single-colon task one independent Claude opinion before a decision that can still change the result. The first round starts with Sonnet 5.5 at high effort, with a 16,000-token combined output default and a $0.20 reservation ceiling.
- Use one atomic shared-wallet claim across concurrent and resumed work. Commit the claim before local send intent, keep separate public and billing states, and preserve native-only reconsideration of late replies.
- Fetch current pricing and account balance from an existing eligible OpenRouter configuration for the first round. Keep the explicit facts path for other configurations and the scoped approval flow for double-colon tasks.
- Preserve actual public bytes across streaming, settlement, and reconsideration. Keep whitespace-only paid exchanges in the bill without recording a public opinion. Historical pins retain their behavior.
- Retry transient Windows sharing conflicts when publishing a prepared exchange. Start the existing snapshot retry window at the first observed mismatch. Include the PDF dependency used by the release tests.

## Codex Stable 1.1.1

- Treat named depth presets as preferences for Main's initial task inference. Allow unassigned parameters above, below, or at the baseline.
- Keep the preference, actual explicit declarations, and per-line effective configuration distinct in invocation previews and recovery. Retain exact-version behavior for earlier pins.

## Codex Stable 1.1.0 / paper 0.6.2

- Bind formal Claude production to a real native assignment, two complete same-scope candidates, and a Claude arbitration whose applied output is required for completion.
- Keep candidate and arbitration within the existing Split, public stream and wallet. A combined budget proposal identifies each paid phase.
- Add a pinned constitution for evidence, authority, exact-version compatibility, and complete fulfillment of new requirements. Preserve the native council and exact historical distributions.

## Codex Stable 1.0.0 / paper 0.6.1 — unified Codex contract

- Allow first-layer Claude research through the native council on single-colon tasks, with a shared-wallet reservation. For double-colon tasks, bind the user’s approval to an explained cost bound and the applicable role, model, and wallet scope.
- Use the second layer for substantive content guidance and production. Bind formal receipts to actual content dependencies in Foundation. Apply the prepared-request Split and public-stream contracts to both layers.
- Use the current Codex model and reasoning settings for new tasks. Consider model-tier collaboration only when planning an exceptionally large batch. Keep historical Allot records and policies available to their pinned tasks.
- Align startup, help, core, workbench, Chat exports, and paper entry points with the same collaboration contract. Restore existing tasks with their frozen distribution.

- Consolidate task alignment, evidence, public publication and delivery around a single Stable entry. Preserve old exact pins and separate role selection, spending and completion.
- Route real role/stage returns and lossless public output through the same recoverable presentation contract.
- Use the latest explicit U0 source for material changes and keep unrelated work, budget replies and progress questions separate.

## Codex 0.18.0 — logic-first allocation and justified restrictions

- Pin a single Allot default, GPT-6.2 Sol/max, while preserving explicit 6.1 selection and every older pin's policy shape and hash. Keep native responsibility depth separate from model effort; controlled labor and substantive feedback retain their actual boundaries.
- Raise the admission standard for proposed blocking constraints: current source, affected scope, unmet necessary dependency, existing authority and available continuation. New foundation questions are advisory unless an explicit blocker passes this declaration check. Suggestions and absent empirical evidence do not create authority or override real lifecycle, budget or platform gates.
- Bind early formal Claude guidance to the actual task UUID, request, role and public return. Reuse source-bound direct decisions and applicable guidance without inventing fresh approvals; preserve legacy requests and explicit adoption evidence.
- Attribute delayed usage to its thread and turn, retain uncovered totals and leave unsupported fields unknown. Coalesce adjacent public deltas without changing original cursors; compact acknowledgement output is opt-in and keeps full receipts.
- Keep root stable, old immutable distributions and global host settings unchanged. Implementation checks verify these paths; model-ranking experiments do not qualify logical design decisions.

## Codex 0.15.0 — execution tasks and mandatory Claude guidance for subjective work

- `DIGR:` / `DIGR：` assigns specified execution and engineering to Codex without Claude or unsolicited subjective creation. `DIGR::` / `DIGR：：` requires consulting Claude for substantive subjective content choices and implementing applicable guidance; equivalent engineering and factual checks stay local.
- Consume the complete one/two-colon separator, retain task bytes and preset/X groups, reject empty or overlong separators, and preserve broad routing, discussion and historical pinned semantics. C/P compatibility aliases cannot bypass the new boundary.
- Bind the current choice to actual user sources; ordinary supplements inherit it and explicit changes preserve the task. Check Claude families before preparation, call preflight and send commitment. A withdrawal blocks prepared requests without a new fee reservation; prior public records and cost reconciliation remain readable.
- Keep every task-owned input classification, including acquisition retries, priority termination and X handling, on its frozen P_run. New route heads do not reinterpret old triple-colon task bodies or silently discard an old delivery choice.
- Finish local intent metadata construction before the final task check, retaining the durable unknown-outcome and no-retry boundary. Include retained choice-message content in generic/paper requests with its historical identity and existing exact-body replay dedup; current messages and fee authority remain separate.
- Preserve Sonnet guidance priority, native Split, readable original-source preparation, streamed public relay, exact model identity, paper scope isolation, task continuity, five presets, X delivery, budget bounds and non-retrying recovery. The paper0.6 content contract remains unchanged; its updated discovery material points to the current core boundary.
- Permission records do not certify subjective compliance, authenticated consent, quality or a new budget. Double-colon work with missing required guidance remains incomplete, with available engineering work continuing.

## Codex 0.14.0 / paper 0.6.0 — one DIGR entry and actual Sonnet participation

- Unify new tasks under DIGR. Actual selected Sonnet requests activate content guidance and all existing preparation, Split, public relay, budget and recovery duties; C/P spellings remain compatibility inputs rather than access gates.
- Derive and verify each request's collaboration contract from its current model and content scope. Keep exact original invocation and current requirements; distinguish prepared work, submitted exchanges, public returns and observed identity.
- Apply whole-paper authoring naturally to the actual guide product, while literal translation and local questions retain their requested product. A paper registry no longer forces later generic work into authoring scope.
- Include actual generic collaboration in native-origin reports. On a generic model-family change, preserve public user/assistant history and record the updated system relationship; other models do not inherit Sonnet priority.
- Preserve old pins, paper version mappings, exact scope isolation, stopped-task fences and non-retrying transport. New entry selection adds no paid-call authorization.

## Codex 0.13.0 / DIGRP 0.5.4 — native Split before every Claude submission

- Codex researches the current allocation and performs useful local work; Claude receives sufficient originals and a substantive assignment with its existing content judgment intact. Every new-version Consult generation requires a request/input/paper/evidence-bound local Split; native DIGR does not gain an external call.
- Add `consult split --input --out` to bind an actual native decision without copying opaque fields. Preserve source-relative evidence identity, reject stale bound inputs and existing outputs, and keep the private plan outside Claude's messages.
- Preserve exact current generic user requirements and deduplicate already-replayed exact requirement bodies; keep historical pins and addon0.5.3/core0.12.1 behavior distinct. Retain public streaming, model effort, budget reservations and non-retrying transport.
- Move the last managed task check after transport construction and staged request writes, before committing a send. A preflight correction or stop blocks the demonstrated interleavings without reserving a generation fee.
- See [Split contract](codex/SPLIT.md) and [synthetic use path](codex/examples/split/README.md). Request bytes and bound public records do not certify semantic quality or measured token savings.

## Codex 0.12.1 / DIGRP 0.5.3 — live public relay and prepared source input

- New requests stream public text into an incremental original and flushed events. Hosts forward it in commentary during the call; logs or delayed replay are insufficient.
- Preserve partial output and generation/cost state on interruption; no automatic paid replay. Retain legacy pin transport and native authoring freedom.
- Codex prepares text/Markdown, reliable formulas and necessary figure/table crops before inference; whole-page batches are not the default for text-extractable papers. The host and stable common core carry the same actual duty split.

## Codex 0.12.0 / DIGRP 0.5.2 — logical argument as the analytical basis

- Qualitative judgments can be settled by sufficient premises, mechanisms, inference and meaningful counterarguments. Missing trials or later feedback are no longer default objections, completion gaps or closing disclaimers.
- Replace conflicting judgment/completion defaults and clarify that source responsibility is not an experimental obligation. Propagate the common method to the separate stable route and host ordinary instructions while retaining Alpha 5 machine contracts and old pins.
- New reports use argument_scope and the fourth title 论证与适用范围; schema2 retains legacy verification_limits/title input compatibility without a task classifier or scoring gate.
- Consult and paper authoring requests carry the logical judgment basis for new versions; old public prompt identities and paper versions remain usable under their original contracts.


## Codex 0.11.1 / DIGRP 0.5.1 — connected explanations across the family

- Shared CHARACTER guidance applies to native DIGR, DIGRC and DIGRP: repair the current missing relationship, put corrections into the actual version, and learn mechanisms from historical cases without imposing one format or model ranking.
- Consult can develop requested technical designs, code reasoning and implementation guides. Codex performs tools, routine execution and run bookkeeping; knowledge needed for the user's understanding stays in the content.
- Paper and knowledge skills carry source-bound help into the actual work. Personal Context, ESP and Voice skills apply their relevant source/feedback or conversational parts without changing activation or data contracts.
- Preserve the published 0.11.0 Sonnet-native paper design and removal of the m framework. Core 0.11.1 selects paper 0.5.1; frozen 0.11.0 retains 0.5.0 and 0.10.x retains 0.4.0. Verified scopes reject unknown or too-new versions.

Five investment presets, full native responsibilities and explicit Consult selection remain. Root stable and existing task pins are unchanged. See [family applicability](docs/CODEX_FAMILY_UPGRADE_0_11_1.md).

## Codex 0.8.5 / DIGRP 0.2.0 — whole-paper desktop books

- The pinned Codex classifier recognizes the complete `DIGRP：` alias before `DIGR`, while the thin broad router and root stable stay unchanged. A complete call selects the paper addon; help/discussion only carries a hint.
- New paper candidates contain one complete standard portrait PDF and one corresponding Gmail return. Historical 0.1 multi-volume receipts remain historical; an old receipt cannot deliver a revised candidate.
- PDF production targets fixed pages for desktop two-page reading, with reader-facing chapters, deliberate typography, original-color figures, searchable text and vector mathematics where appropriate. Internal M/m responsibilities do not become the book's labels or layout.
- Design changes are compared using real content and actual written-PDF spreads at fit-width and fit-height. The product contract distinguishes offline previews from real viewer observations.
- Return validation accepts angle-wrapped Markdown artifact destinations, including Windows drive paths and filenames with spaces; HTML containers in labels or prose remain rejected.

## Codex 0.8.4 — optional DIGRP 0.1.0 paper reading increment

- An explicitly selected, same-pin addon gives each paper a complete M and integrates global design, original notation, explained reasoning, experiments and full-paper return reading in the order m1 → m4 → m2 → m3 → m5.
- The native host remains responsible for research, mathematical explanation and Gmail actions. Thin versioned file tools preserve source identities, actual guide locations, revisions, candidate files and per-volume read-back delivery facts. A paper can return independently; the parent closes only through the core RETURN.
- Local Markdown rendering and RGB screenshot-PDF assembly retain equations, original plots and semantic page order. Source line breaks take precedence over unreadably small formulas; final written PDFs are reopened for review.
- Resume prioritizes the current saved step and unresolved send attempts. Another volume's receipt does not clear an uncertain send, and a pending correction to a returned paper prevents a false all-complete summary. Synthetic forward runs exercise these cases without claiming real mail or learning outcomes.

The compatible call is `DIGR：按 DIGRP 完整处理……`; a separate `DIGRP：` prefix is not enabled. Root stable and existing execution pins keep their semantics.

## Codex 0.7.0 — researched task foundation before full execution

- A mandatory FOUNDATION core separates immutable original words from a research-authored, revisable task explanation. It covers usable outcomes, scope, granularity, actual assets and dependencies, competing delivery routes, resources and completion.
- User dialogue and explicit decisions precede full execution. Partial answers do not imply full consent; meaningful changes are discussed, while unchanged continuation and editorial maintenance keep valid decisions.
- Front-stage research uses a separate dynamic budget and activity scope, without spending the formal invocation's parameters. New 0.7 sessions require the foundation at managed substantive begin/checkpoint, including exclusive D/V; end/recover remain available.
- A small foundation module and unified CLI preserve current briefs, real reply references and decisions in the existing session. Recovery carries the current explanation; scripts do not infer intent, authenticate users or intercept every host tool.
- Behavioral fixtures and a constructed readable example exercise correction, partial answers, stale decisions, continuation, scope-separated timing and unreadable-log limits. They do not establish general semantic alignment or downstream task success.

Root stable remains 5.0.0-alpha.5; current executing pins do not hot-swap.

## Codex 0.6.0 — autonomous research and production, with usable native tools

Experimental ref remains `codex/codex-host-adaptation`; root stable identity stays 5.0.0-alpha.5.

- Positive researcher/author character becomes actual core input and ordinary light guidance. D can scout before forming a mature rival route; V domains develop from research and may continue from their own materials and works. Main competes and may adopt a stronger whole production route.
- M defaults to1; each independent main line initializes, advances and converges with its own complete responsibilities. The profile describes real host message/slot constraints rather than counting folders as completed teams.
- Unified `tools/codex.py` connects profile, workbench, optional experience, resumable task/lines, explicit clocks, task authorization advice and actual repository acquisition. Old CLIs remain supported.
- Live Codex transport separates direct REST consensus from native connector HEAD acquisition, pins every read, and supports same-acquisition continuation. Full logical core is also carried as a validated immutable execution bundle.
- Workbench supports existing free headings and open D/V exploration. Optional experience preserves selected source excerpts and detects source-location changes, without automatic preference promotion or global Memory writes.
- Per-line work packages keep original request bytes, latest shared corrections, binary/directory candidates, parameter revisions and pending work. Windows live-process clock anchors support explicit cross-call boundaries, recovery gaps and comparable-domain interval unions; COMMON never fills individual lines.
- Task authorization persists separately from host capability and costs. The advice tool neither executes operations nor changes permissions; no new paid API budget is implied.
- Release input excludes private `.cache`, Git/worktree entries and compiler caches; source checks use that same scope, and release subprocesses use UTF-8 on Windows. Private originals are preserved. README and adaptation documentation now describe the Codex branch as the primary experimental entry.

The code/tool observations and small candidate exercises do not establish a general improvement of target-model behavior or cross-task transfer. Current execution pins do not hot-swap during this source upgrade.

## 5.0.0-alpha.5 — hard-by-default timing policy

Alpha 5 is a narrow semantic-default correction over Alpha 4. Omitted `B` and `b` now resolve to `1` rather than `0`, so T/t are hard lower bounds by default once their values are explicitly supplied or semantically completed. Explicit `B=0` / `b=0` remains the supported opt-in soft timing policy. Alpha 4 authority, source, D/L, clock, workspace and transport architecture is otherwise preserved.

Maintenance cleanup: corrected the stale manifest `D.s` description that still said zero disabled D, and normalized current Alpha 5 authority/runtime/schema/operator-facing labels that were still self-identifying as Alpha 4. Historical Alpha 4 specifications, migration notes and validation records remain unchanged.

## 5.0.0-alpha.4 — live black-box integration corrections

Alpha 4 follows Alpha 3 after successful live GitHub-connector routing and subsequent full-parameter black-box runs exposed remaining integration defects. It preserves Alpha 3 immutable repository authority, staged startup, trusted clock genesis, workspace/state model and recovery design.

### Corrected interfaces
- routing schema 4 + repository transport schema 3: connector branch-head acquisition remains first-class; direct REST keeps branch/ref consensus with one bounded re-observation for push-between-reads races;
- run-session schema 4: post-genesis full execution-protocol readiness is now a persisted prerequisite for parameter resolution; mandatory load failure aborts the born run;
- execution bundle schema 1 + execution-protocol-load schema 1: the 1 entrypoint + 17 core logical modules remain independent source authority but are transported in one deterministic immutable bundle after Clock Genesis;
- `D(0)` remains a zero minimum rather than a disable switch, D actual may exceed target, recovery accepts such runs and L applicability follows actual completed D;
- timing terminology converges on unconditional N/R/n/r/D minima versus B/b-governed soft/hard T/t targets;
- canonical proof presentation is made explicit to the host: actual durations floor to whole seconds and hard-unverified time is `?`;
- canonical `entry/HELP.md` is rewritten in zh-CN as a normative user reference with fixed-default precedence and exact Source/D/L/timing semantics.

### Black-box evidence preserved
- connected GitHub connector resolved live `stable` to the same SHA as direct `git ls-remote`, then successfully loaded pinned VERSION/manifest/startup/help;
- full-parameter invocation showed initialization wall-clock cost is dominated by authority/protocol/host orchestration rather than semantic default completion, so Alpha 4 does not remove or bypass startup reliability work;
- user-visible proof output demonstrated host-side rendering drift (fractional actual seconds), motivating explicit canonical rendering requirements rather than weakening the deterministic proof helper.

### Release discipline
Alpha 4 adds connector-specific transport tests, bounded direct-REST consensus retry, deterministic execution-bundle generation/verification, post-genesis protocol-load barrier/abort tests, zero-minimum D execution/recovery tests, actual-D L-gate tests, timing-policy documentation checks and stronger Help/proof conformance checks. Cross-platform ZIP path validation introduced in late Alpha 3 remains mandatory.

## 5.0.0-alpha.3 — host transport hardening

Alpha 3 is a focused follow-up to the Alpha 2 corrected integration baseline. It was triggered by two real fresh-chat deployment failures: `DIGR/help` and `DIGR：返回版本号` both emitted the fixed route-failure message without any observable repository acquisition. A source audit then found a second concrete gap: the personalization advertised GitHub's Contents API while `runtime/routing.py` expected raw file bytes.

### Corrected interfaces
- routing schema 3: actual acquisition is a precondition for route failure; mutable-ref provenance is explicit;
- repository transport schema 1: attempt receipts, direct/fresh provenance, immutable pin request identity;
- Alpha 2 invocation-surface/parameter/run-session/workspace/event schemas remain unchanged;
- clock-journal schema remains 1.

### Transport corrections
- new host-facing repository transport adapter with a standard-library direct HTTPS implementation and injectable connector/fetch interface;
- search/index/crawl responses are inadmissible as mutable `stable` authority;
- direct REST mode requires Git-ref and Branches endpoints to agree on the same full commit SHA;
- mutable direct requests ask caches to revalidate rather than accepting a search snapshot;
- pinned resources prefer immutable raw-SHA URLs;
- Contents API fallback requests raw media and decodes ordinary base64 file wrappers when necessary;
- fixed route failure is forbidden as a zero-cost shortcut before current-turn acquisition evidence exists;
- local personalization explicitly orders repository acquisition before any user-visible response/task interpretation.

### Regression discipline
Alpha 3 adds black-box-transport unit coverage for actual attempt ordering, no-attempt failure rejection, untrusted search provenance, ref/branch mismatch, immutable raw pinning and Contents wrapper normalization. It retains Alpha 2's full execution/recovery test suite and the same deterministic double-build/cold-validation discipline.

## 5.0.0-alpha.2 — corrected integration baseline

Alpha 2 was the result of a full Alpha 1 code/rule audit plus the project evolution record. It treated the historical log as evidence of changing requirements and rejected designs, not as a static parser specification.

### Corrected interfaces
- routing schema 2: exact-uppercase `DIGR`, staged startup navigation;
- invocation surface schema 2: `EXECUTING | HELP | NATIVE | INVALID`;
- parameter resolution schema 1: header normalization, typed T/t, unique-or-fail positional/label resolution;
- run session/workspace schema 2: RunPhase lifecycle, revisioned Strategy/Candidate/Source/Completion, artifact index, derived Run Brief, actual resume;
- event receipt schema 2: clock/strategy/candidate/source bindings;
- clock journal schema remains 1; core clock facts are retained and cross-session continuity is tightened.

### Semantic integration corrections
- `Freeze commitments, never freeze strategy` made structural rather than aspirational;
- Strategy Genesis moved into real MAIN task work;
- SourceDisposition decouples source obligation from S numeric minima; normal DIGR source presumption is REQUIRED;
- old standalone source aggregation helper removed; SOURCE time is the clock union and every SOURCE start binds real active S IDs;
- R requires an existing candidate and records candidate-before/challenge/outcome/candidate-after-or-retained;
- D becomes a revisioned intervention session with Decree commitment point and concrete Main reintegration;
- L target/capability/actual are distinct; L2/L3 actual require controlled input/output packet refs; D interventions bind isolation receipts;
- L mismatch is visible but not universally blocking; D=0 makes L non-blocking;
- recovery verifies the full workspace and resume requires a trusted cross-process clock bridge;
- completion gaps and source objectives are revisioned/reopenable;
- help and local personalization rewritten for the corrected architecture.

### Release discipline
Alpha 1's 165 green tests were treated as a verified checkpoint, not proof that Alpha 2 semantics were already correct. Alpha 2 replaced tests that asserted retired Alpha 1 behavior and was released only after full tests, repository validator, cold extraction, deterministic double build and standalone personalization byte checks.

## 5.0.0-alpha.1 — first Native Assist substrate

Established repository-only delegated semantic authority, immutable pinning, P_run/P_target isolation, Result Sovereignty, Run Genesis, monotonic clock journal, formal work states, event-backed actual direction, explicit workspace, EST as external memory, deterministic release and non-sticky invocation.

## 4.1.1 and earlier
See `docs/MIGRATION_FROM_4.1.1.md` and repository history. Historical versions explain why routing/authority and runtime boundaries changed; their semantics are not imported into a newer pinned run.
