# 能力作者指南

## 1. 在仓库根目录提供索引

能力仓库默认分支根目录必须有 `kemo-index.json`：

```json
{
  "schema_version": 1,
  "packages": [
    {
      "id": "alice-field-notes",
      "name": "田野笔记",
      "summary": "记录观察和复核清单。",
      "primary_kind": "skill",
      "version": "1.0.0",
      "compatibility": ">=2.2.0,<3.0.0",
      "supported_scopes": ["user"],
      "package_url": "https://github.com/alice/kemo-skills/releases/download/v1.0.0/field-notes-1.0.0.zip",
      "sha256": "<ZIP 字节的 64 位小写 SHA-256>",
      "license": "MIT",
      "source_url": "https://github.com/alice/kemo-skills"
    }
  ]
}
```

`primary_kind` 当前支持：

```text
knowledge / agent / tool / skill / sense / expand / message_route / super_workflow
```

建议能力 ID 使用 `<作者或组织>-<能力名>`，降低不同作者之间的命名冲突。

### 包地址

- 推荐使用 GitHub Release 附件。
- 也可以使用固定 commit 的 `raw.githubusercontent.com` 地址。
- 尽量不要在正式版本中使用浮动默认分支地址。
- 本仓库只收录公网 HTTPS、默认 443 端口的来源。
- 不支持内网地址、URL 内嵌凭据或下载时执行脚本。

### ZIP 与清单

ZIP 根目录（或唯一外层目录）放 `kemo-package.json`。包内清单至少需要：

```json
{
  "schema_version": 1,
  "id": "alice-field-notes",
  "name": "田野笔记",
  "primary_kind": "skill",
  "version": "1.0.0",
  "compatibility": ">=2.2.0,<3.0.0",
  "supported_scopes": ["user"],
  "components": [
    {
      "kind": "skill",
      "name": "field-notes",
      "source": "components/field-notes.zip",
      "scope": "user",
      "target": "field-notes"
    }
  ]
}
```

索引与包内的 `id`、`name`、`version`、`primary_kind`、`compatibility` 必须一致；`kinds`、`supported_scopes`、`permissions` 按集合比较。

完整合同以 Kemo 的 `knowledge/global/web/capability-market.md` 为准。本仓库校验器实现的是收录所需的公共子集，不会替代 Kemo 安装时的完整合同校验。

## 2. 提交收录

向本仓库提交 Issue 表单「Capability submission」。Action 会：

1. 确认仓库公开、未归档；
2. 固定默认分支或指定分支的 commit；
3. 读取固定 commit 上的索引；
4. 校验索引格式与重复版本；
5. 下载 ZIP 并核对 SHA-256；
6. 只读检查包内清单，不执行代码；
7. 保存来源快照和校验报告；
8. 创建候选 PR，并在 Issue 回帖。

校验失败时不创建候选 PR，Issue 中会给出原因。

## 3. 人工审核

维护者审查以下内容后，把来源加入 `registry.json`：

```json
{
  "schema_version": 1,
  "repositories": [
    {
      "repository": "alice/kemo-skills",
      "branch": "main",
      "status": "approved",
      "reviewed_at": "2026-12-12T00:00:00Z"
    }
  ]
}
```

只有正式登记表里的来源进入 `kemo-index.json`。候选池和搜索发现都不会自动变成正式推荐。

审核至少应确认：

- 作者和来源可追溯；
- 许可证明确；
- 权限与功能描述相符；
- 没有明显凭据、恶意安装钩子或异常网络行为；
- 能力包能在目标 Kemo 版本安装。

自动校验通过不等于安全审核。

## 4. 更新能力

作者发布新版本并更新自己的 `kemo-index.json` 即可。社区任务每 6 小时检查正式来源。发现页的刷新读取已经发布的社区索引，不会推动社区任务或立刻读取作者仓库。作者索引不可用时，只保留不可安装的展示快照；成功读取合法空索引则表示该来源已不再列出任何版本。

如果能力 ID 或版本与其他来源冲突，汇总构建会失败，不会静默覆盖。

## 5. 下架

作者或维护者提交「Capability removal」Issue。确认后从 `registry.json` 移除来源，保留对应快照用于追溯，再重新生成并提交索引。下架只影响社区索引，不会卸载用户已经安装的能力。

## 6. 校验限制

当前第一版：

- 只支持 GitHub 公开仓库；
- 只支持 HTTPS 公网来源；
- 每份索引最多 500 个版本条目、2 MiB；
- ZIP 最多 16 MiB，解压后最多 64 MiB、4096 个文件；
- 不运行安装脚本、第三方 Action、包内 Python/Node 代码；
- 不判断代码是否恶意；
- 不把下载次数或校验通过包装成安全评分。
