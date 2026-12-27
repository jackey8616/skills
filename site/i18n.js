// The dashboard's words, in each language it offers: English, the default,
// and Traditional Chinese. What the database holds (skill, case, grader and
// model names, a grader's description, CLI versions) is shown as stored, in
// every language. A string that takes figures is a function of them.
//
// In Chinese, the terms the repo's docs use for the benchmark (skill, case,
// grader, outcome check, benchmark run, token) are kept as written there.
"use strict";

const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November",
  "December"];

const STRINGS = {
  en: {
    "lang.name": "English",
    "lang.label": "Language",
    "page.title": "Skills eval benchmark",
    "page.lede": "Each benchmark run measures one model on the skills' cases two ways: the complete rate, how often it " +
      "reaches a task's outcome with the skill loaded and with no skill loaded, and the gap between the two, and the " +
      "follow rate, how well it follows a skill's instructions with the skill loaded.",
    "page.readFrom": "Read from {db} in the browser. Source: {repo}.",
    "status.loading": "No data yet.",
    "status.none": "No data yet: no benchmark run is recorded.",
    "status.count": (n) => `${n} benchmark run${n === 1 ? " is" : "s are"} recorded.`,
    "status.missing": (names) => ` The database has no ${names.join(", no ")} table${names.length === 1 ? "" : "s"}, ` +
      "so the figures it would hold aren't shown.",
    "status.error": (m) => `Couldn't load the database: ${m}`,

    "partial": "partial",
    "partial.title": "A partial benchmark run: a run errored, or a case is short of its runs",
    "dur.s": (s) => `${s} s`,
    "dur.min": (m, s) => `${m} min ${s} s`,
    "notRun": "not run",

    "rate.complete": "Complete rate",
    "rate.follow": "Follow rate",
    "rate.complete-without": "Complete rate without the skill",
    "rate.complete-with": "Complete rate with the skill",
    "lede.complete": "Runs that reached the case's outcome, of the runs that didn't error, on each side: with the skill, " +
      "sent the prompt a user of the skill types, and without it, sent the same request in plain words with no skill " +
      "loaded; and the gap, with minus without, in percentage points. A skill's gap is the mean of the gaps of its " +
      "cases that aren't controls, each case weighted alike, over those with a run that didn't error on both sides, and " +
      "says how many of them those were; with none, it has no gap. Only cases with an outcome check have one. A " +
      "benchmark run recorded before the sides were measured ran without the skill alone: its with-skill side and gap " +
      "are not measured.",
    "side.with": "With the skill",
    "side.without": "Without the skill",
    "column.with": "Skill",
    "column.without": "No skill",
    "notMeasured": "not measured",
    "gap.pp": (n) => `${n} pp`,
    "gap.upTitle": "Higher with the skill",
    "gap.downTitle": "Lower with the skill",
    "gap.evenTitle": "The same with the skill and without, to the nearest point",
    "gap.errors": "errors",
    "gap.errorsTitle": "A side has runs that errored, left out of its rate",
    "gap.noRate": "No case has a run that didn't error on both sides",
    "gap.shared": (s, n) => `over ${s} of ${n} cases`,
    "cell.runs": (n) => `${n} run${n === 1 ? "" : "s"}`,
    "cell.errors": (n) => `${n} error${n === 1 ? "" : "s"}`,
    "summary.perModel": "Per model",
    "summary.comparable": (s, n) => `${s}/${n} comparable cases`,
    "summary.runs": (w, wo) => `${w} run${w === 1 ? "" : "s"} with skill, ${wo} without`,
    "summary.runsWith": (w) => `${w} run${w === 1 ? "" : "s"} with skill`,
    "summary.runsWithout": (wo) => `${wo} run${wo === 1 ? "" : "s"} without skill`,
    "summary.errors": (n) => `${n} error${n === 1 ? "" : "s"}`,
    "date.day": (y, m, d) => `${MONTHS[m - 1]} ${d}, ${y}`,
    "date.range": (a, b) => (a[0] !== b[0] ? `${MONTHS[a[1] - 1]} ${a[2]}, ${a[0]} – ${MONTHS[b[1] - 1]} ${b[2]}, ${b[0]}`
      : a[1] !== b[1] ? `${MONTHS[a[1] - 1]} ${a[2]} – ${MONTHS[b[1] - 1]} ${b[2]}, ${a[0]}` : `${MONTHS[a[1] - 1]} ${a[2]}–${b[2]}, ${a[0]}`),
    "lede.follow": "The mean score of the case's graders, and runs that passed every grader, of the runs that " +
      "didn't error. Open a case for its graders.",
    "follow.score": "score",
    "follow.sub": (rate, passes, runs, errors) => `${rate} passed every grader: ${passes} passed / ${runs} runs · ${errors} errored`,
    "table.skillAndCase": "Skill and case",
    "table.runIdCli": "Run ID · CLI version",
    "table.runId": (id, cli) => `#${id} · ${cli}`,
    "table.allCases": "All cases",
    "table.controls": "Controls",
    "chip.control": "control",
    "control.falseAlarms": (n, of) => `${n} of ${of} false alarm${of === 1 ? "" : "s"}`,
    "table.none": "None recorded.",
    "section.at": (title, commit) => `${title} @ ${commit}`,
    "version.label": "Skills version",
    "version.legacy": (sha) => `Legacy commit ${sha}`,
    "version.full": "Full version ID",
    "version.option": (sha, day, n) => `${sha} · ${day} · ${n} benchmark run${n === 1 ? "" : "s"}`,
    "notShown.complete": "Not applicable: none of this skill's cases has an outcome check.",
    "notShown.follow": "No follow rate is recorded for this skill.",

    "stat.outcomeCounts": "Outcome counts",
    "stat.runs": "Runs",
    "stat.reached": "Reached",
    "stat.missed": "Missed",
    "stat.errored": "Errored",
    "stat.resources": "Resources per run",
    "stat.time": "Time per run",
    "stat.inputTokens": "Input tokens",
    "stat.outputTokens": "Output tokens",
    "stat.cachedShare": "Cached input · % of input",
    "stat.over": (n, of) => `over ${n} of ${of} runs`,
    "tokens.k": (n) => `${n}k`,
    "tokens.M": (n) => `${n}M`,
    "stat.perRun": "Per run",
    "stat.perRunValue": (inTok, outTok, dur) => `In ${inTok} · Out ${outTok} · ${dur}`,
    "stat.reportedBy": (usage, timed) => `tokens over ${usage} runs, time over ${timed}`,
    "stat.cache": "Cached input",
    "stat.cacheValue": (p) => `${p} of input tokens`,
    "stat.cost": "In all",
    "stat.costTokens": (inTok, cached, outTok) => `In ${inTok} (${cached} cached) · Out ${outTok}`,
    "stat.costTime": (dur, runs) => `${dur} over ${runs} runs`,

    "grader.none": "No grader recorded.",
    "grader.type": (type) => `type ${type}`,
    "grader.weight": (w) => `weight ${w}`,
    "grader.passed": (passes, runs) => `${passes}/${runs} passed`,
    "grader.details": "Details",
    "dialog.file": (commit) => `View the grader file at ${commit} ↗`,
    "dialog.close": "Close",

    "skills.title": "Skills",
    "skills.note": "Each skill's rates by skills version, oldest first, a line per model through its latest run at each; " +
      "a hollow point is a partial run. A card shows only when a benchmark run at the skills version chosen below measured its skill. " +
      "Choose a card to show its cases below.",
    "chart.label": (desc) => `By skills version, a line per model. ${desc}`,
    "chart.partial": "partial",
    "tip.reached": "reached",
    "tip.passed": "passed every grader",
    "tip.counts": (count, what, of, errors) => `${count} ${what} / ${of} runs scored · ${errors} errored`,

    "runs.title": "Benchmark runs",
    "runs.started": "Started",
    "runs.model": "Model",
    "runs.commit": "Source commit",
    "runs.cli": "CLI",
    "runs.judge": "Judge",
    "runs.through": (t) => `through ${t}`,
    "runs.perCase": "Runs per case",
    "runs.complete": (n) => `${n} complete`,
    "runs.follow": (n) => `${n} follow`,
    "runs.input": "Input",
    "runs.cached": (t) => `${t} cached`,
    "runs.output": "Output",
    "runs.time": "Time",
    "runs.concurrency": (n) => `${n} run${Number(n) === 1 ? "" : "s"} at once`,

    "partialReport.title": "Partial report",
    "partialReport.note": "What went short in each partial run shown above: the cases whose runs errored or fell short " +
      "of its runs per case, and those another run at the same skills version has and it lacks. Why a run errored isn't " +
      "recorded: the database keeps no run's output.",
    "partialReport.unexplained": "None of its cases explains it: the reason isn't recorded. The cases may have " +
      "changed while it ran.",
    "partialReport.missing": "not in this run",
    "partialReport.runs": (n, of) => `${n} of ${of}`,
    "partialReport.col.short": "Cases short",
    "partialReport.col.rate": "Rate",
    "partialReport.col.skill": "Skill",
    "partialReport.col.case": "Case",
    "partialReport.col.runs": "Runs",
    "partialReport.col.errored": "Errored",
    "partialReport.col.tokens": "Tokens reported",

    "version.pair": (skills, suites) => `${skills} · ${suites}`,
    "runs.suites": "Suites",

    "suites.title": "Suites",
    "suites.note": "Each suite, a set of skills used one after another, by suites version, the pair of the skills and " +
      "suites trees a benchmark run was recorded at, oldest first: a line per model through its latest run at each, " +
      "with the whole set loaded and without any skill; a hollow point is a run with a suite case short. A set's " +
      "result stands for no skill in it, so the skills above leave it out. Choose a card to show its cases below.",
    "suite.chart.label": (desc) => `By suites version, a line per model. ${desc}`,
    "suite.rate.with": "Complete rate with the whole set",
    "suite.rate.without": "Complete rate without any skill",
    "suite.rate.title": "Suite complete rate",
    "suite.lede": "Runs that reached the case's outcome, of the runs that didn't error, on each side: with the whole set " +
      "of skills loaded, sent the turns a user of the set types, and without any skill, sent the same request in plain " +
      "words; and the gap, with minus without, in percentage points, a suite's the mean of its cases' that aren't " +
      "controls. A suite has no follow rate.",
    "suite.column.with": "Set",
    "suite.column.without": "No skill",
    "suite.table.suiteAndCase": "Suite and case",
    "suite.version.label": "Suites version",
    "suite.partialReport.title": "Suite partial report",
    "suite.partialReport.note": "What went short in each run shown in the suite area whose suite cases fell short: the " +
      "suite cases whose runs errored or fell short of its runs per case, and those another run at the same suites " +
      "version has and it lacks. A shortfall here leaves the skill report's runs whole.",
    "suite.partialReport.col.skill": "Suite",
  },

  "zh-TW": {
    "lang.name": "繁體中文",
    "lang.label": "語言",
    "page.title": "Skills 評測 benchmark",
    "page.lede": "每次 benchmark run 用兩種方式測量一個模型在各 skill 的 case 上的表現：完成率，是載入 skill 與不載入 skill 時" +
      "各自達成任務結果的比例，以及兩者的差距；遵循率，是載入 skill 時遵循其指示的程度。",
    "page.readFrom": "在瀏覽器中讀取 {db}。原始碼：{repo}。",
    "status.loading": "尚無資料。",
    "status.none": "尚無資料：沒有記錄任何 benchmark run。",
    "status.count": (n) => `已記錄 ${n} 次 benchmark run。`,
    "status.missing": (names) => `資料庫缺少 ${names.join("、")} 資料表，因此不顯示其中的數據。`,
    "status.error": (m) => `無法載入資料庫：${m}`,

    "partial": "不完整",
    "partial.title": "不完整的 benchmark run：有 run 出錯，或有 case 的 run 數不足",
    "dur.s": (s) => `${s} 秒`,
    "dur.min": (m, s) => `${m} 分 ${s} 秒`,
    "notRun": "未執行",

    "rate.complete": "完成率",
    "rate.follow": "遵循率",
    "rate.complete-without": "完成率（不載入 skill）",
    "rate.complete-with": "完成率（載入 skill）",
    "lede.complete": "兩側各自達成 case 結果的 run 占未出錯 run 的比例：載入 skill 時送出 skill 使用者會輸入的提示，" +
      "不載入 skill 時以白話送出同樣的要求；以及差距，載入減不載入，單位為百分點。一個 skill 的差距是其非對照 case 差距的平均，" +
      "每個 case 權重相同，只計其中兩側都有未出錯 run 的 case，並註明是幾個 case 中的幾個；一個都沒有則不算差距。只有具備 outcome check 的 case " +
      "才有完成率。分兩側量測之前記錄的 benchmark run 只跑了不載入 skill 的一側：其載入 skill 的一側與差距顯示為未量測。",
    "side.with": "載入 skill",
    "side.without": "不載入 skill",
    "column.with": "有 skill",
    "column.without": "無 skill",
    "notMeasured": "未量測",
    "gap.pp": (n) => `${n}\u00a0百分點`,
    "gap.upTitle": "載入 skill 時較高",
    "gap.downTitle": "載入 skill 時較低",
    "gap.evenTitle": "載入與不載入 skill 相同，四捨五入到個位百分點",
    "gap.errors": "有出錯",
    "gap.errorsTitle": "有一側的 run 出錯，已排除在該側比率之外",
    "gap.noRate": "沒有一個 case 兩側都有未出錯的 run",
    "gap.shared": (s, n) => `依 ${s}/${n} 個 case`,
    "cell.runs": (n) => `${n}\u00a0次 run`,
    "cell.errors": (n) => `出錯\u00a0${n}`,
    "summary.perModel": "每個模型",
    "summary.comparable": (s, n) => `可比較的 case ${s}/${n}`,
    "summary.runs": (w, wo) => `有 skill ${w}\u00a0次 run、無 skill ${wo}\u00a0次`,
    "summary.runsWith": (w) => `有 skill ${w}\u00a0次 run`,
    "summary.runsWithout": (wo) => `無 skill ${wo}\u00a0次 run`,
    "summary.errors": (n) => `出錯 ${n}\u00a0次`,
    "date.day": (y, m, d) => `${y} 年 ${m} 月 ${d} 日`,
    "date.range": (a, b) => `${a[0]} 年 ${a[1]} 月 ${a[2]} 日至${a[0] !== b[0] ? ` ${b[0]} 年 ${b[1]} 月 ` : a[1] !== b[1] ? ` ${b[1]} 月 ` : " "}${b[2]} 日`,
    "lede.follow": "case 各 grader 的平均分數，以及通過所有 grader 的 run 占未出錯 run 的比例。展開 case 可看各 grader。",
    "follow.score": "分數",
    "follow.sub": (rate, passes, runs, errors) => `${rate} 通過所有 grader：通過\u00a0${passes} / 共\u00a0${runs}\u00a0次 · 出錯\u00a0${errors}`,
    "table.skillAndCase": "Skill 與 case",
    "table.runIdCli": "Run 編號 · CLI 版本",
    "table.runId": (id, cli) => `#${id} · ${cli}`,
    "table.allCases": "所有 case",
    "table.controls": "對照組",
    "chip.control": "對照",
    "control.falseAlarms": (n, of) => `${of}\u00a0次中誤報 ${n}\u00a0次`,
    "table.none": "沒有紀錄。",
    "section.at": (title, commit) => `${title} @ ${commit}`,
    "version.label": "Skills 版本",
    "version.legacy": (sha) => `舊版 commit ${sha}`,
    "version.full": "完整版本識別碼",
    "version.option": (sha, day, n) => `${sha} · ${day} · ${n}\u00a0筆 benchmark run`,
    "notShown.complete": "不適用：這個 skill 沒有任何 case 具備 outcome check。",
    "notShown.follow": "這個 skill 沒有記錄遵循率。",

    "stat.outcomeCounts": "結果次數",
    "stat.runs": "Run 數",
    "stat.reached": "達成",
    "stat.missed": "未達成",
    "stat.errored": "出錯",
    "stat.resources": "每次 run 的資源",
    "stat.time": "每次 run 的時間",
    "stat.inputTokens": "輸入 token",
    "stat.outputTokens": "輸出 token",
    "stat.cachedShare": "快取輸入 · 占輸入的 %",
    "stat.over": (n, of) => `依 ${n}/${of}\u00a0次 run`,
    "tokens.k": (n) => `${n}k`,
    "tokens.M": (n) => `${n}M`,
    "stat.perRun": "每次 run",
    "stat.perRunValue": (inTok, outTok, dur) => `輸入 ${inTok} · 輸出 ${outTok} · ${dur}`,
    "stat.reportedBy": (usage, timed) => `token 依 ${usage} 次 run 平均，時間依 ${timed} 次`,
    "stat.cache": "快取輸入",
    "stat.cacheValue": (p) => `占輸入 token 的 ${p}`,
    "stat.cost": "總計",
    "stat.costTokens": (inTok, cached, outTok) => `輸入 ${inTok}（快取 ${cached}）· 輸出 ${outTok}`,
    "stat.costTime": (dur, runs) => `${runs} 次 run 共 ${dur}`,

    "grader.none": "沒有記錄 grader。",
    "grader.type": (type) => `類型 ${type}`,
    "grader.weight": (w) => `權重 ${w}`,
    "grader.passed": (passes, runs) => `通過 ${passes}/${runs}`,
    "grader.details": "詳情",
    "dialog.file": (commit) => `在 ${commit} 檢視 grader 檔案 ↗`,
    "dialog.close": "關閉",

    "skills.title": "Skills",
    "skills.note": "每個 skill 在各 skills 版本 的比率，由舊到新，每個模型一條線，取它在每個 skills 版本 最新的 run；空心點代表不完整的 run。只有在下方選定的 skills 版本 有 benchmark run 測過的 skill 才會顯示卡片。選一張卡片，下方就會顯示它的 case。",
    "chart.label": (desc) => `依 skills 版本，每個模型一條線。${desc}`,
    "chart.partial": "不完整",
    "tip.reached": "達成",
    "tip.passed": "通過所有 grader",
    "tip.counts": (count, what, of, errors) => `${what}\u00a0${count} / 計分\u00a0${of}\u00a0次 · 出錯\u00a0${errors}`,

    "runs.title": "Benchmark run 紀錄",
    "runs.started": "開始時間",
    "runs.model": "模型",
    "runs.commit": "來源 commit",
    "runs.cli": "CLI",
    "runs.judge": "評審模型",
    "runs.through": (t) => `經由 ${t}`,
    "runs.perCase": "每個 case 的 run 數",
    "runs.complete": (n) => `完成率 ${n} 次`,
    "runs.follow": (n) => `遵循率 ${n} 次`,
    "runs.input": "輸入",
    "runs.cached": (t) => `快取 ${t}`,
    "runs.output": "輸出",
    "runs.time": "時間",
    "runs.concurrency": (n) => `同時 ${n} 次 run`,

    "partialReport.title": "不完整報告",
    "partialReport.note": "上方顯示的每筆不完整 run 缺了什麼：run 出錯或少於每個 case 應跑次數的 case，以及同一個 skills 版本 " +
      "的其他 run 有、這筆卻沒有的 case。run 出錯的原因沒有記錄：資料庫不保存任何 run 的輸出。",
    "partialReport.unexplained": "沒有任何 case 能說明原因：原因沒有記錄，可能是執行期間 case 被改了。",
    "partialReport.missing": "這筆 run 沒有",
    "partialReport.runs": (n, of) => `${n} / ${of}`,
    "partialReport.col.short": "缺的 case",
    "partialReport.col.rate": "比率",
    "partialReport.col.skill": "Skill",
    "partialReport.col.case": "Case",
    "partialReport.col.runs": "Run 數",
    "partialReport.col.errored": "出錯",
    "partialReport.col.tokens": "回報 token 的 run",

    "version.pair": (skills, suites) => `${skills} · ${suites}`,
    "runs.suites": "Suites",

    "suites.title": "Suites",
    "suites.note": "每個 suite 是一組依序使用的 skill，依 suites 版本（benchmark run 記錄時 skills 與 suites 兩棵樹的組合）由舊到新呈現：" +
      "每個模型一條線，取它在每個版本最新的 run，分為載入整組 skill 與不載入任何 skill；空心點代表有 suite case 不足的 run。" +
      "整組的結果不代表其中任何一個 skill，因此上方的 skill 不計入。選一張卡片，下方就會顯示它的 case。",
    "suite.chart.label": (desc) => `依 suites 版本，每個模型一條線。${desc}`,
    "suite.rate.with": "完成率（載入整組 skill）",
    "suite.rate.without": "完成率（不載入任何 skill）",
    "suite.rate.title": "Suite 完成率",
    "suite.lede": "兩側各自達成 case 結果的 run 占未出錯 run 的比例：載入整組 skill 時送出該組使用者會輸入的各輪訊息，" +
      "不載入任何 skill 時以白話送出同樣的要求；以及差距，載入減不載入，單位為百分點，一個 suite 的差距是其非對照 case 差距的平均。" +
      "Suite 沒有遵循率。",
    "suite.column.with": "整組",
    "suite.column.without": "無 skill",
    "suite.table.suiteAndCase": "Suite 與 case",
    "suite.version.label": "Suites 版本",
    "suite.partialReport.title": "Suite 不完整報告",
    "suite.partialReport.note": "suite 區顯示的每筆 suite case 不足的 run 缺了什麼：run 出錯或少於每個 case 應跑次數的 suite case，" +
      "以及同一個 suites 版本的其他 run 有、這筆卻沒有的 case。這裡的不足不會讓 skill 報告中的 run 變成不完整。",
    "suite.partialReport.col.skill": "Suite",
  },
};

const LANGS = Object.keys(STRINGS);
const DEFAULT_LANG = "en";

// The language to show: ?lang= in the address, else the one chosen before,
// else the browser's first that the page offers, else English. Any Chinese
// the browser asks for is shown in Traditional Chinese, the only Chinese here.
function pickLang(query, stored, preferred) {
  const offered = (l) => {
    if (!l) return null;
    if (LANGS.includes(l)) return l;
    if (/^zh\b/i.test(l)) return "zh-TW";
    if (/^en\b/i.test(l)) return "en";
    return null;
  };
  const fromQuery = query ? new URLSearchParams(query).get("lang") : null;
  for (const l of [fromQuery, stored, ...(preferred || [])]) {
    const got = offered(l);
    if (got) return got;
  }
  return DEFAULT_LANG;
}

if (typeof module !== "undefined" && typeof document === "undefined") module.exports = { STRINGS, LANGS, DEFAULT_LANG, pickLang };
else window.I18N = { STRINGS, LANGS, DEFAULT_LANG, pickLang };
