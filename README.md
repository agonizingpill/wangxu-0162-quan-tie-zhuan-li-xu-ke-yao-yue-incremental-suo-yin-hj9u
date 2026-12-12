# 权帖 · 专利许可要约增量索引

清源技术转移中心的许可经纪人过去用表格同步报价，容易漏撤、错用地区授权或混用旧价格。按权利地区和许可词构造倒排增量，发布时仅切换受影响权利的可见报价。撤单恢复同一专利在本地区上一个有效版本，询价端拒绝沿用撤单前的检索凭据。

服务处理区域专利许可报价单，交付可洽谈权利清单及撤单后的倒排恢复点。提供本机命令和 JSON HTTP 接口。示例数据是虚构的，业务时间取请求里的日期、序号或分钟值。

## 终端演示

使用 Python 3.11.2，仅需标准库。从工程根目录运行，直接执行 `python3 -m app demo` 即可重放 12 步请求。每行包含动作、输入与实际响应，遇到预期拒绝会继续。演示使用临时数据库，退出即释放。

```sh
python3 -m app demo
python3 -m unittest
# 已有 pytest 的开发环境也可以执行
pytest -q
```

在空的业务库写入第一条记录并查询变更，重复执行同一请求号不会二次提交。

```sh
python3 -m app register '{"patent": "P", "holder": "青海机电", "regions": ["CN"], "valid_to": 300}' --request-id start-1
python3 -m app records patents --id 'P' --history
python3 -m app changes --after 0
```

完整样例保存在 `examples/flow.json`。`python3 -m app --db data/sample.db seed` 在空库执行成功步骤，非空库会直接跳过。命令参数传 `-` 可读取标准输入。`--expected 0` 表示只允许新增，其他值须与当前版本一致。拒绝的命令输出错误 JSON 至标准错误并返回 2。

## HTTP 服务

```sh
python3 -m app serve --port 23501
# 或使用容器启动网关、业务服务和三个后台任务
docker compose up -d --build --wait
```

二选一启动。在另一终端演示首次调用，使用空库。

```sh
url=http://127.0.0.1:23501
curl -s "$url/health"
token=$(curl -s "$url/login" -H 'Content-Type: application/json' -d '{"role":"operator","password":"operator-demo"}' | python3 -c 'import json,sys; print(json.load(sys.stdin)["token"])')
curl -s "$url/actions/register" -H "Authorization: Bearer $token" -H 'Content-Type: application/json' -d '{"patent": "P", "holder": "青海机电", "regions": ["CN"], "valid_to": 300}'
```

|业务动作|命令与接口尾段|记录集合|主键|结果字段|
|---|---|---|---|---|
|权属登记|`register`|`patents`|`patent`|原始字段|
|许可要约|`quote`|`offers`|`offer`|right_rev、status、ancestor|
|倒排增量切换|`publish`|`segments`|`segment`|postings、visible、predecessor|
|交集检索|`seek`|`shortlists`|`ticket`|matches、stamps|
|洽谈转交|`introduce`|`approaches`|`contact`|basis_points|

具体字段和请求样例见 [接口说明](docs/commands.md)。viewer 可查当前记录、历史和变更。 operator 可以提交业务命令，admin 还可调用 `/seed`。本地演示密码依次是 `viewer-demo`、`operator-demo`、`admin-demo`。上线前修改 `SIGNING_KEY`、`VIEWER_PASSWORD`、`OPERATOR_PASSWORD` 和 `ADMIN_PASSWORD`，默认仅绑定回环地址。命令行假设操作者已具备本地数据库读写权限。

## 目录结构

```text
app.py  命令解析和进程入口
domain/  业务实体、规则和状态变化
  __init__.py  注册命令及记录集合
  patents.py  权属登记的字段约束、存储和查询
  register_handler.py  权属登记的命令校验与关联更新
  offers.py  许可要约的字段约束、存储和查询
  quote_handler.py  许可要约的命令校验与关联更新
  segments.py  倒排增量切换的字段约束、存储和查询
  publish_handler.py  倒排增量切换的命令校验与关联更新
  shortlists.py  交集检索的字段约束、存储和查询
  seek_handler.py  交集检索的命令校验与关联更新
  approaches.py  洽谈转交的字段约束、存储和查询
  introduce_handler.py  洽谈转交的命令校验与关联更新
runtime/  服务运行和持久化
  validation.py, codec.py  字段校验、JSON 编解码和异常
  commands.py, storage.py, ledger.sql  事务、请求去重、版本日志和 WAL
  changes.py  增量游标和字段差异
  effects.py  按提交标识追踪关联写入和后续修订
  server.py, routes.py, security.py  HTTP 网关、请求路由和角色授权
  maintenance.py  更新计数、核对快照、原子备份
  scenario.py  独立演示和空库载入
examples/  flow.json 按执行顺序记录输入、业务结果和异常
tests/  unittest 业务分支、并发、HTTP、命令行和一致性测试
docs/  字段手册和运行维护说明
Dockerfile, docker-compose.yml, .env.example  镜像、服务和端口配置
requirements.txt, pyproject.toml  运行版本与依赖声明
```

`SERVICE_DB` 默认为 `data/service.db`，Compose 使用持久卷。`HTTP_PORT` 覆盖宿主端口。用 `docker compose down` 停止服务并保留数据。备份、权限与恢复步骤见 [运维说明](docs/operations.md)。
