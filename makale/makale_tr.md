# RoboTeach: Simülasyonda Robotik Manipülasyon için Göreve Özgü Geri Bildirimli Kalibrasyon

**Muhammed Emin Çelik, Barış Kaya, Mahmut Öztürk ve İsmail İşeri\***

Bilgisayar Mühendisliği Bölümü, Ondokuz Mayıs Üniversitesi, Samsun, Türkiye  
E-posta: `muhammedemin.celik@omu.edu.tr`, `baris.kaya@omu.edu.tr`, `mahmut.ozturk@omu.edu.tr`, `ismail.iseri@omu.edu.tr` (*Sorumlu Yazar)

## Öz

RoboTeach, deneme sonu geri bildirimiyle her görev ailesinin hareket ayarlarını ve uygulama kurallarını günceller. PyBullet’ta 240 Hz’de çalışan bir Franka Emika Panda modeliyle altı masaüstü görevini sınadık. RoboTeach 180 denemenin 157’sini (%87,22), aynı dört kameralı algılamayı kullanan open-loop baseline ise 106’sını (%58,89) tamamladı. Fizik ve sensör ayarları birlikte değiştirildiğinde oranlar %81,67 ve %54,44 oldu. Görev ayrıştırıcısı İngilizce ve Türkçe 180 komutun tamamını doğru eşledi. Anahtar sözcük baseline’ı 76/180 doğru eşleme yaptı. Ayrı testte kayıtlı ayarlarla 154/180, varsayılanlarla 159/180 başarı elde edildi (eşleştirilmiş p = 0,332). Tam sistem simülasyonda daha başarılıydı. Ayrı test, kayıtlı kalibrasyon ayarlarının ek yararını göstermedi.

**Anahtar Kelimeler:** Robotik manipülasyon, Geri bildirimli kalibrasyon, Görev ontolojisi, Çok bakışlı 3B algılama, Görsel-dil hakemleri

## 1. Giriş

Doğal dil komutlarını kısmi görsel gözlemlenebilirlik ve sürtünmeli temas kısıtları altında güvenilir fiziksel yörüngelere dönüştürmek, masaüstü manipülasyonun temel açık problemlerinden biridir [1], [2]. Klasik bütünleşik görev ve hareket planlama (TAMP) yaklaşımları, tam nesne modelleri ve el ile tanımlanmış alan yüklemleri mevcut olduğunda geometrik yapılabilirlik garantisi sunar [3]; ancak serbest biçimli kullanıcı komutlarının gürültülü sahne gözlemlerine anlık eşlenmesi gerektiğinde esnekliğini yitirir. Ön eğitimli dil ve çok kipli modeller; eylem yatkınlık (*affordance*) puanlaması [4], Code-as-Policies kod sentezi [5], [6], üç boyutlu değer haritaları [7] ve OpenVLA [8], Octo [9] ile akış-eşlemeli $\pi_0$ [10] gibi uçtan uca görsel-dil-eylem (VLA) politikalarıyla manuel kural yazma yükünü azaltmıştır.

Güçlü semantik esnekliğe karşın, eğitim-dışı (*training-free*) dil tabanlı manipülatörler yapay kavrama bağları ve nesne ışınlama kaldırıldığında üç yapısal fiziksel arızayla karşılaşır. İlk olarak *open-loop* kod politikaları, yalnızca üst yüzeyi ölçen ve istif örtülmesi altında derinliği bozulan tekil tepe derinlik geri-projeksiyonuna güvenirken alçak varsayılan geçiş irtifalarıyla engellere veya kurulu kulelere çarpmaktadır. İkinci olarak, içsel monolog [11], deneyim özetleme [12], sözel pekiştirme [13] ve yinelemeli öz-iyileştirme [14] gibi *closed-loop* dilsel düzeltme şemaları, *prompt* penceresine yapılandırılmamış düz metin uyarıları eklemekte; uzun bağlamda dikkat dağılması (*lost-in-the-middle*) [15] nedeniyle sürekli hareket parametrelerini kalibre etmeden uzamsal aritmetiği bozmaktadır. Üçüncü olarak, kalibrasyon notlarının modelin serbestçe icat ettiği fonksiyon adları altında saklanması, eş anlamlı komutlarda anında önbellek ıskasına yol açmaktadır.

Nöro-sembolik ve ajantik robotik mimariler, nöral dil esnekliğini yapılandırılmış sembolik durum temsilleriyle birleştirerek bu boşlukları kapatmayı hedefler [16]–[18]. Bu çalışmada RoboTeach, yeni bir temel model olarak değil, temas açısından zengin masaüstü manipülasyon için eğitim-dışı ve simülasyon tabanlı bir mühendislik sentezi olarak konumlandırılmaktadır. Yalnızca 240 Hz PyBullet simülasyonunda 7 serbestlik dereceli (7-DOF) Franka Emika Panda kolu üzerinde değerlendirilen RoboTeach; deterministik iki dilli uzamsal ontolojiyi, kalibre edilmiş dört bakışlı 3B algılamayı, soyut sözdizimi ağacı (AST) güvenlik kalkanını, otomatik güvenli-Z geçişli minimum-sarsıntılı PD eklem kontrolünü ve çapraz-aile görsel-dil hakemi (`gpt-4.1`) tarafından yönlendirilen çift kanallı kalibrasyon belleğini bir araya getirir. Eşleştirilmiş kıyaslamalarda tam sistem %87,22 başarıya (157/180) ulaşarak aynı dört bakışlı algılayıcıyı kullanan adil *open-loop* Code-as-Policies *baseline*'ını (%58,89; +28,33 yüzde puan, p = 2,24e-10) ve eşit bütçeli anahtar eşli sözel geri bildirim kontrolünü (%39,44, p = 2,73e-20) geride bırakmakta; birleşik fizik ve sensör alan rastgeleleştirmesinde %81,67 başarıyı korumaktadır (p = 1,38e-9). Ayrıca 360 koşumlu eşit bütçeli kontrol deneyi, kanonik ontoloji yönlendirmesi, alt-hedef *checkpoint* ayrıştırması, dört bakışlı geometri ve otomatik güvenli-Z kaldırma etkinleştirildikten sonra deneme sonu kayıtlı belleğin varsayılan önseller üzerinde ek kazanç sağlamadığını ortaya koyarak (154/180 vs. 159/180, -2,78 yp, p = 0,332) yapılandırılmış algılama, *checkpoint* ayrıştırma ve korumalı yürütmeyi baskın başarı etkenleri olarak ayırt etmekte ve VLM hakemlerinde hız ile yanlış-onay ödünleşimini (p = 0,002) nicel olarak belgelemektedir.

## 2. İlgili Çalışmalar

### 2.1. Görev ve Hareket Planlama, Kod-Politika Sentezi ve Genelci Politikalar

Hiyerarşik TAMP çözücüleri ayrık sembolik operatörleri sürekli geometrik örnekleyicilerle birleştirir [19], [20], ancak klasik hatlar uzman tarafından kodlanmış PDDL tanımları gerektirir. Text2Motion [21] ve TidyBot [22] büyük dil modellerinin doğal dilden yapılabilir planlar ve uzamsal tercihler üretebileceğini göstermiş; ReKep [23] ise VLM tarafından üretilen ilişkisel anahtar nokta kısıtlarını sürekli $\mathrm{SE}(3)$ yörüngeleri üzerinde eniyilemiştir. Paralel genelci çok kipli politikalar—PaLM-E [24] ve RT-2'den [25] veri verimli TinyVLA [26], akış tabanlı $\pi_0$ [10] ve hızlı ince ayarlı OpenVLA-OFT'ye [27] kadar—büyük gerçek dünya gösterim veri kümelerinden *closed-loop* görsel-motor eşlemeler öğrenir. Gösterim yörüngeleri gerektiren ince ayarlı VLA politikalarının aksine RoboTeach, kalibre RGB-D geometrisi ve deterministik görev aileleri üzerinde eğitim-dışı çalışarak Code-as-Policies [5] ve ProgPrompt [6] paradigmalarını AST yürütme korumaları, sürtünmeli temas fiziği ve görev anahtarlı kalibrasyon belleğiyle genişletir.

### 2.2. Çok Bakışlı 3B Algılama, Sürtünmeli Kavrama ve Yörünge Kontrolü

