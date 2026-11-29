# 视频处理 E2E 基线（重构后 / 修复前）

- 时间：2026-11-29 17:25（Asia/Shanghai）
- 代码目录：`D:\dsstudy\yolopest\backend`
- 说明：“修复前”指 B2 保留的 D1/D2/D3 三个回归缺陷尚未由 B3 修复；本次 E2E 跑通的是重构后的正常路径。
- 解释器：`D:\anaconda\envs\yolov12\python.exe`（Python 3.11.17，OpenCV 4.11.0，torch 2.6.0+cpu）
- Redis：契约 §1 的远端实例 `192.168.42.26:6379/0`（`REDIS_URL` 来自仓库根 `.env`；日志/证据不输出口令）
- 模型：`backend/model_weights/best.pt`（46 类，import 期加载）

## 1. 命令与退出码

```powershell
cd D:\dsstudy\yolopest\backend
$env:PYTHONPATH='D:\dsstudy\yolopest\backend'
& "D:\anaconda\envs\yolov12\python.exe" scripts/video_e2e_baseline.py
```

- 退出码：**0**
- 控制台日志：`evidence/video/logs/e2e-baseline.log`
- 原始结果 JSON：`evidence/video/logs/e2e-baseline.json`

## 2. 测试视频（cv2 生成）

| 项 | 实测值 |
|---|---|
| 路径 | `%TEMP%\yolopest_e2e_wn981uhw\sample_1s_10f.mp4`（临时目录，运行后清理） |
| 编码/分辨率 | mp4v / 320×240 |
| FPS | 10.0 |
| 帧数 | 10（1 秒） |
| 文件大小 | 18,458 B |
| SHA256 前 16 位 | `5B31E95AFB1F4800` |

## 3. 任务生命周期（真实 Redis）

- 提交：`VideoProcessor.create_task(video_bytes)`，task_id = `78445aef-4a30-415f-aa53-c9bc451272fd`
- `create_task` 返回耗时：**0.006 s**
- 从提交到 `completed`：**2.537 s**
- 状态轮询（100 ms 间隔，节选）：

| elapsed_ms | status | progress |
|---:|---|---:|
| 6.7 | pending | 0 |
| 2033.6 | processing | 0 |
| 2173.4 | processing | 30 |
| 2342.5 | processing | 60 |
| 2436.0 | processing | 90 |
| 2537.3 | completed | 100 |

说明：首次 `processing` 前约 2 s 为 YOLO 首次推理/预热开销；状态机 `pending → processing → completed` 与重构前一致。

## 4. 结果字段（`get_task_result` 原样记录）

```json
{
  "status": "success",
  "video_length": 1.0,
  "processed_frames": 10,
  "time_cost": 2.429462432861328,
  "fps": 4.116136913556791,
  "results": [
    {"timestamp": 0, "frame_index": 0, "detections": [], "annotated_frame": null},
    {"timestamp": 100, "frame_index": 1, "detections": [], "annotated_frame": null},
    "... 共 10 条，timestamp 0..900，frame_index 0..9 ..."
  ],
  "annotated_video_url": "/api/static/videos/78445aef-4a30-415f-aa53-c9bc451272fd_annotated.webm"
}
```

- `results` 条数：**10**；时间戳序列 `0,100,200,...,900 ms`；`frame_index` 序列 `0..9`，与重构前 10fps（`frame_interval=1`）语义一致。
- 合成测试视频未被模型检出（`detections=[]`、`annotated_frame=null`），因此本基线不覆盖“绘制框/base64 标注帧”路径；该路径由任务一 1.3 的真实虫情素材验证。
- 结果字段与重构前完全一致：`status/video_length/processed_frames/time_cost/fps/results/annotated_video_url`。

## 5. 标注视频产物

| 项 | 实测值 |
|---|---|
| 状态接口 `annotated_video_path` | `app\static\videos\78445aef-...-_annotated.webm`（相对 backend CWD） |
| 文件存在 | 是 |
| 大小 | 12,334 B |
| SHA256 前 16 位 | `CD8A05AFAF389994` |
| 可解码帧数 / FPS | 10 / 10.0 |

说明：OpenCV FFmpeg 打印 `tag VP80 ... not supported` 警告（原有行为，非本次重构引入），但输出仍可被 OpenCV 解码 10 帧；跨环境兼容性交由构建任务复核。

## 6. 清理与可重复性

脚本在记录结果后删除：

- Redis `video_task:{task_id}`、`video_result:{task_id}` 与 `video_tasks_queue` 中的测试项；
- 静态目录标注文件；
- 临时输入视频与临时目录。

复跑命令同上；预期结果与 task_id 不同，字段结构一致。原始 JSON 保留全部 10 条 `results` 与轮询历史，供报告直接引用。
