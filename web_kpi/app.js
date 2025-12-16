console.log("✅ app.js loaded", new Date().toLocaleString());

const DATA_PATH = "./web_shared/dashboard_data.json";

const fmtCompact = new Intl.NumberFormat("en-US", { notation: "compact", maximumFractionDigits: 2 });

function setText(id, v){
    const el = document.getElementById(id);
    if (el) el.textContent = v;
}

function uniqueSorted(arr){
    return Array.from(new Set(arr)).filter(Boolean).sort((a,b)=>a.localeCompare(b));
}

function moneyCompact(x){
    if (!Number.isFinite(x)) return "NA";
    return "$" + fmtCompact.format(x);
}

function pct01(x){
    if (!Number.isFinite(x)) return "—";
    return (x*100).toFixed(1) + "%";
}

function quantile(vals, q){
    const v = vals.filter(Number.isFinite).sort((a,b)=>a-b);
    if (!v.length) return NaN;
    const pos = (v.length - 1) * q;
    const base = Math.floor(pos);
    const rest = pos - base;
    if (v[base+1] === undefined) return v[base];
    return v[base] + rest * (v[base+1] - v[base]);
}

/* Tooltip */
const tooltip = d3.select("body")
    .append("div")
    .style("position","fixed")
    .style("z-index","9999")
    .style("pointer-events","none")
    .style("padding","10px 12px")
    .style("border-radius","12px")
    .style("background","rgba(10,14,22,.92)")
    .style("border","1px solid rgba(255,255,255,.16)")
    .style("color","rgba(234,241,255,.92)")
    .style("font","12px ui-sans-serif")
    .style("opacity",0);

function showTip(html, ev){
    tooltip.html(html)
        .style("left", (ev.clientX + 12) + "px")
        .style("top", (ev.clientY + 12) + "px")
        .style("opacity",1);
}
function moveTip(ev){
    tooltip.style("left", (ev.clientX + 12) + "px")
        .style("top", (ev.clientY + 12) + "px");
}
function hideTip(){ tooltip.style("opacity",0); }

/* Filters */
function applyFilters(companies){
    const sector = document.getElementById("sectorSelect").value;
    const industry = document.getElementById("industrySelect").value;
    const sbti = document.getElementById("sbtiSelect").value;

    return companies.filter(d => {
        const okSector = (sector === "All") ? true : d.sector === sector;
        const okIndustry = (industry === "All") ? true : d.industry === industry;
        const okSbti = (sbti === "all") ? true : String(d.sbti_present) === sbti;
        return okSector && okIndustry && okSbti;
    });
}

function buildGroups(filtered, threshold){
    const adopters = filtered.filter(d => d.sbti_present === 1 && Number.isFinite(d.sbti_prob_rf));
    const nonAdopters = filtered.filter(d => d.sbti_present === 0 && Number.isFinite(d.sbti_prob_rf));
    const expected = nonAdopters.filter(d => d.sbti_prob_rf >= threshold);
    return { adopters, nonAdopters, expected };
}

/* KPIs */
function renderKpis(filtered, groups){
    const total = filtered.length;
    const yes = filtered.filter(d=>d.sbti_present===1).length;
    const rate = total ? yes/total : 0;

    setText("kTotal", String(total));
    setText("kYes", String(yes));
    setText("kRate", pct01(rate));
    setText("kExpected", String(groups.expected.length));
}

/* Table */
function renderNextTable(groups){
    const top = [...groups.nonAdopters]
        .sort((a,b)=> (b.sbti_prob_rf || 0) - (a.sbti_prob_rf || 0))
        .slice(0, 15);

    const tbody = document.querySelector("#nextTable tbody");
    tbody.innerHTML = "";

    top.forEach((d, i) => {
        const capexInt = Number.isFinite(d.capex_intensity) ? (d.capex_intensity*100).toFixed(2) + "%" : "NA";
        const tr = document.createElement("tr");
        tr.innerHTML = `
      <td>${i+1}</td>
      <td>${d.company}</td>
      <td>${d.ticker}</td>
      <td>${d.sector}</td>
      <td>${Number.isFinite(d.sbti_prob_rf) ? d.sbti_prob_rf.toFixed(2) : "NA"}</td>
      <td>${moneyCompact(d.revenue_latest)}</td>
      <td>${moneyCompact(d.market_cap)}</td>
      <td>${capexInt}</td>
    `;
        tbody.appendChild(tr);
    });
}

