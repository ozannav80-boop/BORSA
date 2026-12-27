"""Usta yatırımcıların soru listeleri, şirketin kendi rakamlarıyla cevaplanır. Hesap olcu.py'dedir; burada yalnız soru, eşik ve anlatım vardır.

Eşiklerin kaynağı ARASTIRMA_TEMEL_USTALAR.md'dedir. Ustanın kendi sayısı yoksa ya da BIST için uyarlandıysa "bizim" diye işaretlenir. Bu listeler BIST'te kazandırdığı ölçülmüş kurallar
değildir: AL/SAT üretmez, şirketi tanımaya yarar. Yatırım tavsiyesi değildir.
"""
from __future__ import annotations

from bilanco.tablo import BANKA, SANAYI, SIGORTA
from kurum.bicim import s, y

EVET, HAYIR, BILINMIYOR = True, False, None


def _k(soru: str, durum: bool | None, deger: str, esik: str, neden: str, bizim: bool = False) -> dict:
    return dict(soru=soru, durum=None if durum is None else bool(durum), deger=deger, esik=esik, neden=neden, bizim=bizim)


def _y(v, h=0) -> str:
    return "veri yok" if v is None else y(v, h)


def _s(v, h=1) -> str:
    return "veri yok" if v is None else s(v, h)


def _q(v, kural) -> bool | None:
    return None if v is None else kural(v)


def _ort(d: dict | None) -> float | None:
    v = list((d or {}).values())
    return sum(v) / len(v) if len(v) >= 3 else None


def _zarar(o: dict) -> tuple[bool | None, str]:
    n, z = o.get("kar_yili") or 0, o.get("zarar_yili") or 0
    return (None if n < 4 else z == 0), (f"son {n} yılın hepsinde kâr" if z == 0 else f"son {n} yılın {z} tanesinde zarar") if n else "veri yok"


def _temettu(o: dict) -> tuple[bool | None, str]:
    t = o.get("temettu_yil")
    return (None, "veri yok") if not t or t[1] < 4 else (t[0] == t[1], f"son {t[1]} yılın {t[0]} tanesinde nakit temettü")


