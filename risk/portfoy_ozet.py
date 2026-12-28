"""Portföyün sade özeti: para nereye yığılmış, hangileri birlikte oynuyor, kötü günde ne kaybedersin (28.12.2026, kullanıcı isteği). Yeni risk ölçüsü kurmaz: a3_risk'in sayılarını cümleye çevirir, sektör payını ekler.
AL/SAT demez; kişisel veri bu işlevlerden dışarı çıkmaz."""
from __future__ import annotations

from kurum.bicim import f, y
from risk.sektor import sektor

SEKTOR_COK, HISSE_COK, BIRLIKTE, SOK = .40, .30, .60, .10                        # payın "yığılma" sayıldığı sınırlar; birlikte oynama: günlük getiri korelasyonu
TAVSIYE = "Yatırım tavsiyesi değildir."


def grup(sembol: str, kripto: bool = False) -> str:
    if kripto or sembol.endswith(("-USD", "-USDT")):
        return "Kripto"
    if sembol.endswith(".IS"):
        return sektor(sembol)
    return "Altın ve emtia" if sembol.endswith("=F") or sembol.startswith("GRAM-") else "Döviz" if sembol.endswith("=X") else "ABD hisseleri"


def sektor_payi(satirlar: list[dict]) -> list[tuple[str, float, list[str]]]:
    """[(grup, pay, semboller)], büyükten küçüğe. Sektörü bilinmeyen hisseler toplanmaz: "Diğer" bir sektör değildir."""
    out: dict[str, list] = {}
    for x in satirlar:
        g = grup(x["sembol"], bool(x.get("kripto")))
        g = x["sembol"].removesuffix(".IS") if g == "Diğer" else g
        out.setdefault(g, []).append((x["sembol"].removesuffix(".IS"), float(x["agirlik"]) / 100))
    return sorted(((g, sum(p for _, p in l), [s for s, _ in sorted(l, key=lambda q: -q[1])]) for g, l in out.items()), key=lambda q: -q[1])


def ozet(satirlar: list[dict], risk: dict | None, toplam: float, para: str) -> tuple[str, list[str]]:
    """(başlık, maddeler). satirlar: a3_degerle çıktısı (agirlik yüzde); risk: a3_risk çıktısı ya da None."""
    if not satirlar or toplam <= 0:
        return "", []
    m, n = [], len(satirlar)
    tl = lambda v: f"{f(round(abs(v)))} {'TL' if para == 'TRY' else para}"
    en = max(satirlar, key=lambda x: x["agirlik"])
    pe, ad = float(en["agirlik"]) / 100, en["sembol"].removesuffix(".IS")
    sk = [q for q in sektor_payi(satirlar) if len(q[2]) > 1]
    yig = bool(sk) and sk[0][1] >= SEKTOR_COK
    if n == 1:
        m.append(f"**Tek varlık:** paranın tamamı {ad} üzerinde. Bu şirkete gelecek tek kötü haber bütün paranı etkiler.")
    elif pe >= HISSE_COK:
        m.append(f"**En büyük parça:** {ad}, paranın {y(pe, 0)} kadarı. Tek başına %20 düşerse portföyün yaklaşık {y(pe * .2, 1)} erir ({tl(toplam * pe * .2)}).")
    if yig:
        m.append(f"**Sektör yığılması:** paranın {y(sk[0][1], 0)} kadarı {sk[0][0]} grubunda ({', '.join(sk[0][2])}). Bu gruba gelen kötü haber hepsini birlikte düşürür.")
    bir = []
    if risk is not None and n > 1:
        k, c = risk["kol"], risk["corr"]
        bir = sorted(((float(c.iloc[i, j]), k[i], k[j]) for i in range(len(k)) for j in range(i + 1, len(k)) if c.iloc[i, j] >= BIRLIKTE), reverse=True)
        if bir:
            m.append("**Birlikte oynayanlar:** " + "; ".join(f"{a.removesuffix('.IS')} ile {b.removesuffix('.IS')}" for _, a, b in bir[:3]) + ". İkisini birden tutmak riski pek bölmez.")
        else:
            m.append("**Birlikte oynama:** hiçbir ikili belirgin biçimde aynı anda oynamıyor; bu iyi. Sert düşüş günlerinde yine de hepsi birlikte düşebilir.")
        r = max(risk["rc"], key=lambda q: risk["rc"][q])
        if risk["rc"][r] >= risk["w"][r] + .10:
            m.append(f"**Riski en çok taşıyan:** {r.removesuffix('.IS')}. Paranın {y(risk['w'][r], 0)} kadarı ama oynaklığın {y(risk['rc'][r], 0)} kadarı ondan geliyor.")
    if risk is not None:
        m.append(f"**Kötü bir günde:** yaklaşık 20 günde bir {y(risk['var95'], 1)} ({tl(toplam * risk['var95'])}) ya da daha fazla kaybedersin. Son dönemdeki en büyük düşüşü {y(abs(risk['mdd']), 0)} oldu.")
        if risk.get("beta_p") is not None and risk["beta_p"] > 0:
            q = risk["beta_p"] * SOK
            m.append(f"**Borsa %10 düşerse:** portföyün yaklaşık {y(q, 0)} ({tl(toplam * q)}) düşmesi beklenir.")
    bas = "Tek hisseye bağlısın" if n == 1 else "Paran tek yere yığılmış" if yig or pe >= .5 else "Bir hissenin ağırlığı fazla" if pe >= HISSE_COK else "Hisselerin birlikte oynuyor" if len(bir) >= 2 else "Dağılım dengeli görünüyor"
    return bas, m