/* Histogram */
function renderProbHist(groups){
    const svg = d3.select("#probHist");
    svg.selectAll("*").remove();

    const w = svg.node().getBoundingClientRect().width;
    const h = svg.node().getBoundingClientRect().height;
    const m = {top: 18, right: 14, bottom: 36, left: 44};
    const iw = w - m.left - m.right;
    const ih = h - m.top - m.bottom;

    const g = svg.append("g").attr("transform", `translate(${m.left},${m.top})`);

    const bins = d3.bin().domain([0,1]).thresholds(d3.range(0,1.001,0.05));
    const a = bins(groups.adopters.map(d=>d.sbti_prob_rf));
    const n = bins(groups.nonAdopters.map(d=>d.sbti_prob_rf));

    const maxY = d3.max([...a, ...n], b => b.length) || 1;

    const x = d3.scaleLinear().domain([0,1]).range([0, iw]);
    const y = d3.scaleLinear().domain([0, maxY]).nice().range([ih, 0]);

    g.append("g").selectAll("line")
        .data(y.ticks(4))
        .enter().append("line")
        .attr("x1",0).attr("x2",iw)
        .attr("y1",d=>y(d)).attr("y2",d=>y(d))
        .attr("stroke","rgba(28,45,74,.9)");

    g.selectAll("rect.non")
        .data(n)
        .enter().append("rect")
        .attr("x", d=>x(d.x0)+1)
        .attr("y", d=>y(d.length))
        .attr("width", d=>Math.max(1, x(d.x1)-x(d.x0)-2))
        .attr("height", d=>ih - y(d.length))
        .attr("rx",6)
        .attr("fill","rgba(255,77,136,.35)")
        .on("mousemove", (ev,d)=>{
            showTip(`<b>Non-adopters</b><br>Prob: ${d.x0.toFixed(2)}–${d.x1.toFixed(2)}<br>Count: <b>${d.length}</b>`, ev);
            moveTip(ev);
        })
        .on("mouseleave", hideTip);

    g.selectAll("rect.ad")
        .data(a)
        .enter().append("rect")
        .attr("x", d=>x(d.x0)+1)
        .attr("y", d=>y(d.length))
        .attr("width", d=>Math.max(1, x(d.x1)-x(d.x0)-2))
        .attr("height", d=>ih - y(d.length))
        .attr("rx",6)
        .attr("fill","rgba(74,163,255,.45)")
        .on("mousemove", (ev,d)=>{
            showTip(`<b>Adopters</b><br>Prob: ${d.x0.toFixed(2)}–${d.x1.toFixed(2)}<br>Count: <b>${d.length}</b>`, ev);
            moveTip(ev);
        })
        .on("mouseleave", hideTip);

    const ax = g.append("g").attr("transform", `translate(0,${ih})`)
        .call(d3.axisBottom(x).ticks(5));
    ax.selectAll("text").attr("fill","rgba(234,241,255,.82)").style("font-size","11px");
    ax.selectAll("path,line").attr("stroke","rgba(255,255,255,.18)");

    const ay = g.append("g").call(d3.axisLeft(y).ticks(4));
    ay.selectAll("text").attr("fill","rgba(234,241,255,.82)").style("font-size","11px");
    ay.selectAll("path,line").attr("stroke","rgba(255,255,255,.18)");
}

