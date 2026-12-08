"""
Athenura Insurance Claims Analytics - Phase 2
Builds a self-contained, zero-dependency 5-page interactive HTML dashboard
matching PRD Section 7 (Executive Overview, Claims Status, Claim Amount,
Processing Time, Anomaly Analysis).
"""

import json
from pathlib import Path
import pandas as pd


def main() -> None:
    base_dir = Path(__file__).resolve().parent
    clean_csv = (
        base_dir.parent
        / "Athenura_Phase1_EDA_Final_Submission"
        / "vehicle_claims_cleaned.csv"
    )
    synth_csv = base_dir / "synthetic_claim_status_supplement.csv"
    out_html = base_dir / "Dashboard" / "Athenura_Claims_Interactive_Dashboard.html"
    out_html.parent.mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(clean_csv)
    df["claim_id"] = range(1, len(df) + 1)
    synth = pd.read_csv(synth_csv)
    merged = df.merge(synth, on="claim_id", how="left")

    # Compact record-level JSON for interactive filtering by Year and Maker
    # Group by (claim_year, Maker, claim_size_category, synthetic_claim_status, anomaly_reason, delayed_flag, Label)
    # so client-side filtering is instant (< 5,000 aggregated rows instead of 53,765).
    agg = (
        merged.groupby(
            [
                "claim_year",
                "Maker",
                "Bodytype",
                "Fuel_type",
                "claim_size_category",
                "synthetic_claim_status",
                "anomaly_reason",
                "delayed_flag",
                "Label",
                "is_outlier_iqr",
                "is_extreme_repair_hours",
            ],
            dropna=False,
        )
        .agg(
            n=("claim_id", "count"),
            req_sum=("claim_amount", "sum"),
            paid_sum=("synthetic_approved_amount", "sum"),
            proc_sum=("processing_days", "sum"),
        )
        .reset_index()
    )

    records = []
    for r in agg.itertuples(index=False):
        records.append(
            {
                "y": int(r.claim_year),
                "m": str(r.Maker),
                "b": str(r.Bodytype),
                "f": str(r.Fuel_type),
                "sz": str(r.claim_size_category),
                "st": str(r.synthetic_claim_status),
                "ar": str(r.anomaly_reason),
                "dl": int(r.delayed_flag),
                "lb": int(r.Label),
                "iqr": int(r.is_outlier_iqr),
                "eh": int(r.is_extreme_repair_hours),
                "n": int(r.n),
                "req": round(float(r.req_sum), 2),
                "paid": round(float(r.paid_sum) if pd.notna(r.paid_sum) else 0.0, 2),
                "proc": round(float(r.proc_sum), 2),
            }
        )

    # Top 10 issues overall
    top_issues = (
        merged.groupby("issue")
        .agg(n=("claim_id", "count"), req=("claim_amount", "sum"), avg=("claim_amount", "mean"))
        .sort_values("req", ascending=False)
        .head(10)
        .reset_index()
    )
    issues_data = [
        {"issue": r.issue, "n": int(r.n), "req": round(float(r.req), 2), "avg": round(float(r.avg), 2)}
        for r in top_issues.itertuples(index=False)
    ]

    # Top 40 flagged records for Anomaly Review Table
    flagged = (
        merged[(merged["is_outlier_iqr"] == 1) | (merged["is_extreme_repair_hours"] == 1)]
        .sort_values(["claim_amount", "repair_hours"], ascending=[False, False])
        .head(40)
    )
    flagged_data = [
        {
            "id": int(r.claim_id),
            "year": int(r.claim_year),
            "maker": str(r.Maker),
            "model": str(r.Genmodel),
            "issue": str(r.issue),
            "amt": round(float(r.claim_amount), 2),
            "hrs": round(float(r.repair_hours), 1),
            "days": int(r.processing_days),
            "z": round(float(r.zscore_amount), 2),
            "reason": str(r.anomaly_reason),
            "eh": int(r.is_extreme_repair_hours),
            "label": int(r.Label),
        }
        for r in flagged.itertuples(index=False)
    ]

    # Processing days distribution (0..32)
    proc_dist = (
        merged.groupby("processing_days")["claim_id"]
        .count()
        .reset_index()
        .sort_values("processing_days")
    )
    proc_dist_data = [
        {"days": int(r.processing_days), "n": int(r.claim_id)}
        for r in proc_dist.itertuples(index=False)
    ]

    years = sorted(merged["claim_year"].unique().tolist())
    makers = sorted(merged["Maker"].value_counts().head(20).index.tolist())

    payload = {
        "records": records,
        "issues": issues_data,
        "flagged": flagged_data,
        "procDist": proc_dist_data,
        "years": [int(y) for y in years],
        "makers": makers,
    }

    html_template = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Athenura Insurance Claims Analytics — 5-Page PRD Dashboard</title>
