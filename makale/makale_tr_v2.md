---
title: "RoboTeach: Simülasyonda Dil Güdümlü Robot Manipülasyonu için Yapılandırılmış Görev Ayrıştırma ve Çok Kameralı Algılama"
---

**Muhammed Emin Çelik, Barış Kaya, Mahmut Öztürk ve İsmail İşeri\***

Bilgisayar Mühendisliği Bölümü, Ondokuz Mayıs Üniversitesi, Samsun, Türkiye
E-posta: emin.celik@bil.omu.edu.tr, baris.kaya@bil.omu.edu.tr, mahmut.ozturk@bil.omu.edu.tr, ismail.iseri@omu.edu.tr (\*Sorumlu Yazar)

**Öz:** Doğal dil komutlarının güvenilir robot hareketlerine dönüştürülmesi, sahnenin yalnızca kısmen görülebildiği ve nesnelerle temasın sürtünmeye bağlı olduğu durumlarda zorlaşmaktadır. Bu çalışmada, eğitim gerektirmeyen ve robot kodunu büyük dil modeli (large language model, LLM) ile üreten RoboTeach sistemi sunulmaktadır. Sistem, Türkçe ve İngilizce komutları kural tabanlı bir ayrıştırıcı ile altı görev türünden birine atamakta, nesne konumlarını dört kameradan kestirmekte, üretilen kodu çalıştırmadan önce denetlemekte ve her iterasyon sonunda bir görsel-dil modelinden alınan geri bildirimle o görev türünün hareket ayarlarını güncellemektedir. Sistem, PyBullet simülasyonunda Franka Emika Panda robot kolu ile altı masaüstü görevinde, her görev için 30 rastgele başlangıç sahnesinde sınanmıştır. RoboTeach 180 denemenin 157'sini (%87,2) tamamlamış, aynı dört kamerayı kullanan, ancak kodu bir kez üretip sonucunu gözlemeden çalıştıran açık çevrim (open-loop) karşılaştırma yöntemi ise 106 denemede (%58,9) başarılı olmuştur. Fizik ve sensör parametreleri rastgele değiştirildiğinde bu oranlar sırasıyla %81,7 ve %54,4 olarak ölçülmüştür. Ayrıştırıcı, 180 farklı komut ifadesinin tamamını doğru görev türüne atamıştır. Yapılan denemeler neticesinde, başarı artışının büyük bölümünün iki kaynaktan geldiği görülmüştür: görev ayrıştırıcının dil modeline verdiği göreve özgü yerleşim talimatları ve üstü örtülü küplerin konumunun yan kameralardan ölçülmesi. Kayıtlı kalibrasyon ayarları, otomatik güvenli yükselme açıkken ek kazanç sağlamamıştır (154/180'e karşı 159/180; kesin McNemar testi, p = 0,332). Güvenli yükselme kapatıldığında kalibrasyon başarıyı %80,0'dan %82,8'e çıkarmış, ancak bu fark istatistiksel olarak anlamlı bulunmamıştır (kesin McNemar testi, p = 0,442).

**Anahtar Kelimeler:** Robotik manipülasyon, Büyük dil modelleri, Görev ayrıştırma, Çok kameralı algılama, Görsel-dil modelleri, Geri bildirimli kalibrasyon, Robot simülasyonu

# 1. Giriş

Robot manipülasyonunda doğal dil komutlarının güvenilir fiziksel hareketlere dönüştürülmesi henüz çözülmüş bir problem değildir [1], [2]. Görsel-dil-eylem modelleri ve çok kipli algılama üzerine yapılan güncel derlemeler de gerçek dünya uygulamalarına geçişte genelleme ve algılama güvenilirliğinin açık sorunlar olarak sürdüğünü vurgulamaktadır [3], [4]. Kameraların sahneyi yalnızca kısmen görmesi ve nesnelerle kurulan temasın sürtünmeye bağlı olması bu dönüşümü zorlaştırmaktadır. Bütünleşik görev ve hareket planlama (task and motion planning, TAMP) yaklaşımları, nesne modelleri eksiksiz olduğunda ve alan bilgisi el ile tanımlandığında geometrik olarak uygulanabilir planlar üretebilmektedir [5]. Ancak serbest biçimli bir kullanıcı komutunun gürültülü sahne gözlemleriyle anında eşleştirilmesi gerektiğinde bu yaklaşımların esnekliği azalmaktadır. Önceden eğitilmiş dil ve çok kipli modeller ise el ile kural yazma yükünü önemli ölçüde azaltmıştır. Bu yöndeki çalışmalar arasında eylem uygunluğu (affordance) puanlaması [6], Code-as-Policies ile kod üretimi [7], [8], üç boyutlu değer haritaları [9] ve OpenVLA [10], Octo [11], π~0~ [12] gibi görüntüden doğrudan eylem üreten görsel-dil-eylem (vision-language-action, VLA) politikaları yer almaktadır.

Eğitim gerektirmeyen (training-free) dil tabanlı manipülasyon sistemleri, simülasyondaki yapay kavrama bağları ve nesne ışınlama gibi kolaylıklar kaldırıldığında üç tür hatayla karşılaşmaktadır. Birincisi, bu çalışmada karşılaştırma için kullanılan açık çevrim (open-loop) kod politikası, yani kodu bir kez üretip sonucunu gözlemeden çalıştıran yöntem, tek kameralı biçimiyle nesne konumunu yalnızca tepe kamerasının derinlik görüntüsünden kestirmektedir. Bu görüntü yalnızca üst yüzeyi ölçtüğü için üst üste dizilmiş bloklarda alttaki bloğun konumu hatalı hesaplanmaktadır. Düşük tutulan varsayılan geçiş yüksekliği de robotun engellere ya da kurulmuş kulelere çarpmasına yol açmaktadır. İkincisi, içsel monolog [13], deneyim özetleme [14], sözel pekiştirme [15] ve yinelemeli öz-iyileştirme [16] gibi kapalı çevrim (closed-loop) yöntemler, başarısız denemelerden çıkarılan düzeltme önerilerini dil modelinin girdisine düz metin olarak eklemektedir. Bu öneriler hareket parametrelerini doğrudan değiştirmemekte, nasıl uygulanacakları dil modelinin yorumuna kalmaktadır. Bu nedenle bir öneri, göreve ait talimatla çeliştiğinde hatalı programlara yol açabilmektedir. Üçüncüsü, düzeltme önerileri dil modelinin her seferinde kendisinin ürettiği görev adlarıyla kaydedildiğinde, aynı görev farklı sözcüklerle istenirse kayıtlı öneri bulunamamaktadır.

Nöro-sembolik ve ajantik robotik mimariler, dil modellerinin esnekliğini açıkça tanımlanmış görev temsilleriyle birleştirerek bu eksiklikleri gidermeyi amaçlamaktadır [17]–[19]. Bu çalışmada sunulan RoboTeach yeni bir temel model değildir. RoboTeach, mevcut bir LLM'i kural tabanlı görev ayrıştırma, çok kameralı algılama, kod denetimi, güvenli yükselme ve geri bildirimli kalibrasyon modülleriyle bir araya getiren, eğitim gerektirmeyen modüler bir çerçevedir. Modüller birbirinden bağımsız olarak açılıp kapatılabildiği için her birinin katkısı ayrı ayrı ölçülebilmektedir. Çalışmadaki tüm deneyler simülasyonda yürütülmüştür. Çalışmanın katkıları şunlardır:

- Türkçe ve İngilizce komutları altı görev türünden birine atayan ve her görev türü için dil modeline yerleşim talimatı veren kural tabanlı bir görev ayrıştırıcı,
- üstü örtülü blokların konumunu yan kameralardan kestiren dört kameralı bir algılama yöntemi ile robotun engellerin ve kurulmuş kulelerin üzerinden geçmesini sağlayan otomatik güvenli yükselme,
- her modülün katkısını, dil modelinin ve görsel-dil hakemine dayalı kalibrasyonun hangi koşullarda katkı sağladığını, LLM içermeyen deterministik bir planlayıcı ve tekrarlı denemelerle ölçen bir değerlendirme,
- simülasyon ortamı, deney betikleri, istemler ve tüm sonuç dosyalarıyla birlikte açık erişimli bir uygulama.

# 2. İlgili Çalışmalar

## 2.1. Görev ve Hareket Planlama, Kod Üretimi ve Genelci Politikalar

Hiyerarşik TAMP çözücüleri ayrık sembolik operatörleri sürekli geometrik örnekleyicilerle birleştirmektedir [20], [21]. Ancak bu yaklaşımlar, alan bilgisinin bir uzman tarafından planlama alanı tanım dili (Planning Domain Definition Language, PDDL) ile yazılmasını gerektirmektedir. Büyük dil modelleri bu bağımlılığı azaltmaktadır. Text2Motion [22] doğal dil komutlarından uygulanabilir planlar üretmekte, TidyBot [23] ise kullanıcının yerleşim tercihlerini birkaç örnekten genelleştirmektedir. ReKep [24], bir görsel-dil modelinin ürettiği ilişkisel anahtar nokta kısıtlarını, tutucunun konumunu ve yönelimini birlikte tanımlayan yörüngeler üzerinde eniyilemektedir. Genelci çok kipli politikalar farklı bir yol izlemektedir. PaLM-E [25], RT-2 [26], TinyVLA [27], π~0~ [12] ve OpenVLA-OFT [28] gibi modeller, görüntüleri doğrudan eylemlere eşlemeyi büyük ölçekli gerçek dünya gösterim verilerinden öğrenmektedir. RoboTeach bu politikalardan farklı olarak gösterim verisi ya da ince ayar gerektirmemektedir. Sistem, Code-as-Policies [7] ve ProgPrompt [8] yaklaşımlarını temel almakta ve bunları kod denetimi, sürtünmeli temas fiziği ve görev türüne göre tutulan kalibrasyon kayıtlarıyla genişletmektedir.

Dil modelleri ile sembolik planlama arasında köprü kuran çalışmalar da bu çalışmayla yakından ilişkilidir. LLM+P [29] doğal dildeki problem tanımını PDDL'e çevirerek çözümü klasik bir planlayıcıya bırakmakta, AutoTAMP [30] ise komutları sinyal zamansal mantık gibi biçimsel bir görev tanımına çevirip bir TAMP çözücüsüyle birlikte kullanmaktadır. KnowNo [31] uyumlu öngörü (conformal prediction) ile dil modeli planlayıcısının belirsiz kaldığı durumları belirleyerek kullanıcıdan yardım istemekte, DoReMi [32] ise plan ile yürütme arasındaki uyumsuzlukları bir görsel-dil modeliyle izleyerek yeniden planlama yapmaktadır. Socratic Models [33] önceden eğitilmiş birden fazla modeli, dili ara temsil olarak kullanarak eğitim gerektirmeden birleştirmektedir. RoboTeach'in görev ayrıştırıcısı bu yaklaşımlardan daha dar bir ara temsil kullanmaktadır. Komut, genel bir planlama dili yerine altı görev türünden birine ve bu türdeki nesne rollerine eşlenmektedir. Bu tercih, yalnızca önceden tanımlanmış görev türlerinin kapsanması pahasına, aynı görev farklı sözcüklerle istendiğinde her zaman aynı temsile ulaşılmasını sağlamaktadır. Aynı temsilin bir dil modeline yapılandırılmış çıktı (örneğin bir JSON şeması) olarak ürettirilmesi de mümkündür. Bu çalışmada, görev temsilinin dil modelinin örnekleme değişkenliğinden etkilenmemesi için kural tabanlı ayrıştırma tercih edilmiştir.

