"""Kısa vade ve uzun vade sekmelerinin HTML'i (hesap yapmaz; tepki_motoru, uzun_vade ve Analiz alanlarını biçimlendirir)."""
import html

import tepki_motoru as TM
import uzun_vade as UV
from tepki_motoru import _f

GRI, YAZI = "#9CA3AF", "#E5E7EB"
RENK = {"yukari": "#34D399", "asagi": "#60A5FA", "yatay": "#9CA3AF", "alim": "#60A5FA"}
TAVSIYE = "Yatırım tavsiyesi değildir."


def _e(x):
    return html.escape(str(x))


def _b(m):
    return f"<div style='font-size:.72rem;color:{GRI};margin-top:10px;letter-spacing:.04em'>{m}</div>"


def kart_notu(a):
    """Karar kartının altına: kartın alım yeri ile kısa vade seviyelerinin farkı (iki ayrı sayı okuru şaşırtmasın)."""
    kv = a.kisa_vade or {}
    pl = {p["kod"]: p for p in kv.get("planlar", [])}
    if not pl:
        return None
    kp = a.seviyeler["kapilar"]["uygunlar"]
    kart = ", ".join(_f(z["giris"]) for z in kp) if kp else None
    kisa = " / ".join(([f"tetik {_f(pl['tetik']['giris'])}"] if "tetik" in pl else [])
                      + ([f"tepki {_f(pl['tepki']['bolge']['alt'])}–{_f(pl['tepki']['bolge']['ust'])}"] if "tepki" in pl else []))
    return f"Kısa vade: {kisa} (aşağıda 'Kısa vade' sekmesi)" + (f" · kartın {kart} seviyesi ana karar kuralınındır." if kart else ".")


def kisa_veri(a, sermaye=100_000.0):
    kv = a.kisa_vade or {}
    if not kv or kv.get("hata"):
        return None
    return TM.senaryo_agaci(_x_son(a), kv, a.atr, a.piyasa.get("isik") == "kirmizi", a.karar.get("iptal_kisa"), sermaye,
                            a.sembol.endswith(".IS"))


def _x_son(a):
    import pandas as pd
    return pd.DataFrame({"Close": [a.fiyat]}, index=[a.tarih])


def puan_html(a):
    """10 üzerinden teknik görünüm puanı (analiz_ekran.teknik_puan)."""
    import analiz_ekran as AE
    tp = AE.teknik_puan(a)
    renk = "#10B981" if tp["toplam"] >= 7 else "#F59E0B" if tp["toplam"] >= 4 else "#EF4444"
    return (f"<div style='display:flex;align-items:baseline;gap:8px'><div style='font-size:1.6rem;font-weight:800;color:{renk}'>"
            f"{_f(tp['toplam'], 1)}/10</div><div style='font-size:.78rem;color:{GRI}'>teknik görünüm puanı</div></div>"
            + "".join(f"<div style='font-size:.8rem;color:{YAZI}'>{_e(ad)}: <b>{_f(p, 1)}/{m}</b> <span style='color:{GRI}'>· {_e(n)}</span></div>"
                      for ad, p, m, n in tp["parcalar"])
            + (f"<div style='font-size:.8rem;color:#F87171'>{_e(tp['ceza'])}</div>" if tp["ceza"] else "")
            + f"<div style='font-size:.72rem;color:{GRI}'>{_e(tp['not'])}</div>")


