// Builds presentation/V-MAD_Presentation.pptx from the saved results.
// Run from the repo root:  node presentation/build_deck.js
// Needs pptxgenjs (npm install pptxgenjs). Reads vmad/report_full/*.json and
// vmad/multimodal/mm_results.json + mm_examples.json, and the PNGs in presentation/figures/.
const path = require("path");
const fs = require("fs");
const pptxgen = require(process.env.PPTXGENJS || "pptxgenjs");

const ROOT = path.join(__dirname, "..");
const J = (p) => JSON.parse(fs.readFileSync(path.join(ROOT, p), "utf8"));
const FIG = (f) => path.join(__dirname, "figures", f);
const S = J("vmad/report_full/stats.json");
const AU = J("vmad/report_full/aurc_ci.json");
const MM = J("vmad/multimodal/mm_results.json");
const EX = J("vmad/multimodal/mm_examples.json");

const THEME = {
  name: "V-MAD",
  headFontFace: "Cambria",
  bodyFontFace: "Calibri",
  colors: {
    dk1: "16213D", lt1: "FFFFFF", dk2: "16213D", lt2: "E8F0EE",
    accent1: "0F8A8A", accent2: "E8A33B", accent3: "5B7A99", accent4: "8A93A3",
    accent5: "C0504D", accent6: "2E7D5B", hlink: "0F8A8A", folHlink: "5B7A99",
  },
};
const HEX = THEME.colors;

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.33 x 7.5 in
pres.title = "V-MAD: evidence-grounded multi-agent debate";
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
const C = pres.SchemeColor;
const W = 13.333;

// ---------------------------------------------------------------- layouts
pres.defineSlideMaster({
  title: "DARK",
  background: { color: HEX.dk1 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.8, y: 2.3, w: 11.7, h: 1.6,
        fontSize: 44, bold: true, color: C.background1, valign: "bottom", align: "left", margin: 0 }, text: "" } },
    { placeholder: { options: { name: "body", type: "body", x: 0.8, y: 4.05, w: 11.7, h: 1.2,
        fontSize: 20, color: "CADCFC", valign: "top", margin: 0, h: 2.2 }, text: "" } },
  ],
});
pres.defineSlideMaster({
  title: "CONTENT",
  background: { color: HEX.lt1 },
  margin: [0.5, 0.6, 0.6, 0.6],
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.35, w: 12.1, h: 0.85,
        fontSize: 32, bold: true, color: C.text1, valign: "middle", align: "left", margin: 0 }, text: "" } },
    { text: { text: "V-MAD · Snopes25 · Qwen2.5-14B", options: { x: 0.6, y: 7.05, w: 6, h: 0.3,
        fontSize: 10, color: C.accent4, margin: 0 } } },
  ],
  slideNumber: { x: 12.3, y: 7.05, w: 0.5, h: 0.3, fontSize: 10, color: C.accent4, align: "right" },
});

const addNotes = (s, t) => s.addNotes(t);
let secCount = 0;
function section(title) { pres.addSection({ title }); secCount = title; }
function content(title) {
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: secCount });
  s.addText(title, { placeholder: "title" });
  return s;
}
function card(s, x, y, w, h, fill, name) {
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.12,
    fill: { color: fill }, line: { color: fill }, objectName: name });
}
function stat(s, x, y, w, big, label, sub, color) {
  s.addText(big, { x, y, w, h: 1.0, fontSize: 54, bold: true, color, fontFace: THEME.headFontFace,
    margin: 0, isTextBox: true, objectName: `stat ${label}` });
  s.addText(label, { x, y: y + 1.0, w, h: 0.4, fontSize: 16, bold: true, color: C.text1, margin: 0, isTextBox: true });
  if (sub) s.addText(sub, { x, y: y + 1.4, w, h: 0.6, fontSize: 13, color: C.accent3, margin: 0, isTextBox: true, valign: "top" });
}
function numCircle(s, x, y, n, color) {
  s.addShape(pres.shapes.OVAL, { x, y, w: 0.5, h: 0.5, fill: { color }, line: { color } });
  s.addText(String(n), { x, y, w: 0.5, h: 0.5, fontSize: 16, bold: true, color: C.background1,
    align: "center", valign: "middle", margin: 0, isTextBox: true });
}
const pct = (x, d = 1) => `${(100 * x).toFixed(d)}%`;
const chartText = { catAxisLabelColor: "5B7A99", valAxisLabelColor: "5B7A99", catAxisLabelFontFace: "+mn-lt",
  valAxisLabelFontFace: "+mn-lt", dataLabelFontFace: "+mn-lt", titleFontFace: "+mn-lt",
  catAxisLabelFontSize: 13, valAxisLabelFontSize: 11, dataLabelFontSize: 14, dataLabelColor: "16213D" };