PerAct [28] gibi 3B voksel dönüştürücüleri ve görsel-motor Diffusion Policy [29], temaslı görevlerde uzamsal yapıların ve pürüzsüz eylem dağılımlarının önemini vurgular. Açık-sözlüklü (*open-vocabulary*) ortamlarda görsel-dil özellikleri [30] ve klasik *point cloud* geometrisi [31] göreve özgü eğitim olmadan poz kestirimini mümkün kılsa da tek bakışlı tepe derinlik haritaları yüksek yapıları ve örtülü alt blokları sistematik olarak hatalı kestirir. Güvenilir paralel-çene manipülasyonu ayrıca sürtünme konisi kuvvet kapanımı koşullarının sağlanmasını [32], [33], ivmenin beşinci derece minimum-sarsıntılı profillerle yumuşatılmasını [34] (7-DOF Panda donanımında kararlı taşıma için kritik önem taşır [35]) ve alan rastgeleleştirmesi altında gürbüzlük testlerini [36] gerektirir. RoboTeach, dört bakışlı ışın-telafili konumlandırmayı PyBullet koni sürtünmesi içindeki beşinci derece PD takibi ve çift taraflı parmak teması doğrulamasının doğrudan önüne yerleştirir.

### 2.3. Görsel-Dil Hakemleri, Deneyim Kalibrasyonu ve Değerlendirici Denetimi

Voyager [37], Eureka [38] ve sıfır-örnekli VLM ödül eleştirmenleri [39] gibi ajantik döngüler çevresel sonuçları kullanarak robot kodunu veya ödülleri yinelemeli olarak günceller. Yakın dönemde AHA [40] manipülasyon arıza modlarını yerelleştiren bir VLM hakemi geliştirmiş, ReflectVLM [41] çok aşamalı yansıtmalı planlama için görsel öngörü kullanmış ve Zhao vd. [18] artımlı beceri keşfi için LLM görev önerileriyle VLM doğrulamasını birleştirmiştir. Bununla birlikte *LLM-as-a-judge* çalışmaları [42], aynı model ailesi içinde öz-değerlendirme yapmanın veya kalibresiz metinsel eleştirilere güvenmenin sistematik hataları gizleyebileceği konusunda uyarmaktadır. Doğrulanmamış hakem puanlarına dayanmak yerine çapraz-aile (`gpt-4.1`) ve aynı-aile (`gpt-6-luna`) eleştirmenlerini yalıtılmış *ground-truth oracle* karşısında Cohen'in $\kappa$ katsayısı [43] ve Landis–Koch uyum bantlarıyla [44] denetleyerek hem yanlış-onay farklarını hem de çıkarım gecikmesi ödünleşimlerini ortaya koyuyoruz.

## 3. Sistem Akışı

Şekil 1, hareket kontrolünü, görevin yürütülmesini ve kalibrasyonu gösterir. Eklem kontrolü 240 Hz’de çalışır. Blokların yerini değiştirme görevinde üst blok taşındıktan sonra yeni RGB-D ölçümleri alınır. Deneme sonunda bir VLM hata türünü belirleyebilir ve sonraki deneme için hareket ayarlarını ve kuralları güncelleyebilir. Simülatör etiketleri yalnızca değerlendirmede kullanılır.

![Şekil 1. RoboTeach’te hareket kontrolü, görev yürütme ve kalibrasyon.](figures/system_timescales_tr.svg)

Sabit-bağ kısıtları olmadan yürütülen ön temas-zengin tanı denemeleri altı yinelenen nedensel arıza sınıfını (F1–F6) ortaya koymuştur; bu sınıflar *ground-truth oracle* ölçütleri ve görev ailesi kalibrasyon eşlemeleriyle birlikte Tablo 1'de özetlenmektedir. Yapılandırılmamış sözel günlüklerden farklı olarak, güncellemeleri kanonik görev ailesi ve arıza koduyla anahtarlamak aktif kural tamponunu en fazla yedi yuvayla (altı fiziksel arıza sınıfı artı yürütme sözdizimi) sınırlandırırken teşhis edilen hataları doğrudan sürekli hareket parametrelerine çevirir.

**Tablo 1.** Sürtünmeli Temas Altında Altı Sınıflı Nedensel Arıza Taksonomisi, Oracle Ölçütleri ve Görev Ailesi Kalibrasyon Eşlemeleri

| Kod | Arıza Modu | Fiziksel veya Algısal Neden | Ground-Truth Oracle Ölçütü | Kalibrasyon Belleği Güncellemesi |
| :--: | :-- | :-- | :-- | :-- |
| **F1** | Topolojik Sıra Hatası | Taban küpü gereksiz kavrama veya ters taban-tavan sırası | Gerçekleşen düşey sıranın hedef kuleyi bozması | Sıralı hedef demeti ve taban bloğu sabit tutma aksiyomu |
| **F2** | Düzlemsel XY Sapması | Çaprazda tek eksenli kayma veya düzensiz sıra aralığı | \|Δx\| < 30 mm veya \|Δy\| < 30 mm, ya da kayma > 38 mm | Sıra aralığı 62 mm ve çift eksenli önsel (±62 mm) |
| **F3** | Düşey Darbe Devrilmesi | Yüksek bırakma payının (75 mm) sekme yaratması | Bırakma sonrası üst küpün masaya devrilmesi | Bırakma payı 0,075 → 0,052 m ve yumuşak alçalma kuralı |
| **F4** | Süpürme Hacmi Çarpışması | Alçak yatay geçişin (0,56 m) duvara/kuleye çarpması | Taşınan yükün veya bileğin duvarı/bloğu devirmesi | Güvenli geçiş önselini 0,56 → 0,68 m'ye yükseltme |
| **F5** | Kap Kenarı ve Yığılma | Çoklu küplerin kutunun aynı orta noktasına bırakılması | Küpün 70 mm duvar kenarından sekip 13,8 cm dışına düşmesi | Ayrık iç alt-yuvalar (±32 mm, z = 0,525 m) |
| **F6** | Örtülme ve Bayat Poz | Tepe kamerası körlüğü veya sök-tak öncesi eski koordinat | Alt küpü ıskalama veya takasta boş çene kapanışı | Dört bakışlı ışın telafili konumlandırma ve T5 yeniden algılama |

## 4. Yöntem ve Uygulama Ayrıntıları

### 4.1. Simülasyon Fiziği ve Kanonik Görev Kümesi

Tüm deneyler PyBullet içinde sabit $\Delta t = 1/240$ s adımında standart yerçekimi ($g = -9,81$ m/s²), 180 çözücü yinelemesi, etkin koni sürtünmesi (`enableConeFriction = 1`) ve `contactBreakingThreshold` = 0,001 m ile, yapay sabit-bağ veya poz ışınlaması olmaksızın yürütülür. 7-DOF Franka Emika Panda tabanı 1,10 × 1,10 m masa üstünün ($z_{\text{top}} = 0,42$ m, yanal sürtünme $\mu = 1,2$, esneklik 0,0) gerisinde [-0,40, 0,0, 0,42] m konumuna sabitlenir. Dört adet 50 mm kübik blok (0,12 kg, kırmızı, mavi, yeşil, sarı; $\mu = 1,6$, dönme sürtünmesi 0,15, yuvarlanma sürtünmesi 0,01, doğrusal sönümleme 0,15, açısal sönümleme 0,20) $x \in [0,06, 0,22]$ m ve $y \in [-0,24, 0,08]$ m bölgesinde çarpışmasız başlangıç pozlarında oluşturulur (T6 görevinde duvar iki tarafı $y \in [-0,23, -0,068]$ m ve $[0,066, 0,110]$ m olarak ayırır). T4 görevi beş parçalı içi boş bir kap ekler (`brown_box` merkezi [0,25, 0,23, 0,425] m, 17 × 17 cm dış ayak izi, 13,8 × 13,8 cm iç oyuk ve ±6,8 cm kullanılabilir yarı genişlik, $z = 0,490$ m yüksekliğine çıkan 70 mm duvarlar, $\mu = 1,2$). T6 görevi ise başlangıç ve hedef bölgeleri arasına sert bir engel duvarı (`obstacle_wall` [0,16, 0,0, 0,475] m, 22 × 2,8 × 11 cm, üst kot $z = 0,53$ m) yerleştirir. Şekil 2 çalışma alanı donanımlarını, istif örtülmesi kamera bakışlarını, temaslı manipülasyon görevlerini, küp dışı test nesnelerini ve üç bakışlı VLM hakem şeridini içeren canlı PyBullet RGB görüntülerini sunmaktadır. Şekil 2, simülasyon ortamını ve örnek denemeleri gösterir.

![Şekil 2. PyBullet görüntüleri. Çalışma alanı (a), örtülmenin kamera görünümleri (b), istifleme (c), kaba yerleştirme (d), engel üzerinden geçiş (e), ek nesne şekilleri ve VLM girdileri (f).](figures/simulation_environment_tr.png)

