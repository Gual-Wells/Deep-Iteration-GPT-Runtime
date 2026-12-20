# Vultr 临时算力

需要并行跑对照、可重建 Linux 环境、大内存或 GPU 时，Main 直接比较本地条件与远端能节省的工作。先用当前任务的实际规模选规格，估计准备环境、上传、计算和回收的总时长。已有任务委托、账户与可支配预算覆盖时直接运行，无需用户点名 Vultr、写命令或重复确认。按需要报告所选区域、资源、预计费用和结果。查询不创建实例。

`vultr` 和 `addons vultr` 使用同一入口。下列命令接在同版执行器后。示例预算仅演示写法。

~~~text
vultr status
vultr regions
vultr images
vultr plans --region sea --cpu 8 --ram 16384
vultr plans --region lax --gpu --vram 24
vultr quote --region sea --cpu 8 --ram 16384 --minutes 45
vultr run --root TASK --region sea --cpu 8 --ram 16384 --minutes 45 --max-usd 1 --script compare.sh --upload cases.json --collect results.json
vultr status --root TASK
~~~

TASK 是当前 DIGR 任务目录。Main 将本次需要的 UTF-8、LF 结尾 Bash 脚本和输入放在该目录下，以相对路径指名。文件按基本名送到远端 /root，脚本经标准输入执行。--upload 和 --collect 可重复，输出名均为单个文件名。只传本任务允许外发的材料。结果目录位于 TASK/vultr 下，包含标准输出、错误和成功取回的文件。核对结果与退出码，未完成的结果按缺项处理。生成的实验数据按原有项目归属保存。run 在取回后立即释放临时主机，脚本失败也执行清理。若需要远端材料可持续取回，用 start 和 exec。

多次短作业共用主机时，`start` 使用与 run 相同的实例参数，省去脚本和文件。后续 `exec --root TASK --script next.sh --collect results.json` 复用它，最后 `release --root TASK`。需要并行机器时分配不同 --slot，后续命令带上原 slot。默认 slot 为 main。没有任意目标地址、旧项目实例或外部 ID 的删除入口。停止、暂停、到期或提前释放均触发回收。观察 status 直到 RELEASED 或确认为未发送。主机睡眠、网络或账户故障可能延迟回收，恢复后重查状态并运行 release，待确认期间继续计入预留。正常关闭检查对应任务的实际回收状态。

--region 取实际区域 ID。按下限自动选当前有报价且有库存的最低小时价机型，或用 --plan 指定型号。CPU 默认不含 GPU，内存为 MiB，--vram 使用供应商列出的 GB。GPU 型号、分卡显存、镜像和驱动由 Main 按作业核对。可用 --image 选 Linux 镜像 ID，默认 Ubuntu 24.04 x64。已列库存且没有匹配报价的机型单列，改查其他区域和机型。

--minutes 为整机存续分钟，含开机和传输。--max-usd 为 Main 在真实授权范围内传入的该任务累计计算预算。guard 由本机分离进程承担，按地域小时价和向上取整的小时数预留，复核账户预付余额、在途费用与其他活动租用。停机仍计费，销毁后回查。估计不涵盖网络超额、第三方许可、税费和异常滞留，最终按供应商账目。创建回包不明时沿唯一标签核对，保留责任，禁止盲目重发。SSH 首次连接只接受当前自建实例接口返回的公网地址，后续锁定该租用的主机密钥。

[项目与本机绑定](../addons/vultr/README.md) · [Vultr 计费说明](https://docs.vultr.com/support/platform/billing/how-am-i-billed-for-my-servers)
