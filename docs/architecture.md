# Mimari

```text
 Radar + Kontrol Paneli (src/ui)        main.py --headless
              \                            /
               Komut Doğrulayıcı (core/commands.py)
                          |
               Simulation (core/simulation.py)
                /          |             \
        Aircraft/motion   navigation     olay kaydı (Event) ──> storage/event_repository.py
                \          |
            ConflictDetector (safety/)
                          |
               Alert yaşam döngüsü: RAISED -> CHANGED -> RESOLVED
```

## İlkeler

- **Arayüz ve motor ayrı.** `src/core`, `src/safety`, `src/navigation` Qt'ye bağımlı değildir; `--headless` ve pytest bu katmanları doğrudan kullanır. Arayüz yalnızca durumu okur ve `Simulation.submit_command()` ile komut yollar.
- **Sabit zaman adımı.** `Simulation.step()` daima `dt` saniye ilerler. `advance(real_dt)` gerçek zamanı `dt`'li adımlara çevirir; çizim kare hızı sonucu etkilemez.
- **Tekrarlanabilirlik.** Rastgelelik yalnızca senaryo yüklenirken `random.Random(seed)` ile kullanılır; `reset()` başlangıç görüntüsünü geri yükler.
- **Birimler.** NM, kt, ft, s, derece (kuzeyden saat yönünde). Dönüşümler `core/units.py` içindedir.

## Akış (bir adım)

1. Zamanı gelen zamanlı komutlar uygulanır.
2. Her uçak için rota takibi (hedef yön/irtifa güncellenir), sonra yön → hız → irtifa → konum güncellenir.
3. `ConflictDetector.evaluate()` tüm çiftleri değerlendirir.
4. Yalnızca durum **değişimleri** olay üretir (yinelenen uyarı yok).

## Risk analizi

- Anlık ayrım: yatay `hypot(dx, dy)`, dikey `|Δirtifa|`; ihlal = ikisi birden eşiğin altında.
- CPA/TCPA: `t = -dot(r, v) / dot(v, v)`, `[0, T]` aralığına kırpılır; `dot(v, v) ≈ 0` özel durumdur.
- İhlal tahmini: ufuk, uçakların hedef irtifaya ulaşma anlarında parçalara bölünür; her parçada hareket doğrusaldır ve yatay (ikinci derece denklem) ve dikey aralık analitik kesiştirilir. Örnekleme yoktur, dar geçişler kaçmaz.
- Seviyeler: **KRİTİK** (ihlal var veya `critical_time_s` içinde), **UYARI** (ufukta ihlal), **BİLGİ** (eşikler `info_factor` kadar genişletilince ihlal).

## Genişletme noktaları

- Otomatik çözüm önerisi (FR-15): `safety/` altına `resolution.py`; adayları `Simulation` kopyası üzerinde ileri simüle edip `ConflictDetector` ile doğrulayın.
- Havaalanı/iniş (FR-16): `FlightState` enum'unu genişletip `motion.py`'a durum geçişleri ekleyin.
- Rota grafı: `navigation.RouteGraph.shortest_path()` sonucu `ASSIGN_ROUTE` komutuna verilebilir.
