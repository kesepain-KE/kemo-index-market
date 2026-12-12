# 维护者审核清单

## 收到候选 PR

- [ ] 关联 Issue 的仓库地址与 PR 快照一致。
- [ ] 仓库公开、未归档，作者可追溯。
- [ ] 许可证明确，允许分发。
- [ ] 能力 ID 符合命名规则，不冒用他人项目。
- [ ] 权限声明与功能描述相符。
- [ ] 没有明显凭据、恶意安装钩子或异常网络请求。
- [ ] 能力包已在匹配的 Kemo 版本上试装。
- [ ] 确认自动校验报告没有错误，且报告时间有效。

## 纳入正式索引

将以下条目合并到 `registry.json`，不要只合并 `candidates.json`：

```json
{
  "repository": "alice/kemo-skills",
  "branch": "main",
  "status": "approved",
  "reviewed_at": "2026-12-12T00:00:00Z"
}
```

然后运行：

```powershell
python scripts/kemo_index.py build --refresh
```

确认 `kemo-index.json` 包含预期条目。

正式快照在 `sources/approved/<owner>/<repo>.json`；候选快照在 `sources/candidate/<owner>/<repo>.json`，不会被用于正式汇总。旧的扁平快照不参与回退，初次切换需重新刷新正式来源。

刷新先读取当前作者索引。只有同一正式来源、分支、条目和包摘要均相同，且 ZIP 在 24 小时内完成了校验，才复用校验结果。维护者可运行 `python scripts/kemo_index.py build --revalidate-all`，或启动 Refresh index 时选中全量复验，绕过缓存。未带刷新参数的构建只用于本地检查生成结果。

## 下架

1. 从 `registry.json` 移除来源。
2. 保留正式快照用于追溯；不在登记表里的来源不会再参与构建。
3. 保留或更新 `reports/approved/<owner>/<repo>.json`，记录下架原因。
4. 重新生成并提交索引。

下架不会卸载用户已安装的能力。

## 事故处理

如果某个来源被确认有安全问题：

1. 先合并下架 PR，停止继续推荐。
2. 在 Issue 中说明受影响版本和来源。
3. 不声称社区索引能远程卸载已安装能力。
4. 提醒用户核对安装记录并手动卸载。
