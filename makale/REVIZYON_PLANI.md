# RoboTeach — 1. Tur Revizyon Planı

Kaynaklar: hakem raporu (14 Aralık 2026, Büyük Düzeltme, W1–W7 + bölüm yorumları) ve İsmail İşeri'nin Google dokümanındaki 11 yorumu (H-a … H-k).
Durum: ✅ yapıldı · 🧪 deney sonucunu bekliyor · ✍️ metinde yapılacak · 👤 yazarların kararı/işlemi gerekiyor

## Hocanın yorumları

| # | Bağlam | Yorum | Yapılacak | Durum |
|---|---|---|---|---|
| H-a | Öz: "Bileşen çıkarma deneyleri, başarının büyük bölümünün…" | "Yapılan denemeler neticesinde" denilsin; başarının neden görev ayrıştırma ve algılamadan geldiği açıklansın | Özde ifade değişecek; nedeni bir cümleyle (yerleşim talimatı + örtülü küp konumu) yazılacak | ✍️ |
| H-b | Öz, kalibrasyon p değerleri | İstatistiksel analiz yapıldı mı? | Özde testin adı (eşleştirilmiş kesin McNemar, 3 tekrar) açıkça yazılacak | ✍️🧪 |
| H-c | Giriş ilk cümle "Masaüstü manipülasyonda" | Robot manipülasyonu denebilir mi? | "Robotik manipülasyonda" yapılacak; masaüstü yalnızca deney ortamı tanımında kalacak | ✍️ |
| H-d | Giriş [1], [2] (2019, 2021) | Güncel olarak çözülmediği anlaşılmıyor; 2025–2026 kaynağı eklensin | Girişe 2025–2026 derleme/değerlendirme kaynakları eklenecek | ✍️ |
| H-e | 3.5 başlık "Kod Üretimi ve Güvenli Yürütme" | Güvenli yürütme mi, yükselme mi? Anlamı hiçbir yerde yok | Başlık "Kod Üretimi, Kod Denetimi ve Güvenli Yükselme"; ilk geçtiği yerde tanım cümlesi | ✍️ |
| H-f | 4.1 "aynı 180 sahnede" | 30 mu 180 mi? | "Her görevde 30, toplam 180 sahne" | ✍️ |
| H-g | 4.2 başlık "Ana Sonuçlar" | Neden ana sonuç? Başlık olmasa da olur | Başlık "Yöntemlerin Karşılaştırılması" olacak | ✍️ |
| H-h | Tartışma "Kalibrasyonun katkısı ise sınırlı kalmıştır." | Cümlenin önü yok, kopuk | Önceki paragrafa bağlanacak | ✍️ |
| H-i | Sınırlılıklar: "Gerçek Franka Emika Panda robotuna geçişte…" | Elinde var mı? Hakem "neden denemedin" der; yumuşak geçilsin | Belirli robot adı ve adım adım geçiş planı çıkarılacak; genel ve kısa bir gelecek çalışma cümlesi kalacak | ✍️ |
| H-j | Sonuç son cümle | Geliştirilen çerçeve öne çıkarılsın | Sonuç, çerçevenin bileşenleri ve yeniden kullanılabilirliğiyle yeniden yazılacak | ✍️ |
| H-k | Veri erişimi: github.com/Mahmut-OZTURK/robotech | Kişisel hesap değil, ürün adına bir depo | Yeni organizasyon/depo açılıp aktarılacak; bağlantı güncellenecek (hakem W7 ile aynı) | 👤 |

## Hakem raporu

