# Proje Planı ve Durum

Görev süresi yaklaşık 2 saattir (bitiş 12:00 civarı). Öncelik sırası: çalışan kalibrasyon, çalışan som telli ölçüm, React + FastAPI entegrasyonu, README. Docker ve Pytest bonustur ve süre kalırsa yapılır.

Kapsam: ölçüm görüntüleri `cable_1.jpeg`, `cable_2.jpeg` ve `cable_3.jpg` (som telli). EK dokümandaki çok telli kesit kapsam dışıdır. Gereksinimlerin özeti `docs/GOREV.md` dosyasındadır.

## Aşamalar

| # | Aşama | Ana çıktılar | Commit mesajı | Hedef saat | Durum |
|---|---|---|---|---|---|
| 0 | Proje iskeleti ve plan | CLAUDE.md, docs/PLAN.md, README, .gitignore, requirements, Vite iskeleti, örnek görüntüler | Proje iskeleti ve çalışma planı oluşturuldu | 10:52 | Tamamlandı |
| 1 | Kalibrasyon çekirdeği | core/geometry.py, core/calibration.py, calibration.json, kalibrasyon grafiği | Kalibrasyon modülü eklendi | 11:05 | Bekliyor |
| 2 | Som telli ölçüm çekirdeği | core/measurement.py, core/visualize.py, measurement.json, açıklamalı görsel | Som telli kablo ölçüm modülü eklendi | 11:20 | Bekliyor |
| 3 | FastAPI arka uç | app/main.py, app/schemas.py, app/settings.py | FastAPI arka uç servisleri eklendi | 11:30 | Bekliyor |
| 4 | React operatör arayüzü | frontend/src (Kalibrasyon ve Ölçüm ekranları) | React operatör arayüzü eklendi | 11:45 | Bekliyor |
| 5 | Docker ve testler (bonus) | Dockerfile'lar, docker-compose.yml, backend/tests | Docker desteği eklendi; Birim testleri eklendi | 11:52 | Bekliyor |
| 6 | README ve örnek çıktılar | README.md, examples/ | README ve örnek çıktılar eklendi | 11:58 | Bekliyor |

Süre sıkışırsa Aşama 5 atlanır ve Aşama 6 kısaltılır; Aşama 1-4 ve README korunur.

## Aşama ayrıntıları

### Aşama 1: Kalibrasyon modülü
1. Gri tona çevirme, Gauss bulanıklaştırma, Otsu ile ters eşikleme (siyah daireler beyaz ön plana döner).
2. Yalnızca dış konturlar (`RETR_EXTERNAL`): dairelerin içindeki beyaz yazılar delik olarak kalır, dış konturu ve çapı bozmaz.
3. Filtreler: minimum alan (alt sıradaki küçük noktalar ve toz elenir), dairesellik 4πA/P² > 0.85, görüntü kenarına değen konturlar elenir.
4. Eşleştirme konuma göre değil boyuta göre yapılır: en büyük 3 daire piksel çapına göre sıralanır ve 12.70, 9.53, 6.35 mm ile eşlenir (90° döndürmeye dayanıklı). Oran kontrolü: D2/D1 yaklaşık 0.75, D3/D1 yaklaşık 0.50.
5. Çap, kontur noktalarına en küçük kareler çember uydurma ile alt piksel hassasiyette bulunur.
6. Yöntem A, ortalama oran: kᵢ = Dᵢ,mm / Dᵢ,px; ortalama k̄ ve standart sapma σₖ.
7. Yöntem B, doğrusal regresyon: D_mm = a·D_px + b; karşılaştırma için orijinden geçen k_reg.
8. Her iki yöntem için: tahmini çap, mutlak hata, yüzde hata, MAE, RMSE, maksimum yüzde hata; regresyon için R².
9. Doğrulama: calibration_1, calibration_2 (90° döndürülmüş) ve calibration_3 (gri ton) birbirine yakın katsayı vermeli.
10. Çıktılar: `calibration.json` (doküman şeması + `image_size_px`), kalibrasyon grafiği (PNG), tespit görseli.

