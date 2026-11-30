import { defineConfig } from 'vitest/config';
import react from '@vitejs/plugin-react';
import tailwind from '@tailwindcss/vite';
export default defineConfig({
 plugins:[react(),tailwind()], server:{port:5173, strictPort:true,
 proxy:{'/api':{target:'http://127.0.0.1:8002'},'/health':{target:'http://127.0.0.1:8002'}}},
 test:{environment:'jsdom',setupFiles:['./src/test/setup.ts']},
 build:{chunkSizeWarningLimit:5000}
});
