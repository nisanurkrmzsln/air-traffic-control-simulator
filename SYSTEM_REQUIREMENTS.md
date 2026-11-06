# Hava Trafik Kontrol ve Çarpışma Önleme Simülatörü

## Sistem Gereksinimleri ve Teknik Tasarım Dokümanı

**Proje:** Air Traffic Control Simulator  
**Depo:** https://github.com/nisanurkrmzsln/air-traffic-control-simulator  
**Belge sürümü:** 2.0 — Kapsamlı ve İleri Düzey Sürüm  
**Durum:** Temel ve ileri düzey özelliklerin tamamı uygulanmış ve 75 birim testiyle doğrulanmıştır.

---

## 1. Projenin Tanımı ve Amacı

Bu proje, Python kullanılarak sanal bir hava sahasında birden fazla uçağın hareketini modelleyen, uçakları iki boyutlu radar ekranında gösteren ve kullanıcının hava trafik kontrolörü rolünde uçuş komutları verebildiği masaüstü simülasyon yazılımıdır. Sistem; uçakların konum, hız, yön ve irtifa verilerinden yararlanarak olası tehlikeli yakınlaşmaları önceden tahmin etmeyi ve kullanıcıya uyarı vermeyi hedefler.

Projenin eğitimsel hedefleri nesne yönelimli programlama, sayısal simülasyon, olay/durum yönetimi, masaüstü arayüz tasarımı, algoritma geliştirme, yazılım testi ve ekip halinde Git/GitHub kullanımını bir araya getirmektir.

> **Sınır:** Bu yazılım eğitim ve araştırma amaçlı bir simülatördür. Gerçek hava trafik kontrolü, uçuş güvenliği veya operasyonel karar desteği için tasarlanmamıştır. Gerçek dünyadaki ayırma minimumları hava sahasına ve prosedüre göre değişir; simülatördeki değerler yapılandırılabilir deney parametreleridir.

## 2. Kapsam ve Sınırlar

### 2.1. İlk sürüm (MVP)

- Aynı hava sahasında birden fazla sanal uçağın oluşturulması ve hareket ettirilmesi.
- Her uçak için kimlik, konum, hız, yön, irtifa ve hedef değerlerinin tutulması.
- Kullanıcının bir uçağı seçerek hedef yön, hız ve irtifa komutları verebilmesi.
- 2B radar ekranı, uçak etiketi ve temel bilgi paneli.
- Uçak çiftlerinin yatay/dikey ayrımının hesaplanması ve yakınlaşma uyarıları.
- Simülasyonu başlatma, duraklatma, sıfırlama ve hızlandırma.
- Temel olay kayıtları ve otomatik testler.

### 2.2. İkinci aşama

- CPA/TCPA ile gelecekteki tehlikeli yakınlaşmaların tahmini.
- Waypoint tabanlı rotalar ve komut kuyruğu.
- Senaryo dosyaları, tekrarlanabilir deneyler ve istatistikler.
- SQLite ile kalıcı kayıtlar.

### 2.3. İleri aşama / isteğe bağlı

- Otomatik çözüm önerileri ve çarpışma önleme manevraları.
- A* / Dijkstra ile uygun şekilde tanımlanmış rota grafı üzerinde yol arama.
- Havaalanı, pist, yaklaşma, iniş ve kalkış durumları.
- Hava durumu, yasak bölgeler ve yakıt modeli.
- Yapay zekâ destekli çözüm önerileri veya rota optimizasyonu.

## 3. Kullanıcılar ve Kullanım Senaryoları

**Birincil kullanıcı:** Simülasyon operatörü / öğrenci.  
**İkincil kullanıcı:** Geliştirici / test yapan ekip üyesi.

**Senaryo A — Temel uçuş:** Operatör simülasyonu başlatır, uçaklar radar üzerinde ilerler ve konumları güncellenir.

**Senaryo B — Komut:** Operatör THY431 uçağını seçer, hedef heading değerini 240° yapar; uçak belirlenen dönüş hızıyla bu değere yaklaşır.

