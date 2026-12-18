# E7–E9 ek deney protokolü

Durum: **Paket C (E7 + E8 + E9) 2026-12-18'de yazarlarca onaylandı. Bu sürüm yazıldığında hiçbir E7–E9 çağrısı yapılmamıştı.**
Yazım tarihi: 2026-12-18. v1.0.0 sonuçları bilindikten sonra yazıldı.

Bu belge depo içi bir protokoldür, harici bir ön kayıt değildir. İlk ücretli çağrıdan önce kod, testler ve sahne denetimiyle birlikte commit edilip gönderilir. Koşucu, aşağıdaki dosyalardan biri değişmişse veya commit gönderilmemişse çalışmayı reddeder ve commit kimliğini sonuç dosyalarına yazar (`protocol_commit`). Sonuçlar görüldükten sonra hipotez, örneklem, ölçüt, test yöntemi veya karşılaştırma ailesi değiştirilmez.

Onaydan sonra, ilk çağrıdan önce eklenenler: başlangıç geometrisi kuralı ve geçerli sahne analizi (bölüm 1.1), bilgi ve yürütme koşulları tablosu (2.1), E9 sorularının analizle eşleşmesi (4.1), sağlayıcı ve gerçek maliyet kaydı, eksik denemenin tekrar kodu ve istem eşliği denetimi. Hipotezler, aileler ve örneklem sayıları onaya sunulan taslaktakiyle aynıdır.

Kod: [e7e9_protocol.py](../../benchmark/e7e9_protocol.py) (tanımlar), [e7e9_runner.py](../../benchmark/e7e9_runner.py) (yürütme), [e7e9_analysis.py](../../benchmark/e7e9_analysis.py) (analiz), [test_e7e9.py](../../tests/test_e7e9.py) (testler).

## 1. Ortak kurallar

| Konu | Karar |
|---|---|
| Sahneler | E1: 6 görev × 30 tohum (3000 + 100·i + k). E2: 126 arşiv sahnesi. Yeni tohum yok; eşleştirme arşivle aynı sahneler üzerinden yapılır. |
| İzolasyon | Her denemede yeni PyBullet istemcisi |
| Algılama | Dört kamera, yayımlanan 3B kestirici |
| Birincil ölçüt | v1.0.0'daki sıkı ölçüt (`strict_success`), değiştirilmeden |
| İkincil ölçütler | Duvara temas eden deneme sayısı, AST reddi, çalışma hatası, boş plan, token, API gecikmesi |
| Test | Sahne içinde tekrar ortalaması, göreve göre tabakalı kesin işaret değiştirme testi; E2'de komut düzeyi |
| Aralık | Sahneler üzerinden yüzdelik bootstrap, 20.000 çekim, tohum 2026 |
| Çoklu karşılaştırma | Aşağıdaki her aile içinde Holm, iki yönlü α = 0,05 |
| Raporlama | Anlamlı çıkmayan sonuçlar dâhil tümü raporlanır |

### 1.1 Başlangıç geometrisi

[scene_geometry_audit.py](../../benchmark/scene_geometry_audit.py) bütün sahneleri başarı etiketlerini okumadan ölçtü. Fizik adımından önceki yerleştirme konumları ve oturma sonrasındaki başlangıç konumları, gerçek yönelim ve çarpışma şekilleriyle iki ayrı yoldan denetlendi (PyBullet `getClosestPoints` ve ayırıcı eksen testi). 306 sahnenin hepsinde oturmuş konumlar arşivle birebir aynı.

**Kural.** Dört küp, kap ve duvardan herhangi ikisi yerleştirme anında 0,01 mm'den fazla iç içe geçiyorsa sahne geçersizdir. Çakışma sahne üretiminde oluşur: üreteç 600 denemede boş yer bulamazsa son örneği kabul eder. Fizik motoru küpleri yöntem başlamadan ayırır; oturma sonrasında en çok 0,11 mm'lik olağan temas payı kalır, ama küpler 29 mm'ye kadar itilmiş ve yan yana değer durumdadır.

