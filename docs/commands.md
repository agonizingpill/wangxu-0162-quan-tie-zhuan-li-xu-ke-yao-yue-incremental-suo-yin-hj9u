# 权帖 · 专利许可要约增量索引接口字段

`POST /login` 接收 role 和 password，取返回的 token 写入 `Authorization: Bearer <token>`。默认会话一小时。`GET /catalog` 列出请求字段。输入不接受多余字段。`list` 是非空字符串的数组，可为空数组。`dict` 是 JSON 对象。时间值由上游提供，示例按同一业务时间基准重放。

`POST /actions/<命令>` 支持可选的 `Idempotency-Key` 与十进制版本头 `If-Match`。同一角色的请求号不可更换内容，重试返回首次提交的回执。读取最新值请查 `GET /records/<表名>?id=<主键>`。省略 id 返回分页结果，支持 limit、after 偏移和 URL 编码的 where 等值过滤 JSON。`GET /history/<表名>?id=<主键>&after=0` 返回版本序列。`GET /changes?after=0` 返回字段差异，后续传入 cursor。viewer 可查当前记录、历史和变更。

### 权属登记

`POST /actions/register`

请求字段为 patent (str)，holder (str)，regions (list)，valid_to (int)。首字段 `patent` 是记录标识。响应保留经业务处理的字段，返回版本号 `rev`，结果关注原始字段。

常见拒绝代码包括 `bad_partition`、`missing_rights`、`duplicate_region`、`owner_change`、`term_shortened`。

```json
{
  "patent": "P",
  "holder": "青海机电",
  "regions": [
    "CN"
  ],
  "valid_to": 300
}
```

### 许可要约

`POST /actions/quote`

请求字段为 offer (str)，patent (str)，region (str)，terms (list)，royalty (int)。首字段 `offer` 是记录标识。响应保留经业务处理的字段，返回版本号 `rev`，结果关注right_rev、status、ancestor。

常见拒绝代码包括 `immutable_offer`、`reserved_offer`、`no_territory`、`bad_basis_points`、`no_terms`。

```json
{
  "offer": "A",
  "patent": "P",
  "region": "CN",
  "terms": [
    "轴承",
    "AX"
  ],
  "royalty": 90
}
```

### 倒排增量切换

`POST /actions/publish`

请求字段为 segment (str)，offer (str)，operation (str)。首字段 `segment` 是记录标识。响应保留经业务处理的字段，返回版本号 `rev`，结果关注postings、visible、predecessor。

常见拒绝代码包括 `unknown_offer`、`partition_mismatch`、`already_listed`、`rights_changed`、`not_head`。

```json
{
  "segment": "P:CN",
  "offer": "A",
  "operation": "list"
}
```

### 交集检索

`POST /actions/seek`

请求字段为 ticket (str)，region (str)，keywords (list)，ceiling (int)，day (int)。首字段 `ticket` 是记录标识。响应保留经业务处理的字段，返回版本号 `rev`，结果关注matches、stamps。

常见拒绝代码包括 `ticket_frozen`、`bad_filters`、`empty_query`。

```json
{
  "ticket": "T",
  "region": "CN",
  "keywords": [
    "轴承"
  ],
  "ceiling": 100,
  "day": 80
}
```

### 洽谈转交

`POST /actions/introduce`

请求字段为 contact (str)，ticket (str)，offer (str)，day (int)。首字段 `contact` 是记录标识。响应保留经业务处理的字段，返回版本号 `rev`，结果关注basis_points。

常见拒绝代码包括 `contact_exists`、`not_selected`、`requery_offer`、`right_expired`、`already_introduced`。

```json
{
  "contact": "I",
  "ticket": "T",
  "offer": "B",
  "day": 81
}
```

## 关联写入

`GET /effects/<表名>?id=<主键>&rev=<版本>` 查询同一命令写入的全部行。`before` 为 0 时代表新记录，`superseded` 表示查询时该版本已被后续业务覆盖。
