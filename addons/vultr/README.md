# Vultr

为 DIGR 提供按任务选择、使用和回收的临时算力。详细命令与成本说明见 [执行手册](../../codex/VULTR.md)。在已选分发目录运行 `python -B tools/codex.py addons vultr status`。仅查公开价格可直接使用 `python -B tools/codex.py vultr quote --region sea --cpu 8 --minutes 50`。

使用 Python 标准库和本机 OpenSSH。账户绑定放在仓库之外的 `$CODEX_HOME/digr-codex/vultr.json`，`api_key_file` 指向现有 API 密钥文件，`ssh_identity` 指向已登记的本机 SSH 身份，公钥为同路径追加 .pub。使用可信宿主路径。Windows 上按本机约定使用 D 盘实体文件。凭据只在本机读取。状态不打印 API 密钥、私钥、实例地址或账户身份。原始 API 响应不写入仓库。

每次申请独立登记在同一宿主的 vultr-leases.sqlite3，先预留再创建。状态与释放根据任务、固定版本和槽位查找，删除前核对云端标识、随机标签、区域与方案。仅用于可销毁的临时主机，准备好本地输入并及时取回结果。主机离线期间不会由供应商代管本机看守进程。停止用户任务后仍可用原固定版本核对和回收。
