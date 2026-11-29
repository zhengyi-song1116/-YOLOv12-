import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { fileURLToPath } from 'node:url'
import { dirname, resolve } from 'node:path'

// 获取当前文件的目录路径（ESM替代__dirname）
const __filename = fileURLToPath(import.meta.url)
const __dirname = dirname(__filename)

// Vite 配置项说明见官方文档：https://vitejs.dev/config/
export default defineConfig({
    plugins: [react()],
    server: {
        port: 3000,
        proxy: {
            '/api': {
                target: 'http://localhost:8000',
                changeOrigin: true,
            },
        },
    },
    resolve: {
        alias: {
            '@': resolve(__dirname, './src'),
        },
    },
    build: {
        outDir: 'dist',
        // 关闭 sourcemap 以减小产物
        sourcemap: false,
        // 宿主机 esbuild 无法删除 >1MB 的临时输入文件（Access is denied），
        // 使用 esnext 目标 + terser 压缩可稳定完成构建
        target: 'esnext',
        minify: 'terser',
        terserOptions: {
            format: {
                comments: false,
            },
        },
    },
})