/* Feature profile panel (IQR + median dot) */
function renderFeaturePanel(svgId, groups, feature, formatter, useLog=false){
    const svg = d3.select(svgId);
    svg.selectAll("*").remove();

    const w = svg.node().getBoundingClientRect().width;
    const h = svg.node().getBoundingClientRect().height;
    const m = {top: 18, right: 12, bottom: 34, left: 140};
    const iw = w - m.left - m.right;
    const ih = h - m.top - m.bottom;

    const g = svg.append("g").attr("transform", `translate(${m.left},${m.top})`);

    const rows = [
        { name: "Adopters", arr: groups.adopters },
        { name: "Expected (no SBTi)", arr: groups.expected },
        { name: "Non-adopters", arr: groups.nonAdopters },
    ];

    const stats = rows.map(r => {
        const vals = r.arr.map(d=>d[feature]).filter(Number.isFinite);
        const t = useLog ? vals.map(v => (v>0 ? Math.log10(v) : NaN)) : vals;
        return {
            name: r.name,
            n: vals.length,
            q1: quantile(t, 0.25),
            med: quantile(t, 0.50),
            q3: quantile(t, 0.75),
            rawMed: quantile(vals, 0.50),
            rawQ1: quantile(vals, 0.25),
            rawQ3: quantile(vals, 0.75),
        };
    });

    const all = stats.flatMap(s => [s.q1,s.med,s.q3]).filter(Number.isFinite);
    const minX = (d3.min(all) ?? 0);
    const maxX = (d3.max(all) ?? 1);

    const x = d3.scaleLinear().domain([minX, maxX]).nice().range([0, iw]);
    const y = d3.scaleBand().domain(stats.map(d=>d.name)).range([0, ih]).padding(0.38);

    g.append("g").selectAll("line")
        .data(x.ticks(5))
        .enter().append("line")
        .attr("y1",0).attr("y2",ih)
        .attr("x1",d=>x(d)).attr("x2",d=>x(d))
        .attr("stroke","rgba(28,45,74,.9)");

    g.selectAll("rect.band")
        .data(stats)
        .enter().append("rect")
        .attr("x", d=>x(d.q1))
        .attr("y", d=>y(d.name))
        .attr("width", d=>Math.max(1, x(d.q3)-x(d.q1)))
        .attr("height", y.bandwidth())
        .attr("rx", 14)
        .attr("fill", "rgba(255,255,255,.06)")
        .attr("stroke", "rgba(255,255,255,.10)")
        .on("mousemove", (ev,d)=>{
            showTip(
                `<b>${d.name}</b><br>
         n=${d.n}<br>
         Median: <b>${formatter(d.rawMed)}</b><br>
         IQR: ${formatter(d.rawQ1)} – ${formatter(d.rawQ3)}`,
                ev
            );
            moveTip(ev);
        })
        .on("mouseleave", hideTip);

    g.selectAll("circle.med")
        .data(stats)
        .enter().append("circle")
        .attr("cx", d=>x(d.med))
        .attr("cy", d=>y(d.name)+y.bandwidth()/2)
        .attr("r", 7)
        .attr("fill", "rgba(22,224,255,.92)");

    const ay = g.append("g").call(d3.axisLeft(y).tickSizeOuter(0));
    ay.selectAll("text").attr("fill","rgba(234,241,255,.84)").style("font-size","12px");
    ay.selectAll("path,line").attr("stroke","rgba(255,255,255,.18)");

    const ax = g.append("g").attr("transform", `translate(0,${ih})`)
        .call(d3.axisBottom(x).ticks(5));
    ax.selectAll("text").attr("fill","rgba(234,241,255,.82)").style("font-size","11px");
    ax.selectAll("path,line").attr("stroke","rgba(255,255,255,.18)");
}

