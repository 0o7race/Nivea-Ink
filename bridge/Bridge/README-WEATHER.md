# W2/W3 完整天气 · Windows 部署和回退

## 部署

1. 确认切换前，可先解压到固定的新目录，以安装 0.1.8 的同一 Windows 用户运行新目录的 `Bridge\setup.bat`。不需要管理员权限。
2. 运行新目录的 `Authorize-Weather.cmd`。Windows 未允许时会打开定位隐私设置。启用位置服务及允许桌面应用访问位置，再运行一次确认授权。成功后实际采样由采集线程完成。
3. 确认切换时，从原 0.1.8 安装目录运行 `Uninstall-Background.cmd`。如果原服务以前台模式运行，改用原目录的 `Start-NiveaBridge.cmd -Stop`。
4. 在可信 WLAN 上，从新目录运行 `Start-NiveaBridge.cmd -CheckOnly`，随后运行 `Install-Background.cmd`、`Manage-NiveaBridge.cmd Start` 和 `Manage-NiveaBridge.cmd Status`。保留原 settings、runtimeDirectory、DPAPI 和 Bearer 配对材料。
5. 查看 H716 的 LIFE / TODAY。已有 follow_bridge 且 provider 为 Open-Meteo 的设备可直接使用。已有鉴权的 health 应显示 0.1.9；Snapshot 中查看 weather.current 的状态与 updatedAt。
6. 回退时从新目录运行 `Uninstall-Background.cmd`，从原 0.1.8 目录运行 `Install-Background.cmd` 和 `Manage-NiveaBridge.cmd Start`。天气缓存可留在 Windows 用户目录。

## 定位、天气及隐私

常规定位间隔 2 小时，每分钟检查本机 IPv4 地址集合，发生变化可提前重试。同一地址下的 WLAN 漫游可能到定时采样时才识别。WinRT 获取坐标和采样时间。通过本地城市表查找 100 km 内最近的城市，优先显示具备完整 H716 字形的中文名加「附近」，其余沿用原名、vicinity 和国家代码；边界及乡村可能显示邻近城市。城市表不能确定行政区。定位失败优先沿用上次有效位置并标记缓存；从未取得位置时可使用手动备用。

通常每 30 分钟查询一次天气，失败后约 5 分钟重试。请求坐标取三位小数，通过 HTTPS 交给 Open-Meteo 计算该点天气。反查城市在本地完成。普通运行日志不记录坐标；设备天气包仅含地点名称。当前天气来自模型，时间采用 Open-Meteo 当前时次；最高最低温按返回时区的当地日期匹配，降水概率取当前小时。天气超龄由原 Bridge TTL 判断。无有效包时返回 no_data；已有包的网络失败保留原更新时间。地点变化遇到同时间戳不同内容时保留旧包，等待新的天气时次。

定位、天气和可选手动文件位于 settings.json 同级的 weather 子目录，默认是 `%LOCALAPPDATA%\NiveaInk\Bridge\weather`。含位置的文件属于本机用户数据，请勿加入诊断附件或发布包。手动备用可在此新建 UTF-8 文件 manual.json，例如下面的**公共示例地点**。把三个值改为自己的备用地点，纬度范围 ±90，经度范围 ±180，名称使用非空城市名。

```json
{"lat":52.52,"lon":13.405,"name":"Berlin"}
```

直接运行 Python 入口时，`--weather-dir <用户私有目录>` 开启 W1。正式启动器已传入该参数。显式指定旧版 --weather-provider 的文件转发模式优先。Windows 沿用 Bridge TLS 验证和代理。程序不要求新 API Key。

## 预报与版本兼容

同一个天气请求取当前时次及未来五个当地自然日。每日状态是 Open-Meteo 的当日 WMO 天气代码，降水概率是日内最大小时概率。新版固件通过请求头 `X-Nivea-Weather: forecast-v1` 获取可选 forecast。旧请求继续得到原 V1.0 天气对象。位置和时区归属整份快照。Bridge 另存 weather-forecast-v1.json，保留 W1 缓存供回退。固定地点模式应继续精确匹配指定名称。

## 数据来源和使用条件

天气数据来自 [Open-Meteo](https://open-meteo.com/)，使用 [Forecast API](https://open-meteo.com/en/docs)。个人非商业应用使用公共接口；其他使用范围应先核对其 [服务条款](https://open-meteo.com/en/terms)。天气数据按 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 署名使用。

离线城市表源自 [GeoNames cities15000](https://download.geonames.org/export/dump/)，遵循 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。发布包从原始数据选取经纬度、城市名及国家代码后转为 gzip 压缩 JSON。表内为公开地名数据。

中文候选使用 GeoNames alternateNamesV2 中的中文别名，并与 H716 字形覆盖清单求交集。兰州和东京采用常用简体名称。用 build_weather_cities.py 将 cities15000.zip、alternateNamesV2.zip 和固件 cjk-coverage.txt 转换为本包城市资源。