Yalıtılmış *ground-truth oracle* deneme sonunda gerçek rijit cisim pozlarını denetler ve herhangi bir masa düşüşünü ($z < 0,36$ m veya $|x|, |y| > 0,58$ m) anında başarısızlık sayar. Dikkat çekici biçimde `T1_STACK_ORDERED`, `T5_UNSTACK_SWAP` ve `T6_OBSTACLE_CLEARANCE` birebir aynı bitiş istif geometrisi ölçütlerini paylaşır (taban $z \le 0,475$ m, düşey adım $dz \ge 0,036$ m, düzlemsel hizalama ≤ 32 mm, eğim ≤ 0,35 rad); yani T6, ara yörünge boyunca engel çarpışmasız geçişi ayrıca puanlamak yerine son istif kararlılığını doğrular. `T2_ALIGN_ROW` eş doğrusal boşlukları [46, 95] mm ve çapraz eksen yayılımını ≤ 32 mm içinde denetlerken `T3_DIAGONAL_PAIR` çift eksenli ötelemeleri $dx, dy \in [35, 115]$ mm, `T4_PLACE_INSIDE` ise $z \in [0,425, 0,515]$ m aralığında $|dx|, |dy| \le 68$ mm koşulunu sınar.

### 4.2. Kanonik Uzamsal Görev Ontolojisi ve Checkpoint Temellendirmesi

Komutlar farklı Türkçe veya İngilizce ifadelerle geldiğinde ortaya çıkan önbellek parçalanmasını gidermek için deterministik iki dilli ayrıştırıcı her komutu altı kanonik aileden birine (`STACK_ORDERED`, `ALIGN_ROW`, `DIAGONAL_PAIR`, `PLACE_INSIDE`, `UNSTACK_SWAP`, `OBSTACLE_CLEARANCE`) sıralı nesne listesi, ilişkisel çiftler, kap kimliği, başlangıç istif önkoşulu ve engel bayrağıyla birlikte eşler. Sentez sırasında planlayıcı (`planner/progprompt.py`), bu ayrıştırılmış `task_spec` yapısını varsayılan veya kalibre önsellerin yanı sıra yapılandırılmış bir sembolik temellendirme bloğu olarak doğrudan *prompt* içine enjekte eder. `UNSTACK_SWAP` etkin bir önkoşul istifi içerdiğinde (`blue_cube` başlangıçta `red_cube` üzerinde iken hedef maviyi kırmızının üstüne koymaksa), ontoloji yürütmeyi iki sıralı alt-hedef *checkpoint* adımına böler ($g_1$ maviyi boş alana indirir, $g_2$ ise güncel blok koordinatları yeniden algılandıktan sonra maviyi kırmızı üzerine istifler).

### 4.3. Çok Bakışlı 3B Point Cloud Algılama ve Yanal Bakış Işını Geometrisi

Çalışma alanı dört kalibre 640 × 480 RGB-D kamera (FOV = 60°, near = 0,1 m, far = 3,0 m, PyBullet TinyRenderer) tarafından gözlemlenir: [0,16, 0,0, 1,15] m konumunda bir tepe kamerası ve üç yanal izometrik kamera (`front_isometric` [0,68, -0,48, 0,86] m, `side_isometric` [0,16, 0,78, 0,86] m ve `opposite_isometric` [0,68, 0,48, 0,84] m). Şekil 3 bu çok bakışlı çalışma alanı düzenini, kesin donanım boyutlarını ve istif örtülmesi altındaki yanal bakış ışını geometrisini görselleştirmektedir.

![Şekil 3. Kamera ve çalışma alanı düzeni (a), örtülü bloğun yan görünümden konumlandırılması (b).](figures/workspace_multiview_geometry_tr.svg)

Kamera $c$ içindeki her bölümlenmiş nesne pikseli $(u, v)$ ve derinlik $d$ için 3B dünya noktaları Eşitlik (1)'deki kalibre iğne deliği geri-projeksiyonuyla hesaplanır:

$$\mathbf{p}_w(u, v) = T_{w \leftarrow c} \begin{bmatrix} d\, K^{-1} [u,\, v,\, 1]^\top \\ 1 \end{bmatrix} \tag{1}$$

Renk bölümlemesi nesneye özgü RGB eşikleri ve kanal baskınlık oranları uygular; bunu çalışma hacmi sınır filtrelemesi ve nokta medyanı etrafında 88. yüzdelik radyal budama izler. En az 24 tepe noktası kaldığında konumlayıcı düzlemsel $(x, y)$ koordinatlarını tepe medyanından tahmin eder ve üst yüzey kotunu 85. yüzdelikten çıkarır ($z_{\text{cube}} = \max(0,445, z_{\text{top}} - 0,025)$ m). Tepe görünümünde 24'ten az nokta görüldüğünde—örneğin istif altındaki gizlenmiş bir küpte—her görünür yanal izometrik kamera sensöre dönük yan yüzeyleri görür. Kameradan $v$ yüzey nokta medyanına $\operatorname{med}(\mathbf{P}_{xy}^{(v)})$ doğru yatay birim vektör $\mathbf{u}_{xy}^{(v)}$ ve nesne yarı genişliği $r = 25$ mm olmak üzere, her yanal bakış Eşitlik (2) üzerinden hacimsel merkezi kestirir ve geçerli bakışlar koordinat bazında medyan ile birleştirilir:

$$\hat{\mathbf{p}}_{xy}^{(v)} = \operatorname{med}(\mathbf{P}_{xy}^{(v)}) + 0.82\, r\, \mathbf{u}_{xy}^{(v)}, \quad \hat{p}_z^{(v)} = \operatorname{clip}(\operatorname{med}(\mathbf{P}_z^{(v)}),\, 0.445,\, 0.78) \tag{2}$$

### 4.4. AST Güvenlik Kalkanı, Güvenli-Z Geçişi ve 240 Hz PD Kontrolü

Algılanan koordinatlar, kanonik görev temellendirmesi, etkin hareket önselleri ve kalibrasyon kurallarıyla koşullandırılan `gpt-6-luna` (`reasoning_effort = "low"`, `max_completion_tokens` = 1200 + 250 × attempt) bir Python politika betiği üretir. Statik AST doğrulayıcısı yürütmeyi beş atomik manipülasyon ilkel komutuyla (`pick_cube`, `move_to`, `release`, `move_relative`, `go_home`), `round`/`max`/`min` ve aritmetik işlemlerle sınırlandırarak döngüleri, içe aktarmaları, nitelik erişimlerini veya rastgele yerleşik çağrıları reddeder (`planner/cap.py`).

`RobotSkills` içinde (`skills/primitives.py`) Kartezyen ara hedefler $[-0,35, 0,40] \times [-0,32, 0,35] \times [0,43, 0,84]$ m çalışma hacmine kıstırılır. Otomatik güvenli yükselme etkinleştirildiğinde (Tam RoboTeach, −Rules, −MultiView) ve yatay ilerleme 35 mm'yi aştığında `move_to`, algılanan engeller arasında $z_{\max} \ge 0,47$ m ile başlatılan Eşitlik (3)'teki güvenli geçiş yüksekliği $z_{\text{safe}}$ değerine yükselen üç segmentli bir köprü uygular:

$$z_{\text{safe}} = \max\!\left(z_{\text{trans}},\, \min\!\left(0.82,\, \max\!\left(0.47,\, z_{\max}\right) + 0.11\right),\, \min\!\left(0.82,\, z_{\text{goal}} + 0.085\right)\right) \tag{3}$$

Hedef eklem vektörleri $\mathbf{q}_{\text{ref}}$ sönümlü PyBullet ters kinematiği ile (600 yineleme, `residualThreshold` = 1e-5) çözülür ve 240 Hz'de Eşitlik (4)'teki beşinci derece minimum-sarsıntılı zaman ölçeklemesi $s(\tau)$ boyunca eklem konum-hız denetimiyle ($K_p = 0,28$, $K_d = 1,05$) [240, 240, 240, 240, 140, 140, 140] N·m kuvvet tavanları altında izlenir:

$$s(\tau) = 10\tau^3 - 15\tau^4 + 6\tau^5, \quad \mathbf{u}(t) = K_p (\mathbf{q}_{\text{ref}}(t) - \mathbf{q}(t)) - K_d \dot{\mathbf{q}}(t) \tag{4}$$