**Senaryo C — Yakınlaşma:** İki uçak birbirine yaklaşırken sistem yatay ve dikey ayrımı izler; tanımlanan eşikler ve tahmin ufku içinde risk görürse uyarı üretir.

**Senaryo D — Senaryo tekrarı:** Kullanıcı aynı başlangıç verilerini ve rastgelelik tohumunu kullanarak simülasyonu yeniden çalıştırır, sonuçları karşılaştırır.

## 4. Sistem Mimarisi

```text
                       KULLANICI / OPERATÖR
                               |
                      Radar + Kontrol Paneli
                               |
                        Komut Doğrulayıcı
                               |
                       Simülasyon Yöneticisi
                        /       |        \
                Uçak Modeli  Rota Modülü  Olay Motoru
                        \       |        /
                         Durum Güncelleme
                               |
                     Çarpışma / Risk Analizi
                               |
                      Uyarı ve Olay Kayıtları
                               |
                      SQLite / CSV / Grafik
```

**Tasarım ilkesi:** Uçuş hesaplamaları ile grafik arayüz ayrılmalıdır. Simülasyon motoru arayüz olmadan da test edilebilmeli; arayüz yalnızca durumu göstermeli ve komut göndermelidir.

## 5. Veri Modeli

### 5.1. Aircraft (Uçak)

| Alan | Açıklama | Örnek birim |
|---|---|---|
| `aircraft_id` | Benzersiz uçak kimliği | `THY431` |
| `x`, `y` | Yerel düzlemde konum | deniz mili (NM) |
| `altitude_ft` | İrtifa | feet (ft) |
| `speed_kt` | Yer hızı | knot (NM/saat) |
| `heading_deg` | Yön, kuzeyden saat yönünde | derece |
| `vertical_speed_fpm` | Dikey hız | ft/dakika |
| `target_heading_deg` | Komut verilen hedef yön | derece |
| `target_speed_kt` | Komut verilen hedef hız | knot |
| `target_altitude_ft` | Komut verilen hedef irtifa | ft |
| `flight_state` | Uçuş durumu | `CRUISE`, `CLIMB`, `DESCEND` vb. |
| `route` | Sıralı waypoint listesi | koordinat dizisi |

İsteğe bağlı alanlar: uçak tipi, yakıt, performans sınırları, kalkış/varış, acil durum bayrağı.

### 5.2. Waypoint, Command, Alert ve Event

- **Waypoint:** Kimlik, x/y konumu, isteğe bağlı hedef irtifa.
- **Command:** Komut kimliği, uçak kimliği, türü, değeri, oluşturulma ve uygulanma zamanı, durum.
- **Alert:** İlgili uçaklar, risk türü, tahmini zaman, ayrım değerleri, önem derecesi.
- **Event:** Simülasyon zamanı, olay türü, açıklama, ilişkili uçak/komut.

## 6. Simülasyon ve Uçak Hareket Modeli

### 6.1. Koordinat sistemi ve zaman

İlk sürümde yerel, düz bir 2B koordinat sistemi kullanılacaktır: `x` doğuya, `y` kuzeye artar. Bu yaklaşım küçük bir sanal hava sahası için yeterlidir; dünya üzerindeki gerçek enlem/boylam ve küresel geometri ileri aşamaya bırakılır.

Simülasyon motoru sabit bir zaman adımı (`dt`, saniye) ile çalışmalıdır. Arayüzün çizim hızı simülasyonun hesaplama adımından bağımsız tutulmalıdır.

### 6.2. Yatay hareket

Heading kuzeyden saat yönünde ölçülüyorsa:

```text
v_nm_s = speed_kt / 3600
x_new = x + v_nm_s * sin(heading_rad) * dt
y_new = y + v_nm_s * cos(heading_rad) * dt
```

Daha sonra rüzgâr etkisi eklenirse hava hızı ile yer hızı ayrıştırılmalıdır.

### 6.3. Dönüş, hız ve irtifa

