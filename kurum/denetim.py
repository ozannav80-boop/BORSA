"""Akşam denetimi: BIST 50'nin bütün yorum, kart ve planlarını okur, ham fiyatla karşılaştırır. Sonuç Bugün sayfasında yazar.

Denetim çökerse liste ve defter yine yazılır; sonuç "yapılamadı" olur, "sorun yok" denmez.
"""
from __future__ import annotations

from kurum import anlatim, cumle, islem_plani, kilit, kutu, plan_denetim, sorular, uzun, yorum


def metinler(a: dict) -> list[str]:
    """Hissenin ekrana çıkan bütün metinleri."""
    return [yorum.kisa(a), *anlatim.anlat(a), *(q["metin"] for q in yorum.ayrinti(a)), *(c for _, c in sorular.cevaplar(a)), *(m for _, l in islem_plani.adimlar(a) for m in l), *(m for _, m in islem_plani.dikkat(a)), *(m for p in a["anlam"]["planlar"] for _, m in plan_denetim.denetle(a, p)), *uzun.satirlar(a), *kilit.satirlar(a), *kutu.satirlar(a), kutu.aralik(a), kutu.erken(a), kutu.sebep(a), *(m for _, m in kutu.sebep_kutusu(a)), kutu.trade(a), *(m for l in kutu.trade_kartlari(a) for m in l), kutu.al_sat_aralik(a), *kutu.kirilim(a), *kutu.elinde(a)]


def tara(analizler: list[dict]) -> dict:
    """{hisse, iddia, sorun: [{sembol, ne}]}"""
    from olcum.kurum_tarama import denetle
    n, iddia, sorun = 0, 0, []
    for a in analizler:
        if not a["gecerli"]:
            continue
        n += 1
        try:
            iddia += sum(len(k.findall(c)) for m in metinler(a) for c in cumle.BOL.split(m) for _, k, _ in cumle.KURAL)
            sorun += [dict(sembol=a["sembol"], ne=m) for m in dict.fromkeys(denetle(a))]
        except Exception as h:
            sorun.append(dict(sembol=a["sembol"], ne=f"denetim yapılamadı ({type(h).__name__})"))
    return dict(hisse=n, iddia=iddia, sorun=sorun)


def metin(d: dict | None) -> tuple[bool, str] | None:
    """(temiz mi, Bugün sayfasındaki cümle). Denetim kaydı yoksa None."""
    if not d:
        return None
    if d.get("hata"):
        return False, f"Yorum denetimi bu akşam yapılamadı ({d['hata']}); yorumları denetlenmemiş say."
    if not d["sorun"]:
        return True, f"Yorum denetimi: {d['hisse']} hissede {d['iddia']} iddia ham fiyatla karşılaştırıldı, tutmayan çıkmadı. Bu, yorumların kendi içinde doğru olduğunu gösterir; kazandıracağını değil."
    ad = ", ".join(dict.fromkeys(q["sembol"].removesuffix(".IS") for q in d["sorun"]))
    return False, f"Yorum denetimi {len(d['sorun'])} sorun buldu: {ad}. Bu hisselerde yoruma güvenmeden önce grafiğe bak. İlki: {d['sorun'][0]['ne']}."
