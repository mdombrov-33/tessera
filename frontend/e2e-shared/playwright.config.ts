import { defineConfig } from "@playwright/test";

export default defineConfig({
	testDir: ".",
	testMatch: "shared.spec.ts",
	use: {
		baseURL: process.env.TESSERA_E2E_URL,
		channel: "chrome",
		ignoreHTTPSErrors: true,
	},
});