Paralel-çene kavrama, yüksek sürtünmeli elastomerik parmak pedlerini (bağlantılar 9 ve 10, yanal sürtünme $\mu = 3,0$, dönme 0,4, yuvarlanma 0,02, sürtünme çapası etkin) doğrudan ölçülen bir kuvvet sensörü hedefi yerine 75 N komutlanmış motor kuvveti sınırıyla (80 N açma) kapatır ve yatay geçişten önce her iki parmağın aynı cisim üzerinde çift taraflı normal temas kurmasını zorunlu kılar.

### 4.5. Deneme Sonu Değerlendirmesi ve Kayıtlı Görev Ayarları

Bölüm sonunda `gpt-4.1` (`temperature` = 0,0, `max_tokens` = 300), algılanan nesne koordinatları ve sahne sınırlarıyla eşleştirilmiş 768 × 192 boyutlu üç bakışlı RGB şeridini (`front_isometric`, `top`, `side_isometric`, JPEG kalite 85) denetler. Groq üzerinde barındırılan `qwen/qwen3.8-27b` uç noktasında yapılan ön yoklamalar günlük 200 bin *token* kotasını hızla tükettiği için tüm canlı koşumlar `gpt-6-luna` / `gpt-4.1` çiftiyle yürütülmüştür. Yanıt ayrıştırıcısı (`evaluation/vlm_scorer.py`) olumsuz ifadeleri (`"not true"`, `"false"`, `"no"`) deterministik olarak başarısızlığa eşleyecek ve eksik `VISUAL_SUCCESS` *token*'larında sessiz varsayılan onay yerine `parse_error = True` (`evaluation_error = True`) üretecek şekilde sertleştirilmiştir.

*Closed-loop* kalibrasyon sırasında ($5000 + 100j + k$ tohumlarında en fazla 5 yineleme; art arda iki VLM onayı ve $\text{score} \ge 0,8$ koşulu), teşhis edilen her arıza (F1–F6) görev ailesi önsellerini (`transit_z`, `release_margin_z`, `row_spacing`, `diagonal_delta`, `grasp_force`, `require_home_relocate`) günceller ve taksonomi koduna göre anahtarlanmış en fazla bir özlü kuralı üzerine yazar (en çok 7 yuva). Kalibrasyona dokunmadan hakem güvenilirliğini denetlemek amacıyla, yalıtılmış *ground-truth oracle* ile $N$ eşleştirilmiş deneme üzerindeki uyum Eşitlik (5)'teki Cohen'in $\kappa$ katsayısıyla ölçülür:

$$\kappa = \frac{p_o - p_e}{1 - p_e}, \quad p_o = \frac{\text{TP} + \text{TN}}{N}, \quad p_e = \frac{(\text{TP}+\text{FP})(\text{TP}+\text{FN}) + (\text{FN}+\text{TN})(\text{FP}+\text{TN})}{N^2} \tag{5}$$

## 5. Deneysel Protokol ve Bulgular

### 5.1. Deney Seed’leri ve Model Çağrıları

Tüm değerlendirme kolları (K1–K4, anahtar eşli sözel kontrol, bileşen çıkarma *ablation*'ları ve alan rastgeleleştirmesi) aynı görülmemiş rastgele tohumlar $3000 + 100j + i$ ($j \in \{0,\dots,5\}$, $i \in \{0,\dots,29\}$; yapılandırma başına 180 koşum) üzerinde eşleştirilmiştir. Sözel ve yapılandırılmış kalibrasyon koşumları ayrık tohumlar ($4000 + 100j + k$ ve $5000 + 100j + k$, $k = 1,\dots,5$) kullanmış ve 1.800 ana değerlendirme sayımından hariç tutulmuştur. Eşleştirilmiş VLM hakem denetimleri $7000 + 100j + \text{ep}$ ($N = 120$), eşit bütçeli kayıtlı bellek karşılaştırması ise yeni görülmemiş tohumlar $90000 + 100j + i$ (360 koşum) üzerinde yürütülmüştür. K1, K2 ve K3 altında her denemede 1 planlayıcı çağrısı (kol başına 180 çağrı) yapılırken K4 altında T5 üzerindeki iki-*checkpoint* sentezi (59 çağrı) ve T4 üzerindeki 1 sözdizimi tekrar denemesi (31 çağrı) toplamda 210 sentez çağrısına ulaşmıştır (T1, T2, T3, T6: 30'ar çağrı). Yeni yürütülen deneysel API harcaması `gpt-6-luna` üzerinde toplam USD 0,068517 olmuş (60 çiftli anahtar testi için USD 0,001084 + anahtar eşli sözel kalibrasyon/değerlendirme 218 çağrısı için USD 0,067433), önceki Codex takip deneylerinin (433 kayıtlı bellek çağrısı için USD 0,0977 ve 341 katı hakem denetimi çağrısı için USD 0,4955) üzerine eklenmiştir.

İstatistiksel belirsizlik; oranlar için %95 Wilson güven aralıkları, kesin iki yönlü eşleştirilmiş McNemar testleri (`evaluation/stats.py`), görev tabakalı eşleştirilmiş *bootstrap* aralıkları ($n_{\text{boot}} = 5.000$, seed = 42) ve aynı sahneyi paylaşan çoklu algılama sorguları için sahne kümeli *bootstrap* aralıkları ($n_{\text{boot}} = 2.000$, seed = 42) ile raporlanmıştır.

### 5.2. Ana Manipülasyon Kıyaslamaları, Anahtar Eşli Sözel Kontrol ve Yakınsama

Şekil 4 sonuçları özetler. Ayrıntılı karşılaştırmalar Tablo 2–5’te verilmiştir.

![Şekil 4. Görev başarısı (a), bileşen çıkarma ve kayıtlı ayarlar (b), konum kestirimi ve komut ayrıştırma (c), model kararları (d).](figures/empirical_summary_tr.svg)

Tablo 2 tüm ana manipülasyon yapılandırmalarındaki görev bazlı ve genel başarı oranlarını sunmaktadır. Sıfır-örnek *open-loop* (K1) %37,78 (68/180) başarıda kalmış, özellikle doğrusal sıra dizilimi (%10,00) ve sıralı kulede (%23,33) zorlanmıştır. Aynı dört bakışlı algılamayı *open-loop* Adil Code-as-Policies *baseline*'ına (K2) vermek genel başarıyı T3 (%86,67) ve T5 (%80,00) kazanımlarıyla %58,89'a (106/180) taşırken devrilme ve kap kenarı sekmesi T1'i %23,33 ve T4'ü %36,67 düzeyinde sınırlamıştır. Serbest biçimli anahtarların 0/6 eşleştiği anahtarsız sözel yansıma (K3, `command_en` üzerinde) K2'nin -5,00 yüzde puan gerisine (%53,89, 97/180; GA [-12,78, +2,78] yp, p = 0,272) düşerken en yüksek çıktı *token* yükünü (89.366) üretmiştir.

**Tablo 2.** Kanonik Görev Aileleri Genelinde Fiziksel Manipülasyon Başarı Oranları (n = 30 Görülmemiş Tohum/Görev; Kesin Eşleştirilmiş McNemar Testleri)

| Görev Ailesi (n = 30/görev) | K1: Sıfır-Örnek | K2: Adil CaP+4V | K3: Sözel (Anahtarsız) | K3-KM: Sözel (Anahtar Eşli) | K4: Tam RoboTeach | DR-K2: DR Adil CaP | DR-K4: DR RoboTeach |
| :-- | :--: | :--: | :--: | :--: | :--: | :--: | :--: |
| **T1** — Sıralı 4'lü Kule | %23,33 (7) | %23,33 (7) | %23,33 (7) | %10,00 (3) | **%70,00 (21)** | %13,33 (4) | **%50,00 (15)** |
| **T2** — Doğrusal Sıra | %10,00 (3) | %30,00 (9) | %23,33 (7) | %13,33 (4) | **%93,33 (28)** | %30,00 (9) | **%93,33 (28)** |
| **T3** — Çapraz Çift | %43,33 (13) | **%86,67 (26)** | %76,67 (23) | %76,67 (23) | %83,33 (25) | **%93,33 (28)** | %83,33 (25) |
| **T4** — Kap İçi Yerleştirme | %33,33 (10) | %36,67 (11) | %33,33 (10) | %23,33 (7) | **%80,00 (24)** | %33,33 (10) | **%76,67 (23)** |
| **T5** — Sök-Tak ve Takas | %30,00 (9) | %80,00 (24) | %73,33 (22) | %23,33 (7) | **%96,67 (29)** | %70,00 (21) | **%96,67 (29)** |
| **T6** — Engel Aşarak İstif | %86,67 (26) | %96,67 (29) | %93,33 (28) | %90,00 (27) | **%100,00 (30)** | %86,67 (26) | **%90,00 (27)** |
| **T4–T6 Alt Kümesi (n = 90)** | %50,00 (45) | %71,11 (64) | %66,67 (60) | %45,56 (41) | **%92,22 (83)** | %63,33 (57) | **%87,78 (79)** |
| **Genel Başarı (n = 180)** | **%37,78** | **%58,89** | **%53,89** | **%39,44** | **%87,22** | **%54,44** | **%81,67** |
| **%95 Wilson GA** | [31,02, 45,05] | [51,59, 65,82] | [46,60, 61,01] | [32,60, 46,73] | **[81,56, 91,33]** | [47,15, 61,55] | **[75,37, 86,64]** |
| **Çağrı / Token [girdi/çıktı]** | 180 / 132,3/86,8B | 180 / 132,6/87,5B | 180 / 132,5/89,4B | 180 / 141,8/84,8B | 210 / 175,5/62,0B | 180 / 132,5/89,2B | 210 / 175,8/58,0B |

