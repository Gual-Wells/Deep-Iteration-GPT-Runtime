# Paper Scout · 论文海选

Paper Scout 是 DIGR 的附属项目，供同一研究方向跨轮次保留已知条件、可复用做法和失败证据。研究数据放在项目私有工作区。公共仓库只分发工具与格式。它不改变 DIGR 任务路由、运行协议或论文池。

## 从旧工作开始一次研究

围绕新问题检索知识因库与知识果库。因库放论文、代码、工程约束、外部方法与待查问题。果库放团队得到的推导、实验、反例、决策和可复用工具。找出上次最好的简单对照、失败的具体条件和这次真正不同之处。新结论指向用过的输入以及可被修正的旧结论。查询会沿关系双向找回旧证据，关系本身不等于已证实的因果。过期观点留可核查的原始范围，不自动禁止重开。

Python 3.11 或更新版本。选一个可信的本机目录作为 DB，准备 UTF-8 的 cause.jsonl、fruit.jsonl（可为空）以及可选的 aliases.json（同义词数组的数组）。每行一个 JSON 对象。仅在 add 时追加 updates.jsonl。示例为虚构数据。

```json
{"id":"C-01","kind":"cause","title":"原有假设","source":"inputs.md §1","claim":"两种计费方式可能不同","status":"待查","tags":["计费"]}
{"id":"F-01","kind":"fruit","title":"成本对照","source":"bench.csv #4","claim":"需要分开计时","status":"试探","scope":"单一环境","reuse":"固定同一计费口径","links":["C-01"]}
```

```text
python scout.py --db DB check
python scout.py --db DB recall 计费 -n 3
python scout.py --db DB show F-01 --json
python scout.py --db DB add < one-record.json
```

ID 不得重复。引用已存在的 ID。果库必须注明适用范围。按库返回检索命中，排序仅辅助回查。可用 priority 布尔值标识人工复核。新增记录与批量派生表分开。单一写者操作，备份时暂停写入。意外中断保留 .pending 与 .write-lock，先对照原件再恢复。

## 利用多联数据库保存和恢复

先在[多联数据库](../multi-database/README.md)登记研究项目用户并绑定已授权的私有资源。独立实验按各自用户保存，项目通过共享关系引用，保留原属主。不要在公开仓库放实验、访问凭据或具体用户配置。

在受信任主机上使用 Node.js 与对应版本的多联数据库 ops。令 DIGR_OPS 指向已验证的 ops 目录，SCOUT_HOME 指向可信工作区根目录，通过原数据库的授权机制连接。工作区内的本地 CONFIG 是含 id（用户号）、rid（已绑定的存储资源号）的 JSON。工具接受工作区内的已知路径，备份取不重复的版本名。上传前检查文件内容与资源可见性。

```text
node store.mjs put CONFIG versioned-file.zip
node store.mjs list CONFIG
node store.mjs check CONFIG MANIFEST_ID
node store.mjs restore CONFIG MANIFEST_ID NEW_FILE
```

按内容分块回读、核对摘要，登记文件清单与所属用户。list 只列本项目拥有的文件。check 和 restore 也可读已明确共享的旧清单。恢复到新文件，完成校验再建立目标文件名。工作区应支持硬链接。在同一资源上读取分块，不自动复制、删除或公开旧项目数据。实际恢复一次再决定本机冷副本的保留方式。
