// #174: CRAP per function (comp^2 * (1 - cov)^3 + comp, threshold 30) from V8 coverage (NODE_V8_COVERAGE), for the
// files under the given prefixes. Complexity: 1 + decision points (if, for, while, case, catch, ?:, &&, ||, ??) in the
// function's own source, nested functions excluded. Coverage: the share of the function's own bytes not inside a
// zero-count block, merged over every process (best count per block).
//   node "research_notes/E-P2 emulator/crap.mjs" COVERAGE_DIR PREFIX...
import { readdirSync, readFileSync } from 'node:fs';
import { fileURLToPath, pathToFileURL } from 'node:url';

export function complexity(src) {
  const code = src.replace(/\/\/.*$/gm, '').replace(/'(?:\\.|[^'\\])*'|"(?:\\.|[^"\\])*"|`(?:\\.|[^`\\])*`/g, "''")
    .replace(/\/(?![*/])(?:\\.|\[(?:\\.|[^\]\\])*\]|[^/\\\n])+\/[gimsuy]*/g, (m) => (/^\/\s/.test(m) ? m : "''"));
  const n = (re) => (code.match(re) || []).length;
  return 1 + n(/\b(if|for|while|case|catch)\b/g) + n(/&&|\|\||\?\?/g) + n(/[^?.]\?(?![.?])/g);
}

export const crap = (comp, cov) => comp * comp * (1 - cov) ** 3 + comp;

// functions: [{url, functionName, ranges:[{startOffset,endOffset,count}]}] from every process; returns rows per function
export function rows(files, sources) {
  const fns = new Map();
  for (const { url, functionName, ranges } of files) {
    if (!sources.has(url)) continue;
    const key = `${url}:${ranges[0].startOffset}`;
    const prev = fns.get(key);
    if (!prev) { fns.set(key, { url, name: functionName || '(top)', ranges: ranges.map((r) => ({ ...r })) }); continue; }
    for (const [i, r] of ranges.entries()) if (prev.ranges[i]) prev.ranges[i].count = Math.max(prev.ranges[i].count, r.count);
  }
  const list = [...fns.values()];
  return list.map((f) => {
    const [whole, ...blocks] = f.ranges, src = sources.get(f.url);
    const own = Array(whole.endOffset - whole.startOffset).fill(true);
    for (const g of list) {
      const r = g.ranges[0];
      if (g !== f && g.url === f.url && r.startOffset > whole.startOffset && r.endOffset <= whole.endOffset)
        for (let i = r.startOffset; i < r.endOffset; i++) own[i - whole.startOffset] = false;
    }
    let total = 0, missed = 0;
    const zero = (i) => whole.count === 0 || blocks.some((b) => b.count === 0 && i >= b.startOffset && i < b.endOffset);
    let text = '';
    for (let i = whole.startOffset; i < whole.endOffset; i++) {
      if (!own[i - whole.startOffset]) continue;
      total++; text += src[i];
      if (zero(i)) missed++;
    }
    const cov = total ? 1 - missed / total : 1, comp = complexity(text);
    return { file: fileURLToPath(f.url).split('/').slice(-2).join('/'), name: f.name, comp, cov, crap: crap(comp, cov) };
  }).sort((a, b) => b.crap - a.crap);
}

if (import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [dir, ...prefixes] = process.argv.slice(2);
  const all = readdirSync(dir).flatMap((f) => JSON.parse(readFileSync(`${dir}/${f}`, 'utf8')).result)
    .filter((s) => prefixes.some((p) => s.url.startsWith('file://' + p)));
  const sources = new Map(all.map((s) => [s.url, readFileSync(fileURLToPath(s.url), 'utf8')]));
  const out = rows(all.flatMap((s) => s.functions.map((f) => ({ url: s.url, ...f }))), sources);
  for (const r of out) console.log(`${r.crap.toFixed(1).padStart(6)}  comp ${String(r.comp).padStart(2)}  cov ${(100 * r.cov).toFixed(0).padStart(3)}%  ${r.file} ${r.name}`);
  console.log(`functions ${out.length}, over 30: ${out.filter((r) => r.crap > 30).length}`);
}
