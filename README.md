# QuicProxy-fpk

QuicProxy fnOS FPK，使用 QuicProxy 官方 Release 的最新 Web 控制中心和管理模式核心。

```bash
QUICPROXY_VERSION=0.1.74 VERSION=0.1.74 QUICPROXY_WEB_DIR=/opt/quicproxy/web FNPACK=/path/to/fnpack make build
```

构建只生成 `.fpk` 安装包，不生成 hash 文件。运行时管理服务默认监听 `0.0.0.0:8080`，由 fnOS CGI 页面代理访问。

安装时自动生成并保存管理 API 密钥。打开 fnOS 桌面图标后，CGI 会把当前页面地址和密钥注入最新 Web 控制中心，页面无需再次填写连接信息。核心配置、节点和订阅操作使用官方 Web UI 完成。

密钥保存在套件数据目录的 `manage-password`，管理服务配置和持久化状态也位于同一数据目录。