def kisa_html(a, sermaye=100_000.0, endeks=None):
    """KISA VADE sekmesi: durum, senaryo ağacı (şu olursa şunu yap), tepki yerleri, elindeysen, ölçüm notu."""
    kv = a.kisa_vade or {}
    s = kisa_veri(a, sermaye)
    if s is None:
        return f"<div style='color:{GRI}'>Kısa vade hesaplanamadı.</div>"
    sk = kv.get("sikisma")
    dur = (f"<div style='font-size:.95rem;color:{YAZI}'><b>Fiyat {_f(a.fiyat)}.</b> "
           + (_e(sk["metin"]) if sk else "") + "</div>")
    dal = ""
    for d in s["dallar"]:
        p, r = d["plan"], RENK[d["yon"]]
        sayi = ""
        if p:
            oran = p.get("net_ro2") if d["yon"] == "yukari" else p.get("net_ro")
            sayi = (f"<div style='font-size:.88rem;color:{YAZI};margin-top:2px'>Giriş <b>{_f(p['giris'])}</b> · zarar kes "
                    f"<b style='color:#F87171'>{_f(p['zarar_kes'])}</b> (%{_f((p['giris'] - p['zarar_kes']) / p['giris'] * 100, 1)}) · "
                    f"hedef <b style='color:#34D399'>{_f(p['hedef1'])}</b> → <b style='color:#34D399'>{_f(p['hedef2'])}</b>"
                    + (f" · oran {_f(oran, 1)}" if oran else "")
                    + (f" · <b>{d['adet']} adet</b>" if d["adet"] else "") + "</div>")
        alt = "".join(f"<div style='font-size:.8rem;color:{GRI};margin-left:10px'>↳ {_e(m)}</div>" for m in d["alt"])
        yon = f"<div style='font-size:.8rem;color:#D1D5DB;margin-top:3px'><b>Yönetim:</b> {_e(d['yonetim'])}</div>" if d["yonetim"] else ""
        etk = f"<div style='font-size:.72rem;color:{GRI}'>Durum: {_e(p['etiket'])}</div>" if p else ""
        dal += (f"<div style='border-left:3px solid {r};padding:4px 0 4px 10px;margin-top:8px'>"
                f"<div style='font-weight:700;color:{r}'>{_e(d['baslik'])}</div>"
                f"<div style='font-size:.85rem;color:{YAZI}'>{_e(d['kosul'])} → <b>{_e(d['eylem'])}</b></div>"
                + sayi + alt + yon + etk + "</div>")
    tep = "".join(f"<div style='font-size:.82rem;color:#34D399'>{_f(b['alt'])}–{_f(b['ust'])} "
                  f"<span style='color:{GRI}'>(%{_f(b['uzaklik_yuzde'], 1)} aşağıda · {b['arac_sayisi']} araç: {_e(b['neden'])})</span></div>"
                  for b in kv["bolgeler"]["alt"][:3]) or f"<div style='color:{GRI};font-size:.82rem'>Yakında tepki yeri yok.</div>"
    dir_ = "".join(f"<div style='font-size:.82rem;color:#F87171'>{_f(b['alt'])}–{_f(b['ust'])} "
                   f"<span style='color:{GRI}'>(%{_f(b['uzaklik_yuzde'], 1)} yukarıda · {_e(b['neden'])})</span></div>"
                   for b in kv["bolgeler"]["ust"][:2])
    import analiz_ekran as AE
    koc = "".join(f"<div style='font-size:.85rem;color:{YAZI};margin-top:2px'><b>{_e(b)}:</b> {_e(m)}</div>" for b, m in AE.koc_kisa(a))
    borsa = TM.borsa_satiri(endeks) if endeks is not None else None
    return (f"<div style='max-width:100%;overflow-wrap:anywhere'>{dur}"
            + (f"<div style='font-size:.85rem;color:#D1D5DB;margin-top:4px'>🏛 {_e(borsa)}</div>" if borsa else "")
            + _b("TRADER KOÇU (5 SATIR)") + koc
            + _b("SENARYOLAR: ŞU OLURSA ŞUNU YAP (günlük kapanışa göre)") + dal
            + (f"<div style='font-size:.88rem;color:#F59E0B;margin-top:8px'><b>{_e(s['elde'])}</b></div>" if s["elde"] else "")
            + _b("ALICININ ÇIKABİLECEĞİ YERLER") + tep + _b("SATICININ ÇIKABİLECEĞİ YERLER") + dir_
            + f"<div style='font-size:.72rem;color:{GRI};margin-top:8px'>{_e(s['not'].strip())} Bu kurulumlar 31 hissede 2018-2025 verisiyle "
              f"ölçüldü, rastgele günlerden iyi çıkmadı: AL sinyali değil, plan haritasıdır. {TAVSIYE}</div></div>")


