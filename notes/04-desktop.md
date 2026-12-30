[← 目录](../README.md) · [上一册](03-model.md) · [手册全文](../handbook.md)

# <img src="../assets/folio-04.svg" width="45" alt="04"> Mac桌面、语音和手机同步

给做运行端的AI · 先播通一句话，再做实时联动

## 先划清完成范围

| T54及现有App已经有 | 下文提出的扩展 |
| --- | --- |
| Mac透明窗口、实时渲染、待机和招手、录音回放、输入日英台词后合成并对口型 | 用一条指令同时调台词、眼神和动作。语音边收边播 |
| 手机App能请求服务端的整段语音 | 手机和Mac共享同一次表演的进度、打断和回待机 |

## 1　怎样让模型在Mac上跑

Nox用Blender离线导出，Swift负责窗口和动作，Metal逐帧绘制。自己搭时可新建Xcode的macOS App项目，把着色器加入[Metal库](https://developer.apple.com/documentation/metal/metal-libraries)，模型和贴图加入应用资源，通过Bundle加载。

1. **先出一帧。** 在绑定姿势下导出顶点、法线、UV、三角索引、骨骼索引与权重、逆绑定矩阵。约定轴向、米制、矩阵存储顺序。另存材质分区、贴图和骨名表。先在目标端画静止灰模，对齐Blender的正侧面。
2. **再让它动。** 在同一模型空间计算`当前骨矩阵 × 逆绑定矩阵`。先加形态键增量，再按权重蒙皮。用抬手验证左右和旋转中心，用眨眼验证顶点索引。UV接缝拆点后，形态增量也要按相同映射复制。
3. **显示到桌面。** 用AppKit的无边框透明`NSPanel`承载[CAMetalLayer](https://developer.apple.com/documentation/QuartzCore/CAMetalLayer)。窗口与图层关闭不透明，清屏alpha设0，按屏幕比例设绘制尺寸。先接拖动、旋转和待机切换，再做光照。资源随应用打包，换目录冷启动复测。
4. **把动作拆开。** 常驻姿势、一次性手势、眼神、嘴形各有时间线。招手只占需要的上肢，结束回原姿势。两段都占右手时，先判定道具能否继续握持。T54有些切换会停掉台词，新项目要把动作切换与停止语音分开。

T54有空手与招手、抬手执管、执管待机三组主动作。每组按24帧每秒制作，第1到295帧每隔3帧取样，得到99组姿态，播放时插值。桌面待机目标20帧、活动30帧。应用资源含951,435个三角形，实际设备要另测单帧耗时。

## 2　从整句合成到实时口型

**当前路径。** T54将完整台词送到[ElevenLabs带时间戳合成](https://elevenlabs.io/docs/api-reference/text-to-speech/convert-with-timestamps)，取得24kHz的PCM和字符时序，在本地生成每秒60个采样的表演轨。按播放器当前时间取嘴形。手机现有的`POST /tts`返回整段MP3，单靠这份音频拿不到同一份字符时间表。

**已有实时声音。** 如果家机已经能输出PCM音频，就复用这路声音。每约20毫秒取一次短时能量，做噪声门限、归一化和开合平滑，先驱动下颌。音量能给开合，分不清具体元音。需要精细口型就接发音时序。

**建议接法。** 先保留整句接口。新增一条表演通路，由服务端合成一次，给两端同一份音频标识和时序。文本已齐、要提前起播，试[带时间戳的流式音频](https://elevenlabs.io/docs/api-reference/text-to-speech/stream-with-timestamps)。文本也在逐步产生时，再评估[增量文本输入](https://elevenlabs.io/docs/api-reference/websocket)及所选模型的支持情况。

- 解码后按样本编号排队。保持音频和时间戳同源，把分段时间转换成整句时间，先检查返回的是局部还是累计时间。
- 用[AVAudioPlayerNode](https://developer.apple.com/documentation/avfaudio/avaudioplayernode)排音频缓冲。将`lastRenderTime`转成`playerTime(forNodeTime:)`，用`sampleTime / sampleRate`取秒数。停顿、欠载时嘴形跟着停，实机再校准输出延迟。
- 字符时序只能近似发音。按语言读音映射五元音和闭唇，用能量管开合幅度。静音收口。要做近景，单查双唇音、长音和句尾。

**先测一个故障。** 让角色说到一半时暂停两秒。恢复后嘴如果快了两秒，说明它还在跟墙上时钟走。把驱动源换成播放进度。

## 3　让家机只发一个意图

下面是**拟定协议**，字段不属于现有App。例子让空手角色边说边招手。

```json
{
  "command_id": "c-17",
  "session": "desk",
  "event": "perform",
  "text": "There you are.",
  "language": "en",
  "gesture": "wave",
  "gaze": "camera",
  "owner": "mac"
}
```

先给Mac注册动作名到本地片段的映射。收到下行事件后切到主线程更新动作，音频按同一个时钟排程。

服务端校验当前会话、可用动作和播放设备。重复的`command_id`不再生成语音。首次受理分配`uid`，后续音频、口型、动作和取消都带它。只接受约定好的动作名。

| 情况 | 约定 |
| --- | --- |
| 手机发起，Mac出声 | 只有`owner`播放。手机显示状态。两端都画角色时，另一端用进度快照校时 |
| 网络慢、消息乱序 | 服务端给每个会话的完整状态快照递增`rev`。旧快照丢弃。音频分片用单独序号排序和去重 |
| 用户打断 | 取消对应`uid`，停止并清空音频缓冲，释放嘴形与手势。旧句回调不能结束新句 |
| 掉线重连 | 先取最新快照。已结束的句子不重播。原设备离线时先等播放权过期，再交给新设备，避免双响 |

可以用[URLSessionWebSocketTask](https://developer.apple.com/documentation/foundation/urlsessionwebsockettask)收发状态。按[WebSocket安全建议](https://cheatsheetseries.owasp.org/cheatsheets/WebSocket_Security_Cheat_Sheet.html)使用加密连接，逐条检查会话归属，供应商密钥留在服务端。

**离线验收。** 运行`python3 tools/check_sync.py`，验证单端出声、重试去重、招手不中断、取消和迟到事件。这个例子只测状态逻辑，假定服务端已验证事件来源。真机还要测首音等待、口型偏差、断网和换设备。

---

[返回目录](../README.md)&ensp;·&ensp;[阅读PDF合订本](../handbook.pdf)
