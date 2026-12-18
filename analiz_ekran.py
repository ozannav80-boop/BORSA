"""Analiz nesnesinin sunumu (SARTNAME.md madde 5). Hesap YAPMAZ: yalnız Analiz alanlarını biçimlendirir.

Özet (ilk bakış), Trader koçu, grafik çizgileri, Telegram ve PDF metni buradan çıkar; böylece ekranlar arası sayı farkı
olamaz (karne [2]). Tek istisna `kendi_plani`: kullanıcının yazdığı plan, motorun AYNI kurallarıyla (R/Ö, en az 1 ATR zarar
kes, lot formülü, fiyat adımı) değerlendirilir. Streamlit'siz. Yatırım tavsiyesi değildir.
"""
import html
import math

import pandas as pd

from analiz_motoru import (GUNLUK_LIMIT, KURULUM_AD, RO_MIN, TAVSIYE_DEGIL, YON_AD, ZK_MIN_ATR, _f, _t, _y,
                           fiyat_adimi, yuvarla)

RENK = {"GÜÇLÜ": "#10B981", "ORTA": "#F59E0B", "ZAYIF": "#EF4444", "ŞARTLAR TAMAM": "#10B981", "BEKLE": "#F59E0B",
        "UZAK DUR": "#EF4444"}


def _e(x):
    return html.escape(str(x))


def merdiven(a):
    """Fiyat merdiveni (yukarıdan aşağı): [(fiyat, etiket, tür)]. tür: direnc / fiyat / destek / iptal / beklenen."""
    sv, k, r = a.seviyeler, a.karar, a.risk
    s = []
    for b in sv["direncler"]:
        s.append((b["alt"], f"Direnç {_f(b['alt'])}–{_f(b['ust'])} ({b['rol']}, {_t(b['son_tarih'])})", "direnc"))
    s.append((a.fiyat, f"Fiyat {_f(a.fiyat)} ({_t(a.tarih)} kapanış)", "fiyat"))
    for b in sv["destekler"]:
        s.append((b["ust"], f"Destek {_f(b['alt'])}–{_f(b['ust'])} ({b['rol']}, {_t(b['son_tarih'])})", "destek"))
    if k.get("beklenen_fiyat") is not None:
        s.append((k["beklenen_fiyat"], f"Beklenen fiyat {_f(k['beklenen_fiyat'])}", "beklenen"))
    s.append((k["iptal_kisa"], f"İptal {_f(k['iptal_kisa'])} (günlük kapanış altında)", "iptal"))
    return sorted(s, key=lambda z: -z[0])


def son_olay_metni(a):
    import piyasa_yapisi as PY
    g, h = a.yapi["gunluk"]["son_olay"], a.yapi["haftalik"]["son_olay"]
    return [PY.olay_cumlesi(g), PY.olay_cumlesi(h)] if h else [PY.olay_cumlesi(g)]


def senaryolar(a):
    """İki senaryo: anlatımın yukarı ve aşağı cümleleri (aynı metin, tekrar hesap yok)."""
    return {"yukari": a.anlatim[5] if len(a.anlatim) > 5 else "", "asagi": a.anlatim[6] if len(a.anlatim) > 6 else ""}


def ilk_bakis(a):
    """İlk bakış verisi (ekran ve test aynı yapıyı okur)."""
    k = a.karar
    return {"hisse": k["hisse"], "giris": k["giris"], "etiket": k.get("etiket"), "ozet": a.ozet,
            "merdiven": merdiven(a), "son_olay": son_olay_metni(a), "senaryo": senaryolar(a),
            "iptal": [k["iptal_kisa_metin"], k["iptal_uzun_metin"]], "plan_testi": k["plan_testi"],
            "beklenen": k.get("beklenen_metin"), "nedenler": k["nedenler"]}