<style>
  :root {
    --navy: #1D3557;
    --blue: #457B9D;
    --teal: #2A9D8F;
    --gold: #E9C46A;
    --orange: #F4A261;
    --coral: #E76F51;
    --bg: #F8FAFC;
    --card: #FFFFFF;
    --border: #E2E8F0;
    --text: #1E293B;
    --muted: #64748B;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; font-family: 'Segoe UI', system-ui, -apple-system, sans-serif; }
  body { background: var(--bg); color: var(--text); }
  header {
    background: linear-gradient(135deg, #1D3557 0%, #2B4C7E 100%);
    color: #fff;
    padding: 18px 28px;
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 14px;
  }
  header h1 { font-size: 1.35rem; font-weight: 700; letter-spacing: 0.2px; }
  header p { font-size: 0.82rem; color: #CBD5E1; margin-top: 3px; }
  .filters { display: flex; gap: 10px; align-items: center; flex-wrap: wrap; }
  .filters label { font-size: 0.78rem; color: #CBD5E1; }
  .filters select {
    padding: 6px 10px; border-radius: 6px; border: 1px solid #475569;
    background: #0F172A; color: #F8FAFC; font-size: 0.84rem;
  }
  nav.tabs {
    display: flex; gap: 6px; padding: 12px 28px 0;
    background: #FFFFFF; border-bottom: 1px solid var(--border); overflow-x: auto;
  }
  nav.tabs button {
    padding: 10px 16px; border: none; background: transparent; cursor: pointer;
    font-size: 0.88rem; font-weight: 600; color: var(--muted);
    border-bottom: 3px solid transparent; transition: all 0.15s; white-space: nowrap;
  }
  nav.tabs button:hover { color: var(--navy); }
  nav.tabs button.active { color: var(--navy); border-bottom-color: var(--teal); }
  main { max-width: 1360px; margin: 20px auto; padding: 0 24px 40px; }
  .banner {
    background: #EFF6FF; border-left: 4px solid var(--blue);
    padding: 10px 14px; border-radius: 6px; font-size: 0.82rem;
    color: #1E3A8A; margin-bottom: 18px;
  }
  .banner.warn { background: #FFF7ED; border-left-color: var(--coral); color: #7C2D12; }
  .kpi-grid {
    display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
    gap: 14px; margin-bottom: 20px;
  }
  .kpi {
    background: var(--card); border: 1px solid var(--border); border-radius: 10px;
    padding: 16px 18px; box-shadow: 0 1px 2px rgba(15,23,42,0.04);
  }
  .kpi .label { font-size: 0.76rem; color: var(--muted); text-transform: uppercase; letter-spacing: 0.5px; }
  .kpi .val { font-size: 1.55rem; font-weight: 700; color: var(--navy); margin-top: 6px; }
  .kpi .sub { font-size: 0.76rem; color: var(--muted); margin-top: 4px; }
  .grid-2 { display: grid; grid-template-columns: repeat(auto-fit, minmax(440px, 1fr)); gap: 18px; margin-bottom: 18px; }
  .card {
    background: var(--card); border: 1px solid var(--border); border-radius: 10px;
    padding: 18px; box-shadow: 0 1px 2px rgba(15,23,42,0.04);
  }
  .card h3 { font-size: 0.98rem; color: var(--navy); margin-bottom: 12px; }
  .bar-row { display: grid; grid-template-columns: 150px 1fr 90px; align-items: center; gap: 10px; margin-bottom: 8px; font-size: 0.82rem; }
  .bar-track { background: #F1F5F9; border-radius: 5px; height: 14px; overflow: hidden; display: flex; }
  .bar-fill { height: 100%; background: var(--blue); border-radius: 5px; }
  .bar-val { text-align: right; font-weight: 600; color: var(--text); }
  table { width: 100%; border-collapse: collapse; font-size: 0.82rem; }
  th, td { padding: 8px 10px; border-bottom: 1px solid var(--border); text-align: left; }
  th { background: #F8FAFC; color: var(--muted); font-weight: 600; }
  .pill {
    display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: 0.74rem; font-weight: 600;
  }
  .pill.ok { background: #DCFCE7; color: #166534; }
  .pill.warn { background: #FEF3C7; color: #92400E; }
  .pill.bad { background: #FEE2E2; color: #991B1B; }
  .page { display: none; }
  .page.active { display: block; }
  .stacked-legend { display: flex; gap: 16px; font-size: 0.78rem; margin-bottom: 10px; color: var(--muted); }
  .dot { display: inline-block; width: 10px; height: 10px; border-radius: 2px; margin-right: 5px; }
</style>
</head>
<body>
<header>
  <div>
    <h1>Athenura Insurance Claims Analytics</h1>
    <p>Phase 2 Interactive 5-Page PRD Dashboard &bull; Vehicle Claims Portfolio (53,765 Records)</p>
  </div>
  <div class="filters">
    <div>
      <label for="yearFilter">Claim Year</label><br/>
      <select id="yearFilter"><option value="ALL">All Years (2012–2021)</option></select>
    </div>
    <div>
      <label for="makerFilter">Vehicle Maker</label><br/>
      <select id="makerFilter"><option value="ALL">All Makers</option></select>
    </div>
  </div>
</header>

<nav class="tabs">
  <button class="active" data-page="p1">1. Executive Overview</button>
  <button data-page="p2">2. Claims Status Analysis</button>
  <button data-page="p3">3. Claim Amount Analysis</button>
  <button data-page="p4">4. Processing Time Analysis</button>
  <button data-page="p5">5. Anomaly Analysis</button>
</nav>

<main>
  <!-- PAGE 1 -->
  <section id="p1" class="page active">
    <div class="banner">
      <strong>PRD Transparency Notice:</strong> Claim counts, amounts, processing days, and anomaly flags come directly from <code>vehicle_claims_cleaned.csv</code>. Approval/Rejection/Pending status and Paid Amounts come from the separate <code>synthetic_claim_status_supplement.csv</code> practice layer.
    </div>
    <div class="kpi-grid" id="p1-kpis"></div>
    <div class="grid-2">
      <div class="card"><h3>Top 10 Vehicle Makers by Claim Volume</h3><div id="p1-makers"></div></div>
      <div class="card"><h3>Claims by Size Category</h3><div id="p1-sizes"></div></div>
    </div>
    <div class="card"><h3>Yearly Claims Volume Trend</h3><div id="p1-years"></div></div>
  </section>

  <!-- PAGE 2 -->
  <section id="p2" class="page">
    <div class="banner">
      <strong>Synthetic Practice Layer:</strong> Approval Rate = Approved / (Approved + Rejected) &times; 100 (Pending claims excluded per PRD Section 6).
    </div>
    <div class="kpi-grid" id="p2-kpis"></div>
    <div class="grid-2">
      <div class="card">
        <h3>Status Breakdown by Top 10 Makers (Synthetic)</h3>
        <div class="stacked-legend">
          <span><span class="dot" style="background:var(--teal)"></span>Approved</span>
          <span><span class="dot" style="background:var(--coral)"></span>Rejected</span>
          <span><span class="dot" style="background:var(--gold)"></span>Pending</span>
        </div>
        <div id="p2-maker-status"></div>
      </div>
      <div class="card"><h3>Status Breakdown by Claim Size Category (Synthetic)</h3><div id="p2-size-status"></div></div>
    </div>
  </section>

  <!-- PAGE 3 -->
  <section id="p3" class="page">
    <div class="kpi-grid" id="p3-kpis"></div>
    <div class="grid-2">
      <div class="card"><h3>Total Claim Amount by Bodytype (£)</h3><div id="p3-body"></div></div>
      <div class="card"><h3>Total Claim Amount by Fuel Type (£)</h3><div id="p3-fuel"></div></div>
    </div>
    <div class="card"><h3>Top 10 Mechanical Issues by Total Claim Cost (Portfolio-Wide)</h3><div id="p3-issues"></div></div>
  </section>

  <!-- PAGE 4 -->
  <section id="p4" class="page">
    <div class="kpi-grid" id="p4-kpis"></div>
    <div class="grid-2">
      <div class="card"><h3>Delayed Claims (&gt;7 Days) by Top 10 Makers</h3><div id="p4-maker-delay"></div></div>
      <div class="card"><h3>Processing Days Distribution (Portfolio-Wide, 0–32 Days)</h3><div id="p4-dist"></div></div>
    </div>
  </section>

  <!-- PAGE 5 -->
  <section id="p5" class="page">
    <div class="banner warn">
      <strong>PRD Anomaly Guideline:</strong> Statistical flags indicate unusual records for human review only — they do <strong>NOT</strong> prove fraud. In this dataset, 57.1% of IQR cost outliers are normal legitimate repairs (<code>Label = 0</code>).
    </div>
    <div class="kpi-grid" id="p5-kpis"></div>
    <div class="card" style="margin-bottom:18px;"><h3>Anomaly Reason Breakdown</h3><div id="p5-reasons"></div></div>
    <div class="card">
      <h3>Top Flagged Records for Human Review (Portfolio-Wide Sample)</h3>
      <div style="overflow-x:auto;">
        <table>
          <thead><tr><th>Claim ID</th><th>Year</th><th>Maker</th><th>Model</th><th>Issue</th><th>Amount (£)</th><th>Repair Hrs</th><th>Days</th><th>Z-Score</th><th>Reason</th><th>Hist. Label</th></tr></thead>
          <tbody id="p5-table"></tbody>
        </table>
      </div>
    </div>
  </section>
</main>

<script>
const DATA = __PAYLOAD_JSON__;

const yearSel = document.getElementById('yearFilter');
const makerSel = document.getElementById('makerFilter');
DATA.years.forEach(y => { const o = document.createElement('option'); o.value = y; o.textContent = y; yearSel.appendChild(o); });
DATA.makers.forEach(m => { const o = document.createElement('option'); o.value = m; o.textContent = m; makerSel.appendChild(o); });

document.querySelectorAll('nav.tabs button').forEach(btn => {
  btn.addEventListener('click', () => {
    document.querySelectorAll('nav.tabs button').forEach(b => b.classList.remove('active'));
    document.querySelectorAll('.page').forEach(p => p.classList.remove('active'));
    btn.classList.add('active');
    document.getElementById(btn.dataset.page).classList.add('active');
  });
});

const fmtNum = n => n.toLocaleString('en-GB');
const fmtGBP = n => '£' + n.toLocaleString('en-GB', { minimumFractionDigits: 2, maximumFractionDigits: 2 });

function renderBars(elId, rows, color='var(--blue)', fmt=fmtNum) {
  const max = Math.max(...rows.map(r => r.v), 1);
  document.getElementById(elId).innerHTML = rows.map(r => `
    <div class="bar-row">
      <div title="${r.k}">${r.k.length > 20 ? r.k.slice(0,19)+'…' : r.k}</div>
      <div class="bar-track"><div class="bar-fill" style="width:${(r.v/max*100).toFixed(1)}%;background:${color}"></div></div>
      <div class="bar-val">${fmt(r.v)}</div>
    </div>
  `).join('');
}

function kpiCard(label, val, sub='') {
  return `<div class="kpi"><div class="label">${label}</div><div class="val">${val}</div>${sub ? `<div class="sub">${sub}</div>` : ''}</div>`;
}

function render() {
  const yVal = yearSel.value;
  const mVal = makerSel.value;
  const rows = DATA.records.filter(r => (yVal === 'ALL' || r.y === +yVal) && (mVal === 'ALL' || r.m === mVal));

  let total=0, req=0, paid=0, proc=0, app=0, rej=0, pend=0, delayed=0, iqr=0, eh=0, lbl=0;
  const byMaker={}, bySize={}, byYear={}, byBody={}, byFuel={}, byReason={}, byMakerDelay={}, byMakerSt={}, bySizeSt={};

  for (const r of rows) {
    total += r.n; req += r.req; paid += r.paid; proc += r.proc;
    if (r.st === 'Approved') app += r.n;
    else if (r.st === 'Rejected') rej += r.n;
    else pend += r.n;
    if (r.dl === 1) delayed += r.n;
    if (r.iqr === 1) iqr += r.n;
    if (r.eh === 1) eh += r.n;
    if (r.lb === 1) lbl += r.n;

    byMaker[r.m] = (byMaker[r.m]||0) + r.n;
    bySize[r.sz] = (bySize[r.sz]||0) + r.n;
    byYear[r.y] = (byYear[r.y]||0) + r.n;
    byBody[r.b] = (byBody[r.b]||0) + r.req;
    byFuel[r.f] = (byFuel[r.f]||0) + r.req;
    byReason[r.ar] = (byReason[r.ar]||0) + r.n;
    if (r.dl === 1) byMakerDelay[r.m] = (byMakerDelay[r.m]||0) + r.n;

    if (!byMakerSt[r.m]) byMakerSt[r.m] = {Approved:0, Rejected:0, Pending:0, total:0};
    byMakerSt[r.m][r.st] += r.n; byMakerSt[r.m].total += r.n;

    if (!bySizeSt[r.sz]) bySizeSt[r.sz] = {Approved:0, Rejected:0, Pending:0, total:0};
    bySizeSt[r.sz][r.st] += r.n; bySizeSt[r.sz].total += r.n;
  }

  const decided = app + rej;
  const appRate = decided ? (app / decided * 100) : 0;
  const rejRate = decided ? (rej / decided * 100) : 0;
  const avgAmt = total ? (req / total) : 0;
  const avgProc = total ? (proc / total) : 0;
  const delayPct = total ? (delayed / total * 100) : 0;
  const anomPct = total ? (iqr / total * 100) : 0;

  // Page 1
  document.getElementById('p1-kpis').innerHTML =
    kpiCard('Total Claims', fmtNum(total), 'Authentic cleaned records') +
    kpiCard('Claim Approval Rate', appRate.toFixed(2)+'%', 'Synthetic (excl. Pending)') +
    kpiCard('Claim Rejection Rate', rejRate.toFixed(2)+'%', 'Synthetic (excl. Pending)') +
    kpiCard('Pending Claims', fmtNum(pend), 'Synthetic practice layer') +
    kpiCard('Total Claim Amount', fmtGBP(req), 'Paid (Synthetic): ' + fmtGBP(paid));

  renderBars('p1-makers', Object.entries(byMaker).sort((a,b)=>b[1]-a[1]).slice(0,10).map(([k,v])=>({k,v})));
  renderBars('p1-sizes', ['Low','Medium','High'].filter(k=>bySize[k]).map(k=>({k,v:bySize[k]})), 'var(--teal)');
  renderBars('p1-years', Object.entries(byYear).sort((a,b)=>a[0]-b[0]).map(([k,v])=>({k,v})), 'var(--navy)');

  // Page 2
  document.getElementById('p2-kpis').innerHTML =
    kpiCard('Approved (Synthetic)', fmtNum(app)) +
    kpiCard('Rejected (Synthetic)', fmtNum(rej)) +
    kpiCard('Pending (Synthetic)', fmtNum(pend)) +
    kpiCard('Decided Claims', fmtNum(decided), 'Approved + Rejected');

  const topMakersSt = Object.entries(byMakerSt).sort((a,b)=>b[1].total-a[1].total).slice(0,10);
  document.getElementById('p2-maker-status').innerHTML = topMakersSt.map(([m,s]) => `
    <div class="bar-row">
      <div>${m}</div>
      <div class="bar-track">
        <div style="width:${(s.Approved/s.total*100).toFixed(1)}%;background:var(--teal)"></div>
        <div style="width:${(s.Rejected/s.total*100).toFixed(1)}%;background:var(--coral)"></div>
        <div style="width:${(s.Pending/s.total*100).toFixed(1)}%;background:var(--gold)"></div>
      </div>
      <div class="bar-val">${(s.Approved/Math.max(s.Approved+s.Rejected,1)*100).toFixed(1)}%</div>
    </div>
  `).join('');

  document.getElementById('p2-size-status').innerHTML = ['Low','Medium','High'].filter(k=>bySizeSt[k]).map(k => {
    const s = bySizeSt[k];
    return `
      <div class="bar-row">
        <div>${k}</div>
        <div class="bar-track">
          <div style="width:${(s.Approved/s.total*100).toFixed(1)}%;background:var(--teal)"></div>
          <div style="width:${(s.Rejected/s.total*100).toFixed(1)}%;background:var(--coral)"></div>
          <div style="width:${(s.Pending/s.total*100).toFixed(1)}%;background:var(--gold)"></div>
        </div>
        <div class="bar-val">${fmtNum(s.total)}</div>
      </div>
    `;
  }).join('');

  // Page 3
  document.getElementById('p3-kpis').innerHTML =
    kpiCard('Total Requested Amount', fmtGBP(req)) +
    kpiCard('Average Claim Amount', fmtGBP(avgAmt)) +
    kpiCard('Total Paid (Synthetic)', fmtGBP(paid)) +
    kpiCard('Avg Paid / Approved', fmtGBP(app ? paid/app : 0));

  renderBars('p3-body', Object.entries(byBody).sort((a,b)=>b[1]-a[1]).slice(0,10).map(([k,v])=>({k,v})), 'var(--navy)', fmtGBP);
  renderBars('p3-fuel', Object.entries(byFuel).sort((a,b)=>b[1]-a[1]).map(([k,v])=>({k,v})), 'var(--teal)', fmtGBP);
  renderBars('p3-issues', DATA.issues.map(i=>({k:i.issue, v:i.req})), 'var(--orange)', fmtGBP);

  // Page 4
  document.getElementById('p4-kpis').innerHTML =
    kpiCard('Avg Processing Time', avgProc.toFixed(2) + ' days') +
    kpiCard('Delayed Claims (>7d)', fmtNum(delayed)) +
    kpiCard('Delayed Claims %', delayPct.toFixed(2) + '%') +
    kpiCard('On-Time Claims (<=7d)', fmtNum(total - delayed));

  renderBars('p4-maker-delay', Object.entries(byMakerDelay).sort((a,b)=>b[1]-a[1]).slice(0,10).map(([k,v])=>({k,v})), 'var(--coral)');
  renderBars('p4-dist', DATA.procDist.slice(0,16).map(d=>({k:d.days + ' days', v:d.n})), 'var(--blue)');

  // Page 5
  document.getElementById('p5-kpis').innerHTML =
    kpiCard('IQR Outlier Claims', fmtNum(iqr)) +
    kpiCard('Anomaly % (IQR)', anomPct.toFixed(2) + '%') +
    kpiCard('Extreme Hours (>1000h)', fmtNum(eh)) +
    kpiCard('Historical Label = 1', fmtNum(lbl));

  renderBars('p5-reasons', Object.entries(byReason).sort((a,b)=>b[1]-a[1]).map(([k,v])=>({k,v})), 'var(--coral)');
  document.getElementById('p5-table').innerHTML = DATA.flagged.map(f => `
    <tr>
      <td>#${f.id}</td><td>${f.year}</td><td>${f.maker}</td><td>${f.model}</td>
      <td>${f.issue}</td><td>${fmtGBP(f.amt)}</td><td>${f.hrs}</td><td>${f.days}d</td>
      <td>${f.z}</td>
      <td><span class="pill ${f.eh ? 'bad' : 'warn'}">${f.reason}</span></td>
      <td><span class="pill ${f.label ? 'bad' : 'ok'}">${f.label === 1 ? 'Label=1' : 'Normal (0)'}</span></td>
    </tr>
  `).join('');
}

yearSel.addEventListener('change', render);
makerSel.addEventListener('change', render);
render();
</script>
</body>
</html>
"""

    html_out = html_template.replace("__PAYLOAD_JSON__", json.dumps(payload, separators=(",", ":")))
    out_html.write_text(html_out, encoding="utf-8")
    print(f"Generated interactive 5-page dashboard: {out_html} ({out_html.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
