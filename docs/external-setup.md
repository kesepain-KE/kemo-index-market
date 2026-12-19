# 增强部署包 · 审核合同

安装包和索引条目使用同一份 setup；普通包省略。supported_scopes 仅 user，risk 为 high，不与 method 混合。声明使用的 network_domains。包、组件、指南、依赖和健康检查程序都要逐项审查。

```json
{
  "kind": "external_deployment",
  "component": "example",
  "guide": "docs/SETUP.md",
  "guide_sha256": "<替换为指南原始字节 SHA-256 的小写十六进制>",
  "summary": "下载固定依赖，构建并启动服务",
  "external_network": true,
  "executes_build": true,
  "starts_service": true,
  "runtime_data_policy": "preserve"
}
```

component 必须唯一匹配组件名，guide 相对该组件根目录，不超过 64 KiB，UTF-8。该组件另须提供 scripts/healthcheck.py，支持 Python 隔离模式，不依赖工作目录。该脚本由获授权的部署助手用 Shell 执行，不在安装事务中运行。成功时退出码 0，标准输出仅为 {"ok":true,"version":"包版本","runtime":"ready"} 或 runtime=waiting_login。禁止输出密钥、票据、登录内容和私有日志。脚本应验证服务身份和业务状态，不能只检查端口。健康脚本是由发布者提供的程序，真实执行回执不证明恶意包可信。

按顺序先升级消费者，再升级发布端和聚合索引，最后发布新包。旧客户端可能无法解析含 setup 的索引。不要修改已发布版本。不要添加安装钩子。外部程序须由本人确认来源、版本和摘要；不跟随 latest、不自动提权，更新和卸载保留数据。