def uzun_html(a, x):
    """x: günlük veri (saat dilimli olabilir); analiz gününe kadar kesilir."""
    try:
        from analiz_motoru import naif
        x = naif(x)
        x = x[x.index <= a.tarih]
        u = UV.uzun_vade(x, a, a.sembol.endswith(".IS"))
    except Exception as e:                               # sayfa hiçbir durumda çökmez
        return f"<div style='color:{GRI}'>Uzun vade hesaplanamadı ({_e(type(e).__name__)}).</div>"
    sb = "".join(f"<div style='font-size:.8rem;color:{'#34D399' if ok else GRI}'>{'✓' if ok else '✗'} {_e(ad)}</div>" for ad, ok in u["sablon"])
    sat = "".join(f"<div style='font-size:.88rem;color:{YAZI};margin-top:2px'>{_e(m)}</div>" for m in u["satirlar"])
    sen = "".join(f"<div style='border-left:3px solid {RENK.get(y, GRI) if y != 'asagi' else '#F87171'};padding-left:10px;margin-top:6px;"
                  f"font-size:.88rem;color:{YAZI}'>{_e(m)}</div>" for y, m in u["senaryolar"])
    hs = "".join(f"<div style='font-size:.82rem;color:#34D399'>Haftalık destek {UV._aralik(b)} <span style='color:{GRI}'>({_e(b['neden'])})</span></div>"
                 for b in u["haftalik_destek"]) + "".join(
        f"<div style='font-size:.82rem;color:#F87171'>Haftalık direnç {UV._aralik(b)} <span style='color:{GRI}'>({_e(b['neden'])})</span></div>"
        for b in u["haftalik_direnc"])
    return (f"<div style='max-width:100%;overflow-wrap:anywhere'>" + sat + _b("SENARYOLAR (HAFTALIK KAPANIŞA GÖRE)") + sen
            + _b("HAFTALIK SEVİYELER") + (hs or f"<div style='color:{GRI};font-size:.82rem'>Yakında haftalık seviye yok.</div>")
            + _b("TREND ŞABLONU (MINERVINI)") + sb
            + f"<div style='font-size:.72rem;color:{GRI};margin-top:8px'>Evre ve trend şablonu tanımdır, ölçülmüş AL kuralı değildir; "
              f"projede testi geçen tek şey göreli güç sıralamasıdır. {TAVSIYE}</div></div>")


# ---------------------------------------------------------------- analist özeti: az kelime, net seviye (YouTube analisti gibi)
def _k(p):
    """Kısa fiyat: 395,00 -> 395 ; 378,75 aynen."""
    m = _f(p)
    return m[:-3] if m.endswith(",00") else m


def _satir(ikon, renk, m):
    return f"<div style='font-size:.95rem;color:{renk};margin-top:3px;line-height:1.35'>{ikon} {m}</div>"


_IKON = {"uygun": "✅", "zayif": "⚠️", "degmez": "⛔"}


def momentum_metni(m):
    """YouTube analistinin grafiğin altına baktığı yer: RSI, MACD, Bollinger, tek satır."""
    if not m:
        return None
    r = m["rsi"]
    rs = ("aşırı alım, yeni alım riskli" if r >= 70 else "alıcı tarafta, aşırı değil" if r >= 55 else "nötr" if r >= 45
          else "satıcı tarafta" if r >= 30 else "aşırı satım, tepki gelebilir")
    mc = ("pozitif ve artıyor" if m["hist"] > 0 and m["hist_artiyor"] else "pozitif ama zayıflıyor" if m["hist"] > 0
          else "negatif ama toparlanıyor" if m["hist_artiyor"] else "negatif ve zayıflıyor")
    bb = ("bantlar çok dar, sert hareket yakın" if m["bb_genislik_yeri"] <= 0.2 else
          "bantlar geniş, hareket sürüyor" if m["bb_genislik_yeri"] >= 0.8 else f"üst bant {_k(TM._yuvarla(m['bb_ust']))}, alt bant {_k(TM._yuvarla(m['bb_alt']))}")
    return f"<b>Momentum:</b> RSI {_f(r, 0)} ({rs}) · MACD {mc} · Bollinger: {bb}"


def grafik_sade(a):
    """Sade grafik: en çok 4 etiket (alım bölgesi, tetik, 2 direnç). Stop, hedef ve iptal yorumda yazar (analist gibi).
    Birbirine 0,35 ATR'den yakın çizgiler tek çizgi, etiketleri birleşik. Dönüş: [(fiyat, etiket, renk)]."""
    kv = a.kisa_vade or {}
    pl = {p["kod"]: p for p in kv.get("planlar", [])}
    out = []
    if "tepki" in pl:
        b = pl["tepki"]["bolge"]
        out += [(b["ust"], "ALIM BÖLGESİ", "poz"), (b["alt"], "", "poz")]
    if "tetik" in pl:
        out.append((pl["tetik"]["giris"], "TETİK", "ai"))
    ust = (kv.get("bolgeler") or {}).get("ust", [])       # en yakın direnç zayıf da olsa atlanmaz
    for b in ust[:1] + [z for z in ust[1:] if "donus" in z["turler"] or z["arac_sayisi"] >= 2][:1]:
        out.append((b["alt"] if b["ust"] - b["alt"] <= 0.3 * a.atr else b["ust"], "DİRENÇ", "neg"))
    birlesik = []
    for p, et, rk in out:
        yakin = next((i for i, (q, e2, _) in enumerate(birlesik) if et and e2 and abs(q - p) < 0.35 * a.atr), None)
        if yakin is None:
            birlesik.append((p, et, rk))
        else:
            q, e2, r2 = birlesik[yakin]
            birlesik[yakin] = (q, e2 + " · " + et if et not in e2 else e2, r2)
    return birlesik


