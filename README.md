# DIGR 5.0 · 连续 Main、确定分工与宿主收口

Main 连贯理解委托、研究、制作并综合结果。默认 **L4** 按当前任务计划分工，独立 D/V、外部协调、时钟、复审和交付各有正常入口。**L1.4** 是单 Chat 主线配合可绑定宿主的执行模式，正式提交由宿主检查实际义务。

[执行协议](codex/PROTOCOL.md) · [使用说明](codex/HELP.md) · [参数责任](codex/PARAMETERS.md) · [完整 Chat 规约](codex/CHAT_DEEP.md) · [Chat 新一代设计与适配](docs/CODEX_CHAT_GENERATION.md) · [L4 基础](docs/CODEX_L4_GENERATION.md)

## 5.0 正式版

本版发布到 `codex/codex-host-adaptation` 的 Codex profile。根 VERSION 是另一条冻结协议。旧任务沿各自的完整 pin 继续。接入步骤见 [工具手册](codex/WORKBENCH.md) 和 [实时发布](codex/LIVE.md)。

任务计划从委托与有效补充中找出漏项。主线决定与实际候选绑定，过期工作包不能回写。外部表达协作只提出建议，Main 核对成品后提交。观察者只读主线公开动作。宿主对外部增量保留逐字正文，以同会话读回确认投递。普通 Chat 的规约可独立使用，正式回执与实时发言需要实际宿主支持。

## 在 Codex 中使用

明确选用本通道后，用 [ROUTER.experimental.txt](codex/ROUTER.experimental.txt) 替换已有 DIGR 路由段，其它个人偏好独立保留。当前原始消息开头精确 DIGR 或深度迭代才触发候选获取；先真实取得 codex/codex-host-adaptation 当前完整 SHA，再同 SHA 读取 manifest、VERSION 和启动/执行正文。引用、历史与工具结果不产生调用。

```text
DIGR：深入研究这个问题，形成有依据、可使用的完整结果。
DIGR(Max,F=10,D=2)：研究社区经验与强替代，完成本任务。
DIGR(C=1)：完成任务，并针对实际争点复审。
DIGR(0)：完成任务，关闭第一层外部协作。
DIGR(Claude=2.41,Gemini)：按所委托的作者范围研究与制作。
```

五档提供不同的实质工作参考。N/R/D/V/S/F 结合任务机会推导，C 和 U 分别随已知复审风险与意图歧义确定，X 由实际授权决定。用户显式数量、原件范围、完整证明和硬时长有效。L1.4 只接受显式硬时间。实际模型与 effort 沿宿主选择。

N 实质推进，R 重研整体，D 发展足以竞争的强替代，V 持续进入异质领域，S/F 研究真实来源与社区项目并把具体知识用于成果。T/t 记实际 WORK+SOURCE / SOURCE 区间并集。L4/L1.4 表示执行方式，实际独立性单独说明。C1 按争点响应，限制常规补充与复议，决定性新证据或新推论可以重开。

## Chat 与 API Main

载入 [CHAT_DEEP.md](codex/CHAT_DEEP.md) 选择 L1.4，该文件包含完整规约。导出命令：

```powershell
python -B tools/codex.py profile export chat-deep --out D:/task/DIGR-L1.4.md
```

本版重写完整 L1.4，并同源导出手机/网页的完整配置、短引导与继续文本：

```powershell
python -B tools/codex.py chat export --pin 5.0.0@FULL_40_CHARACTER_COMMIT_SHA --out D:/task/chat-kit
```

较大配置内置完整规约；较小配置保留执行核并要求实际取得全文。固定全文与在线仓库入口选一种，日常偏好独立保留。导出、版本与字节检查不等于 Chat 行为验证。3.0 Chat 实际试用失败已纳入本次设计，5.6 回退不作为方案。旧根 stable 路由保留历史身份，不用于新 L1.4。

有实际执行连接的 Chat、Claude API 或其它宿主，可用 main claim/packet/apply/reconcile 接入同一任务。外部 Main 读取材料与真实结果、继续判断并提交实际候选，执行宿主落实工具工作。桥不发模型请求、不改远端 Chat 配置、不授予主干 API 预算。3.1 的 chat packet 与正常 return close 读取既有工作线和恢复记录中的真实欠项；可选 Stop 反馈限定任务/会话并有限续接，不自动安装或授予普通 Chat 后台能力。详见 [MAIN](codex/MAIN.md)。

## 本地工具与长任务

核心运行时仅用 Python 3.10+ 标准库。统一入口是 tools/codex.py，提供 profile、task/line、foundation、workbench、visits、continuity、main、review/court、paper-pool、consult、council、delivery、return 和 usage。工具不替模型研究、派发代理或认证质量。实际外部模型发送仅由显式 consult call/council run-round 完成。

```powershell
python -B tools/codex.py profile check
python -B tools/codex.py acquire --stage startup --out D:/task/acquired
python -B tools/codex.py governance plan --root D:/task/run --input D:/task/plan.json
python -B tools/codex.py line create --root D:/task/run --id M01 --owner Main
python -B tools/codex.py continuity packet --root D:/task/run
```

真实执行前按已取得的完整 pin 建立任务、取得全部核心并采用真实委托的 foundation，详见 [工作工具手册](codex/WORKBENCH.md)。普通任务无需额外参数表。长任务复用一份 WORK.md，保留有效理解、条件、原件、候选与排除理由、成果和未决问题，压缩后继续。停滞时允许重建理解。

[Paper Pool](codex/PAPER_POOL.md) 支持 Main 顺序研究并保留原材料要求；[Community Cry](codex/COMMUNITY_CRY.md) 用于本案真实纠正；[Student Study](codex/STUDENT_STUDY.md) 按用途采用技能。

## 资源、交付与版本

第一层默认每任务共享 0.25 美元。调用头中的独立 `0` 只关闭第一层外部协作。第二层只授权调用头点名的 Claude/Gemini/Grok，默认各 1.25 美元，显式金额覆盖，真实钱包与更窄限额共同约束。请教按问题价值启动，无固定首发要求。准备、Split、单次发送、公开增量原文转播及未知费用预留继续生效。主干 API 预算单独建立。

X 默认 0，当前聊天与本地成果交付。显式 X1 通过已连接的本人 Gmail 发送真正最终文件并读回。未知结果先查询，不自动重发。C1 使用当前争点判决，实际交付与内容完成分别报告。

本分支交付 [Codex profile](codex/manifest.json) **5.0.0**。执行前用 `host run` 选定和已取得 pin 对应的分发。现有任务沿原 pin 接续。用户可见的原生阶段及外部正文由绑定宿主发布与核对。见 [LIVE](codex/LIVE.md) 与 [本机复盘](docs/research/digr-generation-4/RETROSPECTIVE.md)。根 [manifest.json](manifest.json) 记录独立的 **5.0.0-alpha.5**。

维护时在指定的测试环境安装 requirements-test.txt，修改正文后刷新执行包，再运行源码全套、仓库验证与完整冷包检查：

```powershell
python -B tools/codex.py profile refresh
python -B -X utf8 -m unittest discover -s tests -p "test_*.py"
python -B -X utf8 tests/validate_repo.py
python -B tools/build_release.py --output D:/task/DIGR-4.0.1.zip
```

测试证明相应入口和状态行为，模型质量与节省幅度依各自实际证据报告。[CHANGELOG](CHANGELOG.md) · [本轮研究与验证](docs/research/chat-generation-20261201/WORK.md)