def buffett(o: dict, c: dict, x: dict) -> list[dict]:
    r, gercek = _ort(o.get("roe_yillar")), " (enflasyon düşülmüş)" if x["bist"] else ""
    rg = " (döviz bazlı)" if o.get("dovizli") else gercek
    z, zm = _zarar(o)
    out = [_k("Ortakların parasını iyi çalıştırıyor mu?", _q(r, lambda v: v >= .15), f"özkaynak kârlılığı {len(o.get('roe_yillar') or {})} yılda ortalama {_y(r)}{rg}", "en az %15",
              "Buffett yönetimi hisse başı kârın artışıyla değil, ortakların parasına yılda ne kazandırdığıyla ölçer. Beğendiği şirketlerde bu oran on yıl boyunca %15'in altına inmemişti."),
           _k("Kârı her yıl var mı?", z, zm, "zarar yılı yok", "Tahmin edilebilir şirket ister. Bir yıl çok, ertesi yıl hiç kazanmayan şirketin değeri hesaplanamaz.")]
    if o["tur"] == SANAYI:
        bo, nb = o.get("borc_ozkaynak"), o.get("net_borc")
        m, mo, sm = o.get("brut_marj"), _ort(o.get("brut_marj_yillar")), o.get("sahip_kazanci")
        sk = None if sm is None or not o.get("net") else sm / o["net"] if o["net"] > 0 else None
        out += [_k("Az borçla mı kazanıyor?", True if nb is not None and nb <= 0 else _q(bo, lambda v: v < .5), "borcundan çok nakdi var" if nb is not None and nb <= 0 else f"ortakların 1 lirasına karşı {_s(bo, 2)} lira finansal borç", "0,50 liranın altında",
                   "Gerçekten iyi işin borca ihtiyacı pek olmaz. Borçla şişirilen kârlılık ilk krizde söner.", True),
                _k("Maliyeti artınca fiyatına yansıtabiliyor mu?", None if None in (m, mo) else m >= mo - .01, f"brüt kâr marjı şimdi {_y(m, 1)}, son yılların ortalaması {_y(mo, 1)}", "ortalamasının altına düşmemiş",
                   "Enflasyonda ayakta kalan şirket, müşterisini kaybetmeden zam yapabilendir. Marjın korunması bunun izidir.", True),
                _k("Kârı ortağın cebine girebilecek para mı?", False if (o.get("net") or 0) <= 0 else _q(sk, lambda v: v >= .8), "şirket zararda" if (o.get("net") or 0) <= 0 else f"her 100 lira kârın {_s(None if sk is None else 100 * sk, 0)} lirası 'sahip kazancı'", "en az 80 lira",
                   "Sahip kazancı = kâr + amortisman − işi sürdürmek için yapılan yatırım. Kârın hepsi makineye gidiyorsa ortağa bir şey kalmaz. Burada yatırımın tamamı düşüldü; büyüme yatırımı yapan şirketi olduğundan kötü gösterebilir.", True)]
    a = x.get("alikonan")
    out.append(_k("Dağıtmadığı her lira en az bir lira değer yarattı mı?", None if not a else a["oran"] >= 1, "veri yok" if not a else f"{a['yil']} yılda şirkette tutulan her 1 lira için piyasa değeri {_s(a['oran'], 2)} lira değişti{gercek}", "en az 1 lira",
                  "Kârı dağıtmayan yönetim onu iyi kullandığını kanıtlamalı: tutulan her lira zamanla en az bir lira piyasa değeri getirmeli."))
    if o["tur"] == SANAYI:
        sv = c.get("sahip_verimi")
        es = .07 if x["bist"] else .05
        out.append(_k("Fiyatı makul mü?", _q(sv, lambda v: v >= es), f"100 liralık hissede yılda {_s(None if sv is None else 100 * sv)} lira sahip kazancı", f"en az {s(100 * es, 0)} lira", "Harika şirketi makul fiyata almak ister; fiyat yüksekse iyi şirket de kötü yatırım olur.", True))
    else:
        p, sm_ = c.get("pddd"), x["medyan"].get("pddd")
        out.append(_k("Fiyatı makul mü?", None if None in (p, sm_) else p <= sm_, f"PD/DD {_s(p, 2)}, benzerlerinde {_s(sm_, 2)}", "benzerlerinden yüksek değil", "Bankada sahip kazancı hesaplanamaz; defter değerine göre bakılır.", True))
    return out


def graham(o: dict, c: dict, x: dict) -> list[dict]:
    z, zm = _zarar(o)
    t, tm = _temettu(o)
    k3, fk3, gc, pd = o.get("kar3_buyume"), c.get("fk3"), c.get("graham_carpim"), c.get("pddd")
    out = [_k("Yeterince büyük mü?", _q(x.get("buyukluk"), lambda v: v >= 67), f"piyasa değeriyle borsanın %{s(x.get('buyukluk') or 0, 0)} kadarından büyük" if x.get("buyukluk") is not None else "veri yok", "ilk üçte birde", "Küçük şirket krizde daha kolay batar. Temkinli yatırımcıya büyük şirket önerir.", True)]
    if o["tur"] == SANAYI:
        ub = o.get("uzun_borc_isletme")
        out += [_k("Kısa vadeli borcunu rahat öder mi?", _q(o.get("cari"), lambda v: v >= 2), f"1 lira kısa borca karşı {_s(o.get('cari'), 2)} lira dönen varlık", "en az 2 lira", "Bir yıl içinde ödenecek borcun iki katı kadar nakde dönebilir varlık ister. Çok sıkı bir ölçüdür; market gibi peşin satan işlerde düşük olması normaldir."),
                _k("Uzun vadeli borcu, işletme sermayesini aşıyor mu?", _q(ub, lambda v: 0 <= v <= 1), "veri yok" if ub is None else "net işletme sermayesi eksi" if ub > 1e5 else f"uzun vadeli borç, net işletme sermayesinin {_s(ub)} katı", "en çok 1 katı", "Borcun, elde hazır duran sermayeden küçük olmasını ister.")]
    out += [_k("Kârı her yıl var mı?", z, zm, "zarar yılı yok", "On yıl boyunca kesintisiz kâr arar."), _k("Temettüsü kesintisiz mi?", t, tm, "her yıl", "Graham yirmi yıl kesintisiz temettü isterdi; burada eldeki yıllara bakılıyor."),
            _k("Kârı on yılda büyüdü mü?", _q(k3, lambda v: v >= 1 / 3), "yeterli yıl yok" if k3 is None else f"üç yıllık ortalama kâr {'%' + s(100 * abs(k3), 0)} {'arttı' if k3 >= 0 else 'azaldı'}" + (" (enflasyon düşülmüş)" if x["bist"] else ""), "en az üçte bir", "Baştaki ve sondaki üç yılın ortalamasını kıyaslar; tek bir iyi yıl yanıltmasın diye."),
            _k("Kârına göre pahalı mı?", _q(fk3, lambda v: v <= 15), f"fiyat, son üç yılın ortalama kârının {_s(fk3)} katı" if fk3 else "üç yıllık ortalama kâr yok", "en çok 15 katı", "Tek yılın değil, üç yılın ortalama kârına bakar."),
            _k("Defter değerine göre pahalı mı?", True if pd is not None and pd <= 1.5 else _q(gc, lambda v: v <= 22.5), f"PD/DD {_s(pd, 2)}, F/K ile çarpımı {_s(gc)}", "PD/DD en çok 1,5 ya da çarpım en çok 22,5", "Fiyat ile şirketin defterdeki değeri arasındaki güvenlik payını ölçer.")]
    return out