def _derece_notu(p):
    r = p.get("net_ro_kar")
    m = {"uygun": "", "zayif": " (oran zayıf: yarım lot)", "degmez": " (yer dar, değmez)"}[p["derece"]]
    return f" <span style='color:{GRI}'>· oran {_f(r, 1)}</span>" + (f" <span style='color:#F59E0B'>{m}</span>" if m else "") if r is not None else ""


def analist_html(a, ortalama=None):
    """Kısa vade, 6-8 satır: görünüm, destek, direnç, AL şartları, bozulma, elindeyse. Ayrıntı kisa_html'de (silinmedi).
    ortalama: analist_grafik.yorum satırı (ham fiyatlı ortalamalar), verilirse Momentum'un altına yazılır; yalnız bilgi."""
    kv = a.kisa_vade or {}
    if not kv or kv.get("hata"):
        return f"<div style='color:{GRI}'>Kısa vade hesaplanamadı.</div>"
    bz, pl = kv["bolgeler"], {p["kod"]: p for p in kv.get("planlar", [])}
    sk = kv.get("sikisma")
    alt = sorted(sorted([b for b in bz["alt"] if b["guclu"]], key=lambda b: -b["arac_sayisi"])[:2], key=lambda b: -b["ust"]) or bz["alt"][:2]
    ust = bz["ust"][:3]
    import analiz_ekran as AE
    tp = AE.teknik_puan(a)["toplam"]
    gor = ("tavanı zorluyor" if sk else "destek üstünde" if alt and a.fiyat > alt[0]["ust"] else "kararsız")
    gor = f"{a.karar['hisse'].capitalize()} hisse, {gor}" + (" · borsa zayıf, yarım lot" if a.piyasa.get("isik") == "kirmizi" else "")
    out = [f"<div style='font-size:1.05rem;font-weight:700;color:{YAZI}'>{_e(a.sembol.replace('.IS', ''))} {_k(a.fiyat)} "
           f"<span style='color:{GRI};font-weight:400;font-size:.85rem'>· puan {_f(tp, 1)}/10 · {_e(gor)}</span></div>"]
    mm = momentum_metni(kv.get("momentum"))
    if mm:
        out.append(_satir("📈", "#D1D5DB", mm))
    if ortalama:
        out.append(_satir("〰️", "#D1D5DB", f"<b>Ortalamalar:</b> {_e(ortalama)}"))
    if alt:
        out.append(_satir("🟢", "#34D399", "<b>Destek:</b> " + " · ".join(
            (f"{_k(b['alt'])}–{_k(b['ust'])}" if b["ust"] - b["alt"] > 0.3 * a.atr else _k(b["orta"])) for b in alt)))
    if ust:
        out.append(_satir("🔴", "#F87171", "<b>Direnç:</b> " + " · ".join(_k(b["alt"] if b["ust"] - b["alt"] <= 0.3 * a.atr else b["ust"]) for b in ust)))
    if "tetik" in pl:
        p = pl["tetik"]
        out.append(_satir(_IKON[p["derece"]], YAZI,
                          f"<b>{_k(p['giris'])} üstü hacimli kapanış</b> → AL · yarısı {_k(p['hedef1'])}, kalanı {_k(p['hedef2'])} · stop {_k(p['zarar_kes'])}"
                          + _derece_notu(p)))
    if "tepki" in pl:
        p, b = pl["tepki"], pl["tepki"]["bolge"]
        out.append(_satir(_IKON[p["derece"]], YAZI,
                          f"<b>{_k(b['alt'])}–{_k(b['ust'])}'e iner, {_k(b['ust'])} üstünde yeşil kapatırsa</b> → AL · yarısı {_k(p['hedef1'])}, kalanı {_k(p['hedef2'])} · stop {_k(p['zarar_kes'])}"
                          + _derece_notu(p)))
    zemin = pl["tepki"]["bolge"] if "tepki" in pl else (alt[0] if alt else None)     # bozulma: alım zemininin altı
    if zemin:
        sonraki = next((b for b in bz["alt"] if b["ust"] < zemin["alt"] and b["guclu"]), None)
        out.append(_satir("❌", "#F87171", f"<b>{_k(zemin['alt'])} altı kapanış</b> → düşüş derinleşir"
                          + (f", {_k(sonraki['ust'])}'e kadar alma" if sonraki else ", alma")))
    if ust and "tetik" not in pl:
        out.append(_satir("⬆️", YAZI, f"<b>{_k(ust[0]['ust'])} üstü kapanış</b> → yükseliş hızlanır"))
    if "tetik" in pl and "tepki" in pl:
        out.append(_satir("⏸", GRI, f"{_k(pl['tepki']['bolge']['ust'])} ile {_k(pl['tetik']['giris'])} arası → bekle, ortadan alınmaz"))
    if a.karar.get("iptal_kisa"):
        out.append(_satir("🛑", "#F59E0B", f"<b>Elindeyse:</b> {_k(a.karar['iptal_kisa'])} altı kapanışta çık"))
    out.append(f"<div style='font-size:.7rem;color:{GRI};margin-top:6px'>Gözlemdir, AL sinyali değildir (geçmiş testte avantaj çıkmadı). {TAVSIYE}</div>")
    return "<div style='max-width:100%;overflow-wrap:anywhere'>" + "".join(out) + "</div>"