- Uçak hedef heading değerine bir anda sıçramaz; dönüş hızı (`deg/s`) sınırı uygulanır.
- Dönüşte en kısa açısal fark 0°/360° sarmalanması dikkate alınarak hesaplanır.
- Hız değişimi ivmelenme/yavaşlama sınırları içinde yapılır.
- İrtifa değişimi dikey hız sınırına göre gerçekleştirilir: `altitude_ft += vertical_speed_fpm * dt / 60`.
- Hedef değerlere ulaşıldığında aşma ve titreşim engellenmelidir.
- Uçak parametreleri geçerli aralıklarda tutulmalıdır (negatif hız, geçersiz heading vb. reddedilir).

## 7. Radar Arayüzü ve Kullanıcı Etkileşimi

Arayüzün önerilen bölümleri:

1. **Radar alanı:** Uçak simgeleri, kimlik etiketleri, hareket izleri, waypoint'ler, riskli çiftlerin vurgulanması.
2. **Uçak bilgileri:** Seçili uçağın mevcut konumu, hızı, heading, irtifa, dikey hızı ve hedef değerleri.
3. **Komut paneli:** Heading, hedef irtifa, hedef hız ve komut gönderme.
4. **Simülasyon kontrolü:** Başlat, duraklat, devam ettir, sıfırla, zaman çarpanı.
5. **Uyarı/olay paneli:** Zaman damgalı conflict ve komut kayıtları.

Komutlar doğrulanmalı; yanlış değer girildiğinde program çökmeden anlaşılır hata mesajı vermelidir.

## 8. Çarpışma Riski ve Yakınlaşma Analizi

### 8.1. Anlık ayrım

İki uçak için yatay ayrım:

```text
d_horizontal = sqrt((x2 - x1)^2 + (y2 - y1)^2)
d_vertical = abs(altitude_ft_2 - altitude_ft_1)
```

Uyarı değerlendirmesi yatay ve dikey ayrımı birlikte kullanmalıdır. Eşikler senaryoya göre ayarlanabilir; varsayılan değerler gerçek operasyonel standart olarak sunulmamalıdır.

### 8.2. CPA / TCPA

Sabit hız varsayımıyla, iki uçak için göreli konum `r = p2 - p1`, göreli hız `v = v2 - v1`:

```text
t_cpa = - dot(r, v) / dot(v, v)
```

- `dot(v, v)` sıfıra çok yakınsa yaklaşma zamanı hesaplanamaz; özel durum ele alınır.
- Negatif zaman değerleri ileriye dönük tahmin için 0'a kırpılır.
- Tahmin ufku (`T`) varsa `t_cpa` değeri `[0, T]` aralığına kırpılır.
- `p1(t)` ve `p2(t)` ile tahmini yatay mesafe hesaplanır.
- Dikey hareket de tahmin ediliyorsa aynı zaman anındaki irtifa farkı kontrol edilir.

**Önemli:** Sadece yatay CPA anındaki dikey ayrımı incelemek tüm riskleri yakalamayabilir. Gelişmiş uygulamada tahmin ufku boyunca hem yatay hem dikey ayırma koşullarının aynı anda ihlal edilip edilmediği, zaman örneklemesi veya analitik aralık hesabıyla incelenmelidir. Dönüş ve hızlanma varsa sabit hız tahmini sınırlıdır; model tabanlı ileri simülasyon kullanılabilir.

### 8.3. Uyarı seviyeleri

- **Bilgi:** Yakınlaşma izleniyor.
- **Uyarı:** Tahmin ufkunda belirlenen ayırma koşullarının ihlali bekleniyor.
- **Kritik:** Anlık ayırma koşulları ihlal edilmiş veya çok yakın zamanda ihlal bekleniyor.

Aynı durum için her karede tekrar uyarı üretmek yerine uyarı kimliği, durum değişimi ve çözülme olayı izlenmelidir.

## 9. Komut ve Rota Planlama

### 9.1. Komut türleri

- `SET_HEADING(aircraft_id, degrees)`
- `SET_ALTITUDE(aircraft_id, feet)`
- `SET_SPEED(aircraft_id, knots)`
- `ASSIGN_ROUTE(aircraft_id, waypoints)` — ikinci aşama
- `PAUSE_SIMULATION`, `RESUME_SIMULATION`, `RESET_SIMULATION`

