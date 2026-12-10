// Marks a keyword Used (or back to New) by committing keywords.csv through the GitHub API.
// The token arrives in the x-github-token header from the dashboard and is never stored here.

const OWNER = process.env.GH_OWNER || "praptidas-boop";
const REPO = process.env.GH_REPO || "keywords";
const PATH = process.env.GH_PATH || "keywords.csv";
const BRANCH = process.env.GH_BRANCH || "main";

const COLS = ["keyword","status","score","source","date_added","date_used",
              "times_used","times_recycled","notes"];

function parseCSV(text){
  const rows = []; let row = [], f = "", q = false;
  for (let i = 0; i < text.length; i++){
    const c = text[i];
    if (q){
      if (c === '"' && text[i+1] === '"'){ f += '"'; i++; }
      else if (c === '"'){ q = false; }
      else f += c;
    } else if (c === '"'){ q = true; }
    else if (c === ','){ row.push(f); f = ""; }
    else if (c === '\n'){ row.push(f); rows.push(row); row = []; f = ""; }
    else if (c !== '\r'){ f += c; }
  }
  if (f.length || row.length){ row.push(f); rows.push(row); }
  const head = (rows.shift() || []).map(h => h.trim());
  return rows.filter(r => r.length && r[0]).map(r => {
    const o = {}; head.forEach((h, i) => o[h] = (r[i] || "").trim()); return o;
  });
}

function toCSV(rows){
  const esc = v => {
    const s = String(v == null ? "" : v);
    return /[",\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s;
  };
  return [COLS.join(",")]
    .concat(rows.map(r => COLS.map(c => esc(r[c])).join(",")))
    .join("\n") + "\n";
}

async function gh(token, path, init){
  const ctl = new AbortController();
  const timer = setTimeout(() => ctl.abort(), 20000);
  try {
    return await fetch("https://api.github.com" + path, {
      ...init,
      signal: ctl.signal,
      headers: {
        Authorization: "Bearer " + token,
        Accept: "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "ditto-keyword-dashboard",
        ...(init && init.headers),
      },
    });
  } finally {
    clearTimeout(timer);
  }
}

module.exports = async (req, res) => {
  if (req.method !== "POST") return res.status(405).json({ error: "POST only" });

  // The caller must supply the token. There is deliberately no server-side fallback: this page is
  // public, so a shared token here would let anyone who finds the URL edit the keyword list.
  const token = req.headers["x-github-token"];
  if (!token) return res.status(401).json({ error: "no_token" });

  const body = req.body || {};

  // "check" only confirms the token works and can write; it changes nothing.
  if (body.check){
    try {
      const u = await gh(token, "/user");
      if (u.status === 401) return res.status(200).json({ ok: false, reason: "GitHub rejected this token (401). It may be revoked, expired, or cut off when it was pasted." });
      if (!u.ok) return res.status(200).json({ ok: false, reason: "GitHub returned " + u.status + " while checking the token." });
      const me = await u.json();
      const rp = await gh(token, `/repos/${OWNER}/${REPO}`);
      if (!rp.ok) return res.status(200).json({ ok: false, reason: "Token is valid as " + me.login + " but can't reach " + OWNER + "/" + REPO + " (" + rp.status + ")." });
      const repo = await rp.json();
      if (!(repo.permissions && repo.permissions.push)) return res.status(200).json({ ok: false, reason: "Signed in as " + me.login + ", but that token is read-only on this repo. Set Contents to Read and write." });
      return res.status(200).json({ ok: true, login: me.login });
    } catch (e) {
      return res.status(200).json({ ok: false, reason: "The site could not reach GitHub: " + String(e).slice(0, 160) });
    }
  }

  const keyword = String(body.keyword || "").trim();
  const want = body.status === "New" ? "New" : "Used";
  if (!keyword) return res.status(400).json({ error: "keyword required" });

  const api = `/repos/${OWNER}/${REPO}/contents/${PATH}`;
  try {
    const got = await gh(token, api + "?ref=" + BRANCH);
    if (got.status === 401) return res.status(401).json({ error: "no_token" });
    if (!got.ok) return res.status(got.status).json({ error: "github_read_failed", status: got.status });
    const meta = await got.json();
    const text = Buffer.from(meta.content, "base64").toString("utf8");

    const rows = parseCSV(text);
    const row = rows.find(r => r.keyword.trim().toLowerCase() === keyword.toLowerCase());
    if (!row) return res.status(404).json({ error: "keyword_not_found", keyword });

    const today = new Date().toISOString().slice(0, 10);
    if (want === "Used"){
      row.status = "Used";
      row.date_used = today;
      row.times_used = String((parseInt(row.times_used, 10) || 0) + 1);
    } else {
      row.status = "New";
    }

    const put = await gh(token, api, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        message: `${want === "Used" ? "used" : "reopened"}: ${row.keyword}`,
        content: Buffer.from(toCSV(rows), "utf8").toString("base64"),
        sha: meta.sha,
        branch: BRANCH,
      }),
    });
    if (!put.ok){
      const err = await put.text();
      return res.status(put.status).json({ error: "github_write_failed", detail: err.slice(0, 300) });
    }
    return res.status(200).json({ ok: true, row });
  } catch (e) {
    return res.status(502).json({ error: "exception", detail: String(e).slice(0, 300) });
  }
};
