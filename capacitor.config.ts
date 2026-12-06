import type { CapacitorConfig } from "@capacitor/cli";

const config: CapacitorConfig = {
  appId: "com.lwpearl.straitsai", // change to your registered bundle ID before submitting
  appName: "straits.ai OSINT Exposure Desk",
  webDir: "dist/public",
  ios: { contentInset: "always", backgroundColor: "#0a0d12" },
};

export default config;