LYNCH_TUR = {"hizli": ("Hızlı büyüyen", "satışı ve kârı enflasyonun çok üstünde büyüyor; Lynch'in en sevdiği tür. Büyüme durduğu gün fiyat sert düşer."), "saglam": ("Sağlam büyük", "büyük, düzenli kazanan şirket. Çok hızlı kazandırmaz ama krizde dayanır."),
             "yavas": ("Yavaş büyüyen", "büyümesi enflasyona yakın ya da altında. Genellikle temettüsü için tutulur."), "dongusel": ("Döngüsel", "kârı ekonomiyle birlikte iner çıkar. F/K'nın en düşük göründüğü an çoğu zaman kârın tepesidir; ucuz sanıp almak tuzaktır."),
             "toparlanma": ("Toparlanma adayı", "zarar etti ya da zarardan yeni çıkıyor. Kurtulursa çok kazandırır, kurtulamazsa çok kaybettirir."), "varlik": ("Varlık zengini", "defterindeki varlıkların altında fiyatlanıyor. Asıl soru o varlıkların ne zaman paraya döneceğidir.")}
DONGUSEL = {"Demir çelik", "Otomotiv", "Otomotiv yan sanayi", "Havacılık", "Çimento ve yapı malzemesi", "Petrol ve gaz", "Kimya", "Madencilik", "Metal işleme", "Gübre ve tarım", "Steel", "Airlines", "Auto Manufacturers"}


def lynch_turu(o: dict, c: dict, x: dict) -> str:
    """Lynch'in altı kategorisinden biri. Eşikler (gerçek büyüme %10 ve %2) bizim uyarlamamızdır."""
    n = list((o.get("net_yillar") or {}).values())
    h, kh = o.get("satis_hiz"), o.get("kar_hiz")
    if (o.get("net") or 0) <= 0 or (len(n) >= 3 and min(n[-3:]) <= 0):
        return "toparlanma"
    if x.get("kol") in DONGUSEL:
        return "dongusel"
    if h is not None and h >= .10 and (kh or 0) > 0:
        return "hizli"
    if (x.get("kol") in ("Holding", "Gayrimenkul", "Yatırım ortaklığı")) and (c.get("pddd") or 9) < .8:
        return "varlik"
    return "saglam" if (x.get("buyukluk") or 0) >= 80 and (h or 0) >= .02 else "yavas"


