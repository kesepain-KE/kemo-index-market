<div align="center">

<img src="assets/kemo-index-market.jpg" alt="Kemo Index Market" width="120">

# Kemo Index Market

**Kemo Agent 社区能力索引 · Community capability index**

让社区能力更容易被发现、校验和收录，而不是再建一个需要常驻服务的插件平台。

[![License: MIT](https://img.shields.io/badge/License-MIT-2563eb.svg)](LICENSE)
[![Stars](https://img.shields.io/github/stars/kesepain-KE/kemo-index-market?style=flat)](https://github.com/kesepain-KE/kemo-index-market/stargazers)
[![Index](https://img.shields.io/badge/index-schema%201-16a34a)](kemo-index.json)
[![CI](https://github.com/kesepain-KE/kemo-index-market/actions/workflows/ci.yml/badge.svg)](https://github.com/kesepain-KE/kemo-index-market/actions/workflows/ci.yml)

[English](README_EN.md) · [快速使用](#快速使用) · [提交能力](#提交能力) · [作者指南](docs/author-guide.md) · [维护者清单](docs/maintainer-checklist.md)

<link rel="icon" href="assets/kemo-index-market.ico">

</div>

---

## 这是什么？

`kemo-index-market` 是一个公开、可审计的**社区索引仓库**。它汇总独立作者发布的 Kemo 能力包，让用户通过一份索引发现技能、工具、知识库、子智能体、感知、拓展、消息路由和超级工作流。

```text
作者的能力仓库                    社区索引仓库                    用户的 Kemo
kemo-index.json + ZIP     →     校验、审核、汇总      →     添加一个索引源
能力包仍由作者托管                 kemo-index.json                 浏览与安装
```

我们只保存来源登记、校验报告和索引快照，**不托管能力包，也不代理安装流量**。

> 这是一个独立社区项目，不是 Kemo Agent 官方安全认证。自动校验通过不等于代码安全。

## 快速使用

### 1. 添加索引源

打开 Kemo 的 **能力市场 → 高级 → 索引源**，添加：

```text
https://raw.githubusercontent.com/kesepain-KE/kemo-index-market/HEAD/kemo-index.json
```

也可以直接使用[汇总索引](kemo-index.json)。当前索引为空，等待第一批能力正式收录。

### 2. 浏览和安装

添加后进入「发现」搜索能力。安装前请核对：

- 能力来源和作者；
- 权限声明与兼容范围；
- 安装确认中的包地址和版本；
- 是否信任该来源的代码。

索引只负责让人发现能力；Kemo 原有的问卷、权限确认、安装队列和回滚机制仍然适用。

## 为什么需要社区索引？

GitHub 上已经有能力仓库，但“找到仓库”和“放心收录”是两回事。

| 现状 | 社区索引的做法 |
|---|---|
| 仓库分散，缺少统一入口 | 一份汇总索引，用户只订阅一次 |
| 作者重复维护目录信息 | 作者维护自己的索引，社区定期汇总 |
| 自动搜索容易混入低质量仓库 | 搜索只产生候选，正式收录需人工审核 |
| CI 通过容易被误解为安全 | 明确区分自动校验、人工收录和安全责任 |
| 改名和版本冲突难以追踪 | 固定来源提交，拒绝重复 `id + version` |

## 工作方式

```text
作者提交 Issue / 自动搜索发现
          ↓
Action 校验索引、ZIP 哈希与包内清单
          ↓
候选池 + 候选 PR（不会自动公开推荐）
          ↓
维护者审查许可证、权限、来源和可安装性
          ↓
合并 registry.json
          ↓
每 6 小时重新校验正式来源并生成 kemo-index.json
```

- **自动校验**：证明格式正确、哈希一致、清单匹配。
- **人工收录**：维护者愿意将该来源纳入社区目录。
- **安全审查**：更深入的人工判断，不能由一次 CI 通过替代。

正式来源和待审候选分开保存。单个来源失效时，最近一次有效快照仅用于展示：版本移入 `unavailable_packages`，不再出现在可安装的 `packages`；公开索引以 `incomplete: true` 提示本次不能确认所有缺项。单个包校验失败只影响该版本；作者索引已成功删除的版本不会被恢复。社区不缓存或分发 ZIP。

## 提交能力

1. 在能力仓库默认分支根目录放好 `kemo-index.json` 和对应的 ZIP。
2. 阅读[作者指南](docs/author-guide.md)，参考[最小示例](examples/)。
3. 提交[能力收录申请](https://github.com/kesepain-KE/kemo-index-market/issues/new?template=plugin-add.yml)。
4. Action 回帖校验结果，并自动创建候选 PR。
5. 维护者审核通过后纳入正式索引。

如果只是提交本仓库的脚本、文档或修复，请参阅[贡献指南](CONTRIBUTING.md)。

### 收录的基本要求

- 公开、可追溯的 GitHub 仓库；
- 明确的许可证；
- 索引与包内清单一致；
- 能力包使用稳定 HTTPS 地址；
- 不包含凭据或恶意安装逻辑；
- 在目标 Kemo 版本上能够正常安装。

## 支持的能力类型

```text
knowledge · agent · tool · skill · sense · expand · message_route · super_workflow
```

类型名称与 Kemo 能力市场合同保持一致。具体作用域、包格式和问卷规则以 [Kemo 能力市场文档](https://github.com/kesepain-KE/kemo-agent/blob/main/knowledge/global/web/capability-market.md)为准。

## 项目结构

```text
kemo-index-market/
├── assets/
│   ├── kemo-index-market.jpg  # README 顶部展示图（白底）
│   └── kemo-index-market.ico  # 网站图标（16～256 多尺寸）
├── docs/                    # 作者与维护者文档
├── examples/                # 最小索引与包清单示例
├── scripts/
│   └── kemo_index.py        # 校验、发现、候选登记、汇总生成
├── tests/                   # Python 标准库测试
├── .github/                 # Issue、PR 与 GitHub Actions
├── registry.json            # 正式来源登记表
├── candidates.json          # 候选池
└── kemo-index.json          # 用户订阅的汇总索引
```

| 文件 | 作用 | 谁修改 |
|---|---|---|
| `registry.json` | 决定哪些来源进入正式索引 | 维护者 |
| `candidates.json` | 待审核或待校验的候选 | Action / 维护者 |
| `kemo-index.json` | 最终汇总结果 | 构建脚本 |
| `sources/approved/`、`sources/candidate/` | 正式快照与待审快照，互不复用 | 构建脚本 |
| `reports/` | 各来源最近一次校验报告 | 构建脚本 |

## 本地开发

只需要 Python 3.10+，无需第三方依赖：

```bash
# 运行测试
python -m unittest discover -s tests -v

# 使用已保存快照生成索引
python scripts/kemo_index.py build

# 重新请求并校验所有正式来源
python scripts/kemo_index.py build --refresh

# 校验一个仓库并写入候选池
python scripts/kemo_index.py validate --repository OWNER/REPO
```

自动发现额外需要已登录的 `gh` CLI，以及具备代码搜索权限的令牌：

```bash
python scripts/kemo_index.py discover --validate --limit 25
```

详见[贡献指南](CONTRIBUTING.md)。

## 信任与安全

- 校验脚本只下载和读取数据，不导入或执行作者代码。
- 不执行能力包中的安装脚本，也不运行作者仓库提供的 Action。
- 不收录内网地址、URL 内嵌凭据或非默认 HTTPS 端口的来源。
- 收录 Action 的令牌不会写入能力包，也不会交给作者仓库。
- “已收录”是社区维护决定，不是官方背书或安全保证。

发现安全问题请阅读[安全政策](SECURITY.md)，通过私密渠道报告，不要先公开包含攻击细节的 Issue。

## 路线图

- [x] 公开汇总索引与候选收录流程
- [x] 哈希、清单、重复版本和路径校验
- [x] 每 6 小时刷新与失效快照保留
- [x] 作者、维护者与安全文档
- [ ] 第一批真实社区能力入库
- [ ] 来源下架与来源状态的自动同步
- [ ] 根据实际规模评估索引分片，不提前增加复杂度

## 相关项目

- [Kemo Agent](https://github.com/kesepain-KE/kemo-agent) — 个人智能框架
- [Kemo 能力市场文档](https://github.com/kesepain-KE/kemo-agent/blob/main/knowledge/global/web/capability-market.md) — 索引、包格式与安装合同
- [Kemo Plugin Market](https://github.com/kesepain-KE/kemo-plugin-market) — 现有市场服务

## 许可证

仓库代码采用 [MIT License](LICENSE)。收录能力的许可证和版权归各自作者所有，本仓库不会重新许可第三方内容。

[增强部署包与外部依赖审核合同](docs/external-setup.md)
