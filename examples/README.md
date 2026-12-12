# 最小示例

这里的文件用于说明索引和能力包清单的对应关系，**不是可以直接安装的完整能力包**。

- [`kemo-index.json`](kemo-index.json)：作者仓库根目录中的索引示例。
- [`kemo-package.json`](kemo-package.json)：ZIP 内清单的例子。
- 示例中的 `alice`、仓库地址、能力内容和 SHA-256 都是占位符。

## 对应关系

| 索引字段 | 包内清单字段 | 要求 |
|---|---|---|
| `id` | `id` | 完全一致 |
| `name` | `name` | 完全一致 |
| `version` | `version` | 完全一致 |
| `primary_kind` | `primary_kind` | 完全一致 |
| `compatibility` | `compatibility` | 完全一致 |
| `kinds` | `kinds` | 集合一致 |
| `supported_scopes` | `supported_scopes` | 集合一致 |
| `permissions` | `permissions` | 集合一致 |
| `sha256` | 无 | 对最终 ZIP 字节计算 SHA-256 |

## 最小打包布局

```text
field-notes-1.0.0.zip
├── kemo-package.json
└── components/
    └── field-notes.zip
```

组件 ZIP 内部再按 Kemo 对应能力的格式组织，例如技能通常包含 `SKILL.md`。完整组件合同以 [Kemo 能力市场文档](https://github.com/kesepain-KE/kemo-agent/blob/main/knowledge/global/web/capability-market.md)为准。

## 计算摘要

```powershell
Get-FileHash .\field-notes-1.0.0.zip -Algorithm SHA256
```

```bash
sha256sum field-notes-1.0.0.zip
```

把得到的 64 位小写十六进制字符串填入索引的 `sha256`。修改 ZIP 中任意字节后，都必须重新计算。
