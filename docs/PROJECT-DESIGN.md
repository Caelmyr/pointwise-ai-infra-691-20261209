# StackIndent

AI Infra 与底层算法，统计不变量。

### 功能模块

| 模块 | 输入与输出 | 职责 | 代码 | 测试 |
|---|---|---|---|---|
| M1 载荷曲线 | 压入与回退曲线、深度和面积 | 原始读数和两方向证据，局部积分与支持 | `stack_indent/curves/trace.py` `stack_indent/curves/window.py` | `tests/test_curves.py` |
| M2 压程实领 | 当前砧座、工单、实际选择 | 工单验证、现场备选、实领、共同档位和发行 | `stack_indent/press/card.py` `stack_indent/press/balance.py` `stack_indent/press/planner.py` `stack_indent/press/terminal.py` | `tests/test_press.py` `tests/test_balance.py` `tests/test_wire.py` |
| M3 发行档案 | 确认试片、归档证据、冷查 | 实领事务、旧档查询、原件对照 | `stack_indent/ledger/database.py` `stack_indent/ledger/history.py` `stack_indent/ledger/reconcile.py` | `tests/test_archive.py` |

| ID | 输入 | 期望结果 | 处理位置 | 测试 |
|---|---|---|---|---|
| TRAP-60 | 相同载荷差的线性区间插入新样点 | 同窗口可见结果一致 | `stack_indent/curves/window.py` | `tests/test_curves.py::TestCurves::test_inserting_linear_steps_preserves_exact_window_values` |
| TRAP-31 | 近边界的分数窗口 | 归一化后边界保持精确 | `stack_indent/curves/trace.py` | `tests/test_curves.py::TestCurves::test_exact_depths_and_limits_round_trip` |
| TRAP-57 | 实领后重送出件 | 原刊回执和物理架均保持 | `stack_indent/press/terminal.py` | `tests/test_press.py::TestPress::test_retried_seal_returns_same_original_ticket` |
| TRAP-58 | 4 MiB 帧紧接超长和合法帧 | 拒绝超长并继续读拉伸记录 | `stack_indent/protocol.py` | `tests/test_wire.py::TestWire::test_full_frame_with_overlong_and_following_command` |
| TRAP-56 | 半个 UTF-8 字符后继续合法请求 | 原坏帧拒绝，后续应答正常 | `stack_indent/protocol.py` | `tests/test_wire.py::TestWire::test_bad_utf8_then_legal` |