// ================================================================ 1 title
section("Introduction");
{
  const s = pres.addSlide({ masterName: "DARK", sectionTitle: secCount });
  s.addText("V-MAD: evidence-grounded multi-agent debate for fake news", { placeholder: "title" });
  s.addText("Claim-level verification and abstention · extra: an image (multimodal) pilot\n448 Snopes25 claims · Qwen2.5-14B-Instruct · December 2026",
    { placeholder: "body" });
  addNotes(s, "V-MAD checks news claims with a short evidence-grounded debate, verifies every statement against the evidence and lets the judge say 'not enough evidence'. The last part of the talk adds images to the pipeline.");
}

// ================================================================ 2 problem
{
  const s = content("Debate detectors argue well but check little");
  const items = [
    ["Persuasion wins, not evidence", "In D2D/ED2D the judge scores who argued better. Nothing checks whether a debater's statement is actually true."],
    ["Always forced to answer", "The public code says REAL or FAKE for every claim. 'Uncertain' appears only on an exact score tie."],
    ["Expensive", "About 30 LLM calls and 95,000 tokens per claim for long multi-round debates."],
  ];
  items.forEach(([h, b], i) => {
    const y = 1.6 + i * 1.65;
    card(s, 0.6, y, 7.2, 1.4, HEX.lt2, `problem ${i + 1}`);
    numCircle(s, 0.85, y + 0.45, i + 1, C.accent1);
    s.addText(h, { x: 1.55, y: y + 0.15, w: 6.1, h: 0.45, fontSize: 18, bold: true, color: C.text1, margin: 0, isTextBox: true });
    s.addText(b, { x: 1.55, y: y + 0.6, w: 6.1, h: 0.75, fontSize: 14, color: C.text1, margin: 0, isTextBox: true, valign: "top" });
  });
  card(s, 8.3, 1.6, 4.4, 4.7, HEX.dk1, "our question");
  s.addText("Our question", { x: 8.6, y: 1.85, w: 3.8, h: 0.4, fontSize: 14, bold: true, color: C.accent2, margin: 0, isTextBox: true });
  s.addText("Can a short debate whose every statement is checked against retrieved evidence, with a judge allowed to abstain, be more accurate and cheaper?",
    { x: 8.6, y: 2.35, w: 3.8, h: 3.6, fontSize: 20, color: C.background1, fontFace: THEME.headFontFace, italic: true, margin: 0, isTextBox: true, valign: "top" });
  addNotes(s, "Two weaknesses motivate the work: persuasive but wrong arguments, and no way to say 'I don't know'.");
}

// ================================================================ 3 pipeline
section("Method");
{
  const s = content("How V-MAD checks a claim: five steps, five LLM calls");
  s.addImage({ path: FIG("fig1_pipeline.png"), x: 0.6, y: 1.5, w: 12.1, h: 12.1 * 550 / 2388,
    altText: "V-MAD pipeline: news claim, then decompose, retrieve, debate, verify and decide, with outputs REAL, FAKE or INSUFFICIENT" });
  const notes = [
    ["Leakage guard", "23 fact-check sites (Snopes, PolitiFact…) are removed from search results, so the answer cannot be copied."],
    ["Citations required", "Debaters must cite an evidence id like [E2] after every factual statement."],
    ["Verified, not persuasive", "The judge is told to trust verified facts over style, and to abstain when evidence is weak."],
  ];
  notes.forEach(([h, b], i) => {
    const x = 0.6 + i * 4.1;
    card(s, x, 4.6, 3.8, 2.1, HEX.lt2, `method note ${i + 1}`);
    s.addText(h, { x: x + 0.25, y: 4.75, w: 3.3, h: 0.45, fontSize: 17, bold: true, color: C.accent1, margin: 0, isTextBox: true });
    s.addText(b, { x: x + 0.25, y: 5.25, w: 3.3, h: 1.35, fontSize: 14, color: C.text1, margin: 0, isTextBox: true, valign: "top" });
  });
  addNotes(s, "One open model plays every role through different prompts. Retrieval uses the free ddgs metasearch library plus the Wikipedia API, keeping up to 10 snippets.");
}

