# DIGR 5.0 工作工具手册

## 5.0 正常入口

1. 取得实际 pin，`task create` 后读取真实 `task_uuid`。先按 [LIVE](LIVE.md) 绑定当前会话。`governance preview --root TASK` 读回原始任务与当前补充中的研究机会。无论模型怎样命名范围，`plan` 都会重新核对。
2. 主线形成计划、前置理解和工作线。只有实际形成独立结论的工作才按独立身份登记。使用下面的派发格式。任务内里程碑与独立返回进入同一个发布循环。
3. 用 `governance status` 检查当前 `open_units`、`source_faces` 和 `line_tokens`。`line update` 的输入在原字段外增加 `decision_token`，取提交这条线的工作包时保存对应令牌。令牌过期时读回新决定、对照旧稿，重新做出判断。`main apply` 也接受当前 Main 的全局令牌。其它线上的变化不影响本线令牌。
4. 被选中的 Main 冻结最终稿。纯文字与候选 UTF-8 完全相同且没有附加项时可直接 `return seal`。其它提交先用 `governance approve --root TASK --input APPROVAL.json`，输入含 `actor`、当前 `decision_token`、任务内 `return_input`、该 JSON 文件的 `sha256` 和 Main 说明取舍的 `effect`。任何附加文件和正文都随这次选择固定。已改稿件要重新核对。`return seal` 以后等待原文及阶段记录播完。L4 沿 return 正常入口，L1.4 用同一会话的 chat gate。

### 独立工作的实际派发

在允许独立分工的宿主上，用新上下文 `fork_turns=none` 实际派发。任务名为 actor，context 为 `/root/任务名`。创建请求 message 的首行使用下列格式，将示例值换成实际身份。下一行写清工作委托和必要材料。一个派发只承担一个单位。宿主会核对调用、成功返回的任务名及来自该上下文的 agent_message，不能用普通对话的引用充当回执。

```text
DIGR-WORK {"task_uuid":"TASK_UUID","P_run":"5.0.0@FULL_SHA","role":"D","dispatch_ref":"alternative-1","work":"M01:D:alternative"}
```

D/V 的 work 是 `line:kind:id`，独立返回 result 为公开返回全文或其中至少 32 字符的连续原文。V 用两条不同的实际返回。外部协调者的 role 为 coordinator，work 为协作 id，在配置该分工前派发。C1 的 role 分别为 questioner、judge，在 review open 给出 `contexts`、`dispatch_refs`，之后对应工作者的动作附 `worker_result`。同一上下文的 L1.4 用 `same-context` 与实际 Main 身份，不能借此满足明确要求的独立作者。

可编程宿主也可从真实调度系统生成 `event_msg`。payload 中 type 为 `digr_worker_dispatched` 或 `digr_worker_returned`，包含上述绑定字段及 actor、context，返回另有 result_sha256（所报公开结果的 UTF-8 摘要）。事件由可信宿主保存，DIGR 只读。没有可信写入渠道或权限时保留实际未决工作。独立性依据到达宿主的记录，不能认证模型思维或抵御伪造本机日志。

### 工作记录

`governance batch` 使用 `{"actions":[...]}`。每项是原工作输入加 action，至多 256 项，按顺序核对并一次写入。任一项无效时整批不生效。只合并同一时点已发生的工作，不能压住实时播报。`start` 后按同一身份 record 或有依据地 abandon。S.n 的 face 取计划中对应来源问题原文，仅有一面时自动匹配。S.r 的 source_id 必须指向同线仍有效的 S.n。F 额外提供任务内 `adoption_evidence`，记录可核对的采用事实。

### 计划示例

用真实输入和已取得的 pin 建立任务。Main 取材并完成 `governance plan --root TASK --input PLAN.json`，再用 `line create --root TASK --id M01` 开正式工作线。计划采用当前参数、用户来源与权限。材料或委托改变时重新校准，提交 `revision_reason` 和任务内的 `revision_evidence`。新内容输入后可用 `carry_units` 逐项注明同一工作线哪些完整成果仍有效及理由。

计划输入包含 `routes`（各线实际 `actor`、`context` 和完整 `work`），`assessment`（`scope` 取 direct、focused 或 research，另有 `reason` 与 `axes`），以及 `collaboration_reason`。六个轴 N/R/D/V/S/F 各记录 `reason` 和真实问题列表 `work`。即使某项没有适用问题，也给出实际理由。研究任务的适用 D/V/S/F 推导至档位参考或更高。确有来源限制时，`exclusions` 给出该参数的 `reason` 与任务内 `evidence`。出现会影响成果的意图歧义或复审风险时，分别填 `assessment.intent_ambiguity` 和 `assessment.review_risk`。直接有约束的任务可以从以下计划形状出发，按真实材料改写内容。

```json
{
  "routes": [{"actor": "Main", "context": "实际宿主会话编号", "work": "核对指定接口并交付修订"}],
  "assessment": {
    "scope": "direct",
    "reason": "用户指定唯一接口与修改范围，仓库原件可回读",
    "axes": {
      "N": {"reason": "验明调用入口并落实修订", "work": ["确认入口和实际结果"]},
      "R": {"reason": "局部变化有一条确定路径", "work": []},
      "D": {"reason": "用户已选定技术路线", "work": []},
      "V": {"reason": "不依赖其它领域材料", "work": []},
      "S": {"reason": "接口约定存在一个需要原件核对的前提", "work": ["核验运行约束"]},
      "F": {"reason": "库内既有代码可支撑此局部修订", "work": []}
    }
  },
  "collaboration_reason": "已取得真实接口和测试，无开放问题需要外部协作者"
}
```

**实际工作与处置。** N、R、S.n、S.r、F 用 `governance record`，提供 `line/kind/id/actor/evidence/result/effect`。S.r 另给实际较早来源题的 `source_id`，F 另给 `project/mechanism/adoption`。证据指向任务内真实产物或所依据的原段副本。D/V 先由宿主实际指派独立上下文，再用 `governance dispatch` 登记 `line/kind/id/actor/context/formation/dispatch_ref/question`。工作者沿同一任务和身份登记结果，V 至少两笔有内容的工作。Main 用 `apply` 记录真实采用或拒绝及后果。失败或过时工作可用 `abandon` 保留实际依据，接着做仍欠的责任。多条 M 比较完整候选后用 `select-main` 保存判断。宿主记录真实能力和身份，CLI 检查任务绑定、角色及证据。

5.0.0 可用 `governance start` 记录 Main 已实际开始的 N/R/S/F，提交 `line/kind/id/actor/question`。前置、参数计划、工作派发、返回和处置沿 [LIVE](LIVE.md) 发布。`result/effect/question` 在相应阶段会成为公开说明，必要原件及私有过程仍留在材料侧。已有退出路径可用 `return status` 查看尚未投递的批次。