def lynch(o: dict, c: dict, x: dict) -> list[dict]:
    h, tv = o.get("kar_hiz"), x.get("temettu_verimi") or 0
    fk = c.get("fk")
    peg = fk / (100 * (h + tv)) if fk and h is not None and h + tv > 0 else None
    n = list((o.get("net_yillar") or {}).values())[-5:]
    art = sum(u > v for u, v in zip(n[1:], n[:-1])) if len(n) == 5 else None
    sm, gm = x["medyan"].get("fk"), x.get("fk_gecmis")
    out = [_k("Fiyatı büyümesine göre ucuz mu (PEG)?", _q(peg, lambda v: v <= 1) if peg is not None or fk is None else False, f"PEG {_s(peg, 2)}" if peg is not None else "kârı büyümüyor, PEG hesaplanmaz" if fk else "şirket zararda", "1'in altında; 0,5'in altı çok iyi",
              "F/K'yı kârın büyüme hızına böler. " + ("Burada enflasyon düşülmüş büyüme kullanıldı; bu yüzden ölçü Lynch'in kullandığından daha sıkıdır." if x["bist"] else "Büyümeye temettü verimi eklenir.")),
           _k("Kendi geçmişine göre ucuz mu?", None if None in (fk, gm) else fk <= gm, f"F/K {_s(fk)}, kendi son yıllarının ortası {_s(gm)}", "ortasının altında", "Her şirketin alışılmış bir F/K'sı vardır; onun üstünde almak pahalı almaktır."),
           _k("Benzerlerine göre ucuz mu?", None if None in (fk, sm) else fk <= sm, f"F/K {_s(fk)}, benzerlerinde {_s(sm)}", "benzerlerinin altında", "Yalnız aynı borsadaki benzer şirketlerle kıyaslanır."),
           _k("Kârı yıldan yıla artıyor mu?", None if art is None else art >= 3 and n[-1] > n[0], "yeterli yıl yok" if art is None else f"son 4 yılın {art} tanesinde arttı" + (" (enflasyon düşülmüş)" if x["bist"] else ""), "en az 3 yıl ve sonu başından yüksek", "Fiyat uzun vadede kârın peşinden gider.")]
    if o["tur"] == SANAYI:
        nb, bo, sb, sa = o.get("net_borc"), o.get("borc_ozkaynak"), o.get("stok_buyume"), o.get("satis_buyume")
        out += [_k("Bilançosu sağlam mı?", True if nb is not None and nb <= 0 else _q(bo, lambda v: v <= .35), "borcundan çok nakdi var" if nb is not None and nb <= 0 else f"ortakların 1 lirasına karşı {_s(bo, 2)} lira finansal borç", "0,35 liradan az", "Borcu az şirket kötü yılda batmaz; hikâyenin gerçekleşmesini bekleyecek zamanı olur.", True),
                _k("Kasası dolu mu?", None if nb is None else nb < 0, f"borç düşüldükten sonra piyasa değerinin {_y(c.get('net_nakit_pay'))} kadarı nakit" if c.get("net_nakit_pay") else "borcu nakdinden fazla", "borcundan çok nakit", "Nakit, hisse fiyatının altındaki zemindir."),
                _k("Malı elinde mi kalıyor?", None if None in (sb, sa) else sb <= sa + .05, "stok bilgisi yok" if None in (sb, sa) else f"stok {_y(abs(sb))} {'arttı' if sb >= 0 else 'azaldı'}, satış {_y(abs(sa))} {'arttı' if sa >= 0 else 'azaldı'}", "stok satıştan hızlı artmasın", "Stok satıştan hızlı büyüyorsa mal satılamıyor olabilir; Lynch bunu kırmızı bayrak sayar.")]
    return out