*Not:* Görev tabakalı eşleştirilmiş *bootstrap* ($n_{\text{boot}} = 5.000$) ve kesin McNemar testleri ($n = 180$), K4 (157/180) için K1 (+49,44 yp, GA [+41,67, +56,67], p = 2,38e-22), K2 (+28,33 yp, GA [+21,11, +35,56], p = 2,24e-10), K3 (+33,33 yp, GA [+26,11, +40,56], p = 5,63e-13) ve K3-KM (+47,78 yp, GA [+40,56, +55,00], p = 2,73e-20) karşısında yüksek istatistiksel anlamlılık doğrulamaktadır. DR altında DR-K4, DR-K2'ye +27,22 yp fark atmaktadır (GA [+20,00, +34,44], p = 1,38e-9).

K3, kayıtlı altı nottan hiçbirini bulamadı. K3-KM testinde toplanan yazılı notları K2 ile aynı Türkçe komutların prompt’larına ekledik. K3-KM dört kameralı algılama ve varsayılan ayarları kullandı. Checkpoint ve otomatik yükselme kapalıydı. K3-KM 71/180, K2 106/180 ve K4 157/180 denemeyi tamamladı. K3-KM ile K2 arasındaki eşleştirilmiş fark −19,44 yüzde puandı (%95 aralık −27,22 ile −12,22, p = 5,13 × 10⁻⁶). Fark, burada sınanan notları ve protokolü kapsar. K4 ayrıca görev ayrıştırma, checkpoint ve otomatik yükselme kullanır.

Kalibrasyon yakınsama günlüklerinin denetimi (`recomputed_statistics.json`), RoboTeach'in 5000+ kalibrasyon aşamasında gerçekte ne öğrendiğini açıkça göstermektedir: T1, T2, T4 ve T6 iki onay ölçütünü 2 yinelemede tamamlayarak varsayılan önselleri korumuştur (0 öğrenilmiş kural). Yalnızca `T3_DIAGONAL_PAIR` (3 yineleme → `transit_z` = 0,68 m, `release_margin_z` = 0,052 m, 1 kural) ve `T5_UNSTACK_SWAP` (5 yineleme, `calibrated = False`; [1,0, 1,0, 1,0, 1,0, 1,0] tam *ground-truth oracle* puanlarına karşın katı VLM retleri nedeniyle 5 deneme sınırına dayanıp `transit_z` = 0,68 m, `release_margin_z` = 0,052 m, 1 kural kaydetmiştir) kalibrasyon durumunu değiştirmiştir. Tüm $n = 33$ kalibrasyon VLM değerlendirmesinde *oracle* ile uyum 12 DP, 12 DN, 2 YP ve 7 YN olarak gerçekleşmiştir (doğruluk %72,73, kesinlik %85,71, özgüllük %85,71, $\kappa = 0,4668$).

### 5.3. Bileşen Çıkarma (Ablation) ve Kontrollü Kayıtlı Bellek Deneyi

