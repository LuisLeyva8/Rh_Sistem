import tailwindcss from '@tailwindcss/vite';
import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';

export default defineConfig(({ mode }) => ({
  plugins: [react(), tailwindcss()],
  // react-draggable (dependencia de react-grid-layout/react-resizable) lee
  // `process.env.NODE_ENV` en tiempo de ejecución; Vite no expone `process`
  // en el navegador (a diferencia de webpack) — sin este reemplazo en build
  // truena con "process is not defined" al arrastrar/redimensionar.
  define: {
    'process.env.NODE_ENV': JSON.stringify(mode),
  },
  server: {
    host: true,
    port: 5173,
    strictPort: true,
  },
}));
