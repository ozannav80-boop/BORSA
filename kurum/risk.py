"""Risk masası: planı BIST fiyat adımına oturtur, masraf ve kaymayı düşer, kaç lot alınabileceğini söyler."""
from __future__ import annotations

import math

from kurum.bicim import f, oran
from kurum.teknik import RO_MIN
from kurum.veri_motoru import adima_yuvarla
from kurum.pazar import etkin, fiyat_adimi, net_getiri
from olcum.maliyet import KOMISYON
from risk.boyut import POZ_SINIR

RISK_PAY = 0.01                              # işlem başına sermayenin %1'i; tek hisseye en çok POZ_SINIR (%20)
UZAK_ATR, UZAK_YUZDE = 2.0, 0.06             # bundan uzaktaki alım yeri "bugünün planı" sayılmaz
ILK_MIN = 1.0                                # ilk satışın kazancı en az stoptaki kayıp kadar olmalı (29.12.2026, kullanıcı: "4 TL için mi risk alıyoruz"); böyle olmayan planlar geçmişte üç dönemde de daha kötüydü
AD = {"yukari": "Kırılım", "cekilme": "Geri çekilme", "yakin": "Yakın geri çekilme"}


def _oran(g: float, zk: float, h1: float, h2: float) -> float:
    """Yarı yarıya satışta masraf dahil kazanç / risk."""
    k = -float(net_getiri(g, zk))
    return .5 * (float(net_getiri(g, h1)) + float(net_getiri(g, h2))) / k if k > 0 else 0.0


def kesir(ust: float) -> int:
    """Adet kaçta bir hassasiyetle yazılır: hissede 1 (tam lot), kriptoda fiyata göre 100 ya da 10.000."""
    return (10_000 if ust >= 100 else 100 if ust >= 1 else 1) if etkin().get("kesirli") else 1


def plan(kod: str, p: dict, fiyat: float, atr: float, sermaye: float = 100_000.0) -> dict:
    """teknik.planlar çıktısı -> ekranda gösterilecek plan. Kapanış şartlıdır; giriş ertesi açılıştır."""
    tetik = adima_yuvarla(p["giris"], 1 if kod == "yukari" else -1)
    zk = adima_yuvarla(p["stop"], -1)
    h1, h2 = adima_yuvarla(p["h1"], -1), adima_yuvarla(p["h2"], -1)
    giris = tetik + fiyat_adimi(tetik) if kod == "yukari" else tetik
    ust = giris + 0.5 * atr                                                        # bunun üstünde açılırsa kovalanmaz; ilk hedef yakınsa yolun yarısı sınırdır
    ust = max(giris, adima_yuvarla(min(ust, (giris + h1) / 2) if h1 > giris else ust, -1))
    while ust > giris and _oran(ust, zk, h1, h2) < 1:                                # geç girişte kazanç yeri riskin altına inmesin: sınır oradan aşağı çekilir
        ust = max(giris, adima_yuvarla(ust - fiyat_adimi(ust), -1))
    ka, k1, k2 = (float(net_getiri(giris, z)) for z in (zk, h1, h2))
    ku = float(net_getiri(ust, zk))                                                  # izin verilen EN GEÇ girişteki kayıp: lot buna göre, %1 sözü her girişte tutar
    ro1, ro2 = k1 / -ka if ka < 0 else 0.0, 0.5 * (k1 + k2) / -ka if ka < 0 else 0.0
    uz = tetik / fiyat - 1
    mal = (ust + fiyat_adimi(ust)) * (1 + KOMISYON)                                  # bir lotun kayma ve komisyonlu maliyeti: kayıp oranı buna göredir (ADESE 0,43 TL: %1 yerine %1,02 çıkıyordu)
    kes = kesir(ust)                                                                 # kriptoda kesirli adet: 100.000 dolarla 0,44 Bitcoin alınabilir
    lot = max(0, min(math.floor(kes * sermaye * RISK_PAY / (mal * -ku)), math.floor(kes * sermaye * POZ_SINIR / ust))) if ku < 0 and not etkin().get("alinmaz") else 0      # endeks doğrudan alınmaz: adet yazılmaz
    lot = lot / kes if kes > 1 else lot
    neden = None
    if not zk < giris < h1:
        neden = "ilk hedef girişe çok yakın"
    elif ro2 < RO_MIN:
        neden = f"1 lira riske yalnız {oran(ro2, RO_MIN)} lira kazanç yeri var"
    elif ro1 < ILK_MIN:
        neden = f"ilk satış yeri ({f(h1)}) riske değmeyecek kadar yakın"
    yakin = abs(uz) <= UZAK_YUZDE and abs(tetik - fiyat) <= UZAK_ATR * atr
    return dict(kod=kod, ad=AD[kod], tetik=tetik, giris=giris, giris_ust=ust, stop=zk, h1=h1, h2=h2, ro1=ro1, ro=ro2, uygun=neden is None, neden=neden, yakin=yakin, uzaklik=uz,
                kayip=ka, kazanc1=k1, kazanc2=k2, masraf=2 * KOMISYON + 2 * fiyat_adimi(giris) / giris, lot=lot, en_cok_kayip=lot * mal * -ku, ilk_dar=ro1 < 1, sermaye=sermaye, h1_ara=bool(p.get("acik")))
