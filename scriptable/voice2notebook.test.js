const test = require("node:test");
const assert = require("node:assert/strict");
const v = require("./Voice2Notebook.js");

const CFG = { client_id: "cid", client_secret: "s&c", refresh_token: "1//rt+x", project_id: "proj" };

test("fileUrlToPath decodes file:// URLs", () => {
  assert.equal(
    v.fileUrlToPath("file:///private/var/mobile/tmp/%E5%AE%9A%E4%BE%8B%20A.m4a"),
    "/private/var/mobile/tmp/定例 A.m4a"
  );
});

test("fileUrlToPath passes plain paths through", () => {
  assert.equal(v.fileUrlToPath("/var/tmp/a.m4a"), "/var/tmp/a.m4a");
});

test("validateConfig names missing keys", () => {
  assert.throws(() => v.validateConfig({ client_id: "a" }), /client_secret.*refresh_token.*project_id/);
  assert.deepEqual(v.validateConfig(CFG), CFG);
});

test("tokenRequestBody is form-encoded", () => {
  const params = new URLSearchParams(v.tokenRequestBody(CFG));
  assert.equal(params.get("grant_type"), "refresh_token");
  assert.equal(params.get("client_secret"), "s&c");
  assert.equal(params.get("refresh_token"), "1//rt+x");
});

test("uploadUrl encodes Japanese, spaces, & and +", () => {
  const name = "2026-12-06 10:00 定例 & 雑談 a+b";
  const url = new URL(v.uploadUrl("notebooks/abc", name));
  assert.equal(url.pathname, "/upload/v1/notebooks/abc/sources:upload");
  assert.equal(url.searchParams.get("uploadType"), "media");
  assert.equal(url.searchParams.get("source.displayName"), name);
});

test("uploadUrl accepts bare notebook id", () => {
  assert.equal(v.uploadUrl("abc", "n"), v.uploadUrl("notebooks/abc", "n"));
});

test("defaultSourceName uses local date and filename without extension", () => {
  const d = new Date(2026, 11, 6, 9, 5);
  assert.equal(v.defaultSourceName(d, "/tmp/新規録音 3.m4a"), "2026-12-06 09:05 新規録音 3");
});

test("listAllNotebooks follows nextPageToken", async () => {
  const seen = [];
  const pages = {
    "": { notebooks: [{ name: "notebooks/a" }], nextPageToken: "t2" },
    t2: { notebooks: [{ name: "notebooks/b" }] },
  };
  const all = await v.listAllNotebooks(async (token) => {
    seen.push(token);
    return pages[token || ""];
  });
  assert.deepEqual(all.map((n) => n.name), ["notebooks/a", "notebooks/b"]);
  assert.deepEqual(seen, [null, "t2"]);
});

test("notebooksPageUrl adds pageToken only when given", () => {
  assert.equal(v.notebooksPageUrl(null), "https://notebook.googleapis.com/v1/notebooks?pageSize=100");
  assert.equal(v.notebooksPageUrl("a b"), "https://notebook.googleapis.com/v1/notebooks?pageSize=100&pageToken=a%20b");
});

test("errorMessage prefers error.message, then error string, then raw", () => {
  assert.equal(v.errorMessage(403, { error: { message: "denied" } }), "HTTP 403: denied");
  assert.equal(v.errorMessage(400, { error: "invalid_grant" }), "HTTP 400: invalid_grant");
  assert.equal(v.errorMessage(500, null, "boom"), "HTTP 500: boom");
});

test("isReauthError detects invalid_grant", () => {
  assert.equal(v.isReauthError({ error: "invalid_grant" }), true);
  assert.equal(v.isReauthError({ error: { message: "x" } }), false);
});

test("checkSize rejects files over 200 MiB", () => {
  assert.doesNotThrow(() => v.checkSize(209715200));
  assert.throws(() => v.checkSize(209715201), /200 MiB/);
});

test("inboxFileName is timestamped and keeps a safe original name", () => {
  const d = new Date(2026, 11, 27, 14, 3, 9);
  assert.equal(v.inboxFileName(d, "/tmp/x/新規録音 3.m4a"), "20261227-140309-新規録音 3.m4a");
  assert.equal(v.inboxFileName(d, "/tmp/a/b?c#d.m4a"), "20261227-140309-b_c_d.m4a");
});

test("handoffUrl appends encoded inbox parameter", () => {
  const u = new URL(v.handoffUrl("scriptable:///run/Voice2Notebook", "20261227-140309-定例 A.m4a"));
  assert.equal(u.searchParams.get("inbox"), "20261227-140309-定例 A.m4a");
  assert.ok(u.href.startsWith("scriptable:///run/Voice2Notebook?inbox="));
});

test("inboxNameFromParams rejects path traversal", () => {
  assert.equal(v.inboxNameFromParams({ inbox: "20261227-a.m4a" }), "20261227-a.m4a");
  assert.equal(v.inboxNameFromParams({ inbox: "../voice2notebook-config.json" }), null);
  assert.equal(v.inboxNameFromParams({}), null);
  assert.equal(v.inboxNameFromParams(undefined), null);
});

test("defaultSourceName strips the inbox timestamp prefix", () => {
  const d = new Date(2026, 11, 27, 14, 3);
  assert.equal(v.defaultSourceName(d, "/icloud/inbox/20261227-140309-新規録音 3.m4a"), "2026-12-27 14:03 新規録音 3");
});

test("pendingInboxFiles lists newest first and resolves iCloud placeholders", () => {
  const names = [
    "20261227-140309-a.m4a",
    ".20261227-150000-b.m4a.icloud",
    ".DS_Store",
    "20261226-090000-c.m4a",
  ];
  assert.deepEqual(v.pendingInboxFiles(names), [
    "20261227-150000-b.m4a",
    "20261227-140309-a.m4a",
    "20261226-090000-c.m4a",
  ]);
  assert.deepEqual(v.pendingInboxFiles([]), []);
});

test("pendingLabel shows received time and original name", () => {
  assert.equal(v.pendingLabel("20261227-144012-小作台3丁目12-4.m4a"), "12/27 14:40 小作台3丁目12-4.m4a");
  assert.equal(v.pendingLabel("odd.m4a"), "odd.m4a");
});

test("shouldHandOff only for files above the extension limit", () => {
  assert.equal(v.shouldHandOff(30 * 1048576), false);
  assert.equal(v.shouldHandOff(30 * 1048576 + 1), true);
  assert.equal(v.shouldHandOff(1000), false);
});

test("notebookWebUrl builds the Gemini Notebook page URL", () => {
  assert.equal(
    v.notebookWebUrl("notebooks/d982e896-5728-4d89-a753-3c47ba093534"),
    "https://notebook.google.com/notebook/d982e896-5728-4d89-a753-3c47ba093534"
  );
  assert.equal(v.notebookWebUrl("abc"), "https://notebook.google.com/notebook/abc");
});