**外部协作。** 计划在 `collaborations` 声明每个已知必要范围，字段为 `id/layer/model/coordinator/context/dispatch_ref/scope`。COUNCIL 使用议会 ID，CONTENT 使用首份 exchange ID 或现有 production ID。同一个作者的续答沿原 exchange 根作用域。授权、Split、容量、真实钱包、原文转播与一次发送仍走 Consult/Council 的正常入口。用 `governance collaborations` 从实际交换读回下一步，用 `resolve-collaboration` 绑定实际交换及 `adopted/declined/blocked` 和处理效果。外部作者的结构化未办原件请求沿同线实质回传后才采用。已有回包、部分返回和账目保持各自事实。

**L1.4 接入。** `chat bind --root TASK --session-id SESSION --max-continuations N` 绑定真实宿主。连接后的 UI 使用 `chat gate --root TASK --session-id SESSION` 检查，确定就绪后用 `--finalize` 发回其 FINAL 正文与回执。支持 MCP 的本地宿主可启动 `chat mcp --root TASK --session-id SESSION`，可用 `digr_status`、`digr_work`、`digr_next`、`digr_sync` 和 `digr_finalize`。前两项查看状态及待办，后面依次提供原文批次、对话读回与正式提交。可选 `--port PORT --token-file TOKEN` 提供仅环回的有鉴权 HTTP；远端 Chat 需实际获授权且兼容鉴权的连接。支持 Stop 的宿主继续用原 feedback，重复无变化或额度用尽保留真实欠项。模型自己的完成表述，以及纯普通 Chat 的回合结束，仍按阶段状态处理。

工具负责材料、状态、版本、字节和真实时间边界；Main 负责研究、判断与制作。普通问题直接完成，需要长任务接续时再用这些入口。依本机存储要求选择实际内部路径。

## 新任务与连续工作

先按 STARTUP 取得当前完整 pin 与全部核心。把真实用户原话保存为 request.txt，使用 `task create --out TASK --request REQUEST --p-run VERSION@FULL_SHA`。新原始前缀仍有在线获取义务，本地创建不能冒充获取。已有任务沿完全同版工具恢复。

用 foundation propose 提供 brief 的 goal/results/scope/granularity/basis/dependencies/approach/resources/completion，按实际用途填写 paper_pool_routing。已明确委托用 foundation commission 绑定原话、原 SHA 和无新用户选择的实际理由，不重复申请常规授权。U1 的实际同上下文审视可在 proposal.intent_review 保存 formation/source/conclusion，独立形成另给 actor/dispatch_ref；或使用实际 intent_council。

3.x 的 `line create` 支持旧版默认初始化。5.0 的实际工作线由当前任务计划确定参数和负责人。各历史 pin 沿原版本处理。

长任务直接复用 WORK.md。`continuity checkpoint --input STATE.json` 保存 understanding/pending/references/source_ref；`continuity packet` 取回当前委托、理解、候选和材料变化。原生压缩仍由宿主管理，公开笔记不替代或解释隐藏状态。

## Main 宿主与候选应用

见 [MAIN](MAIN.md)。`main claim` 绑定真实用户选择、host/actor 并产生新 epoch；`main packet` 提供当前理解及 decision_token；外部 Main 实际研究后，`main apply` 校验当前任务、授权与 candidate_sha256，将真实候选写入工作线。`main reconcile` 只依据实际文件与工作线核对不确定应用，不自动重放。更换 Main 保留已发生和未决操作。

## Chat 配置和可选宿主续接

用 chat export --pin VERSION@FULL_SHA --out NEW_DIRECTORY 生成完整 L1.4、1500/5000 字符配置、调用模板和继续文本；导出不取得在线权威，不改账户。profile instructions/export chat-kernel 或 chat-resume 可读取同源短文。较大配置含全文；较小配置需实际取得同一版本全文。

chat packet --root TASK 读取原委托、最新输入、候选、已知欠项、当前参数和下一动作；Main packet、continuity packet 与 return status 共用这些状态。line update 的 unhandled 和 checkpoint 的 pending 在 3.1+ 正常关闭时保留。checkpoint 可附 next_action，不要求逐轮填写。新输入影响旧记录时先据实际原件修订，不只把列表清空。

chat opening --root TASK 是只读 INT 来源包，用于必要的快速首段。只定位任务、已定约束和决定性未定问题，不生成套话、不确认 U0、不消费输入或选择算法。取材后依真实委托形成 U0；已有决定或充分依据时直接回应，继续中的任务不反复重做开场。

只有真实支持 Stop 的宿主才使用可选反馈。例如 chat bind --root TASK --session-id ACTUAL_HOST_SESSION --max-continuations HOST_ALLOWANCE 明确绑定任务、宿主会话与有限续接额度。之后由实际 Hook 将 Stop JSON 经 stdin 传给 tools/codex.py chat feedback --root TASK --event -。命令输出是 Hook JSON，不是用户要求，也不建立新的 API/费用权限。chat unbind --root TASK 停用反馈，不改变任务生命周期。

bind 不安装 Hook；须由宿主实际配置与信任命令后才生效。普通手机/网页 Chat 个性化没有此能力。不要全局绑定一个任务去拦截其他聊天。反馈忽略助手“全部完成”的自述，检查同一 session、生命周期及当前输入；重复事件不重放，无可观察变化或额度用尽时停止自动续接。文件变化不证明研究进展，空欠项不认证完成；不要写空日志骗取重试。暂停、取消及用户输入等待优先处理，Hook 不能阻止真实中断。

## 来源、作者与议会

见 [PAPER_POOL](PAPER_POOL.md)、[CONSULT](CONSULT.md)、[COUNCIL](COUNCIL.md) 与 [SPLIT](SPLIT.md)。PP dispatch 的 actor=Main 可记录本线自研；实际独立需要真实作者。用户指定原件与来源任务继续完成。

正式外部作者按当前调用头授权，Main 可以直接承担原生研究或比较自己的真实候选。production start 可给 --actor Main 和实际范围来源；没有形成原生候选时不冒称已有，实际外部 candidate 可用于 record-applied。可用完整外部成果直接采用，独立复审按需要请求。每次实际请求沿现有 Split、预算、单次尝试、公开流和对账，不自动发调用。

## 争点复审与结果返回

C1 使用 `review` 或 `court`，动作 open/file/answer/rule/reopen/rebind/status。输入和真实来源结构见 [COURT](COURT.md)。法官及时决定已就绪问题，局部修复按影响复审。没有逐轮重新估算全套参数、固定七角色或书记员终审。

返回输入最少为 `{"schema_version":4,"result":"实际完整结果","artifacts":[]}`。可选参数与说明按用途提供。依次 `return seal --root TASK --input RETURN.json`、`return body --root TASK`，由宿主直接发送正文，`return close --root TASK --reason 实际完成理由` 收口。必要来源、费用和错误按真实事实说明。X1 仍须先完成实际发送及读回。已登记的作者、议会和 PP 责任按当前范围处置。

## 时间与停止

visits begin/end 使用同一实际文件和 run_id 统计 WORK+SOURCE/SOURCE 并集；等待前结束。硬目标需要真实工作与可核边界，未知不补造。task message/handle 处理真实补充、纠正、暂停、恢复、停止和取消，任务生命周期先落实，再处理在途事实。

## 2.x 及更早冻结任务

