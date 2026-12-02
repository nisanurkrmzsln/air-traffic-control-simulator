# Hava Trafik Kontrol ve Çarpışma Önleme Simülatörü (Professional ATC Suite)

Python ile yazılmış, sanal bir hava sahasında birden fazla uçağı simüle eden, modern Eurocontrol / FAA standardında 2B radar ekranında gösteren ve kullanıcının hava trafik kontrolörü (ATC) olarak **yön / hız / irtifa / rota / yaklaşma / acil durum** komutları verebildiği profesyonel masaüstü simülasyon yazılımı.

Sistem; konum, hız, yön ve irtifa verilerinden olası tehlikeli yakınlaşmaları önceden tahmin eder, uyarı üretir ve kontrolöre **otomatik manevra çözüm önerileri (Conflict Resolution Advisory)** sunar.

> **Sınır:** Eğitim ve araştırma amaçlı bir simülatördür. Gerçek hava trafik kontrolü veya operasyonel karar desteği için tasarlanmamıştır. Ayrım eşikleri (varsayılan 5 NM / 1000 ft) yapılandırılabilir deney parametreleridir.

Ayrıntılı gereksinimler: [`SYSTEM_REQUIREMENTS.md`](SYSTEM_REQUIREMENTS.md) · Mimari: [`docs/architecture.md`](docs/architecture.md)

---

## Öne Çıkan Gelişmiş Özellikler

- **Eurocontrol / FAA Standardında Glassmorphic Radar Arayüzü:** Yüksek kontrastlı, koyu mavi/yeşil temalı radar konsolu; pusula gülü (compass rose), menzil çemberleri (range rings), hız projeksiyon vektörleri ve fosforlu radar izleri (phosphor trail).
- **Profesyonel Uçak Bilgi Etiketi (Full Data Block):** Callsign, irtifa (FLxxx + tırmanış/alçalış oku), yer hızı, uçak tipi, squawk kodu ve lider çizgisi (leader line).
- **Otomatik Çarpışma Çözüm Önerisi (Conflict Resolution Advisory Engine):** Çatışma anında kontrolöre en az rota sapmasıyla güvenli ayrımı (CPA) sağlayan manevrayı önerir ve tek tuşla onaylayıp uygulama imkânı tanır.
- **Havaalanları, Pistler ve ILS Yaklaşma:** Havaalanı modelleri (LTFM, LTAC vb.), pist doğrultuları, ILS süzülüş konisi (Localizer / Glideslope) ve piste teker koyma (Touchdown) mekaniği.
- **Dinamik Hava Durumu ve Fırtına Hücreleri:** Rüzgarla sürüklenen Cumulonimbus (CB) fırtınaları; radar yansıması ve fırtınaya giren uçaklar için türbülans uyarısı.
- **Yasak ve Tahditli Hava Sahaları (Restricted Airspace):** Işın gönderme (Ray-Casting) algoritmasıyla poligon tabanlı No-Fly Zonelar ve otomatik ihlal alarmları.
- **Transponder (Squawk) ve Acil Durumlar:** Squawk 7700 (Mayday / Genel Acil), 7600 (Telsiz Arızası), 7500 (Kaçırılma) kodları; yakıt tüketim modeli ve düşük yakıt acil durumu.
- **Dinamik Trafik Üreteci (Traffic Spawn):** Simülasyon sırasında hava sahasına istenilen tip, irtifa ve hızda yeni uçak fırlatabilme.
- **ATC Emniyet Karnesi ve Raporlama:** Güvenlik skoru (%100 üzerinden), başarılı iniş ve ihlal sayaçları; tek tıkla resmi uçuş emniyet raporu dışa aktarma (Export Report).

---

## Kurulum

```bash
# Sanal ortamı kurun ve aktif edin
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

# Bağımlılıkları yükleyin
pip install -r requirements.txt
```

Gereksinim: Python 3.10+ (3.12/3.13 önerilir). Simülasyon motoru ve testler yalnızca standart kütüphaneyle çalışır; **PySide6** yalnızca grafik arayüz için gerekir.

---

## Kullanım

```bash
python main.py                      # Modern arayüzü varsayılan senaryoyla açar
python main.py --list               # Mevcut tüm senaryoları listeler
python main.py --scenario S13       # Belirli bir senaryoyla açar (örn: Mega Hub)
python main.py --headless --scenario S11 --duration 200   # Arayüzsüz çalıştırıp olayları konsola döker
python main.py --headless --scenario S06 --db data/events.db  # Olayları SQLite veritabanına kaydeder
```

Radarda bir uçağa tıklayıp **Simülasyon Kontrolü → Seçili Uçağı Kaldır** ile o uçağı ve bekleyen komutlarını mevcut düzenden çıkarabilirsiniz.

