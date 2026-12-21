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

// Names in a sentence: "a", "a and b", "a, b and c", with the language's own
// word before the last and mark between the others.
const listed = (names, last, between = ", ") => (names.length < 2 ? names.join("") : `${names.slice(0, -1).join(between)}${last}${names[names.length - 1]}`);

const STRINGS = {
  en: {
    "lang.name": "English",
    "lang.label": "Language",
    "page.title": "Skills eval benchmark",
    "page.lede": "Each model runs the same cases with the skill and without it, to show how much the skill changes " +
      "what it gets done.",
    "page.readFrom": " Read from {db} in the browser. Source: {repo}.",
    "status.none": "No data yet: no benchmark run is recorded.",
    "status.count": (n) => `${n} benchmark run${n === 1 ? " is" : "s are"} recorded.`,
    "status.missing": (names) => ` The database has no ${names.join(", no ")} table${names.length === 1 ? "" : "s"}, ` +
      "so the figures it would hold aren't shown.",
    "status.error": (m) => `Couldn't load the database: ${m}.`,

    "partial": "partial",
    "partial.title": "A partial benchmark run: a run errored, or a case is short of its runs",
    "dur.s": (s) => `${s} s`,
    "dur.min": (m, s) => `${m} min ${s} s`,
    "tokens.k": (n) => `${n}k`,
    "tokens.M": (n) => `${n}M`,
    "date.day": (y, m, d) => `${MONTHS[m - 1]} ${d}, ${y}`,
    "date.short": (y, m, d) => `${MONTHS[m - 1].slice(0, 3)} ${d}`,
    "notRun": "not run",
    "notMeasured": "not measured",

    "version.label": "Skills version",
    "version.legacy": (sha) => `Legacy commit ${sha}`,
    "version.pair": (skills, suites) => `${skills} · ${suites}`,
    "version.full": "Full version ID",
    "version.option": (sha, day, n) => `${sha} · ${day} · ${n} benchmark run${n === 1 ? "" : "s"}`,

    "column.skill": "Skill",
    "column.case": "Case",
    "column.version": "Version",
    "column.with": "Skill",
    "column.without": "No skill",
    "column.gap": "Gap",
    "key.same": "Same rate",
    "gap.pp": (n) => `${n} pp`,
    "gap.upTitle": "Higher with the skill",
    "gap.downTitle": "Lower with the skill",
    "gap.evenTitle": "The same with the skill and without, to the nearest point",
    "gap.errors": "errors",
    "gap.errorsTitle": "A side has runs that errored, left out of its rate",
    "gap.noRate": "No case was scored on both sides",
    "gap.notMeasured": "A side wasn't measured",
    "gap.shared": (s, n) => `over ${s} of ${n} cases`,
    "gap.mean": (n) => `The gap is the mean over the ${n} case${n === 1 ? "" : "s"} both sides scored, not the difference of the two rates`,

    "complete.title": "Complete rate: with and without the skill",
    "complete.note": "Share of runs that reached the case's outcome, leaving out controls and runs that errored. " +
      "Choose a row to see its cases.",
    "complete.leftOut": (names) => (names.length === 1 ? `${names[0]} has no outcome check, so it has no complete rate.`
      : `${listed(names, " and ")} have no outcome check, so they have no complete rate.`),
    "card.meta": (cases, least, most) => `${cases} case${cases === 1 ? "" : "s"}, ${least === most ? most : `${least} to ${most}`} ` +
      `run${most === 1 ? "" : "s"} per side`,
    "tip.side": (rate, reached, of) => `${rate} (${reached} of ${of})`,
    "tip.sides": (without, withSkill) => `No skill ${without}, skill ${withSkill}`,
    "tip.run": (id, errors) => `Run #${id}, ${errors} errored`,

    "follow.title": "Follow rate: how well each model follows the skill",
    "follow.note": "Measured with the skill loaded: the graders' mean score, and under it the runs that passed every " +
      "grader. Choose a cell to see its cases and graders.",
    "follow.leftOut": (names) => `${listed(names, " and ")} ${names.length === 1 ? "has" : "have"} no follow rate recorded.`,
    "follow.score": "Score",
    "follow.passed": "Passed every grader",
    "follow.passes": (passes, of, errors) => `${passes}/${of}${errors ? ` · ${errors} errored` : ""}`,
    "follow.perRun": (input, cached, output, time) => `Per run: In ${input}${cached ? ` (${cached} cached)` : ""} · Out ${output} · ${time}`,

    "suites.title": "Suites: with and without the whole set",
    "suites.note": "A suite is a set of skills used one after another. Its result stands for no skill in it, so the " +
      "rates above leave it out. Choose a row to see its cases.",
    "suite.version.label": "Suites version",
    "suite.column.skill": "Suite",
    "suite.column.with": "Set",
    "suite.tip.sides": (without, withSet) => `No skill ${without}, set ${withSet}`,
    "suite.detail.byVersion": "By suites version",
    "suite.side.with": "With the set",
    "suite.side.without": "Without any skill",
    "suite.short.title": "Suite cases short",
    "suite.short.note": "The suite cases whose runs errored or fell short of the run's runs per case, and those it has no result " +
      "for, though a run at the same suites version has one of the case. Why a run errored isn't recorded: the database keeps no run's output.",

    "runs.title": "Benchmark runs",
    "runs.started": "Started (UTC)",
    "runs.model": "Model",
    "runs.short": "Cases short",
    "runs.commit": "Source commit",
    "runs.suites": "Suites",
    "runs.suitesShort": (n) => `${n} case${n === 1 ? "" : "s"} short`,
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

    "dialog.close": "Close",
    "detail.run": (id) => `Run #${id}`,
    "detail.notRun": "This model didn't run it.",
    "detail.byVersion": "By skills version",
    "detail.everyModel": "This case in every model",
    "table.allCases": "All cases",
    "table.controls": "Controls",
    "control.note": "Reached without a skill too, so left out of the gap. A miss is a false alarm.",
    "control.falseAlarms": (n, of) => `${n} of ${of} false alarm${of === 1 ? "" : "s"}`,
    "stat.outcomeCounts": "Outcome counts",
    "stat.runs": "Runs",
    "stat.reached": "Reached",
    "stat.missed": "Missed",
    "stat.errored": "Errored",
    "stat.falseAlarms": "False alarms",
    "stat.resources": "Resources per run",
    "stat.time": "Time per run",
    "stat.inputTokens": "Input tokens",
    "stat.outputTokens": "Output tokens",
    "stat.cachedShare": "Cached input · % of input",
    "stat.over": (n, of) => `over ${n} of ${of} runs`,
    "stat.reportedBy": (usage, timed) => `tokens over ${usage} runs, time over ${timed}`,
    "grader.title": "Grader",
    "grader.none": "No grader recorded.",
    "grader.type": (type) => `type ${type}`,
    "grader.weight": (w) => `weight ${w}`,
    "grader.passed": (passes, runs) => `${passes}/${runs} passed`,
    "grader.file": (commit) => `View the grader file at ${commit} ↗`,

    "short.title": "Cases short",
    "short.note": "The cases whose runs errored or fell short of the run's runs per case, and those it has no result for, " +
      "though a run at the same skills version has one of the case. Why a run errored isn't recorded: the database keeps no run's output.",
    "short.unexplained": "None of its cases explains why it is partial: the reason isn't recorded. The cases may have " +
      "changed while it ran.",
    "short.missing": "not in this run",
    "short.runs": (n, of) => `${n} of ${of}`,
    "short.col.rate": "Rate",
    "short.col.runs": "Runs",
    "short.col.errored": "Errored",
    "short.col.tokens": "Tokens reported",
    "rate.complete": "Complete rate",
    "rate.follow": "Follow rate",
    "side.with": "With the skill",
    "side.without": "Without the skill",
  },

  "zh-TW": {
    "lang.name": "繁體中文",
    "lang.label": "語言",
    "page.title": "Skills 評測 benchmark",
    "page.lede": "每個模型在載入與不載入 skill 時跑相同的 case，看 skill 讓它的成果改變多少。",
    "page.readFrom": "在瀏覽器中讀取 {db}。原始碼：{repo}。",
    "status.none": "尚無資料：沒有記錄任何 benchmark run。",
    "status.count": (n) => `已記錄 ${n} 次 benchmark run。`,
    "status.missing": (names) => `資料庫缺少 ${names.join("、")} 資料表，因此不顯示其中的數據。`,
    "status.error": (m) => `無法載入資料庫：${m}。`,

    "partial": "不完整",
    "partial.title": "不完整的 benchmark run：有 run 出錯，或有 case 的 run 數不足",
    "dur.s": (s) => `${s} 秒`,
    "dur.min": (m, s) => `${m} 分 ${s} 秒`,
    "tokens.k": (n) => `${n}k`,
    "tokens.M": (n) => `${n}M`,
    "date.day": (y, m, d) => `${y} 年 ${m} 月 ${d} 日`,
    "date.short": (y, m, d) => `${m} 月 ${d} 日`,
    "notRun": "未執行",
    "notMeasured": "未量測",

    "version.label": "Skills 版本",
    "version.legacy": (sha) => `舊版 commit ${sha}`,
    "version.pair": (skills, suites) => `${skills} · ${suites}`,
    "version.full": "完整版本識別碼",
    "version.option": (sha, day, n) => `${sha} · ${day} · ${n} 筆 benchmark run`,

    "column.skill": "Skill",
    "column.case": "Case",
    "column.version": "版本",
    "column.with": "有 skill",
    "column.without": "無 skill",
    "column.gap": "差距",
    "key.same": "兩者相同",
    "gap.pp": (n) => `${n} 百分點`,
    "gap.upTitle": "載入 skill 時較高",
    "gap.downTitle": "載入 skill 時較低",
    "gap.evenTitle": "載入與不載入 skill 相同，四捨五入到個位百分點",
    "gap.errors": "有出錯",
    "gap.errorsTitle": "有一側的 run 出錯，已排除在該側比率之外",
    "gap.noRate": "沒有一個 case 兩側都有成績",
    "gap.notMeasured": "有一側未量測",
    "gap.shared": (s, n) => `依 ${s}/${n} 個 case`,
    "gap.mean": (n) => `差距是兩側都有成績的 ${n} 個 case 各自差距的平均，不是兩個比率相減`,

    "complete.title": "完成率：載入與不載入 skill",
    "complete.note": "達成 case 結果的 run 占比，不計對照組與出錯的 run。選一列可看它的各個 case。",
    "complete.leftOut": (names) => `${listed(names, " 與 ", "、")} 沒有 outcome check，因此沒有完成率。`,
    "card.meta": (cases, least, most) => `${cases} 個 case，每側 ${least === most ? most : `${least} 至 ${most}`} 次 run`,
    "tip.side": (rate, reached, of) => `${rate}（${of} 次中 ${reached} 次）`,
    "tip.sides": (without, withSkill) => `無 skill ${without}，有 skill ${withSkill}`,
    "tip.run": (id, errors) => `Run #${id}，出錯 ${errors} 次`,

    "follow.title": "遵循率：各模型遵循 skill 的程度",
    "follow.note": "載入 skill 時量測：上方是各 grader 的平均分數，下方是通過所有 grader 的 run 數。選一格可看它的 case 與 grader。",
    "follow.leftOut": (names) => `${listed(names, " 與 ", "、")} 沒有記錄遵循率。`,
    "follow.score": "分數",
    "follow.passed": "通過所有 grader",
    "follow.passes": (passes, of, errors) => `${passes}/${of}${errors ? ` · 出錯 ${errors}` : ""}`,
    "follow.perRun": (input, cached, output, time) => `每次 run：輸入 ${input}${cached ? `（快取 ${cached}）` : ""} · 輸出 ${output} · ${time}`,

    "suites.title": "Suites：載入整組與不載入 skill",
    "suites.note": "一個 suite 是一組依序使用的 skill。它的結果不代表其中任何一個 skill，因此上方的比率不計入。選一列可看它的各個 case。",
    "suite.version.label": "Suites 版本",
    "suite.column.skill": "Suite",
    "suite.column.with": "整組",
    "suite.tip.sides": (without, withSet) => `無 skill ${without}，整組 ${withSet}`,
    "suite.detail.byVersion": "各 suites 版本",
    "suite.side.with": "載入整組",
    "suite.side.without": "不載入任何 skill",
    "suite.short.title": "缺的 suite case",
    "suite.short.note": "run 出錯或少於每個 case 應跑次數的 suite case，以及這筆沒有結果、但同一個 suites 版本的 run 有該 case 結果的 suite case。" +
      "run 出錯的原因沒有記錄：資料庫不保存任何 run 的輸出。",

    "runs.title": "Benchmark run 紀錄",
    "runs.started": "開始時間（UTC）",
    "runs.model": "模型",
    "runs.short": "缺的 case",
    "runs.commit": "來源 commit",
    "runs.suites": "Suites",
    "runs.suitesShort": (n) => `缺 ${n} 個 case`,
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

    "dialog.close": "關閉",
    "detail.run": (id) => `Run #${id}`,
    "detail.notRun": "這個模型沒有執行。",
    "detail.byVersion": "各 skills 版本",
    "detail.everyModel": "這個 case 在各模型的結果",
    "table.allCases": "所有 case",
    "table.controls": "對照組",
    "control.note": "不載入 skill 也能達成，因此不計入差距。未達成就是誤報。",
    "control.falseAlarms": (n, of) => `${of} 次中誤報 ${n} 次`,
    "stat.outcomeCounts": "結果次數",
    "stat.runs": "Run 數",
    "stat.reached": "達成",
    "stat.missed": "未達成",
    "stat.errored": "出錯",
    "stat.falseAlarms": "誤報",
    "stat.resources": "每次 run 的資源",
    "stat.time": "每次 run 的時間",
    "stat.inputTokens": "輸入 token",
    "stat.outputTokens": "輸出 token",
    "stat.cachedShare": "快取輸入 · 占輸入的 %",
    "stat.over": (n, of) => `依 ${n}/${of} 次 run`,
    "stat.reportedBy": (usage, timed) => `token 依 ${usage} 次 run 平均，時間依 ${timed} 次`,
    "grader.title": "Grader",
    "grader.none": "沒有記錄 grader。",
    "grader.type": (type) => `類型 ${type}`,
    "grader.weight": (w) => `權重 ${w}`,
    "grader.passed": (passes, runs) => `通過 ${passes}/${runs}`,
    "grader.file": (commit) => `在 ${commit} 檢視 grader 檔案 ↗`,

    "short.title": "缺的 case",
    "short.note": "run 出錯或少於每個 case 應跑次數的 case，以及這筆沒有結果、但同一個 skills 版本的 run 有該 case 結果的 case。" +
      "run 出錯的原因沒有記錄：資料庫不保存任何 run 的輸出。",
    "short.unexplained": "沒有任何 case 能說明這筆 run 為何不完整：原因沒有記錄，可能是執行期間 case 被改了。",
    "short.missing": "這筆 run 沒有",
    "short.runs": (n, of) => `${n} / ${of}`,
    "short.col.rate": "比率",
    "short.col.runs": "Run 數",
    "short.col.errored": "出錯",
    "short.col.tokens": "回報 token 的 run",
    "rate.complete": "完成率",
    "rate.follow": "遵循率",
    "side.with": "載入 skill",
    "side.without": "不載入 skill",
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
