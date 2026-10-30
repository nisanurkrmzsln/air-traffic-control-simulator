# Hava Trafik Kontrol ve Çarpışma Önleme Simülatörü

Python ile yazılmış, sanal bir hava sahasında birden fazla uçağı simüle eden, 2B radar ekranında gösteren ve kullanıcının kontrolör olarak **yön / hız / irtifa** komutları verebildiği masaüstü simülatörü. Sistem; konum, hız, yön ve irtifa verilerinden olası tehlikeli yakınlaşmaları önceden tahmin eder ve uyarı üretir.

> **Sınır:** Eğitim ve araştırma amaçlı bir simülatördür. Gerçek hava trafik kontrolü veya operasyonel karar desteği için tasarlanmamıştır. Ayrım eşikleri (varsayılan 5 NM / 1000 ft) yapılandırılabilir deney parametreleridir, gerçek operasyonel standart değildir.

Ayrıntılı gereksinimler: [`SYSTEM_REQUIREMENTS.md`](SYSTEM_REQUIREMENTS.md) · Mimari: [`docs/architecture.md`](docs/architecture.md)

## Kurulum

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Gereksinim: Python 3.10+ (3.12 önerilir). Simülasyon motoru ve testler yalnızca standart kütüphaneyle çalışır; **PySide6** sadece arayüz için gerekir.

## Kullanım

```bash
python main.py                      # arayüz, varsayılan senaryo (S03)
python main.py --list               # senaryoları listele
python main.py --scenario S05       # belirli senaryoyla aç
python main.py --headless --scenario S03 --duration 400   # arayüzsüz, olayları yazdır
python main.py --headless --scenario S06 --db data/events.db  # olayları SQLite'a kaydet
```

### Arayüz

| Bölüm | Açıklama |
|---|---|
| Radar | Uçağa **tıkla** → seç. **Fare tekerleği** → yakınlaştır/uzaklaştır. Renkler: yeşil normal, mavi bilgi, sarı uyarı, kırmızı kritik. Seçili uçakta kesikli daire ayrım eşiğini gösterir. |
| Simülasyon | Senaryo seç/yükle, Başlat–Duraklat–Devam, Sıfırla, zaman çarpanı (1x–20x). |
| Seçili uçak | Konum, irtifa, hız, yön, dikey hız, durum, hedefler, rota. |
| Komutlar | Yön / irtifa / hız hedefi gönder. Geçersiz değer çökme yerine açıklayıcı hata mesajı verir. |
| Uyarılar & olaylar | Aktif uyarılar ve zaman damgalı olay günlüğü. |

## Senaryolar (`data/scenarios/`)

| Kimlik | İçerik |
|---|---|
| S01 | Tek uçağın düz uçuşu |
| S02 | Paralel ve güvenli uçuş (uyarı beklenmez) |
| S03 | Aynı irtifada kesişen rotalar (UYARI → KRİTİK) |
| S04 | Kesişen rotalar, farklı irtifa (uyarı beklenmez) |
| S05 | Yön komutuyla riskin azalması (uyarı çözülür) |
| S06 | 12 uçaklı yoğun hava sahası (seed=42) |
| S07 | Duraklat / devam / sıfırla denemesi |
| S08 | Seed ile tekrarlanabilir rastgele trafik |
| S09 | Waypoint rotası takibi |

Yeni senaryo eklemek için bu klasöre JSON dosyası koymak yeterlidir (örnekler için mevcut dosyalara bakın: `aircraft`, `commands` (zamanlı komutlar), `waypoints`, `random_traffic`, `separation`, `seed`).

## Testler

```bash
python -m pytest
```

Gereksinim dokümanındaki 10 kabul testi (düz uçuş, kısa yönde dönüş, tırmanış, paralel/kesişen/farklı irtifa uçuşları, duraklatma, komut doğrulama, tekrarlanabilirlik, uyarı yaşam döngüsü) ve ek birim testleri `tests/` altındadır.

## Klasör yapısı

```text
air-traffic-control-simulator/
├── main.py                      # Giriş noktası (GUI / headless)
├── requirements.txt
├── pytest.ini
├── SYSTEM_REQUIREMENTS.md
├── src/
│   ├── models/                  # Veri modelleri
│   │   ├── aircraft.py  waypoint.py  command.py  alert.py  event.py
│   ├── core/                    # Simülasyon motoru (arayüzden bağımsız)
│   │   ├── simulation.py        # Zaman adımı, durum, komut kuyruğu, olaylar
│   │   ├── motion.py            # Yön/hız/irtifa/konum güncelleme
│   │   ├── commands.py          # Komut doğrulama ve uygulama
│   │   ├── scenario.py          # JSON senaryo yükleyici
│   │   └── units.py             # NM/kt/ft/s dönüşümleri, açı yardımcıları
│   ├── safety/
│   │   ├── separation.py        # Ayrım, CPA/TCPA, ihlal aralığı tahmini
│   │   └── conflict_detection.py# Risk sınıfı ve uyarı yaşam döngüsü
│   ├── navigation/
│   │   └── route_planner.py     # Waypoint takibi, Dijkstra / A*
│   ├── ui/                      # PySide6 arayüzü
│   │   ├── main_window.py  radar_view.py
│   └── storage/
│       └── event_repository.py  # SQLite olay kaydı
├── data/scenarios/              # S01–S09 JSON senaryoları
├── tests/
└── docs/architecture.md
```

## Uygulanan kapsam

- **MVP (FR-01 – FR-10):** çoklu uçak, konum güncelleme, radar, seçim, yön/hız/irtifa komutları, yatay/dikey ayrım, risk uyarısı, başlat/duraklat/sıfırla/hızlandır.
- **İkinci aşama (FR-11 – FR-14):** CPA/TCPA ve ileriye dönük ihlal tahmini, waypoint rotaları, JSON senaryolar + seed, SQLite olay kaydı.
- **Henüz yok (FR-15, FR-16 ve isteğe bağlılar):** otomatik çözüm önerisi, havaalanı/iniş, hava durumu, yapay zekâ. `RouteGraph` (Dijkstra/A*) bu işlere zemin hazırlar.

## Bilinen sınırlar

- Düz 2B yerel koordinat sistemi (enlem/boylam ve küresel geometri yok), rüzgâr yok.
- İhlal tahmini yatayda mevcut yön ve hızla sabit hızlı hareket varsayar; dönüş/yavaşlama sonrası tahmin her adımda yenilenir. Dikeyde hedef irtifaya ulaşınca seviye uçuş varsayılır.
- Ayrım ihlali yatay **ve** dikey eşiklerin aynı anda aşılmasıdır.

## Proje Ekibi

- Nisanur KIRMIZIASLAN
- Aleyna Gülistan YILDIRIM

