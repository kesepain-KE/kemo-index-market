# Kemo Index Market

Kemo Agent 社区能力索引。本仓库只保存来源登记、校验报告和索引快照，**不托管能力包**；安装仍从能力作者提供的地址下载。

当前为第一版骨架，正式索引为空。只有进入 `registry.json` 的仓库才会进入 `kemo-index.json`；GitHub 搜索或作者提交只进入候选池，不自动获得推荐。

## 使用索引

在 Kemo 能力市场的「高级 → 索引源」添加：

```text
https://raw.githubusercontent.com/<OWNER>/kemo-index-market/HEAD/kemo-index.json
```

把 `<OWNER>` 换成实际仓库拥有者。远程仓库尚未创建，因此本机路径 `E:\code\kemo-index-market` 中的地址现在还不能直接使用。

## 提交能力

1. 在能力仓库默认分支根目录放置 `kemo-index.json`，格式见[能力作者指南](docs/author-guide.md)。
2. 在本仓库[提交收录申请](https://github.com/<OWNER>/kemo-index-market/issues/new?template=plugin-add.yml)，填写公开仓库地址。
3. GitHub Action 校验索引、ZIP 哈希和包内清单，并回帖结果。
4. 校验通过的仓库进入 `candidates.json`，等待维护者审核。
5. 维护者将其加入 `registry.json` 后，下一次刷新会纳入正式索引。

也可以直接提交修改 `registry.json` 的 PR；提交前 Action 同样会重新校验。

## 收录与信任边界

- 自动校验证明格式、哈希和清单一致，**不证明代码安全**。
- 校验脚本不会执行作者代码、安装脚本或第三方 Action。
- 正式收录需要维护者确认；作者可申请下架。
- 能力包可能包含在 Kemo 运行时执行的代码，请只安装审查过且信任的来源。

## 本地开发

只使用 Python 标准库：

```powershell
python -m unittest discover -s tests -v
python scripts/kemo_index.py build --root .
python scripts/kemo_index.py discover --query 'filename:kemo-index.json kemo-agent' --root .
python scripts/kemo_index.py validate --repository OWNER/REPO --root .
```

发现命令需要可用的 `gh` CLI 和登录凭据；它只读取 GitHub Search API，不修改远程仓库。

## 目录

| 路径 | 用途 |
|---|---|
| `kemo-index.json` | 用户订阅的正式汇总索引 |
| `registry.json` | 维护者审核后的正式来源 |
| `candidates.json` | 自动发现或提交后待审核的候选 |
| `sources/` | 各来源最近一次有效索引快照 |
| `reports/` | 最近一次校验与下架报告 |
| `scripts/kemo_index.py` | 校验、发现、收录与生成入口 |
| `.github/workflows/` | 提交校验和每 6 小时刷新 |

## 许可证

仓库代码采用 MIT License；收录能力的许可证和版权归各自作者所有。
