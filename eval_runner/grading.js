// JavaScript RegExp semantics, as used by Claude Code's eval runner.
// stdin/stdout are JSON; Python never approximates JS patterns with re.
const fs = require('node:fs');
const {grader: g, evidence: e} = JSON.parse(fs.readFileSync(0, 'utf8'));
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
  } else throw Error('unsupported grader type: ' + g.type);
  process.stdout.write(JSON.stringify({passed, count}));
} catch (error) {
  process.stdout.write(JSON.stringify({unavailable: error.message}));
}
