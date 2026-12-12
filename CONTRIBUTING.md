# 贡献指南

欢迎改进社区索引、提交能力和修复问题。本仓库只使用 Python 标准库，不引入常驻服务或大型前端依赖。

## 我需要提交什么？

| 场景 | 入口 |
|---|---|
| 发布自己的 Kemo 能力 | [能力收录 Issue](https://github.com/kesepain-KE/kemo-index-market/issues/new?template=plugin-add.yml) |
| 申请下架能力来源 | [能力下架 Issue](https://github.com/kesepain-KE/kemo-index-market/issues/new?template=plugin-remove.yml) |
| 修改校验脚本、测试或文档 | 直接提交 PR |
| 发现安全漏洞 | 按[安全政策](SECURITY.md) 私密报告 |

## 开发环境

- Python 3.10 或更高版本；
- Git；
- 自动发现功能额外需要 `gh` CLI 和具备代码搜索权限的 GitHub 令牌。

```bash
git clone https://github.com/kesepain-KE/kemo-index-market.git
cd kemo-index-market
python -m unittest discover -s tests -v
```

仓库没有第三方 Python 依赖，不需要创建虚拟环境或安装 npm 包。

## 修改脚本或文档

1. 先建分支，例如 `docs/improve-author-guide`。
2. 做最小必要修改，不扩大任务范围。
3. 添加或更新测试，覆盖已复现的行为。
4. 运行：

```bash
python -m unittest discover -s tests -v
python scripts/kemo_index.py build
python -m py_compile scripts/kemo_index.py
```

5. 确认 `kemo-index.json` 没有意外变化。
6. 提交 PR，说明问题、修改和验证结果。

## 修改正式来源

`registry.json` 只由维护者在审核后修改。不要为了让自己发布的能力出现而直接修改 `kemo-index.json`，它是生成产物。

新增来源前至少确认：

- [ ] 仓库公开、未归档，作者可追溯；
- [ ] 许可证明确；
- [ ] 自动校验通过且报告时间有效；
- [ ] 能力 ID 没有冒用或冲突；
- [ ] 权限与功能描述一致；
- [ ] 已在匹配的 Kemo 版本试装；
- [ ] 审查过安装逻辑和网络行为。

候选 PR 合并后，运行：

```bash
python scripts/kemo_index.py build --refresh
```

## 提交规范

- 一个 PR 只处理一个清晰目标。
- 不提交凭据、令牌、Cookie、私有用户数据或能力包本体。
- 不执行第三方仓库提供的构建、安装或校验脚本。
- 不把“CI 通过”表述为“安全认证”。
- 不删除失败测试或放宽断言来制造通过。

## 行为准则

请遵守[行为准则](CODE_OF_CONDUCT.md)。维护者可以关闭重复、无关、恶意或违反信任边界的内容。
