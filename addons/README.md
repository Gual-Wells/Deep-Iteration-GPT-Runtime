# DIGR Codex 附属项目

| 项目 | 职责 |
| --- | --- |
| [Paper Pool](../codex/PAPER_POOL.md) | 根据研究问题检索论文池，返回可回查的摘要、解释及来源 |
| [多联数据库](multi-database/README.md) | 管理用户各项工作的共享存储、资源归属和恢复入口 |
| [论文海选](paper-scout/README.md) | 将跨轮研究输入和所得关联回查，通过多联数据库保存私有版本与实验引用 |
| [Vultr](vultr/README.md) | 查询机器库存和区域价格，运行临时 CPU/GPU 作业，回传结果并核实销毁 |
| [OpenAI Delegate](openai-delegate/README.md) | 复用已绑定的 OpenAI 项目密钥委派文本任务，预估费用、流式返回正文并记录用量 |

正式任务按工作需要直接使用任意组合，无需用户点名。入口与示例见 [附属项目调用](../codex/ADDONS.md)。在仓库根目录或同版分发目录查看全部入口。摘要证据的适用范围以实际取得的材料为准。

```text
python -B tools/codex.py addons
python -B tools/codex.py addons vultr status
```

正式任务通过 [DIGR Codex](../codex/HELP.md) 进入。Main 为学术任务选择实质的 Paper Pool 研究，可以本线顺序完成或按实际需要选择协作者，处理所得进入当前成果。根 stable 有自己的[清单](../manifest.json)和[启动协议](../entry/STARTUP.md)。

## 历史任务恢复

DIGRP、Voice Companion、Paper Knowledge、English-Spoken-Preprint 和 Personal Context 在 2.0 退役。历史任务按记录中的 `P_run=版本@完整 SHA` 找回相应分发，使用原版本的工具与原数据绑定。对应项目的说明、命令和技能可从相同 Git SHA 的源树取回。[1.9.0 附属目录归档](https://github.com/Gual-Wells/Deep-Iteration-GPT-Runtime/blob/7223b4722739a63b6cff37163a6ea6b0f2c04854/addons/README.md)
