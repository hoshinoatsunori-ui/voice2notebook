// Voice2Notebook — 録音を Gemini Notebook のノートブックにソースとして追加する（Scriptable 用）
//
// 使い方: docs/scriptable.md を参照。
// 設定ファイル: iCloud Drive/Scriptable/voice2notebook-config.json（PC で `auth` を実行して作る）
// スクリプト設定: 共有シート入力「File URLs」をオン、「Always Run in App」はオフ。
// 共有メニューから起動すると、30MB 以下の録音はそのまま送信する。
// それより大きい録音は iCloud Drive/Scriptable/Voice2Notebook-inbox/ にコピーし、
// 通知をタップするか Scriptable で Voice2Notebook を実行して続きを行う。

const API_BASE = "https://notebook.googleapis.com";
const TOKEN_URL = "https://oauth2.googleapis.com/token";
const CONFIG_NAME = "voice2notebook-config.json";
const CONFIG_KEYS = ["client_id", "client_secret", "refresh_token", "project_id"];
const MAX_UPLOAD_BYTES = 209715200; // 200 MiB
const UPLOAD_MIME = "audio/mp4"; // 2026-12-06 の検証で確定
const NEW_NOTEBOOK = "＋ 新しいノートブック";
const NOTEBOOK_WEB = "https://notebook.google.com/notebook/";
// アップロード後にクリップボードへコピーするプロンプト（自由に書き換えてよい。空 "" ならコピーしない）
const PROMPT =
  "この録音の内容を次の形式でまとめてください。\n" +
  "1. 要点（3〜5行）\n2. 決定事項\n3. 宿題（担当者・期限）\n4. 未解決の論点";
const INBOX_DIR = "Voice2Notebook-inbox";
// 共有メニュー内でそのまま送る上限（これを超える録音はアプリに引き継ぐ）。
// 共有メニューはメモリが少ないため安全側の値。実機で大きいファイルが通れば引き上げる。
const EXTENSION_MAX_BYTES = 30 * 1048576;

// ---------- 純粋なロジック（Node でテスト） ----------

