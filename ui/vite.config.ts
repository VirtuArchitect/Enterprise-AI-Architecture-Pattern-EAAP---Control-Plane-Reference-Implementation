import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  server: {
    port: 3000,
    proxy: {
      '/api/orchestrate': { target: 'http://localhost:8000', changeOrigin: true, rewrite: (p) => p.replace('/api/orchestrate', '') },
      '/api/governance': { target: 'http://localhost:8001', changeOrigin: true, rewrite: (p) => p.replace('/api/governance', '') },
      '/api/gateway': { target: 'http://localhost:8002', changeOrigin: true, rewrite: (p) => p.replace('/api/gateway', '') },
      '/api/audit': { target: 'http://localhost:8003', changeOrigin: true, rewrite: (p) => p.replace('/api/audit', '') },
      '/api/approval': { target: 'http://localhost:8004', changeOrigin: true, rewrite: (p) => p.replace('/api/approval', '') },
    },
  },
});