// ================================================================ 4 baseline vs V-MAD
{
  const s = content("What we changed from the baseline");
  const rows = [
    ["", "D2D/ED2D implementation", "V-MAD"],
    ["Claim", "Taken as a whole", "Split into 1–4 atomic facts"],
    ["Evidence", "Wikipedia summaries", "Web + Wikipedia, fact-check sites blocked"],
    ["Debate", "Opening, rebuttal, free debate, closing", "One 150-word argument per side, with citations"],
    ["Checking", "None", "Verifier labels every fact and statement"],
    ["Verdict", "REAL / FAKE (score totals)", "REAL / FAKE / INSUFFICIENT"],
    ["Cost per claim", "30 calls · 95,652 tokens", "5 calls · 5,029 tokens"],
  ];
  const hdr = { bold: true, color: "FFFFFF", fill: { color: HEX.dk1 }, fontSize: 15 };
  s.addTable(rows.map((r, i) => r.map((c, j) => ({ text: c, options: i === 0 ? hdr :
      { fontSize: 14, color: HEX.dk1, bold: j === 0, fill: { color: j === 2 ? "E8F0EE" : "FFFFFF" } } }))),
    { x: 0.6, y: 1.5, w: 12.1, colW: [2.2, 4.6, 5.3], rowH: 0.62, border: { type: "solid", pt: 0.75, color: "C9D3DD" },
      valign: "middle", margin: 0.08 });
  s.addText("Same model (Qwen2.5-14B), same GPU and the same 448 claims for both systems.",
    { x: 0.6, y: 6.3, w: 12.1, h: 0.4, fontSize: 14, italic: true, color: C.accent3, margin: 0, isTextBox: true });
  addNotes(s, "Several things changed at once, so the gain cannot yet be attributed to one component; an ablation is future work.");
}

// ================================================================ 5 setup
{
  const s = content("How we tested it");
  const cells = [
    ["Data", `Snopes25: all ${S.n} claims rated True (${S.gold.REAL}) or False (${S.gold.FAKE}). Only the claim sentence is used, never the Snopes article.`],
    ["Baseline", "Public Debate-to-Detect v2.0 code (D2D/ED2D authors), default settings. Its one failed claim counts as wrong."],
    ["Model", "Qwen2.5-14B-Instruct for every agent in both systems, served with vLLM on one 48 GB A40 GPU (RunPod)."],
    ["Metrics", "Accuracy with bootstrap 95% CI, macro-F1, confident errors, coverage, risk–coverage (AURC), tokens. Exact McNemar test."],
  ];
  cells.forEach(([h, b], i) => {
    const x = 0.6 + (i % 2) * 6.15, y = 1.55 + Math.floor(i / 2) * 2.6;
    card(s, x, y, 5.95, 2.35, HEX.lt2, `setup ${h}`);
    numCircle(s, x + 0.3, y + 0.3, i + 1, C.accent1);
    s.addText(h, { x: x + 1.0, y: y + 0.3, w: 4.6, h: 0.5, fontSize: 20, bold: true, color: C.text1, margin: 0, isTextBox: true, valign: "middle" });
    s.addText(b, { x: x + 0.3, y: y + 1.0, w: 5.35, h: 1.2, fontSize: 15, color: C.text1, margin: 0, isTextBox: true, valign: "top" });
  });
  addNotes(s, "All evidence was retrieved on 3 December 2026 and archived with the per-claim outputs.");
}

