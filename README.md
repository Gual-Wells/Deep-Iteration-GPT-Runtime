# DIGR Codex 6.2

正式调用 DIGR 即委托 Main 自主选择全部未指定参数并授予对应任务内权限。用户的明确选择、限制和停止优先。连续 Main 亲自读材料、发展方案、处理独立研究者的反例并决定成品。新任务只使用 L4。聚焦问题要能区分不同解释，开放研究在方案定型前引入独立挑战。实际研究可改变计划。用户明确指定的数量与时长保持有效。

[使用说明](codex/HELP.md) · [核心协议](codex/PROTOCOL.md) · [研究投入](codex/PARAMETERS.md) · [工作工具](codex/WORKBENCH.md) · [公开流](codex/LIVE.md)

## 使用

选择 codex/codex-host-adaptation 通道后，按 [启动约定](codex/STARTUP.md) 取得不可变版本。调用举例：

```text
DIGR：比较两种解释，找出哪项事实会改变判断。
DIGR(Max,0)：从失效案例出发，重做现有实现。
DIGR(F=6,D=2)：研究可借用的工程机制和有力反例。
```

[当前分发](codex/manifest.json) 为 6.2.0。6.1.0 及更早任务沿原 pin 和对应执行器，不重解释或迁移。根 manifest.json 仍属于另一冻结入口。此版退出 L1.4 与 Chat 配置导出。

## 附属项目

Main 按任务需要直接调用[五个附属项目](codex/ADDONS.md)。使用 `python -B tools/codex.py addons` 查看入口，使用 `python -B tools/codex.py vultr plans --region sea --cpu 8` 查询远端算力。发现和列举项目不启动作业。

## 主要变化

- Main 依据原件选任务范围，按发现、诊断、制作、论证或创作分别校准。完整用户输入与有效修订可回读。执行器停止按关键词分派硬工作量，时间可由 Main 据任务安排。
- 新的独立问题包只给待解问题，真实派发、返回、取舍和应用各自核对。社区先研也接受有材料的弃案、原型和失败。单纯开始探索或补转不改动已选正文。
- 观察者可解释已公开动作。原生阶段与外部原文独立投递，同会话读回。编辑者只收到已选公开稿，Main 对照差异确定交付。工具不新增付费授权，也不自行取得主对话发言权。

## 验证

```powershell
python -B tools/codex.py profile refresh
python -B tools/codex.py profile check
python -B -X utf8 -m unittest discover -s tests
python -B -X utf8 tests/validate_repo.py
python -B tools/build_release.py --output D:/task/DIGR-6.2.0.zip
```

[版本记录](CHANGELOG.md) · [历史 L4 复盘](docs/research/digr-generation-4/RETROSPECTIVE.md)