下面保留历史工具手册用于理解旧记录。新任务使用上面的 5.0 入口及同版正文，旧任务使用原 pin 的安装与文档。 [2.4.2 原始手册](https://github.com/Gual-Wells/Deep-Iteration-GPT-Runtime/blob/b6237cfc5eead565c38ee0a820dafbbae4e7e564/codex/WORKBENCH.md)

# 工作工具：取回问题、继续制作、保留真实后果

长任务从已有笔记开始，必要时再使用这些标准库工具。社区证据与现行纠偏规则走 `cc inspect/search/assess`，C1 直接介入与恢复走 `court cc-intervene/cc-resume`，见 [Community Cry](COMMUNITY_CRY.md)。统一入口是 `python -B tools/codex.py`；Claude提交的原生分工及`consult split`／`call --split-plan`见必读[SPLIT](SPLIT.md)。工作台、版本和访时工具保存实际事实。外部推理仅从满足角色、费用与 Split 条件的调用入口提交。

按任务的冻结版本解释用户当前选择。`task lifecycle` 的 `claude_policy.content_model_ceilings_usd` 显示第二层授权模型及金额。完整调用头更新该清单，普通补充沿用。用户明确撤销全部第二层许可时用 `task handle --claude-selection COUNCIL_ONLY` 绑定原话，撤销外部模型两层许可时用 `DENY`。`--claude-selection ALLOW` 仅适用于其原冻结语义支持的旧 pin。`profile classify --pin <版本@完整SHA>` 可离线预览对应语义，省略 pin 时预览当前分发。真实获取仍走 `acquire`。见 [PROTOCOL](PROTOCOL.md)。

学术任务用 [Paper Pool](PAPER_POOL.md) 识别当前委托、派发工作、检索可回指原件并记录实际结果。入口为 `python -B tools/codex.py paper-pool --help`。1.x 的五项附属用对应的原 P_run 分发和资料绑定恢复。

必读[RETURN](RETURN.md)规定 1.9 的最终正文依次为结果、关键变化、工作过程、论证与适用范围、参数、执行报错。正文内使用时间／工作表，实际产物可以链接。`return seal/status/body/close`保存、读回与收口，`return record-error/errors`记录并读回执行异常。

## 0. 在其它项目找到工具，及时开始记录

本机经验证的工具可安装在D盘的独立版本目录；定位文件为 `CODEX_HOME/digr-codex/toolchain.json`。其中version、root、cli与source_commit只说明已安装工具身份，不是新消息的仓库HEAD、执行授权或完成证明。没有安装时可用实际已知的仓库绝对入口；不要求为了执行一个任务先安装服务。

已有任务先取其冻结的完整 `P_run=version@SHA`，使用 `installed_distributions[P_run]` 中的工具。只有顶层 `version + '@' + source_commit` 与 P_run 相同时才使用顶层 root/cli。没有精确分发时取得相应发布版本。

PowerShell跨项目调用示例：

```powershell
$toolLocation = Get-Content (Join-Path $env:CODEX_HOME 'digr-codex/toolchain.json') -Raw -Encoding utf8 | ConvertFrom-Json
python -B $toolLocation.cli profile check
python -B $toolLocation.cli workbench --help
```

保持当前项目工作目录，request、work和out传该任务的真实绝对路径；运行源码仍在独立工具根，不往当前项目复制协议或改变它的Git状态。工具版本与本轮协议不一致时按实际可用接口处理，不假称本地已经取得最新pin。

把访时准备放进初始化：task只关联共同文件与run_id，准备已初始化的line；各实际参与者在实质WORK/SOURCE开始前记Begin，INIT说明实际口径。没能力时立即说明未知并继续可做的工作，不延迟任务去造计时平台；不得在几十分钟之后用新起点回填早段。时钟相关命令见第6节。

## 1. 取得协议：在线获取与同 pin 续读

```text
python -B tools/codex.py acquire --stage startup --out D:/task/acquired-startup
python -B tools/codex.py acquire --stage execution --continue-from D:/task/acquired-startup --out D:/task/acquired-execution
```

第一条实际读取 Codex 分支 HEAD，以同 SHA 取得 manifest、VERSION 和启动切片。按启动语义分类，EXECUTING 才取第二条，HELP 把 stage 换成 help。第二条续读原 pin。新消息的获取按真实入口发生，既有执行 P_run 保持冻结。

薄路由与轻量偏好可用 profile export codex-agents --out D:/task/AGENTS-codex.txt 一次导出；仅创建新文件，不安装、不覆盖全局约定，也不复制深执行语义。

CLI默认使用直接HTTPS：同次读取Git ref和Branches，SHA必须一致。宿主已有GitHub connector时，可由模型直接使用连接器取得真实分支HEAD和同pin原文；代码集成也可给 `CodexRepositoryTransport(fetch)` 传入真实连接器fetch，调用 `acquire(connector=True)`。该响应必须是live_direct、github_connector，不能拿搜索结果或以前保存的JSON当新HEAD。直接API在某台机器返回504，不证明连接器也不可用。

执行可从manifest声明的聚合包一次取得完整正文，校验成员顺序、字节、版本及manifest散列；不是只看摘要。实际声明路径失败则说明获取失败，不用旧协议补。`profile check`只看本地分发；开发者明确修改源文件后用 `profile refresh`重建聚合包和hash。后者是源维护操作，不是修改后再假称旧pin未变。

### 可见流

按 [LIVE](LIVE.md) 直接在 commentary 发布实际工作身份、阶段和结果。Claude 请求运行时持续读当前公开流。使用持久游标时，`live read --format commentary` 输出供宿主直接发布的正文，实际发布后才 ACK。已收到的独立返回另显示 Main 的实际取舍。

### 两层 Claude 的费用依据

仅启用第一层时，用 `council create --first-opinion "仍然开放的具体取舍" --facts FACTS.md` 加任务根、议会 ID 和真实原生 actor 发起独立首发。宿主按实际决定窗口设置期限，默认 300 秒。用 `prepare-round` 准备 exchange，为每个成员完成实际 Split。Sonnet 5.5、Gemini 4 Neon 和 Grok 4.7 默认 Sonnet 用 xhigh，Neon 和 Grok 用 high，各以 6,000 总输出 token 起步。有预期回传时，在第一层累计上限内为首轮及必要续答估算余量。见 [COUNCIL](COUNCIL.md#仅启用第一层时的独立首发)。

首发的问题可以是希望 Claude 帮忙发现选项的真实用途或构形选择。把它可能改变的决定和已具备的材料落在当前 Split 和公开阶段。后续按实际所得选择有新贡献的议会研究或正式指导，沿对应角色及费用入口准备。

纯文本首发走 OpenRouter 官方接口，且同一配置能查询模型价格及账户实际余额时，用 `council run-round --root TASK --council-id ID --round-id 1 --member-splits SPLITS.json`。SPLITS.json 将每个实际成员 ID 映射到该成员的 Split 文件。价格与余额取该配置实际响应，预留受分层上限、共享钱包和用户限额约束。密钥用量或密钥额度单列。采用其他提供商或无账户余额查询权限时，用 `--plan PLAN.json` 提供同一实际账户的费用事实。已提交的首发含空答均沿原 exchange 读回和对账，有实际 Codex 工作回传才按该请求另作同线续答。

第一层每任务累计 0.25 美元。第二层按模型参数核对授权和各自剩余额度，裸名默认 1.25 美元。发送时提供当前价格、完整请求输入量上界、真实钱包余额与保守费用上界。共享钱包在同一事务中核对对应额度的已知费用、未结预留和本次预留，同时应用钱包和任务总限额。`consult budget-preview` 的 `layer_budgets` 显示第一层，`content_model_budgets` 显示各授权模型的上限、可用金额及计划预留。`profile quotes` 可流式读取公开目录价。见 [STARTUP](STARTUP.md)。

把竞争同一余额的第一、第二层实际工作一起提交给 `consult budget-preview`。发送顺序按其 `requests` 排列，先保证第二层，再保证第一层，每层为 Claude、Gemini、Grok。没有单独的用户总上限时可省略 `task_ceiling_usd`。每项显示分配后的输出上限、费用预留与预算状态。上项结算释放的余额纳入后续发送；同层额度和每个模型的独享额度仍分别生效。

`consult call` 在实际预留时复算余额，并返回 `budget_disposition`。看到 `BOUNDED` 时按实际公开结果使用；看到 `BUDGET_STOPPED` 时停止该项付费并继续备选工作。登记正式产出的预算降级时，用 `production record-applied --decision-ref … --budget-stopped-exchange … --output … --effect …` 绑定实际停发或因输出上限截断的候选。已有完整外部候选时仍用 `--candidate-exchange` 加入比较。

两种入口均可用 `consult budget-preview --root TASK --input INPUT.json --out PREVIEW.json` 提前估算。输入 `wallet_id`、`task_ceiling_usd`、`scope` 和 `jobs`。每项给当前费用 `facts`、`ceiling_usd` 及已准备的 `exchange_id`。为在议会开始前估算，也可用 `planned_council_member` 代替 `exchange_id`，写明实际用途 `purpose`、型号 `model` 和合计输出上限 `max_tokens`。预览的 `layer_budgets` 给出适用层的实际余量和拟预留额度。发送按当前入口授权、钱包和 Split 执行。

可同批估算正式产出的候选与可选复审。未准备的阶段用 `planned_production` 代替 `exchange_id`，内含已登记的 `production_id`、`stage`（`candidate` 或 `arbitration`）、`model`、`max_tokens` 和真实 `purpose`。该项同时给当前 `facts` 与 `ceiling_usd`。同一对象两阶段用同一 Claude 型号。两份实际候选、必要材料及公开历史计入复审的输入上界。

用户给出更窄额度时，用 `consult budget-limit --root TASK --reply-file RAW.txt --source ACTUAL_REF --quote ACTUAL_EXACT_WORDS --task-ceiling-usd LIMIT` 登记实际原话。更窄限额跨后续发送和入口切换生效。费用单独更新可用 `task handle --action budget` 保留工作输入。实质工作改变则按实际作用域更新请求和 Split。历史 `budget-approve` 按旧 pin 使用。

### 子议会成员交办的 Codex 工作

Claude 可在实际公开正文末尾发出如下独立区块，区块放在引文和代码围栏之外。每项说明要交付的工作和它会影响的判断。

```text
[[CODEX NATIVE WORK]]
[{"work":"从论文找到清楚区分上传耗时和路侧计算积压的原式及定义","informs":"决定导读要从信道条件还是历史计算负担切入"}]
[[END CODEX NATIVE WORK]]
```

通过正常议会发送后，真实提出支持请求的成员进入 `AWAITING_NATIVE_WORK`。先完成本机工作，再以实际回包和选定的 UTF-8 原件片段登记结果。多个片段重复使用 `--source`，无法完成时登记 `--outcome UNAVAILABLE` 并上传真实遇阻说明。按角色、编号和来源用 [LIVE](LIVE.md) 显示实际状态。

```text
python -B tools/codex.py council native-work --root TASK --council-id ID --actor Main
python -B tools/codex.py council native-work-return --root TASK --council-id ID --actor Main --work-id WORK --input RESULT.md --source EXCERPT.md
python -B tools/codex.py council prepare-round --root TASK --council-id ID --kind NATIVE_WORK_RETURN --member MEMBER
python -B tools/codex.py consult split --root TASK --exchange-id NEXT --input NATIVE-DECISION.json --out SPLIT.json
python -B tools/codex.py council run-round --root TASK --council-id ID --round-id ROUND --plan ROUND.json
```

当前成员的委托结果齐备后再准备回传。轮次使用实际返回的编号和 exchange ID，沿原成员及同一公开历史传入对应的结果。适用的纯文本 OpenRouter 首发同线续答可沿成员对应的 `--split-plan` 或多成员 `--member-splits` 自动取价和核对余额。常规 `--plan` 每项指明本次费率、保守上界和 Split。续答仍占用第一层余额，沿原决定窗口和 `high` 或更高配置运行。

### 第二层准备、两份成品与实际落实

采用正式双边产出协议的任务按 [CONSULT](CONSULT.md) 判断实际目的。仅委托意见的请求用 `consult prepare --root TASK --input GUIDANCE.txt --exchange-id G --guidance`。委托实际成品时，把当前用户要求、交付范围和验收条件写入 UTF-8 的 `SCOPE.md`，向实际原生 L3 派发该工作。用真实代理身份和本次派发出处登记，再准备 Claude 候选请求。论文作为实际任务对象时，同时按 [Paper Pool](PAPER_POOL.md) 履行其独立工作。

```text
python -B tools/codex.py production start --root TASK --production-id F --scope SCOPE.md --actor NATIVE_ACTOR --dispatch-ref ACTUAL_DISPATCH
python -B tools/codex.py consult prepare --root TASK --input CANDIDATE_TASK.md --exchange-id C --production-id F --production-stage candidate
```

每次准备可选择必要原文与图。按 [SPLIT](SPLIT.md) 核对当前请求，并按 [LIVE](LIVE.md) 转播实际公开增量。登记同范围原生候选的完整 UTF-8 正文及返回出处；两侧候选可用后由 Main 比较并落实。

```text
python -B tools/codex.py production submit-native --root TASK --production-id F --actor NATIVE_ACTOR --output NATIVE.md --return-ref ACTUAL_RETURN
python -B tools/codex.py consult inspect --root TASK --exchange-id C
python -B tools/codex.py consult prepare --root TASK --input ARBITRATION_TASK.md --exchange-id A --production-id F --production-stage arbitration --candidate-exchange C
```

如需外部复审，用旧字段名 `--production-stage arbitration` 沿该方真实候选续调，提交同一共同作用域与原生候选全文。两轮使用同一实际型号。复审实际提交仍需 Split 和费用核对。`consult inspect`与 `production inspect`显示实际交换、稿件和应用状态。

Main 比较同范围的候选后，将实际决定与交付文件或完整正文绑定。每个纳入比较的外部候选各传一次 `--candidate-exchange`。取得额外复审时，附相应的 `--arbitration-exchange` 或 `--peer-arbitration-exchange`。交付按 [RETURN](RETURN.md) 和 [DELIVERY](DELIVERY.md) 进行。

```text
python -B tools/codex.py production record-applied --root TASK --production-id F --decision-ref ACTUAL_COMPARISON --candidate-exchange C --output FINAL --effect ACTUAL_EFFECT
python -B tools/codex.py production inspect --root TASK --production-id F
```

受到实质纠正时，旧稿、公开交换和费用仍按来源保存，新的正式产出用当前范围登记。用户明确接受单侧降级结果时，用 `production release --root TASK --production-id F --disposition fallback --source ACTUAL_REF --quote ACTUAL_EXACT_WORDS --effect ACTUAL_EFFECT` 保存其真实选择。已有替代对象时，`release --disposition superseded --replacement-production-id CURRENT_F` 保存原对象与替代的关系，仍需实际决定的来源及原话。等待和失败按实际状态保留，未知传输先读回并对账。

## 2. 一份普通笔记与按需材料

### 批量论文证据与并行交接

沿 [METHOD](METHOD.md#批量论文研究与选题评价) 用已有工作笔记维护最少够用的记录。对同一工作可写「工作身份和别名；实际使用的报告、版本和定位；阅读覆盖；贡献主张与前驱实际能力；争议和当前取舍」。例如预印本与正式篇答同一问题，但正式篇实验条件改变。比较时保留两个位置，只把同源结果计为一份证据。出版摘要明确写了全本地对照时，可报告该结果。独立的算法收益继续据正文对照判断。

按需要把「能改判的问题、相关原文、已知条件」交给真实独立研究者。接回「发现、原件位置、条件、异议」后，直接读关键原段并作主线处理。大批可按这个问题迭代推进，已覆盖的小组直接收束。普通 S、D、V 和社区 F 沿其既有语义。原始研究论文按 S，社区项目只有其实际借法产生了后果才计 F。

本做法吸收 [K-Dense 文献审查](https://github.com/K-Dense-AI/scientific-agent-skills/blob/c21d13b3cc2894680229ba9959a53281acb9200e/skills/literature-review/SKILL.md#L83-L108) 的记录与研究分组、[ASReview](https://github.com/asreview/asreview/blob/79d568212b2b0a78f9fd7be3c5117dfb890489f9/docs/source/lab/progress.rst#L110-L128) 的实际筛阅状态、[PaperQA2](https://github.com/Future-House/paper-qa/blob/c692d0dfeac4a0296599f7fe21a253a58b7ac12a/src/paperqa/readers.py#L93-L142) 的原页定位、[Open Deep Research](https://github.com/langchain-ai/open_deep_research/blob/1b7d2e80db9faa586165c60e09096dbbfd483a64/src/open_deep_research/deep_researcher.py#L282-L330) 的按问题并行和 [Zotero](https://github.com/zotero/zotero/blob/8e29f7e654e0e922253bce06f25f1fa9d6da1a2c/test/tests/mergeItemsTest.js#L129-L180) 的合并后来源回查。PRISMA 报表、主动学习筛选、自动成稿或外部搜索服务按具体委托和权限另行选择。

### 新任务先形成可供决定的完整说明

0.7起的新会话默认要求前置任务说明；0.8起另有当前任务生命周期与消息来源闸门。旧pin仍保留其真实状态，不静默升级。模型先研究实际材料与原话，再提供proposal；脚本不自动识别意图。

```text
python -B tools/codex.py task create --out D:/task/session --request D:/task/request.txt --p-run <真实版本@完整SHA> --visits D:/shared/digr-visits.jsonl --run-id <本任务唯一分组> --require-foundation
python -B tools/codex.py visits begin --root D:/task/session --actor Main --line COMMON --phase FOUNDATION --category SOURCE
python -B tools/codex.py foundation propose --root D:/task/session --input D:/task/proposal.json --reason "原件调查后的完整候选"
python -B tools/codex.py foundation show --root D:/task/session
```

proposal示例见codex/examples/foundation/proposal.json：内容涵盖目标、成品范围、粒度、真实基础、依赖、路线/最早整体结果、资源和完成条件。内部字段不等于用户问卷；对用户展示连贯说明、必要原件与关键问题。等待用户期间关闭活动段，不算研究。

```text
python -B tools/codex.py foundation answer --root D:/task/session --id Q1 --revision <实际所答版本> --reply-file D:/task/actual-reply.txt --source <真实消息引用> --effect "说明与下一行动的实际变化"
python -B tools/codex.py foundation confirm --root D:/task/session --revision <已展示当前版本> --reply-file D:/task/actual-go-ahead.txt --source <真实明确决定>
python -B tools/codex.py visits end --root D:/task/session --actor Main --line COMMON --phase FOUNDATION
```

answer不自动确认整体。模型理解真实答复：用户已看完整说明并明确要求改后执行，可按该决定记录，无需固定口令；提出新重要取舍则先讨论。material修订默认使旧确认不再覆盖当前稿；non_material只允许不改变决策的基础观察维护，并保留原接受内容。目标/成品/范围/粒度/依赖/路线/资源/完成字段改变会拒绝这条快捷路径。改问题或选项后不沿用旧答案；revoke立即失效旧确认，不因仍有accepted历史而可继续。

### 独立提取 U0 的实际入口

在初次 `task create` 或已处理的实质改向后，依据 `task lifecycle` 的当前 `task_input_ref.message_id` 构造本轮 ID。前置工作按 FOUNDATION 计时，正常命令可在已有 brief 被确认之前运行。下例 (0) 是实际原始调用编号。

```text
python -B tools/codex.py council create --root TASK --council-id u0-0 --foundation-intent --native-actor U0Native --facts FACTS.md
python -B tools/codex.py council packet --root TASK --council-id u0-0 --actor U0Native
python -B tools/codex.py council prepare-round --root TASK --council-id u0-0 --kind INDEPENDENT
python -B tools/codex.py consult split --root TASK --exchange-id SONNET_ID --input SONNET_DECISION.json --out SONNET_SPLIT.json
python -B tools/codex.py consult split --root TASK --exchange-id CARBON_ID --input CARBON_DECISION.json --out CARBON_SPLIT.json
python -B tools/codex.py council run-round --root TASK --council-id u0-0 --round-id 1 --member-splits SPLITS.json
python -B tools/codex.py council native-return --root TASK --council-id u0-0 --actor U0Native --input NATIVE-U0.md --input-version 1
python -B tools/codex.py council barrier --root TASK --council-id u0-0
python -B tools/codex.py council packet --root TASK --council-id u0-0 --actor U0Native --stage REDELIBERATION
python -B tools/codex.py council redeliberation-return --root TASK --council-id u0-0 --actor U0Native --input REORGANIZED-U0.md --input-version 1
```

Main 启动成员网络调用和独立原生提取后持续按 LIVE 转播。命令的返回顺序取实际发生。最后在重组的 `proposal.json` 顶层附 `"intent_council":"u0-0"`，走本章已有 `foundation propose` 与实际委托或用户决定。SPLITS.json 记录两位准备就绪成员的 Split 路径。工具将实际初稿、当前输入和比较稿的来源身份写入 `intent_review`，语义取舍由 Main 落实。只取得一位完整外部稿时采用其有据理解。两位均未完成时采用原生前置，保留各方已取得的证据与真实终态。因输入变更而无关的旧前置轮，按真实原因关闭；新版输入使用自己的轮和证据。

### 当前输入、真实续做与结束

0.8原始request必须是完整显式调用。后续用户消息先保存原文，再摄入；前缀消息仍先实际获取仓库，route-pin只引用已获取结果。普通说明无需route-pin。摄入后 begin/checkpoint 暂停，直至模型处理当前消息或有明确来源的foundation答复成功；reply-file的原文与source必须精确对应当前所选消息。

```text
python -B tools/codex.py task message --root D:/task/session --source-file D:/task/actual-reply.txt --source-ref <真实消息引用>
python -B tools/codex.py task handle --root D:/task/session --message-id <本次返回ID> --action continue --reason "仍在实际未完成任务内，说明相应后果"
python -B tools/codex.py task lifecycle --root D:/task/session
```

明确实质变更使用action revise，它先使旧决定失效；pause保留任务但禁止继续，resume须真实恢复指示。stop/cancel先终结，再收尾，旧确认不能复活。真实停止消息可优先越过较早pending：task terminate --status STOPPED（或CANCELLED）--source-file <真实停止原文> --source-ref <唯一消息引用> --reason <实际后果>；保留旧pending摘要，这条优先路径只能终结。无source pair时明确为操作者清理记录，不能伪引旧答复为停止来源。

source-ref是本地不可变消息身份，同引用不重新编号；编辑后的真实新消息使用新的引用。它不是用户认证，模型仍须核对实际对话。0.8.2中ordinary只处置消息：ACTIVE保留活动、决定与原P_run，并更新输入锚点使旧返回失效；PAUSED保持暂停，已终结保持终结。普通补充不重开前置或要求再次开工。真的新显式调用须在旧任务明确结束后建新任务，不能复活已终结session。handle是模型记录实际含义，不是工具判断用户同意。边界预览ActiveContext须显式提供从实际lifecycle读取的状态；NEW_TURN本身不结束DIGR。正常关闭使用return close，裸CLOSED或任意草稿不能代替当前RETURN。0.8.0新会话写session-2，早期pin保留session-1；0.8.1起新会话写session-3，共用访时缺口保留，可有据近似修复，不通过recover自动补点或重新激活。详见[兼容说明](../docs/CODEX_REAL_WORLD_CONTINUITY_UPGRADE.md)。

### 返回快照与收口

先结束真实活动，编写一个明确选定的返回输入，例如：

```json
{"schema_version":3,"result":"完整答案或成品入口","key_changes":"形成的认识与实际后果","work_process":"| 时间／记录范围 | 工作与后果 |\n| --- | --- |\n| 未单列 | 真实工作与所得 |","verification_limits":"实际验证与限制","parameters":"真实参数及T/t、补点、缺口、P_run","artifacts":[],"sources":[]}
```

文字研究以完整正文交付；文件成品用artifacts的label/path补充链接。sources只选必要文件，路径相对输入；不扫描聊天。报错由任务记录自动生成。1.8 及更早的任务按原 pin 使用 schema 2 或历史 schema 1。

```text
python -B tools/codex.py return seal --root D:/task/session --input D:/task/return-input.json
python -B tools/codex.py return status --root D:/task/session
python -B tools/codex.py return body --root D:/task/session
python -B tools/codex.py return close --root D:/task/session --reason "约定结果已完成并交付"
```

CURRENT_RETURN.md仅是保存入口；schema2只保存RETURN.md正文副本和机器记录，不生成HTML/互动图报告。把body直接贴回最终response，链接副本不能代交付。相关任务事实或产物变动使其STALE，其他run追加及相同事件重放不会；READY不是语义批准或UI发送认证。close才终结生命周期，澄清/等待不close，P_run不随当前工具升级而重写。

确认后按 [PARAMETERS](PARAMETERS.md) 推断正式配置。`line create` 保存本线配置，宿主按 [LIVE](LIVE.md) 实际显示 INIT。`visits --root ... begin` 核对本任务生命周期及正式前置。直接 `--file/--run-id` 用于低层事实登记。`task report` 分开 `foundation_timing` 和 `timing`。正常结束前 End。缺 End 可据可见记录近似修复，未补缺口按原口径参与报告收口。

这些命令只检查被管理的入口和记录一致性，不拦截宿主所有工具，也不认证用户真实同意或解释质量。真语义及新纠正仍由模型依据会话处理。短任务可直接对话完成前置，不强制落这些文件。

```text
python -B tools/codex.py workbench init --request D:/task/request.txt --work D:/task/WORK.md
python -B tools/codex.py workbench topics --work D:/task/WORK.md
python -B tools/codex.py workbench focus --work D:/task/WORK.md --topic "原页组装路线" --material D:/task/notes.md:20-45
```

保留原始目标、交付用途、用户纠正、关键问题、研究/竞争方案、实际产物与下一步。重要发现写明依据、取舍及落实后果；自由标题可用，不必先把材料洗成模板。原件不搬进目录，PDF/EPUB按实际阅读工具打开；本工具引用文本/行段，不要求全文转码。相对材料路径以工作笔记所在目录为基准，绝对路径也可。

默认模板使用“用户目标 / 用户纠正与已确认要求”等标题。已有文档可显式选其真实标题：

```text
python -B tools/codex.py workbench focus --work D:/task/existing.md --goal-topic "用户目标 U0" --corrections-topic "已有决定" --corrections-topic "最新用户原话" --topic "当前路线"
```

也可单独给 `--request D:/task/request.txt`，不能与goal-topic同时给而让脚本猜优先级。标题需唯一；超出字符预算报明问题，选择小节/行段或提高max-chars，不静默剪掉目标、条件或纠正。

## 3. 给独立者空间，也给足原件

```text
python -B tools/codex.py workbench challenge --kind D --work D:/task/WORK.md --material D:/task/source-notes.md:1-30
python -B tools/codex.py workbench challenge --kind V --work D:/task/WORK.md --material D:/task/source-notes.md:31-60
python -B tools/codex.py workbench challenge --kind D --work D:/task/WORK.md --question "保留原页组装能否替换当前路线？实际比较。" --candidate D:/task/plan.md
```

前两条允许D先自主侦察、V先研究领域与问题；后者给一个成熟介入问题。默认带目标、用途、纠正和明确选入的材料，不自动带Main全套推导/研究/下一步。生成输入包不代表输入选择必然正确；交给真实受控上下文的独立代理，按COLLABORATION处理返回、实际生产和后果。V可由自己的材料与作品长出新问题，必要交流默认Main忠实转交。

公开摘要直接编辑已有笔记即可。可选record追加到现有唯一小节，不另建事件系统：

```text
python -B tools/codex.py workbench record --work D:/task/WORK.md --topic "原页组装路线" --kind "异议与取舍" --text-file D:/task/note.txt --ref D:/task/sample.pdf
```

它保留BOM/换行，把正文标题留在引用体，父节插入不误归子节。时间戳只表示记录时刻。单一作者写本线笔记，多个代理用原生消息与各自产物返回；工具不自动判断采纳已落实或统计N/R/D/V。

## 4. 可选经验：当时的原话，当前的适用判断

普通笔记和material已足够保留条件与反例。只有想保存原位置的当时片段并自动提示变化时，才用：

```text
python -B tools/codex.py experience capture --note D:/task/case.md --source D:/task/feedback.md:12-18 --out D:/task/case.json
python -B tools/codex.py experience show D:/task/case.json
python -B tools/codex.py workbench focus --work D:/task/WORK.md --experience D:/task/case.json
```

自由case说明可以区分用户原话、模型解释、适用条件、反例和改变的行动。capture不覆盖已有文件，show读取明确选中的案例并比较原位置；片段相同只表示那几行相同，不证明周边上下文、当前目标、权限或经验适用仍成立。没有自动全史扫描、沉默确认、偏好晋级或全局Memory写入。当前任务不用经验工具也可正常工作。

## 5. 多主进度的可接续工作包

在正式 INIT 前，Main 依据同 pin 的任务原文和前置判断推断配置。`profile presets` 给出档位目录。`profile parameters --text '(Less,N=8)'` 展示档位来源 `preset`/`preset_explicit`、`preference_baseline`、`explicit_overrides` 和待解释的 `unparsed_tokens`。Main 按原话解释位置参数、来源和时间控制。新会话的 `session.json` 中，`parameter_selection` 保存初始调用预览，`explicit_parameters` 只保存创建时取得的真实用户参数声明。`task create --explicit` 用于补记已从实际原话确认的值。最新纠正以当前消息和相应决定为据。按已取得的 P_run 解释并恢复旧会话。

负责该线的 Main 把较高参数与多承担的实际工作一起落实在生效配置和 INIT。后续有新论证、候选、原件或领域时，用同一理由判断该工作应进入当前责任还是追加相应参数。

`profile parameters --text '(Less,X=0,F=3,C=1)'` 预览正式X/F/C及档位参考。新会话把 F 的初次声明随任务原文保存在 `explicit_parameters`，各线参数仍按各自责任填写。将合格项目与实际决定记入任务现有工作笔记。委托变化时沿 `task message/handle` 保留用户的新要求，接续时以当前要求及笔记中的实际研究为准。显示任务级 `X（0或1）` 、`F（目标/实际）`与`C（0或1）`，细则见 [PARAMETERS](PARAMETERS.md#f-公开社区项目先研)。

若创建会话时已确定 M 目标，使用 `task create --m` 记录。以下示例在创建时已确定两条完整独立路线。

```text
python -B tools/codex.py task create --out D:/task/session --request D:/task/request.txt --p-run <实际版本@完整SHA> --decisions D:/task/decisions.md --m 2
```

若创建会话时尚未确定 M，U0 后用 `task main-target` 保存实际推断和理由，然后按对应 M 目标初始化各线。它写入独立记录，`task report`、恢复包和返回核对读取同一生效值。已委托范围内可直接记录，用户显式的 M 和实际限制按原意生效。前置研究发现两条值得独立推进的完整路线时可这样登记。

```text
python -B tools/codex.py task main-target --root D:/task/session --m 2 --reason "原件恢复与直接组合各有独立材料及完整交付路线"
```

在实际执行决定及 M 目标明确后，为各线保存生效配置。`line create --reasons` 可随配置保存推断依据。各线生效配置记录在对应 `line.json` 的 `parameters`。

```text
python -B tools/codex.py line create --root D:/task/session --id M01 --parameters D:/task/M01-parameters.json --owner <真实执行者> --work D:/task/M01-WORK.md
python -B tools/codex.py line packet --root D:/task/session --id M01
python -B tools/codex.py line update --root D:/task/session --id M01 --input D:/task/M01-status.json
python -B tools/codex.py task report --root D:/task/session
```

角括号是待替换的真实信息。每条 M 的参数文件完整给 N/T/R/B/S(n,t,r,b)/D/V/L。

```json
{"N":12,"T":"90min","R":4,"B":0,"S":{"n":3,"t":"40min","r":1,"b":0},"D":3,"V":3,"L":3}
```

示例展示文件格式，参数取值由当前任务决定。T/t 在该接口中可以用秒数或带明确单位的字符串。用户原话中的歧义由 Main 处理。每线记录会列出实际显式值与生效配置的差异，Main 依协议和实际用户决定判断这些差异。

status示例：

```json
{"candidate":"candidate.pdf","content_status":"DRAFT","responsibility_status":"IN_PROGRESS","next_action":"打开候选核对原件依赖","unhandled":["D02中心主张待处理"]}
```

相对candidate以status文件目录为基准。产物可为文本、PDF或目录；恢复按真实文件类型打开，目录仅指入口。REQUEST.txt冻结原字节；decisions引用当前共同材料。恢复包标记本线旧记录可滞后，带回最新共同要求并区分用户决定与模型提案。一个包不必读其它线私有历史或依赖其计时日志。已有笔记使用自由纠正标题时，line create可加重复的 --corrections-topic，按需案例加 --experience；这些明确选择保存在本线包，后续packet不需再猜。packet也可临时附加两项选择，不自动扫描历史或替换原始U0。

INIT 后用 `line parameters --parameters ... --reasons ...` 保存实际变更。已经生效的 N/R/D/V 承诺只可自主上调。真实用户修订可加 `--user-revision "原话或明确引用"`，保留到变更记录。各线初始推断、已生效的承诺和之后的用户决定均按实际来源解释。完成 M 的数量依据真实工作，`registered_line_count` 为登记数。实际作者、原生分工、议会和最终内容综合仍由模型做。

F 达额后，沿现有笔记带回与当前候选有关的原件位置、具体借法、条件及产物中的作用。交给下一位续作同一候选的生产者或恢复本线时，实际读取所需内容与当前产物，不能以资料已落盘或清单已读代替使用；独立初始输入另按 COLLABORATION 处理。相关候选或反馈出现后，继续判断受影响的用法；它可以深化、受限或退出，计数不重复增加。无需新增项目知识库、必填卡或评分器；简短实例见 [F_TRANSFER](examples/F_TRANSFER.md)。

## 6. 共用Begin/End访时

```text
python -B tools/codex.py visits begin --root D:/task/session --actor Main --category WORK --work N01-topic
python -B tools/codex.py visits end --root D:/task/session --actor Main
python -B tools/codex.py visits begin --file D:/shared/digr-visits.jsonl --run-id <本任务唯一分组> --actor D01 --line M01 --category SOURCE --work competing-route
python -B tools/codex.py visits end --file D:/shared/digr-visits.jsonl --run-id <本任务唯一分组> --actor D01 --line M01
python -B tools/codex.py visits report --root D:/task/session
python -B tools/codex.py visits repair --root D:/task/session --actor D01 --begin-id <需修复Begin的event_id> --at <有依据的ISO8601结束时刻及UTC偏移> --basis <可见依据>
```

所有参与者共用同一文件；未指定--visits时用DIGR_VISITS_PATH，或CODEX_HOME/digr-codex/visits.jsonl。本机CODEX_HOME与实际任务数据在D盘。无这两个环境变量则明确指定路径，不暗放系统盘。分组ID初始化一次，子代理不携带运行timer状态。

正常Begin/End直接实采，category只按实际工作分WORK/SOURCE/META/IDLE，角色不决定是否计时。换类别先End再Begin，等待前End。T为所有WORK/SOURCE并集，t为SOURCE并集；U0用FOUNDATION，其余默认EXECUTION。每M单算本线，全局去重，COMMON不回填。

缺End不延到现在，新Begin不替旧尾补点。repair必须指向旧Begin并提供有效边界和依据，实际补录时刻另记；保留未补缺口。reader和writer共用短锁，坏行、重复事件和倒退时刻局部报告；按run筛选不混入其它任务。统计是登记覆盖，不认证每秒持续活动，T/t详见PARAMETERS与RETURN。

0.8.0及更早session保持旧pin与逐owner activity路径；新任务用session-3/schema2，旧writer不能误读。旧clock/anchor命令仍供原会话使用，不能成为新任务默认入口。产物路径、缓存和日志遵守实际存储分工；无工具需求的短任务直接完成，不先搭工作站。

## C模式法庭与同任务返工

按 COURT 在原生产与研究责任完成后组织实际法庭，并为当前案卷保留真实角色的派发出处、原需求与前文条件、过程材料和最终候选。法院工具的读写入口为 `python -B tools/codex.py court --help`。正式X/F/C/U的任务级记录通过 `task parameters --root TASK --input task-parameters.json` 保存，读取时省略input。每条M的初始化仍走line create。输入对象为 `{"parameters":{"X":0,"F":0,"C":1},"reasons":{"F":"本任务以现有原件完成，不另设社区项目下限"}}`；X/C/U 核对当前实际选择。显式 U 写在调用头部。同任务明确变更可用 `task handle --u0-council 0|1` 绑定当前原话。改变X/C须先按真实用户来源走task message/handle；自然语言C选择用`task handle --court-mode 0|1`绑定当前原话，显式头部C自动应用，HELP/损坏/终止输入不能授权改变。

`court open` 固定待返回result、key_changes、argument_scope三段实质正文及artifacts/delivery_files实际字节和过程/需求来源，七个角色包括双方各一位律师和实际书记员；`submit`保存公诉意图级审查、控辩论证及全体同等暴力威慑，`verdict`保存法官逐项裁判。`record`保存实际书记员的证据索引、一致性核对、检索来源与长程公开审判记录，当前裁判须纳入记录后才能关闭或发送。须再执行时`remand`保存有理由的完整自定义配置，实际执行后`review`核对完成来源并建立复审。`status`与正常return检查使用同一当前案卷，旧判决不覆盖新产品或另一个结果。完整JSON对象及实际来源示例见[法院操作示例](examples/COURT_WORKFLOW.md)。示例字段须换成真实材料，不能代替实际角色与执行。

1.5.2及以后，公诉交给控方律师后持续研究并及时补交，不能只交初稿等终审。公诉submit的reviewed_context_sha256使用实际研究后取得的status.prosecution_context_sha256；新的控辩或被告陈述使旧公诉研究过时，法官verdict前须有覆盖当前材料的公诉研究。status.prosecution_review_status显示对应状态；字段只绑定来源上下文，不认证研究实质。新增指控须给各方回应，书记员维持全部增量记录，旧pin不增加该字段。

书记员可复用工具及现有笔记，实际控辩、法官与监庭仍由宿主组织真实身份。X1的最终候选先受审，之后完成原生Gmail发送与读回，正常return最后收口。暂停或终止保留真实未完，不能改写成无罪。

1.6+法院CLI默认返回短回执，`--full`按需取得完整对象；旧pin默认及Python API仍完整。`court packet --root TASK --role ROLE`提供当前原件入口、角色必读来源、逐指控有效回应和上轮字节变化；它不产生已读或研究证明。新C选择及历史进入RETURN与材料绑定。

短回执用于登记/状态，packet用于真实初读、受影响再入或恢复，可能比status大。取得足够材料后继续该问题，按新材料、身份变化或实际失效刷新；不要每次提交前机械串行status、packet与全量重读。packet的record_locator和current_user_input.snapshot_locator可取得本轮真实用户字节，原补充文件日后改变也不替换受审快照。

## 两层 API 协作者请求宿主工作（2.4.2 起）

两层使用同一公开请求格式。在公开正文末尾独立放置 `[[CODEX NATIVE WORK]]`，接 JSON 数组，再放置 `[[END CODEX NATIVE WORK]]`。每项包含 `work` 和 `informs` 两个非空字符串，说明具体工作及其服务的判断。第一层沿 `council native-work`、`native-work-return` 和 `NATIVE_WORK_RETURN` 轮执行。

第二层执行 `consult work --root TASK --exchange-id REQUEST` 读取已完整收到且型号匹配的实际请求。Codex 完成工作后准备 UTF-8 JSON 文件，例如 `{"work-实际ID":{"outcome":"COMPLETE","output":"result.md","sources":["original-window.md"]}}`。路径相对该 JSON 文件定位，也可使用明确绝对路径。不可用结果使用 `UNAVAILABLE`，输出中说明实际情况。可选择本次已得到结果的部分工作 ID，后续继续回传其余需要的结果。

执行 `consult prepare --root TASK --input current.md --model 请求模型 --continue-from REQUEST --work-return returns.json`，并沿用实际 `--guidance` 或正式产出参数。此步将原请求与输出、原件字节及散列冻结入实际请求，不凭文件路径假装传入内容。执行正常 Split、预算预留和 `call` 后才算实际发送。调用前重新核对原公开工作身份、当前输入及已准备的结果快照。Main 继续承接新的需求并组织实际成果，辅助工作清单本身不能作为完成稿。

## 同 pin 按需模块

执行核心只承载通用任务责任。实际开展 D/V/M 协作前读 collaboration；使用外部作者读 consult，议会读 council；C1 读 court；论文池读 paper-pool；选技能读 student-study 及实际技能；CC 具体调查读 community-cry；Main 换宿主读 main；Chat 载入读 chat；X1 文件操作读 delivery。manifest.feature_modules 列出准确文件，各按原 pin 的散列核对，不取 mutable ref 的混合正文。

可用 `acquire --stage module --module NAME --continue-from VERIFIED_EXECUTION --out NEW_DIRECTORY` 继续已验证的执行获取。只读取同 SHA 及声明模块，不重新解析 HEAD。GitHub 连接器也可按同 SHA 取模块并核对散列。已经完整读取且版本未变的规则按实际记忆与需要回取，不每次工具动作机械重读。新原始前缀的在线获取义务保持。
