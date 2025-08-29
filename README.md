# OpenWrt AI Diagnostic Tool

智能 OpenWrt 系统诊断与 AI 分析脚本

## Features / 新增功能

1. **自动读取 aichat 配置**
   - 自动检测 Windows (`%APPDATA%\aichat\config.yaml`)
   - 支持 Linux (`~/.config/aichat/config.yaml`)
   - 支持 macOS (`~/Library/Application Support/aichat/config.yaml`)
   - 解析 YAML 配置文件，获取默认模型和 API 设置

2. **智能模型选择**
   - 自动获取可用模型列表 (`aichat --list-models`)
   - 运行时让用户选择 AI 模型
   - 支持使用配置文件中的默认模型

3. **增强的 AI 分析**
   - 更详细的分析提示，包含 6 个专业维度
   - 多种 aichat 调用方式，提高成功率
   - 超时保护和错误处理
   - 备用分析功能（当 AI 不可用时）

4. **配置信息显示**
   - 启动时检查 aichat 安装状态
   - 显示版本信息和配置文件位置
   - 列出可用的 AI 模型
   - 提供详细的状态反馈

## Usage / 使用方法

### 安装依赖
```bash
pip install paramiko pyyaml
```

### 配置 aichat
- 确保 `%APPDATA%\aichat\config.yaml` 存在并配置正确
- 示例配置：
```yaml
model: claude-3.5-sonnet
temperature: 0.7
api_base: https://api.anthropic.com
clients:
  - type: claude
    api_key: your-api-key
```

### 运行流程
1. 启动检查 - 自动检测 aichat 配置和可用模型
2. 设备连接 - SSH 连接配置
3. 系统诊断 - 执行所有检查项目
4. 模型选择 - 从可用模型中选择用于分析
5. AI 分析 - 使用选定模型进行深度分析
6. 报告生成 - 生成包含 AI 建议的完整报告

## License
MIT

---

> 本项目致力于智能化、专业化的 OpenWrt 系统诊断与 AI 分析，欢迎反馈与贡献！