# DIGR 4.0.0 使用说明

默认 L4，连续 Main 负责研究与制作，独立工作者负责 D/V，外部协调、复审、计时、交付和上下文由各自职责落实。实际任务先结合量化档位校准生效计划。L1.4 走可绑定的宿主收口，接受显式硬时长。旧任务沿原 pin 恢复。

| 调用 | 用途 |
| --- | --- |
| DIGR：任务 | Default 参考，按实际工作推导投入。 |
| DIGR(Max)：任务 | 高投入研究支配前提，复审由实际争点与风险决定。 |
| DIGR(L=1.4,min=30min)：任务 | 单 Chat 连续研究与宿主硬计时。 |
| DIGR(F=10,D=2)：任务 | 十个合格社区项目先研、两项成熟竞争研究。 |
| DIGR(C=1)：任务 | 增加按争点响应的复审。 |
| DIGR(0)：任务 | 关闭第一层外部协作。可与其它调用参数同写。 |
| DIGR(Claude=2.41,Gemini)：任务 | 分别授权第二层；实际作者任务按委托选择。 |
| DIGR(min=60min)：任务 | 有效工作硬下限，需要真实计量。 |
| DIGR(target=60min)：任务 | 软时间目标，按实际问题安排。 |
| DIGR(X=1)：任务 | 选择已授权的本人 Gmail 最终文件出口。 |

## 完整参数调用

`DIGR(N=10,T=90min,R=3,B=0,S(n=2,t=25min,r=1,b=0),D=2,V=2,L=4,M=1,X=0,F=3,C=1,U=0)：任务`

N 推进，R 重研整体，D 强竞争路线，V 持续异质研究，S 来源工作面，F 不同社区项目最低数。T/t 记实际区间并集，B/b 选择软硬策略。M>1 形成多个完整候选，顺序/独立按实际条件说明。具体责任见 PARAMETERS。L1.4 可以由同一 Chat 完成 D/V，用户明确要求独立时需要真实独立来源。

单冒号默认开放第一层共享 0.25 美元预算，独立 `0` 关闭第一层。第二层只授权实际点名模型，默认各 1.25 美元。钱包与更窄限额共同约束，主干 API 费用另有实际授权。请教按问题价值启动，无固定首发要求。调用前 Split、单次发送、原文增量转播和真实对账继续执行。

## 使用入口与工具

Codex 在线入口沿 ROUTER.experimental，完整 pin 决定语义。普通本机工具从同版 tools/codex.py 进入：profile、task/line、workbench、visits、continuity、main、review/court、paper-pool、consult、council、delivery、return 和 usage。工具不派发模型或认证内容质量，实际调用除 consult call/council run-round 外不发送模型请求。

`profile export chat-deep --out D:/task/DIGR-L1.4.md` 导出可独立载入的完整 Chat 规约。`continuity checkpoint/packet` 保存与恢复公开理解；`main claim/packet/apply` 支持真实 Chat/API Main 的宿主交接和候选应用。运行示例与版本边界见 WORKBENCH/MAIN。导出不改远端 Chat 设置。

chat export --pin VERSION@SHA --out NEW_DIRECTORY 同源导出手机/网页完整配置、短引导和继续文本；chat packet 读取当前候选与已知欠项。chat opening 只读返回 INT 的真实来源与边界，不确认 U0 或选定路线。普通 Chat 是提示约束；可选 chat bind/feedback/unbind 需要实际支持 Stop 的宿主，不自动安装或创建后台能力。

过程及时说明实质发现和落实，结尾先交成果及理由。无需固定六节、逐单位自提醒或机械工作表。C1 当前判决与 X1 实际发送读回仍按实际完成。旧 L3、七角色庭审、固定 schema 3 和根 5.0.0-alpha.5 协议均属于其冻结旧入口，不静默迁移。