def smith(o: dict, c: dict, x: dict) -> list[dict]:
    sk, fk = o.get("serbest_kar"), o.get("faiz_karsilama")
    return [_k("Kullandığı sermayeyle iyi kazanıyor mu?", _q(o.get("roce"), lambda v: v >= .2), f"kullanılan sermayenin kârlılığı {_y(o.get('roce'))}", "en az %20 (kendi fonunun ortalaması %30 dolayında)", "Smith'in ilk baktığı sayı budur: özkaynak ve borcun toplamı ana işten ne kazandırıyor.", True),
            _k("Ürününü maliyetinin çok üstünde satabiliyor mu?", _q(o.get("brut_marj"), lambda v: v >= .4), f"brüt kâr marjı {_y(o.get('brut_marj'))}", "en az %40 (fonunda %60 dolayında)", "Yüksek brüt marj, maliyet artışına karşı tampondur. Market ve otomotiv gibi işlerde yapısı gereği düşüktür.", True),
            _k("Ana işi kârlı mı?", _q(o.get("fvok_marj"), lambda v: v >= .15), f"faaliyet kârı marjı {_y(o.get('fvok_marj'), 1)}", "en az %15 (fonunda %25 dolayında)", "Satıştan bütün giderler çıkınca ana işten kalan.", True),
            _k("Kârı nakde dönüyor mu?", False if (o.get("net") or 0) <= 0 else _q(sk, lambda v: v >= .8), "şirket zararda" if (o.get("net") or 0) <= 0 else f"kârın {_y(sk)} kadarı serbest nakit olarak kasaya girdi", "en az %80", "Kâr bir görüştür, nakit gerçektir. Yıllarca nakde dönmeyen kâra güvenmez.", True),
            _k("Faizini kolay ödüyor mu?", True if (o.get("net_borc") or 1) <= 0 or o.get("finansman_arti") else _q(fk, lambda v: v >= 10), "borcundan çok nakdi var" if (o.get("net_borc") or 1) <= 0 else "finansman satırı artıda" if o.get("finansman_arti") else "finansman gideri verisi yok" if fk is None else f"faaliyet kârı finansman giderinin {_s(fk)} katı", "en az 10 katı", "Faiz yükü az olan şirket, kötü yılı kendi parasıyla geçirir.", True),
            _k("Kendi parasıyla büyüyor mu?", None if o.get("satis_hiz") is None else o["satis_hiz"] > 0 and not o.get("para_istedi"), "veri yok" if o.get("satis_hiz") is None else f"satışı üç yılda yılda {_y(abs(o['satis_hiz']))} {'büyüdü' if o['satis_hiz'] >= 0 else 'küçüldü'}" + (", ortaklarından yeni para istedi" if o.get("para_istedi") else ", ortaklarından para istemedi"),
               "büyüme var, sermaye çağrısı yok", "Büyümek için sürekli ortaklardan para isteyen şirket ortağı zenginleştirmez.", True),
            _k("Fazla ödemiyor muyum?", _q(c.get("nakit_verimi"), lambda v: v >= .04), f"100 liralık hissede yılda {_s(None if c.get('nakit_verimi') is None else 100 * c['nakit_verimi'])} lira serbest nakit", "en az 4 lira", "İyi şirket al, fazla ödeme, sonra acele etme: yönteminin üç adımı.", True)]


def greenblatt(o: dict, c: dict, x: dict) -> list[dict]:
    g = x.get("greenblatt")
    if not g:
        return [_k("Sihirli formül sırası", None, "hesaplanamadı", "ilk 30", "Faaliyet kârı eksi olan ya da verisi eksik şirket sıraya girmez.")]
    n = g["n"]
    return [_k("Ucuz mu? (kazanç verimi)", g["verim"] <= n * .25, f"faaliyet kârı, firma değerinin {_y(c.get('kazanc_verimi'), 1)} kadarı; {n} şirket içinde {g['verim']}. sıra", "ilk dörtte birde", "Şirketi borcuyla birlikte alsan, ana işi yılda yüzde kaç kazandırırdı?", True),
            _k("İyi mi? (sermaye getirisi)", g["getiri"] <= n * .25, f"işe bağlı sermayenin getirisi {_y(o.get('roc'))}; {g['getiri']}. sıra", "ilk dörtte birde", "Dükkâna koyduğun her lira yılda ne kazandırıyor?", True),
            _k("İkisi birlikte", g["toplam"] <= 30, f"toplam sırası {n} şirket içinde {g['toplam']}", "ilk 30", "Greenblatt iki sırayı toplar, en üstteki 20–30 şirketi alıp bir yıl tutar. Banka, sigorta ve elektrik şirketlerini dışarıda bırakır.")]


