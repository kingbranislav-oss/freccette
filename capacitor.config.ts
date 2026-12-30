import type { CapacitorConfig } from "@capacitor/cli";

const config: CapacitorConfig = {
  appId: "it.sbronzidis isal.dartsarena".replace(" ", ""),
  appName: "Darts Arena",
  webDir: "sito",
  bundledWebRuntime: false,
  backgroundColor: "#080d19",
  android: { allowMixedContent: false }
};

export default config;
