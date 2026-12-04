// Builds endterm_presentation.pptx from numbers.json and ../figures/*.png.
// Run: python collect_numbers.py && node build_deck.js   (needs the pptxgenjs npm package)
const path = require("path");
const fs = require("fs");
const pptxgen = require("pptxgenjs");

const HERE = __dirname;
const FIG = path.join(HERE, "..", "figures");
const N = JSON.parse(fs.readFileSync(path.join(HERE, "numbers.json"), "utf8"));
const OUTFILE = path.join(HERE, "endterm_presentation.pptx");

const THEME = {
  name: "Night Sky",
  headFontFace: "Cambria",
  bodyFontFace: "Calibri",
  colors: {
    dk1: "1B1E28", lt1: "FFFFFF", dk2: "0B132B", lt2: "EEF1F6",
    accent1: "F2A541", accent2: "3A506B", accent3: "D62728", accent4: "1F77B4",
    accent5: "2CA02C", accent6: "7F7F7F", hlink: "1F77B4", folHlink: "3A506B",
  },
};
const HEX = THEME.colors;

// ---------- formatting helpers ----------
const f = (x, d = 2) => Number(x).toLocaleString("en-US", { minimumFractionDigits: d, maximumFractionDigits: d });
const i0 = (x) => Number(x).toLocaleString("en-US", { maximumFractionDigits: 0 });
const pct = (x, d = 1) => `${f(100 * x, d)}%`;
const m0 = N.m_chosen;
const C0 = N.at_chosen;

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.333 x 7.5 in
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
pres.title = "End-term: scalable least squares on NUFORC reporting delays";
pres.author = "dazzlingDataminers";
const C = pres.SchemeColor;
const W = 13.333;

// ---------- layouts ----------
pres.defineSlideMaster({
  title: "TITLE_DARK",
  background: { color: HEX.dk2 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.8, y: 2.0, w: 11.7, h: 1.9, fontFace: THEME.headFontFace, fontSize: 40, bold: true, color: C.background1, valign: "bottom", margin: 0 }, text: "" } },
    { placeholder: { options: { name: "body", type: "body", x: 0.8, y: 4.15, w: 11.7, h: 1.6, fontFace: THEME.bodyFontFace, fontSize: 18, color: C.background2, valign: "top", margin: 0 }, text: "" } },
  ],
});
pres.defineSlideMaster({
  title: "CONCLUSION_DARK",
  background: { color: HEX.dk2 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.8, y: 0.45, w: 11.7, h: 1.2, fontFace: THEME.headFontFace, fontSize: 34, bold: true, color: C.background1, valign: "middle", margin: 0 }, text: "" } },
  ],
  slideNumber: { x: 12.2, y: 7.0, w: 0.5, h: 0.3, fontFace: THEME.bodyFontFace, fontSize: 10, color: HEX.lt2, align: "right" },
});
pres.defineSlideMaster({
  title: "CONTENT",
  background: { color: HEX.lt1 },
  margin: [0.5, 0.6, 0.6, 0.6],
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.35, w: 12.1, h: 0.85, fontFace: THEME.headFontFace, fontSize: 32, bold: true, color: C.text2, valign: "middle", margin: 0 }, text: "" } },
    { text: { text: "CSE558 Data Science  ·  End-term  ·  dazzlingDataminers", options: { x: 0.6, y: 7.0, w: 8, h: 0.3, fontFace: THEME.bodyFontFace, fontSize: 10, color: C.accent6, margin: 0 } } },
  ],
  slideNumber: { x: 12.2, y: 7.0, w: 0.5, h: 0.3, fontFace: THEME.bodyFontFace, fontSize: 10, color: HEX.accent6, align: "right" },
});

// ---------- building blocks ----------
function title(slide, t) { slide.addText(t, { placeholder: "title" }); }

function text(slide, runs, o) {
  slide.addText(runs, { isTextBox: true, fontFace: THEME.bodyFontFace, fontSize: 15, color: C.text1, valign: "top", margin: 0, paraSpaceAfter: 6, ...o });
}

function bullets(slide, items, o) {
  const runs = items.map((it, k) => {
    const parts = Array.isArray(it) ? it : [{ text: it }];
    return parts.map((p, j) => ({
      text: p.text,
      options: { bold: !!p.bold, color: p.color, bullet: j === 0 ? { indent: 15 } : undefined, breakLine: j === parts.length - 1 && k < items.length - 1 },
    }));
  }).flat();
  text(slide, runs, { paraSpaceAfter: 8, ...o });
}