Komutlar hedef değerleri değiştirir; uçak bu hedeflere fiziksel sınırları içinde ilerler. Komut zamanı ve sonucu kaydedilir.

### 9.2. Rota planlama

İlk sürümde uçaklar sırayla waypoint'lere yönlendirilir. Sonraki aşamada waypoint'ler ve izin verilen bağlantılar bir graf olarak tanımlanır. Dijkstra en düşük maliyetli yolu, A* ise uygun sezgisel fonksiyonla hedefe yönelik aramayı gerçekleştirebilir. Hava sahası kısıtları, risk bölgeleri ve zaman bağımlı maliyetler ileri aşamaya bırakılır.

### 9.3. Otomatik çözüm önerisi

Riskli uçak çifti için alternatif heading, irtifa veya hız komutları üretilir; öneriler belirli bir tahmin süresinde yeniden simüle edilir. Yalnızca tek uçak çiftini düzeltmek yeterli değildir: diğer uçaklarla yeni risk oluşturup oluşturmadığı da kontrol edilmelidir. Başlangıçta sistem **öneri sunmalı**, otomatik uygulama ayrıca etkinleştirilmelidir.

## 10. Senaryolar ve Deneyler

Önerilen senaryolar:

- **S01:** Tek uçağın düz uçuşu.
- **S02:** İki uçağın paralel ve güvenli uçuşu.
- **S03:** Kesişen rotalarda aynı irtifadaki iki uçak.
- **S04:** Aynı yatay konumda fakat farklı irtifalardaki uçaklar.
- **S05:** Heading komutuyla conflict riskinin azalması.
- **S06:** 10+ uçaklı yoğun hava sahası.
- **S07:** Simülasyonu duraklatma, devam ettirme ve sıfırlama.
- **S08:** Aynı rastgelelik tohumu ile senaryoyu tekrar çalıştırma.

Her senaryonun başlangıç uçakları, komutları, zaman sınırı ve beklenen sonuçları tanımlanmalıdır.

## 11. Fonksiyonel Gereksinimler

| Kimlik | Gereksinim | Öncelik | Kabul ölçütü |
|---|---|---|---|
| FR-01 | Birden fazla uçak oluşturma | Zorunlu | En az 2 uçak aynı anda simüle edilir. |
| FR-02 | Konum güncelleme | Zorunlu | Uçak konumu hız, yön ve dt ile tutarlı güncellenir. |
| FR-03 | Radar görüntüleme | Zorunlu | Uçaklar ve kimlikleri ekranda görünür. |
| FR-04 | Uçak seçimi | Zorunlu | Seçilen uçağın bilgileri gösterilir. |
| FR-05 | Heading komutu | Zorunlu | Uçak hedef yöne kademeli döner. |
| FR-06 | Hız komutu | Zorunlu | Hız belirlenen sınırlar içinde değişir. |
| FR-07 | İrtifa komutu | Zorunlu | İrtifa dikey hız sınırıyla değişir. |
| FR-08 | Anlık ayrım kontrolü | Zorunlu | Yatay/dikey ayrım doğru hesaplanır. |
| FR-09 | Risk uyarısı | Zorunlu | Tanımlı risk koşulunda görünür uyarı çıkar. |
| FR-10 | Simülasyon kontrolü | Zorunlu | Başlat/duraklat/devam/sıfırla çalışır. |
| FR-11 | CPA/TCPA tahmini | İkinci aşama | Kontrollü testlerde beklenen tahmin üretilir. |
| FR-12 | Waypoint rotası | İkinci aşama | Uçak sırayla waypoint'lere yönelir. |
| FR-13 | Senaryo yükleme/kaydetme | İkinci aşama | Geçerli senaryo tekrar açılabilir. |
| FR-14 | Olay kaydı | İkinci aşama | Komutlar ve risk olayları zaman damgasıyla kaydedilir. |
| FR-15 | Otomatik çözüm önerisi | İleri aşama | Öneriler diğer uçaklarla da kontrol edilir. |
| FR-16 | Havaalanı ve iniş | İleri aşama | Tanımlı uçuş durumları arasında geçiş yapılır. |

## 12. Fonksiyonel Olmayan Gereksinimler