def uzun_analist_html(a, x):
    """Uzun vade, 5 satır: evre, haftalık destek/direnç, haftalık AL yeri, bozulma. Ayrıntı uzun_html'de."""
    try:
        from analiz_motoru import naif
        x = naif(x)
        x = x[x.index <= a.tarih]
        u = UV.uzun_vade(x, a, a.sembol.endswith(".IS"))
    except Exception as e:
        return f"<div style='color:{GRI}'>Uzun vade hesaplanamadı ({_e(type(e).__name__)}).</div>"
    ev = u["evre"]
    out = [f"<div style='font-size:1.0rem;font-weight:700;color:{YAZI}'>{_e(ev['ad'].split(':')[0] + ': ' + ev['ad'].split(': ')[1].split(' (')[0]) if ev else 'Evre okunamadı'}"
           f" <span style='color:{GRI};font-weight:400;font-size:.85rem'>· trend {u['sablon_gecen']}/7 · zirveye %{_f((u['zirve52'] - a.fiyat) / a.fiyat * 100, 0)}</span></div>"]
    if u["haftalik_destek"]:
        out.append(_satir("🟢", "#34D399", "<b>Haftalık destek:</b> " + " · ".join(_k(b["ana"]) for b in u["haftalik_destek"])))
    if u["haftalik_direnc"]:
        out.append(_satir("🔴", "#F87171", "<b>Haftalık direnç:</b> " + " · ".join(_k(b["ana"]) for b in u["haftalik_direnc"])))
    if u["haftalik_direnc"]:
        out.append(_satir("✅", YAZI, f"<b>Haftalık {_k(u['haftalik_direnc'][0]['ust'])} üstü kapanış</b> → uzun vade yükseliş güçlenir"))
    s30 = TM._yuvarla(ev["s30"], a.sembol.endswith(".IS")) if ev else None
    if s30 and a.fiyat >= s30:
        out.append(_satir("✅", YAZI, f"<b>{_k(s30)} (30 haftalık ort.) civarına çekilip hafta üstünde kapanırsa</b> → uzun vade alım yeri"))
    elif s30:
        out.append(_satir("⬆️", YAZI, f"<b>Haftalık {_k(s30)} (30 haftalık ort.) üstü kapanış</b> → düşüş evresi biter, uzun vade alım aranır"))
    if u["iptal"]:
        uzak = (a.fiyat - u["iptal"]) / a.fiyat > 0.15
        if uzak and s30 and s30 < a.fiyat:
            out.append(_satir("❌", "#F87171", f"<b>Haftalık {_k(s30)} altı kapanış</b> → uzun vade zayıflar, azalt · {_k(u['iptal'])} altı tamamen bozulur"))
        else:
            out.append(_satir("❌", "#F87171", f"<b>Haftalık {_k(u['iptal'])} altı kapanış</b> → uzun vade bozulur, çık"))
    out.append(f"<div style='font-size:.7rem;color:{GRI};margin-top:6px'>Evre ve trend şablonu tanımdır, ölçülmüş AL kuralı değildir. {TAVSIYE}</div>")
    return "<div style='max-width:100%;overflow-wrap:anywhere'>" + "".join(out) + "</div>"