// ================================================================ 6 main results
section("Results");
{
  const s = content("V-MAD was far more accurate and far cheaper");
  stat(s, 0.6, 1.45, 3.9, pct(S.D.acc), "V-MAD accuracy", `vs ${pct(S.A.acc)} for the baseline (+${(100 * S.paired.diff).toFixed(1)} points)`, C.accent1);
  stat(s, 4.75, 1.45, 3.9, "19×", "fewer tokens per claim", "5,029 vs 95,652; 5 LLM calls vs 30", C.accent2);
  stat(s, 8.9, 1.45, 3.9, `${S.D.confident_errors}`, "confident errors", `vs ${S.A.confident_errors} (+1 failed) for the baseline`, C.text1);
  s.addChart(pres.charts.BAR, [{ name: "Accuracy", labels: ["D2D/ED2D impl.", "V-MAD (forced)", "V-MAD (answered)"],
      values: [+(100 * S.A.acc).toFixed(1), +(100 * S.D.acc).toFixed(1), +(100 * S.E.selective_acc).toFixed(1)] }],
    { x: 0.6, y: 3.75, w: 7.4, h: 3.15, barDir: "bar", chartColors: ["8A93A3", "0F8A8A", "E8A33B"],
      showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: '0.0"%"', valAxisMaxVal: 100, valAxisMinVal: 0,
      valAxisHidden: true, valGridLine: { style: "none" }, catGridLine: { style: "none" }, showLegend: false,
      showTitle: true, title: "Accuracy (%)", titleFontSize: 14, titleColor: "16213D", ...chartText });
  card(s, 8.4, 3.85, 4.3, 2.95, HEX.lt2, "result details");
  s.addText([
    { text: `Macro-F1: ${(100 * S.D.macroF1).toFixed(1)} vs ${(100 * S.A.macroF1).toFixed(1)}`, options: { bullet: true, breakLine: true } },
    { text: `95% CI: [${pct(S.D.acc_ci[0])}, ${pct(S.D.acc_ci[1])}] vs [${pct(S.A.acc_ci[0])}, ${pct(S.A.acc_ci[1])}]`, options: { bullet: true, breakLine: true } },
    { text: "ROC-AUC: 0.900 vs 0.577", options: { bullet: true, breakLine: true } },
    { text: "Time: 152 s vs 619 s per claim", options: { bullet: true } },
  ], { x: 8.65, y: 4.05, w: 3.9, h: 2.6, fontSize: 15, color: C.text1, paraSpaceAfter: 8, margin: 0, isTextBox: true, valign: "top" });
  addNotes(s, "Answered accuracy is V-MAD with abstention: 91.7% on the 312 claims it chose to answer.");
}

// ================================================================ 7 significance
{
  const s = content("The gain is large and statistically significant");
  s.addChart(pres.charts.BAR, [{ name: "Claims", labels: ["Both right", "Only V-MAD right", "Only baseline right", "Both wrong"],
      values: [S.paired.both_right, S.paired.vmad_only_right, S.paired.baseline_only_right, S.paired.both_wrong] }],
    { x: 0.6, y: 1.45, w: 7.3, h: 5.3, barDir: "col", chartColors: ["5B7A99", "0F8A8A", "8A93A3", "16213D"],
      showValue: true, dataLabelPosition: "outEnd", valAxisHidden: true, valGridLine: { style: "none" },
      catGridLine: { style: "none" }, showLegend: false, showTitle: true, title: "Paired outcomes on 448 claims",
      titleFontSize: 14, titleColor: "16213D", ...chartText });
  card(s, 8.3, 1.6, 4.4, 5.0, HEX.dk1, "significance box");
  s.addText("p = 1.5 × 10⁻²⁰", { x: 8.6, y: 1.9, w: 3.9, h: 0.9, fontSize: 32, bold: true, color: C.accent2, fontFace: THEME.headFontFace, margin: 0, isTextBox: true });
  s.addText("exact McNemar test", { x: 8.6, y: 2.75, w: 3.9, h: 0.4, fontSize: 15, color: "CADCFC", margin: 0, isTextBox: true });
  s.addText([
    { text: "+27.5 points, 95% CI +21.9 to +32.8 (paired bootstrap, 10,000 resamples)", options: { bullet: true, breakLine: true } },
    { text: "V-MAD alone was right on 155 claims; the baseline alone on 32", options: { bullet: true, breakLine: true } },
    { text: "The 40-claim pilot pointed the same way but was not significant (p = 0.092)", options: { bullet: true } },
  ], { x: 8.6, y: 3.35, w: 3.9, h: 3.1, fontSize: 15, color: C.background1, paraSpaceAfter: 10, margin: 0, isTextBox: true, valign: "top" });
  addNotes(s, "McNemar compares only the claims where the two systems disagree: 155 vs 32.");
}