| Kimlik | Gereksinim | Ölçüm / beklenti |
|---|---|---|
| NFR-01 | Modülerlik | Simülasyon motoru arayüzden bağımsız test edilir. |
| NFR-02 | Tekrarlanabilirlik | Aynı başlangıç durumu, dt ve seed ile aynı sonuçlar alınır. |
| NFR-03 | Birim tutarlılığı | NM, kt, ft, saniye ve dakika dönüşümleri açıkça uygulanır. |
| NFR-04 | Hata dayanıklılığı | Geçersiz komutlar kullanıcıya bildirilir; uygulama çökmez. |
| NFR-05 | Kullanılabilirlik | Seçili uçak, aktif komut ve risk durumu anlaşılır gösterilir. |
| NFR-06 | Performans | Başlangıç hedefi: 20 uçakla masaüstünde akıcı görüntüleme; gerçek cihazda ölçülerek doğrulanır. |
| NFR-07 | Test edilebilirlik | Matematiksel hesaplar ve uyarı mantığı için Pytest testleri bulunur. |
| NFR-08 | Dokümantasyon | README, kurulum, kullanım ve modül açıklamaları güncel tutulur. |
| NFR-09 | Güvenlik | Şifre, token veya kişisel bilgiler depoya eklenmez. |

## 13. Teknolojiler

| Teknoloji | Amaç | Durum |
|---|---|---|
| Python 3.12+ | Simülasyon ve iş mantığı | Planlanan |
| PySide6 | Masaüstü arayüz | Planlanan |
| NumPy | Vektörel/sayısal işlemler | Planlanan |
| PyQtGraph | Canlı grafikler | İsteğe bağlı |
| SQLite (`sqlite3`) | Olay ve senaryo kayıtları | İkinci aşama |
| Pytest | Otomatik test | Planlanan |
| NetworkX | Graf tabanlı rota planlama | İleri aşama |
| Git / GitHub | Sürüm kontrolü ve ekip çalışması | Kullanılacak |

İlk sürümde tüm kütüphanelerin yüklenmesi zorunlu değildir. Gereksiz bağımlılıklar eklenmemelidir.

## 14. Önerilen Proje Klasör Yapısı

```text
air-traffic-control-simulator/
├── README.md
├── SYSTEM_REQUIREMENTS.md
├── requirements.txt
├── .gitignore
├── main.py
├── src/
│   ├── __init__.py
│   ├── models/
│   │   ├── aircraft.py
│   │   └── waypoint.py
│   ├── core/
│   │   ├── simulation.py
│   │   ├── motion.py
│   │   └── commands.py
│   ├── safety/
│   │   ├── separation.py
│   │   └── conflict_detection.py
│   ├── navigation/
│   │   └── route_planner.py
│   ├── ui/
│   │   ├── main_window.py
│   │   └── radar_view.py
│   └── storage/
│       └── event_repository.py
├── data/
│   └── scenarios/
├── tests/
│   ├── test_motion.py
│   ├── test_commands.py
│   └── test_conflict_detection.py
└── docs/
    └── architecture.md
```

Bu yapı **öneridir**; klasörler modüller geliştirildikçe oluşturulabilir.

## 15. Test Planı ve Kabul Kriterleri

1. **Düz uçuş testi:** 360 kt hızla doğuya giden uçak 10 saniyede yaklaşık 1 NM ilerlemelidir (rüzgârsız yer hızı varsayımı).
2. **Yön testi:** 359° → 1° komutunda uzun yol yerine 2°'lik kısa dönüş yönü seçilmelidir.
3. **İrtifa testi:** 600 ft/dakika tırmanışta 30 saniyede 300 ft irtifa kazanılmalıdır.
4. **Paralel uçuş testi:** Aynı yönde ve hızda uçan, aralarında güvenli mesafe bulunan uçaklar yanlış risk uyarısı oluşturmamalıdır.
5. **Kesişen rota testi:** Aynı anda aynı yatay konuma ve yakın irtifaya gelen uçaklar için risk uyarısı oluşmalıdır.
6. **Farklı irtifa testi:** Yatay rotalar kesişse bile yeterli dikey ayrım korunuyorsa risk sınıflandırması buna göre yapılmalıdır.
7. **Duraklatma testi:** Simülasyon duraklatıldığında simülasyon zamanı ve uçak konumları değişmemelidir.
8. **Komut doğrulama testi:** Negatif hız ve geçersiz değerler kabul edilmemelidir.
9. **Tekrarlanabilirlik testi:** Aynı başlangıç durumu ve seed ile aynı simülasyon sonuçları üretilmelidir.
10. **Uyarı yaşam döngüsü testi:** Aynı conflict için her çizim karesinde yeni ve yinelenen olay oluşturulmamalıdır.