| # | Konu | Yapılacak | Durum |
|---|---|---|---|
| W1 | Kalibrasyon başlıkla çelişiyor; iki kural başlangıç ayarının tekrarı; güvenli yükselme geçiş yüksekliğini etkisizleştiriyor | Yeniden konumlandırma (başlık, katkılar) + yeniden tasarlanan kalibrasyon deneyi (E6) | 🧪 |
| W2 | Tablo 3 "Dört kamera" 106 vs Tablo 4 "ayrıştırma kapalı" 71 | Kök neden bulundu: farklı ifade + güvenli yükselme + kalibre ayarlar + Swap'ı yasaklayan öğrenilmiş kural. Tek faktörlü deney (E2) | 🧪 |
| W3 | Model kimliği, parametreler, istemler, masa yüksekliği, 0,82, renk eşikleri, tekrar | Ek A (model ve ayarlar), Ek B (istemler), 3.2'ye masa/kamera, 3.4'e eşikler; 0,82 ölçümü yapıldı; 3 tekrar (E1) | ✅ 0,82 ölçümü · ✍️ · 🧪 |
| W4a | Obstacle çarpışma kontrolü yok | Duvar temas denetimi eklendi; tüm denemelerde kaydediliyor | ✅ kod · 🧪 |
| W4b | Karşılaştırma yöntemine görev geometrisi verilmemiş | Not: aralık ve çapraz ofset tüm yöntemlere verilmişti; ek olarak başarı koşullarının yazılı verildiği kol (E3) | 🧪 |
| W4c | Sözel düzeltme saman adam | Doğrulandı: hiçbir görevde ipucu bulunamamış. Gömme tabanlı eşleştirmeli yeni kol (E5) | 🧪 |
| W5 | Wilson GA yok, "doğrudan" sütunu yok, çoklu karşılaştırma | Analiz betiği: Wilson, ortalama ± SS, Holm–Bonferroni | ✅ kod · ✍️ |
| W6 | Genellenebilirlik, gerçek robot | Kural tabanlı ayrıştırıcının sınırı açıkça; gerçek robot yumuşak bir gelecek çalışma (H-i ile uyumlu) | ✍️ |
| W7 | Yazar/e-posta/üst bilgi, dil, depo adı | 4 yazar, yeni e-postalar; İngilizce gönderim, Türkçe sürümde Türkçe şekiller; depo (H-k) | ✍️👤 |
| Şeytanın avukatı | LLM'siz planlayıcı | Yapıldı: 161/180 (%89,4), DR 154/180, güvenli yükselme kapalı 128/180 (duvar temaslı 18) | ✅ |
| 3.2 | Diagonal'de iki küp de denetleniyor mu? | Evet, iki çift de denetleniyor (oracle._eval_diagonal); metne yazılacak | ✍️ |
| 3.4 | Notasyon T_{w←c}; 24 nokta eşiği | Tek yazım; eşiğin gerekçesi | ✍️ |
| 3.5 | AST ret oranı, komut imzaları, uçtan uca süre | Her denemede kaydediliyor (E1); imzalar Ek A | 🧪 ✍️ |
| 3.6 | Hakeme neden üç kamera | Karşı kamera eğitim görüntüsünde robot gövdesiyle örtüşüyor mu kontrol edilecek / gerekçe | ✍️ |
| 4.5 | Ayrıştırıcı testinin bağımsızlığı | Bağımsız kişilerden ifade toplanması önerilir (P2) | 👤 |
| 4.6 | Kalibrasyonda neden gpt-4.1 | E6 gpt-6-luna hakemle | 🧪 |
| Minör | Tablo 5 bölünmesi, Şekil 3b–Denklem 2, kaynak [9] "XX", [37]–[39] | Düzeltilecek | ✍️ |

## Ek ölçüm: Denklem 2'deki katsayı (benchmark/ray_coefficient_study.py)

360 yan görünüm üzerinde, tahmini tam merkeze taşıyan katsayının ortancası 1,16 (çeyrekler arası 0,98–1,31).
Yatay RMSE: k = 0,82 → 8,5 mm; k = 1,0 → 4,5 mm; k = 1,2 → 2,9 mm.
Eğik kameralar küpün iki yüzünü gördüğü için görünen noktaların ortancası merkeze r'den uzaktadır.
Deneyler k = 0,82 ile yapıldığından makalede bu değer korunup ölçüm ve iyileştirme olanağı raporlanacak.