### Aşama 2: Som telli kablo ölçüm modülü
1. Aktif kalibrasyon profili yüklenir. Görüntü çözünürlüğü kalibrasyon görüntüsünden farklıysa mm/piksel çözünürlük oranıyla ölçeklenir ve uyarı eklenir.
2. Eşikleme, morfolojik açma (toz ve çizik temizliği), en büyük bileşenin seçimi.
3. `RETR_CCOMP` hiyerarşisiyle dış kontur (kablo dış sınırı) ve içindeki en büyük delik (iletken sınırı) bulunur.
4. İki kontura çember uydurma: O1 (dış merkez), O2 (iç merkez), dış ve iç çap (px ve mm).
5. Kalınlık profili: O2'den 0.5° aralıklı ışınlar, her açıda t(θ) = r_dış(θ) - r_iç(θ).
6. t_min ve θ_min bulunur; θ_min'den başlayıp 360/N derece aralıkla N ölçüm alınır (N en az 6); bu ölçümlerin min, maks ve ortalaması raporlanır.
7. Eksen kaçıklığı e = √[(O2x - O1x)² + (O2y - O1y)²], px ve mm cinsinden.
8. Kalite kontrol (ek): kalınlığın izin verilen mm aralığında olması, eksen kaçıklığının sınırın altında kalması, konsantriklik t_min/t_max.
9. Çıktılar: açıklamalı görsel (dış sınır mavi, iç sınır kırmızı, O1, O2, ölçüm çizgileri, vurgulu t_min, değer kutusu), `measurement.json`, CSV (bonus).

### Aşama 3: FastAPI arka uç

| Uç nokta | Görev |
|---|---|
| GET /api/capture/{kind} | Kamera simülasyonu: sıradaki örnek görüntü (kind: calibration veya cable) |
| POST /api/upload/{kind} | Dosya yükleme |
| POST /api/calibration/run | 3 daire tespiti, iki yöntemin sonuçları, grafik |
| POST /api/calibration/save | Seçilen yöntemi aktif profil yapar, calibration.json yazar |
| GET /api/calibration/active | Aktif profil; yoksa 404 döner ve arayüz uyarı gösterir |
| POST /api/measurement/run | Aktif profille ölçüm |
| POST /api/measurement/report | measurement.json, CSV ve açıklamalı görseli dışa aktarır |

Statik dosyalar: `/files/data` ve `/files/outputs`.

### Aşama 4: React operatör arayüzü
İki sekme: Kalibrasyon ve Som Telli Ölçüm. Butonlar: Görüntü Al, Kalibre Et, Kaydet / Ölçüme Aktar, Yenile, Hesapla, Rapor Oluştur. Vite proxy, `/api` ve `/files` isteklerini 8000 portuna yönlendirir.

### Aşama 5: Docker ve testler (bonus)
`backend/Dockerfile` (python:3.11-slim), `frontend/Dockerfile` (Node ile derleme + nginx), `docker-compose.yml`. Pytest: bilinen boyutlu sentetik daire ve halka görüntüleriyle katsayı, çap, kalınlık ve kaçıklık doğrulaması.

### Aşama 6: README ve örnek çıktılar
Kurulum, çalıştırma (yerel ve Docker), yöntemler, varsayımlar, sınırlılıklar, örnek sonuçlar.

## Teslim kontrol listesi
- [ ] GitHub repo bağlantısı (erişime açık)
- [ ] Çalışan React + FastAPI uygulaması (kalibrasyon -> ölçüm akışı)
- [ ] README (kurulum, çalıştırma, yöntemler, varsayımlar)
- [ ] Örnek çıktılar: calibration.json, measurement.json, kalibrasyon grafiği, açıklamalı kablo görseli
- [ ] Kısa demo ve açıklama
- [ ] Bonus: Dockerfile / docker-compose.yml, CSV raporu, test dosyaları

## Riskler ve varsayımlar
- **Çözünürlük farkı:** Kalibrasyon görüntüleri 2560x2560, kablo görüntüleri 2048x2048. Aynı görüş alanı varsayımıyla ölçek 1.25 ile düzeltilir; Aşama 2'de toz lekeleriyle sayısal olarak doğrulanacak.
- **Perspektif:** Kamera tam dik değil, halkanın iç duvarı gri görünüyor; bu yüzden eşik seçimi kritik.
- **Yükseklik farkı:** Kalibrasyon kartı ile ölçülen yüzey aynı düzlemde değil (cam kalınlığı, numune yüksekliği), bu küçük bir ölçek hatası doğurur. Gerçek sistemde telesentrik lens kullanılması ya da kartın numune yüzeyiyle aynı yüksekliğe konması önerilir.
- **Lens distorsiyonu:** Tek bir mm/piksel katsayısı kullanıldığı için ihmal edildi; ileride satranç tahtası deseniyle kamera kalibrasyonu eklenebilir.
- **cable_3.jpg:** Farklı çözünürlük ve en-boy oranına sahip; ölçeği kalibrasyonla doğrulanamaz.