def piotroski(o: dict, c: dict, x: dict) -> list[dict]:
    f = o.get("f")
    n = {"Şirket kâr etti": "Zarar eden şirket baştan bir puan kaybeder.", "Ana işinden nakit girdi": "Kâr yazmak yetmez, kasaya para girmeli.", "Varlıklarını daha kârlı kullandı": "Aynı varlıkla geçen yıldan çok kazandıysa yönetim iyi gidiyor.",
         "Giren nakit, yazdığı kârdan büyük": "Kâr nakitten büyükse bir kısmı kâğıt üstündedir.", "Uzun vadeli borcun payı azaldı": "Borcu büyüyen şirketin riski büyür.", "Kısa vadeli ödeme gücü arttı": "Yakın borçlarını karşılama gücü.",
         "Ortaklardan yeni para istemedi": "Sık sermaye çağrısı, kendi kendine yetmediğini gösterir.", "Brüt kâr marjı arttı": "Fiyatlama gücünün ya da verimin arttığını gösterir.", "Varlık başına satışı arttı": "Fabrikasını, mağazasını daha çok çalıştırıyor."}
    return [_k(k, v, f"{f['yil']} yılı", "evet", n[k]) for k, v in f["maddeler"].items()] if f else [_k("Dokuz soruluk sağlık testi", None, "yeterli yıllık tablo yok", "7 ve üstü iyi", "Son iki tam yılı kıyaslar.")]


def fisher(o: dict, c: dict, x: dict) -> list[dict]:
    h, a, m, sm = o.get("satis_hiz"), o.get("arge_pay"), o.get("fvok_marj"), x["medyan"].get("fvok_marj")
    fy = list((o.get("fvok_marj_yillar") or {}).values())
    return [_k("Satışı yıllardır büyüyor mu?", _q(h, lambda v: v >= .05), f"üç yılda yılda {_y(None if h is None else abs(h))} {'büyüme' if (h or 0) >= 0 else 'küçülme'}" + (" (enflasyon düşülmüş)" if x["bist"] else ""), "yılda en az %5", "Fisher'ın ilk sorusu: ürünlerinin önünde yıllarca büyüyecek bir pazar var mı?", True),
            _k("Geleceğe yatırım yapıyor mu?", None if o["tur"] != SANAYI else (a or 0) >= .01, f"satışının {_y(a, 1)} kadarını araştırma ve geliştirmeye ayırıyor" if a else "araştırma ve geliştirme gideri görünmüyor", "en az %1", "Bugünkü ürün eskidiğinde yerine koyacak bir şeyi olmalı. Her işte Ar-Ge gerekmez.", True),
            _k("Kâr marjı benzerlerinden iyi mi?", None if None in (m, sm) else m > sm, f"faaliyet marjı {_y(m, 1)}, benzerlerinde {_y(sm, 1)}", "benzerlerinin üstünde", "Marjı rakibinden yüksek şirket kötü yılda da ayakta kalır."),
            _k("Marjını koruyor ya da artırıyor mu?", None if m is None or len(fy) < 3 else m >= sum(fy[-3:]) / 3 - .005, f"faaliyet marjı {_y(m, 1)}, son üç yılın ortalaması {_y(sum(fy[-3:]) / 3 if len(fy) >= 3 else None, 1)}", "ortalamasının altına inmemiş", "Şirket kâr marjını korumak için ne yapıyor sorusunun rakamdaki karşılığı.", True),
            _k("Büyümek için ortağa gidiyor mu?", None if o["tur"] != SANAYI else not o.get("para_istedi"), f"{', '.join(map(str, o['para_istedi']))} yılında sermaye artırdı" if o.get("para_istedi") else "son üç yılda ortaklardan para istemedi", "sermaye çağrısı yok", "Sürekli yeni pay çıkarmak eski ortağın payını küçültür.")]


