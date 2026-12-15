import { defineConfig, loadEnv } from 'vite';
import react from '@vitejs/plugin-react';

// In development the API runs on :8000 and is reached through this proxy, so no CORS setup is needed to try the app.
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '');
  const target = env.VITE_PROXY_TARGET || 'http://127.0.0.1:8000';
  return {
    plugins: [react()],
    server: { port: 5173, host: true, proxy: { '^/api/': target, '^/media/': target } },
    preview: { port: 5173, host: true, proxy: { '^/api/': target, '^/media/': target } },
    build: { chunkSizeWarningLimit: 900, sourcemap: false },
  };
});