function card(slide, x, y, w, h, fill, name) {
  slide.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.08, fill: { color: fill }, line: { color: fill }, objectName: name });
}

function stat(slide, x, y, w, big, label, o = {}) {
  card(slide, x, y, w, 1.35, o.fill || C.background2, `stat ${label}`);
  text(slide, big, { x: x + 0.2, y: y + 0.12, w: w - 0.4, h: 0.65, fontFace: THEME.headFontFace, fontSize: o.size || 28, bold: true, color: o.color || C.accent2, valign: "middle" });
  text(slide, label, { x: x + 0.2, y: y + 0.8, w: w - 0.4, h: 0.45, fontSize: 12, color: o.labelColor || C.text1, valign: "top" });
}

function figure(slide, file, x, y, w, h, alt) {
  slide.addImage({ path: path.join(FIG, file), x, y, w, h, sizing: { type: "contain", w, h }, altText: alt, objectName: alt });
}

function table(slide, header, rows, o) {
  const hdr = header.map((h) => ({ text: h, options: { bold: true, color: HEX.lt1, fill: { color: HEX.dk2 }, fontSize: o.fontSize || 13 } }));
  const body = rows.map((r, k) => r.map((c) => {
    const cell = typeof c === "object" ? c : { text: String(c) };
    return { text: cell.text, options: { fontSize: o.fontSize || 13, color: HEX.dk1, bold: !!cell.bold, fill: { color: cell.fill || (k % 2 ? HEX.lt1 : HEX.lt2) } } };
  }));
  slide.addTable([hdr, ...body], { x: o.x, y: o.y, w: o.w, colW: o.colW, fontFace: THEME.bodyFontFace, border: { type: "solid", pt: 0.5, color: "D5DAE3" }, rowH: o.rowH || 0.38, valign: "middle", margin: 0.06 });
}

// ======================= slides =======================

// 0. Title
pres.addSection({ title: "Opening" });
let s = pres.addSlide({ masterName: "TITLE_DARK", sectionTitle: "Opening" });
s.addText("How few reports does least squares need?", { placeholder: "title" });
s.addText([
  { text: "Scaling a reporting-delay model on 110,920 NUFORC sighting reports with sampling, sketches and a coreset", options: { breakLine: true } },
  { text: " ", options: { breakLine: true, fontSize: 10 } },
  { text: "CSE558 Data Science · Monsoon 2026 · IIIT-Delhi · group dazzlingDataminers", options: { fontSize: 14, color: HEX.accent1 } },
], { placeholder: "body" });
s.addNotes("We continue the midterm NUFORC project. This time the question is about training: how small a summary of the training rows gives the same least-squares model, and how much time that saves.");

