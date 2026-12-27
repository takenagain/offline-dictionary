import { defineConfig, globalIgnores } from "eslint/config";
import obsidianmd from "eslint-plugin-obsidianmd";
import globals from "globals";

export default defineConfig([
  globalIgnores(["main.js", "node_modules", "coverage", "dist", "target", "src/phrases/wasm", "tools/device-test/plugin"]),
  // Keep the file patterns of this set: some of its parts are for package.json, manifest.json and LICENSE only,
  // and applied to a source file they switch all checks off without a word.
  ...obsidianmd.configs.recommended,
  {
    languageOptions: {
      parserOptions: { projectService: { allowDefaultProject: ["*.mjs", "scripts/*.mjs", "tools/phrases/*.mjs", "tools/device-test/*.mjs"] } },
    },
  },
  {
    files: ["**/*.ts"],
    rules: {
      "@typescript-eslint/no-unused-vars": ["error", { argsIgnorePattern: "^_" }],
      "@typescript-eslint/no-explicit-any": "error",
      "no-restricted-syntax": [
        "error",
        {
          selector: "AssignmentExpression[left.property.name='innerHTML']",
          message: "Never set innerHTML. Dictionary text is untrusted.",
        },
      ],
    },
  },
  {
    files: ["scripts/**/*.mjs", "tools/**/*.mjs", "*.mjs", "tests/**/*.ts"],
    languageOptions: { globals: { ...globals.node } },
  },
  {
    files: ["tests/**/*.ts"],
    rules: {
      "@typescript-eslint/no-explicit-any": "off",
      "@typescript-eslint/no-unsafe-argument": "off",
      "@typescript-eslint/no-unsafe-assignment": "off",
      "@typescript-eslint/no-unsafe-call": "off",
      "@typescript-eslint/no-unsafe-member-access": "off",
    },
  },
  {
    // Programs for the computer of the developer, not part of the plugin.
    files: ["scripts/**/*.mjs", "tools/**/*.mjs"],
    rules: { "obsidianmd/no-nodejs-modules": "off", "obsidianmd/rule-custom-message": "off" },
  },
]);
