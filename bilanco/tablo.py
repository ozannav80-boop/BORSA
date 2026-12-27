"""Mali tablolar: İş Yatırım'ın herkese açık şirket kartı verisi (KAP bildirimlerinden), ortak kalem adlarıyla. Streamlit'siz.

İki bilgi her hesabın temelidir:
1) Tutarlar yıl başından birikimlidir (9 ay = Ocak–Eylül).
2) TMS 29 uygulayan şirkette geçen yılın aynı dönemi, bugünkü raporun parasıyla yeniden yazılır. BIMAS Eylül 2025 kârı: o gün 11,25, Eylül 2026 raporunda 14,60 milyar; oran 1,297 =
   Eylül 2026 yıllık enflasyonu. Banka, sigorta ve tablosunu dolar/avro ile tutan şirkette (THYAO) bu yapılmaz. Hangisi olduğu şirketin kendi rakamından anlaşılır (endeksli_mi).
Bütün gerçek (enflasyondan arındırılmış) karşılaştırmalar buradaki deger() ile aynı paraya çevrilerek yapılır.
"""
from __future__ import annotations

import json
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date

from bilanco import enflasyon as E

ADRES = "https://www.isyatirim.com.tr/_layouts/15/IsYatirim.Website/Common/Data.aspx/MaliTablo?companyCode={kod}&exchange=TRY&financialGroup={grup}&{q}"
KAYNAK = "İş Yatırım (KAP bildirimleri)"
SANAYI, BANKA, SIGORTA = "sanayi", "banka", "sigorta"
Donem = tuple[int, int]
# ortak ad -> kaynaktaki kod(lar); birden çoksa toplanır
KOD = {
    SANAYI: dict(donen="1A", nakit="1AA", fin_yat="1AB", alacak="1AC", stok="1AF", duran="1AK", maddi="1BG", kullanim="1BFAA", yatirim_gm="1BF", maddi_olmayan="1BH", aktif="1BL", kisa_yuk="2A", fb_kisa=("2AA", "2AAG"), ticari_borc="2AAGAA",
                 uzun_yuk="2B", fb_uzun=("2BA", "2BB"), oz_toplam="2N", ozkaynak="2O", sermaye="2OA", net_bilanco="2OCF", azinlik="2ODA",
                 satis=("3C", "3CAC"), brut="3D", pazarlama="3DA", yonetim="3DB", arge="3DC", fvok="3H", yatirim_gelir=("3HA", "3HAA"), istirak="3HAC", fin_gider="3HC", vergi_oncesi="3I", net="3Z",
                 amortisman="4B", ihracat="4BD", yurtici="4BC", kur_pozisyon="4BE", isletme_nakit="4C", capex="4CAI", serbest="4CB", temettu="4CBB", sermaye_artirim="4CBC"),
    BANKA: dict(aktif="1Z", kredi=("1AF", "1AG", "1AL"), nakit="1A", menkul=("1AA", "1AE", "1AK"), mevduat="2A", ozkaynak="2O", sermaye="2OA", net_bilanco="2OV", azinlik="2OVA",
                faiz_gelir="3A", faiz_gider="3B", net_faiz="3C", komisyon="3CA", ticari="3CC", faaliyet_gelir="3CE", karsilik="3CF", gider="3CG", vergi_oncesi="3CL", net="3ZA"),
    SIGORTA: dict(aktif="1Z", ozkaynak="2O", net_bilanco="2MEZ", satis="3AAAA", kazanilmis_prim="3AA", hasar="3BA", teknik_kar="3K", yatirim_gelir="3L", net="3Z"),
}
BILANCO = {"donen", "nakit", "yatirim_gm", "fin_yat", "alacak", "stok", "duran", "maddi", "kullanim", "maddi_olmayan", "aktif", "kisa_yuk", "fb_kisa", "ticari_borc", "uzun_yuk", "fb_uzun", "oz_toplam", "ozkaynak", "sermaye", "net_bilanco",
           "azinlik", "kredi", "menkul", "mevduat", "kur_pozisyon"}                # günün fotoğrafı; ötekiler yıl başından birikir