def ilk_bakis_html(a):
    ib = ilk_bakis(a)
    rk = {"direnc": "#F87171", "fiyat": "#F9FAFB", "destek": "#34D399", "iptal": "#F59E0B", "beklenen": "#A5B4FC"}
    rozet = lambda ad, deg: (f"<div style='flex:1;min-width:140px;border:1px solid #1F2937;border-radius:10px;padding:8px 10px'>"
                             f"<div style='font-size:.72rem;color:#9CA3AF'>{ad}</div><div style='font-size:1.25rem;font-weight:700;"
                             f"color:{RENK.get(deg, '#F9FAFB')}'>{_e(deg)}</div></div>")
    m = "".join(f"<div style='display:flex;justify-content:space-between;gap:8px;padding:2px 0;border-bottom:1px dashed #1F2937;"
                f"color:{rk[t]}'><span style='overflow-wrap:anywhere'>{_e(et.split(' (')[0])}</span>"
                f"<span style='font-size:.75rem;color:#9CA3AF;text-align:right;overflow-wrap:anywhere'>"
                f"{_e(et.split(' (', 1)[1][:-1]) if ' (' in et else ''}</span></div>" for _, et, t in ib["merdiven"])
    return (f"<div style='max-width:100%;overflow-wrap:anywhere'>"
            f"<div style='display:flex;gap:8px;flex-wrap:wrap'>{rozet('HİSSE', ib['hisse'])}{rozet('GİRİŞ', ib['giris'])}</div>"
            + (f"<div style='margin-top:6px;font-weight:600;color:#F59E0B'>{_e(ib['etiket'])}</div>" if ib["etiket"] else "")
            + f"<div style='margin:8px 0;color:#E5E7EB'>{_e(ib['ozet'])}</div>"
            f"<div style='font-size:.72rem;color:#9CA3AF;margin-top:4px'>FİYAT MERDİVENİ</div>{m}"
            f"<div style='font-size:.72rem;color:#9CA3AF;margin-top:8px'>SON BOS / CHoCH</div>"
            + "".join(f"<div style='font-size:.85rem;color:#D1D5DB'>{_e(x)}</div>" for x in ib["son_olay"])
            + f"<div style='font-size:.72rem;color:#9CA3AF;margin-top:8px'>İKİ SENARYO</div>"
            f"<div style='font-size:.85rem;color:#34D399'>▲ {_e(ib['senaryo']['yukari'])}</div>"
            f"<div style='font-size:.85rem;color:#F87171'>▼ {_e(ib['senaryo']['asagi'])}</div>"
            f"<div style='font-size:.72rem;color:#9CA3AF;margin-top:8px'>İPTAL</div>"
            + "".join(f"<div style='font-size:.85rem;color:#F59E0B'>{_e(x)}</div>" for x in ib["iptal"])
            + f"<div style='font-size:.78rem;color:#9CA3AF;margin-top:8px'>Plan testi: {_e(ib['plan_testi'])}</div>"
            f"<div style='font-size:.72rem;color:#6B7280;margin-top:4px'>{TAVSIYE_DEGIL}</div></div>")


def _onay(kr):
    if kr["tur"] == "yok":
        return "kurulum yok"
    if kr["tur"] == "kirilim":
        return "kırılım hacimle " + ("onaylı" if kr["onay"] else "onaysız") + "; geri test henüz yok"
    return "onay " + ("var" if kr["onay"] else "yok")


def koc_bolumleri(a):
    """Trader koçu: 6 bölüm. İlk bakışta yazılanı tekrar etmez; ayrıntı ve parçaları verir."""
    pz, g, sk, sv, ho, kr, rk = a.piyasa, a.guc, a.sektor, a.seviyeler, a.hacim, a.kurulum, a.risk
    gen = (f"BIST 50'de 50 günlük ortalama üstündeki hisse {_y(pz.get('genislik50'), 0, False)} (20 gün önce "
           f"{_y(pz.get('genislik50_20'), 0, False)}), 200 günlük üstündeki {_y(pz.get('genislik200'), 0, False)} (20 gün önce "
           f"{_y(pz.get('genislik200_20'), 0, False)}); endeks oynaklığı {pz.get('oynaklik_ad', 'veri yok')}.")
    seviye = []
    for b in sv["destekler"] + sv["direncler"]:
        seviye.append(f"{_f(b['alt'])}–{_f(b['ust'])}: {b['rol']}; {b['neden']}; kalite {_f(b['kalite'], 1)}"
                      + (" (güçlü)" if b["guclu"] else ""))
    if sv.get("icinde"):
        b = sv["icinde"]
        seviye.append(f"Fiyat {_f(b['alt'])}–{_f(b['ust'])} bölgesinin içinde: bu bölge destek sayılmaz.")
    uy = " ".join(u["metin"] for u in a.uyarilar) or "Uyarı yok (başarısız kırılım, aşağı kırılım geri testi, OBV uyumsuzluğu)."
    return [
        {"baslik": "1. Piyasa", "metin": f"{pz['trend_metin']} {gen}"},
        {"baslik": "2. Hisse gücü ve sektör", "metin": f"{g['metin']} {sk['metin']}"},
        {"baslik": "3. Yapı (BOS / CHoCH)", "metin": f"{a.yapi['gunluk']['metin']} {a.yapi['haftalik']['metin']}"},
        {"baslik": "4. Seviyeler", "metin": " · ".join(seviye) or "Fiyatın %20 yakınında seviye yok."},
        {"baslik": "5. Hacim, oynaklık ve uyarılar", "metin": f"{ho['metin']} {uy}"},
        {"baslik": "6. Kurulum, risk ve benzer durumlar",
         "metin": f"Kurulum: {kr['ad']} ({_onay(kr)}). {kr['kural']} "
                  + (f"(Karar {a.karar['giris']}: aşağıdaki giriş/lot hesabı yalnız bilgi.) " if a.karar['giris'] == 'UZAK DUR' else "")
                  + f"{rk['metin']} "
                  f"{a.benzer['metin']} Bağlam: {a.baglam['metin']}"},
    ]