// ================================================================ 8 abstention
{
  const s = content("Letting the judge abstain removed most confident errors");
  s.addChart(pres.charts.BAR, [{ name: "Confident errors", labels: ["D2D/ED2D impl.", "V-MAD, must answer", "V-MAD, may abstain"],
      values: [S.A.confident_errors + 1, S.D.confident_errors, S.E.confident_errors] }],
    { x: 0.6, y: 1.45, w: 6.6, h: 5.3, barDir: "col", chartColors: ["8A93A3", "0F8A8A", "E8A33B"],
      showValue: true, dataLabelPosition: "outEnd", valAxisHidden: true, valGridLine: { style: "none" },
      catGridLine: { style: "none" }, showLegend: false, showTitle: true, title: "Wrong verdicts given with an answer",
      titleFontSize: 14, titleColor: "16213D", ...chartText });
  stat(s, 7.7, 1.5, 2.4, "70%", "claims answered", "312 of 448", C.accent1);
  stat(s, 10.3, 1.5, 2.4, pct(S.E.selective_acc), "accuracy on them", "286 of 312 right", C.accent2);
  card(s, 7.7, 4.0, 5.0, 2.7, HEX.lt2, "abstention caveat");
  s.addText([
    { text: "What happened", options: { bold: true, breakLine: true, color: HEX.accent1 } },
    { text: "The judge declined 136 claims. Forced verdicts on them would have been right on 86 and wrong on 50.", options: { breakLine: true } },
    { text: "The cost", options: { bold: true, breakLine: true, color: HEX.accent1 } },
    { text: "It abstains more than needed; the threshold should be tuned on a held-out split." },
  ], { x: 7.95, y: 4.15, w: 4.5, h: 2.45, fontSize: 14, color: C.text1, paraSpaceAfter: 4, margin: 0, isTextBox: true, valign: "top" });
  addNotes(s, "Abstention removed 50 of V-MAD's 76 errors: confident errors fell from 76 to 26.");
}

// ================================================================ 9 risk-coverage
{
  const s = content("Risk–coverage: plain confidence beat our evidence score");
  s.addImage({ path: FIG("fig2_risk_coverage.png"), x: 0.6, y: 1.4, w: 8.6, h: 8.6 * 693 / 1129,
    altText: "Risk versus coverage curves for the baseline, V-MAD by judge confidence and V-MAD by evidence coverage" });
  const a = AU.aurc;
  const rows = [["AURC (lower is better)", a.D_confidence.point, C.accent1, "V-MAD, judge confidence"],
    ["", a.D_evidence.point, C.accent2, "V-MAD, evidence coverage (our hypothesis)"],
    ["", a.A_margin.point, C.accent4, "Baseline, judge score margin"]];
  s.addText("AURC: average error over all coverage levels. Lower is better.", { x: 9.5, y: 1.5, w: 3.2, h: 0.8, fontSize: 13, color: C.accent3, margin: 0, isTextBox: true });
  rows.forEach(([, v, col, lab], i) => {
    s.addText(v.toFixed(3), { x: 9.5, y: 2.4 + i * 1.45, w: 3.2, h: 0.75, fontSize: 40, bold: true, color: col, fontFace: THEME.headFontFace, margin: 0, isTextBox: true });
    s.addText(lab, { x: 9.5, y: 3.1 + i * 1.45, w: 3.2, h: 0.6, fontSize: 13, color: C.text1, margin: 0, isTextBox: true, valign: "top" });
  });
  addNotes(s, "Each curve answers the claims it is most sure about first. The star is the judge's own abstention point: 70% coverage at 8.3% risk.");
}