Tablo 3, bireysel mimari bileşenlerin katkısını (3000+ tohumları, kol başına $n = 180$) ve 90000+ tohumlarındaki 360 koşumlu eşit bütçeli kayıtlı bellek kontrolünü özetlemektedir. Bileşen çıkarma dizisinde kanonik ontolojiyi devre dışı bırakmak (−Ontology, kodda alt-hedef *checkpoint*'lerini ve `task_spec` temellendirmesini de kapatmaktadır) en keskin çöküşe (%39,44, -47,78 yp, p = 3,22e-22) yol açmıştır. Dört bakışlı ışın telafisini kaldırmak (−MultiView) başarıyı %66,11'e (-21,11 yp, p = 2,57e-7) düşürmüştür. Kalibre önselleri kapatmak (−Priors, aynı zamanda `auto_safe_lift` özelliğini kapatır) %81,11 vermiş (-6,11 yp, genel p = 0,071, özellikle T6'nın 30/30'dan 19/30'a düşmesinden kaynaklı p = 9,77e-4), sembolik kuralları çıkarmak (−Rules) ise %85,00 (-2,22 yp, p = 0,503) ile istatistiksel olarak farksız kalmıştır.

**Tablo 3.** Bireysel Bileşen Çıkarma ($n = 180$/Kol) ve Kontrollü Kayıtlı Bellek Testi (90k Tohumlarında $n = 360$ Koşum)

| Varyant / Koşul | Bağlı Kod Kapsamı | Başarı (180) | %95 Wilson GA | Fark [Bootstrap GA] | Kesin McNemar p | Temel Görev Etkisi |
| :-- | :-- | :--: | :--: | :--: | :--: | :-- |
| **K4: Tam RoboTeach** | Tüm modüller etkin | **%87,22 (157)** | [81,56, 91,33] | Ref. | — | T5: 29/30; T6: 30/30 |
| − Sembolik Kurallar | Yalnızca `rules` kapatılır | %85,00 (153) | [79,06, 89,48] | -2,22 [-7,22, +2,22] | 0,503 | T4: 22/30 vs. 24/30 (p = 0,791) |
| − Nicel Önseller | `auto_safe_lift` özelliğini kapatır | %81,11 (146) | [74,77, 86,16] | -6,11 [-11,67, -0,56] | 0,071 | T6: 19/30 (-36,67 yp, p = 9,8e-4) |
| − Çok Bakışlı 3B | Tekil tepe bakışı | %66,11 (119) | [58,92, 72,62] | -21,11 [-28,33, -14,44] | 2,57e-7 | T2: 10/30; T3: 15/30; T5: 22/30 |
| − Ontoloji | *Checkpoint*'leri de kapatır | %39,44 (71) | [32,60, 46,73] | -47,78 [-53,89, -41,67] | 3,22e-22 | T5: 2/30; T1: 5/30; T2: 5/30 |
| **Bellek YOK (90k)** | Ont. + CP + 4V + Lift + Vars. | **%88,33 (159)** | [82,81, 92,24] | Eşleştirilmiş Ref. | — | T2: 30/30; T4: 24/30; T5: 30/30 |
| **Bellek AÇIK (90k)** | Kayıtlı önsel ve kural ekler | %85,56 (154) | [79,68, 89,95] | -2,78 [-7,22, +1,67] | 0,332 | T3+T5: 54/60 vs. 55/60 (p = 1,00) |

Kayıtlı kalibrasyon dosyalarının etkisini ontoloji, *checkpoint* ve güvenli-Z kaldırmadan tam olarak ayırmak amacıyla, her iki kolda da eş anlamlı komutları, dört bakışlı algılamayı, kanonik ontolojiyi, alt-hedef *checkpoint*'lerini ve güvenli-Z otomatik kaldırmayı sabit tutup yalnızca kayıtlı kalibrasyon belleğini varsayılan önsellerle karşılaştıran Codex kaynaklı 360 koşumlu eşit bütçeli deney değerlendirildi (tohumlar $90000 + 100j + i$). Genel başarı kayıtlı bellekle 154/180 (%85,56), varsayılanlarla 159/180 (%88,33; -2,78 yp, %95 GA [-7,22, +1,67], p = 0,332) ve belleğin güncellendiği iki ailede (T3 ve T5) 54/60'a karşı 55/60 (T3: 24/30 vs. 25/30; T5: 30/30 vs. 30/30, p = 1,000) çıktı. Bu farksızlık bulgusu mekanistik iddiamızı netleştirmektedir: K2 üzerindeki artışın ana motoru deterministik görev temellendirmesi, *checkpoint* ayrıştırması, dört bakışlı 3B kestirim ve korumalı güvenli-Z PD kontrolüdür; kayıtlı kalibrasyon belleği tek başına T1/T2/T4/T6 varsayılanlarda yakınsadığında ek fark yaratmamıştır.

### 5.4. Sahne Kümeli 3B Algılama, Dışsal Kalibrasyon Hatası, Küp Dışı Geometri ve 180 İfade

Tablo 4, 60 sahne boyunca (rejim başına 30 örtülmemiş + 30 örtülü) 2.000 yeniden örneklemeli sahne kümeli %95 güven aralıklarıyla algılama doğruluğunu sunmaktadır (`perception_clustered_benchmark.json`). Dört küçük küpün ($n = 120$) tüm altı sahne nesnesinden ($n = 180$, `brown_box` ve `obstacle_wall` dâhil) ayrılması, tekil tepe kamerası RMSE hatasının küplerde ılımlıyken (4,25 mm, [4,03, 4,46]) altı nesnede neden 23,85 mm'ye ([23,82, 23,88]; <40 mm %83,33) sıçradığını açıklar: tepe geri-projeksiyonu hacimsel kütle merkezi yerine yüksek duvar/kutu üst kenarlarını döndürmektedir. Dört bakışlı füzyon küplerde 2,74 mm ([2,58, 2,91]) ve altı nesnede 2,63 mm ([2,52, 2,75], %100,0 <20 mm) korur. İstif örtülmesi altında ($n = 60$), naif tepe algılama tüm 60/60 hedef için yine de tahmin üretmiş (kenar pikselleri veya üst küp sızıntısıyla), nominal 43,91 mm RMSE vermiş ve 44/60 (%73,33, [58,33, 86,67]) tahmini <40 mm altında kalırken 16/60'ı (gürültüde 20/60'ı) 40 mm'yi aşmıştır. Yanal ışın telafisi örtülü RMSE değerini nominal 27,91 mm'ye ([27,00, 28,97], IQR = 2,18 mm) ve gürültülü 27,68 mm'ye çekerek <40 mm kurtarma oranını **%100,0 (60/60)** düzeyine çıkarmıştır.

Gerçek telafisiz dışsal kalibrasyon hatası altında—görüntüleri ±3,0 mm / ±1,5° kamera sapması ve $\sigma_d = 3,0$ mm derinlik gürültüsüyle oluşturup nominal matrislerle geri-projekte ederek—örtülmemiş hata 2,63 mm'den 15,27 mm'ye ([13,62, 16,78], %87,22 <20 mm, %100,0 <40 mm; naif 28,50 mm), örtülü <40 mm başarısı ise %100,0'dan %80,00'e ([66,67, 93,33], RMSE 32,86 mm, [28,93, 36,55]; naif %50,00, 47,18 mm) gerilemiştir. Küp dışı şekillerin 30 rastgele yalpa (*yaw*) açısında dört bakışlı algılama 50 mm küpte 2,35 mm ([1,99, 2,69]), 48 × 56 mm dik silindirde 4,56 mm ([4,41, 4,70]) ve 96 × 42 × 42 mm uzun prizmada 4,67 mm ([4,49, 4,86]) RMSE ile her üç geometride de **30/30 (%100,0)** kavrama başarısı elde etmiştir.

Genişletilmiş **180 eş anlamlı iki dilli kıyaslamada** (90 TR, 90 EN; aile başına 15 TR + 15 EN, `paraphrase_benchmark_180.json`), kanonik ontoloji görev ailesi, nesne sırası, çiftler, kap, ilk istif ve *checkpoint* sayısı üzerinde 180/180 (%100,0, GA [97,91, 100,0]) tam eşleşme yakalarken naif anahtar sözcük ayrıştırıcısı 76/180 (%42,22, GA [35,24, 49,53]; TR %40,00, EN %44,44; T5 ve T6: %0,0) düzeyinde kalmıştır (p = 9,86e-32). `gpt-6-luna` ile 60 canlı eş anlamlı çiftte serbest LLM anahtar üretimi yalnızca 2/60 (%3,33, GA [0,92, 11,36]) eşleşme sağlayabilmiştir (p = 6,94e-18).

**Tablo 4.** Sahne Kümeli 3B Algılama Doğruluğu (Rejim Başına 60 Sahne, 2.000 Örneklemeli %95 GA) ve Geometri Genellemesi

| Rejim ve Sorgu Alt Kümesi | Naif Tepe RMSE [GA] | Naif <40 mm | 4-Bakış RMSE [GA] | 4-Bakış MAE | Medyan (IQR) | 4-Bakış <40 mm |
| :-- | :--: | :--: | :--: | :--: | :--: | :--: |
| **Nominal** — 4 Küp (n = 120) | 4,25 [4,03, 4,46] mm | %100,0 | **2,74 [2,58, 2,91] mm** | 2,36 mm | 2,11 (2,34) mm | **%100,0** |
| **Nominal** — Tüm 6 Nesne (n = 180) | 23,85 [23,82, 23,88] mm | %83,33 | **2,63 [2,52, 2,75] mm** | 2,29 mm | 2,11 (2,17) mm | **%100,0** |
| **Nominal** — Örtülü İstif (n = 60) | 43,91 [37,20, 50,62] mm | %73,33 | **27,91 [27,00, 28,97] mm** | 27,76 mm | 26,89 (2,18) mm | **%100,0** |
| **Gürültülü** — Tüm 6 Nesne (n = 180) | 24,12 [23,74, 24,49] mm | %83,33 | **3,99 [3,91, 4,06] mm** | 3,90 mm | 3,57 (0,84) mm | **%100,0** |
| **Gürültülü** — Örtülü İstif (n = 60) | 44,09 [37,69, 50,92] mm | %66,67 | **27,68 [26,91, 28,62] mm** | 27,57 mm | 26,84 (1,77) mm | **%100,0** |
| **Dışsal Hata** — Tüm 6 (n = 180) | 28,50 [27,53, 29,49] mm | %83,33 | **15,27 [13,62, 16,78] mm** | 14,37 mm | 15,43 (8,22) mm | **%100,0** |
| **Dışsal Hata** — Örtülü (n = 60) | 47,18 [40,08, 54,39] mm | %50,00 | **32,86 [28,93, 36,55] mm** | 31,21 mm | 32,25 (16,52) mm | **%80,00** |
| **Küp Dışı** — Silindir (48×56, 30) | — | — | **4,56 [4,41, 4,70] mm** | 4,54 mm | 4,62 (0,66) mm | **30/30 Kavrama** |
| **Küp Dışı** — Prizma (96×42×42, 30) | — | — | **4,67 [4,49, 4,86] mm** | 4,64 mm | 4,38 (0,82) mm | **30/30 Kavrama** |

### 5.5. Ground-Truth Oracle Karşısında Eşleştirilmiş VLM Hakem Denetimleri

Tablo 5 hem başlangıç $N = 120$ eşleştirilmiş denetimini (73 başarılı, 47 başarısız) hem de bağımsız katı ayrıştırmalı tekrar denetimini ($N = 120$, 72 başarılı, 48 başarısız, sıfır API/ayrıştırma hatası) raporlamaktadır. İkili doğruluk oranları anlamlı bir fark göstermemiştir (katı tekrarda %78,33 vs. %80,83, kesin McNemar p = 0,736). Buna karşın belirgin bir operasyonel ödünleşim ortaya çıkmıştır: akıl yürütmesiz `gpt-4.1` medyan değerlendirmede **2,17 kat ile 2,67 kat arası daha hızlı** (1.587,0 ms ve 1.480,9 ms vs. 3.444,6 ms ve 3.952,1 ms) ve daha yüksek duyarlılıklı olurken, `gpt-6-luna` başarısız bölümlerde yanlış onayları ilk denetimde 8/47'den (%17,02) 2/47'ye (%4,26), katı tekrar denetiminde ise 13/48'den (%27,08) 3/48'e (%6,25) düşürmüştür (10 vs. 0 uyumsuz hata, kesin McNemar p = 0,002).

**Tablo 5.** Yalıtılmış Ground-Truth Oracle Karşısında Eşleştirilmiş N = 120 VLM Hakem Denetimleri (Başlangıç ve Katı Tekrar)

| Denetim Koşumu ve Ölçüt | Çapraz Aile `gpt-4.1` | Aynı Aile `gpt-6-luna` | İstatistiksel Karşılaştırma / Ödünleşim |
| :-- | :--: | :--: | :-- |
| **Başlangıç (73 geçer, 47 hata)** DP/DN/YP/YN | 58 / 39 / 8 / 15 | 55 / 45 / 2 / 18 | Sıfır API/ayrıştırma hatası (N = 120) |
| **Başlangıç** Doğruluk / κ / Kesinlik | %80,83 / 0,6082 / %87,88 | **%83,33 / 0,6702 / %96,49** | Her ikisi önemli uyum bandında [44] |
| **Başlangıç** Duyarlılık / Özgüllük / Hata-YP | **%79,45** / %82,98 / %17,02 | %75,34 / **%95,74 / %4,26** | `gpt-6-luna` yanlış onayları 4,0× azaltır |
| **Başlangıç** Gecikme p50 (p95) [ms] | **1.587,0 (2.581,6)** | 3.444,6 (5.708,0) | `gpt-4.1` **%53,9 daha hızlı (2,17×)** |
| **Katı Tekrar (72 geçer, 48 hata)** DP/DN/YP/YN | 59 / 35 / 13 / 13 | 52 / 45 / 3 / 20 | 120/120 geçerli katı alan ayrıştırması |
| **Katı Tekrar** Doğruluk / κ / Kesinlik | %78,33 / 0,5486 / %81,94 | **%80,83 / 0,6230 / %94,55** | Eşleştirilmiş doğruluk McNemar p = 0,736 |
| **Katı Tekrar** Duyarlılık / Özgüllük / Hata-YP | **%81,94** / %72,92 / %27,08 | %72,22 / **%93,75 / %6,25** | Hata-YP McNemar p = 0,002 (10 vs. 0) |
| **Katı Tekrar** Gecikme p50 (p95) [ms] | **1.480,9 (2.607,9)** | 3.952,1 (6.524,4) | `gpt-4.1` **%62,5 daha hızlı (2,67×)** |

## 6. Tartışma, Sınırlılıklar ve Sim-to-Real Yol Haritası

### 6.1. Mimari Etkenlerin ve Geri Bildirim Mekanizmasının Ayrıştırılması

Tam RoboTeach yapılandırması, dört kameralı open-loop baseline’ı 28,33 yüzde puan geçti. Bileşen çıkarma testleri, birlikte devre dışı bırakılan özelliklerin toplam etkisini gösterir. Yalnız iki görev ailesinin kayıtlı ayarları değişti ve ayrı testte bu ayarların ek yararı gösterilemedi. Deneme kararları tekrar değerlendirildiğinde gpt-4.1 daha hızlıydı, gpt-6-luna ise daha az başarısız denemeyi onayladı.

### 6.2. Yöntemsel Sınırlılıklar ve Simülasyon-Sadece Sınırları

Bulgularımızı dört sınır çerçevelemektedir. Birincisi, LOO dizisinde −Ontology eş zamanlı olarak *checkpoint*'leri ve sembolik `task_spec` enjeksiyonunu (-47,78 yp), −Priors ise `auto_safe_lift` özelliğini (-6,11 yp) kapatmıştır; bu nedenle tek değişkenli ayrıştırma 90k kayıtlı bellek kontrolüne dayanmaktadır. İkincisi, `T6_OBSTACLE_CLEARANCE` *oracle*'ı çarpışmasız duvar aşma yolunu değil yalnızca terminal istif geometrisini denetlemekte ve T5, VLM duyarlılığının (n = 33 kalibrasyonda %63,16) geçerli koşumları reddetmesi nedeniyle beş yineleme sınırına takılmaktadır. Üçüncüsü, `gpt-4.1` (akıl yürütmesiz) ve `gpt-6-luna` (düşük akıl yürütmeli) hem model mimarisi hem akıl yürütme derinliği açısından ayrıştığı için Tablo 5 aile bağımsızlığını tek başına yalıtamaz. Dördüncüsü, kromatik oran maskeleme ve Eşitlik (2)'deki sabit 25 mm yarı-kalınlık telafisi düzenli primitif geometriler için tasarlanmıştır; silindir ve uzun blokta 30/30 kavrama sağlansa da düzensiz içbükey nesneler öğrenilmiş şekil tamamlama gerektirecektir.

En kritik nokta, **tüm deneylerin sıfır fiziksel robot doğrulamasıyla yalnızca PyBullet rijit cisim simülasyonunda yürütülmüş olmasıdır.** Birleşik fizik/sensör alan rastgeleleştirmesinde %81,67 ve gerçek telafisiz ±3,0 mm / ±1,5° dışsal kayma altında %100,0 örtülmemiş <40 mm isabeti donanım öncesi cesaret verici sinyaller sunsa da fiziksel ortam PyBullet'ta bulunmayan sensör beneklenmesi (*speckle*), aydınlatma gölgeleri, gerçek masa kalibrasyon kayması ve esnek parmak deformasyonu barındırır. Gerçek 7-DOF Franka Emika Panda / Research 3 donanımına geçişte gelecek çalışmaların; kromatik bölümlemeyi açık-sözlüklü 2B örnek maskeleriyle [30] değiştiren, göz-taban el-göz (*hand-eye*) kalibrasyonu ve tork-empedans uyumlu eklem kontrolcüsü [35] ekleyen ve küp, silindir ile kap görevlerinde 30'ar denemelik fiziksel pilot değerlendirme yürüten bir doğrulama protokolü izlemesi gerekmektedir.

## 7. Sonuç

RoboTeach, deneme sonu geri bildirimiyle görev ailesine göre hareket ayarlarını ve uygulama kurallarını günceller. Tam sistem, simülasyonda dört kameralı open-loop baseline’dan daha çok görev tamamladı. Sistemin geri kalanı sabit tutulduğunda kayıtlı ayarların ek yararı gösterilemedi. Bulgular altı görev ailesi ve sınanan simülasyon koşullarıyla sınırlıdır.

## Veri ve Kod Erişimi ve Beyanlar

Tüm PyBullet simülasyon ortamları, kalibre dört bakışlı RGB-D algılama modülleri, kanonik görev ontolojisi ayrıştırıcıları, AST korumalı PD becerileri, kıyaslama betikleri ve JSON sonuç dosyaları proje deposunda (`https://github.com/RoboTeach-lab/roboteach`) açık erişimli olarak sunulmaktadır. Bu araştırma herhangi bir kamu, ticari veya kâr amacı gütmeyen kuruluştan dış finansman almamıştır. Yazarlar herhangi bir çıkar çatışması bulunmadığını beyan eder.

## Kaynaklar

[1] A. Billard and D. Kragic, "Trends and challenges in robot manipulation," *Science*, vol. 364, no. 6446, p. eaat8414, 2019, doi: 10.1126/science.aat8414.
[2] O. Kroemer, S. Niekum, and G. Konidaris, "A review of robot learning for manipulation: Challenges, representations, and algorithms," *J. Mach. Learn. Res.*, vol. 22, no. 30, pp. 1–82, 2021.
[3] C. R. Garrett, R. Chitnis, R. Holladay, B. Kim, T. Silver, L. P. Kaelbling, and T. Lozano-Pérez, "Integrated task and motion planning," *Annu. Rev. Control Robot. Auton. Syst.*, vol. 4, pp. 265–293, 2021, doi: 10.1146/annurev-control-091420-084139.
[4] M. Ahn et al., "Do as I can, not as I say: Grounding language in robotic affordances," in *Proc. 6th Conf. Robot Learn. (CoRL)*, vol. 205, 2023, pp. 287–318.
[5] J. Liang et al., "Code as policies: Language model programs for embodied control," in *Proc. IEEE Int. Conf. Robot. Autom. (ICRA)*, 2023, pp. 9493–9500, doi: 10.1109/ICRA48891.2023.10160591.
[6] I. Singh et al., "ProgPrompt: Generating situated robot task plans using large language models," in *Proc. IEEE Int. Conf. Robot. Autom. (ICRA)*, 2023, pp. 11523–11530, doi: 10.1109/ICRA48891.2023.10161317.
[7] W. Huang, C. Wang, R. Zhang, Y. Li, J. Wu, and L. Fei-Fei, "VoxPoser: Composable 3D value maps for robotic manipulation with language models," in *Proc. 7th Conf. Robot Learn. (CoRL)*, vol. 229, 2023, pp. 540–562.
[8] M. J. Kim et al., "OpenVLA: An open-source vision-language-action model," in *Proc. 8th Conf. Robot Learn. (CoRL)*, vol. 270, 2024, pp. 2679–2713, doi: 10.48550/arXiv.2406.09246.
[9] D. Ghosh et al., "Octo: An open-source generalist robot policy," in *Proc. Robot.: Sci. Syst. (RSS)*, 2024, doi: 10.15607/RSS.2024.XX.090.
[10] K. Black et al., "$\pi_0$: A vision-language-action flow model for general robot control," in *Proc. Robot.: Sci. Syst. (RSS)*, 2025, doi: 10.15607/RSS.2025.XXI.010.
[11] W. Huang et al., "Inner monologue: Embodied reasoning through planning with language models," in *Proc. 6th Conf. Robot Learn. (CoRL)*, vol. 205, 2023, pp. 1769–1782.
[12] Z. Liu, A. Bahety, and S. Song, "REFLECT: Summarizing robot experiences for failure explanation and correction," in *Proc. 7th Conf. Robot Learn. (CoRL)*, vol. 229, 2023, pp. 3468–3484.
[13] N. Shinn, F. Cassano, A. Gopinath, K. Narasimhan, and S. Yao, "Reflexion: Language agents with verbal reinforcement learning," in *Adv. Neural Inf. Process. Syst. (NeurIPS)*, vol. 36, 2023, pp. 8634–8652.
[14] A. Madaan et al., "Self-Refine: Iterative refinement with self-feedback," in *Adv. Neural Inf. Process. Syst. (NeurIPS)*, vol. 36, 2023, pp. 46534–46594.
[15] N. F. Liu, K. Lin, J. Hewitt, A. Paranjape, M. Bevilacqua, F. Petroni, and P. Liang, "Lost in the middle: How language models use long contexts," *Trans. Assoc. Comput. Linguist.*, vol. 12, pp. 157–173, 2024.
[16] G. Marra, S. Dumančić, R. Manhaeve, and L. De Raedt, "From statistical relational to neurosymbolic artificial intelligence: A survey," *Artif. Intell.*, vol. 328, p. 104062, 2024, doi: 10.1016/j.artint.2023.104062.
[17] L. Frering, G. Steinbauer-Wagner, and A. Holzinger, "Integrating Belief-Desire-Intention agents with large language models for reliable human-robot interaction and explainable Artificial Intelligence," *Eng. Appl. Artif. Intell.*, vol. 141, p. 109771, 2025, doi: 10.1016/j.engappai.2024.109771.
[18] X. Zhao, C. Weber, and S. Wermter, "Agentic skill discovery," *Robot. Auton. Syst.*, vol. 196, p. 105248, 2026, doi: 10.1016/j.robot.2025.105248.
[19] L. P. Kaelbling and T. Lozano-Pérez, "Hierarchical task and motion planning in the now," in *Proc. IEEE Int. Conf. Robot. Autom. (ICRA)*, 2011, pp. 1470–1477, doi: 10.1109/ICRA.2011.5980391.
[20] C. R. Garrett, T. Lozano-Pérez, and L. P. Kaelbling, "PDDLStream: Integrating symbolic planners and blackbox samplers via optimistic adaptive planning," in *Proc. Int. Conf. Autom. Plan. Sched. (ICAPS)*, vol. 30, no. 1, 2020, pp. 440–448.
[21] K. Lin, C. Agia, T. Migimatsu, M. Pavone, and J. Bohg, "Text2Motion: From natural language instructions to feasible plans," *Auton. Robots*, vol. 47, pp. 1345–1365, 2023, doi: 10.1007/s10514-023-10131-7.
[22] J. Wu et al., "TidyBot: Personalized robot assistance with large language models," *Auton. Robots*, vol. 47, pp. 1087–1102, 2023, doi: 10.1007/s10514-023-10139-z.
[23] W. Huang, C. Wang, Y. Li, R. Zhang, and L. Fei-Fei, "ReKep: Spatio-temporal reasoning of relational keypoint constraints for robotic manipulation," in *Proc. 8th Conf. Robot Learn. (CoRL)*, vol. 270, 2024, pp. 4573–4602, doi: 10.48550/arXiv.2409.01652.
[24] D. Driess et al., "PaLM-E: An embodied multimodal language model," in *Proc. 40th Int. Conf. Mach. Learn. (ICML)*, vol. 202, 2023, pp. 8469–8488.
[25] B. Zitkovich et al., "RT-2: Vision-language-action models transfer web knowledge to robotic control," in *Proc. 7th Conf. Robot Learn. (CoRL)*, vol. 229, 2023, pp. 2165–2183.
[26] J. Wen et al., "TinyVLA: Towards fast, data-efficient vision-language-action models for robotic manipulation," *IEEE Robot. Autom. Lett.*, vol. 10, no. 4, pp. 3988–3995, 2025, doi: 10.1109/LRA.2025.3544909.
[27] M. J. Kim, C. Finn, and P. Liang, "Fine-tuning vision-language-action models: Optimizing speed and success," in *Proc. Robot.: Sci. Syst. (RSS)*, 2025, doi: 10.48550/arXiv.2502.19645.
[28] M. Shridhar, L. Manuelli, and D. Fox, "Perceiver-Actor: A multi-task transformer for robotic manipulation," in *Proc. 6th Conf. Robot Learn. (CoRL)*, vol. 205, 2023, pp. 785–799.
[29] C. Chi et al., "Diffusion policy: Visuomotor policy learning via action diffusion," *Int. J. Robot. Res.*, vol. 44, no. 10–11, pp. 1684–1704, 2024, doi: 10.1177/02783649241273668.
[30] A. Radford et al., "Learning transferable visual models from natural language supervision," in *Proc. 38th Int. Conf. Mach. Learn. (ICML)*, vol. 139, 2021, pp. 8748–8763.
[31] R. B. Rusu and S. Cousins, "3D is here: Point Cloud Library (PCL)," in *Proc. IEEE Int. Conf. Robot. Autom. (ICRA)*, 2011, pp. 1–4, doi: 10.1109/ICRA.2011.5980567.
[32] A. Bicchi and V. Kumar, "Robotic grasping and contact: A review," in *Proc. IEEE Int. Conf. Robot. Autom. (ICRA)*, vol. 1, 2000, pp. 348–353, doi: 10.1109/ROBOT.2000.844081.
[33] J. Bohg, A. Morales, T. Asfour, and D. Kragic, "Data-driven grasp synthesis—A survey," *IEEE Trans. Robot.*, vol. 30, no. 2, pp. 289–309, 2014, doi: 10.1109/TRO.2013.2289018.
[34] T. Flash and N. Hogan, "The coordination of arm movements: An experimentally confirmed mathematical model," *J. Neurosci.*, vol. 5, no. 7, pp. 1688–1703, 1985.
[35] S. Haddadin et al., "The Franka Emika robot: A reference platform for robotics research and education," *IEEE Robot. Autom. Mag.*, vol. 29, no. 2, pp. 46–64, 2022, doi: 10.1109/MRA.2021.3138382.
[36] J. Tobin, R. Fong, A. Ray, J. Schneider, W. Zaremba, and P. Abbeel, "Domain randomization for transferring deep neural networks from simulation to the real world," in *Proc. IEEE/RSJ Int. Conf. Intell. Robots Syst. (IROS)*, 2017, pp. 23–30, doi: 10.1109/IROS.2017.8202133.
[37] G. Wang et al., "Voyager: An open-ended embodied agent with large language models," *Trans. Mach. Learn. Res.*, 2024.
[38] Y. J. Ma et al., "Eureka: Human-level reward design via coding large language models," in *Proc. Int. Conf. Learn. Represent. (ICLR)*, 2024.
[39] J. Rocamonde, V. Montesinos, E. Nava, E. Perez, and D. Lindner, "Vision-language models are zero-shot reward models for reinforcement learning," in *Proc. Int. Conf. Learn. Represent. (ICLR)*, 2024.
[40] J. Duan et al., "AHA: A vision-language-model for detecting and reasoning over failures in robotic manipulation," in *Proc. Int. Conf. Learn. Represent. (ICLR)*, 2025, doi: 10.48550/arXiv.2410.00371.
[41] Y. Feng, J. Han, Z. Yang, X. Yue, S. Levine, and J. Luo, "Reflective planning: Vision-language models for multi-stage long-horizon robotic manipulation," in *Proc. 9th Conf. Robot Learn. (CoRL)*, vol. 305, 2025, pp. 2038–2062, doi: 10.48550/arXiv.2502.16707.
[42] L. Zheng et al., "Judging LLM-as-a-judge with MT-Bench and Chatbot Arena," in *Adv. Neural Inf. Process. Syst. (NeurIPS)*, vol. 36, 2023, pp. 46595–46623.
[43] J. Cohen, "A coefficient of agreement for nominal scales," *Educ. Psychol. Meas.*, vol. 20, no. 1, pp. 37–46, 1960.
[44] J. R. Landis and G. G. Koch, "The measurement of observer agreement for categorical data," *Biometrics*, vol. 33, no. 1, pp. 159–174, 1977.
