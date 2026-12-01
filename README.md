# DIGR 3.2 · 连续研究与 Chat 执行主干

Main 连贯理解委托、深入材料、发展竞争路线、制作并交付结果。默认 **L4/M1**，需要同一套理解的工作留在主线，按问题选择工具、作者与独立意见。**L1.4** 是供单 Chat 直接使用的完整同语义方案。

[执行协议](codex/PROTOCOL.md) · [使用说明](codex/HELP.md) · [参数责任](codex/PARAMETERS.md) · [完整 Chat 规约](codex/CHAT_DEEP.md) · [Chat 新一代设计与适配](docs/CODEX_CHAT_GENERATION.md) · [L4 基础](docs/CODEX_L4_GENERATION.md)

## 在 Codex 中使用

明确选用本通道后，用 [ROUTER.experimental.txt](codex/ROUTER.experimental.txt) 替换已有 DIGR 路由段，其它个人偏好独立保留。当前原始消息开头精确 DIGR 或深度迭代才触发候选获取；先真实取得 codex/codex-host-adaptation 当前完整 SHA，再同 SHA 读取 manifest、VERSION 和启动/执行正文。引用、历史与工具结果不产生调用。

```text
DIGR：深入研究这个问题，形成有依据、可使用的完整结果。
DIGR(Max,F=10,D=2)：研究社区经验与强替代，完成本任务。
DIGR(C=1)：完成任务，并针对实际争点复审。
DIGR(0)：完成任务，关闭第一层外部协作。
DIGR(Claude=2.41,Gemini)：按所委托的作者范围研究与制作。
```

五档为投入取向，默认不添加 N/R/D/V 数字下限。记录中的 0 表示零最低计数，完整委托与研究品质仍须完成。显式数量、原件范围、完整证明和硬时长按原意履行。所有档位 C 默认 0，X/F/U 默认 0。实际模型与 effort 保持宿主设置。

N 实质推进，R 重研整体，D 发展足以竞争的强替代，V 持续进入异质领域，S/F 研究真实来源与社区项目并把具体知识用于成果。T/t 记实际 WORK+SOURCE / SOURCE 区间并集。L4/L1.4 表示执行方式，实际独立性单独说明。C1 按争点响应，限制常规补充与复议，决定性新证据或新推论可以重开。

## Chat 与 API Main

载入 [CHAT_DEEP.md](codex/CHAT_DEEP.md) 选择 L1.4，该文件包含完整规约。导出命令：

```powershell
python -B tools/codex.py profile export chat-deep --out D:/task/DIGR-L1.4.md
```

本版重写完整 L1.4，并同源导出手机/网页的完整配置、短引导与继续文本：

```powershell
python -B tools/codex.py chat export --pin 3.2.0@FULL_40_CHARACTER_COMMIT_SHA --out D:/task/chat-kit
```

较大配置内置完整规约；较小配置保留执行核并要求实际取得全文。固定全文与在线仓库入口选一种，日常偏好独立保留。导出、版本与字节检查不等于 Chat 行为验证。3.0 Chat 实际试用失败已纳入本次设计，5.6 回退不作为方案。旧根 stable 路由保留历史身份，不用于新 L1.4。

有实际执行连接的 Chat、Claude API 或其它宿主，可用 main claim/packet/apply/reconcile 接入同一任务。外部 Main 读取材料与真实结果、继续判断并提交实际候选，执行宿主落实工具工作。桥不发模型请求、不改远端 Chat 配置、不授予主干 API 预算。3.1 的 chat packet 与正常 return close 读取既有工作线和恢复记录中的真实欠项；可选 Stop 反馈限定任务/会话并有限续接，不自动安装或授予普通 Chat 后台能力。详见 [MAIN](codex/MAIN.md)。

## 本地工具与长任务

核心运行时仅用 Python 3.10+ 标准库。统一入口是 tools/codex.py，提供 profile、task/line、foundation、workbench、visits、continuity、main、review/court、paper-pool、consult、council、delivery、return 和 usage。工具不替模型研究、派发代理或认证质量。实际外部模型发送仅由显式 consult call/council run-round 完成。

```powershell
python -B tools/codex.py profile check
python -B tools/codex.py acquire --stage startup --out D:/task/acquired
python -B tools/codex.py line create --root D:/task/run --id M01 --owner Main
python -B tools/codex.py continuity packet --root D:/task/run
```

真实执行前按已取得的完整 pin 建立任务、取得全部核心并采用真实委托的 foundation，详见 [工作工具手册](codex/WORKBENCH.md)。普通任务无需额外参数表。长任务复用一份 WORK.md，保留有效理解、条件、原件、候选与排除理由、成果和未决问题，压缩后继续。停滞时允许重建理解。

[Paper Pool](codex/PAPER_POOL.md) 支持 Main 顺序研究并保留原材料要求；[Community Cry](codex/COMMUNITY_CRY.md) 用于本案真实纠正；[Student Study](codex/STUDENT_STUDY.md) 按用途采用技能。

## 资源、交付与版本

第一层默认每任务共享 0.25 美元。调用头中的独立 `0` 只关闭第一层外部协作。第二层只授权调用头点名的 Claude/Gemini/Grok，默认各 1.25 美元，显式金额覆盖，真实钱包与更窄限额共同约束。请教按问题价值启动，无固定首发要求。准备、Split、单次发送、公开增量原文转播及未知费用预留继续生效。主干 API 预算单独建立。

X 默认 0，当前聊天与本地成果交付。显式 X1 通过已连接的本人 Gmail 发送真正最终文件并读回。未知结果先查询，不自动重发。C1 使用当前争点判决，实际交付与内容完成分别报告。

本分支活动 profile 为 [codex/manifest.json](codex/manifest.json) 的 **3.2.0**。已冻结任务保留原工具和完整 pin。根 [manifest.json](manifest.json) 的 **5.0.0-alpha.5** 与旧附属执行器保留独立旧语义，不是 L4/L1.4 入口。[兼容说明](docs/CODEX_STABLE_COMPATIBILITY.md)。

维护时在指定的测试环境安装 requirements-test.txt，修改正文后刷新执行包，再运行源码全套、仓库验证与完整冷包检查：

```powershell
python -B tools/codex.py profile refresh
python -B -X utf8 -m unittest discover -s tests -p "test_*.py"
python -B -X utf8 tests/validate_repo.py
python -B tools/build_release.py --output D:/task/DIGR-3.2.0.zip
```

测试证明相应入口和状态行为，模型质量与节省幅度依各自实际证据报告。[CHANGELOG](CHANGELOG.md) · [本轮研究与验证](docs/research/chat-generation-20261201/WORK.md)
