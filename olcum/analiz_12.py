"""Karne [9] için 12 gerçek analizin tam metni (kod görmeyen okuyucu için) + cevap anahtarı."""
import json
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))
HEDEF = KOK / "olcum" / "sonuclar" / "analiz_12"
LISTE = [("TUPRS.IS", "2026-12-18"), ("BIMAS.IS", "2026-12-16"), ("THYAO.IS", "2026-12-18"), ("GARAN.IS", "2026-12-18"),
         ("ASELS.IS", "2026-12-17"), ("EREGL.IS", "2026-12-15"), ("KCHOL.IS", "2026-12-18"), ("SASA.IS", "2026-12-12"),
         ("AKBNK.IS", "2026-12-11"), ("FROTO.IS", "2026-12-18"), ("PGSUS.IS", "2026-12-16"), ("TCELL.IS", "2026-12-18")]


def metin(a):
    import analiz_ekran as AE
    ib = AE.ilk_bakis(a)
    L = [f"# {a.sembol} · {a.tarih:%d.%m.%Y} kapanışı", "", f"HİSSE: {ib['hisse']} · GİRİŞ: {ib['giris']}"]
    if ib["etiket"]:
        L.append(ib["etiket"])
    L += ["", ib["ozet"], "", "Fiyat merdiveni:"] + [f"- {et}" for _, et, _ in ib["merdiven"]]
    L += ["", "Son BOS/CHoCH:"] + [f"- {x}" for x in ib["son_olay"]]
    L += ["", f"▲ {ib['senaryo']['yukari']}", f"▼ {ib['senaryo']['asagi']}", ""] + [f"- {x}" for x in ib["iptal"]]
    L += ["", "Neden bu karar: " + " ".join(ib["nedenler"]), f"Plan testi: {ib['plan_testi']}", "", "## Anlatım", ""]
    L += [" ".join(a.anlatim), "", "## Trader koçu", ""]
    L += [f"**{b['baslik']}** {b['metin']}" for b in AE.koc_bolumleri(a)]
    L += ["", AE.TAVSIYE_DEGIL]
    return "\n".join(L)


def main():
    import analiz_motoru as AM
    ev = AM.evren_yukle()
    e = AM.onbellek_yukle("XU100.IS")
    anahtar = {}
    for i, (s, t) in enumerate(LISTE, 1):
        a = AM.analiz_et(s, ev[s], e, ev, tarih=t)
        (HEDEF / f"{i:02d}_{s.replace('.IS', '')}_{a.tarih:%Y-%m-%d}.md").write_text(metin(a), encoding="utf-8")
        anahtar[f"{i:02d}"] = {"sembol": s, "tarih": f"{a.tarih:%Y-%m-%d}", "hisse": a.karar["hisse"], "giris": a.karar["giris"],
                               "neden": a.karar["nedenler"], "iptal_kisa": a.karar["iptal_kisa"],
                               "iptal_uzun": a.karar["iptal_uzun"], "beklenen": a.karar.get("beklenen_fiyat")}
        print(i, s, t, a.karar["hisse"], a.karar["giris"], a.karar["iptal_kisa"])
    (KOK / "olcum" / "sonuclar" / "analiz_12_anahtar.json").write_text(json.dumps(anahtar, ensure_ascii=False, indent=1),
                                                                         encoding="utf-8")


if __name__ == "__main__":
    main()
