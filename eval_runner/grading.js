// JavaScript RegExp semantics, as used by Claude Code's eval runner.
// stdin/stdout are JSON; Python never approximates JS patterns with re.
const fs = require('node:fs');
const {grader: g, evidence: e} = JSON.parse(fs.readFileSync(0, 'utf8'));

// `**/` is any directories or none, `**` and `*` any text (`*` within a
// segment), `?` one character, as Claude Code's file_exists grader reads it.
function globSource(path) {
  const special = new Set('.+^${}()|[]\\');
  let source = '^';
  for (let i = 0; i < path.length; i++) {
    const c = path.charAt(i);
    if (c === '*') {
      if (path.charAt(i + 1) === '*') {
        if (path.charAt(i + 2) === '/') { source += '(?:.*/)?'; i += 2; }
        else { source += '.*'; i++; }
      } else source += '[^/]*';
    } else if (c === '?') source += '.';
    else if (special.has(c)) source += '\\' + c;
    else source += c;
  }
  return source + '$';
}
try {
  let passed, count;
  if (g.type === 'regex') {
    const flags = g.flags || '';
    const found = new RegExp(g.pattern, flags).test(e.text);
    count = (e.text.match(new RegExp(g.pattern, flags.includes('g') ? flags : flags + 'g')) || []).length;
    if (g.match === 'contains' || g.match === undefined) passed = found;
    else if (g.match === 'not_contains') passed = !found;
    else if (/^count:\d+$/.test(g.match)) passed = count === Number(g.match.slice(6));
    else throw Error('unsupported match mode: ' + g.match);
  } else if (g.type === 'tool_used') {
    count = e.calls.filter(c => c.name === g.tool && (!g.input_match || new RegExp(g.input_match).test(c.inputText))).length;
    passed = count >= (g.min ?? 1) && count <= (g.max ?? Infinity);
  } else if (g.type === 'file_exists') {
    // Claude Code's evaluator: the glob, anchored, against each path the run
    // left newly present (its cwdDiff), one per line, trimmed.
    const glob = new RegExp(globSource(g.path));
    count = e.text.split('\n').filter(line => line.trim() && glob.test(line.trim())).length;
    passed = (count > 0) === (g.exists ?? true);
  } else throw Error('unsupported grader type: ' + g.type);
  process.stdout.write(JSON.stringify({passed, count}));
} catch (error) {
  process.stdout.write(JSON.stringify({unavailable: error.message}));
}