## 16. Geliştirme Planı

### Aşama 1 — Çalışan temel simülasyon

- [ ] Proje yapısını ve Python ortamını kurma
- [ ] `Aircraft` veri modelini geliştirme
- [ ] Sabit zaman adımlı hareket motorunu yazma
- [ ] Temel uçuş hareketi için birim testleri oluşturma

### Aşama 2 — Radar ve kullanıcı komutları

- [ ] PySide6 ana pencere ve radar ekranı
- [ ] Uçak seçme ve bilgi paneli
- [ ] Heading, hız ve irtifa komutları
- [ ] Başlatma/duraklatma/sıfırlama

### Aşama 3 — Güvenlik analizi

- [ ] Yatay ve dikey ayrım hesapları
- [ ] CPA/TCPA tahmini
- [ ] Uyarı paneli ve olay yaşam döngüsü
- [ ] Riskli senaryoların test edilmesi

### Aşama 4 — Genişletme ve teslim

- [ ] Waypoint rotaları ve senaryolar
- [ ] Olay kayıtları ve istatistikler
- [ ] Kurulum ve kullanım dokümantasyonu
- [ ] GitHub üzerinden kod inceleme ve son testler

### İleri Aşama Özellikleri (Uygulandı)

- [x] Otomatik çözüm önerileri ve tavsiye motoru (`src/safety/advisory.py`)
- [x] Hava durumu, fırtına hücreleri ve türbülans takibi (`src/models/weather.py`)
- [x] Havaalanı, pistler, ILS süzülüş yaklaşması ve iniş mekaniği (`src/models/airport.py`)
- [x] Yasak ve tahditli hava sahaları (No-Fly Zones) ve ihlal uyarıları (`src/models/airspace.py`)
- [x] Squawk kodları (1200, 2000, 7700, 7600), acil durumlar ve yakıt modeli
- [x] Eurocontrol / FAA standardında modern Glassmorphic radar konsolu ve katman kontrolleri
- [x] Operasyonel ATC performans karnesi ve güvenlik skoru (%100 üzerinden)

## 17. Ekip Çalışması ve GitHub Kuralları

- Her geliştirme işi için ayrı issue açılması önerilir.
- Özellikler `feature/aircraft-motion`, `feature/radar-ui` gibi dallarda geliştirilir.
- Ana dala birleştirmeden önce Pull Request ile kod gözden geçirilir.
- Her tamamlanan özellik için mümkün olduğunca test eklenir.
- README ve bu gereksinim dokümanı değişikliklerle güncel tutulur.
- `.venv/`, `__pycache__/`, gizli anahtarlar ve büyük geçici veriler Git'e eklenmez.

## 18. Tamamlanma Tanımı

**Temel sürümün tamamlanmış sayılması için:** En az iki uçak hareket etmeli, radar ekranında görünmeli, kullanıcı komutları uçak davranışını değiştirmeli, belirlenmiş ayırma koşullarında uyarı oluşmalı ve temel otomatik testler geçmelidir.

**Gelişmiş sürümün tamamlanmış sayılması için:** Geleceğe yönelik risk tahmini, waypoint rotaları, senaryo tekrarları, kayıt sistemi ve karşılaştırılabilir deney sonuçları bulunmalıdır.

---

**Not:** Bu belge bir başlangıç gereksinim dokümanıdır. Tasarım kararları, zaman planı ve uygulama kapsamı ekip tarafından netleştirildikçe sürümlenerek güncellenecektir.
