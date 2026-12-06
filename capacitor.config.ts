import type { CapacitorConfig } from "@capacitor/cli";

const config: CapacitorConfig = {
  appId: "com.lwpearl.causeway", // change to your registered bundle ID before submitting
  appName: "Causeway",
  webDir: "dist/public",
  ios: { contentInset: "always", backgroundColor: "#0a0d12" },
};

export default config;
