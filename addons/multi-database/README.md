# 多联数据库

多联数据库是 DIGR 管理的用户工作共享数据基础设施，承接 2026 年 10 月 31 日建立的第二系列多联存储。DIGR 持有共享策略、管理库、文件网关及供应商连接。第二语言、第二算法、课表和账单是首批接入的工作。各项目原有的业务数据库、文件定位、读写能力和恢复约定继续适用。[原协议及首期发布历史](https://github.com/Gual-Wells/The-Second-Language/blob/b555b029142c4aaab34d478f352ddbe4da8be3f5/protocol/SERIES_STORAGE.md)

## 外部只读访问

DIGR 及所有属项目仅通过[统一读取服务](chat-reader/README.md)向外部读者提供登记资料。三份当周凭据必须同时有效。新增项目沿用此入口，禁止另开单密钥、公开链接或免验证的数据导出通道。下列私有接口仅供应用与授权宿主内部使用。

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

## 用户登记与资源归属

DIGR 以工作、项目或服务的稳定编号登记用户。登记面向后续各项工作，用户可以先登记，再挂接其数据库、文件桶或归档资源。

| 管理表 | 记录内容 |
| --- | --- |
| `storage_users` | 用户编号、名称与登记时间 |
| `storage_resources` | 资源编号、类别、供应商定位和归属依据。待绑定资源先保留登记编号 |
| `storage_user_resource_index` | 用户与资源的所属及共用关系，可按用户或资源查询 |

每项资源登记一位属主，并可登记共用用户及其现有使用方式。归属核对使用供应商的实际定位。容量快照沿供应商口径统计，某个桶临时承放的文件可以登记独立所属，待目标定位确定后绑定。旧项目的生产读写、分配和容量上报继续使用各自入口。

在项目目录用现有的 DIGR 管理凭据运行以下命令。

```text
node ops/ownership-registry.mjs init
node ops/ownership-registry.mjs register-user research-work "研究工作"
node ops/ownership-registry.mjs register ownership.json
node ops/ownership-registry.mjs show research-work
node ops/ownership-registry.mjs transfer resource-id old-user new-user
```

`register` 的 JSON 使用 `users: [{id,name}]` 和 `resources: [{id,name,kind,owner,source,provider?,locator?,sharedWith?}]`。共用条目用 `{user,mode}`，`mode` 沿用 `current`、`legacy-read` 或 `planned`。资源尚待绑定时省略 `provider` 与 `locator`。对已登记的资源编号提供确认后的供应商定位即可完成绑定。已绑定资源的物理身份随供应商定位保留，归属变化由 `transfer` 以当前属主为凭据更新索引。

DIGR 宿主可以用 `ops/registered-files.mjs` 的 `registeredFiles(userId, {resourceId, forWrite})` 使用归属索引中的 Hugging Face 桶。用户有多个桶时传入本次资源编号。

## 管理操作

- 在有 Cloudflare 授权的 DIGR 工作区运行 `node ops/collect-series-storage.mjs --status` 查询独立 D1。运行 `node ops/collect-series-storage.mjs --no-publish` 盘点容量并保留本地结果，去掉该选项可更新独立 D1。工具以当前测量及时间为准，保留此前成功的记录。
- 本机凭据绑定使用 `DIGR_STORAGE_LOCAL_CONFIG` 或项目下忽略的 `.cache/series-storage-local.json`。已有应用通过 `CODEX_HOME/digr-codex/multi-database.json` 的模块地址接入。凭据保存在授权宿主的保护存储中。
- 生产网关配置位于 `worker/wrangler.jsonc`。仓库中的 D1 迁移分别定义经回读的容量记录和加密 OneDrive 连接。需要重新授权 OneDrive 时，使用 `ops/onedrive-connect.mjs` 生成保护凭据，由 `ops/onedrive-connection.mjs install KEYFILE CREDENTIALS` 登记到 DIGR。
- 恢复沿用 [既有回执](https://github.com/Gual-Wells/The-Second-Language/blob/b555b029142c4aaab34d478f352ddbe4da8be3f5/research/series-storage-release-2026-10-31.json)中的 HF 摘要、Kaggle 固定版本和 OneDrive 历史索引。恢复写入独立目录，回读字节并核对数据库完整性与外键。