// ================================================================ 10 negative result
{
  const s = content("Thin evidence did not mean more errors");
  stat(s, 0.6, 1.5, 3.6, "81%", "accuracy, thin evidence", "under half of the facts settled · 85 of 105 claims", C.accent2);
  stat(s, 4.6, 1.5, 3.6, "84%", "accuracy, other claims", "287 of 343 claims", C.accent1);
  card(s, 8.6, 1.5, 4.1, 2.3, HEX.dk1, "insight box");
  s.addText("“No evidence found” pointed to FAKE, not to uncertainty.", { x: 8.85, y: 1.7, w: 3.6, h: 1.9, fontSize: 19, italic: true, color: C.background1, fontFace: THEME.headFontFace, margin: 0, isTextBox: true, valign: "middle" });
  s.addChart(pres.charts.BAR, [{ name: "Right", labels: ["False claims, thin evidence", "True claims, thin evidence"], values: [80 / 89 * 100, 5 / 16 * 100] }],
    { x: 0.6, y: 4.2, w: 7.6, h: 2.6, barDir: "bar", chartColors: ["16213D", "E8A33B"], showValue: true, dataLabelPosition: "outEnd",
      dataLabelFormatCode: '0"%"', valAxisMaxVal: 100, valAxisHidden: true, valGridLine: { style: "none" }, catGridLine: { style: "none" },
      showLegend: false, showTitle: true, title: "Accuracy on the 105 thin-evidence claims", titleFontSize: 14, titleColor: "16213D", ...chartText });
  s.addText("Made-up stories usually have no news coverage, so missing evidence is itself a sign of FAKE. Our evidence-coverage score treated it as uncertainty and threw away mostly correct answers. Next: separate “no evidence” from “conflicting evidence”.",
    { x: 8.6, y: 4.2, w: 4.1, h: 2.6, fontSize: 14, color: C.text1, margin: 0, isTextBox: true, valign: "top" });
  addNotes(s, "This is the negative result of the paper, and it tells us how to redesign the abstention signal.");
}

// ================================================================ 11 why wrong with evidence
{
  const s = content("Why the LLM is still wrong even with evidence");
  const ex = [
    ["Evidence repeats the rumour", "“Niagara Falls turned blood red” (FAKE). Social media posts said it happened, so every fact looked Supported.", C.accent5],
    ["Key evidence not found", "“Trump posted a ‘bomb Iran’ Beach Boys parody” (REAL). Search missed the post; the judge read “not found” as FAKE.", C.accent2],
    ["Evidence is close, not exact", "“Image shows young Diana as a nanny” (REAL). Evidence confirms she was a nanny, but says nothing about the photo.", C.accent3],
    ["Forced to answer", "When it must say REAL or FAKE it guesses. Allowing INSUFFICIENT cut confident errors from 76 to 26.", C.accent1],
  ];
  ex.forEach(([h, b, col], i) => {
    const x = 0.6 + (i % 2) * 6.15, y = 1.5 + Math.floor(i / 2) * 2.7;
    card(s, x, y, 5.95, 2.45, HEX.lt2, `why ${i + 1}`);
    s.addShape(pres.shapes.OVAL, { x: x + 0.3, y: y + 0.3, w: 0.5, h: 0.5, fill: { color: col }, line: { color: col } });
    s.addText(h, { x: x + 1.0, y: y + 0.3, w: 4.7, h: 0.5, fontSize: 18, bold: true, color: C.text1, margin: 0, isTextBox: true, valign: "middle" });
    s.addText(b, { x: x + 0.3, y: y + 1.0, w: 5.35, h: 1.3, fontSize: 15, color: C.text1, margin: 0, isTextBox: true, valign: "top" });
  });
  addNotes(s, "The model does not lie: it believes the evidence it is given. 33% of atomic facts could not be checked, and 54% of debater assertions were not supported by the evidence.");
}

