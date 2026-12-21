"""Analist görünümü: TradingView'deki gibi ham (temettü düzeltmesiz) fiyat; SMA 20/50/100/200, Kaufman 21, Bollinger, RSI, MACD.

Yalnız çizim ve gözlem içindir; karar, seviye ve defter hesaplarına girmez.
"""
import json
from pathlib import Path

import pandas as pd

import gostergeler as G

KOK = Path(__file__).resolve().parent
CIZGI = (("SMA 20", "#e8e8e8"), ("Kaufman 21", "#ffeb3b"), ("SMA 50", "#1f9d3a"), ("SMA 100", "#3d4dff"), ("SMA 200", "#d32f2f"),
         ("BB üst", "#5b8def"), ("BB alt", "#5b8def"))


def hesapla(h, tarih=None):
    """h: ham günlük OHLCV. Dönüş: seriler; yalnız `tarih` dahil önceki günlerle."""
    x = h[["Open", "High", "Low", "Close"]].dropna()
    x.index = pd.DatetimeIndex(x.index).tz_localize(None).normalize()
    x = x if tarih is None else x.loc[:pd.Timestamp(tarih)]
    c = x["Close"]
    _, ust, alt = G.bollinger(c)
    m, s, hist = G.macd(c)
    r = G.rsi(c)
    return x, {"SMA 20": G.sma(c, 20), "Kaufman 21": G.kaufman(c), "SMA 50": G.sma(c, 50), "SMA 100": G.sma(c, 100),
               "SMA 200": G.sma(c, 200), "BB üst": ust, "BB alt": alt, "RSI": r, "RSI ort.": r.rolling(14).mean(),
               "MACD": m, "Sinyal": s, "Histogram": hist}


YORUM = (("Kaufman 21", "Kaufman 21"), ("SMA 50", "50 günlük"), ("SMA 100", "100 günlük"), ("SMA 200", "200 günlük"))


def yorum(h, tarih, atr):
    """Fiyatın altındaki ve üstündeki en yakın ortalama(lar), tek satır. Yarım ATR içindekiler birlikte yazılır. Bilgidir, karara girmez."""
    x, g = hesapla(h, tarih)
    if not len(x) or x.index[-1] != pd.Timestamp(tarih).normalize():
        return None                                       # ham fiyat analizle aynı günde değilse yazma
    f = lambda v: f"{v:.2f}".replace(".", ",")
    c = float(x["Close"].iloc[-1])
    d = [(float(g[k].iloc[-1]), ad) for k, ad in YORUM if pd.notna(g[k].iloc[-1])]
    if not d:
        return None

    def grup(taraf):
        s = sorted(taraf, key=lambda z: abs(z[0] - c))
        return sorted(z for z in s if abs(z[0] - s[0][0]) <= 0.5 * atr)

    yaz = lambda s: " ve ".join(f"{ad} ({f(v)})" for v, ad in s)
    alt, ust = grup([z for z in d if z[0] <= c]), grup([z for z in d if z[0] > c])
    out = [f"altta {yaz(alt)}; {f(alt[0][0])} altı kapanış bu zemini bozar" if alt else "fiyat bütün bu ortalamaların altında, trend zayıf"]
    out.append(f"üstte {yaz(ust)}, %{f(100 * (ust[0][0] / c - 1))} uzakta, engel olabilir" if ust else "üstte ortalama engeli yok")
    return " · ".join(out)


def html(kod, h, tarih=None, gun=36):
    x, g = hesapla(h, tarih)
    seri = lambda s: [{"time": f"{t:%Y-%m-%d}", "value": round(float(v), 4)} for t, v in s.tail(500).items() if pd.notna(v)]
    mum = [dict(time=f"{t:%Y-%m-%d}", open=o, high=y, low=d, close=k)
           for t, o, y, d, k in x.tail(500).round(2).itertuples(name=None)]
    hg = g["Histogram"]
    renk = lambda v, o: ("#26a69a" if v >= o else "#b2dfdb") if v >= 0 else ("#ffcdd2" if v >= o else "#ff5252")
    his = [dict(z, color=renk(z["value"], o["value"])) for z, o in zip(seri(hg), seri(hg.shift(1).bfill()))]
    veri = dict(kod=kod, mum=mum, cizgi=[dict(ad=a, renk=r, v=seri(g[a])) for a, r in CIZGI], rsi=seri(g["RSI"]),
                rsiOrt=seri(g["RSI ort."]), macd=seri(g["MACD"]), sinyal=seri(g["Sinyal"]), hist=his, gun=min(gun, len(mum)))
    metin = json.dumps(veri, allow_nan=False, ensure_ascii=False).replace("<", "\\u003c")
    kit = (KOK / "tv_lightweight-charts.standalone.production.js").read_text(encoding="utf-8")
    return SABLON.replace("/*LIB*/", kit).replace("/*DATA*/", metin)