/* Sector gap */
function renderSectorGap(filtered, threshold){
    const svg = d3.select("#sectorGap");
    svg.selectAll("*").remove();

    const w = svg.node().getBoundingClientRect().width;
    const h = svg.node().getBoundingClientRect().height;
    const m = {top: 18, right: 14, bottom: 44, left: 200};
    const iw = w - m.left - m.right;
    const ih = h - m.top - m.bottom;

    const g = svg.append("g").attr("transform", `translate(${m.left},${m.top})`);

    const bySector = d3.groups(filtered, d=>d.sector || "Unknown").map(([sector, arr]) => {
        const total = arr.length;
        const actual = total ? (arr.filter(d=>d.sbti_present===1).length / total) : 0;

        const non = arr.filter(d=>d.sbti_present===0 && Number.isFinite(d.sbti_prob_rf));
        const expected = non.length ? (non.filter(d=>d.sbti_prob_rf >= threshold).length / non.length) : 0;

        return { sector, total, actual, expected, gap: expected - actual };
    })
        .sort((a,b)=>d3.descending(Math.abs(a.gap), Math.abs(b.gap)))
        .slice(0, 16);

    const y = d3.scaleBand().domain(bySector.map(d=>d.sector)).range([0, ih]).padding(0.34);
    const x = d3.scaleLinear()
        .domain(d3.extent(bySector, d=>d.gap).map(v=>v*1.2))
        .nice()
        .range([0, iw]);

    g.append("line")
        .attr("x1", x(0)).attr("x2", x(0))
        .attr("y1", 0).attr("y2", ih)
        .attr("stroke", "rgba(255,255,255,.22)");

    g.selectAll("line.seg")
        .data(bySector)
        .enter().append("line")
        .attr("x1", x(0))
        .attr("x2", d=>x(d.gap))
        .attr("y1", d=>y(d.sector)+y.bandwidth()/2)
        .attr("y2", d=>y(d.sector)+y.bandwidth()/2)
        .attr("stroke", "rgba(255,255,255,.12)")
        .attr("stroke-width", 6)
        .attr("stroke-linecap", "round");

    g.selectAll("circle.dot")
        .data(bySector)
        .enter().append("circle")
        .attr("cx", d=>x(d.gap))
        .attr("cy", d=>y(d.sector)+y.bandwidth()/2)
        .attr("r", 7)
        .attr("fill", d => d.gap >= 0 ? "rgba(74,163,255,.90)" : "rgba(255,77,136,.86)")
        .on("mousemove", (ev,d)=>{
            showTip(
                `<b>${d.sector}</b><br>
         Total: <b>${d.total}</b><br>
         Actual adoption: <b>${(d.actual*100).toFixed(1)}%</b><br>
         Expected (≥ ${threshold.toFixed(2)}): <b>${(d.expected*100).toFixed(1)}%</b><br>
         Gap: <b>${(d.gap*100).toFixed(1)}%</b>`,
                ev
            );
            moveTip(ev);
        })
        .on("mouseleave", hideTip);

    const ay = g.append("g").call(d3.axisLeft(y).tickSizeOuter(0));
    ay.selectAll("text").attr("fill","rgba(234,241,255,.82)").style("font-size","11px");
    ay.selectAll("path,line").attr("stroke","rgba(255,255,255,.18)");

    const ax = g.append("g").attr("transform", `translate(0,${ih})`)
        .call(d3.axisBottom(x).ticks(5).tickFormat(d=>`${(d*100).toFixed(0)}%`));
    ax.selectAll("text").attr("fill","rgba(234,241,255,.82)").style("font-size","11px");
    ax.selectAll("path,line").attr("stroke","rgba(255,255,255,.18)");
}

/* Refresh */
function refresh(payload){
    const threshold = parseFloat(document.getElementById("threshold").value);
    setText("thresholdVal", threshold.toFixed(2));

    const filtered = applyFilters(payload.companies);
    const groups = buildGroups(filtered, threshold);

    renderKpis(filtered, groups);
    renderNextTable(groups);
    renderProbHist(groups);

    renderFeaturePanel("#featRevenue", groups, "revenue_latest", moneyCompact, true);
    renderFeaturePanel("#featMcap", groups, "market_cap", moneyCompact, true);
    renderFeaturePanel("#featCapexInt", groups, "capex_intensity",
        (x)=> Number.isFinite(x) ? (x*100).toFixed(2) + "%" : "NA",
        false
    );

    renderSectorGap(filtered, threshold);
}

async function init(){
    const payload = await d3.json(DATA_PATH);

    setText("lastRefresh", new Date().toLocaleString());
    setText("rows", String(payload.meta.rows));
    setText("auc", String(payload.kpi.rf_auc ?? "NA"));
    setText("modePill", payload.meta?.mode ?? "—");
    setText("sourceLine", `Source: ${payload.meta?.source ?? "—"}`);

    // dropdowns
    const sectors = uniqueSorted(payload.companies.map(d=>d.sector));
    const industries = uniqueSorted(payload.companies.map(d=>d.industry));

    const sectorSelect = document.getElementById("sectorSelect");
    const industrySelect = document.getElementById("industrySelect");

    sectorSelect.innerHTML = `<option value="All">All</option>` + sectors.map(s=>`<option value="${s}">${s}</option>`).join("");
    industrySelect.innerHTML = `<option value="All">All</option>` + industries.map(s=>`<option value="${s}">${s}</option>`).join("");

    // listeners
    sectorSelect.addEventListener("change", () => refresh(payload));
    industrySelect.addEventListener("change", () => refresh(payload));
    document.getElementById("sbtiSelect").addEventListener("change", () => refresh(payload));
    document.getElementById("threshold").addEventListener("input", () => refresh(payload));
    window.addEventListener("resize", () => refresh(payload));

    document.getElementById("resetBtn").addEventListener("click", () => {
        sectorSelect.value = "All";
        industrySelect.value = "All";
        document.getElementById("sbtiSelect").value = "all";
        document.getElementById("threshold").value = "0.30";
        refresh(payload);
    });

    refresh(payload);
}

init();