// 1. Data and problem
pres.addSection({ title: "Data and model" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Data and model" });
title(s, "1 · Data and problem");
card(s, 0.6, 1.35, 12.1, 1.1, C.background2, "problem statement");
text(s, [
  { text: "Problem: ", options: { bold: true, color: C.accent2 } },
  { text: "predict how long after a sighting the report is filed, y = log(1 + delay in days), from what the report says about the sighting: when, where, what shape, how long it lasted. Least squares, then fewer rows." },
], { x: 0.85, y: 1.5, w: 11.6, h: 0.85, fontSize: 16, valign: "middle" });
const sz = N.size;
stat(s, 0.6, 2.75, 2.85, i0(sz["usable, encoded"].rows), "usable reports (of 141,247 cleaned)");
stat(s, 3.68, 2.75, 2.85, i0(sz["usable, encoded"].columns), "features after one-hot encoding");
stat(s, 6.76, 2.75, 2.85, `${f(sz["usable, encoded"].cells / 1e6, 1)}M`, `cells = rows × features (floor: 3M)`);
stat(s, 9.84, 2.75, 2.86, i0(N.n), `training rows; ${i0(N.n_test)} test rows (seed 42)`);
bullets(s, [
  [{ text: "Source: ", bold: true }, { text: "raw NUFORC reports (Kaggle, 141,261 records), cleaned exactly as in the midterm." }],
  [{ text: "Features: ", bold: true }, { text: "year, day, hour, log10 duration (+ missing flags), 6 quality flags, one-hot shape, country, month, weekday and US state; standardised on the training set." }],
  [{ text: "Left out: ", bold: true }, { text: "reported and posted dates and both delay columns, because they are the answer." }],
  [{ text: "Split: ", bold: true }, { text: "the midterm's 80/20 random split (seed 42), made once and reused by every run. Random, not by year: a 1970s sighting filed in 2010 is not a forecast, and year is a feature." }],
], { x: 0.6, y: 4.35, w: 12.1, h: 2.5, fontSize: 15 });
s.addNotes(`Rows: people's reports with a valid date and a delay of at least -1 day (-1 is the time-zone case, set to 0). Target median is log(2): half of all reports are filed within a day, a quarter after 19 days. Encoded size ${i0(sz["usable, encoded"].rows)} x ${sz["usable, encoded"].columns} = ${i0(sz["usable, encoded"].cells)} cells.`);

// 2. Model
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Data and model" });
title(s, "2 · Model: least squares");
bullets(s, [
  [{ text: "Least squares = MLE ", bold: true }, { text: "when the noise is Gaussian (L9). Loss F(P, x) = Σ (aᵢᵀx − bᵢ)²." }],
  [{ text: "Why it fits: ", bold: true }, { text: "a continuous target; a closed-form optimum x*, so opt and the gaps are exact; parameters we can compare directly (Plot 5); and the sketching results of L21–L22 are about this loss." }],
  [{ text: "Tuned on a 20% slice of the training set, ", bold: true }, { text: "never on test." }],
  [{ text: "Ridge (MAP, L10) ", bold: true }, { text: `picks λ = ${N.lam_best}: the prior adds nothing with 110k rows for 108 weights.` }],
  [{ text: "PCR (top-k singular vectors, L20) ", bold: true }, { text: `picks all k = ${N.k_best} directions; k = 10 adds ${f(N.pcr10_loss, 2)} to the test RMSE.` }],
], { x: 0.6, y: 1.45, w: 5.6, h: 5.3, fontSize: 15 });
const mrows = N.models.map((r) => [
  { text: r.model, bold: r.model.startsWith("least") },
  { text: f(r["test RMSE"], 4), bold: r.model.startsWith("least") },
  { text: f(Math.abs(r["test R2"]) < 5e-4 ? 0 : r["test R2"], 3), bold: r.model.startsWith("least") },
  { text: f(r["fit time (s)"], 2) },
]);
table(s, ["Model (fit on full training set)", "Test RMSE", "Test R²", "Fit (s)"], mrows, { x: 6.6, y: 1.55, w: 6.1, colW: [2.95, 1.1, 1.0, 1.05], rowH: 0.45, fontSize: 13 });
card(s, 6.6, 4.6, 6.1, 1.4, C.background2, "model takeaway");
text(s, [
  { text: `Least squares explains ${pct(N.full_r2, 0)} of the variance in log delay`, options: { bold: true, breakLine: true } },
  { text: `Test RMSE ${f(N.full_rmse, 3)} vs ${f(N.models.find((r) => r.model === "mean only")["test RMSE"], 3)} for the mean. Regularising or compressing the features does not help, so plain least squares is the model we scale.` },
], { x: 6.85, y: 4.75, w: 5.6, h: 1.15, fontSize: 14 });
s.addNotes("Fit times use numpy lstsq (SVD-based) for least squares and PCR, and the normal equations for ridge. Every summary is solved with the same lstsq call, so all times on the next slides compare like with like.");

// 3. Sampling or sketching
pres.addSection({ title: "Scaling" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Scaling" });
title(s, "3 · Fewer rows: sampling and sketching");
text(s, [{ text: "We reduce rows only and keep all 108 columns fixed: n = 110,920 rows against d = 108 columns. Least squares sees the data only through DᵀD, with D = [A b].", options: {} }],
  { x: 0.6, y: 1.35, w: 5.3, h: 0.85, fontSize: 14 });
const methods = [
  ["Length-squared sampling (L21)", `pᵢ proportional to ‖[aᵢ bᵢ]‖², weight 1/(m pᵢ): the best AMM probabilities for DᵀD. Rows are uneven: the largest has ${i0(N.row_norms["max / median"])}× the median ‖row‖² (rare states and shapes).`, C.accent4],
  ["Gaussian sketch (L18, L22)", "S is m × n with N(0, 1/m) entries; solve min ‖SAx − Sb‖. Works for any data, but costs m·n·d to apply.", "9467BD"],
  ["Sparse hashed sketch (L15–16, L22)", "Each row is added with a random sign into one hashed bucket, like Count-Min. One pass over D.", C.accent5],
];
methods.forEach(([h, b, col], k) => {
  const y = 2.3 + k * 1.45;
  card(s, 0.6, y, 5.3, 1.3, C.background2, h);
  text(s, h, { x: 0.8, y: y + 0.1, w: 4.9, h: 0.35, fontSize: 15, bold: true, color: col });
  text(s, b, { x: 0.8, y: y + 0.45, w: 4.9, h: 0.8, fontSize: 12.5 });
});
figure(s, "plot1_rmse_vs_m.png", 6.15, 1.3, 6.6, 4.4, "Plot 1: test RMSE vs rows kept");
text(s, [
  { text: "Takeaway: ", options: { bold: true } },
  { text: `at m = 1,000 length-squared and the coreset add ${f(N.excess_1000['length-squared'], 3)} and ${f(N.excess_1000.coreset, 3)} to the full-model RMSE, uniform adds ${f(N.excess_1000.uniform, 3)}. By m = ${i0(m0)} every method is within ${f(100 * Math.max(...Object.values(C0).map((v) => v.excess_rmse)) / N.full_rmse, 1)}% of it.` },
], { x: 6.25, y: 5.8, w: 6.45, h: 0.95, fontSize: 13 });
s.addNotes("Each point is the median of 5 runs with new seeds; bars are min to max. Uniform draws m rows without replacement. The coreset curve is explained on slides 5 to 7. Sizes: 500, 1,000, 2,000, 5,000, 10,000, 20,000 rows.");

// 4. Time
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Scaling" });
title(s, "4 · Time: build + train against T_full");
figure(s, "plot2_time_vs_m.png", 0.5, 1.3, 6.9, 4.6, "Plot 2: time vs rows kept");
const sp = N.speedup;
const srow = (name, key) => [name, ...[1000, 5000, 20000].map((m) => ({ text: sp[key][m] >= 1 ? `${f(sp[key][m], 1)}×` : `${f(sp[key][m], 2)}×`, bold: key === "coreset" }))];
text(s, [{ text: "Speed-up = T_full ÷ (T_build + T_train), median of 5 runs", options: { bold: true } }], { x: 7.7, y: 1.35, w: 5.0, h: 0.35, fontSize: 13 });
table(s, ["Method", "m = 1k", "m = 5k", "m = 20k"], [
  srow("uniform", "uniform"), srow("length-squared", "length-squared"), srow("sparse sketch", "sparse sketch"),
  srow("coreset", "coreset"), srow("Gaussian sketch", "gaussian sketch"),
], { x: 7.7, y: 1.8, w: 5.0, colW: [2.45, 0.85, 0.85, 0.85], rowH: 0.4, fontSize: 13 });
bullets(s, [
  [{ text: `T_full = ${f(N.T_full, 2)} s `, bold: true }, { text: "(median of 5 full lstsq fits)." }],
  [{ text: "Sampling builds in milliseconds; ", bold: true }, { text: "training on the summary is what grows with m." }],
  [{ text: "The coreset pays for 5 rough fits ", bold: true }, { text: `and one pass of residuals: ${f(N.build_ratio_coreset_uniform, 1)}× the time of uniform at m = ${i0(m0)}.` }],
  [{ text: "The dense Gaussian sketch is slower than solving the full problem: ", bold: true }, { text: "L22's rule, a sketch must cost less to apply than the problem costs to solve." }],
], { x: 7.7, y: 4.4, w: 5.0, h: 2.5, fontSize: 13.5 });
s.addNotes("Times are wall-clock on one laptop and vary from run to run; the speed-up table is recomputed every time the notebook runs. Note: ridge via the normal equations took about 0.09 s on the full data, so a cheaper exact solver also exists. We kept one solver (lstsq) everywhere so every speed-up compares the same computation.");

// 5. Coreset: sensitivities
pres.addSection({ title: "Coreset" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Coreset" });
title(s, "5 · Coreset: rough models and sensitivities");
const steps = [
  ["1", "Five rough models", `Least squares on 5 uniform samples of 1,000 rows. Worst α = F(P, x̃ₜ)/opt = ${f(N.sens["worst alpha (max over runs)"], 2)} (median run ${f(N.sens["worst alpha (median over runs)"], 2)}).`],
  ["2", "Sensitivity of each row", "sᵢ = maxₜ [ fᵢ(x̃ₜ)/F(P, x̃ₜ) + 1/n ], fᵢ = squared residual; no clusters, so |G| = n."],
  ["3", "Sample and reweight", "m rows with pᵢ = sᵢ/S, weight 1/(m pᵢ); weighted least squares gives y*."],
];
steps.forEach(([k, h, b], j) => {
  const y = 1.4 + j * 1.2;
  s.addShape(pres.shapes.OVAL, { x: 0.6, y: y + 0.05, w: 0.5, h: 0.5, fill: { color: C.accent1 }, line: { color: C.accent1 }, objectName: `step ${k}` });
  text(s, k, { x: 0.6, y: y + 0.05, w: 0.5, h: 0.5, align: "center", valign: "middle", bold: true, fontSize: 16, color: C.text2 });
  text(s, h, { x: 1.3, y, w: 4.6, h: 0.35, bold: true, fontSize: 15, color: C.accent2 });
  text(s, b, { x: 1.3, y: y + 0.38, w: 4.6, h: 0.75, fontSize: 13 });
});
stat(s, 0.6, 5.15, 1.7, f(N.sens["total sensitivity S"], 2), "total sensitivity S", { size: 24 });
stat(s, 2.42, 5.15, 1.7, `${f(N.sens["max / median"], 0)}×`, "max sᵢ / median sᵢ", { size: 24 });
stat(s, 4.24, 5.15, 1.7, pct(N.sens["share of S in top 1% of rows"], 1), "of S in the top 1% of rows", { size: 24 });
figure(s, "sensitivity_hist.png", 6.2, 1.3, 6.55, 4.3, "Histogram of s_i / S on log axes");
text(s, [
  { text: "Takeaway: ", options: { bold: true } },
  { text: `sᵢ/S spans only about one decade and the top 1% of rows hold ${pct(N.sens['share of S in top 1% of rows'], 1)} of S, so no handful of rows dominates the loss. A coreset can beat uniform here, but only modestly.` },
], { x: 6.3, y: 5.75, w: 6.4, h: 1.05, fontSize: 13 });
s.addNotes("S is small (about 2.7) because the five rough models are already close to optimal (alpha under 1.2), so each s_i is close to the row's share of the loss plus 1/n. The rough models are refit in every repetition.");

// 6. Coreset: gaps
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Coreset" });
title(s, "6 · Coreset vs uniform: loss gaps");
figure(s, "plot3_gap_train.png", 0.5, 1.3, 6.1, 4.0, "Plot 3: training gap vs coreset size");
figure(s, "plot4_gap_test.png", 6.75, 1.3, 6.1, 4.0, "Plot 4: test gap vs coreset size");
const gr = N.gap_ratio;
const grVals = Object.values(gr);
stat(s, 0.6, 5.45, 3.9, `${f(Math.min(...grVals), 1)}–${f(Math.max(...grVals), 1)}×`, "smaller training gap than uniform, across all six sizes", { size: 26 });
stat(s, 4.72, 5.45, 3.9, `${pct(C0.coreset.gap_train)} vs ${pct(C0.uniform.gap_train)}`, `training gap at m = ${i0(m0)}, coreset vs uniform`, { size: 26 });
stat(s, 8.84, 5.45, 3.86, `${pct(C0.coreset.gap_test)} vs ${pct(C0.uniform.gap_test)}`, `test gap at m = ${i0(m0)} (full model: ${pct(N.base_test_gap, 2)})`, { size: 26 });
s.addNotes("Plot 3 is on the training set, which is what the coreset guarantee bounds. Plot 4 uses the per-row loss so the train and test sets are on one scale; the dashed line is the full model's own train-to-test gap, which no summary can go below. Both gaps fall roughly as 1/m.");

// 7. Coreset: parameters
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Coreset" });
title(s, "7 · Coreset vs uniform: model difference");
figure(s, "plot5_param_diff.png", 0.5, 1.3, 7.0, 4.6, "Plot 5: relative parameter difference vs coreset size");
const sl = N.slopes;
stat(s, 7.85, 1.45, 2.35, f(sl.coreset["plot 3 gap_train"], 2), "slope of Plot 3 (coreset, log–log)", { size: 28 });
stat(s, 10.35, 1.45, 2.35, f(sl.coreset["plot 5 param_diff"], 2), "slope of Plot 5 (coreset, log–log)", { size: 28 });
bullets(s, [
  [{ text: "Plot 5 falls about half as fast as Plot 3. ", bold: true }, { text: "For least squares F(P, y) − opt = ‖A(y − x*)‖², so the loss gap is the parameter error squared: slope ≈ −1 against ≈ −½." }],
  [{ text: `At m = ${i0(m0)}: `, bold: true }, { text: `‖y* − x*‖/‖x*‖ = ${f(C0.coreset.param_diff, 3)} (coreset) and ${f(C0.uniform.param_diff, 3)} (uniform).` }],
  [{ text: "The weights move more than the predictions: ", bold: true }, { text: "rare one-hot columns are seen by few sampled rows, so their weights are noisy while the loss barely changes." }],
], { x: 7.85, y: 3.05, w: 4.85, h: 3.8, fontSize: 14 });
s.addNotes(`Uniform slopes: Plot 3 ${f(sl.uniform["plot 3 gap_train"], 2)}, Plot 5 ${f(sl.uniform["plot 5 param_diff"], 2)}. Parameters are compared directly because least-squares weights have no symmetry or ordering problem.`);

// 8. Conclusion
pres.addSection({ title: "Conclusion" });
s = pres.addSlide({ masterName: "CONCLUSION_DARK", sectionTitle: "Conclusion" });
s.addText(`Use a ${i0(m0)}-row coreset: ${pct(m0 / N.n, 1)} of the training set`, { placeholder: "title" });
const cs = C0.coreset, un = C0.uniform, ls = C0["length-squared"];
const dstat = (x, big, label) => {
  card(s, x, 2.0, 2.85, 1.85, "1C2541", `conclusion ${label}`);
  text(s, big, { x: x + 0.2, y: 2.15, w: 2.45, h: 0.8, fontFace: THEME.headFontFace, fontSize: 30, bold: true, color: C.accent1, valign: "middle" });
  text(s, label, { x: x + 0.2, y: 2.95, w: 2.45, h: 0.85, fontSize: 13, color: C.background1 });
};
dstat(0.8, `+${pct(cs.rmse / N.full_rmse - 1, 2)}`, `test RMSE ${f(cs.rmse, 4)} vs ${f(N.full_rmse, 4)} (full)`);
dstat(3.83, `${f(cs.r2 - N.full_r2, 3)}`, `test R² ${f(cs.r2, 3)} vs ${f(N.full_r2, 3)} (full)`);
dstat(6.86, `${f(N.speedup.coreset[m0], 0)}×`, `faster: ${f(cs.t_total, 2)} s vs ${f(N.T_full, 2)} s, saving ${f(N.T_full - cs.t_total, 2)} s per fit`);
dstat(9.89, `${pct(1 - cs.excess_rmse / un.excess_rmse, 0)}`, `less excess test RMSE than uniform (${f(cs.excess_rmse, 4)} vs ${f(un.excess_rmse, 4)})`);
bullets(s, [
  [{ text: "Coreset vs uniform: ", bold: true, color: HEX.accent1 }, { text: `${f(gr[m0], 2)}× smaller training gap and ${pct(1 - cs.gap_test / un.gap_test, 0)} smaller test gap at m = ${i0(m0)}; it wins at every size.` }],
  [{ text: "Length-squared vs uniform: ", bold: true, color: HEX.accent1 }, { text: `${pct(1 - ls.excess_rmse / un.excess_rmse, 0)} less excess RMSE at m = ${i0(m0)} and ${f(N.speedup["length-squared"][m0], 0)}× faster than T_full, with no rough models to fit.` }],
  [{ text: "Caveats: ", bold: true, color: HEX.accent1 }, { text: "sensitivities are fairly flat here, so the wins are modest. The dense Gaussian sketch costs more than the full solve. Times are one laptop's." }],
], { x: 0.8, y: 4.3, w: 11.8, h: 2.6, fontSize: 15, color: C.background1 });
s.addNotes("The chosen size is the smallest where the coreset's median test RMSE is within 1% of the full model. Code and outputs: github.com/HardikGargg/dazzlingDataminers, folder endterm/.");

pres.writeFile({ fileName: OUTFILE }).then(async () => {
  const { applyTheme } = require(process.env.APPLY_THEME);
  await applyTheme(OUTFILE, THEME);
  console.log("wrote", OUTFILE);
});
