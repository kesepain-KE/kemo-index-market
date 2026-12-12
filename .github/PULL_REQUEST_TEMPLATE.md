## 修改内容

<!-- 说明这个 PR 解决什么问题，以及为什么需要修改。 -->

## 修改类型

- [ ] 文档
- [ ] 校验脚本
- [ ] 测试
- [ ] GitHub Actions
- [ ] 候选来源或正式来源（需维护者审核）

## 验证

```text
python -m unittest discover -s tests -v
python scripts/kemo_index.py build
```

- [ ] 测试通过。
- [ ] `kemo-index.json` 没有意外变化，或变化已在说明中列出。
- [ ] 未提交凭据、令牌、Cookie 或能力包本体。
- [ ] 未把自动校验表述为安全认证。

## 关联 Issue（可选）

Closes #