## 2.2. Çok Kameralı Algılama, Kavrama ve Hareket Kontrolü

PerAct [34], dil komutlarını ve üç boyutlu voksel gözlemlerini bir dönüştürücü (transformer) ağı ile işleyerek manipülasyon eylemleri üretmektedir. Diffusion Policy [35] ise robot eylemlerini bir difüzyon süreciyle üreterek aynı görev için birden fazla geçerli hareket biçimini öğrenebilmektedir. Görsel-dil özellikleri [36] nesnelerin göreve özgü eğitim olmadan tanınmasına, nokta kümesi (point cloud) işleme yöntemleri [37] ise üç boyutlu geometrinin çıkarılmasına olanak tanımaktadır. Ancak tek bir tepe kamerasından alınan derinlik görüntüsü, yüksek nesnelerin ve üstü örtülü blokların konumunu sistematik olarak hatalı kestirmektedir. Paralel çeneli bir tutucuyla güvenilir kavrama için temas noktalarında sürtünme ve kuvvet kapanımı koşullarının sağlanması gerekmektedir [38]. Uygun kavrama noktasının seçilmesi için analitik ve veriye dayalı yöntemler geliştirilmiştir [39]. Ani hızlanmaları önlemek için hareketler beşinci dereceden minimum sarsıntılı profillerle yumuşatılmaktadır [40]. Bu çalışmada Franka Emika Panda robot kolu [41] kullanılmıştır. Simülasyon parametrelerinin rastgele değiştirilmesi, yani alan rastgeleleştirmesi (domain randomization) [42], simülasyonda geliştirilen sistemlerin dayanıklılığını sınamak için kullanılmaktadır.

## 2.3. Görsel-Dil Hakemleri ve Geri Bildirimle Kalibrasyon

Voyager [43], Eureka [44] ve görsel-dil modellerini ödül fonksiyonu olarak kullanan çalışmalar [45], ortamdan alınan sonuçlara göre robot kodunu ya da ödül fonksiyonunu yinelemeli olarak güncellemektedir. AHA [46], manipülasyon hatalarını tespit edip gerekçelendiren bir görsel-dil hakemi geliştirmiştir. ReflectVLM [47], çok aşamalı planlamada görsel öngörüye dayalı bir yansıtma adımı kullanmaktadır. Zhao vd. [19] ise beceri keşfinde LLM görev önerilerini görsel-dil modeli doğrulamasıyla birleştirmiştir. Öte yandan bir dil modelinin hakem olarak kullanıldığı çalışmalar [48], aynı model ailesinden bir hakeme ya da denetlenmemiş metinsel değerlendirmelere güvenmenin sistematik hataları gizleyebileceğini göstermiştir. Bu nedenle bu çalışmada hakem kararları doğrudan kullanılmamış, iki farklı hakem modelinin kararları simülatörden okunan gerçek nesne konumlarıyla karşılaştırılmıştır. Uyum, Cohen kappa katsayısı [49] ve Landis–Koch uyum aralıkları [50] ile ölçülmüştür.

# 3. Yöntem

## 3.1. Sistem Mimarisi

RoboTeach, bir doğal dil komutunu altı adımda robot hareketine dönüştürmektedir (Şekil 1). İlk adımda komut, kural tabanlı bir ayrıştırıcı ile altı görev türünden birine atanmakta ve komutta geçen nesneler sıralanmaktadır. İkinci adımda sahnedeki nesnelerin konumları dört renk ve derinlik (RGB-D) kamerasından kestirilmektedir. Üçüncü adımda bir LLM, nesne konumları, görev türüne özgü yerleşim talimatı ve güncel hareket ayarları verilerek kısa bir Python programı üretmektedir. Dördüncü adımda program, yalnızca izin verilen komutları içerip içermediği denetlendikten sonra robot üzerinde çalıştırılmaktadır. Beşinci adımda bir görsel-dil modeli (vision-language model, VLM), sahnenin üç kameradan alınan görüntülerine bakarak görevin başarılı olup olmadığına karar vermektedir. Son adımda, başarısızlık durumunda hata türü belirlenmekte ve o görev türünün hareket ayarları ile kısa bir düzeltme kuralı güncellenmektedir. Bu kalibrasyon döngüsü, art arda iki iterasyon başarılı bulunana ya da beş iterasyon tamamlanana kadar sürmektedir. Kalibrasyondan sonra yapılan değerlendirme denemelerinde başarı, VLM kararı yerine simülatörden okunan gerçek nesne konumlarıyla belirlenmektedir.

![Şekil 1. Sistem mimarisi. AST denetiminden geçemeyen program çalıştırılmamakta, güvenli yükselme ise yürütme sırasında hareket komutlarının içinde uygulanmaktadır. Kalibrasyon kayıtları yalnızca kalibrasyon iterasyonlarında güncellenmektedir.](figures_v2_tr/fig1_architecture.png)

## 3.2. Simülasyon Ortamı ve Görevler

Deneyler, PyBullet fizik motorunda 240 Hz adım frekansıyla yürütülmüştür. Simülasyonda nesneleri robota bağlayan yapay kısıtlar ya da nesneleri doğrudan hedefe taşıyan ışınlama kullanılmamıştır. Yedi eklemli Franka Emika Panda robot kolu, 1,10 m × 1,10 m boyutlarındaki bir masanın kenarına yerleştirilmiştir. Masanın üst yüzeyi dünya koordinat sisteminde z = 0,42 m yüksekliktedir ve robot tabanı da bu yüksekliğe yerleştirilmiştir. Metinde verilen tüm konum ve yükseklikler bu koordinat sisteminde ve metre cinsindendir. Masaya oturan bir küpün merkezi z = 0,445 m yüksekliktedir. Masada kırmızı, mavi, yeşil ve sarı renkte dört adet 50 mm'lik küp bulunmaktadır. Küplerin başlangıç konumları her denemede rastgele belirlenmektedir. Varsayılan ortamda küplerin sürtünme katsayısı 1,6, masanın sürtünme katsayısı 1,2'dir. Masada ayrıca üstü açık bir kutu (iç ölçüleri 13,8 cm × 13,8 cm, duvar yüksekliği 70 mm) bulunmaktadır. *Obstacle* görevinde başlangıç ve hedef bölgeleri arasına 11 cm yüksekliğinde bir duvar eklenmektedir.

Sistem altı masaüstü görevinde sınanmıştır: *Tower* (sıralı kule), *Row* (tek sıra), *Diagonal* (çapraz yerleştirme), *Box* (kutuya yerleştirme), *Swap* (istif sırasını değiştirme) ve *Obstacle* (engel üzerinden taşıma). Görev adları, depodaki kod ve sonuç dosyalarıyla tutarlı olması için İngilizce bırakılmış ve metinde italik yazılmıştır. Görevler, örnek komutlar ve başarı koşulları Tablo 1'de verilmektedir. Başarı, her denemenin sonunda simülatörden okunan gerçek nesne konumlarıyla belirlenmektedir. Herhangi bir küpün masadan düşmesi, görev türünden bağımsız olarak başarısızlık sayılmaktadır. Görevlerin simülasyondaki görünümü Şekil 2'de gösterilmektedir.

**Tablo 1.** Görevler, örnek komutlar ve başarı koşulları.

| Görev | Örnek komut | Başarı koşulu |
|:--|:--|:--|
| *Tower* | "Kutuları kule gibi üst üste diz: en altta mavi, üstünde kırmızı, üstünde yeşil, en üstte sarı" | Dört küp verilen sırayla üst üste durmaktadır. |
| *Row* | "Kırmızı, mavi, yeşil ve sarı küpleri yan yana tek sıra halinde diz" | Dört küp masada tek bir doğru üzerinde durmaktadır. Ardışık küplerin merkezleri arasındaki uzaklık 46–95 mm, küplerin doğruya dik sapması en fazla 32 mm'dir. |
| *Diagonal* | "Kırmızının çaprazına mavi kutuyu, sarının çaprazına yeşil kutuyu koy" | Komuttaki her küp çiftinde taşınan küp, referans küpe göre iki eksende de 35–115 mm kaymıştır ve iki küp de masada durmaktadır. |
| *Box* | "Kırmızı, mavi ve yeşil küpleri kahverengi kutunun içine koy" | Üç küp de kutunun içindedir. |
| *Swap* | "Mavi küpü kırmızının üstüne koy ama kırmızı zaten mavinin üstünde" | Mavi küp kırmızı küpün üstündedir. |
| *Obstacle* | "Engelin üzerinden aşırarak mavi küpü kırmızı küpün üstüne koy" | Mavi küp kırmızı küpün üstündedir. |

*Not:* Üst üste dizme gerektiren görevlerde (*Tower*, *Swap*, *Obstacle*) her küpün altındaki küpe göre yatay kayması en fazla 32 mm, eğimi en fazla 0,35 radyan olmalıdır. Bu eşikler yerleştirmedeki küçük kaymaları tolere etmek için seçilmiştir. 50 mm'lik bir küp için 32 mm gevşek bir eşik olduğundan, sonuçların eşiğe duyarlılığı 20 mm/0,20 rad ve 10 mm/0,10 rad eşikleriyle ayrıca incelenmiştir. *Obstacle* görevinde son durumun yanı sıra robotun ve taşınan küpün duvara temas edip etmediği de iki simülasyon adımında bir kaydedilmektedir.

![Şekil 2. Görevlerin simülasyondaki başlangıç sahneleri.](figures_v2/fig2_tasks.png)

## 3.3. Görev Ayrıştırma

Ayrıştırıcı, Türkçe ve İngilizce anahtar sözcüklere ve kalıplara dayanan kural tabanlı bir programdır. Örneğin "üst üste", "kule" ya da "stack" sözcükleri istifleme görevine, "yan yana" ya da "in a row" ifadeleri *Row* görevine, "içine" ya da "inside" ifadeleri *Box* görevine yönlendirmektedir. Ayrıştırıcı, komutu altı görev türünden birine atamanın yanı sıra nesnelerin sırasını, taşınacak ve referans alınacak küp çiftlerini, hedef kutuyu, başlangıçta üst üste duran küpleri ve engelin varlığını çıkarmaktadır.

