"use strict";
const $ = (id) => document.getElementById(id);
const names = { raisin: "Raisin", bean: "Dry Bean" };
const cases = Object.fromEntries(
  Array.from($("case").options, (x) => [x.value, x.text]),
);
const pct = (x) => (x * 100).toFixed(1) + "%";
const num = (x) =>
  x !== 0 && (Math.abs(x) < 0.0001 || Math.abs(x) >= 1e6)
    ? x.toExponential(2)
    : Number(x.toPrecision(4)).toLocaleString("en-US", {
        maximumSignificantDigits: 4,
      });
const p = (x) => x.toFixed(4);
const mark = (x) =>
  `<span class="badge ${x <= 0.05 ? "pass" : ""}">${p(x)}</span>`;
let current,
  benchmark,
  generation = 0;
function error(e) {
  $("error").hidden = false;
  $("error").textContent = e.message;
}
// Keep original JSON bytes, including integral floats, for exact Python replay.
const responses = new WeakMap();
async function api(url, body) {
  const response = await fetch(
    "/api/" + url,
    body
      ? {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        }
      : {},
  );
  const raw = await response.text();
  const data = JSON.parse(raw);
  responses.set(data, raw);
  if (!response.ok) throw Error(data.error || "Request failed.");
  return data;
}
function download(file, data) {
  const url = URL.createObjectURL(
    new Blob([responses.get(data)], { type: "application/json" }),
  );
  const a = document.createElement("a");
  a.href = url;
  a.download = file;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
}
function custom() {
  const flag = $("dataset").value === "custom";
  for (const node of document.querySelectorAll(".demo,.custom"))
    node.hidden = node.classList.contains("custom") !== flag;
}
async function csv(id) {
  const file = $(id).files[0];
  if (!file || file.size > 100000)
    throw Error("Choose both CSV files, each up to 100 KB.");
  return new TextDecoder("utf-8", { fatal: true, ignoreBOM: true }).decode(
    await file.arrayBuffer(),
  );
}
async function run(e) {
  e?.preventDefault();
  const token = ++generation;
  $("run").disabled = true;
  $("error").hidden = true;
  $("output").textContent = "Calibrating 1,199 permutations…";
  try {
    const seed = +$("seed").value,
      dataset = $("dataset").value;
    const input =
      dataset === "custom"
        ? {
            seed,
            reference: await csv("reference"),
            incoming: await csv("incoming"),
          }
        : { seed, dataset, case: $("case").value, n: +$("size").value };
    const r = await api("review", input);
    if (token === generation) show(r, input);
  } catch (e) {
    if (token === generation) {
      $("output").textContent = "";
      error(e);
    }
  } finally {
    $("run").disabled = false;
  }
}
$("dataset").onchange = custom;
$("controls").onsubmit = run;
$("controls").oninput = () => {
  generation++;
  current = null;
  $("error").hidden = true;
  $("output").innerHTML =
    '<p class="notice">Run the comparison to apply your changes.</p>';
};
function show(r, input) {
  current = r;

  const ranked = r.features
    .map((f, i) => ({ ...f, i }))
    .sort((a, b) => b.ks - a.ks);
  $("output").innerHTML = `
 <div class="heading"><div><div class="eyebrow">${r.title} · Seed ${r.seed}</div>
 <h1>${r.alarm ? "Shift detected" : "No shift detected"}</h1>
 <p>${r.description}</p>
 <p>${r.methods.filter((x) => x.holm <= 0.05).length} of 3 tests passed Holm correction at 5%. ${r.alarm ? "" : "Small effects may go undetected."}</p></div>
 <div class="actions"><button id="save" ${input ? "" : "disabled"}>${input ? "Save report" : "Saved"}</button><button id="export">Export JSON ↓</button></div></div>
 <div class="grid"><article class="panel" id="distribution"></article>
 <article class="panel"><div class="split"><h2>Feature ranking</h2><span class="quiet">KS distance</span></div>
 <div class="rank">${ranked.map((f) => `<button data-field="${f.i}"><span>${f.name}</span><span class="track"><i style="width:${100 * f.ks}%"></i></span><b>${f.ks.toFixed(3)}</b></button>`).join("")}</div>
 <div class="meta quiet">Select a feature to inspect its distribution. Bars show the largest gap between cumulative proportions on a 0–1 scale.</div></article></div>
 <div class="grid even"><article class="panel">
 <div class="split"><h2>Two-sample tests</h2><span class="badge">α = 0.05</span></div>
 <div class="scroll"><table><thead><tr><th>Method</th><th>Score</th><th>Cutoff</th><th>Raw p</th><th>Holm p</th></tr></thead>
 <tbody>${r.methods.map((m) => `<tr><td>${m.name}</td><td>${p(m.stat)}</td><td>${p(m.critical)}</td><td>${p(m.p)}</td><td>${mark(m.holm)}</td></tr>`).join("")}</tbody></table></div>
 <p>Each cutoff is the individual 5% boundary. A score must exceed it before correction. Only Holm p ≤ 0.05 triggers the alarm. Values are rounded for display.</p></article>
 <article class="panel" id="slices"></article></div>
 <details class="panel"><summary>How to read this report</summary>
 <p>Max KS compares individual distributions and takes the largest distance. Gaussian MMD² compares the joint distribution using all columns. Kernel AUC measures how well a kernel ridge classifier distinguishes the two groups on ${Math.ceil(r.n / 2) + Math.ceil(r.m / 2)} held-out rows. Chance AUC is 0.5.</p>
 <p>Each test uses ${r.reps.toLocaleString("en-US")} random label permutations plus the observed labels. Kernel AUC permutes held-out labels only. This requires exchangeability under the null. Repeated looks and re-running seeds can inflate false alarms. See Benchmark for measured rates.</p>
 <p>Feature p compares one KS distance with the maximum across all features. Each slice repeats that correction over the remaining columns, then doubles p for two slices. Slices with fewer than eight rows on either side are withheld. These diagnostics are separate from the global alarm. The cut uses ${r.source.dataset === "custom" ? "the pooled median" : "the median of a separate development sample"}.</p>
 <p>${r.credit}</p></details>`;
  document
    .querySelectorAll("[data-field]")
    .forEach((b) => (b.onclick = () => inspect(+b.dataset.field)));
  inspect(ranked[0].i);
  $("export").onclick = () =>
    download("soundings-" + r.source.dataset + "-" + r.seed + ".json", r);
  $("save").onclick = async (e) => {
    const button = e.currentTarget;
    button.disabled = true;
    try {
      await api("reports", input);
      button.textContent = "Saved";
    } catch (e) {
      button.disabled = false;
      error(e);
    }
  };
}
function inspect(i) {
  const r = current,
    f = r.features[i];
  document
    .querySelectorAll("[data-field]")
    .forEach((b) => b.setAttribute("aria-pressed", +b.dataset.field === i));
  $("distribution").innerHTML = `
 <div class="split"><h2>${f.name}</h2><div class="legend"><span>Reference · ${r.n}</span><span>Incoming · ${r.m}</span></div></div>
 <div class="stats">${[
   ["Ref. mean", f.mean_a],
   ["Inc. mean", f.mean_b],
   ["Mean change", f.mean_b - f.mean_a],
   ["Adjusted p", f.adjusted],
 ]
   .map(
     ([t, x], j) =>
       `<div><small>${t}</small><b>${j === 2 && x > 0 ? "+" : ""}${j === 3 ? p(x) : num(x)}</b></div>`,
   )
   .join("")}</div>
 ${histogram(f, r)}<p id="tip">Share of rows in each bin · Hover or focus a bar for counts.</p>`;
  const field =
    i ||
    r.features
      .map((_, k) => k)
      .slice(1)
      .sort((j, k) => r.features[k].ks - r.features[j].ks)[0];
  $("slices").innerHTML =
    `<div class="split"><h2>Slice evidence</h2><span class="badge">${r.features[field].name}</span></div>
 <div class="scroll"><table><thead><tr><th>${r.features[0].name}</th><th>Ref / Inc</th><th>Δ mean</th><th>KS</th><th>Adj. p</th></tr></thead>
 <tbody>${r.slices.map((s, j) => `<tr><td>${j ? ">" : "≤"} ${r.cut}</td><td>${s.n} / ${s.m}</td>${s.ks ? `<td>${num(s.delta[field - 1])}</td><td>${s.ks[field - 1].toFixed(3)}</td><td>${mark(s.adjusted[field - 1])}</td>` : '<td colspan="3">Too few rows</td>'}</tr>`).join("")}</tbody></table></div>
 <p>${i ? "" : r.features[0].name + " defines slices, so the next feature is shown. "}Mean change is incoming minus reference. Diagnostic p adjusts for features and both slices. Select another feature above to compare.</p>`;
  for (const bin of document.querySelectorAll(".bin")) {
    bin.onfocus = bin.onmouseenter = () =>
      ($("tip").textContent = bin.getAttribute("aria-label"));
  }
}
function histogram(f, r) {
  const n = f.reference.length,
    step = 600 / n;
  const a = f.reference.map((v) => v / r.n),
    b = f.incoming.map((v) => v / r.m);
  const peak = Math.ceil(Math.max(...a, ...b) * 20) / 20;
  let chart =
    '<svg class="figure" viewBox="0 0 676 228" role="group" aria-label="Paired histogram">';
  for (let i = 0; i <= 4; i++) {
    const y = 190 - 44 * i;
    chart += `<path d="M48 ${y}H648" stroke="#dce4df" stroke-dasharray="${i ? "3 4" : "0"}"/><text x="40" y="${y + 4}" text-anchor="end">${+(25 * peak * i).toFixed(1)}%</text>
 <text x="${48 + 150 * i}" y="214" text-anchor="middle">${num(f.edges[(n * i) / 4])}</text>`;
  }
  a.forEach((v, i) => {
    const x = 48 + i * step;
    const label = `${num(f.edges[i])} – ${num(f.edges[i + 1])} · Reference ${f.reference[i]} (${pct(v)}) · Incoming ${f.incoming[i]} (${pct(b[i])})`;
    chart += `<g class="bin" tabindex="0" aria-label="${label}"><rect x="${x}" y="10" width="${step}" height="180" fill="transparent"/>`;
    for (const [j, value] of [v, b[i]].entries()) {
      const h = (value * 176) / peak;
      chart += `<rect x="${x + 2 + j * step * 0.44}" y="${190 - h}" width="${step * 0.41}" height="${h}" rx="2" fill="${j ? "#d56b3e" : "#008975"}" opacity=".93"/>`;
    }
    chart += "</g>";
  });
  return chart + "</svg>";
}
function interval(s) {
  return `${pct(s.rate)}<small>${pct(s.lo)} – ${pct(s.hi)}</small>`;
}
function bench() {
  const name = $("benchData").value,
    n = +$("benchN").value;
  const rows = benchmark.power.filter((r) => r.dataset === name && r.n === n);
  const series = benchmark.sequential[name];
  const local = rows.find((x) => x.case === "local");
  const last = series.repeated.at(-1),
    budget = series.budgeted.at(-1);
  $("evidence").innerHTML = `
 <article class="panel">
 <div class="split"><h2>Rejection rates</h2><span class="quiet">300 trials per row · 95% Wilson intervals</span></div>
 <div class="scroll"><table><thead><tr><th>Comparison</th>${benchmark.methods.map((x) => `<th>${x}</th>`).join("")}</tr></thead>
 <tbody>${rows.map((r) => `<tr><td>${cases[r.case]}</td>${r.tests.map((s) => `<td title="${s.hits} of ${s.total}">${interval(s)}<span class="track"><i style="width:${s.rate * 100}%"></i></span></td>`).join("")}</tr>`).join("")}</tbody></table></div>
 <p>Random split estimates false positives. The three individual tests use 5% each. The final column applies Holm across all three. Offsets add 0.35 or 0.80 SD to Extent. Broken dependence shuffles only Perimeter. The variety split compares real groups, with class labels withheld.</p>
 <div class="meta"><div><b>Lower-area offset</b> · The slice test localized the +1 SD Extent change in ${local.lower_extent.hits} of 300 draws (${pct(local.lower_extent.rate)}). ${local.eligible} draws had enough rows.</div></div>
 </article>
 <div class="grid"><article class="panel">
 <div class="split"><h2>At least one false alarm</h2><span class="quiet">Fixed n = 32 per side</span></div>
 <div class="legend"><span>Budgeted · 0.5% per look</span><span>Repeated · 5% per look</span></div>
 ${curve(series)}
 <p>400 null streams with the same reference throughout each stream. After ten looks, ${last.hits} streams raised an alarm at 5% per look versus ${budget.hits} with the 5% budget split ten ways.</p>
 <details><summary>See all ten looks with 95% intervals</summary><div class="scroll"><table><tr><th>Look</th><th>Budgeted</th><th>Repeated</th></tr>${series.repeated.map((x, i) => `<tr><td>${i + 1}</td><td>${interval(series.budgeted[i])}</td><td>${interval(x)}</td></tr>`).join("")}</table></div></details>
 </article><article class="panel"><h2>Reading the evidence</h2>
 <h3>What the sample supports</h3><p>Per variety, 100 development rows set the scale and slice boundary. We resample the remaining 350 without replacement within a comparison. Intervals quantify simulation error conditional on these two datasets. The same rows recur across trials.</p>
 <h3>Where power drops</h3><p>Small offsets are hard to see with few rows. KS misses changes in associations. The classifier loses half its rows to training. The natural variety split is unusually easy and tells us little about operational drift.</p>
 <h3>Monitoring limits</h3><p>Incoming rows may repeat across looks. A 10-look budget does not cover continuous monitoring. With 599 random permutations, the first Holm threshold for a budgeted look is the smallest attainable p, 1/600. The review uses 1,199 permutations.</p></article></div>`;
}
function curve(data) {
  let svg =
    '<svg class="figure" viewBox="0 0 604 238" role="img" aria-label="Cumulative share of null streams with a false alarm">';
  for (let i = 0; i <= 5; i++) {
    const y = 202 - 36 * i;
    svg += `<path d="M42 ${y}H520" stroke="#dce4df"/><text x="36" y="${y + 4}" text-anchor="end">${i * 5}%</text>`;
  }
  for (let i = 0; i < 10; i++)
    svg += `<text text-anchor="middle" x="${42 + 53 * i}" y="225">${i + 1}</text>`;
  for (const [key, color] of [
    ["budgeted", "#008975"],
    ["repeated", "#d56b3e"],
  ]) {
    const points = data[key].map((s, i) => [42 + 53 * i, 202 - s.rate * 720]);
    svg += `<polyline points="${points.join(" ")}" stroke="${color}" stroke-width="3" fill="none"/>`;
    points.forEach(
      ([x, y]) =>
        (svg += `<circle cx="${x}" cy="${y}" r="4" fill="${color}"/>`),
    );
    svg += `<text x="532" y="${points.at(-1)[1] + 4}">${pct(data[key].at(-1).rate)}</text>`;
  }
  return svg + "</svg>";
}
async function page(name) {
  $("error").hidden = true;
  document.querySelectorAll("[data-page]").forEach((b) => {
    const active = b.dataset.page === name;
    if (active) b.setAttribute("aria-current", "page");
    else b.removeAttribute("aria-current");
    $(b.dataset.page).hidden = !active;
  });
  try {
    if (name === "bench") {
      benchmark ??= await api("evaluation");
      $("bench").innerHTML =
        `<div class="heading"><div><div class="eyebrow">Held-out evaluation</div><h1>Detection power</h1></div>
 <div class="actions"><label>Dataset<select id="benchData"><option value="raisin">Raisin</option><option value="bean">Dry Bean</option></select></label>
 <label>Rows per side<select id="benchN"><option>32</option><option>64</option><option>128</option></select></label>
 <button id="benchExport">Export JSON ↓</button></div></div><div id="evidence"></div>`;
      $("benchData").value = names[current?.source.dataset]
        ? current.source.dataset
        : "raisin";
      $("benchN").value = current?.source.n || 64;
      $("benchData").onchange = $("benchN").onchange = bench;
      $("benchExport").onclick = () => download("evaluation.json", benchmark);
      bench();
    }
    if (name === "saved") {
      const reports = await api("reports");
      $("saved").innerHTML =
        `<div class="heading"><div><div class="eyebrow">Local archive</div><h1>Saved reports</h1><p>Aggregate results only. Original CSV files are needed for exact replay.</p></div></div>` +
        (reports.length
          ? reports
              .map(
                (r) =>
                  `<button class="panel saved split" data-report="${r.id}"><span>${r.title} · ${r.id.slice(0, 8)}</span><span class="quiet">${r.created} UTC →</span></button>`,
              )
              .join("")
          : '<p class="panel">Choose Save report after a comparison to keep it here.</p>');
      document.querySelectorAll("[data-report]").forEach(
        (b) =>
          (b.onclick = async () => {
            try {
              const r = await api("reports/" + b.dataset.report);
              generation++;
              $("controls").reset();
              $("dataset").value = r.source.dataset;
              $("seed").value = r.seed;
              if (r.source.case) {
                $("case").value = r.source.case;
                $("size").value = r.n;
              }
              custom();
              show(r, null);
              page("review");
            } catch (e) {
              error(e);
            }
          }),
      );
    }
  } catch (e) {
    error(e);
  }
}
document
  .querySelectorAll("[data-page]")
  .forEach((b) => (b.onclick = () => page(b.dataset.page)));
run();