SABLON = """<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><style>
body{margin:0;background:#131722;color:#d1d4dc;font:13px "Segoe UI",Arial}#u{padding:10px 12px 6px;display:flex;flex-wrap:wrap;gap:4px 14px;align-items:baseline}
#u b{font-size:17px;color:#fff}#g{height:630px}p{margin:0;padding:8px 12px;font-size:12px;color:#a3adc2}a{color:#a3adc2}</style></head><body>
<div id="u"></div><div id="g"></div><p>Ham fiyat (temettü düzeltmesiz), TradingView formülleri. Gözlem · Yatırım tavsiyesi değildir. ·
<a href="https://www.tradingview.com/" target="_blank" rel="noopener">TradingView Lightweight Charts™</a></p>
<script>/*LIB*/</script><script>
const d=/*DATA*/,L=LightweightCharts,f=v=>v.toLocaleString('tr-TR',{minimumFractionDigits:2,maximumFractionDigits:2});
const c=L.createChart(document.getElementById('g'),{autoSize:true,layout:{background:{type:'solid',color:'#131722'},textColor:'#b2b5be',panes:{separatorColor:'#363a45'}},
grid:{vertLines:{color:'#1e222d'},horzLines:{color:'#1e222d'}},localization:{locale:'tr-TR',priceFormatter:f},rightPriceScale:{minimumWidth:76},timeScale:{borderColor:'#363a45'}});
const o={priceLineVisible:false,crosshairMarkerVisible:false};
const m=c.addSeries(L.CandlestickSeries,{upColor:'#089981',wickUpColor:'#089981',downColor:'#f23645',wickDownColor:'#f23645',borderVisible:false});m.setData(d.mum);
const ek=(v,renk,w,p)=>{const s=c.addSeries(L.LineSeries,{...o,color:renk,lineWidth:w},p);s.setData(v);return s};
d.cizgi.forEach(z=>ek(z.v,z.renk,z.ad.startsWith('BB')?1:z.ad==='SMA 20'?1:3,0));
const r=ek(d.rsi,'#7e57c2',2,1);ek(d.rsiOrt,'#fdd835',1,1);[30,50,70].forEach(v=>r.createPriceLine({price:v,color:'#5d606b',lineWidth:1,lineStyle:2,axisLabelVisible:false}));
c.addSeries(L.HistogramSeries,{...o},2).setData(d.hist);ek(d.macd,'#2962ff',1,2);ek(d.sinyal,'#ff6d00',1,2);
c.panes().forEach((p,i)=>p.setStretchFactor([400,105,125][i]));
const s=d.mum.at(-1),e=d.mum.at(-2),y=100*(s.close/e.close-1),t=s.time.split('-').reverse().join('.');
document.getElementById('u').innerHTML='<b>'+d.kod+' '+f(s.close)+'</b><span style="color:'+(y<0?'#f23645':'#22ab94')+'">'+(y<0?'':'+')+f(y)+'%</span><span>'+t+' · 1G</span>'+
d.cizgi.map(z=>z.v.length?'<span style="color:'+z.renk+'">'+z.ad+' '+f(z.v.at(-1).value)+'</span>':'').join('')+'<span>RSI '+f(d.rsi.at(-1).value)+' · MACD '+f(d.macd.at(-1).value)+' / '+f(d.sinyal.at(-1).value)+'</span>';
const son=()=>c.timeScale().setVisibleLogicalRange({from:d.mum.length-d.gun,to:d.mum.length+4});let gen=0;son();
new ResizeObserver(z=>{const w=z[0].contentRect.width;if(w>0&&!gen)[60,400].forEach(b=>setTimeout(son,b));gen=w}).observe(document.getElementById('g')); /* kapalı bölümde genişlik 0 */
</script></body></html>"""
