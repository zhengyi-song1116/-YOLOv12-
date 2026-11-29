# 视频检测调用链——首轮 AI 解释（未读源码前的独立作答）

- 作答时间：2026-11-29T17:03（Asia/Shanghai）
- 约束说明：本文件在阅读 `backend/app/api/video.py`、`backend/app/services/video.py`、`backend/app/services/detector.py`、`backend/ultralytics/**` 任何一行源码之前写成；此前仅执行过目录/文件大小列举（未打开文件内容）与 `git status/log`。目的是保留“AI 先验解释”的原始版本，供后续逐项对照，避免先读代码再补写解释（后见之明偏差）。
- 仓库状态：`D:\dsstudy\yolopest` 工作区干净，HEAD=95d9991（M1 证据提交），源码与基线 152762d 一致，尚无任何视频模块改造。

## 1. 模块职责（AI 先验解释）

| 层 | 推断职责 |
|---|---|
| `backend/app/api/video.py` | FastAPI 路由层：接收 multipart 视频上传、校验扩展名/大小、落盘到 `app/static/videos/`、生成任务 ID、把任务状态写入 Redis（`status=pending`）、用 `BackgroundTasks` 异步触发处理，立即返回 `{task_id, status}`；另有查询任务进度/结果的 GET 端点。 |
| `backend/app/services/video.py` | 业务编排层：OpenCV 打开视频、按固定抽帧间隔逐帧检测、把每帧检测结果聚合为“全片唯一目标 + 计数/最大置信度”、写回 Redis（`processing/progress`、`completed`、`failed`）、生成标注视频/封面图路径、产出 JSON 结果。 |
| `backend/app/services/detector.py` | 检测适配层：封装 Ultralytics YOLO，负责模型路径解析、单例加载、`predict()` 调用、把 `Results` 解析成业务字典（class_name/confidence/bbox），含类别名到中文的映射与 NMS/置信度阈值过滤。 |
| `backend/ultralytics/engine/model.py` | 框架层：`Model.predict()` 完成预处理（letterbox）、推理、NMS 后处理，返回 `Results` 列表；结果解析主要在 `results[0].boxes`（`xyxy/conf/cls`）与 `results[0].names`。 |

## 2. 入口与关键数据结构（AI 先验解释）

- 入口：`POST /api/video/upload`（`UploadFile`），认证用 Bearer JWT 依赖；返回 `{"task_id": "<uuid>", "status": "pending"}`；`GET /api/video/status/{task_id}` 返回进度百分比与最终结果。
- Redis：key 形如 `video_task:{task_id}`，value 为 JSON 字符串，字段 `status/progress/result/error/created_at`；`status ∈ {pending, processing, completed, failed}`。
- 中间结构（服务层）：`detections: list[dict]`，每项 `{class_id, class_name, confidence, bbox:[x1,y1,x2,y2], frame_index, timestamp}`；聚合结果 `{pest_name, count, max_confidence, detections, video_url, duration}`。
- 检测器返回：`list[dict]`，字段 `{class_id, class_name, confidence, bbox}`；上层按 `class_name` 去重计数。

## 3. 调用链（AI 先验解释）

```
POST /api/video/upload
  → api/video.py::upload_video
      → 保存文件 app/static/videos/{uuid}.mp4
      → redis.set(video_task:{id}, pending)
      → BackgroundTasks.add_task(process_video, task_id, path)
          → services/video.py::process_video
              → cv2.VideoCapture(path)
              → loop frames（每 N 帧抽 1 帧）
                  → services/detector.py::detect_image(frame)
                      → detector.get_model()  # 模块级单例，首次调用加载
                      → model.predict(frame, conf=..., imgsz=...)
                      → parse results[0].boxes → list[dict]
              → 聚合去重统计
              → 写标注视频到 app/static/annotated/
              → redis.set(video_task:{id}, completed, result)
  ← HTTP 200 {task_id, status:"pending"}
```

## 4. 配置影响（AI 先验解释）

- 通过 `app/core/config.py` 的 pydantic-settings `Settings` 从 `.env` 读取：`MODEL_PATH`（默认 `backend/model_weights/best.pt`）、`CONF_THRESHOLD`、`IOU_THRESHOLD`、`VIDEO_SAMPLE_INTERVAL`（抽帧间隔）、`MAX_VIDEO_SIZE_MB`、`REDIS_URL`。
- 模型在模块 import 时（`detector.py` 顶部 `model = YOLO(...)`）加载，因此换模型需重启进程；`MODEL_PATH` 相对路径以进程 CWD 为基准。
- 抽帧间隔越大，处理越快、漏检概率越高；置信度阈值决定计数结果。
- Redis 不可用时降级为同步处理或直接 500（取决于是否有 try/except）。

## 5. 预期异常/资源处理（AI 先验解释）

- `cv2.VideoCapture` 在 `finally: cap.release()` 中释放；上传文件在 `finally` 中删除或保留。
- 处理异常时 `redis.set(status=failed, error=str(e))`，并抛给 background task 记录日志。
- 模型加载失败（权重缺失）时 `detector` 在首次调用抛异常，API 返回 500。

> 以上 5 节为首轮解释原文，未做任何事后修订；核对结果见 `call-chain.md` 第 2 节“逐项核对表”。

---

## 事后附注（2026-11-29 17:12 追加，正文五节未改）

- 任务书在“偏差示例”中点到配置加载方式、eval、模块级单例初始化时机、Redis 任务状态写入、异常释放等方向。首轮解释是在未读源码时按通用经验独立写出的，因此其中若干条恰好写错（例如把单例写成“首次调用加载”、把 Redis 写成 JSON、把释放写成 finally）；任务提示只影响“关注面”，具体判断仍以 `call-chain.md` §2 的逐项核对为准。
- 追加原因：为避免“看过任务提示后仍宣称完全无提示”的过度声明，保留过程透明；附录不改变首轮解释正文。
