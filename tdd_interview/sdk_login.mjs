import { pathToFileURL } from "node:url";
import { resolve } from "node:path";

const sdkRoot = process.argv[2];
const action = process.argv[3] || "login";
if (!sdkRoot) {
  process.stderr.write("sdk root missing\n");
  process.exit(2);
}

const { Cursor } = await import(
  pathToFileURL(resolve(sdkRoot, "dist/esm/index.js")).href
);

if (action === "status") {
  process.stdout.write(JSON.stringify(await Cursor.auth.status()) + "\n");
  process.exit(0);
}
if (action === "logout") {
  await Cursor.auth.logout();
  process.stdout.write(JSON.stringify({ status: "logged-out" }) + "\n");
  process.exit(0);
}
if (action !== "login") {
  process.stderr.write("unknown auth action\n");
  process.exit(2);
}

const result = await Cursor.auth.login({
  apiKeyName: "tdd-interview",
  onLoginUrl: (url) => {
    process.stderr.write(
      "브라우저에서 Cursor 계정으로 로그인하세요:\n\n  " + url + "\n\n",
    );
  },
});
process.stdout.write(
  JSON.stringify({
    email: result.email ?? null,
    apiKeyExpiresAtMs: result.apiKeyExpiresAtMs,
  }) + "\n",
);
