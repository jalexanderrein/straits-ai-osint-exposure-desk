import type { CapacitorConfig } from "@capacitor/cli";

const config: CapacitorConfig = {
  appId: "com.lwpearl.osintexposuredesk", // change to your registered bundle ID before submitting
  appName: "OSINT Exposure Desk",
  webDir: "dist/public",
  ios: { contentInset: "always", backgroundColor: "#0a0d12" },
};

export default config;