def banka(o: dict, c: dict, x: dict) -> list[dict]:
    m = x["medyan"]
    kis = lambda k, soru, neden, iyi=1, h=1: _k(soru, None if None in (o.get(k), m.get(k)) else iyi * (o[k] - m[k]) >= 0, f"{_y(o.get(k), h)}, öteki bankalarda {_y(m.get(k), h)}", "öteki bankalardan iyi", neden, True)
    r, ro = o.get("roe_gercek"), o.get("roe")
    return [_k("Ortakların parasını enflasyondan koruyor mu?", _q(r, lambda v: v > 0), f"özkaynak kârlılığı {_y(ro)}; enflasyon düşülünce {'eksi ' if (r or 0) < 0 else ''}{_y(None if r is None else abs(r), 1)}", "enflasyonun üstünde", "Banka enflasyon muhasebesi uygulamaz. %35 kârlılık, enflasyon %31 iken gerçekte yalnızca %3'tür."),
            kis("faiz_marji", "Topladığı parayla iyi kazanıyor mu?", "Net faiz marjı: kredi ve tahvilden aldığı ile mevduata ödediği faizin farkı."), kis("gider_gelir", "Tutumlu mu?", "Her 100 liralık gelir için ne kadar harcadığı. Düşük olan iyidir.", -1, 0),
            kis("karsilik_orani", "Kredileri sağlam mı?", "Batabilecek krediler için ayırdığı pay. Düşük olması iyidir; çok düşük olması riski görmezden gelmek de olabilir.", -1), kis("ozkaynak_aktif", "Kendi parası yeterli mi?", "Banka borçla çalışır; özkaynak payı yüksek olan sarsıntıya daha dayanıklıdır."),
            kis("syr", "Sermaye yeterliliği iyi mi?", "Riskli varlıklarına karşı tuttuğu sermaye. Yüksek olan zor günde ayakta kalır, kredi vermeye devam edebilir."),
            kis("tga", "Takipteki kredisi az mı?", "Verdiği kredinin ödenmeyip takibe düşen kısmı. Düşük olması iyidir.", -1),
            kis("komisyon_gider", "Faize bağımlı mı?", "Komisyon geliri giderin büyük kısmını karşılıyorsa faiz düştüğünde de ayakta kalır.", 1, 0),
            _k("Fiyatı kârlılığına göre makul mü?", None if None in (c.get("pddd"), m.get("pddd"), ro, m.get("roe")) else c["pddd"] / ro <= m["pddd"] / m["roe"], f"PD/DD {_s(c.get('pddd'), 2)} (öteki bankalarda {_s(m.get('pddd'), 2)}), özkaynak kârlılığı {_y(ro)} (ötekilerde {_y(m.get('roe'))})", "kârlılığına oranla öteki bankalardan ucuz",
               "Çok kazanan bankanın PD/DD'si yüksek olur; tek başına PD/DD'ye bakmak yanıltır.", True)]


