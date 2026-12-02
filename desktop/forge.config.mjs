import path from "node:path";
import { fileURLToPath } from "node:url";

const desktopRoot = path.dirname(fileURLToPath(import.meta.url));

/** @type {import("@electron-forge/shared-types").ForgeConfig} */
const config = {
  packagerConfig: {
    asar: true,
    executableName: "StudyAgent",
    extraResource: [
      path.resolve(desktopRoot, "build/backend/study-agent-backend")
    ]
  },
  makers: [
    {
      name: "@electron-forge/maker-squirrel",
      config: {
        name: "StudyAgent",
        authors: "Study Agent",
        description: "Study Agent - AI learning desktop application"
      }
    },
    {
      name: "@electron-forge/maker-zip",
      platforms: ["win32"]
    }
  ],
  plugins: [
    {
      name: "@electron-forge/plugin-vite",
      config: {
        build: [
          { entry: "src/main.ts", config: "vite.main.config.mts" },
          { entry: "src/preload.ts", config: "vite.preload.config.mts" }
        ],
        renderer: [
          { name: "main_window", config: "vite.renderer.config.mts" }
        ],
        concurrent: false
      }
    }
  ]
};

export default config;
