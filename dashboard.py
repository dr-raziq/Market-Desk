from html import escape
import json

def render(summary, daily, values, stats, run):
    latest = daily[daily.date==daily.date.max()].sort_values("value",ascending=False)
    first, last = values.iloc[0], values.iloc[-1]
    def delta(n, spec):
        return f'<span class="{"up" if n>=0 else "down"}">{n:{spec}}</span>'
    cards = [("Portfolio value",f"${last:,.2f}"),
             ("Period P&L",delta(last-first,"+,.2f")),
             ("Price return",delta(last/first-1,"+.2%")),
             ("Max drawdown",delta(stats["drawdown"],".2%"))]
    metrics = "".join(f"<section>{label}<b>{number}</b></section>" for label,number in cards)
    rows = ""
    for r in latest.itertuples():
        rows += f"""<tr><td><strong>{escape(r.symbol)}</strong> {escape(r.asset)}</td>
        <td>{r.close:,.2f}</td><td>{delta(r.change,'+.2%')}</td><td>{r.value:,.2f}</td>
        <td>{r.value/last:.1%}</td><td>{'Review' if r.alert else '—'}</td></tr>"""
    monthly = summary.groupby("month").agg({"pnl":"sum","alerts":"sum"})
    limit = max(monthly.pnl.abs().max(),1)
    bars = ""
    for m,r in monthly.iterrows():
        w = abs(r.pnl)/limit*49
        style = f"left:{50-w if r.pnl<0 else 50}%;width:{w}%;background:{'#c4513c' if r.pnl<0 else '#00786b'}"
        bars += f'<div class="bar"><span>{m}</span><div class="track"><i style="{style}"></i></div>{delta(r.pnl,"+,.0f")}</div>'
    data = json.dumps([[d,round(v,2)] for d,v in values.items()])
    body = f"""<header><div><small>MARKETDESK &nbsp; / &nbsp; PORTFOLIO MI</small>
    <h1>Portfolio review</h1>Illustrative holdings · USD · Twelve Data</div>
    <div>Market {'date' if run[1]=='1day' else 'bar start (ET)'} <strong>{run[2]}</strong><br>
    Last successful fetch {run[0][:16].replace('T',' ')} UTC<br><span id="age"></span></div></header>
    <div class="metrics">{metrics}</div>
    <main><article><h2>Portfolio value <small>USD</small></h2>
    <p>{values.index[0]} to {values.index[-1]} &nbsp; · &nbsp; <strong id="tip"></strong></p>
    <svg id="plot" viewBox="0 0 680 250" role="img" aria-label="Portfolio value over time"></svg>
    <p>Daily volatility <strong>{stats['vol']:.2%}</strong> &nbsp; / &nbsp; 5th percentile return <strong>{stats['tail']:.2%}</strong></p></article>
    <article><h2>Monthly P&L <small>USD</small></h2>{bars}</article></main>
    <article><h2>Holdings <small>Latest common observation</small></h2>
    <table><thead><tr><th>Fund</th><th>Price</th><th>Daily move</th><th>Value</th><th>Weight</th><th>Alert</th></tr></thead>
    <tbody>{rows}</tbody></table>
    <p>{int(monthly.alerts.sum())} daily alerts in the period. Review means the absolute move reached the asset limit.</p></article>
    <footer>Fixed quantities · Price changes only · The latest session may be provisional.
    This page reloads every minute. Run marketdesk.py --watch to fetch updates.</footer>
    <script>const pts={data},fetched={json.dumps(run[0])};</script>"""
    return STYLE + body + SCRIPT

STYLE = """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="refresh" content="60"><title>MarketDesk | Portfolio review</title>
<style>
*{box-sizing:border-box}body{max-width:1180px;margin:auto;padding:28px;background:#f2f5f6;color:#173044;font:14px/1.5 system-ui;font-variant-numeric:tabular-nums}
header,.metrics,main{display:grid;gap:16px;margin-bottom:16px}header{grid-template-columns:1fr auto;align-items:end;margin-bottom:25px}
header div+div{text-align:right}small{color:#087767;font-size:12px;letter-spacing:1px}h1{font-size:34px;letter-spacing:-1px;margin:2px 0}
h2{font-size:18px;margin:0 0 10px}h2 small{float:right;font-weight:500;letter-spacing:0}
.metrics{grid-template-columns:repeat(4,1fr)}section,article{background:white;border:1px solid #dfe7ea;border-radius:12px;padding:18px;overflow:auto}
section{color:#506373}b{display:block;color:#172f46;font-size:clamp(18px,2.1vw,28px)}main{grid-template-columns:1.9fr 1fr}
.up{color:#00786b}.down{color:#b43c28}p,footer{margin:12px 0 0;color:#526775;font-size:13px}
.bar{display:grid;grid-template-columns:65px 1fr 66px;align-items:center;font-size:13px;height:24px}
.bar span:last-child{text-align:right}.track{position:relative;height:11px;background:linear-gradient(90deg,transparent 49.5%,#bed0d4 49.5% 50.5%,transparent 50.5%)}i{position:absolute;height:100%}
svg{width:100%;margin-top:10px}table{width:100%;border-collapse:collapse;white-space:nowrap}td,th{padding:9px;text-align:right;border-bottom:1px solid #e6eaed}th{color:#516b79;font-size:12px}td:first-child,th:first-child{text-align:left}td strong{display:inline-block;width:54px}
@media(max-width:820px){body{padding:12px}header,main{grid-template-columns:1fr}header div+div{text-align:left}.metrics{grid-template-columns:1fr 1fr;gap:8px}article,section{padding:12px}}
</style><body>"""
SCRIPT = """
<script>
const age=Math.max(0,Math.floor((Date.now()-Date.parse(fetched))/60000));
document.querySelector('#age').textContent=age+' min since fetch · '+(age>30?'Check market hours and updater':'Check market timestamp for delays');
const svg=document.querySelector('#plot'),v=pts.map(p=>p[1]),lo=Math.min(...v),hi=Math.max(...v);
const x=i=>76+590*i/(v.length-1),y=d=>207-185*(d-lo)/(hi-lo||1);
let markup='';
for(let j=0;j<=4;j++){let d=lo+j*(hi-lo)/4;
markup+='<path stroke="#e0e8e9" d="M76 '+y(d)+'H666"/><text fill="#476171" x="0" y="'+(y(d)+4)+'">'+Math.round(d).toLocaleString('en-US')+'</text>'}
for(let j=0;j<=4;j++){let i=Math.round(j*(v.length-1)/4);
markup+='<text x="'+(x(i)-21)+'" y="239" font-size="12" fill="#476171">'+pts[i][0].slice(0,7)+'</text>'}
svg.innerHTML=markup+'<polyline fill="none" stroke="#00786b" stroke-width="2.4" points="'+v.map((d,i)=>x(i)+','+y(d)).join(' ')+'"/><circle r="5" fill="#15354b"/>';
function show(i){let c=svg.querySelector('circle');c.setAttribute('cx',x(i));c.setAttribute('cy',y(v[i]));document.querySelector('#tip').textContent=pts[i][0]+'  $'+v[i].toLocaleString('en-US',{minimumFractionDigits:2})}
svg.onpointermove=e=>show(Math.min(v.length-1,Math.max(0,Math.round(((e.clientX-svg.getBoundingClientRect().left)*680/svg.clientWidth-76)/590*(v.length-1)))));
show(v.length-1)
</script></body></html>"""