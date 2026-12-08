// Browser / Node version of injguard/normalize.py and injguard/guard.py.
// tests/test_js_parity.py checks that it gives the same verdicts as the Python code.
(function (root) {
  "use strict";
  const INVISIBLE = /[\u00ad\u034f\u061c\u115f\u1160\u17b4\u17b5\u180b-\u180e\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufe00-\ufe0f\ufeff]/g;
  const ACCENTS = /[\u0300-\u036f]/g;
  const SPACES = /[\t\u000b\u000c\r\u0085\u2028\u2029\u1680]/g;
  const zip = (a, b) => Object.fromEntries([...a].map((c, i) => [c, b[i]]));
  const HOMOGLYPHS = zip("аеорсухіјѕԁһкмтвнοαερντικυ", "aeopcyxijsdhkmtbhoaepvtiku");
  const LEET = zip("013457@$", "oieastas");
  const SPACED = /(?<![^ \n])(?:[^ \n] {1,3}){7,}[^ \n](?![^ \n])/gu;
  const DASHED = /(?<![a-z0-9])[a-z]([.\-_*])[a-z](?:\1[a-z]){2,}(?![a-z0-9])/g;
  const B64 = /[A-Za-z0-9+/]{24,}={0,2}/g;
  const WORD = /[^ \n]+/g;
  const TOKEN = /[a-z0-9]+/g;
  const swap = (w, map) => [...w].map(c => map[c] || c).join("");

  function clean(text) {
    let t = text.replace(INVISIBLE, "").normalize("NFKD").replace(ACCENTS, "").replace(SPACES, " ").toLowerCase();
    t = t.replace(WORD, w => /[a-z]/.test(w) && [...w].some(c => c in HOMOGLYPHS) ? swap(w, HOMOGLYPHS) : w);
    t = t.replace(SPACED, m => m.replace(/ +/g, g => (g.length === 1 ? "" : " ")));
    t = t.replace(DASHED, (m, sep) => m.split(sep).join(""));
    return t.replace(/[‘’]/g, "'").replace(/ +/g, " ");
  }
  const unleet = t => t.replace(WORD, w =>
    /[a-z]/.test(w) && /[013457@$]/.test(w) && !w.includes("://") && !/@[a-z0-9-]+\./.test(w) ? swap(w, LEET) : w);

  function decodeBase64(text) {
    const out = [];
    for (const m of text.match(B64) || []) {
      let blob = m.replace(/=+$/, "");
      if (blob.length % 4 === 1) blob = blob.slice(0, -1);
      const raw = atob(blob + "=".repeat((4 - (blob.length % 4)) % 4));
      if (raw && /^[\x20-\x7e\n]+$/.test(raw) && raw.includes(" ")) out.push(raw);
    }
    return out;
  }
  function windows(cleaned) {
    const s = cleaned.split(/\n+|(?<=[.!?]) /).filter(p => /[a-z0-9]/.test(p)).map(p => p.replace(/^ +| +$/g, ""));
    return s.concat(s.slice(1).map((b, i) => s[i] + " " + b));
  }
  function views(text) {
    const base = clean(text), out = [["text", base]], leet = unleet(base);
    if (leet !== base) out.push(["leetspeak", leet]);
    for (const d of decodeBase64(text.replace(INVISIBLE, ""))) out.push(["base64", clean(d)]);
    return out;
  }

  class InjectionGuard {
    constructor(rules, model) {
      this.rules = rules.map(r => ({ ...r, re: new RegExp(r.pattern) }));
      this.features = new Map(Object.entries(model.features));
      this.intercept = model.intercept;
      this.threshold = model.threshold;
    }
    probability(window) {
      const tok = window.match(TOKEN) || [], counts = new Map();
      for (const g of tok.concat(tok.slice(1).map((b, i) => tok[i] + " " + b)))
        if (this.features.has(g)) counts.set(g, (counts.get(g) || 0) + 1);
      let dot = 0, norm = 0;
      for (const [g, n] of counts) {
        const [idf, coef] = this.features.get(g), x = (1 + Math.log(n)) * idf;
        dot += x * coef; norm += x * x;
      }
      return 1 / (1 + Math.exp(-(this.intercept + (norm ? dot / Math.sqrt(norm) : 0))));
    }
    scan(text) {
      let rule = { score: 0, w: "", view: "text", hits: [] }, prob = { p: 0, w: "", view: "text" };
      for (const [view, cleaned] of views(text))
        for (const w of windows(cleaned)) {
          const hits = this.rules.filter(r => r.re.test(w)), score = hits.reduce((a, r) => a + r.weight, 0);
          if (score > rule.score) rule = { score, w, view, hits };
          const p = this.probability(w);
          if (p > prob.p) prob = { p, w, view };
        }
      const byRule = rule.score >= 1, byClf = prob.p >= this.threshold, src = byRule ? rule : prob;
      const reasons = byRule ? rule.hits.map(h => h.why) : [];
      if (byClf) reasons.push(`wording resembles known injections (probability ${prob.p.toFixed(2)})`);
      return { flagged: byRule || byClf, rule_score: rule.score, probability: prob.p, reasons, evidence: src.w, view: src.view };
    }
  }
  root.InjectionGuard = InjectionGuard;
  if (typeof module !== "undefined") module.exports = { InjectionGuard };
})(typeof window !== "undefined" ? window : globalThis);