// ================================================================ 12 multimodal method
section("Extra: image experiment");
{
  const d = pres.addSlide({ masterName: "DARK", sectionTitle: secCount });
  d.addText("Extra experiment: can V-MAD use the image?", { placeholder: "title" });
  d.addText(`A small pilot on ${MM.with_image.n} claims that are about a photo. The main results above are unchanged.`, { placeholder: "body" });
  addNotes(d, "This is an extra experiment on top of the main result. Keep it short: about one minute for the next three slides.");
}
{
  const s = content("Extra: letting V-MAD look at the image");
  const steps = [["Claim + image", HEX.dk1], ["Look (new)", HEX.accent2], ["Debate", HEX.accent1], ["Verify", HEX.accent1], ["Decide", HEX.accent1]];
  steps.forEach(([t, col], i) => {
    const x = 0.6 + i * 2.5;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 1.55, w: 2.1, h: 0.95, rectRadius: 0.12, fill: { color: col }, line: { color: col } });
    s.addText(t, { x, y: 1.55, w: 2.1, h: 0.95, fontSize: 17, bold: true, color: i === 1 ? C.text1 : C.background1, align: "center", valign: "middle", margin: 0, isTextBox: true });
    if (i < steps.length - 1) s.addShape(pres.shapes.LINE, { x: x + 2.12, y: 2.025, w: 0.34, h: 0, line: { color: HEX.accent4, width: 2.5, endArrowType: "triangle" } });
  });
  const cols = [
    ["What the Look step does", `Qwen2.5-VL-7B (a vision-language model) describes the claim image: who and what is shown, visible text, image type, era clues and signs of editing or AI generation. It is told not to judge the claim.`],
    ["How it is used", "The description becomes one extra evidence item, [IMG], that the debaters, verifier and judge (Qwen2.5-14B, as before) can cite."],
    ["Fair test", `${MM.with_image.n} Snopes25 claims that are about a still image (${MM.with_image.acc_REAL.split("/")[1]} true, ${MM.with_image.acc_FAKE.split("/")[1]} fake). Both arms reuse the same archived web evidence, so the image is the only difference.`],
  ];
  cols.forEach(([h, b], i) => {
    const x = 0.6 + i * 4.1;
    card(s, x, 2.95, 3.8, 3.75, HEX.lt2, `mm method ${i + 1}`);
    s.addText(h, { x: x + 0.25, y: 3.1, w: 3.3, h: 0.5, fontSize: 18, bold: true, color: C.accent1, margin: 0, isTextBox: true });
    s.addText(b, { x: x + 0.25, y: 3.65, w: 3.3, h: 2.9, fontSize: 15, color: C.text1, margin: 0, isTextBox: true, valign: "top" });
  });
  addNotes(s, "The image is the picture at the top of each claim's Snopes page. Only the image file is used, never the article text, and any mention of Snopes or fact-checking in the description is removed.");
}

// ================================================================ 13 multimodal results
{
  const s = content(EX.headline);
  const t = MM.text_only, im = MM.with_image;
  s.addChart(pres.charts.BAR, [
      { name: "Text only", labels: ["Accuracy (forced)", "Accuracy on answered", "Claims answered"], values: [t.accuracy, t.acc_answered, t.coverage] },
      { name: "With image", labels: ["Accuracy (forced)", "Accuracy on answered", "Claims answered"], values: [im.accuracy, im.acc_answered, im.coverage] }],
    { x: 0.6, y: 1.45, w: 7.4, h: 5.3, barDir: "col", barGrouping: "clustered", chartColors: ["8A93A3", "E8A33B"],
      showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: '0.0"%"', valAxisMaxVal: 100, valAxisMinVal: 0, valAxisHidden: true,
      valGridLine: { style: "none" }, catGridLine: { style: "none" }, showLegend: true, legendPos: "b", legendFontFace: "+mn-lt", legendFontSize: 13,
      showTitle: true, title: `Pilot: ${im.n} image claims, same evidence in both arms (%)`, titleFontSize: 14, titleColor: "16213D", ...chartText });
  const p = MM.paired;
  card(s, 8.4, 1.55, 4.3, 5.15, HEX.lt2, "mm numbers");
  s.addText([
    { text: `Confident errors: ${t.confident_errors} → ${im.confident_errors}`, options: { bullet: true, breakLine: true } },
    { text: `True claims right: ${t.acc_REAL} → ${im.acc_REAL}`, options: { bullet: true, breakLine: true } },
    { text: `Fake claims right: ${t.acc_FAKE} → ${im.acc_FAKE}`, options: { bullet: true, breakLine: true } },
    { text: `Only text right: ${p.text_only_right}; only image right: ${p.image_only_right} (McNemar p = ${p.exact_p})`, options: { bullet: true, breakLine: true } },
    { text: `[IMG] cited in ${MM.img_cited_share}% of claims`, options: { bullet: true, breakLine: true } },
    { text: `Tokens per claim: ${t.tokens_per_claim.toLocaleString("en-US")} → ${im.tokens_per_claim.toLocaleString("en-US")}`, options: { bullet: true } },
  ], { x: 8.65, y: 1.75, w: 3.85, h: 3.2, fontSize: 14, color: C.text1, paraSpaceAfter: 6, margin: 0, isTextBox: true, valign: "top" });
  s.addText(EX.takeaway, { x: 8.65, y: 5.0, w: 3.85, h: 1.6, fontSize: 14, italic: true, color: C.accent1, margin: 0, isTextBox: true, valign: "top" });
  addNotes(s, EX.notes);
}

