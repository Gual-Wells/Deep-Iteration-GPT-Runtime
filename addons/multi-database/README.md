# 多联数据库

多联数据库是 DIGR 的下属项目，前身为第二语言在 2026 年 10 月 31 日建立的第二系列多联存储。DIGR 持有共享策略、管理库、文件网关及供应商连接。第二语言、第二算法、课表和账单通过 DIGR 接口使用资源。各项目原有的业务数据库、文件定位、读写能力和恢复约定继续适用。[原协议及首期发布历史](https://github.com/Gual-Wells/The-Second-Language/blob/b555b029142c4aaab34d478f352ddbe4da8be3f5/protocol/SERIES_STORAGE.md)

## 服务入口

[项目绑定](project.json)记录生产 Worker 和独立 D1 的身份。[分配策略](series-storage.json)修订 5 将管理员改为 DIGR，原有资源与分配按修订 4 继续执行。已有调用通过 DIGR 转发至相应存储，沿用原有身份、权限和供应商行为。

| 调用方 | 私有入口 |
| --- | --- |
| 第二语言 | `second-series-files#LanguageFiles`，提供文件、历史 OneDrive、分配、容量读取及本项目上报 |
| 第二算法 | 同一 Worker 的 `AlgorithmFiles` 和 `AlgorithmStorage` |
| 课表 | 同一 Worker 的 `ScheduleFiles` 和 `ScheduleStorage` |
| 账单 | 同一 Worker 的 `LedgerFiles` 和 `LedgerStorage` |
| 本机归档和灾备 | `ops/local-files.mjs`，使用 DIGR 的本机凭据配置 |

第二语言「设置 → 存储空间 → 第二系列」仍可查看共享容量。正式文件使用原 HF 摘要地址，历史 OneDrive 使用原句柄，Kaggle 归档使用原项目、数据集、版本和摘要。第二语言原有的历史恢复索引继续通过相同的读写方式工作。

## 管理操作

- 在有 Cloudflare 授权的 DIGR 工作区运行 `node ops/collect-series-storage.mjs --status` 查询独立 D1。运行 `node ops/collect-series-storage.mjs --no-publish` 盘点容量并保留本地结果，去掉该选项可更新独立 D1。工具以当前测量及时间为准，保留此前成功的记录。
- 本机凭据绑定使用 `DIGR_STORAGE_LOCAL_CONFIG` 或项目下忽略的 `.cache/series-storage-local.json`。已有应用通过 `CODEX_HOME/digr-codex/multi-database.json` 的模块地址接入。凭据保存在授权宿主的保护存储中。
- 生产网关配置位于 `worker/wrangler.jsonc`。仓库中的 D1 迁移分别定义经回读的容量记录和加密 OneDrive 连接。需要重新授权 OneDrive 时，使用 `ops/onedrive-connect.mjs` 生成保护凭据，由 `ops/onedrive-connection.mjs install KEYFILE CREDENTIALS` 登记到 DIGR。
- 恢复沿用 [既有回执](https://github.com/Gual-Wells/The-Second-Language/blob/b555b029142c4aaab34d478f352ddbe4da8be3f5/research/series-storage-release-2026-10-31.json)中的 HF 摘要、Kaggle 固定版本和 OneDrive 历史索引。恢复写入独立目录，回读字节并核对数据库完整性与外键。
