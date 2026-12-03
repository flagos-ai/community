# FlagOS 2.3 发布时间表

[English](schedule.md) | [中文](schedule_CN.md)

> FlagOS 2.3 发布周期的权威时间表。日期变更须通过 PR 修改本文件。
> Milestone:[FlagOS 2.3](https://github.com/flagos-ai/community/milestone/3) · FEP 实时进度:[🚩 版本追踪](../../fep/README_CN.md#-版本追踪-release-tracker)

## 时间线

以下日期均为 **2026 年，北京时间（UTC+8）**。12 月 7 日起，在同一 RC 分支持续三周验证。

| 日期 | 节点 | 含义 |
|------|------|------|
| **2026-10-30** | **FEP 征集截止** | 提交可评审的提案，明确 Owner、范围、依赖、实现与验收方案，进入两周评审期。 |
| **2026-11-13** | **评审确认 — 确定本期清单** | 完成 FEP 评审并合入，确认交付边界与责任，形成 2.3 交付计划。目标 2.3 的 FEP 须在此日期前完成合入。 |
| **2026-12-07** | **特性冻结 — RC 测试启动** | 本期实现代码已合入，制品与测试方案可用；每个参与模块从主干切出一次 RC 分支并创建对应 tag，tag、manifest、包元数据版本一致。每个 FEP 的 tracking issue 须挂上可执行 Test Plan（命令、环境、期望结果）。RM 用 RC manifest 执行 `vcs import` 和全模块构建，启动集成验证。 |
| **2026-12-25** | **测试结束 — 封板** | 完成多芯片集成、性能验证与问题收敛，锁定版本和 manifest，验收证据对应锁定版本。此后仅接受 RM 批准并完成复验的 hotfix。 |
| **2026-12-28** | **Go / No-Go — 发布决策** | GA 前 48 小时，RM 基于封板版本与验收证据提交书面报告（issue 形式，挂 milestone），TSC 决定是否发布。发布范围变更在此确认。 |
| **2026-12-30** | **GA — 正式发布** | 发布已验证制品，文档与已知问题齐备，完成 2.3 交付。GA manifest 只接受 `existing-tag` 发布源；按验收结果更新 FEP 状态。 |

## RC 分支的测试与修复

| 时段 | 工作 |
|------|------|
| **10 月 30 日至 11 月 13 日** | 两周评审，确认交付清单与责任。 |
| **11 月 13 日至 12 月 7 日** | 实现与测试准备，开发期间持续自测与 CI。 |
| **12 月 7 日至 12 月 25 日** | 在同一 RC 分支完成多芯片集成、性能验证和问题收敛，持续执行“测试 → 修复 → 复验”。 |

- **12 月 7 日（周一）只切一次 RC 分支**。后续修订在该分支发布 `.post1`、`.post2` 等版本，不再按周重新切 RC 分支。
- 修复进入 RC 分支并合回主干（`main` / `master`）；主干继续开发下一版本。
- 每次修订同步 tag、manifest 和包元数据，复验记录关联实际测试版本。
- 12 月 25 日封板后，hotfix 须经 RM 批准并复验；更新锁定版本、manifest 和对应验收证据。

## 冻结规则

- **版本准入**：FEP 于 10 月 30 日前提交可评审提案，并于 11 月 13 日前带 `target/2.3` 标签完成合入，进入 2.3 交付清单（[FEP 生命周期](../../fep/README_CN.md#fep-生命周期)）。
- **特性冻结**：12 月 7 日前完成本期实现代码合入、制品和测试准备。冻结后只做验收测试、bug 修复、调优和 FEP 文档更新，不再加入 2.3 新特性代码。
- **未按节点就绪**：FEP 标为 `Deferred`，tracking issue 移至下一 milestone，`target/2.3` 标签由 Release Manager 更换。
- **Tag 门禁**：RC 测试启动时及后续修订中，tag、manifest、包元数据版本一致。GA manifest 只允许 `existing-tag` 发布源。
- **例外通道**：安全补丁、严重 bug 修复、CI 阻塞可走 [FEP 评审指南](../../fep/REVIEW_GUIDE.md#7-urgent-fep-channel) 定义的 `[URGENT]` 快速通道，需 TSC 批准。
- **验收标准**：`Implemented` 要求可执行 Test Plan 覆盖多芯片场景，在测试期内验收通过，并在 tracking issue 上逐项记录证据。验收部分未过的 FEP 保持 `Implementable`，未过部分单独开验收 issue 挂在 milestone 上。GA 日 RM 在每个 tracking issue 上记录验收结论并关闭 milestone。

## 角色分工

- **FEP Owner**：10 月 30 日前提交可评审提案，11 月 13 日前完成评审合入；12 月 7 日前完成实现合入、制品和 Test Plan 准备；测试期内推动修复、复验与证据归档。
- **Release Manager**：在发布追踪 issue 中维护 2.3 测试矩阵，12 月 7 日定稿并启动 RC 验证；执行 tag 门禁，12 月 25 日锁定版本和 manifest；审批 hotfix 并确认复验，12 月 28 日提交 Go / No-Go 报告；GA 日记录验收结论并关闭 milestone。
- **SIG Approver / TSC**：在评审期内完成 FEP 评审与本期清单确认；TSC 在 Go / No-Go 报告 issue 中作出发布决策。