// ================================================================ 14 multimodal examples
{
  const s = content("Extra: what the image changed, two examples");
  EX.examples.slice(0, 2).forEach((e, i) => {
    const x = 0.6 + i * 6.15;
    card(s, x, 1.45, 5.95, 5.35, HEX.lt2, `example ${i + 1}`);
    const imgW = 3.0, imgH = imgW * e.h / e.w;
    s.addImage({ path: path.join(ROOT, "vmad/multimodal", e.image), x: x + 0.25, y: 1.7, w: imgW, h: imgH, altText: `Claim image for ${e.id}` });
    s.addText(`“${e.claim}”`, { x: x + 3.45, y: 1.65, w: 2.3, h: 1.9, fontSize: 13, italic: true, color: C.text1, margin: 0, isTextBox: true, valign: "top" });
    s.addText([
      { text: `Truth: ${e.gold}`, options: { bold: true, breakLine: true } },
      { text: `Text only: ${e.text_verdict}  →  with image: ${e.image_verdict}`, options: { bold: true, breakLine: true, color: HEX.accent1 } },
      { text: `Vision model saw: ${e.saw}`, options: { breakLine: true } },
      { text: `Judge: ${e.rationale}` },
    ], { x: x + 0.25, y: 3.7, w: 5.45, h: 3.0, fontSize: 14, color: C.text1, paraSpaceAfter: 4, margin: 0, isTextBox: true, valign: "top" });
  });
  addNotes(s, "Examples are taken directly from mm_image.jsonl and mm_text.jsonl.");
}

// ================================================================ 15 limitations
section("Conclusion");
{
  const s = content("Limitations we report honestly");
  const L = [
    ["No ablation yet", "Evidence source, debate length and verifier changed together; we cannot say which gives the gain."],
    ["Same model checks itself", "The verifier is the same LLM as the debaters, and its labels were not checked by humans."],
    ["Search not date-limited", "Some retrieved pages may be newer than the claim. Snippets only, not full pages."],
    ["Image pilot is small", `Only ${MM.with_image.n} image claims, mostly true; images come from the Snopes page, and the 7B vision model cannot prove a photo is authentic.`],
  ];
  L.forEach(([h, b], i) => {
    const y = 1.5 + i * 1.33;
    numCircle(s, 0.6, y + 0.15, i + 1, C.accent2);
    s.addText(h, { x: 1.35, y: y, w: 3.6, h: 0.8, fontSize: 18, bold: true, color: C.text1, margin: 0, isTextBox: true, valign: "middle" });
    s.addText(b, { x: 5.0, y: y, w: 7.7, h: 0.8, fontSize: 15, color: C.text1, margin: 0, isTextBox: true, valign: "middle" });
  });
  addNotes(s, "These are listed in the paper's limitations section as well.");
}

// ================================================================ 16 conclusion
{
  const s = pres.addSlide({ masterName: "DARK", sectionTitle: secCount });
  s.addText("Verified debate beats persuasive debate", { placeholder: "title" });
  s.addText(`Main result: 83.0% vs 55.6% accuracy at 19× lower cost; abstention cuts confident errors from 76 to 26\nExtra: ${EX.conclusion}\nNext: ablations, a single-call RAG baseline, a calibrated abstention threshold and a stronger vision model`,
    { placeholder: "body" });
  addNotes(s, "Code, prompts, per-claim outputs and this deck are on GitHub: github.com/JawadMohmmad06/vmad-fact-checking");
}

(async () => {
  const out = path.join(__dirname, "V-MAD_Presentation.pptx");
  await pres.writeFile({ fileName: out });
  // Optional: write the theme colours into the file (pptx skill helper), if available.
  if (process.env.APPLY_THEME) await require(process.env.APPLY_THEME).applyTheme(out, THEME);
  console.log("wrote", out);
})();
