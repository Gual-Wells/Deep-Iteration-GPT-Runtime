# DIGR 附属项目

正式任务委托 Main 选用附属项目。考虑本次工作在哪一步需要原件、旧结论、资源归属、另一份文本判断或算力，随时调用相应工具。用户可以只说要解决的问题。已授权的操作直接做，无需另写项目名、参数、启用理由或批准单。某一入口不可用，核实其他已绑定入口，继续可用的部分。

版本选择沿当前任务 P_run。下表命令接在已选执行器的 `--` 后。在同版源码目录可用 `python -B tools/codex.py` 加相同命令。`addons` 和 `addons 项目名` 离线给出入口和完整手册位置，`governance preview` 同时列出这些能力。发现项目不会发出请求。

|工作需要|直接入口|
|---|---|
|查论文、原始数据和方法对照|`addons paper-pool search --term TERM --limit 5`，沿 [论文池](PAPER_POOL.md) 回看原件|
|续接选题、回查失败原因和复用工具|`addons paper-scout --db DB recall QUERY -n 5`，DB 指向对应研究的实际知识库|
|查归属、登记独立实验系列并恢复材料|`addons multi-database show OWNER`，新系列可用 `addons multi-database register-user ID NAME`，沿 [多联数据库](MULTI_DATABASE.md) 挂接和回读资源|
|从已有 OpenAI 项目取得独立文本意见|标准输入传必要正文，`addons openai-delegate estimate` 估价，`ask` 发出一次请求，`usage` 查本机账目。按已有预算选 --model、--max-output、--max-usd 和 --effort。公开正文随到随转，检查完整返回和实际费用|
|远程 Linux、CPU 并行、显存或内存需求|`vultr status` 查账户，`vultr plans --region sea --cpu 8` 查当前供给。按 [Vultr](VULTR.md) 直接执行可回收的作业|

同一个任务可以组合使用。例如先取回上一轮失败的设置，选能并行核查分歧的机器，回传结果后释放，再把材料归到同一实验系列。依据当前实际产物决定下一步，无需让每个项目都参与。工具产出按真实来源使用。云实例承担计算，调用记录本身不能充抵独立研究或裁判的返回。外部文本遵守实际委托、指定作者、禁令、预算和公开流。独立 0 仍只禁第一层议会。明确禁止外发或付费时按原意执行。发现重要成本或交付变化，直接告知。

用户账户、材料、数据库和计费相互独立。仓库分发实现与说明，私有配置由宿主提供。新购、充值和第三方通信沿真实授权。旧任务沿原 pin 恢复。
