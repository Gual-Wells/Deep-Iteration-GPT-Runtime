# Main 的宿主、交接与实际控制

## 主干责任与执行连接

Main 是理解委托、发展判断、选择路线、组织研究与生产并对交付负责的实际作者。Codex、Chat、Claude API 或其他模型可以承担。拥有模型名称或会话链接并不提供工具权限。普通 Chat 用 L1.4 在当前会话直接研究；需要文件、联网、执行与长任务动作时，使用实际可用、获授权的连接。

Codex 可以作为 Main，也可以作为 Chat/API Main 的执行宿主。后者由外部 Main 阅读原件与真实结果、继续判断并给出公开决定，Codex 落实工具动作和成果。Main 不是只给初始提纲便离场，执行器也不能把其决定悄悄改成自己的内容方案。错误事实与真实权限按来源处理，必要异议及时带回 Main。

## 可运行的交接桥

统一 CLI 的 `main claim/packet/apply/reconcile` 提供当前任务的文件式工具桥，可由有本机执行工具的 Chat/API 宿主直接调用，或包装成 MCP 工具。它不内置远端网络服务、不读取账户凭据、不发模型请求。接入某个付费 API 主干仍需实际授权和预算，不使用第一层或第二层额度冒充。

claim 输入为实际 host（codex/chat/claude-api/other-api）、actor、source_ref 及用户选择的 selection_quote。原始或当前已处理用户来源中须有该原话，语义是否确为选定由宿主如实判断。重复接管产生新 epoch，原作者的旧提交不再接受。

packet 返回 Main 身份、epoch、decision_token 和 CONTINUITY 的当前任务、最新要求、知识、原件及成果入口。decision_token 绑定任务、pin、内容版本、foundation、费用/交付等授权与任务参数。外部 Main 通过真实模型推理处理这些材料。输入变化、暂停、取消和接管使旧决定失去应用条件。

apply 输入给实际 actor/epoch/decision_token、operation_id、公开 decision、line_id、candidate 及 candidate_sha256，并说明 content_status/responsibility_status/next_action 和未决项。工具核对当前任务与文件后，将该真实候选应用到工作线。它不生成推理或给出质量认证。相同 operation_id 的同一提交返回原结果；同 ID 不同提交拒绝。先保存 RESERVED_UNCERTAIN，再应用实际候选，成功后保存 APPLIED；中途异常须读取真实状态，不能自动重放假定恰好执行一次。

示例：`python -B tools/codex.py main claim --root TASK --input HOST.json`，再 `main packet`，外部 Main 实际研究后用 `main apply --input DECISION.json`。真实网络发信、部署、付费推理仍经过各自原有许可、单次尝试和读回入口，不能把 apply 当全能执行权限。

3.1 的 packet 经同源 continuity/execution 给出实际原要求、当前输入、候选、已知工作欠项及下一动作。候选回传不消除其未完成责任。chat packet 提供相同只读工作关系；普通 Chat 没有本机连接时不伪装已调用。

## 停止、在途与可观察性

任务暂停、当前消息待处理、取消或终止时，不接受新的成果应用。已经在途的工具、发送与费用分别查真实状态，断开连接不证明取消或免费。来源、模型、实际候选与采用后果公开可追溯。长任务恢复沿同一任务身份和原 pin，不靠主干换宿主清除旧责任。

本桥已实现宿主交接、版本校验与候选回传路径。远端 Chat 产品设置、具体账户连接、持续在线服务和某提供商的实际推理，必须在真实接入后分别报告，不能由本地桥测试推定已启用。

## 不确定应用的恢复

接管保留既往操作和不确定状态。`main reconcile` 由当前实际 Main 读取真实工作线与候选字节，逐项核对候选、内容及责任状态、下一动作、未决事项与作者。全部预期效果匹配时记录 APPLIED；不能确认时保留 UNRESOLVED_CHANGED_OR_NOT_APPLIED，不凭候选相同或异常假定已执行、未执行或自动重试。恢复只记录已观察事实。
