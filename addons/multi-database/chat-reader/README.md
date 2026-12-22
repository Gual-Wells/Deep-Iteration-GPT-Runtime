# DIGR 统一外部只读入口

DIGR 与全部属项目通过同一服务向外部读者开放多联数据库中登记的业务资料。新项目沿用归属登记和同一验证逻辑。新增存储类型需要先接入对应的只读适配器，再检查真实资源的读取结果。不得单独签发外访链接、项目只读令牌或永久访问地址。宿主内部管理、应用自身的登录和服务间调用继续使用原授权。

## 使用方式

三份凭据按北京时间每周三零点共同切换，不接受上一周期或混用不同周期的凭据。A 和 B 分别通过两个邮箱送达，C 由本机 Codex 的定时回复给出。保留各自的字母前缀和连字符。凭据按持有者授权，集齐即可读取各项目资料。请勿把它们放在网址、命令行历史或共享日志中。

- 浏览器在服务根路径输入三份凭据。验证成功后使用仅限本站的 HttpOnly 会话，最长 30 分钟，跨周失效，退出时清除浏览器 Cookie。
- HTTP 读取使用 GET /read，可用 project、resource、kind、q、offset 定位目录。响应的 url 和 next 均为相对路径。原始文件直接返回内容。
- MCP 客户端使用 POST /mcp，仅提供 search 和 fetch。HTTP 和 MCP 均在 Authorization 请求头使用 Bearer，值为三串完整凭据按 A、B、C 顺序以英文句点连接。只支持 URL 鉴权的客户端无法使用。旧 /r/ 和 /mcp/ 后缀地址已停用。

D1 可按表、列和行偏移读取。长字段按 column、offset、start 续读，start 从 1 开始，每段最多 8192 字符或字节。KV、OneDrive 应用目录、Hugging Face 桶、文件清单和 Kaggle 归档沿用登记定位。大文件按块提供。公开版本记录返回固定版本定位，实验原始索引提供已登记的来源和摘要。外部读者不能修改数据或管理连接。不得把密钥、密码、会话或供应商凭据混入业务文件和共享归档。

## 维护

1. 将 wrangler.example.jsonc 复制到本目录的 .cache/wrangler.jsonc，按生产登记填写绑定。使用 Cloudflare Worker Secrets 保管 CHAT_KEY_SECRET（32 个随机字节的十六进制表示）和访问供应商所需的独立凭据。运行 Worker 迁移 0004 后，已审核的本机原始文件索引可使用 node sync-index.mjs RESOURCE_ID 逐个校验并登记。它只复制清单。
2. 本机将同一签发根材料保存在当前 Windows 用户的 DPAPI 保护文件中。node issue-link.mjs 后只允许指定 A、B、C 中的一项，标准输出交给对应投递通道。三份都是按周期和用途分开签发的持有式凭据。根材料由可信签发主机与 Worker 共同保管。紧急撤回时同时更换两端根材料，重新投递三份。
3. 运行 node check.mjs 和 node check-mcp.mjs，部署使用 wrangler deploy --config .cache/wrangler.jsonc --keep-vars。核验网页、API、MCP、跨周拒绝和旧地址停用。回退必须保留三份验证，禁止恢复旧版单密钥服务。服务端轮换与投递独立，本机离线不会延长旧凭据有效期。
