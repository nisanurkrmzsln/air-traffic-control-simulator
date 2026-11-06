# Sistem Mimarisi — Professional ATC & Collision Avoidance Suite

```text
 ┌────────────────────────────────────────────────────────────────────────┐
 │           Eurocontrol / FAA Glassmorphic Radar Console (src/ui)        │
 │     [Radar Scope + HUD]    [Uçuş/Komut]    [AI Çözüm]    [Katmanlar]   │
 └───────────────────────────────────┬────────────────────────────────────┘
                                     │ Command / Query
                                     ▼
 ┌────────────────────────────────────────────────────────────────────────┐
 │                   Komut Doğrulayıcı (src/core/commands.py)             │
 └───────────────────────────────────┬────────────────────────────────────┘
                                     │ Validated Command
                                     ▼
 ┌────────────────────────────────────────────────────────────────────────┐
 │               Simülasyon Yöneticisi (src/core/simulation.py)           │
 │   ┌───────────────────────┬──────────────────────┬─────────────────┐   │
 │   │  Havaalanı & ILS      │  Dinamik Fırtına     │  Yasak Sahalar  │   │
 │   │  (src/models/airport) │  (src/models/weather)│  (airspace)     │   │
 │   └───────────────────────┴──────────────────────┴─────────────────┘   │
 │   ┌───────────────────────┬──────────────────────┬─────────────────┐   │
 │   │  Uçak & Yakıt/Squawk  │  Waypoint & Rota     │  Rüzgar Modeli  │   │
 │   │  (src/models/aircraft)│  (route_planner)     │  (motion.py)    │   │
 │   └───────────────────────┴──────────────────────┴─────────────────┘   │
 │                                   │                                    │
 │                                   ▼                                    │
 │   ┌────────────────────────────────────────────────────────────────┐   │
 │   │     Çarpışma / Risk Analiz Motoru (src/safety/separation.py)    │   │
 │   │     - CPA / TCPA Hesaplamaları & Parçalı Doğrusal Tahmin       │   │
 │   │     - Çatışma Sınıflandırıcısı (conflict_detection.py)         │   │
 │   └───────────────────────────────┬────────────────────────────────┘   │
 │                                   ▼                                    │
 │   ┌────────────────────────────────────────────────────────────────┐   │
 │   │    Otomatik Çözüm Önerisi Motoru (src/safety/advisory.py)      │   │
 │   │    - Vektörleme (Heading), Seviye Değişimi, Hız Kontrolü       │   │
 │   └────────────────────────────────────────────────────────────────┘   │
 └───────────────────────────────────┬────────────────────────────────────┘
                                     │ Olaylar (Event Stream)
                                     ▼
 ┌────────────────────────────────────────────────────────────────────────┐
 │                Kalıcı Olay & Emniyet Kayıt Sistemi                     │
 │          (src/storage/event_repository.py ──> SQLite DB / Rapor)       │
 └────────────────────────────────────────────────────────────────────────┘
```

## Temel İlkeler ve Katman Ayrımı

- **Arayüz ve Motor Tamamen Bağımsızdır:** `src/core`, `src/safety`, `src/models`, `src/navigation` Qt veya PySide6'ya bağımlı değildir; `--headless` komut satırı ve pytest birim testleri bu katmanları doğrudan çalıştırır. Arayüz yalnızca durumu okur ve `Simulation.submit_command()` ile komut iletir.
- **Deterministik Sabit Zaman Adımı:** `Simulation.step()` daima `dt` saniye ilerler. `advance(real_dt)` gerçek zamanı `dt` adımlarına böler; ekran tazeleme hızı simülasyon fiziğini etkilemez.
- **Tekrarlanabilirlik:** Rastgelelik yalnızca senaryo yüklenirken `random.Random(seed)` ile kullanılır; `reset()` başlangıç görüntüsünü birebir geri yükler.
- **Standart Havacılık Birimleri:** NM (deniz mili), kt (knot), ft (feet), saniye, derece (000° - 360°, kuzeyden saat yönünde). Dönüşümler `core/units.py` içindedir.

## Uygulanan Gelişmiş Alt Sistemler

1. **Havalimanları & ILS Yaklaşma (`src/models/airport.py`):**
   - Pist koordinatları, yönü ve rakımı.
   - ILS süzülüş konisi (Glideslope & Localizer capture), süzülüş açısı (3.0°), pist eşiğine teker koyma (Touchdown) ve başarılı iniş yönetimi.
2. **Dinamik Hava Durumu ve Fırtına Hücreleri (`src/models/weather.py`):**
   - Rüzgarla sürüklenen Cumulonimbus (CB) fırtına hücreleri.
   - Uçakların fırtınaya girmesi durumunda `WEATHER_TURBULENCE` uyarısı ve görsel radar yansıması.
3. **Yasak ve Tahditli Hava Sahaları (`src/models/airspace.py`):**
   - Poligon tabanlı No-Fly Zonelar (Işın Gönderme / Ray-Casting algoritmasıyla nokta tespiti).
   - İrtifa sınırları ve `AIRSPACE_VIOLATION` güvenlik uyarısı.
4. **Otomatik Çözüm Önerisi (Conflict Resolution Advisory - `src/safety/advisory.py`):**
   - Çatışma anında otomatik alternatif manevra taraması (sağa/sola dönüş, tırmanma, alçalma, hız değişimi).
   - Güvenli ayrımı en az saptırmayla sağlayan tavsiyenin üretilmesi ve kontrolörün tek tıkla onaylaması.
5. **Gelişmiş Uçak Modelleri ve Transponder (`src/models/aircraft.py`):**
   - B738, A320, B77W, C172, F16 performans profilleri.
   - Squawk kodları (1200, 2000, 7700 Mayday, 7600 Radio Failure, 7500 Hijacking).
   - Yakıt tüketim modeli ve düşük yakıt acil durumu.
6. **ATC Güvenlik Karnesi ve Operasyonel Değerlendirme:**
   - Emniyet skoru hesabı (%100 üzerinden).
   - Yönetilen uçak, başarılı iniş, ayrım ihlali sayaçları ve metin raporu dışa aktarma.
