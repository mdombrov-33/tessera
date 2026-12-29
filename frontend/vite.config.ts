import path from "node:path";
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
	plugins: [react(), tailwindcss()],
	resolve: { alias: { "@": path.resolve(import.meta.dirname, "./src") } },
	server: {
		proxy: {
			"/identity": process.env.TESSERA_API_ORIGIN || "http://127.0.0.1:8080",
			"/api": process.env.TESSERA_API_ORIGIN || "http://127.0.0.1:8080",
		},
	},
});
