// The dashboard's words, in each language it offers: English, the default,
// and Traditional Chinese. What the database holds (skill, case, grader and
// model names, a grader's description, CLI versions) is shown as stored, in
// every language. A string that takes figures is a function of them.
//
// In Chinese, the terms the repo's docs use for the benchmark (skill, case,
// grader, outcome check, benchmark run, token) are kept as written there.
"use strict";

const STRINGS = {
  en: {
    "lang.name": "English",
    "lang.label": "Language",
    "page.title": "Skills eval benchmark",
    "page.lede": "Each benchmark run measures one model on the skills' cases two ways: the complete rate, how often it " +
      "reaches a task's outcome with no skill loaded, and the follow rate, how well it follows a skill's instructions " +
      "with the skill loaded.",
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
    "lede.complete": "Runs that reached the case's outcome with no skill loaded, of the runs that didn't error. " +
      "Only cases with an outcome check have one.",
    "lede.follow": "The mean score of the case's graders, and runs that passed every grader, of the runs that " +
      "didn't error. Open a case for its graders.",
    "complete.sub": (reached, runs, errors) => `${reached} reached / ${runs} runs · ${errors} errored`,
    "follow.score": "score",
    "follow.sub": (rate, passes, runs, errors) => `${rate} passed every grader: ${passes} passed / ${runs} runs · ${errors} errored`,
    "table.skillAndCase": "Skill and case",
    "table.allCases": "all cases",
    "table.none": "None recorded.",
    "block.commit": "Commit",
    "block.alone": (model) => `${model} is not set beside the other models: no other model's latest run shares its ` +
      "commit, and a different commit can change the cases.",
    "notShown.complete": "Not applicable: none of this skill's cases has an outcome check.",
    "notShown.follow": "No follow rate is recorded for this skill.",

    "stat.outcome": "Outcome",
    "stat.outcomeValue": (reached, missed, errors) => `${reached} reached · ${missed} missed · ${errors} errored`,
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
    "skills.note": "Each skill's rates across benchmark runs, oldest first, a line per model; a hollow point is a " +
      "partial run. Choose a card to show its cases below.",
    "chart.label": (desc) => `By benchmark run, a line per model. ${desc}`,
    "chart.partial": "partial",
    "tip.reached": "reached",
    "tip.passed": "passed every grader",
    "tip.counts": (count, what, of, errors) => `${count} ${what} / ${of} runs scored · ${errors} errored`,

    "runs.title": "Benchmark runs",
    "runs.started": "Started",
    "runs.model": "Model",
    "runs.cli": "CLI",
    "runs.commit": "Commit",
    "runs.judge": "Judge",
    "runs.through": (t) => `through ${t}`,
    "runs.perCase": "Runs per case",
    "runs.complete": (n) => `${n} complete`,
    "runs.follow": (n) => `${n} follow`,
    "runs.input": "Input",
    "runs.cached": (t) => `${t} cached`,
    "runs.output": "Output",
    "runs.time": "Time",

    "partialReport.title": "Partial report",
    "partialReport.titleAt": (commit) => `Partial report @ ${commit}`,
    "partialReport.note": "What went short in each partial run shown above: the cases whose runs errored or fell short " +
      "of its runs per case, and those another run at the same commit has and it lacks. Why a run errored isn't " +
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
  },

  "zh-TW": {
    "lang.name": "繁體中文",
    "lang.label": "語言",
    "page.title": "Skills 評測 benchmark",
    "page.lede": "每次 benchmark run 用兩種方式測量一個模型在各 skill 的 case 上的表現：完成率，是不載入 skill 時" +
      "達成任務結果的比例；遵循率，是載入 skill 時遵循其指示的程度。",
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
    "lede.complete": "不載入 skill 時，達成 case 結果的 run 占未出錯 run 的比例。只有具備 outcome check 的 case 才有完成率。",
    "lede.follow": "case 各 grader 的平均分數，以及通過所有 grader 的 run 占未出錯 run 的比例。展開 case 可看各 grader。",
    "complete.sub": (reached, runs, errors) => `達成\u00a0${reached} / 共\u00a0${runs}\u00a0次 · 出錯\u00a0${errors}`,
    "follow.score": "分數",
    "follow.sub": (rate, passes, runs, errors) => `${rate} 通過所有 grader：通過\u00a0${passes} / 共\u00a0${runs}\u00a0次 · 出錯\u00a0${errors}`,
    "table.skillAndCase": "Skill 與 case",
    "table.allCases": "所有 case",
    "table.none": "沒有紀錄。",
    "block.commit": "Commit",
    "block.alone": (model) => `${model} 沒有和其他模型並排：沒有其他模型的最新 run 在同一個 commit，而不同的 commit 可能代表 case 也不同。`,
    "notShown.complete": "不適用：這個 skill 沒有任何 case 具備 outcome check。",
    "notShown.follow": "這個 skill 沒有記錄遵循率。",

    "stat.outcome": "結果",
    "stat.outcomeValue": (reached, missed, errors) => `達成\u00a0${reached} · 未達成\u00a0${missed} · 出錯\u00a0${errors}`,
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
    "skills.note": "每個 skill 歷次 benchmark run 的比率，由舊到新，每個模型一條線；空心點代表不完整的 run。選一張卡片，下方就會顯示它的 case。",
    "chart.label": (desc) => `依 benchmark run，每個模型一條線。${desc}`,
    "chart.partial": "不完整",
    "tip.reached": "達成",
    "tip.passed": "通過所有 grader",
    "tip.counts": (count, what, of, errors) => `${what}\u00a0${count} / 計分\u00a0${of}\u00a0次 · 出錯\u00a0${errors}`,

    "runs.title": "Benchmark run 紀錄",
    "runs.started": "開始時間",
    "runs.model": "模型",
    "runs.cli": "CLI",
    "runs.commit": "Commit",
    "runs.judge": "評審模型",
    "runs.through": (t) => `經由 ${t}`,
    "runs.perCase": "每個 case 的 run 數",
    "runs.complete": (n) => `完成率 ${n} 次`,
    "runs.follow": (n) => `遵循率 ${n} 次`,
    "runs.input": "輸入",
    "runs.cached": (t) => `快取 ${t}`,
    "runs.output": "輸出",
    "runs.time": "時間",

    "partialReport.title": "不完整報告",
    "partialReport.titleAt": (commit) => `不完整報告 @ ${commit}`,
    "partialReport.note": "上方顯示的每筆不完整 run 缺了什麼：run 出錯或少於每個 case 應跑次數的 case，以及同一個 commit " +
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
