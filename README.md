# DIGR for Codex · Stable 2.4.2

`DIGR：任务` 开放第一层研究议会，各外部模型每任务共享 0.25 美元。用 `Claude`、`Gemini`、`Grok` 在单冒号前分别授权第二层内容协作，每个获授权模型默认独享 1.25 美元。`DIGR(Claude=2.41, Gemini)：任务` 将 Claude 的上限设为 2.41 美元，Gemini 使用默认额度。原生 Codex 与外部模型的成果按同一标准比较。真实钱包及用户给出的更窄限额共同约束实际提交。见[当前协议](codex/PROTOCOL.md)和[使用说明](codex/HELP.md)。

同一笔额度不足时，第二层优先，每层按 Claude → Gemini → Grok 分配。付费请求按余额缩减输出，付不起最小请求时停止相应调用，任务由 Codex 继续交付。

用 `DIGR(F=3)：任务` 要求先研究至少三个来自相关公开社区的高评价特色项目，再据此决定相关方案。项目按任务去重，每个项目要进入实际比较；达额后，已采用的具体内容继续参与生产、修订、分工和恢复。五档F参考为0、2、3、4、6，INIT前按实际任务推断并保存正式目标，详见 [F 的完整规则](codex/PARAMETERS.md#f-公开社区项目先研)。

[原语宪法](codex/CONSTITUTION.md)适用于整个当前 Codex 协议。正式内容委托按 [CONSULT](codex/CONSULT.md) 发起同题独立产出、所选外部协作者裁决及 Main 落实。既有任务按原 pin 接续，适用关系见[兼容范围](docs/CODEX_STABLE_COMPATIBILITY.md)。

Codex 按当前模型和推理设置工作。五档提供任务强度推断的偏好基准。Main 主动寻找有价值的深入工作，若额外投入能承担实质推进、整体重开或独立研究，就提高相应参数。预见超巨量批任务时，可依据材料、分批收益和验收条件设计多档协作。明确的任务更新用 `DO：` 接入现有任务，费用答复只取得相应费用许可。冻结旧任务按完整原 pin 与工具恢复。历史变更见 [CHANGELOG](CHANGELOG.md)。

概念、机制、协议和方案分析以逻辑论证完成。真实检验用于核对明确事实与实际工程，限制只约束实际受影响的决定或行动。已有明确委托和适用的局部工作继续处理。[共同分析方法](docs/LOGIC_FIRST_ANALYSIS.md)。

未选档时以 Default 的 N12/R4/D3/V3/L3/M1 为参考。Main 根据实际任务确定生效配置。

N/T/R/B/S(n,t,r,b)/D/V/L/M/X/F/C/U 的完整调用见[使用说明](codex/HELP.md#完整参数调用)。`X=0`选择当前聊天，显式`X=1`选择本人 Gmail，旧`(X)`和`(X=Gmail)`兼容。C独立控制庭审：新任务Max默认C1、其余档C0，显式选择优先，同任务省略继承。`DIGR(Less,C=1)：任务`与`DIGR(Max,C=0)：任务`均可正常调用。实际C1在原责任完成后按[COURT](codex/COURT.md)接受真实七角色庭审，控辩双方各一位律师，书记员主动维护原件与全程案卷，黑警平等暴力威慑全体，公诉覆盖意图理解与默认忽略，交给控方律师后仍持续研究全流程诉点并及时递交，成立问题重新估参、执行和复审，直到当前无罪或误差不致罪后完成交付。X1的最终候选先审，之后发送并读回。

[Community Cry](codex/COMMUNITY_CRY.md) 以可追溯的社区证据支持日常纠偏与黑警的当庭介入。每个实际参数行为输出后核对当前协议。黑警介入自动进入执行报错。

[Student Study](codex/STUDENT_STUDY.md) 从作品、使用反馈和核对后的改法提炼可复用技能。开卷资料与考前速成是首个条目，DIGR 依据当前任务用途在决定结构前读取对应技能。

[X 文件交付](codex/DELIVERY.md)作用于任务约定的最终文件。新任务可用 `DIGR(N=16,R=4,X=1)：…` 发送至本机配置的本人 Gmail 并读回。仅文字交付的任务沿当前聊天返回正文。

0.8.3接入社区 Anti-Defensive Writing：有据主张先行，删除重复辩护、叠加保留和自我贬低，必要限定准确落在相关主张。核心规则进入必读PROTOCOL、RETURN及普通任务轻量约定；中英双语完整技能连同不可变来源和MIT许可随分发提供。[来源与接入说明](docs/CODEX_ANTI_DEFENSIVE_UPGRADE.md)。

0.8.2修正现实信息不完备下的决策与未完成任务接续：有据中心判断不被最坏情况替换，普通补充/NEW_TURN不终结DIGR，暂停与终结按真实状态保留，正常结束复用当前RETURN。规则进入所有本通道任务的必读正文与运行工具。[行为、API兼容与验证范围](docs/CODEX_REAL_WORLD_CONTINUITY_UPGRADE.md)。

**让深入研究、竞争方案和实际制作共同推动任务结果。**

[默认返回](codex/RETURN.md)在对话正文呈现结果、工作表和参数等内容，并按发生顺序汇报「执行报错」。各参与者共用 Begin/End 记录，T/t 按同一任务的区间并集统计。消息、决定、产物和返回沿原 pin 接续。

0.7新增[U0前置任务工程](codex/FOUNDATION.md)：先调查已有材料，把完整结果、处理粒度、依赖、竞争路线和资源去向说清，经问答纠偏与明确决定后再全面执行。前置与正式任务独立预算、独立计时；已确认续做只问重要变化。[本轮研究与实际工作](docs/research/codex-task-foundation-20261109/WORK.md)记录了取舍和验证范围。

[Codex效果实验全量归档](docs/research/codex-evaluation-20261109/README.md)保留了试题、全部产物、D/V研究、公开轨迹和方法更正。原默认配置比较因调用与截断条件不匹配而撤回；局部代码改进及原始观测保留。

DIGR 是一套由模型承担研究、判断与制作的工作协议。它鼓励深入真实材料，发展有内容的候选，认真重开整条路线，并让独立研究产生实际后果。目标是用户能拿来使用的结果：一份有依据的研究、一件完整作品，或经过真实路径验证的修复。

本分支提供 Codex 候选通道与配套本地工具。模型选择问题和方法、调用宿主能力、处理返回并交付；Python 工具负责取得仓库原文、取回材料、保存接续位置和记录活动区间。

[Paper Pool](codex/PAPER_POOL.md)是 2.0 的唯一[附属项目](addons/README.md)。正式学术任务按研究问题安排独立的 Paper Pool 工作。工具提供论文池检索和可回查的证据，研究结果进入当前候选的取舍。

1.x 的 DIGRP、Voice Companion、Paper Knowledge、English-Spoken-Preprint 和 Personal Context 已从当前入口退役，历史任务沿原 `P_run`、原版工具和原数据绑定接续。[1.9.0 附属目录归档](https://github.com/Gual-Wells/Deep-Iteration-GPT-Runtime/blob/7223b4722739a63b6cff37163a6ea6b0f2c04854/addons/README.md)

[真人参与实训](research/codex-participation/README.md)是独立的设计探索。

## 从你的用途进入

| 你现在要做什么 | 从哪里开始 |
| --- | --- |
| 在普通任务中采用这些交付偏好 | 将 [轻量工作约定](codex/AGENTS.light.md) 合并到适用的 AGENTS 指令；照常提问，不建立 DIGR 参数与计时。 |
| 明确让 Codex 为一个任务投入深研究与独立协作 | 按下节启用 [Codex 路由](codex/ROUTER.experimental.txt)，再发送显式任务。当前协议入口为 [codex/manifest.json](codex/manifest.json)。 |
| 只想取回材料、整理正在进行的工作或接续一个任务 | 使用下方的本地工具。工作台可直接用于普通任务。 |
| 从论文池定位与当前问题有关的材料 | 见 [Paper Pool](codex/PAPER_POOL.md)。在仓库或同版分发目录运行 `python -B tools/codex.py paper-pool --help`。 |
| 继续使用既有 stable 通道 | 使用根 [manifest.json](manifest.json)、[启动协议](entry/STARTUP.md) 与 [帮助](entry/HELP.md)。根版本保持 **5.0.0-alpha.5**。 |

Codex 与根 stable 分别版本化。选择 Codex 时，按 `codex/` 解释参数、时钟前提和返回；stable 保留自己的执行器与证明语义。

## 在 Codex 中开始

1. 明确选用本 Codex 通道后，将 [ROUTER.experimental.txt](codex/ROUTER.experimental.txt) 放入适用的宿主 AGENTS 指令，**替换已有 DIGR 路由段**，日常偏好独立保留。一个入口只保留一个通道。可用 `python -B tools/codex.py profile export codex-agents --out D:/task/AGENTS-codex.txt` 一次导出薄路由与轻量块，合并时保留其它个人约定；导出不自动安装。
2. 在宿主实际加载该指令的新运行中发送 `DIGR/help`，查看当前仓库版本的调用说明。路由文件与 CLI 都不会自动安装或改写全局配置；已有运行也不能据此视为已经加载新指令。
3. 发送一项真实任务，例如：

```text
DIGR：比较这个项目的两种发布方案，实际验证关键路径，给出可直接使用的方案与依据。
```

每条消息只去开头空白，精确大写 `DIGR` 或精确 `深度迭代` 才命中候选路由。命中后，宿主先真实取得 `codex/codex-host-adaptation` 当前 HEAD 的完整 40 位 SHA，再按同一 SHA 读取 `codex/manifest.json`、`codex/VERSION` 和启动切片，由取得的协议分类和继续加载。帮助与普通讨论不建立深执行；`digr`、`Digr` 不命中。运行中的补充消息若再次命中前缀，仍需实际获取，原任务的执行 pin 保持冻结。

可按用途显式选择投入：

| 调用 | 含义 |
| --- | --- |
| `DIGR：任务` | 在能改变结果的取舍定案前安排一次独立首发。参考 Default，根据实际任务推断初始投入。 |
| `DIGR(Claude)：用 Sonnet 独立撰写这份技术说明` | 授权 Claude 做第二层正式产出，由 Main 比较候选并交付。 |
| `DIGR(Gemini, Grok=2.41)：分别研究并撰写候选` | Gemini 使用默认 1.25 美元，Grok 使用 2.41 美元，分别核算第二层费用。 |
| `DIGR(M(2))：任务` | 两条完整独立 Main，各自初始化、研究制作、承担本线责任并收敛，然后比较。 |
| `DIGR(target=60min)：任务` | 软时间目标，模型仍按结果决定是否继续。 |
| `DIGR(min=60min)：任务` | 有效工作硬下限，需要真实时间证据。 |
| `DIGR(standard)：任务` | 选择 Light 偏好，参考 N2/R1/D0/V0/L3/M1 与源方式 AUTO。 |

时间默认采用按任务推断的软目标，来源默认 REQUIRED。Main 在正式初始化前可据任务把未指定项推断为高于、低于或等于档位基准的值。显式值、用户纠正和实际限制按协议处理。完整调用与冲突规则见 [HELP](codex/HELP.md) 和 [PARAMETERS](codex/PARAMETERS.md)。

### 怎样判断任务确实在推进

初始化应展示基准来源、实际显式值、本次生效配置及任务依据，同时给出 `P_run=版本@完整SHA` 和实际时钟能力。过程应显示具体问题、所得和对成品的影响，标明独立返回及 Main 的处理。最终先交结果和入口，再报责任与时间事实。色块与身份的完整格式见 [LIVE](codex/LIVE.md)。

| 责任 | 它在任务里意味着什么 |
| --- | --- |
| **F · 公开项目先研** | 定案前研究几个合格项目，依据社区评价和项目原件形成实际取舍。跨社区和多条 Main 共用任务总数。 |
| **N · 推进** | 一项有交付意义的问题，经研究、比较或制作产生实质进展。搜索、打开、记笔记不能各拆成一轮。 |
| **R · 整体重开** | 重新研究完整候选及其路线，认真比较能改变整体判断的解释或方案，落实改变或给出有内容的保留理由。 |
| **D · 竞争性介入** | 独立者找到攻击口、形成强替代并实际研究或试作；Main 回答中心主张并处理后果。 |
| **V · 持续独立领域** | 从研究形成有距离的分域，发展自己的材料、问题与成果，在相关变化后继续研究。 |
| **M · 完整主进度** | 每条 Main 都承担完整的研究、制作与综合责任；M2 的 N/R/D/V 分别履行。 |
| **L3 · 实际隔离** | 真实独立代理、受控输入、分开的模型历史与工具执行循环。共享磁盘仍受任务边界约束。 |

这些是责任约定，质量要看实际内容与使用结果。目录数量、进度标签和参数达到下限都不能替代判断。宿主缺少真实独立代理时，D/V 的 L3 责任保留未满足状态；有价值且不依赖该能力的工作继续。预算、权限和停止要求按 [PERMISSIONS](codex/PERMISSIONS.md) 处理。

## 本地工具：从一份材料开始

核心运行时需要 **Python 3.10+**，使用标准库。以下 Windows PowerShell 示例使用 D 盘存放仓库与任务数据。已签出本分支时，从仓库根目录运行工具即可。首次签出可运行以下命令。

```powershell
git clone --branch codex/codex-host-adaptation --single-branch https://github.com/Gual-Wells/Deep-Iteration-GPT-Runtime.git D:/CodexStorage/workspaces/digr-runtime
Set-Location D:/CodexStorage/workspaces/digr-runtime
python -B tools/codex.py --help
```

### 取回当前问题和原材料

准备两个 UTF-8 文件：`D:/task/request.txt` 保存真实委托，`D:/task/notes.md` 保存本次要读的文本材料或原有笔记。选择新的工作笔记路径：

```powershell
python -B tools/codex.py workbench init --request D:/task/request.txt --work D:/task/WORK.md
python -B tools/codex.py workbench topics --work D:/task/WORK.md
python -B tools/codex.py workbench focus --work D:/task/WORK.md --topic "研究、竞争解释与方案" --material D:/task/notes.md
```

`init` 保留委托，且不覆盖已有工作台。随后直接编辑同一份 `WORK.md`，留下交付用途、用户纠正、关键发现、当前产物和下一步。`focus` 输出原始目标、适用的纠正与当前问题，以及选中材料的原位置和行号，供模型继续研究；文本片段可写成 `D:/task/notes.md:20-45`。已有笔记也可用 `focus --work 原笔记 --request 原始委托`，无需重排整份文档。

准备独立研究输入时，可从同一笔记选出必要材料：

```powershell
python -B tools/codex.py workbench challenge --kind D --work D:/task/WORK.md --question "哪条替代路线可能改变当前整体方案？实际研究和试作后比较。" --candidate D:/task/current.md
```

这里的 `current.md` 必须是实际已有候选。输出交给宿主中的真实独立代理，委托、返回与 Main 处理由模型负责。`challenge` 只组装输入。更完整的取材、记录和 D/V 用法见 [WORKBENCH](codex/WORKBENCH.md)；PDF/EPUB 按实际阅读工具取页段。

### 联网获取与本地检查各做什么

```powershell
python -B tools/codex.py profile check
python -B tools/codex.py acquire --stage startup --out D:/task/acquired
# 模型读启动切片并判断为EXECUTING后，同一次获取继续：
python -B tools/codex.py acquire --stage execution --continue-from D:/task/acquired --out D:/task/executing
```

`profile check` 校验 checkout 的版本、声明文件、哈希与聚合包，结果范围为 `LOCAL_FILE_INTEGRITY`。

`acquire` 真正联网解析 Codex 分支：直接 REST 同轮核对 Git-ref 与 Branches SHA，然后只读取该 SHA 的文件。成功后，新目录中的 `acquisition.json` 给出版本、SHA、取得的文件与请求观察，`codex/` 中保存实际原文。`startup` 只取得启动所需文件；后续是否读取 help 或完整执行正文由同 pin 启动协议决定。CLI 的 `help` / `execution` stage 是文件获取范围，不会调用模型。

获取失败就保留失败；本地检查不能替代当前仓库获取。不带continue-from的独立重跑会重新解析HEAD；同次获取用continue-from保持原pin。保存的接续目录不能代替一条新前缀消息要求的在线获取。宿主也可使用已经连接的真实 GitHub connector；传输规则见 [Codex 路由](codex/ROUTER.experimental.txt)。

### 接续长任务与计时

需要接续时，`task/line`保留原委托、每线完整配置、笔记、产物与未处理事项；0.8.1的`visits`让所有参与者在共同文件记Begin/End，收尾取本run的T/t并集。缺口局部保留，可依据可见记录追加近似补点，不要求进程锚；旧pin仍用自己的`clock`口径。

完整JSON、同pin续读、独立输入、参数修订和恢复操作见[工作工具手册](codex/WORKBENCH.md)。第一次使用只需上面的普通笔记路径，按任务需要再采用这些能力。已有独立工具安装时，可从 CODEX_HOME/digr-codex/toolchain.json 找到绝对CLI入口，从其它项目直接调用，不需把协议复制进项目。

### 其它按需工具

| 命令 | 用途 |
| --- | --- |
| `python -B tools/codex.py profile instructions light` | 输出轻量指令文本，供人工合并；不安装。 |
| `python -B tools/codex.py paper-pool --help` | 查看论文池绑定、检索和来源核对的命令。 |
| `python -B tools/codex.py profile student-study` | 查看本机同版 Student Study 目录，加 `--skill <id>` 读取技能。 |
| `python -B tools/codex.py experience --help` | 保存明确选入的经验片段及出处；后续查看来源位置是否变化。不会自动写入全局 Memory。 |
| `python -B tools/codex.py permissions --help` | 根据实际供给的任务授权、能力与费用事实给行动建议；不执行操作或改变宿主权限。 |

统一 CLI 支持材料准备、事实记录，以及通过显式 `consult call` 或 `council run-round` 发送已授权的外部协作请求。宿主负责启动原生代理、判断研究责任与验收作品。原有 `tools/codex_profile.py`、`tools/codex_workbench.py` 和 `tools/codex_experience.py` 仍可用。

已为纯文本首发完成本机 Split，且同一 OpenRouter 官方接口配置可查询价格和账户实际余额时，可用下面的命令和成员到 Split 文件的 JSON 映射。也可用 `--plan` 提供实际费用事实。完整流程见 [议会操作](codex/COUNCIL.md#本机可运行路径)。

```text
python -B tools/codex.py council run-round --root TASK --council-id ID --round-id 1 --member-splits SPLITS.json
```

## 协议原文与仓库维护

Codex 的执行正文以 [PROTOCOL](codex/PROTOCOL.md) 为入口，按 [manifest](codex/manifest.json) 取得同一不可变 pin 的全部核心。也可读取通过完整性验证的聚合包。[WORKBENCH](codex/WORKBENCH.md) 提供操作说明。

架构与迁移选择见 [Codex适配说明](docs/CODEX_ADAPTATION.md)。维护代码时，在安装 `requirements-test.txt` 的测试环境运行；修改Codex正文后先显式重建本地聚合包：

```text
python -B tools/codex.py profile refresh
python -B -X utf8 -m unittest discover -s tests -p "test_*.py"
python -B -X utf8 tests/validate_repo.py
```

源码发布工具 [tools/build_release.py](tools/build_release.py) 同时生成Codex聚合包/散列和根stable分发材料，排除本机私有.cache与Git入口。测试、版本与哈希核查验证相应代码和分发行为；实际发生的跨任务效果按所观察的范围陈述。

外部协作的公开正文由宿主流式读取并及时转播。宿主负责准备文本、公式和必要图表。

1.6.0在每个真实层级U0后增加短协议自提醒，并优化庭审的增量回应、公诉内容失效、职责阅读、短回执和证据就绪调度。实际成本归因、匿名聚合与可证明的收益范围见[庭审效率研究](docs/CODEX_COURT_EFFICIENCY_1_6.md)。冻结旧任务继续原pin，不跨版本改旧案。
