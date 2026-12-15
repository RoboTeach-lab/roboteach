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
| H-k | Veri erişimi: github.com/Mahmut-OZTURK/robotech | Kişisel hesap değil, ürün adına bir depo | RoboTeach-lab organizasyonu açıldı; depo devrediliyor → github.com/RoboTeach-lab/roboteach (devir tamamlandı; metinlerde güncellendi) | ✅ |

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

## Girişe eklenecek 2025–2026 kaynakları (H-d)

- K. Kawaharazuka, J. Oh, J. Yamada, I. Posner, Y. Zhu, "Vision-language-action models for robotics: A review towards real-world applications," *IEEE Access*, vol. 13, 2025, doi: 10.1109/ACCESS.2025.3609980. — Görülmemiş görevlere genelleme ve simülasyondan gerçeğe aktarım hâlâ çözülmemiş.
- M. Ud Din, W. Akram, L. Saad Saoud, J. Rosell, I. Hussain, "Multimodal fusion with vision-language-action models for robotic manipulation: A systematic review," *Information Fusion*, vol. 129, Art. no. 104062, 2026, doi: 10.1016/j.inffus.2025.104062. — Karmaşık, uzun ufuklu görevleri birlikte sınayan kıyaslama ve simülatör eksikliği.

## Kaynakça notları

- Hakemin "[9]'daki XX yer tutucusu" dediği değer hata değildir: RSS 2024 bildirileri "Robotics: Science and Systems XX" cildindedir ve DOI 10.15607/RSS.2024.XX.090 doğrudur (roboticsproceedings.org/rss20/p090.html). Kaynakta cilt adı açıkça yazılacak; π0 için de aynı biçimde "XXI".
- [37] Voyager (TMLR 2024), [38] Eureka (ICLR 2024), [39] Rocamonde vd. (ICLR 2024): sayfa numarası olmayan yayınlar; OpenReview bağlantıları eklenecek.

## Hakem 2 (ikinci rapor, M1–M9) — ek maddeler ve durum

| # | Talep | Durum |
|---|---|---|
| M1 | Dört kamera + aynı görev talimatları; LLM'siz deterministik planlayıcı; tüm istemler | E6 `default_no_lift` kolu = "dört kamera + aynı talimatlar" (güvenli yükselme yok) 🧪 · LLM'siz planlayıcı ✅ (161/180; DR 154; gerçekçi sürtünme 169) · istemler Ek B ✅ |
| M2 | Ayrıştırıcısız 71 vs 106; 71'in "sözel (doğrudan)" ile aynı olması | Kök neden bulundu (Swap'ı yasaklayan öğrenilmiş kural) + E2 🧪 · 71 = 71 tesadüf: görev bazında 5/5/23/6/2/30 ve 3/4/23/7/7/27 ✅ |
| M3 | Kalibrasyon katkısı; kasıtlı yanlış başlangıç | E1: kalibrasyonlu 152,3 ± 1,5 vs kalibrasyonsuz 151,3 ± 3,1, üç tekrarda p ≥ 0,66 ✅ · E6 parametre araması + simülatör-gerçeği üst sınır kolu 🧪 |
| M4 | 3–5 tekrar, ort. ± SS | E1 3 tekrar ✅ |
| M5 | Eşik duyarlılığı, gerçekçi sürtünme, çarpışma sayımı, Row boşluğu terimi | Sıkı eşik yeniden puanlama ✅ (RoboTeach istif 135→120→85 /150; dört kamera 109→99→87) · gerçekçi sürtünme: kural planlayıcı ✅, RoboTeach/dört kamera E7 🧪 · çarpışma ✅ · Row: 46–95 mm merkezden merkeze uzaklık (oracle) — metinde "merkezler arası uzaklık" yazılacak ✍️ |
| M6 | 0,82; kutu modeli oturtma; nesne türüne göre RMSE; derinlik doğrusallaştırma; Row'da yan kamerasız düşüş; Tablo 5 birimi | 0,82 ölçümü ✅ · nesne türüne göre RMSE ✅ (küp 4,3/2,7 mm; kutu 17,7/3,2; duvar 55,0/1,1 — tek/dört) · derinlik near/far ile doğrusallaştırılıyor (camera.py) ✅ · Row mekanizması ✅: yan kamerasız kolda robot kolu bir sonraki küpü tepe kamerasından gizliyor, konum sorgusu boş dönüyor → kavrama hatası · Tablo 5 birimi: nesne başına ✍️ · kutu modeli oturtma: k ölçümüyle yanıt + gelecek çalışma ✍️ |
| M7 | Hakem neden VLM; konumsuz hakem; haksız ret; neden gpt-4.1; aynı aile; hata türü karışıklık matrisi | E8 🧪 · gerekçe metinde ✍️ |
| M8 | Model sürümü, ayarlar, PD kazançları, T, yerçekimi, sabitler | Ek A ✅ · Düzeltme: denetleyici PyBullet POSITION_CONTROL (Kp 0,28, Kd 1,05, tork sınırı 240/140 N·m, 160 adım = 0,67 s, yerçekimi telafisi motor kısıtı içinde) — Denklem 4 metni düzeltilecek ✍️ · açık ağırlıklı model: isteğe bağlı, gelecek çalışma |
| M9 | Gerçek robot / iddiaları "simülasyonda" daralt | Başlık ve iddialar "simülasyonda" ✍️ (H-i ile uyumlu) |
| Minör | LLM+P, AutoTAMP, KnowNo, DoReMi, Socratic Models; "kutu" çok anlamlılığı; Swap başlangıç durumu; yeniden ölçüm neden varsayılan değil; silindir r; Denklem 4 yerçekimi; Wilson; TOST/eşdeğerlik dili; Holm ✅; 23 hata analizi; hakem denetimi örneklemi; gürültü dağılımı (Gauss); Türkçe şekiller; Şekil 3a kamera yerleşimi; görev adları italik; öz kısaltma; arXiv DOI → bildiri DOI; Diffusion Policy yılı | ✍️ |