def grafik_cizgileri(a):
    """tv_grafik ek_cizgi: [(fiyat, etiket, renk)]; etikette tarih ve neden. + yapı olayları (son 3)."""
    sv, k, r = a.seviyeler, a.karar, a.risk
    out = []
    for b in sv["direncler"]:
        out.append((b["alt"], f"DİRENÇ {_t(b['son_tarih'])[:5]} {len(b['uyeler'])} dönüş", "neg"))
    for b in sv["destekler"]:
        out.append((b["ust"], f"DESTEK {_t(b['son_tarih'])[:5]} {len(b['uyeler'])} dönüş", "poz"))
    out.append((k["iptal_kisa"], "İPTAL (günlük)", "turuncu"))
    if r["hedef"] is not None:
        out.append((r["hedef"], "İLK GÜÇLÜ ENGEL", "neg"))
    if k.get("beklenen_fiyat") is not None:
        out.append((k["beklenen_fiyat"], "BEKLENEN", "ai"))
    return out, a.yapi["grafik"]


def telegram_metni(a):
    k = a.karar
    return "\n".join([f"{a.sembol.replace('.IS', '')} {_f(a.fiyat)} ({_t(a.tarih)})",
                      f"Hisse: {k['hisse']} · Giriş: {k['giris']}" + (f" · {k['etiket']}" if k.get("etiket") else ""),
                      a.ozet, k["iptal_kisa_metin"], k["iptal_uzun_metin"], f"Plan testi: {k['plan_testi']}", TAVSIYE_DEGIL])


def pdf_bolumu(a):
    """PDF / kurumsal rapor için düz metin bölümü."""
    satir = [f"ANALİZ MOTORU — {a.sembol} {_t(a.tarih)}", telegram_metni(a), "", "Anlatım:"]
    satir += [f"{i + 1}. {c}" for i, c in enumerate(a.anlatim)]
    satir += ["", "Trader koçu:"] + [f"{b['baslik']}: {b['metin']}" for b in koc_bolumleri(a)]
    return "\n".join(satir)


def kendi_plani(a, giris, zarar_kes, hedef, sermaye=None, risk_orani=None, bist=True):
    """Kullanıcının planını motorun aynı kurallarıyla değerlendirir. Dönüş: {uygun, maddeler [(ok, metin)], ro, lot}."""
    sermaye = sermaye or a.risk["sermaye"]
    risk_orani = risk_orani or a.risk["risk_orani"]
    m = []
    if not (giris and zarar_kes and hedef) or zarar_kes >= giris or hedef <= giris:
        return {"uygun": False, "maddeler": [(False, "Giriş > zarar kes ve hedef > giriş olmalı.")], "ro": None, "lot": 0}
    for ad, p in (("Giriş", giris), ("Zarar kes", zarar_kes), ("Hedef", hedef)):
        adim = fiyat_adimi(p, bist)
        ok = abs(round(p / adim) * adim - p) < 1e-6
        m.append((ok, f"{ad} {_f(p)}: fiyat adımı {_f(adim)} ile {'uyumlu' if ok else 'uyumsuz, en yakın ' + _f(yuvarla(p, bist))}."))
    r = giris - zarar_kes
    m.append((r >= ZK_MIN_ATR * a.atr - 1e-9, f"Zarar kes girişten {_f(r / a.atr, 1)} ATR uzak (en az 1 ATR)."))
    ust = [b for b in a.seviyeler["tum_ust"] if b["alt"] > giris]
    engel = next((b for b in ust if b["guclu"]), None)
    atlanan = [b for b in ust if b["alt"] < hedef and (engel is None or b["alt"] <= engel["alt"])]
    ro = (hedef - giris) / r
    m.append((ro >= RO_MIN, f"R/Ö {_f(ro, 1)} (en az 1,5)."))
    if atlanan:
        b = atlanan[0]
        ro_ilk = (b["alt"] - giris) / r
        m.append((ro_ilk >= RO_MIN, f"Hedefe giderken {_f(b['alt'])}–{_f(b['ust'])} direnci aşılmalı; ona R/Ö {_f(ro_ilk, 1)}."))
    m.append((a.piyasa.get("isik") != "kirmizi", f"Piyasa ışığı {a.piyasa.get('isik_ad')}."))
    sk = zarar_kes
    destek = a.seviyeler["destekler"][0] if a.seviyeler["destekler"] else None
    if destek:
        m.append((sk < destek["alt"], f"Zarar kes en yakın desteğin ({_f(destek['alt'])}–{_f(destek['ust'])}) "
                                      f"{'altında' if sk < destek['alt'] else 'üstünde: destek içinde/üstünde stop erken çalışabilir'}."))
    lot = int(math.floor(sermaye * risk_orani / r))
    taban = yuvarla(a.fiyat * (1 - GUNLUK_LIMIT), bist, 1)
    m.append((True, f"{_f(sermaye, 0)} TL ve %{risk_orani * 100:.1f} riskle {lot} lot; taban ({_f(taban)}) riski "
                    f"{_f((giris - taban) * lot, 0)} TL."))
    return {"uygun": all(ok for ok, _ in m), "maddeler": m, "ro": ro, "lot": lot}
