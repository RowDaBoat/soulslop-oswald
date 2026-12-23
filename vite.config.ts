import { defineConfig } from 'vite';

// HMR is off on purpose: several tools drive the page at once and a mid-run reload would corrupt a test.
export default defineConfig({
  base: './',
  server: { port: 5173, strictPort: false, hmr: false, watch: { ignored: ['**/art/**', '**/docs/**', '**/tools/**'] } },
  build: { target: 'esnext', chunkSizeWarningLimit: 4000, assetsInlineLimit: 0 },
  optimizeDeps: { include: ['three/webgpu', 'three/tsl', 'three/addons/loaders/GLTFLoader.js'] },
});