Bu bilgiler, dil modeline kod üretimi sırasında görev türüne özgü bir yerleşim talimatı olarak verilmektedir. Örneğin *Row* görevinde küplerin dizileceği hat ve küpler arası mesafe, *Box* görevinde ise kutunun içindeki üç ayrı yerleşim noktası talimatta açıkça belirtilmektedir. *Swap* görevinde mavi küp başlangıçta kırmızı küpün altında durduğu için görev iki alt adıma bölünmektedir. İlk adımda üstteki küp boş bir alana indirilmekte, ikinci adımda küplerin konumları yeniden ölçülerek mavi küp kırmızının üstüne konmaktadır. Başlangıçta üst üste duran küpler komuttaki "zaten", "başlangıçta" ya da "already" gibi ifadelerden çıkarılmaktadır. Komut başlangıç durumunu belirtmediğinde görev iki küplük bir *Tower* görevi olarak ele alınmakta ve iki adımlı ayrıştırma uygulanmamaktadır. Başlangıç durumunun algılamadan çıkarılması bu çalışmanın kapsamı dışında bırakılmıştır.

Türkçede "kutu" sözcüğü hem küpler hem de hedef kap için kullanılabilmektedir (örneğin "mavi kutuyu" ve "kahverengi kutunun içine"). Ayrıştırıcı bu çok anlamlılığı sözcüğün kendisine göre değil, çevresindeki yapıya göre çözmektedir. Bir renk sıfatıyla birlikte geçen "kutu" o renkteki küp olarak eşlenmekte, *Box* görev türü ise yalnızca "içine", "kutuya", "kutunun içine" ya da "kaba" gibi bir kap bildiren ifade bulunduğunda seçilmektedir. Bu kural, iki anlamın aynı cümlede yönelme ekiyle birlikte kullanıldığı (örneğin "mavi kutuyu kırmızı kutuya koy") komutlarda yanlış sonuç verebilir. Ayrıştırıcı yalnızca Türkçe ve İngilizce sözcükleri tanıdığı için başka dillerdeki komutlar doğru görev türüne atanamamaktadır.

## 3.4. Çok Kameralı Algılama

Çalışma alanı, 640 × 480 çözünürlükte dört RGB-D kamera ile gözlemlenmektedir. Kameralardan biri çalışma alanının tam üstünde, diğer üçü ise çalışma alanına ön, yan ve karşı çapraz yönlerden eğik açıyla bakacak biçimde konumlandırılmıştır (Şekil 3a). Kameraların konumları, bakış noktaları, görüş açısı ve derinlik aralığı Ek A'da sayısal olarak verilmektedir. PyBullet'in doğrusal olmayan derinlik tamponu, kameranın yakın (0,1 m) ve uzak (3,0 m) kesme düzlemleri kullanılarak metrik derinliğe çevrilmektedir. Her kamerada nesneye ait pikseller renk eşikleriyle (Ek A) ayrılmakta ve her piksel, Denklem (1) ile üç boyutlu dünya koordinatına çevrilmektedir:

![](figures_v2/eq1.png){width=6.0in}

Burada (*u*, *v*) piksel koordinatlarını, *d* derinliği, *K* kameranın iç parametre matrisini ve *T*~*w*←*c*~ kameradan dünya koordinatına dönüşümü göstermektedir.

Tepe kamerası bir küpün üst yüzeyinden en az 24 nokta görebildiğinde, küpün yatay konumu bu noktaların ortancasından, yüksekliği ise üst yüzeyin yüksekliğinden hesaplanmaktadır. Tam görünen bir küp yüzü tepe kamerasında yaklaşık 870 nokta oluşturduğundan, 24 nokta eşiği bu sayının yaklaşık %3'üne karşılık gelmekte ve üzeri büyük ölçüde örtülmüş bir küpün kenarda kalan birkaç pikselinden konum hesaplanmasını önlemektedir. Başka bir küpün altında kalan bir küpte tepe kamerası yeterli nokta görememektedir. Bu durumda yan kameralar küpün kendilerine bakan yüzünü görmektedir (Şekil 3b). Her yan kamera, gördüğü yüzeyin ortanca noktasını yatay bakış doğrultusunda kameradan uzaklaştırarak küpün merkezini Denklem (2) ile kestirmektedir:

![](figures_v2/eq2.png){width=6.0in}

Burada med(**P**~*xy*~) görülen yüzey noktalarının yatay ortancasını, **u**~*xy*~ kameradan bu noktaya doğru yatay düzlemde normalize edilmiş birim vektörü ve *r* = 25 mm küpün yarı genişliğini göstermektedir. Birden fazla yan kamera küpü gördüğünde, kestirimlerin ortancası alınmaktadır. 0,82 katsayısı geliştirme sırasında el ile verilmiş bir tahmindir. Sistem bu değerle çalıştığı için katsayı sistematik olarak ayarlanmamış, değerlendirme sahneleri de seçiminde kullanılmamıştır. Eğik bakan bir kamera küpün iki yüzünü birlikte gördüğü için görünen noktaların ortancası merkeze yarım genişlikten daha uzak kalmakta, bu nedenle katsayının en uygun değeri 1'den büyük olmaktadır. Sonradan yapılan bir ölçümde (60 sahne, üstü örtülü 120 küp, 360 yan görünüm) tahmini tam merkeze taşıyan katsayının ortancası 1,16 bulunmuş, yatay konum hatası 0,82 ile 8,5 mm, 1,2 ile 2,9 mm olarak ölçülmüştür (Ek A). Tüm deneyler 0,82 ile yürütüldüğü için raporlanan sonuçlar bu değere aittir.

![Şekil 3. (a) Kameraların çalışma alanındaki yerleşimi. (b) Üstü örtülü bir küpün merkezinin yan kameradan kestirilmesi (Denklem 2).](figures_v2_tr/fig3_cameras.png)

## 3.5. Kod Üretimi, Kod Denetimi ve Güvenli Yükselme

Kod üretiminde OpenAI API üzerinden gpt-6-luna modeli kullanılmıştır (erişim: Kasım–Aralık 2026). Model sıcaklık (temperature) parametresini kabul etmediği için akıl yürütme düzeyi "low", yanıt sınırı 1.200 token olarak ayarlanmıştır. Model ayarlarının tamamı Ek A'da, istem şablonları Ek B'de verilmektedir. Modele nesnelerin ölçülen konumları, görev türüne özgü yerleşim talimatı, güncel hareket ayarları ve varsa kalibrasyondan gelen düzeltme kuralları verilmektedir. Model, yalnızca beş komut kullanan düz bir Python programı üretmektedir: bir nesnenin konumunu okuyan `get_object_position`, bir küpü kavrayıp kaldıran `grasp`, tutucuyu verilen noktaya götüren `move_to`, küpü bırakan `release` ve robotu başlangıç duruşuna döndüren `home`. Program çalıştırılmadan önce soyut sözdizimi ağacı (abstract syntax tree, AST) üzerinden denetlenmektedir. Döngü, koşul, modül içe aktarma ve bu beş komut dışındaki fonksiyon çağrılarını içeren programlar reddedilmektedir. Reddedilen bir program çalıştırılmamakta ve deneme başarısız sayılmaktadır. Yalnızca boş dönen yanıtlar için istek, her seferinde yanıt sınırı 250 token artırılarak en fazla beş kez yinelenmektedir. Komutların tam imzaları Ek A'da verilmektedir.

Hareket ayarları dört değerden oluşmaktadır: yatay hareketlerin yapılacağı geçiş yüksekliği, bir küpün diğerinin üstüne bırakılacağı yükseklik, sıra dizmede küpler arası mesafe ve çapraz yerleştirmede kaydırma miktarı. Bu değerlerin başlangıç ayarları sırasıyla 0,56 m, 0,075 m, 0,062 m ve 0,062 m'dir.

Güvenli yükselme, robotun yatay hareketlerden önce sahnede algılanan en yüksek nesnenin üzerine çıkmasını sağlayan ve dil modelinin ürettiği koddan bağımsız olarak hareket komutlarının içinde uygulanan bir kuraldır. Bu kural açık olduğunda robot, 35 mm'den uzun her yatay hareketten önce, algılanan en yüksek nesnenin üzerinde kalacak bir yüksekliğe çıkmaktadır. Bu yükseklik Denklem (3) ile hesaplanmaktadır:

![](figures_v2/eq3.png){width=6.0in}

Burada *z*~geçiş~ hareket ayarlarındaki geçiş yüksekliğini, *z*~en\ yüksek~ algılanan en yüksek nesnenin üst yüzeyini, *z*~hedef~ ise hareketin hedef yüksekliğini metre cinsinden göstermektedir. Denklemdeki 0,47 m masaya oturan bir küpün üst yüzeyine, 0,82 m üst sınırı ise masanın 40 cm üzerine karşılık gelmektedir. 0,11 m ve 0,085 m payları ile 0,82 m üst sınırı tasarım sırasında el ile seçilmiştir.

Hedef eklem açıları ters kinematikle çözülmekte ve robot bu açılara beşinci dereceden minimum sarsıntılı bir zaman profiliyle götürülmektedir [40]. Profil, her simülasyon adımında Denklem (4) ile bir ara hedef eklem açısı üretmektedir:

![](figures_v2_tr/eq4.png){width=6.0in}

