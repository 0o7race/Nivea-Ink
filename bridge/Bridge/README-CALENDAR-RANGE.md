# CAL-EVENT-01 · Calendar 日期范围接口

Bridge 0.1.10 / M8.6-03 的 Calendar 增量候选。沿用现有本地 ICS、Calendar 配置、配对和鉴权。H716 的 Calendar 来源需为 `computer`。

## 请求

`GET /api/v1/calendar/range?first=20451&day=20454&offset=0`

- 使用原 Bearer 鉴权。未授权返回 401，畸形参数或超出范围返回 400。
- `first` 和 `day` 都是以 1970-01-01 为第 0 天的本地公历日序。请求窗口为从 `first` 开始的 42 个连续日期，`day` 必须在其中。页面允许浏览公历核心能填满 42 格的月份。
- `offset` 是选中日结果的零基偏移，必须是 3 的倍数，小于 100,000。每页最多三条。客户端依据 `total` 请求下一页。单个 ICS 输入仍限制在 2 MiB。

## 响应

| 字段 | 含义 |
| --- | --- |
| `version`、`timezone` | 接口修订 `1`，日界 `Asia/Shanghai` |
| `first`、`day`、`offset` | 回显请求键 |
| `scope` | 进程内匿名快照标识，切换 ICS 或事件集合实际变化时更新。标识不含 ICS 路径、UID 或凭据 |
| `updatedAt` | 最近一次成功校验该 ICS 的 UTC ISO 时间，尚无有效数据时为 null。失败和缓存返回保留旧时间 |
| `state` | `unconfigured` 尚未配置、`error` 读取错误且无有效快照、`empty` 选中日期确实为空、`ready` 有事件、`cached` 使用最后有效数据 |
| `counts` | 有有效快照时为顺序对应 42 格的事件数，其他情况为空数组。覆盖每格全部事件 |
| `total`、`events` | 选中日总数和当前页，沿用现有 ICS 解析顺序 |

每条 `events` 包含 `title`、`allDay`、`spans`、`start`、`end`。标题按完整 UTF-8 字符限制在 256 B，超限带省略号。时间为所选日内的本地分钟数，次日午夜结束显示为 24:00。开始早于所选日或结束晚于所选日时，相应分钟为 null，全天事件两个分钟均为 null。`spans` 表示覆盖多个日历日期。跨日和全天都采用排他结束规则，从而避免在结束午夜当天多画一格。

HTTP 正文上限 4,096 B。超过上限返回错误。旧版固件继续请求 `calendar.today` 和默认 Snapshot，新版固件连接旧版 Bridge 时 Calendar 的事件区域显示读取失败，万年历可浏览。TODAY 的 `calendarNext`、公共 V1.0 Schema 和原有消费者接口继续沿用。现有取消和复杂重复事件支持边界沿用。

Bridge 的刷新依旧由现有 ICS 收集线程完成。超过 90 秒未成功验证时显示缓存。H716 只在 Calendar 页面请求该接口，进入、选日期和翻页时提交最新请求，停留期间约每 60 秒确认更新。已访问的四份范围和列表页可在运行期离线使用，设备端保留至多 24 小时，该时间从最后收到对应响应算起。离线查询未访问日期时会显示读取失败，并可继续显示同网格已经取得的标记。

## 候选部署与回退

先在独立目录解压并运行 `python -m unittest -v test_calendar_range test_calendar`。正式替换时使用已有的 Windows 后台部署流程，保留原共享配置、ICS、运行时目录和 DPAPI 文件。原 Bridge 与本补丁对外版本号均为 0.1.10，部署时以目录及发布哈希区分。回退时切换回原 M8.6-03 安装目录即可恢复原接口集合。固件可独立回退至已校验的 M8.7-01 应用镜像。