**Senaryo kaydı.** Simülasyon Kontrolü panelinde **Senaryoyu Kaydet** ile mevcut uçak düzenini JSON dosyasına yazın. **Dosyadan Aç** ile bu düzeni yeni bir senaryo olarak başlatabilirsiniz. Uçuş hedefleri, kalan rotalar ve bekleyen komutlar korunur. Simülasyon saati ve skor yeni oturumla başlar.

### Windows Kullanıcıları İçin Tek Tıkla Başlatma:
Proje klasöründeki [`Calistir.bat`](Calistir.bat) dosyasına çift tıklayarak doğrudan simülatörü başlatabilirsiniz.

---

## Senaryolar (`data/scenarios/`)

| Kimlik | Senaryo Adı | İçerik |
|---|---|---|
| **S01** | Tek Uçuş | Tek uçağın düz uçuşu |
| **S02** | Paralel Güvenli | Paralel ve güvenli uçuş (uyarı beklenmez) |
| **S03** | Kesişen Rotalar | Aynı irtifada kesişen rotalar (UYARI → KRİTİK) |
| **S04** | Farklı İrtifa | Kesişen rotalar, farklı irtifa (ayrım korunur) |
| **S05** | Yön Çözümü | Yön komutuyla riskin azalması ve uyarının çözülmesi |
| **S06** | Yoğun Trafik | 12 uçaklı yoğun hava sahası |
| **S07** | Kontrol Testi | Duraklat / devam / sıfırla döngüsü |
| **S08** | Tekrarlanabilirlik | Seed ile deterministik rastgele trafik |
| **S09** | Waypoint Rotası | Rota noktalarını sıralı takip etme |
| **S10** | Acil Durum (Mayday) | Motor arızası yaşayan Squawk 7700 uçağı ve acil iniş |
| **S11** | Havalimanı Yaklaşma | İstanbul (LTFM) Pist 35L ve 35R ILS süzülüş ve iniş operasyonu |
| **S12** | Fırtınadan Kaçınma | Sürüklenen CB fırtına hücresi ve kaçınma vektörlemesi |
| **S13** | Karmaşık Mega Hub | LTFM ve LTAC havalimanları, askeri yasak bölge, fırtına ve 16 uçak |

---

## Testler

Tüm birim, entegrasyon ve kabul testlerini çalıştırmak için:

```bash
pytest
```

*(Mevcut 75 birim testinin tamamı başarıyla geçmektedir).*

---

## Klasör Yapısı

```text
air-traffic-control-simulator/
├── main.py                      # Giriş noktası (GUI / headless)
├── Calistir.bat                 # Tek tıkla başlatıcı
├── requirements.txt
├── pytest.ini
├── SYSTEM_REQUIREMENTS.md
├── README.md
├── src/
│   ├── models/                  # Veri modelleri
│   │   ├── aircraft.py          # Uçak performansı, squawk, yakıt
│   │   ├── airport.py           # Havalimanları, pistler, ILS konisi
│   │   ├── weather.py           # Fırtına hücreleri (CB) ve sürüklenme
│   │   ├── airspace.py          # Yasak bölgeler (Ray-Casting algoritması)
│   │   ├── waypoint.py          # Rota noktaları
│   │   ├── command.py           # Komut modelleri
│   │   ├── alert.py             # Çatışma uyarı seviyeleri
│   │   └── event.py             # Olay kayıtları
│   ├── core/                    # Simülasyon motoru (arayüzden bağımsız)
│   │   ├── simulation.py        # Çekirdek simülasyon ve olay yöneticisi
│   │   ├── motion.py            # Fiziksel hareket, rüzgar ve süzülüş
│   │   ├── commands.py          # Komut doğrulama ve yürütme
│   │   ├── scenario.py          # JSON senaryo ayrıştırıcı
│   │   └── units.py             # NM/kt/ft/s dönüşümleri, açı matematiği
│   ├── safety/
│   │   ├── separation.py        # CPA/TCPA ve ayrım ihlal hesabı
│   │   ├── conflict_detection.py# Çatışma tespiti ve uyarı döngüsü
│   │   └── advisory.py          # Otomatik çözüm önerisi motoru
│   ├── navigation/
│   │   └── route_planner.py     # Waypoint rehberliği, Dijkstra / A*
│   ├── ui/                      # PySide6 modern ATC arayüzü
│   │   ├── main_window.py       # Konsol panelleri, kontroller, skor
│   │   └── radar_view.py        # 2B Glassmorphic radar ekranı ve katmanlar
│   └── storage/
│       └── event_repository.py  # SQLite olay kaydı
├── data/scenarios/              # S01–S13 JSON senaryoları
├── tests/                       # 75 birim ve kabul testi
└── docs/
    └── architecture.md          # Sistem mimarisi ve akış şeması
```

---

## Proje Ekibi

- Nisanur KIRMIZIASLAN
- Aleyna Gülistan YILDIRIM