Burada *τ* = *t*/*T* ∈ [0, 1] normalize edilmiş zamanı, *T* hareket süresini, **q**~0~ ve **q**~hedef~ ise başlangıç ve hedef eklem açılarını göstermektedir. Ara hedefler PyBullet'in konum denetimi kipine (POSITION_CONTROL) verilmektedir. Bu kipte eklem motorları bir kısıt olarak çözülmekte, konum hatası 0,28 ve hız hatası 1,05 kazançlarıyla ağırlıklandırılmakta, motor torku ilk dört eklemde 240 N·m, son üç eklemde 140 N·m ile sınırlandırılmaktadır. Yerçekimi yükü bu motor kısıtı tarafından tork sınırları içinde karşılandığı için ayrı bir yerçekimi telafisi terimi kullanılmamaktadır. Bir hareket parçasının süresi *T*, hareketin türüne göre 85–160 simülasyon adımı (0,35–0,67 s) arasındadır ve her parçanın sonunda robot 35 adım boyunca hedef duruşta tutulmaktadır. Tutucu küpü 75 N'lik kuvvet sınırıyla kavramakta ve robot, iki parmağın da küpe temas ettiği doğrulanmadan yatay harekete geçmemektedir.

## 3.6. Görsel-Dil Hakemi ve Kalibrasyon

Kalibrasyon iterasyonlarının sonunda görevin başarısına bir VLM hakemi karar vermektedir. Kalibrasyonda simülatör yerine bir VLM hakeminin kullanılmasının nedeni, sistem gerçek bir robota aktarıldığında nesnelerin gerçek konumlarının bilinmeyecek olmasıdır. Simülatörden okunan gerçek konumlar yalnızca değerlendirme denemelerinde ve hakem kararlarının denetiminde kullanılmaktadır. Hakem olarak sıcaklık 0 ile gpt-4.1 modeli kullanılmıştır. Bu model, 4.6. Bölüm'de gpt-6-luna'ya göre daha fazla hatalı onay vermekle birlikte kararlarını yaklaşık yarı sürede vermektedir. Hakem seçiminin kalibrasyona etkisi, gpt-6-luna hakemiyle yeniden yapılan kalibrasyonla ayrıca incelenmiştir. Hakeme ön, üst ve yan kameraların görüntüleri tek bir görüntüde yan yana birleştirilerek verilmektedir. Karşı kamera, yan kamerayla büyük ölçüde aynı bölgeyi gördüğü için hakem görüntüsüne eklenmemiştir. Hakeme ayrıca algılanan nesne konumları verilmektedir. Bu nedenle algılama hataları hakem kararına da taşınabilmektedir; konum bilgisi verilmeyen hakemin doğruluğu 4.6. Bölüm'de ayrıca ölçülmüştür. Hakemden görevin başarılı olup olmadığına ilişkin bir karar ile hata türü istenmektedir. Hakem yanıtı belirsiz olduğunda ya da beklenen biçimde olmadığında, yanıt başarı olarak sayılmamakta ve değerlendirme hatası olarak kaydedilmektedir.

Ön denemelerde altı hata türü gözlenmiştir. Hata türleri ve her birinde kalibrasyonun yaptığı değişiklik Tablo 2'de verilmektedir. Bir iterasyon başarısız olduğunda, ilgili görev türünün hareket ayarları tablodaki değerlere göre güncellenmekte ve hata türüne ait kısa bir düzeltme kuralı kaydedilmektedir. Her hata türü için en fazla bir kural tutulmaktadır. Kayıtlar görev türüne göre tutulduğu için, aynı görev farklı sözcüklerle istendiğinde de aynı kayıt kullanılmaktadır. Tablo 2'deki değerler ön denemelerde el ile belirlenmiştir. Hizalama hatası ve kutu kenarı düzeltmeleri, başlangıç ayarlarında zaten bulunan değerleri (62 mm aralık ve kutu içindeki üç yerleşim noktası) yazdığı için hareket ayarlarını değiştirmemekte, yalnızca ilgili düzeltme kuralını eklemektedir. Kalibrasyon bu yönüyle bir eniyileme yöntemi değil, hata türüne göre önceden tanımlanmış düzeltmeleri uygulayan bir başvuru tablosudur. Görünmeyen küp düzeltmesindeki yeniden ölçüm, kolun her bırakmadan sonra kameraları kapatmayan başlangıç duruşuna dönmesini gerektirdiği ve deneme süresini uzattığı için varsayılan olarak kapalıdır.

**Tablo 2.** Hata türleri ve kalibrasyonun yaptığı değişiklikler.

| Hata türü | Açıklama | Kalibrasyonun yaptığı değişiklik |
|:--|:--|:--|
| Sıra hatası | Küpler yanlış sırayla dizilmiştir. | Alttaki küpe dokunulmaması ve küplerin aşağıdan yukarıya dizilmesi kuralı eklenir. |
| Hizalama hatası | Küpler sırada ya da çaprazda yanlış mesafede durmaktadır. | Küpler arası mesafe 62 mm'ye sabitlenir. |
| Devrilme | Yüksekten bırakılan küp sekip devrilmiştir. | Bırakma yüksekliği 0,075 m'den 0,052 m'ye düşürülür. |
| Çarpma | Robot ya da taşınan küp engele veya kuleye çarpmıştır. | Geçiş yüksekliği 0,56 m'den 0,68 m'ye çıkarılır. |
| Kutu kenarı | Küpler kutunun aynı noktasına bırakılıp kenardan taşmıştır. | Kutunun içinde üç ayrı yerleşim noktası kullanılır. |
| Görünmeyen küp | Altta kalan küp görülememiş ya da eski konum kullanılmıştır. | Her bırakmadan sonra küplerin konumları yeniden ölçülür. |

# 4. Deneysel Düzen ve Bulgular

## 4.1. Karşılaştırılan Yöntemler ve Değerlendirme

RoboTeach dört yöntemle karşılaştırılmıştır. Tüm yöntemlerde kod üretimi için aynı model (gpt-6-luna) kullanılmıştır.

- **Tek kamera:** Dil modeli, yalnızca tepe kamerasından ölçülen nesne konumlarıyla kod üretmektedir. Görev ayrıştırma, güvenli yükselme ve kalibrasyon kullanılmamaktadır.
- **Dört kamera:** Tek kamera yöntemiyle aynıdır, ancak nesne konumları dört kameradan ölçülmektedir. Bu yöntem, Code-as-Policies [7] yaklaşımının RoboTeach ile aynı algılama koşullarında çalıştırılmış halidir ve ana karşılaştırma yöntemi olarak kullanılmıştır. Kod bir kez üretilip çalıştırılmakta, sonuç gözlenerek düzeltilmemektedir. Bu nedenle yöntem açık çevrimdir.
- **Sözel düzeltme:** Dört kamera yöntemine ek olarak, kalibrasyon denemelerinde hakemin yazdığı düzeltme önerileri kaydedilmekte ve sonraki denemelerde dil modeline verilmektedir. Öneriler, dil modelinin ürettiği görev adıyla kaydedilmektedir.
- **Sözel düzeltme (doğrudan):** Sözel düzeltme yöntemiyle aynıdır, ancak kaydedilen öneriler görev adı eşleşmesine bakılmadan doğrudan ilgili görevin komutuna eklenmektedir.

Her görev için 30 farklı rastgele başlangıç sahnesi kullanılmıştır. Altı görevle birlikte toplam 180 sahne oluşmakta ve tüm yöntemler bu 180 sahnenin her birinde aynı başlangıç konumlarıyla sınanmaktadır. Kalibrasyon iterasyonlarında bu sahnelerden farklı sahneler kullanılmıştır. RoboTeach'in değerlendirmesinde, kalibrasyonda kullanılan komutlarla aynı anlama gelen fakat farklı sözcüklerle yazılmış komutlar verilmiştir. Sistemin dayanıklılığını ölçmek için ayrıca fizik ve sensör parametrelerinin rastgele değiştirildiği bozulmalı bir ortamda da deney yapılmıştır. Bu ortamda küplerin kütlesi 0,084–0,156 kg, küp sürtünme katsayısı 1,2–2,8 ve masa sürtünme katsayısı 1,0–2,2 aralığında rastgele seçilmiş, derinlik ölçümlerine sıfır ortalamalı ve 3 mm standart sapmalı Gauss gürültüsü eklenmiş ve kameralar en fazla 3 mm ve 1,5° kaydırılmıştır.

Başarı oranları için %95 Wilson güven aralıkları hesaplanmıştır. İki yöntemin aynı sahnelerdeki sonuçları kesin McNemar testi ile karşılaştırılmıştır. Başarı farklarının güven aralıkları, görevler arasındaki farkı koruyan bootstrap yöntemiyle 5.000 yeniden örnekleme kullanılarak hesaplanmıştır. Metinde ve tablolarda verilen p değeri, iki yöntem gerçekte eşit başarılı olsaydı gözlenen kadar büyük bir farkın yalnızca şans eseri ortaya çıkma olasılığını göstermektedir. p değeri 0,05'in altında olan farklar istatistiksel olarak anlamlı kabul edilmiştir. Görev düzeyinde yapılan çoklu karşılaştırmalarda p değerleri Holm–Bonferroni yöntemiyle düzeltilmiştir. Anlamlı bulunmayan farklar, iki yöntemin eşdeğer olduğu biçiminde değil, farkın güven aralığıyla birlikte yorumlanmıştır. Dil modelinin örnekleme değişkenliğini ölçmek için ana yöntemler aynı 180 sahnede üç kez bağımsız olarak çalıştırılmış ve sonuçlar ortalama ± standart sapma olarak da verilmiştir. Başarı oranları arasındaki farklar yüzde puan cinsinden verilmektedir.

## 4.2. Yöntemlerin Karşılaştırılması

Tablo 3, dört yöntemin her görevdeki başarılı deneme sayısını göstermektedir. Her hücredeki sayı, o görevin 30 denemesinden kaçının başarılı olduğunu belirtmektedir. Son satır, altı görevin toplamını ve genel başarı oranını vermektedir.

**Tablo 3.** Yöntemlerin görev bazında başarılı deneme sayıları (her görevde 30 deneme).

| Görev | Tek kamera | Dört kamera | Sözel düzeltme | RoboTeach |
|:--|:--:|:--:|:--:|:--:|
| *Tower* | 7 | 7 | 7 | 21 |
| *Row* | 3 | 9 | 7 | 28 |
| *Diagonal* | 13 | 26 | 23 | 25 |
| *Box* | 10 | 11 | 10 | 24 |
| *Swap* | 9 | 24 | 22 | 29 |
| *Obstacle* | 26 | 29 | 28 | 30 |
| **Toplam (180)** | **68 (%37,8)** | **106 (%58,9)** | **97 (%53,9)** | **157 (%87,2)** |

RoboTeach, 180 denemenin 157'sini tamamlamış ve dört kamera yönteminden 28,3 yüzde puan daha başarılı olmuştur (%95 güven aralığı: 21,1–35,6 yüzde puan, p < 0,001). En büyük farklar *Row* (9'a karşı 28), *Box* (11'e karşı 24) ve *Tower* (7'ye karşı 21) görevlerinde ortaya çıkmıştır. Bu görevlerde dört kamera yöntemi küpleri çoğunlukla yanlış aralıklarla dizmiş, kutunun aynı noktasına bırakmış ya da yüksekten bırakarak devirmiştir. *Diagonal* görevinde iki yöntemin başarısı birbirine yakın kalmıştır (26'ya karşı 25). Tek kameradan dört kameraya geçiş, özellikle *Diagonal* (13'ten 26'ya) ve *Swap* (9'dan 24'e) görevlerinde başarıyı artırmıştır. Bu iki görevde küplerden biri başlangıçta ya da yerleştirme sırasında başka bir küpün altında kalmaktadır.

Sözel düzeltme yöntemi dört kamera yönteminin 5,0 yüzde puan gerisinde kalmıştır (97'ye karşı 106, p = 0,272). Bu yöntemde altı görevin hiçbirinde kalibrasyonda kaydedilen öneri değerlendirmede bulunamamıştır, çünkü dil modeli aynı görev için iki komutta farklı adlar üretmiştir. Öneriler doğrudan ilgili göreve verildiğinde başarı 71/180'e (%39,4) düşmüştür. Bu sonuç, düz metin olarak verilen düzeltme önerilerinin bu görevlerde başarıyı artırmadığını, aksine azalttığını göstermektedir.

Fizik ve sensör parametrelerinin değiştirildiği bozulmalı ortamda RoboTeach'in başarısı %87,2'den %81,7'ye (147/180), dört kamera yönteminin başarısı ise %58,9'dan %54,4'e (98/180) düşmüştür. İki yöntem arasındaki fark bu ortamda da 27,2 yüzde puan olarak korunmuştur (p < 0,001). En büyük düşüş, dört küplük kulenin kurulduğu *Tower* görevinde gözlenmiştir (21'den 15'e).

![Şekil 4. Yöntemlerin görev bazında başarı oranları.](figures_v2/fig4_results.png)

## 4.3. Bileşen Çıkarma Deneyleri

Her bileşenin katkısını ölçmek için RoboTeach'in bileşenleri tek tek kapatılmış ve sistem aynı 180 sahnede yeniden sınanmıştır. Sonuçlar Tablo 4'te verilmektedir. Fark sütunu, bileşen kapatıldığında başarının tam sisteme göre kaç yüzde puan değiştiğini göstermektedir.

**Tablo 4.** Bileşenler tek tek kapatıldığında başarı (180 deneme).

| Kapatılan bileşen | Başarılı deneme | Fark (yüzde puan) | p |
|:--|:--:|:--:|:--:|
| Yok (tam sistem) | 157 | – | – |
| Düzeltme kuralları | 153 | −2,2 | 0,503 |
| Hareket ayarları ve güvenli yükselme | 146 | −6,1 | 0,071 |
| Yan kameralar (yalnızca tepe kamerası) | 119 | −21,1 | < 0,001 |
| Görev ayrıştırma | 71 | −47,8 | < 0,001 |

En büyük düşüş görev ayrıştırma kapatıldığında gözlenmiştir. Bu durumda dil modeline görev türüne özgü yerleşim talimatı verilmemekte ve *Swap* görevi alt adımlara bölünmemektedir. *Swap* görevindeki başarı 29'dan 2'ye, *Tower* ve *Row* görevlerindeki başarı ise 5'e düşmüştür. Yan kameraların kapatılması özellikle *Row* (28'den 10'a) ve *Diagonal* (25'ten 15'e) görevlerini etkilemiştir. Hareket ayarlarının başlangıç değerlerine döndürülmesi ve güvenli yükselmenin kapatılması genel başarıyı anlamlı düzeyde değiştirmemiş, ancak *Obstacle* görevindeki başarıyı 30'dan 19'a düşürmüştür (p < 0,001). Bu görevde robot duvarın üzerinden yeterli yükseklikte geçememektedir. Düzeltme kurallarının kapatılması anlamlı bir fark yaratmamıştır. Bu deneyde hareket ayarları ve güvenli yükselme aynı anda kapatıldığı için iki bileşenin katkısı ayrı ayrı ölçülememiştir. Bu nedenle kalibrasyonun katkısı 4.4. Bölüm'de ayrı deneylerle incelenmiştir.

## 4.4. Kalibrasyonun Katkısı

Ana deneydeki kalibrasyonda, altı görev türünün dördünde (*Tower*, *Row*, *Box*, *Obstacle*) hakem ilk iki iterasyonu başarılı bulmuş ve başlangıç ayarları değiştirilmemiştir. Ayarlar yalnızca *Diagonal* ve *Swap* görevlerinde güncellenmiştir. Her iki görevde de geçiş yüksekliği 0,68 m'ye, bırakma yüksekliği 0,052 m'ye getirilmiş ve birer kural kaydedilmiştir. *Swap* görevinde simülatör beş iterasyonun hepsini başarılı bulmasına rağmen hakem iterasyonların bir kısmını reddettiği için kalibrasyon beş iterasyon sınırına ulaşmıştır.

Kalibrasyon kayıtlarının etkisi iki ayrı deneyle ölçülmüştür. İlk deneyde görev ayrıştırma, dört kamera ve otomatik güvenli yükselme açık tutulmuş, iki deney kolu yalnızca kalibrasyon kayıtlarının (hareket ayarları ve düzeltme kuralları) kullanılıp kullanılmaması bakımından ayrılmıştır. Kalibre edilmiş ayarlarla 154/180 (%85,6), başlangıç ayarlarıyla 159/180 (%88,3) başarı elde edilmiş ve fark anlamlı bulunmamıştır (p = 0,332). Farkın güven aralığı sıfırı içerdiği için bu deney kalibrasyonun bir katkısını göstermemektedir. Güvenli yükselmenin, düşük geçiş yüksekliğinin yol açtığı hataların büyük bölümünü zaten önlemesi olası bir açıklamadır.

İkinci deneyde otomatik güvenli yükselme kapatılmış ve kalibrasyon döngüsü bu koşulda her görev türü için yeniden çalıştırılmıştır. Kalibrasyon *Tower*, *Diagonal* ve *Swap* görevlerinde ayarları güncellemiş, *Row*, *Box* ve *Obstacle* görevlerinde ise başlangıç ayarlarını değiştirmemiştir. Başlangıç ayarlarıyla 144/180 (%80,0), kalibre edilmiş ayarlarla 149/180 (%82,8) başarı elde edilmiştir. Kalibrasyon başarıyı 2,8 yüzde puan artırmış, ancak bu fark anlamlı bulunmamıştır (%95 güven aralığı: −2,8 ile 8,3 yüzde puan, p = 0,442).

Bu deneyde iki önemli gözlem yapılmıştır. Birincisi, *Obstacle* görevinde başlangıç ayarlarıyla 30 denemenin 11'i başarısız olmasına rağmen, kalibrasyonda hakem ilk iki iterasyonu başarılı bulmuş ve ayarlar değiştirilmemiştir. Art arda iki başarılı iterasyonla duran kalibrasyon, bu tür orta başarı oranlı görevlerde hatayı yakalayamamaktadır. İkincisi, ayarların değişmediği görevlerde iki deney kolu aynı ayarlarla çalıştığı halde görev başına dörde varan başarı farkları gözlenmiştir (örneğin *Box* görevinde 24'e karşı 28). Bu farklar dil modelinin her çalıştırmada farklı kod üretmesinden kaynaklanmaktadır. Görev düzeyindeki küçük farklar bu nedenle dikkatle yorumlanmalıdır.

## 4.5. Algılama ve Komut Ayrıştırma Doğruluğu

Algılama doğruluğu, 60 sahnede ölçülen konumların simülatördeki gerçek konumlarla karşılaştırılmasıyla değerlendirilmiştir. Sahnelerin 30'unda tüm küpler görünür durumdadır, 30'unda ise bir küp başka bir küpün altında kalmaktadır. Tablo 5, tek tepe kamerası ile dört kameranın konum hatasını ve hatanın 40 mm'nin altında kaldığı ölçümlerin oranını göstermektedir. Hata, kök ortalama kare hata (root mean square error, RMSE) olarak milimetre cinsinden verilmektedir. 40 mm sınırı, kavramanın başarılı olabilmesi için kabul edilebilir en büyük hatayı temsil etmektedir.

**Tablo 5.** Konum kestirim hatası (RMSE, mm) ve hatanın 40 mm'nin altında kaldığı ölçümlerin oranı.

| Koşul | Tek kamera hatası | Tek kamera, 40 mm altı | Dört kamera hatası | Dört kamera, 40 mm altı |
|:--|:--:|:--:|:--:|:--:|
| Tüm nesneler görünür | 23,9 | %83,3 | 2,6 | %100 |
| Üstü örtülü küp | 43,9 | %73,3 | 27,9 | %100 |
| Derinlik gürültüsü, tüm nesneler | 24,1 | %83,3 | 4,0 | %100 |
| Derinlik gürültüsü, üstü örtülü küp | 44,1 | %66,7 | 27,7 | %100 |
| Kamera konum hatası, tüm nesneler | 28,5 | %83,3 | 15,3 | %100 |
| Kamera konum hatası, üstü örtülü küp | 47,2 | %50,0 | 32,9 | %80,0 |

*Not:* Oranlar nesne başına ölçümler üzerinden hesaplanmıştır: görünür koşulda 30 sahnede altı nesne (180 ölçüm), örtülü koşulda 30 sahnede iki örtülü küp (60 ölçüm). Derinlik gürültüsü koşulunda derinlik ölçümlerine sıfır ortalamalı ve 3 mm standart sapmalı Gauss gürültüsü eklenmiştir. Kamera konum hatası koşulunda görüntüler kameralar 3 mm ve 1,5° kaydırılarak oluşturulmuş, ancak konum hesabında kaydırılmamış kamera parametreleri kullanılmıştır.

Tek tepe kamerasının hatası, kutu ve duvar gibi yüksek nesnelerde artmaktadır, çünkü kamera bu nesnelerin merkezi yerine üst kenarlarını görmektedir. Dört kameranın hatası tüm nesneler görünür olduğunda 2,6 mm'dir. Üstü örtülü bir küpte hata 27,9 mm'ye çıkmakta, ancak ölçümlerin tamamı 40 mm sınırının altında kalmaktadır. Kamera konumları hatalı olduğunda örtülü küplerde bu oran %80'e düşmektedir. Küp dışındaki nesnelerde de dört kameranın hatası düşük kalmıştır. Bu deneyde algılama yöntemine nesnenin şekli verilmemiş ve Denklem (2)'de küp için kullanılan r = 25 mm değeri kullanılmıştır. 48 mm çapında bir silindirde 4,6 mm, 96 mm uzunluğunda bir prizmada 4,7 mm hata ölçülmüş ve her iki nesne de 30 farklı açıda 30 denemenin tamamında kavranmıştır.

Komut ayrıştırma doğruluğu, her görev için 15 Türkçe ve 15 İngilizce olmak üzere toplam 180 farklı komut ifadesiyle ölçülmüştür. Ayrıştırıcı 180 ifadenin tamamında görev türünü, nesne sırasını, küp çiftlerini, hedef kutuyu ve başlangıçta üst üste duran küpleri doğru çıkarmıştır. Cümle yapısını ve başlangıç durumunu dikkate almadan yalnızca anahtar sözcüklere bakan basit bir eşleştirici ise 76 ifadede (%42,2) doğru sonuç vermiştir. Dil modelinden her komut için serbestçe bir görev adı üretmesi istendiğinde, aynı anlama gelen 60 komut çiftinin yalnızca 2'sinde aynı ad üretilmiştir. Bu sonuç, 4.2. Bölüm'de sözel düzeltme yönteminin kayıtlı önerileri neden bulamadığını açıklamaktadır.

## 4.6. Görsel-Dil Hakemlerinin Doğruluğu

Hakem kararlarının güvenilirliği, 120 denemede iki farklı hakem modelinin kararlarının simülatörden okunan gerçek sonuçlarla karşılaştırılmasıyla ölçülmüştür. Denemelerin 73'ü başarılı, 47'si başarısızdır. Karşılaştırılan modeller, kalibrasyonda kullanılan gpt-4.1 ile kod üretiminde kullanılan gpt-6-luna'dır. Tablo 6'da "hatalı onay", başarısız bir denemenin hakem tarafından başarılı sayılmasını, "haksız ret" ise başarılı bir denemenin başarısız sayılmasını ifade etmektedir. Kalibrasyon açısından en zararlı hata türü hatalı onaydır, çünkü bu durumda hatalı ayarlar değiştirilmeden kalmaktadır.

**Tablo 6.** Hakem kararlarının simülatör sonuçlarıyla karşılaştırılması (120 deneme).

| | gpt-4.1 | gpt-6-luna |
|:--|:--:|:--:|
| Doğru onay | 58 | 55 |
| Doğru ret | 39 | 45 |
| Hatalı onay | 8 | 2 |
| Haksız ret | 15 | 18 |
| Doğruluk | %80,8 | %83,3 |
| Cohen kappa | 0,61 | 0,67 |
| Ortanca karar süresi | 1,6 s | 3,4 s |

Cohen kappa değerleri, Landis ve Koch'un sınıflandırmasına göre her iki hakemde de "önemli düzeyde uyum" aralığındadır [50]. gpt-6-luna, başarısız denemeleri onaylama oranını %17,0'dan (8/47) %4,3'e (2/47) düşürmüş, buna karşılık kararlarını yaklaşık iki kat daha uzun sürede vermiştir. Bağımsız olarak tekrarlanan ikinci bir denetimde (72 başarılı, 48 başarısız deneme) iki hakemin doğrulukları arasında anlamlı bir fark bulunmamış (%78,3'e karşı %80,8, p = 0,736), ancak gpt-4.1 13, gpt-6-luna ise 3 başarısız denemeyi onaylamış ve hatalı onaylardaki bu fark anlamlı bulunmuştur (p = 0,002).

# 5. Tartışma ve Sınırlılıklar

Bulgular, RoboTeach'in başarısının büyük bölümünün iki bileşenden kaynaklandığını göstermektedir. Birincisi görev ayrıştırmadır. Ayrıştırıcının dil modeline verdiği görev türüne özgü yerleşim talimatları, dört kamera yöntemine göre elde edilen artışın en büyük kaynağıdır. Bu talimatlar her görev türü için el ile yazılmıştır. Bu durum, sistemin yeni bir görev türüne genişletilmesi için o görev türüne ait talimatın da yazılması gerektiği anlamına gelmektedir. İkincisi çok kameralı algılamadır. Yan kameralar, özellikle üstü örtülü küplerin bulunduğu görevlerde konum hatasını azaltmaktadır.

Bu iki bileşenin aksine, görsel-dil hakemine dayalı kalibrasyonun katkısı sınırlı kalmıştır. Güvenli yükselme açıkken kalibrasyon ek kazanç sağlamamış, güvenli yükselme kapalıyken ayarları beklenen yönde güncellemiş fakat başarıdaki artış anlamlı düzeye ulaşmamıştır. Kalibrasyonun bu koşullarda sınırlı kalmasının iki nedeni bulunmaktadır. Birincisi, başlangıç ayarları ile güvenli yükselme çoğu görev için zaten yeterlidir. İkincisi, art arda iki başarılı iterasyonla duran kalibrasyon ölçütü, hataları her denemede değil ancak bazı denemelerde ortaya çıkan görevlerde bu hataları yakalayamamaktadır. Daha fazla iterasyon kullanan ya da başarı oranını birden fazla denemede ölçen bir durma ölçütü bu sınırlılığı azaltabilir.

Çalışmanın diğer sınırlılıkları şunlardır. Birincisi, tüm deneyler PyBullet simülasyonunda yürütülmüştür ve bulgular sınanan simülasyon koşullarıyla sınırlıdır. Sistemin gerçek bir robot üzerinde doğrulanması sonraki çalışmaların konusudur. İkincisi, görev türüne özgü yerleşim talimatları her görev türü için el ile yazılmıştır ve ayrıştırıcının doğruluğu yazarların hazırladığı komut ifadeleriyle ölçülmüştür. Bağımsız kişilerce yazılmış ifadelerle bir sınama yapılmamıştır. Üçüncüsü, ayrıştırıcı yalnızca Türkçe ve İngilizce komutları tanımaktadır. Kod üretiminde kullanılan dil modeli başka dilleri anlayabilse de, bu dillerdeki komutlar doğru görev türüne atanamamaktadır. Dördüncüsü, gpt-4.1 ve gpt-6-luna aynı sağlayıcının GPT ailesindendir ve gpt-6-luna kod üretiminde de kullanıldığı için kendi ürettiği programların sonuçlarını değerlendirmektedir. Bu nedenle aynı aileden kaynaklanan bir yanlılık [48] dışlanamamaktadır. Farklı bir sağlayıcıya ait ya da açık ağırlıklı bir modelle karşılaştırma yapılmamıştır. Kod üretiminde ve hakemde kapalı ve sürekli güncellenen modeller kullanıldığı için model sürümleri değiştiğinde sonuçlar farklılaşabilir. Bu nedenle model tanımlayıcıları, erişim tarihleri ve tüm istemler Ek A ve Ek B'de verilmiştir. Beşincisi, algılama yöntemi küp, silindir ve prizma gibi düzenli şekiller için tasarlanmıştır. Düzensiz şekilli nesneler için şekil tamamlama yöntemleri gerekecektir.

# 6. Sonuç

Bu çalışmada, doğal dil komutlarını robot hareketine dönüştüren ve eğitim gerektirmeyen modüler RoboTeach çerçevesi sunulmuştur. Çerçeve; görev ayrıştırma, çok kameralı algılama, kod üretimi ve denetimi, güvenli yükselme ve kalibrasyon modüllerinden oluşmaktadır. Modüller birbirinden bağımsız olarak açılıp kapatılabildiği için her birinin katkısı ayrı ayrı ölçülebilmektedir. Sistem, simülasyonda altı masaüstü görevinde dört kamera kullanan açık çevrim karşılaştırma yönteminden 28,3 yüzde puan daha başarılı olmuştur. Başarının büyük bölümü görev ayrıştırma ve çok kameralı algılamadan kaynaklanmaktadır. Kalibrasyon döngüsü, güvenli yükselme açıkken ek kazanç sağlamamış, güvenli yükselme kapalıyken ise başarıyı anlamlı olmayan bir düzeyde artırmıştır. Bulgular altı görev türü ve sınanan simülasyon koşullarıyla sınırlıdır. Çerçevenin kodu, deney betikleri ve sonuç dosyaları açık erişimle paylaşılmıştır. Bu sayede yeni görev türleri, farklı dil modelleri ve gerçek robot üzerinde doğrulama aynı yapı üzerinde sınanabilecektir.

# Veri ve Kod Erişimi

Simülasyon ortamı, algılama, görev ayrıştırma, kod üretimi ve kalibrasyon modülleri, deney betikleri ve tüm sonuç dosyaları https://github.com/RoboTeach-lab/roboteach adresinde açık erişimle sunulmaktadır. Deneylerde kullanılan rastgele sahne numaraları ve model ayarları depodaki deney betiklerinde yer almaktadır.

# Beyanlar

**Finansman:** Bu araştırma herhangi bir kamu, ticari ya da kâr amacı gütmeyen kuruluştan finansman almamıştır.

**Çıkar çatışması:** Yazarlar herhangi bir çıkar çatışması bulunmadığını beyan eder.

**Yazar katkıları (CRediT):** [Yazarlar tarafından doldurulacaktır.]

**Üretken yapay zekâ kullanımı:** Bu çalışmanın hazırlanmasında yazarlar, metnin dil düzenlemesinde ve deney betiklerinin geliştirilmesinde Claude (Anthropic) aracından yararlanmıştır. Araç kullanıldıktan sonra yazarlar içeriği gözden geçirip düzenlemiş ve yayının içeriğinden tam sorumluluk üstlenmiştir. Yöntemin parçası olan dil modelleri (gpt-6-luna ve gpt-4.1) 3. Bölüm'de ve Ek A'da tanımlanmaktadır.

# Ek A. Model, Parametre ve Ortam Ayrıntıları

**Dil modelleri.** Kod üretiminde OpenAI'nin `gpt-6-luna` modeli, OpenAI Chat Completions API üzerinden kullanılmıştır (erişim: Kasım–Aralık 2026). Model akıl yürütme adımı üreten bir model olduğu için sıcaklık (temperature) ve top-p parametrelerini kabul etmemektedir. Akıl yürütme düzeyi "low", yanıt üst sınırı 1.200 token olarak ayarlanmıştır. Yanıt boş dönerse istek en fazla beş kez, her denemede üst sınır 250 token artırılarak yinelenmiştir. API rastgele tohum (seed) parametresi desteklemediği için tekrarlanabilirlik, aynı sahnelerde yapılan bağımsız tekrarlarla ölçülmüştür (4. Bölüm). Görsel-dil hakemi olarak `gpt-4.1` modeli sıcaklık 0 ve 300 token yanıt sınırıyla kullanılmıştır. Hakem karşılaştırmasında ve yeniden tasarlanan kalibrasyonda (4. Bölüm) `gpt-6-luna` hakem olarak da kullanılmıştır.

**Koordinat sistemi ve yükseklikler.** Tüm konumlar dünya koordinatlarında ve metre cinsinden verilmiştir. Masanın üst yüzeyi z = 0,42 m yüksekliktedir ve robot tabanı da bu yüksekliğe yerleştirilmiştir. Masaya oturan bir küpün merkezi z = 0,445 m'dedir. Buna göre Denklem 3'teki 0,47 m küpün üst yüzeyine, varsayılan geçiş yüksekliği 0,56 m masanın 14 cm üzerine, 0,82 m sınırı ise masanın 40 cm üzerine karşılık gelmektedir. Engel duvarı masadan 11 cm yükselmektedir (üst kenarı z = 0,53 m).

**Kameralar.** Dört kameranın tamamı 640 × 480 çözünürlükte, 60° dikey görüş açısıyla ve 0,1–3,0 m derinlik aralığında görüntü almaktadır. Kamera konumları (göz → hedef, m): tepe [0,16; 0; 1,15] → [0,16; 0; 0,44]; ön [0,68; −0,48; 0,86] → [0,16; 0; 0,45]; yan [0,16; 0,78; 0,86] → [0,16; 0; 0,45]; karşı [0,68; 0,48; 0,84] → [0,16; 0; 0,45].

**Renk eşikleri.** Nesne pikselleri RGB kanallarına uygulanan eşiklerle ayrılmıştır: kırmızı R > 120, R > 2,1G, R > 2,1B; mavi B > 115, B > 1,9R, B > 1,7G; yeşil G > 105, G > 1,8R, G > 1,8B; sarı R > 130, G > 120, B < 70, |R − G| < 55. Kutu ve engel duvarı için de benzer eşikler kullanılmıştır (kaynak kodda `perception/vision_locator.py`).

**Tepe kamerası eşiği.** Tepe kamerasının odak uzaklığı yaklaşık 416 pikseldir. Bu kameranın 0,7 m uzaklıktan gördüğü 50 mm'lik bir küp yüzü yaklaşık 30 × 30 piksel, yani 870 civarında nokta oluşturmaktadır. Konumu yalnızca tepe kamerasından hesaplamak için en az 24 nokta (tam yüzün yaklaşık %3'ü) aranmaktadır. Bu eşik, üzeri büyük ölçüde örtülmüş bir küpün kenarda kalan birkaç pikselinden konum hesaplanmasını önlemek için seçilmiştir. Daha az nokta görüldüğünde yan kameralar kullanılmaktadır.

**Denklem 2'deki katsayı.** Yan kamera tahminindeki 0,82 katsayısı geliştirme sırasında el ile verilmiş bir tahmindir ve sistem bu değerle çalıştığı için sistematik olarak ayarlanmamıştır. Katsayının dayanağını ölçmek için 60 sahnede, üstü örtülü 120 küp ve 360 yan görünüm üzerinde, tahmini tam merkeze taşıyacak katsayı ayrıca hesaplanmıştır. Bu değerin ortancası 1,16 (çeyrekler arası aralık 0,98–1,31) bulunmuştur. Eğik açıdan bakan kameralar küpün iki yüzünü birlikte gördüğü için, görünen noktaların ortancası merkeze yarım genişlikten (r) daha uzakta kalmaktadır. Yatay konum hatası 0,82 ile 8,5 mm, 1,0 ile 4,5 mm, 1,2 ile 2,9 mm olmuştur. Deneylerin tamamı 0,82 ile yapıldığı için makaledeki sonuçlar bu değere aittir. Katsayının 1,2'ye çıkarılması örtülü küplerde konum hatasını azaltabilecek bir iyileştirmedir.

**İzin verilen komutlar.** `get_object_position(ad) → [x, y, z]`: nesnenin çok kameralı algılamayla bulunan merkezini döndürür. `grasp(ad) → bool`: küpün üzerine iner, tutucuyu 75 N kuvvet sınırıyla kapatır, iki parmağın da temasını doğrular ve küpü kaldırır. `move_to([x, y, z])`: uç işlevciyi verilen konuma götürür; güvenli yükselme açıksa yatay hareketten önce Denklem 3'teki yüksekliğe çıkar. `release()`: tutucuyu yavaşça açar, küpün oturması için 90 simülasyon adımı bekler ve geri çekilir. `home()`: kolu kameraları kapatmayan başlangıç duruşuna döndürür.

**Hakemin kullandığı görüntüler.** Hakeme ön, tepe ve yan kameraların görüntüleri 256 × 192 piksellik üç parça halinde tek bir görüntüde birleştirilerek verilmektedir. Karşı kamera, yan kamerayla büyük ölçüde aynı bölgeyi farklı açıdan gördüğü ve görüntü boyutunu artıracağı için hakem görüntüsüne eklenmemiştir; konum kestiriminde ise dört kameranın tamamı kullanılmaktadır.

# Ek B. İstem Şablonları

Kod üretimi ve hakem için kullanılan istem şablonları, değişken alanlarıyla birlikte aşağıda verilmektedir. Süslü parantez içindeki alanlar her denemede doldurulmaktadır.

**B.1. Kod üretimi — sistem mesajı**

```text
You are an embodied robot manipulation code synthesizer. Emit ONLY flat executable Python statements calling get_object_position, grasp, move_to, release, home. No comments, no markdown fences, no control flow statements.
```

**B.2. Kod üretimi — kullanıcı mesajı.** `{spec_block}` yalnızca görev ayrıştırma açıkken eklenen göreve özgü yerleşim talimatıdır; `{rules_block}` kalibrasyonda öğrenilen kurallar varsa eklenir.

```text
Synthesize flat executable Python lines to accomplish the robotic manipulation task.

AVAILABLE PRIMITIVE API:
- pos = get_object_position("name")  # Returns [x, y, z] center of object from multi-view RGB-D camera
- grasp("name")                      # Approaches, closes parallel-jaw gripper on cube, and lifts
- move_to([x, y, z])                 # Moves end-effector to Cartesian target [x, y, z] in meters
- release()                          # Opens gripper smoothly to place held cube and retracts
- home()                             # Returns robot arm to occlusion-free rest configuration

DETECTED WORKSPACE OBJECTS (use ONLY exact cube names for grasp):
{obj_names}
{objects_str}

SCENE CONTEXT:
{scene_description}

CALIBRATED KINEMATIC PARAMETERS:
- Safe horizontal transit Z: {priors['transit_z']:.3f} m
- Stack release Z offset above lower cube center: +{priors['release_margin_z']:.3f} m (cubes are 0.05m wide)
- Row single-axis center spacing: {priors['row_spacing']:.3f} m
- Diagonal dual-axis (both X and Y) offset: {priors['diagonal_delta']:.3f} m
- Re-localize after home(): {priors['require_home_relocate']}{spec_block}

USER TASK: "{task}"{rules_block}{conditions_block}

OBJECT COLOR ALIASES:
- kırmızı/red -> "red_cube", mavi/blue -> "blue_cube", yeşil/green -> "green_cube", sarı/yellow -> "yellow_cube"
- kutu/kap/box -> "brown_box" (fixed hollow container; NEVER pass "brown_box" or "obstacle_wall" to grasp())

SYNTAX CONSTRAINTS:
- Output ONLY flat Python statements using the 5 functions above, variable assignments, list indexing, and +/- arithmetic.
- NO markdown fences, NO comments, NO imports, NO loops/if/def. Always finish with home().
- If physically impossible (non-existent objects, flying, etc.), output ONLY: IMPOSSIBLE: <reason>
```

**B.3. Görsel-dil hakemi.** Hakeme bu metinle birlikte üç kameranın birleştirilmiş görüntüsü verilmektedir.

```text
Evaluate the FINAL workspace state of this robotic manipulation task using the three synchronized camera views (left: front isometric, center: overhead top, right: side isometric) AND the perceived 3D center coordinates (if given).
COLOR/OBJECT LEGEND (Turkish -> workspace object): kırmızı=red cube, mavi=blue cube, yeşil=green cube, sarı=yellow cube, kahverengi kutu/açık kutu=hollow brown box, duvar/engel=purple obstacle wall.
WORKSPACE GEOMETRY FACTS: Table surface is at z=0.420m (cubes resting flat on table have center z~0.445m). Cubes are 0.050m (half=0.025m). A block stacked on another has vertical gap dz>=0.036m and horizontal dx,dy<0.025m. Hollow brown_box has center xy and inner cavity half-extent ~0.056m; cubes inside have |dx|<0.056m and |dy|<0.056m relative to brown_box AND z between 0.43m and 0.52m (above z=0.50m perched on rim fails).
TASK: "{task}"{obs_summary_block}
JUDGING CRITERIA (Physical settling tolerance: slight tilt or minor XY offset <0.030m counts as SUCCESS when the requested spatial relation holds):
(1) Ordered stack: requested bottom-to-top color sequence upright on table (each upper block z higher than block below by >=0.036m, aligned within 0.025m); base cube stays at bottom (~0.445m). Ignore intermediate motions; judge ONLY the final state.
(2) Row ("yan yana"): all 4 cubes resting side-by-side on table (z~0.445m, none stacked) in a roughly collinear line along X or Y without piling.
(3) Diagonal ("çaprazına"): target cube offset along BOTH X and Y (0.04m..0.11m) relative to reference cube, both resting flat on table (z~0.445m). Ignore blocks not named in the diagonal pair unless disturbed.
(4) Container ("kutunun içine"): ALL requested target cubes must be seated inside the brown_box cavity (verify from overhead top view AND coordinates: |x-box_x|<0.056m, |y-box_y|<0.056m). If even 1 target cube sits OUTSIDE the box, on the rim, or on the table, VISUAL_SUCCESS MUST be False and FAILURE_CODE MUST be F_CONTAINER_RIM (NEVER F_XY_ALIGN) with partial score.
(5) Swap / Unstack / Obstacle ("ama ... zaten ..." / "engelin"): in Turkish commands like "X ile Y'yi üst üste koy, ama Z zaten A'nın üzerinde", the clause after "ama" describes the INITIAL state to undo so that the final state achieves the goal BEFORE "ama" (e.g., X and Y stacked upright on table, and the other block safely placed on table z~0.445m); verify the requested final stack AND that no cube fell off the table (z<0.35m).
FAILURE CODES (use None if successful):
{codes_desc}
Reply strictly with these 6 lines (put verdict lines FIRST, keep REASONING to 1 short sentence):
VISUAL_SUCCESS: True or False
VISUAL_SCORE: <0.00 to 1.00>
FAILURE_CODE: <code or None>
ISSUE: <short cause or None>
LEARNED_INSTRUCTION: <1 short geometric fix or None>
REASONING: <1 concise factual sentence citing observed positions/views>
```

# Kaynaklar

[1] A. Billard and D. Kragic, "Trends and challenges in robot manipulation," *Science*, vol. 364, no. 6446, p. eaat8414, 2019, doi: 10.1126/science.aat8414.

[2] O. Kroemer, S. Niekum, and G. Konidaris, "A review of robot learning for manipulation: Challenges, representations, and algorithms," *J. Mach. Learn. Res.*, vol. 22, no. 30, pp. 1–82, 2021.

[3] K. Kawaharazuka, J. Oh, J. Yamada, I. Posner, and Y. Zhu, "Vision-language-action models for robotics: A review towards real-world applications," *IEEE Access*, vol. 13, pp. 162467–162504, 2025, doi: 10.1109/ACCESS.2025.3609980.

[4] M. Ud Din, W. Akram, L. Saad Saoud, J. Rosell, and I. Hussain, "Multimodal fusion with vision-language-action models for robotic manipulation: A systematic review," *Inf. Fusion*, vol. 129, Art. no. 104062, 2026, doi: 10.1016/j.inffus.2025.104062.

[5] C. R. Garrett, R. Chitnis, R. Holladay, B. Kim, T. Silver, L. P. Kaelbling, and T. Lozano-Pérez, "Integrated task and motion planning," *Annu. Rev. Control Robot. Auton. Syst.*, vol. 4, pp. 265–293, 2021, doi: 10.1146/annurev-control-091420-084139.

[6] M. Ahn et al., "Do as I can, not as I say: Grounding language in robotic affordances," in *Proc. 6th Conf. Robot Learn. (CoRL)*, vol. 205, 2023, pp. 287–318.

[7] J. Liang et al., "Code as policies: Language model programs for embodied control," in *Proc. IEEE Int. Conf. Robot. Autom. (ICRA)*, 2023, pp. 9493–9500, doi: 10.1109/ICRA48891.2023.10160591.

[8] I. Singh et al., "ProgPrompt: Generating situated robot task plans using large language models," in *Proc. IEEE Int. Conf. Robot. Autom. (ICRA)*, 2023, pp. 11523–11530, doi: 10.1109/ICRA48891.2023.10161317.

[9] W. Huang, C. Wang, R. Zhang, Y. Li, J. Wu, and L. Fei-Fei, "VoxPoser: Composable 3D value maps for robotic manipulation with language models," in *Proc. 7th Conf. Robot Learn. (CoRL)*, vol. 229, 2023, pp. 540–562.

[10] M. J. Kim et al., "OpenVLA: An open-source vision-language-action model," in *Proc. 8th Conf. Robot Learn. (CoRL)*, vol. 270, 2024, pp. 2679–2713, [Online]. Available: https://proceedings.mlr.press/v270/kim25c.html

[11] D. Ghosh et al., "Octo: An open-source generalist robot policy," in *Robotics: Science and Systems XX*, 2024, doi: 10.15607/RSS.2024.XX.090.

[12] K. Black et al., "π0: A vision-language-action flow model for general robot control," in *Robotics: Science and Systems XXI*, 2025, doi: 10.15607/RSS.2025.XXI.010.

[13] W. Huang et al., "Inner monologue: Embodied reasoning through planning with language models," in *Proc. 6th Conf. Robot Learn. (CoRL)*, vol. 205, 2023, pp. 1769–1782.

[14] Z. Liu, A. Bahety, and S. Song, "REFLECT: Summarizing robot experiences for failure explanation and correction," in *Proc. 7th Conf. Robot Learn. (CoRL)*, vol. 229, 2023, pp. 3468–3484.

[15] N. Shinn, F. Cassano, A. Gopinath, K. Narasimhan, and S. Yao, "Reflexion: Language agents with verbal reinforcement learning," in *Adv. Neural Inf. Process. Syst. (NeurIPS)*, vol. 36, 2023, pp. 8634–8652.

[16] A. Madaan et al., "Self-Refine: Iterative refinement with self-feedback," in *Adv. Neural Inf. Process. Syst. (NeurIPS)*, vol. 36, 2023, pp. 46534–46594.

[17] G. Marra, S. Dumančić, R. Manhaeve, and L. De Raedt, "From statistical relational to neurosymbolic artificial intelligence: A survey," *Artif. Intell.*, vol. 328, p. 104062, 2024, doi: 10.1016/j.artint.2023.104062.

[18] L. Frering, G. Steinbauer-Wagner, and A. Holzinger, "Integrating Belief-Desire-Intention agents with large language models for reliable human-robot interaction and explainable Artificial Intelligence," *Eng. Appl. Artif. Intell.*, vol. 141, p. 109771, 2025, doi: 10.1016/j.engappai.2024.109771.

[19] X. Zhao, C. Weber, and S. Wermter, "Agentic skill discovery," *Robot. Auton. Syst.*, vol. 196, p. 105248, 2026, doi: 10.1016/j.robot.2025.105248.

[20] L. P. Kaelbling and T. Lozano-Pérez, "Hierarchical task and motion planning in the now," in *Proc. IEEE Int. Conf. Robot. Autom. (ICRA)*, 2011, pp. 1470–1477, doi: 10.1109/ICRA.2011.5980391.

[21] C. R. Garrett, T. Lozano-Pérez, and L. P. Kaelbling, "PDDLStream: Integrating symbolic planners and blackbox samplers via optimistic adaptive planning," in *Proc. Int. Conf. Autom. Plan. Sched. (ICAPS)*, vol. 30, no. 1, 2020, pp. 440–448.

[22] K. Lin, C. Agia, T. Migimatsu, M. Pavone, and J. Bohg, "Text2Motion: From natural language instructions to feasible plans," *Auton. Robots*, vol. 47, pp. 1345–1365, 2023, doi: 10.1007/s10514-023-10131-7.

[23] J. Wu et al., "TidyBot: Personalized robot assistance with large language models," *Auton. Robots*, vol. 47, pp. 1087–1102, 2023, doi: 10.1007/s10514-023-10139-z.

[24] W. Huang, C. Wang, Y. Li, R. Zhang, and L. Fei-Fei, "ReKep: Spatio-temporal reasoning of relational keypoint constraints for robotic manipulation," in *Proc. 8th Conf. Robot Learn. (CoRL)*, vol. 270, 2024, pp. 4573–4602, [Online]. Available: https://proceedings.mlr.press/v270/huang25g.html

[25] D. Driess et al., "PaLM-E: An embodied multimodal language model," in *Proc. 40th Int. Conf. Mach. Learn. (ICML)*, vol. 202, 2023, pp. 8469–8488.

[26] B. Zitkovich et al., "RT-2: Vision-language-action models transfer web knowledge to robotic control," in *Proc. 7th Conf. Robot Learn. (CoRL)*, vol. 229, 2023, pp. 2165–2183.

[27] J. Wen et al., "TinyVLA: Towards fast, data-efficient vision-language-action models for robotic manipulation," *IEEE Robot. Autom. Lett.*, vol. 10, no. 4, pp. 3988–3995, 2025, doi: 10.1109/LRA.2025.3544909.

[28] M. J. Kim, C. Finn, and P. Liang, "Fine-tuning vision-language-action models: Optimizing speed and success," in *Robotics: Science and Systems XXI*, 2025, doi: 10.15607/RSS.2025.XXI.017.

[29] B. Liu et al., "LLM+P: Empowering large language models with optimal planning proficiency," arXiv preprint arXiv:2304.11477, 2023.

[30] Y. Chen, J. Arkin, C. Dawson, Y. Zhang, N. Roy, and C. Fan, "AutoTAMP: Autoregressive task and motion planning with LLMs as translators and checkers," in *Proc. IEEE Int. Conf. Robot. Autom. (ICRA)*, 2024, pp. 6695–6702.

[31] A. Z. Ren et al., "Robots that ask for help: Uncertainty alignment for large language model planners," in *Proc. 7th Conf. Robot Learn. (CoRL)*, vol. 229, 2023, pp. 661–682.

[32] Y. Guo, Y.-J. Wang, L. Zha, and J. Chen, "DoReMi: Grounding language model by detecting and recovering from plan-execution misalignment," arXiv preprint arXiv:2307.00329, 2023.

[33] A. Zeng et al., "Socratic models: Composing zero-shot multimodal reasoning with language," in *Proc. Int. Conf. Learn. Represent. (ICLR)*, 2023.

[34] M. Shridhar, L. Manuelli, and D. Fox, "Perceiver-Actor: A multi-task transformer for robotic manipulation," in *Proc. 6th Conf. Robot Learn. (CoRL)*, vol. 205, 2023, pp. 785–799.

[35] C. Chi et al., "Diffusion policy: Visuomotor policy learning via action diffusion," *Int. J. Robot. Res.*, vol. 44, no. 10–11, pp. 1684–1704, 2025, doi: 10.1177/02783649241273668.

[36] A. Radford et al., "Learning transferable visual models from natural language supervision," in *Proc. 38th Int. Conf. Mach. Learn. (ICML)*, vol. 139, 2021, pp. 8748–8763.

[37] R. B. Rusu and S. Cousins, "3D is here: Point Cloud Library (PCL)," in *Proc. IEEE Int. Conf. Robot. Autom. (ICRA)*, 2011, pp. 1–4, doi: 10.1109/ICRA.2011.5980567.

[38] A. Bicchi and V. Kumar, "Robotic grasping and contact: A review," in *Proc. IEEE Int. Conf. Robot. Autom. (ICRA)*, vol. 1, 2000, pp. 348–353, doi: 10.1109/ROBOT.2000.844081.

[39] J. Bohg, A. Morales, T. Asfour, and D. Kragic, "Data-driven grasp synthesis—A survey," *IEEE Trans. Robot.*, vol. 30, no. 2, pp. 289–309, 2014, doi: 10.1109/TRO.2013.2289018.

[40] T. Flash and N. Hogan, "The coordination of arm movements: An experimentally confirmed mathematical model," *J. Neurosci.*, vol. 5, no. 7, pp. 1688–1703, 1985.

[41] S. Haddadin et al., "The Franka Emika robot: A reference platform for robotics research and education," *IEEE Robot. Autom. Mag.*, vol. 29, no. 2, pp. 46–64, 2022, doi: 10.1109/MRA.2021.3138382.

[42] J. Tobin, R. Fong, A. Ray, J. Schneider, W. Zaremba, and P. Abbeel, "Domain randomization for transferring deep neural networks from simulation to the real world," in *Proc. IEEE/RSJ Int. Conf. Intell. Robots Syst. (IROS)*, 2017, pp. 23–30, doi: 10.1109/IROS.2017.8202133.

[43] G. Wang et al., "Voyager: An open-ended embodied agent with large language models," *Trans. Mach. Learn. Res.*, 2024.

[44] Y. J. Ma et al., "Eureka: Human-level reward design via coding large language models," in *Proc. Int. Conf. Learn. Represent. (ICLR)*, 2024.

[45] J. Rocamonde, V. Montesinos, E. Nava, E. Perez, and D. Lindner, "Vision-language models are zero-shot reward models for reinforcement learning," in *Proc. Int. Conf. Learn. Represent. (ICLR)*, 2024. [Online]. Available: https://openreview.net/forum?id=N0I2RtD8je

[46] J. Duan et al., "AHA: A vision-language-model for detecting and reasoning over failures in robotic manipulation," in *Proc. Int. Conf. Learn. Represent. (ICLR)*, 2025, [Online]. Available: https://proceedings.iclr.cc/paper_files/paper/2025/hash/70a06501001e1820fd1eb9ee821302d2-Abstract-Conference.html

[47] Y. Feng, J. Han, Z. Yang, X. Yue, S. Levine, and J. Luo, "Reflective planning: Vision-language models for multi-stage long-horizon robotic manipulation," in *Proc. 9th Conf. Robot Learn. (CoRL)*, vol. 305, 2025, pp. 2038–2062, [Online]. Available: https://proceedings.mlr.press/v305/feng25b.html

[48] L. Zheng et al., "Judging LLM-as-a-judge with MT-Bench and Chatbot Arena," in *Adv. Neural Inf. Process. Syst. (NeurIPS)*, vol. 36, 2023, pp. 46595–46623.

[49] J. Cohen, "A coefficient of agreement for nominal scales," *Educ. Psychol. Meas.*, vol. 20, no. 1, pp. 37–46, 1960.

[50] J. R. Landis and G. G. Koch, "The measurement of observer agreement for categorical data," *Biometrics*, vol. 33, no. 1, pp. 159–174, 1977.
