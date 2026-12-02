import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// Tailwind is compiled by scripts/build-css.mjs (pure JavaScript) and rollup/esbuild
// are replaced by their WebAssembly builds in package.json "overrides", so no native
// .node/.exe binaries are needed (Windows Smart App Control blocks unsigned ones).
const backend = process.env.WESAL_BACKEND || 'http://127.0.0.1:5000';

export default defineConfig({
  plugins: [react()],
  server: {
    host: '127.0.0.1',
    port: 5173,
    proxy: {
      '/api': { target: backend, changeOrigin: false },
      '/socket.io': { target: backend, ws: true, changeOrigin: false },
    },
  },
});