PAY_GRUBU = {"KRDMD": 1_140_000_000 / 780_226_052}                              # kaynak Kardemir'in tablosunu yalnız D grubunun payı kadar yazar (Yahoo'daki açıklanan tutarın tam %68,4'ü); şirketin tamamına çevrilir
GRUP = {SANAYI: "XI_29", BANKA: "UFRS_K", SIGORTA: "UFRS_K"}


def geri(d: Donem, n: int = 1) -> Donem:
    """n çeyrek önceki dönem."""
    s = d[0] * 4 + d[1] // 3 - 1 - n
    return s // 4, (s % 4 + 1) * 3


def son_ceyrek(bugun: date | None = None) -> Donem:
    """Bitmiş son çeyrek (bilançosu henüz gelmemiş olabilir)."""
    b = bugun or date.today()
    return geri((b.year, (b.month - 1) // 3 * 3 + 3))


def _istek(kod: str, grup: str, d: list[Donem]) -> list[dict]:
    d = (d + [d[-1]] * 4)[:4]
    q = "&".join(f"year{n + 1}={y}&period{n + 1}={a}" for n, (y, a) in enumerate(d))
    for k in range(3):
        try:
            r = urllib.request.Request(ADRES.format(kod=kod, grup=grup, q=q), headers={"User-Agent": "Mozilla/5.0"})
            return json.load(urllib.request.urlopen(r, timeout=25)).get("value") or []
        except Exception:
            if k == 2:
                raise
            time.sleep(1 + 2 * k)
    return []


def _turu(satir: list[dict]) -> str:
    k = {r["itemCode"]: (r.get("itemDescTr") or "") for r in satir}
    return SANAYI if "1BL" in k else BANKA if "FAİZ" in k.get("3A", "").upper() else SIGORTA


def coz(satir: list[dict], d: list[Donem], tur: str) -> dict[Donem, dict[str, float]]:
    """Ham satırlar -> {dönem: {kalem: tutar}}. Toplam varlığı boş olan dönem yayımlanmamıştır, atılır."""
    ham = {r["itemCode"]: r for r in satir}
    out: dict[Donem, dict[str, float]] = {}
    for n, don in enumerate(d[:4]):
        def al(k: str) -> float | None:
            v = (ham.get(k) or {}).get(f"value{n + 1}")
            return float(v) if v not in (None, "") else None
        t = {}
        for ad, kod in KOD[tur].items():
            z = [al(k) for k in (kod if isinstance(kod, tuple) else (kod,))]
            if any(v is not None for v in z):
                t[ad] = sum(v or 0.0 for v in z)
        if tur == BANKA and t.get("ozkaynak") is not None:
            t["ozkaynak"] -= t.get("azinlik") or 0                                # bankada 2O azınlık payını da içerir (ISCTR 551,6; ana ortaklığın payı 458,2 milyar)
        if t.get("aktif"):
            out[don] = t
    return out


def derin(ceyrek: int = 12, yil: int = 10):
    """Dönem planı: son çeyrekten geriye doğru çeyrekler ve yıl sonları."""
    return lambda son: list(dict.fromkeys([geri(son, n) for n in range(ceyrek + 1)] + [(son[0] - n, 12) for n in range(1, yil + 1)]))


def cek(sembol: str, plan=None, tur: str | None = None, isci: int = 3) -> dict | None:
    """Bir şirketin tabloları: {kod, tur, son, donem: {(yıl, ay): {...}}, cekim}. plan(son) istenen dönemleri verir. Son bilanço henüz gelmediyse bir önceki çeyrekten başlar. Yoksa None."""
    kod, plan = sembol.removesuffix(".IS").upper(), plan or derin()
    son, ilk, grup = son_ceyrek(), {}, None
    for _ in range(4):                                                          # en son yayımlanmış çeyreği bul
        d = plan(son)[:4]
        for g in ([GRUP[tur]] if tur else ["XI_29", "UFRS_K", "UFRS"]):
            satir = _istek(kod, g, d)
            if satir:
                break
        if satir:
            tur, grup = tur or _turu(satir), g
            z = coz(satir, d, tur)
            ilk.update(z)
            if son in z:
                break
        else:                                                                   # hiçbir tablo türünde kaydı yok (leasing, faktoring): boşuna geriye gidilmez
            return None
        son = geri(son)
    if son not in ilk:
        return None
    kalan = [q for q in plan(son) if q not in ilk]
    paket = [kalan[n:n + 4] for n in range(0, len(kalan), 4)]
    with ThreadPoolExecutor(isci) as p:
        for d, s in zip(paket, p.map(lambda q: _istek(kod, grup, q), paket)):
            ilk.update(coz(s, d, tur))
    if kod in PAY_GRUBU:
        ilk = {d: {k: v * PAY_GRUBU[kod] for k, v in z.items()} for d, z in ilk.items()}
    return dict(kod=kod, tur=tur, son=son, donem=dict(sorted(ilk.items())), cekim=str(date.today()), para="TRY", kaynak=KAYNAK)


def yaz(t: dict) -> dict:
    """JSON'a yazılabilir hali."""
    return {**t, "son": f"{t['son'][0]}-{t['son'][1]:02d}", "donem": {f"{y}-{a:02d}": {k: round(v) if abs(v) >= 1000 else v for k, v in z.items()} for (y, a), z in t["donem"].items()}}


def oku(j: dict) -> dict:
    d = lambda k: (int(k[:4]), int(k[5:]))
    return {**j, "son": d(j["son"]), "donem": {d(k): v for k, v in j["donem"].items()}}


# ---------- satın alma gücü ----------
def endeksli_mi(t: dict) -> bool:
    """Şirket TMS 29 (enflasyon muhasebesi) uyguluyor mu? Ara dönem kârının bugünkü rapordaki hali ile o günkü bilançodaki hali enflasyon kadar ayrışıyorsa evet."""
    if t["tur"] != SANAYI or t.get("para", "TRY") != "TRY":
        return False
    evet = hayir = 0
    for (y, a), z in t["donem"].items():
        if a == 12 or y < 2024 or (y + 1, a) > t["son"] or not z.get("net_bilanco") or z.get("net") is None:
            continue
        r, b = z["net"] / z["net_bilanco"], E.carpan((y, a), (y + 1, a))
        evet, hayir = evet + (abs(r / b - 1) < .03), hayir + (abs(r - 1) < .03)
    return evet >= hayir                                                         # ölçülemeyen sanayi şirketi kurala uyar: SPK 2023 sonundan beri zorunlu tutuyor


def _yil_sonu_gucu(t: dict, d: Donem) -> Donem:
    """Kaynağın yıl sonu tablosunu hangi ayın parasına çevirdiği: ertesi yılın tablosu yayımlandıysa onun, yoksa son raporun."""
    s = (d[0] + 1, 12)
    return s if s in t["donem"] else max(d, t["son"])


def _sahte_enflasyonu_geri_al(t: dict) -> None:
    """Kaynak, 2024 ve sonrasının yıl sonu tablosunu enflasyon muhasebesi UYGULAMAYAN sanayi şirketinde de enflasyonla çarpar. 26.12.2026'da Yahoo'daki açıklanan rakamlarla 16 dövizli şirkette
    sınandı: 2025 tam 1,243, 2024 tam 1,309 kat; 2023 ve öncesi, bankalar ve sigortalar 1,000. THYAO'nun 2024 kârı 113,4 milyarken 148,4 görünüyor, son 12 ay kârı şişiyordu."""
    for d, z in t["donem"].items():
        if d[1] == 12 and d[0] >= 2024 and t["son"] > d:
            k = E.carpan(d, _yil_sonu_gucu(t, d))
            t["donem"][d] = {a: v / k for a, v in z.items()}


def _guc(t: dict, d: Donem, kalem: str) -> tuple[str, Donem]:
    """Kayıtlı tutarın hangi ayın parasıyla yazıldığı: ('ay', (yıl, ay)) ya da yıl içine yayılmış ('ort', (yıl, ay)).
    TMS 29'da her dönem, onu karşılaştırma sütununda kullanan en son raporun parasıyla durur: ara dönem kârı bir yıl sonraki aynı dönemin; yıl sonu tablosu ise ertesi yılın son yayımlanan
    raporunun parasıyla. Kanıt (BIMAS): 2025 yıl sonu nakdi 4,30 = Eylül 2026 raporundaki dönem başı nakit; 2024 yıl sonu nakdi 3,68 × Aralık 2025 → Eylül 2026 enflasyonu 1,243 = 4,58, yine rapordaki sayı."""
    y, a = d
    if t["endeksli"] and (y >= 2023 or (y == 2022 and a == 12)):
        if a == 12:
            return "ay", _yil_sonu_gucu(t, d)
        return "ay", (y + 1, a) if (y + 1, a) <= t["son"] and kalem not in BILANCO else d      # ara dönem bilançosu yeniden yazılmaz
    return ("ay", d) if kalem in BILANCO else ("ort", d)


def deger(t: dict, d: Donem, kalem: str, guc: Donem | str = "bugun") -> float | None:
    """Kalemin istenen paradaki değeri. guc: 'bugun' = son açıklanan TÜFE ayının parası, 'kayit' = kaynaktaki sayı, 'yayin' = o dönemin kendi parası, (yıl, ay) = o ayın parası."""
    v = t["donem"].get(d, {}).get(kalem)
    if v is None or guc == "kayit" or t.get("para", "TRY") != "TRY":
        return v
    tip, b = _guc(t, d, kalem)
    if guc == "yayin":
        return v * E.carpan(b, d) if tip == "ay" and b != d else v
    h = E.son_ay() if guc == "bugun" else guc
    return v * E.i(*h) / (E.i(*b) if tip == "ay" else E.ort(*b))


def son12(t: dict, kalem: str, d: Donem | None = None) -> float | None:
    """Son 12 ayın toplamı, dönem sonunun parasıyla: bu yıl + geçen yılın tamamı − geçen yılın aynı dönemi. Enflasyon muhasebesi olmayan şirkette yayımlanan sayılar olduğu gibi toplanır.
    BIMAS Eylül 2026: net kâr 34,7 milyar, F/K 13,58; Fintables ile aynı."""
    if d is None and "son12" in t:                                                # ABD: son dört çeyrek kaynaktan hazır gelir
        return t["son12"].get(kalem, t["donem"][t["son"]].get(kalem))
    d = d or t["son"]
    al = (lambda q: deger(t, q, kalem, d)) if t["endeksli"] and d >= (2022, 12) else (lambda q: t["donem"].get(q, {}).get(kalem))
    if d[1] == 12:
        return al(d)
    z = [al(d), al((d[0] - 1, 12)), al((d[0] - 1, d[1]))]
    return z[0] + z[1] - z[2] if None not in z else None


def ceyrek(t: dict, kalem: str, d: Donem, guc: Donem | str = "bugun") -> float | None:
    """Tek çeyreğin tutarı (birikimli iki dönemin farkı, aynı parayla)."""
    if kalem in BILANCO:
        return deger(t, d, kalem, guc)
    if guc in ("yayin", "kayit"):
        guc = d
    v = deger(t, d, kalem, guc)
    if d[1] == 3 or v is None:
        return v
    o = deger(t, geri(d), kalem, guc)
    return None if o is None else v - o


def hazirla(t: dict | None) -> dict | None:
    if t is not None and "endeksli" not in t:                                    # iki kez çağrılırsa ikinci kez bölünmesin
        t["endeksli"] = endeksli_mi(t)
        if t["tur"] == SANAYI and not t["endeksli"] and t.get("para", "TRY") == "TRY":
            _sahte_enflasyonu_geri_al(t)
    return t