Kaynak bilgileri doğrulandı: LLM+P (arXiv:2304.11477, 2023) · AutoTAMP (ICRA 2024, ss. 6695–6702) · KnowNo (CoRL 2023, PMLR 229:661–682) · DoReMi (arXiv:2307.00329, 2023) · Socratic Models (ICLR 2023).

## Sonuçtan bağımsız düzeltmeler — uygulandı (15 Aralık 2026)

LaTeX (TR `latex/main.tex`, EN `latex/main_en.tex`), ekler (`latex/ekler_tr.tex`, `latex/ekler_en.tex`), kaynakça ve Şekil 1 ile 3 güncellendi. Düzeltme betikleri `rev/` altında.

- Hoca: a (öz cümlesi), b (öz: kesin McNemar), c (robot manipülasyonu), d (Kawaharazuka 2025, Ud Din 2026), e (3.5 başlığı + güvenli yükselme tanımı), f (180 sahne açıklaması), g (4.2 başlığı), h (kalibrasyon cümlesi bağlandı), i (gerçek robot paragrafı yumuşatıldı), j (sonuçta çerçeve vurgusu), k (depo bağlantısı) ✅
- Başlık "Simülasyonda" ile daraltıldı, kalibrasyon başlıktan çıkarıldı; 4 yazar ve yeni e-postalar ✅
- İlgili çalışmalar: LLM+P, AutoTAMP, KnowNo, DoReMi, Socratic Models + yapılandırılmış çıktı tartışması ✅
- Giriş: "tüm açık çevrim yöntemler" genellemesi daraltıldı; "lost in the middle" gerekçesi kaldırıldı ✅
- Yöntem: masa yüksekliği ve koordinat sistemi, nominal sürtünme, kamera dış/iç parametreleri (Ek A), derinlik doğrusallaştırma, 24 nokta gerekçesi, 0,82 katsayısının kaynağı ve ölçümü, u_xy normalizasyonu, Denklem 3 sabitleri, Denklem 4 düzeltmesi (POSITION_CONTROL, kazançlar, tork sınırları, T, yerçekimi), model kimliği ve ayarları, AST ret politikası, komut imzaları (Ek A), istemler (Ek B) ✅
- "kutu" çok anlamlılığı, Swap başlangıç durumunun dilden alınması, yeniden ölçümün neden varsayılan olmadığı, Tablo 2 değerlerinin kaynağı ve 62 mm / üç nokta çakışması, kalibrasyonun başvuru tablosu olduğu ✅
- Hakem: neden VLM, neden üç kamera, konum verildiği, gpt-4.1 seçimi, aynı aile yanlılığı ✅
- İstatistik: Holm, eşdeğerlik dili (TOST yerine güven aralığı), Gauss gürültü, tekrar sayısı ✅
- Tablo 1: Row merkezden merkeze tanımı, Diagonal her çift, eşik gerekçesi ve sıkı eşik notu, Obstacle temas kaydı ✅
- Tablo 5 birimi (nesne başına ölçüm), silindir/prizmada r = 25 mm ✅
- Görev adları italik ve ilk geçişte Türkçe karşılıklı ✅
- Kaynakça: arXiv DOI'leri PMLR/RSS/ICLR bağlantılarıyla değiştirildi, RSS cilt adları (XX, XXI) açık yazıldı, Diffusion Policy 2025, OpenVLA-OFT RSS DOI ✅
- Şekil 1 (AST, güvenli yükselme, kalibrasyon kayıtları) ve Şekil 3 (0,82·r, kamera yerleşimi) TR ve EN yeniden çizildi ✅
- Üretken YZ beyanı taslağı yazıldı (yazarlar onaylamalı) ✍️; CRediT yazarlarca doldurulacak 👤

### Sonuçlara bağlı olarak bekleyenler
Öz ve sayılar, Tablo 3–6 (ort. ± SS, Wilson GA, Holm, duvar teması, sıkı eşik, sürtünme), W2 ayrıştırması, E3/E5/E6/E8 bölümleri, kalibrasyon tartışması, 23 hata analizi, Şekil 4 (TR/EN, hata çubuklu), hakem denetimi örneklemi, "dört yöntem" sayımı, `makale_tr_v2.md` → docx ve Google Doc eşitlemesi, iki hakeme yanıt mektubu.