| Deney | Sahne (tohum) | Küp çifti | Yerleştirme derinliği (mm) |
|---|---|---|---:|
| E1 T1 | 3023 | yeşil + sarı | 2,00 |
| E1 T1 | 3029 | kırmızı + sarı | 19,96 |
| E1 T2 | 3100 | kırmızı + sarı | 37,01 |
| E1 T3 | 3212 | yeşil + sarı | 24,64 |
| E1 T4 | 3303 | kırmızı + sarı | 19,55 |
| E1 T4 | 3307 | mavi + sarı | 9,83 |
| E1 T4 | 3308 | kırmızı + sarı | 24,31 |
| E1 T4 | 3313 | mavi + sarı | 28,20 |
| E1 T4 | 3315 | kırmızı + sarı | 0,17 |
| E1 T6 | 3502 | mavi + sarı | 29,80 |
| E2 G2 | 9553 | kırmızı + sarı | 15,50 |
| E2 G3 | 9605 | yeşil + sarı | 36,25 |
| E2 G3 | 9613 | mavi + sarı | 0,90 |
| E2 I1 | 9858 | mavi + sarı | 1,60 |

**Analiz.** Her aile iki kez hesaplanır. Birincil analiz bütün sahneleri kullanır (E1: 180), çünkü arşivle eşleştirme bunu gerektirir. İkinci analiz geçersiz sahneleri çıkarır (E1: 170; E2'nin yapılabilir görülmemiş komutlarında 80 yerine 77). Listeye sonuçlara bakılarak sahne eklenmez veya çıkarılmaz. Sahneler yeniden üretilmez.

**Görev ağırlığı.** 180 sahnede her görevin ağırlığı 30/180'dir. 170 sahnede görev büyüklükleri 28, 29, 29, 25, 30 ve 29 olur; sahne ağırlıklı fark T4'e 25/170 ağırlık verir. Bu yüzden görev başına farkların eşit ağırlıklı ortalaması da aralığıyla birlikte verilir. Test sahne ağırlıklı fark üzerindedir.

### 1.2 Yürütme kuralları

Duvar teması başarıyla birleştirilmez, ayrı raporlanır. Aile dışındaki her karşılaştırma betimleyicidir.

**Başarısız çağrı.** Ağ hatası ve zaman aşımı, istemcideki mevcut yeniden deneme kuralıyla tekrarlanır. E9 istemcisi, barındırılan uç nokta için en çok 6 kez dener (E7 ve E8'de v1.0.0'daki gibi 3). Model bir yanıt döndürdüyse yanıt kötü diye yeniden istenmez; tek istisna v1.0.0'daki donmuş davranıştır: metni tamamen boş gelen plan yanıtı en çok dört kez daha istenir ve her çağrı kaydedilir. AST reddi, boş plan ve çalışma hatası başarısız deneme sayılır. Yeniden denemelere karşın yanıt alınamayan deneme eksik kaydedilir ve aynı ayarlarla bir kez daha koşulur; yine eksik kalırsa başarısız sayılır ve sayısı bildirilir. Yönlendirici çağrısı yanıtsız kalırsa o hücre kaydedilmeden koşu durur ve aynı komutla kaldığı hücreden sürdürülür; böyle her olay raporlanır.

**Durdurma.** Koşu yalnızca şu durumlarda durur: maliyet sınırına ulaşılması, model kimliğinin veya E9 sağlayıcısının beklenenden farklı dönmesi, sahne ön koşulunun bozulması veya istem denetiminin hata vermesi. Ara sonuçlara bakılarak durdurma ya da uzatma yapılmaz. Yarım kalan koşu eksik olarak raporlanır.

**Kayıt.** Sonuçlar ve bütçe defteri `benchmark/results/e7e9/` altında tutulur. v1.0.0 kayıtlarına yazılmaz. Aynı hücrenin iki süreçte koşulmaması için her deney tek süreçten başlatılır.

## 2. E7: nötr az-örnekli istem

**Soru.** Görev geometrisi içermeyen sözdizimi örnekleri, örneksiz doğrudan üretime göre başarıyı değiştirir mi?

**Neden.** Kontrol D'nin örnekleri T1, T2, T4 ve T6 ile örtüşür ve referansından farklı bir geçiş ayarı kullanmaz, ancak el kitabından farklı bir geçiş ayarıyla koşulmuştur. E7 bu iki sorunu birlikte giderir.

**Koşul.** `neutral_fewshot_lift_01`: doğrudan üretim, `auto_safe_lift` AÇIK, dört örnek. Örnekler küpü kaydırma, verilen bir noktaya taşıma ve kaldırıp geri koyma işlemleridir. İstif, sıra, çapraz, kap veya duvar örneği yoktur; reçetelerdeki 0,062, 0,075 ve 0,032 değerleri geçmez. İstem SHA-256 ön eki `fd4eb0e4c7b421ee`.

**Örneklem.** 180 sahne × 3 tekrar = 540 deneme.

**Aile (m = 2).**
1. Nötr örnekler − `four_cameras_lift_01`. H0: fark 0.
2. Kontrol C − nötr örnekler. H0: fark 0.

İki referans da arşivden gelir ve farklı tarihte koşulmuştur. Model sunucuda değişmişse fark buna bağlı olabilir. İsteğe bağlı kayma denetimi, `four_cameras_lift_01` koşulunu bugünkü modelle bir kez yineler (180 deneme); bu denetim betimleyicidir.

### 2.1 Üç istem denetiminin bilgi ve yürütme koşulları

| | Kontrol C (el kitabı) | Kontrol D (eski örnekler) | E7 (nötr örnekler) |
|---|---|---|---|
| Biçim | Metin reçeteler | Dört kod örneği | Dört kod örneği |
| Görev geometrisi | Beş reçete, bütün ölçüler | T1, T2, T4 ve T6'ya benzeyen örnekler; 0,075 ve 0,062 aralıkları; kapta tek merkez noktası | Yok |
| Uygulama sözdizimi | Yalnızca ifadeler | Var | Var |
| Görev yönlendirmesi | Yok | Yok | Yok |
| `auto_safe_lift` | AÇIK | KAPALI | AÇIK |
| Eşleşen referans | `four_cameras_lift_01` | `four_cameras_00` | `four_cameras_lift_01` |

Kontrol C ile E7 yürütmede eştir; fark yalnızca istem içeriğindedir. Kontrol D ile E7 arasında hem içerik hem geçiş ayarı değişir, bu yüzden doğrudan karşılaştırılmaz ve bir aileye alınmaz. E7 de biçim ile içeriği ayıramaz: C metin, E7 kod örneğidir. Dolayısıyla C − E7 farkı "geometrik reçete içeren metin" ile "geometri içermeyen örnekler" arasındaki farktır.

**İstem eşliği.** Analiz, yeni istemin arşivdeki aynı sahne istemine beklenen tek değişiklikle eşit olduğunu her deneme için denetler (E7: örnek bloğu eklenir; E8: ifade silinir; E9: değişiklik yok).

## 3. E8: T6 isteminde tek değişiklik

**Soru.** T6'daki +38,89 yp'lik istem etkisi kısıtlayıcı ifadenin silinmesinden mi, eklenen duvar önerisinden mi gelir?

**Değişiklik.** Yalnızca şu metin silinir: `" directly without intermediate lower Z moves"`. İstemci, ifadeyi tam bir kez içermeyen istemi göndermez.

**Örneklem.** T6, 30 sahne × 3 tekrar, görev paketi AÇIK, `auto_safe_lift` KAPALI = 90 deneme.

**Aile (m = 2).**
1. İfade silinmiş − ilk istem: silmenin etkisi.
2. Alternatif istem − ifade silinmiş: ifade silindikten sonra eklenen "duvarın üstüne kaldır" önerisinin etkisi. Alternatif istem bu değişiklikte parantezli cümlenin geri kalanını da yeniden yazmıştır; fark o yeniden yazımı da içerir.

İki fark toplanınca arşivdeki +38,89 puanı verir. Hangisi baskın çıkarsa çıksın makaledeki yorum ona göre yazılır.

`auto_safe_lift` AÇIK sürüm (90 deneme) isteğe bağlıdır ve betimleyicidir. Bu koşulda ilk istem zaten %97,8 başarı verdiğinden ölçülebilecek fark küçüktür.

## 4. E9: ikinci model ailesi

**Soru.** Koşulların sıralaması başka bir model ailesinde korunur mu?

**Model.** `qwen/qwen3.8-27b`, ağırlık sürümü `37561816e66b5b9153b1b64c10968c18c1e6f4a0`, Apache-2.0. Açık ağırlıklı olduğu, farklı bir aileden geldiği ve sabit bir sağlayıcıda bf16 ile sunulduğu için seçildi. Seçim yapılırken bu çalışmanın görevlerinde denenmedi. Aynı model daha önce yalnızca arşivlenmiş görsel değerlendirici denetiminde kullanılmıştı.

**Ayarlar.** OpenRouter, sağlayıcı Crusoe, yedek sağlayıcı kapalı, bf16, sıcaklık 0, tohum 2026, düşünme kapalı. Barındırılan uç noktada motor sürümü ve sohbet şablonu bizim denetimimizde değildir; yanıttaki bilgiler kaydedilir ve bu sınır makalede belirtilir.

**Örneklem.** Tek tekrar, 1.278 deneme:
- E1: `four_cameras_00`, `four_cameras_lift_01`, Kontrol C, Kontrol D, hibrit; her biri 180.
- E2: doğrudan üretim, Kontrol C, hibrit; her biri 126.

**E1 ailesi (m = 4).** C − (0,1); D − (0,0); hibrit − (0,1); hibrit − C.
**E2 ailesi (m = 3).** C − hibrit; C − doğrudan; hibrit − doğrudan; test komut düzeyindedir.

### 4.1 Soruların analizle eşleşmesi

| Soru | Ölçüm | Tür |
|---|---|---|
| Geometrik bilginin etkisi korunuyor mu? | E1: C − (0,1) ve hibrit − (0,1) | Aile içi test |
| Kontrol C'nin başarısı model ailesine mi bağlı? | Aynı fark iki modelde yan yana, aralıklarıyla | Betimleyici; modeller arası test yok |
| Örneklerin etkisi değişiyor mu? | E1: D − (0,0) | Aile içi test |
| Yönlendirme doğruluğu ile yürütme başarısı ayrışıyor mu? | E1 ve E2'de doğru yönlendirilen ve yanlış yönlendirilen denemelerin başarısı | Betimleyici |
| Bilinen görevlerde token tasarrufu korunuyor mu? | Hibridin deneme başına tokeni, aynı modeldeki C ve (0,1)'e oranla | Betimleyici, model içi |

E9 ikincil bir doğrulamadır; ana iddialar `gpt-6-luna` verisine dayanır. Qwen başarısız olursa model, istem, sağlayıcı veya ayar değiştirilmez; sonuç olduğu gibi raporlanır.

Modeller arasında mutlak başarı veya token karşılaştırması yapılmaz. Token tasarrufu model içinde oran olarak verilir. Biçim ve AST hataları ayrı tabloda gösterilir. Tek tekrar olduğundan küçük farklar saptanamayabilir; anlamlı olmayan bir sonuç eşdeğerlik diye yorumlanmaz.

## 5. Maliyet

Tahminler arşivlenen token sayılarından hesaplandı (`python benchmark/e7e9_protocol.py`). Qwen için farklı belirteçleyici payı olarak %30 eklendi. Fiyatlar 2026-12-18'de kontrol edildi; Crusoe uç noktası `seed` ve `reasoning_effort` parametrelerini destekliyor.

| Deney | Deneme | Çağrı | Girdi / çıktı token | Tahmin | Üst sınır |
|---|---:|---:|---|---:|---:|
| E7 | 540 | 540 | 549 bin / 270 bin | 0,19 $ | 0,50 $ (kayma denetimiyle) |
| E7 kayma denetimi, isteğe bağlı | 180 | 180 | – | 0,06 $ | E7 sınırı içinde |
| E8, geçiş KAPALI | 90 | 90 | – | 0,02 $ | 0,10 $ (AÇIK ile) |
| E8, geçiş AÇIK, isteğe bağlı | 90 | 90 | – | 0,02 $ | E8 sınırı içinde |
| E9 | 1.278 | 1.386 | 1,39 M / 0,22 M | 0,79 $ | 3,00 $ |

Düşünme kapatılamazsa E9 tahmini 1,59 $ olur; bu da sınırın altındadır.

Onaylanan mutlak üst sınır 3,60 $'dır: E7 0,50 + E8 0,10 + E9 3,00. Pilotlar aynı defterlerden düşer. Her çağrıdan önce en yüksek olası maliyet ayrılır; ayrılan tutar sınırı aşacaksa çağrı yapılmaz. Defter, önbellek indirimini saymadan standart fiyatla tutulur. OpenRouter'ın bildirdiği gerçek ücret ayrıca kaydedilir. Yanıtsız kalan denemelerin ücretlendirilmiş olma olasılığı için üst sınır hesaplanıp raporlanır.

| Paket | İçerik | Tahmin | Üst sınır | Koşu süresi |
|---|---|---:|---:|---|
| A | Yalnızca ücretsiz analizler (yapıldı) | 0 $ | 0 $ | – |
| B | A + E7 + E8, isteğe bağlılar dâhil | 0,30 $ | 0,60 $ | yaklaşık 25 dk |
| C | B + E9 | 1,09 $ | 3,60 $ | yaklaşık 1 saat |

Süreler arşivdeki deneme başına 8–12 saniyeden, 6 işçiyle hesaplandı; API hız sınırları süreyi uzatabilir. Simülasyon yerel işlemcide çalışır. GPU gerekmez: 27 milyar parametreli model yerel 4 GB ekran kartına sığmadığı için barındırılan uç nokta kullanılır.

Gerekenler: E7 ve E8 için OpenAI anahtarı, E9 için `OPENROUTER_API_KEY`.

## 6. Yürütme sırası

1. Protokol, kod, testler ve sahne denetimi commit edilip gönderilir.
2. Her deneyden önce ana veriden ayrı tohumlarda küçük bir pilot koşulur (`--pilot 1`). Pilot yalnızca bağlantıyı, model ve sağlayıcı kimliğini, düşünme ayarını, maliyet kaydını ve kayıt biçimini denetler; sonuçlara katılmaz. Pilot bir kod hatası gösterirse düzeltme yeni bir commit olur ve burada belirtilir; istemler, koşullar ve analiz değişmez.
3. E7, E7 kayma denetimi, E8, E8 geçiş AÇIK, E9 E1, E9 E2 sırasıyla koşulur.
4. `e7e9_analysis.py` değiştirilmeden çalıştırılır.
5. Sonuçlar yönü ne olursa olsun makaleye girer.

## 7. Tam istemler

E7'nin istem eki aşağıdadır. SHA-256 değeri `fd4eb0e4c7b421eead7c51fdd4e58d047e826a655ab5c7475ef33634e5d67a8f`. Ortak kullanıcı istemine Kontrol D'nin örnekleriyle aynı yerden eklenir.

```text
FEW-SHOT PYTHON EXAMPLES (showing primitive API patterns; adapt to the actual user command and workspace objects):
# Example 1: Shift object_a 4 cm toward the robot base
pa = get_object_position("object_a")
grasp("object_a")
move_to([pa[0] - 0.040, pa[1], pa[2]])
release()
home()

# Example 2: Carry object_b to a given free table coordinate
grasp("object_b")
move_to([0.120, -0.180, 0.460])
release()
home()

# Example 3: Pick up object_c, raise it, and put it back where it was
pc = get_object_position("object_c")
grasp("object_c")
move_to([pc[0], pc[1], pc[2] + 0.120])
move_to([pc[0], pc[1], pc[2]])
release()
home()

# Example 4: Shift object_d 3 cm to the left, then object_e 3 cm to the right
pd = get_object_position("object_d")
pe = get_object_position("object_e")
grasp("object_d")
move_to([pd[0], pd[1] + 0.030, pd[2]])
release()
grasp("object_e")
move_to([pe[0], pe[1] - 0.030, pe[2]])
release()
home()
```

E8, yayımlanan T6 isteminden yalnızca 3. bölümdeki ifadeyi siler. E9, E1 ve E2'de kullanılan istemleri değiştirmeden gönderir. Yayımlanan istemlerin tam metni makalenin Ek C'sindedir; SHA-256 ön ekleri: yönlendirici `59099524f18f4532`, Kontrol C `292841c1254ae11a`, Kontrol D `d816ffe3534e3242`.
