# LLM 应用工程：从模型调用到 Agent

这是一个通过独立 Python 课程逐步学习 LLM 应用工程的仓库。课程从最小模型调用开始，再按需求引入上下文、工具、Agent 循环、会话、记忆、RAG 和 Workflow。完整路线见 [LESSONS.md](LESSONS.md)，每课自己的 README 提供依赖、运行和测试说明。

## 配置模型服务

GitHub 仓库只提供不含密钥的 [`.env.example`](.env.example)。真实密钥不会也不应提交到仓库。首次运行前，在仓库根目录复制模板：

```bash
mkdir -p .local
cp -n .env.example .local/.env
```

编辑 `.local/.env`，将占位值替换成自己的模型服务配置：

```dotenv
LLM_API_KEY=replace-with-your-api-key
LLM_MODEL=replace-with-your-model-name
```

`LLM_BASE_URL` 和 `LLM_TIMEOUT_SECONDS` 是可选项；默认值及说明见 `.env.example`。`.local/` 已被 Git 忽略，因此本地配置不会作为正常 Git 提交的一部分。不要把真实密钥写入课程代码、测试、文档或提交记录。课程脚本加载该文件中的环境变量；也可以在运行前直接通过 shell 导出必需变量。

## 运行一课

以下示例运行不需要额外 Python 包的 Lesson 00：

```bash
cd lessons/lesson-00-minimal-call
python -m venv .venv
./run.sh
```

首次运行某一课前，先阅读该课 README。若课程有第三方依赖，按其说明在该课程自己的虚拟环境中安装 `requirements.txt`。启动脚本会检查 `LLM_API_KEY` 和 `LLM_MODEL`；未配置时会给出本地配置文件的创建提示。模型调用需要可访问的模型服务和有效凭据。

## 运行离线测试

测试默认不访问模型服务，也不需要 API Key。以 Lesson 00 为例：

```bash
cd lessons/lesson-00-minimal-call
python -m venv .venv
.venv/bin/python -m unittest discover -s tests -v
```

每课的测试命令及依赖要求可能不同，请以对应课程 README 为准。

## 课程路线与开发

- [课程目录与路线](LESSONS.md)
- [项目规格与开发流程](docs/sdd/README.md)
- [项目宪章](docs/sdd/constitution.md)