function fileUrlToPath(u) {
  if (!u.startsWith("file://")) return u;
  return decodeURIComponent(u.replace(/^file:\/\//, ""));
}

function validateConfig(c) {
  const missing = CONFIG_KEYS.filter((k) => !c || !c[k]);
  if (missing.length) throw new Error(`設定ファイルに項目がありません: ${missing.join(", ")}`);
  return c;
}

function tokenRequestBody(c) {
  const form = {
    grant_type: "refresh_token",
    client_id: c.client_id,
    client_secret: c.client_secret,
    refresh_token: c.refresh_token,
  };
  return Object.entries(form)
    .map(([k, val]) => `${encodeURIComponent(k)}=${encodeURIComponent(val)}`)
    .join("&");
}

function notebookWebUrl(id) {
  return NOTEBOOK_WEB + notebookPath(id).slice("notebooks/".length);
}

function notebookPath(id) {
  return id.startsWith("notebooks/") ? id : `notebooks/${id}`;
}

function uploadUrl(notebookId, displayName) {
  return (
    `${API_BASE}/upload/v1/${notebookPath(notebookId)}/sources:upload` +
    `?uploadType=media&source.displayName=${encodeURIComponent(displayName)}`
  );
}

function notebooksPageUrl(pageToken) {
  let u = `${API_BASE}/v1/notebooks?pageSize=100`;
  if (pageToken) u += `&pageToken=${encodeURIComponent(pageToken)}`;
  return u;
}

async function listAllNotebooks(fetchPage) {
  const all = [];
  let token = null;
  do {
    const body = await fetchPage(token);
    all.push(...((body && body.notebooks) || []));
    token = (body && body.nextPageToken) || null;
  } while (token);
  return all;
}

function pad2(n) {
  return String(n).padStart(2, "0");
}

function defaultSourceName(date, path) {
  const file = path.split("/").pop().replace(/\.[^.]+$/, "").replace(/^\d{8}-\d{6}-/, "");
  const d = `${date.getFullYear()}-${pad2(date.getMonth() + 1)}-${pad2(date.getDate())}`;
  return `${d} ${pad2(date.getHours())}:${pad2(date.getMinutes())} ${file}`;
}

function inboxFileName(date, path) {
  const base = path.split("/").pop().replace(/[\/:*?"<>|#%&]/g, "_");
  const ts =
    `${date.getFullYear()}${pad2(date.getMonth() + 1)}${pad2(date.getDate())}-` +
    `${pad2(date.getHours())}${pad2(date.getMinutes())}${pad2(date.getSeconds())}`;
  return `${ts}-${base}`;
}

function handoffUrl(runUrl, inboxName) {
  return `${runUrl}${runUrl.includes("?") ? "&" : "?"}inbox=${encodeURIComponent(inboxName)}`;
}

function inboxNameFromParams(params) {
  const name = params && params.inbox;
  if (!name || name.includes("/") || name.includes("\\") || name.startsWith(".")) return null;
  return name;
}

function pendingInboxFiles(names) {
  return names
    .map((n) => (/^\..+\.icloud$/.test(n) ? n.slice(1, -".icloud".length) : n))
    .filter((n) => /^\d{8}-\d{6}-/.test(n))
    .sort()
    .reverse();
}

function pendingLabel(name) {
  const m = name.match(/^\d{4}(\d{2})(\d{2})-(\d{2})(\d{2})\d{2}-(.+)$/);
  return m ? `${m[1]}/${m[2]} ${m[3]}:${m[4]} ${m[5]}` : name;
}

function errorMessage(status, json, raw) {
  let msg = raw || "";
  if (json && json.error) {
    msg = typeof json.error === "string" ? json.error : json.error.message || JSON.stringify(json.error);
  }
  return `HTTP ${status}: ${msg}`;
}

function isReauthError(json) {
  return !!json && ["invalid_grant", "invalid_client", "unauthorized_client"].includes(json.error);
}

function shouldHandOff(bytes) {
  return bytes > EXTENSION_MAX_BYTES;
}

function checkSize(bytes) {
  if (bytes > MAX_UPLOAD_BYTES) {
    throw new Error(
      `ファイルが大きすぎます（${(bytes / 1048576).toFixed(1)} MiB）。上限は 200 MiB です。ボイスメモの音質を「圧縮」にしてください。`
    );
  }
}

if (typeof module !== "undefined" && module.exports) {
  module.exports = {
    fileUrlToPath, validateConfig, tokenRequestBody, uploadUrl, notebooksPageUrl,
    listAllNotebooks, defaultSourceName, errorMessage, isReauthError, checkSize,
    inboxFileName, handoffUrl, inboxNameFromParams, pendingInboxFiles, pendingLabel, shouldHandOff, notebookWebUrl,
  };
}

// ---------- Scriptable 実行部（実機で確認） ----------

async function send(url, { method = "GET", headers = {}, body, timeout = 60 } = {}) {
  const req = new Request(url);
  req.method = method;
  req.headers = headers;
  if (body !== undefined) req.body = body;
  req.timeoutInterval = timeout;
  const raw = await req.loadString();
  const status = (req.response && req.response.statusCode) || 0;
  let json = null;
  try { json = JSON.parse(raw); } catch (e) { /* JSON 以外の応答 */ }
  return { status, json, raw };
}

async function loadConfig() {
  const fm = FileManager.iCloud();
  const path = fm.joinPath(fm.documentsDirectory(), CONFIG_NAME);
  if (!fm.fileExists(path)) {
    throw new Error(`設定ファイルがありません。iCloud Drive/Scriptable/${CONFIG_NAME} に置いてください。`);
  }
  await fm.downloadFileFromiCloud(path);
  return validateConfig(JSON.parse(fm.readString(path)));
}

async function getAccessToken(config) {
  const r = await send(TOKEN_URL, {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: tokenRequestBody(config),
  });
  if (r.status === 200 && r.json && r.json.access_token) return r.json.access_token;
  if (isReauthError(r.json)) {
    throw new Error("ログイン用の鍵が無効です（7日で失効した可能性）。PC で auth を再実行し、設定ファイルを置き直してください。");
  }
  throw new Error(`トークン取得に失敗しました。${errorMessage(r.status, r.json, r.raw)}`);
}

function inboxDir() {
  const fm = FileManager.iCloud();
  const dir = fm.joinPath(fm.documentsDirectory(), INBOX_DIR);
  if (!fm.fileExists(dir)) fm.createDirectory(dir, true);
  return dir;
}

// 共有メニュー（拡張機能）内: 録音をコピーして Scriptable アプリに引き継ぐ
async function handOff(sharedPath) {
  const fm = FileManager.iCloud();
  const name = inboxFileName(new Date(), sharedPath);
  fm.copy(sharedPath, fm.joinPath(inboxDir(), name));
  const url = handoffUrl(URLScheme.forRunningScript(), name);

  const n = new Notification();
  n.title = "Voice2Notebook";
  n.body = "タップして Scriptable で続行（ノートブックを選んで送信）";
  n.openURL = url;
  await n.schedule();

  // 共有メニュー内からはアプリを開けない（iOS の制限、実機で確認）ため案内だけ出す
  await showMessage(
    "録音を受け取りました",
    "続きは Scriptable アプリで行います。届いた通知をタップするか、Scriptable を開いて Voice2Notebook を実行してください。"
  );
}

async function choosePending(fm, dir) {
  const pending = pendingInboxFiles(fm.listContents(dir));
  if (!pending.length) return null;
  const a = new Alert();
  a.title = "受け取った録音があります";
  a.message = "送る録音を選んでください。";
  for (const name of pending) a.addAction(pendingLabel(name));
  a.addAction("別のファイルを選ぶ");
  a.addDestructiveAction(`受け取り分をすべて削除（${pending.length}件）`);
  a.addCancelAction("キャンセル");
  const i = await a.presentSheet();
  if (i < 0) throw new Error("キャンセルしました。");
  if (i < pending.length) return pending[i];
  if (i === pending.length + 1) {
    for (const name of pending) {
      const p = fm.joinPath(dir, name);
      if (fm.fileExists(p)) fm.remove(p);
    }
    throw new Error(`受け取った録音 ${pending.length} 件を削除しました。`);
  }
  return null;
}

// 送る録音のパスと、送信後に消すべき受け渡し用ファイルかどうか
async function pickFile() {
  const ifm = FileManager.iCloud();
  const noShare = !(args.fileURLs && args.fileURLs.length);
  let inbox = inboxNameFromParams(args.queryParameters);
  if (!inbox && noShare) inbox = await choosePending(ifm, inboxDir());
  if (inbox) {
    const fm = ifm;
    const path = fm.joinPath(inboxDir(), inbox);
    if (!fm.fileExists(path)) throw new Error("受け取った録音が見つかりません。もう一度共有してください。");
    await fm.downloadFileFromiCloud(path);
    return { path, fm, cleanup: true };
  }
  if (args.fileURLs && args.fileURLs.length) {
    return { path: fileUrlToPath(args.fileURLs[0]), fm: FileManager.local(), cleanup: false };
  }
  const picked = await DocumentPicker.open(["public.audio"]);
  if (!picked || !picked.length) throw new Error("ファイルが選ばれませんでした。");
  return { path: picked[0], fm: FileManager.local(), cleanup: false };
}

async function chooseNotebook(notebooks) {
  const a = new Alert();
  a.title = "送り先のノートブック";
  a.addAction(NEW_NOTEBOOK);
  for (const nb of notebooks) a.addAction(nb.displayName || "(名前なし)");
  a.addCancelAction("キャンセル");
  const i = await a.presentSheet();
  if (i < 0) return null;
  if (i === 0) return { create: true };
  return notebooks[i - 1];
}

async function askText(title, placeholder, initial) {
  const a = new Alert();
  a.title = title;
  a.addTextField(placeholder, initial || "");
  a.addAction("OK");
  a.addCancelAction("キャンセル");
  if ((await a.presentAlert()) < 0) return null;
  return a.textFieldValue(0).trim() || null;
}

async function showMessage(title, message) {
  const a = new Alert();
  a.title = title;
  a.message = message;
  a.addAction("OK");
  await a.presentAlert();
}

async function main() {
  if (config.runsInActionExtension && args.fileURLs && args.fileURLs.length) {
    const shared = fileUrlToPath(args.fileURLs[0]);
    // 大きい録音は共有メニュー内のメモリ不足を避けてアプリに引き継ぐ。小さければこのまま送る
    if (shouldHandOff(FileManager.local().fileSize(shared) * 1024)) {
      await handOff(shared);
      return;
    }
  }
  const { path, fm, cleanup } = await pickFile();
  checkSize(fm.fileSize(path) * 1024); // fileSize は KB 単位

  const settings = await loadConfig();
  const token = await getAccessToken(settings);
  const headers = { Authorization: `Bearer ${token}`, "x-goog-user-project": settings.project_id };

  const notebooks = await listAllNotebooks(async (pageToken) => {
    const r = await send(notebooksPageUrl(pageToken), { headers });
    if (r.status !== 200) throw new Error(`ノートブック一覧を取得できませんでした。${errorMessage(r.status, r.json, r.raw)}`);
    return r.json;
  });

  let target = await chooseNotebook(notebooks);
  if (!target) return;
  if (target.create) {
    const name = await askText("新しいノートブックの名前", "ノートブック名");
    if (!name) return;
    const r = await send(`${API_BASE}/v1/notebooks`, {
      method: "POST",
      headers: { ...headers, "Content-Type": "application/json" },
      body: JSON.stringify({ display_name: name }),
    });
    if (!(r.json && r.json.name)) throw new Error(`ノートブックを作成できませんでした。${errorMessage(r.status, r.json, r.raw)}`);
    target = { name: r.json.name, displayName: r.json.displayName || name };
  }

  const created = fm.creationDate(path) || new Date();
  const sourceName = await askText("ソース名", "ソース名", defaultSourceName(created, path));
  if (!sourceName) return;

  const r = await send(uploadUrl(target.name, sourceName), {
    method: "POST",
    headers: { ...headers, "Content-Type": UPLOAD_MIME },
    body: Data.fromFile(path),
    timeout: 900,
  });
  if (!(r.json && r.json.source)) throw new Error(`アップロードに失敗しました。${errorMessage(r.status, r.json, r.raw)}`);

  if (cleanup) fm.remove(path);

  const pageUrl = notebookWebUrl(target.name);
  if (PROMPT) Pasteboard.copy(PROMPT);
  const promptNote = PROMPT ? "プロンプトをコピーしました。文字起こしが終わったら（数分）チャット欄に貼り付けてください。" : "";

  const n = new Notification();
  n.title = "アップロード完了";
  n.body = `文字起こし処理中: ${target.displayName}（タップで開く）`;
  n.openURL = pageUrl;
  // 共有メニュー表示中に届くとバナーが出ず通知センターに入るだけなので、閉じた後に届くよう遅らせる
  if (config.runsInActionExtension) n.setTriggerDate(new Date(Date.now() + 5000));
  await n.schedule();

  const a = new Alert();
  a.title = "アップロード完了";
  a.message = `「${sourceName}」を「${target.displayName}」に追加しました。${promptNote}`;
  if (config.runsInActionExtension) {
    // 共有メニュー内からは他のアプリを開けないため、通知から開いてもらう
    a.message += "\nノートブックは完了通知をタップすると開きます。";
    a.addAction("OK");
    await a.presentAlert();
  } else {
    a.addAction("ノートブックを開く");
    a.addCancelAction("閉じる");
    if ((await a.presentAlert()) === 0) Safari.open(pageUrl);
  }
}

if (typeof Script !== "undefined") {
  (async () => {
    try {
      await main();
    } catch (e) {
      await showMessage("Voice2Notebook エラー", String((e && e.message) || e));
    }
    Script.complete();
  })();
}