# anahtar -> (ad, kim, fikri, işlev, hangi tür şirkette kullanılır, senin cevaplaman gereken sorular)
USTALAR: dict[str, dict] = {
    "buffett": dict(ad="Warren Buffett", kisa="Buffett", kim="Berkshire Hathaway'i 1965'ten 2025 sonuna kadar yönetti.", fikir="Harika bir işi makul fiyata al, çok uzun tut.", f=buffett, tur=(SANAYI, BANKA, SIGORTA),
                    sen=["Bu şirketin nasıl para kazandığını bir çocuğa bir cümlede anlatabilir misin?", "Rakibi aynı ürünü yarın yapsa müşterisi gider mi?", "On yıl sonra insanlar bu ürünü hâlâ alıyor olur mu?", "Borsa beş yıl kapansa bu hisseyi tutmaktan rahatsız olur musun?"]),
    "graham": dict(ad="Benjamin Graham", kisa="Graham", kim="Buffett'ın hocası, Akıllı Yatırımcı kitabının yazarı.", fikir="Değerinin altında al; yanılırsan güvenlik payı seni korusun.", f=graham, tur=(SANAYI, BANKA, SIGORTA),
                   sen=["Yanılıyorsan ne kadar kaybedersin? Buna dayanabilir misin?", "Fiyat mı ucuz, yoksa şirket mi kötüleşiyor?"]),
    "lynch": dict(ad="Peter Lynch", kisa="Lynch", kim="Magellan fonunu 1977–1990 arasında yönetti.", fikir="Bildiğin işi al; fiyatını büyümesiyle kıyasla.", f=lynch, tur=(SANAYI, BANKA, SIGORTA),
                  sen=["Bu hisseyi neden aldığını iki dakikada anlatabilir misin?", "Hikâye neydi, hâlâ geçerli mi?", "Ürününü sen ya da çevren kullanıyor mu?"]),
    "smith": dict(ad="Terry Smith", kisa="Smith", kim="Fundsmith fonunun kurucusu, İngiltere'nin Buffett'ı diye anılır.", fikir="İyi şirket al, fazla ödeme, sonra acele etme.", f=smith, tur=(SANAYI,),
                  sen=["Müşterisi bu ürünü her ay, her yıl yeniden alıyor mu?", "Şirket bu işi yapmak için sürekli büyük yatırım yapmak zorunda mı?"]),
    "greenblatt": dict(ad="Joel Greenblatt", kisa="Greenblatt", kim="Gotham Capital'ın kurucusu, 'sihirli formül'ün sahibi.", fikir="Bütün borsayı iki sayıyla sırala: hem iyi hem ucuz olan üste çıksın.", f=greenblatt, tur=(SANAYI,),
                       sen=["Bu yılki kâr olağan mı, yoksa bir kerelik mi? Formül bunu bilmez."]),
    "piotroski": dict(ad="Joseph Piotroski", kisa="Piotroski", kim="Muhasebe profesörü; ucuz hisselerde sağlamı çürükten ayıran dokuz soruyu buldu.", fikir="Şirket geçen yıldan daha mı iyi, daha mı kötü?", f=piotroski, tur=(SANAYI,),
                      sen=["Ucuz görünen bu şirket düzeliyor mu, bozuluyor mu?"]),
    "fisher": dict(ad="Philip Fisher", kisa="Fisher", kim="Büyüme yatırımcılığının babası; Buffett'ın ikinci hocası.", fikir="Yıllarca büyüyecek az sayıda olağanüstü şirket bul.", f=fisher, tur=(SANAYI,),
                   sen=["Müşterileri, çalışanları, rakipleri bu şirket için ne diyor? Fisher bunu bizzat sorardı.", "Yönetim kötü haberi de açıkça anlatıyor mu, yoksa yalnız iyi günlerde mi konuşuyor?"]),
    "banka": dict(ad="Bankaya özel sorular", kisa="Banka", kim="Bankanın bilançosu öteki şirketlere benzemez; bu yüzden ayrı bir liste.", fikir="Parayı ucuza topla, sağlam yere ver, az harca.", f=banka, tur=(BANKA,),
                  sen=["Faizler düşerse bu bankanın kârı artar mı, azalır mı?"])}


_DOLAR = (("lirasıyla", "dolarıyla"), ("lirasına", "dolarına"), ("lirasını", "dolarını"), ("lirası", "doları"), ("liralık", "dolarlık"), ("liranın", "doların"), ("liraya", "dolara"), ("liradan", "dolardan"), ("lira ", "dolar "), ("lira.", "dolar."), ("lira,", "dolar,"), ("lira;", "dolar;"))


def para_dili(m: str, bist: bool) -> str:
    """ABD şirketinde 'lira' yerine 'dolar'."""
    if bist:
        return m
    for a, b in _DOLAR:
        m = m.replace(a, b)
    return m[:-4] + "dolar" if m.endswith("lira") else m


def cevapla(ad: str, o: dict, c: dict, x: dict) -> dict | None:
    """x (bağlam): bist, kol, medyan{ölçü: benzerlerin ortası}, buyukluk (yüzdelik), alikonan, fk_gecmis, temettu_verimi, greenblatt. Şirket türüne uymayan listede None."""
    u = USTALAR[ad]
    if o["tur"] not in u["tur"]:
        return None
    if ad == "greenblatt" and x.get("kol") == "Elektrik ve gaz" or ad == "smith" and x.get("kol") in ("Gayrimenkul", "Yatırım ortaklığı", "Aracı kurum"):
        return None                                                              # Greenblatt elektrik şirketlerini, Smith gayrimenkul ve finansı dışarıda bırakır
    l = u["f"](o, c, x)
    for q in l:
        for k in ("soru", "deger", "esik", "neden"):
            q[k] = para_dili(q[k], x["bist"])
    v = [q for q in l if q["durum"] is not None]
    return dict(anahtar=ad, ad=u["ad"], kisa=u["kisa"], evet=sum(q["durum"] for q in v), soru=len(v), bos=len(l) - len(v), maddeler=l)


def hepsi(o: dict, c: dict, x: dict) -> list[dict]:
    return [r for k in USTALAR if (r := cevapla(k, o, c, x))]

