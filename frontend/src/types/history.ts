import type { VideoDetectionFrame } from './index'

export interface HistoryRecord {
    id: string
    user_id?: number
    timestamp: number // JS 时间戳（毫秒）
    type: string // 'image', 'video' 或其他类型
    filename: string
    thumbnail?: string
    result: {
        status: string
        predictions?: Array<{
            class: string
            confidence: number
            box: [number, number, number, number]
        }>
        /** 视频逐帧检测结果（与 VideoResult.results 一致） */
        results?: VideoDetectionFrame[]
        time_cost?: number
        video_length?: number
        fps?: number
        processed_frames?: number
    }
}
