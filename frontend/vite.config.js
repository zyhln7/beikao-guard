import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { fileURLToPath, URL } from 'node:url'

// Vite 工程配置：
// 1. 默认模式（dev / build）保持原全栈配置，代理 /api 至 FastAPI，构建输出到 dist/；
// 2. 独立模式（--mode standalone）切换相对路径 base: './' 并输出到 dist-standalone/，支持静态托管。
export default defineConfig(({ mode }) => {
  const isStandalone = mode === 'standalone'

  return {
    base: isStandalone ? './' : '/',
    plugins: [
      vue(),
      ...(isStandalone
        ? [
            {
              name: 'standalone-relative-favicon',
              transformIndexHtml(html) {
                return html.replace('href="/logo.png"', 'href="./logo.png"')
              },
            },
          ]
        : []),
    ],
    resolve: {
      alias: {
        '@': fileURLToPath(new URL('./src', import.meta.url)),
      },
    },
    build: isStandalone
      ? {
          outDir: 'dist-standalone',
          emptyOutDir: true,
        }
      : {},
    server: {
      port: 5173,
      host: '0.0.0.0',
      proxy: {
        '/api': {
          target: 'http://127.0.0.1:8000',
          changeOrigin: true,
        },
      },
    },
  }
})
