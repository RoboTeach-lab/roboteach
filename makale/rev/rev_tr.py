import re, sys
path = sys.argv[1]
s = open(path, encoding="utf-8").read()

def rep(old, new, count=1):
    global s
    n = s.count(old)
    if n != count:
        raise SystemExit(f"[{n}x] not found/ambiguous: {old[:90]!r}")
    s = s.replace(old, new)

# ---------- preamble: listings for prompts ----------
rep(r"\usepackage[hidelinks]{hyperref}",
    "\\usepackage[hidelinks]{hyperref}\n\\usepackage{fvextra}\n\\fvset{breaklines=true,breakanywhere=true,fontsize=\\footnotesize}")

# ---------- title / authors (R1-W7, R2 minor, M9) ----------
rep(r"\title{RoboTeach: Dil Güdümlü Robotik Manipülasyonda Yapılandırılmış Görev Temellendirmesi, Çok Kameralı Algılama ve Geri Bildirimli Kalibrasyon}",
    r"\title{RoboTeach: Simülasyonda Dil Güdümlü Robot Manipülasyonu için Yapılandırılmış Görev Ayrıştırma ve Çok Kameralı Algılama}")
rep(r"\ead{muhammedemin.celik@omu.edu.tr}", r"\ead{emin.celik@bil.omu.edu.tr}")
rep(r"\ead{baris.kaya@omu.edu.tr}", r"\ead{baris.kaya@bil.omu.edu.tr}")
rep(r"\ead{mahmut.ozturk@omu.edu.tr}", r"\ead{mahmut.ozturk@bil.omu.edu.tr}")

# ---------- abstract wording (advisor a, b) ----------
rep("Bileşen çıkarma deneyleri, başarının büyük bölümünün görev ayrıştırma ve çok kameralı algılamadan kaynaklandığını göstermektedir.",
    "Yapılan denemeler neticesinde, başarı artışının büyük bölümünün iki kaynaktan geldiği görülmüştür: görev ayrıştırıcının dil modeline verdiği göreve özgü yerleşim talimatları ve üstü örtülü küplerin konumunun yan kameralardan ölçülmesi.")
rep("(154/180'e karşı 159/180; fark istatistiksel olarak anlamlı değildir, p = 0,332)",
    "(154/180'e karşı 159/180; kesin McNemar testi, p = 0,332)")
rep("ancak bu fark istatistiksel olarak anlamlı bulunmamıştır (p = 0,442).\n\\end{abstract}",
    "ancak bu fark istatistiksel olarak anlamlı bulunmamıştır (kesin McNemar testi, p = 0,442).\n\\end{abstract}")

# ---------- introduction (advisor c, d; R2 minor) ----------
rep(r"Masaüstü manipülasyonda doğal dil komutlarının güvenilir fiziksel hareketlere dönüştürülmesi henüz çözülmüş bir problem değildir \cite{billard2019trends,kroemer2021review}.",
    r"Robot manipülasyonunda doğal dil komutlarının güvenilir fiziksel hareketlere dönüştürülmesi henüz çözülmüş bir problem değildir \cite{billard2019trends,kroemer2021review}. Görsel-dil-eylem modelleri ve çok kipli algılama üzerine yapılan güncel derlemeler de gerçek dünya uygulamalarına geçişte genelleme ve algılama güvenilirliğinin açık sorunlar olarak sürdüğünü vurgulamaktadır \cite{kawaharazuka2025vla,uddin2026fusion}.")
rep("Birincisi, açık çevrim (open-loop) kod politikaları, yani kodu bir kez üretip sonucunu gözlemeden çalıştıran yöntemler, nesne konumunu yalnızca tepe kamerasının derinlik görüntüsünden kestirmektedir.",
    "Birincisi, bu çalışmada karşılaştırma için kullanılan açık çevrim (open-loop) kod politikası, yani kodu bir kez üretip sonucunu gözlemeden çalıştıran yöntem, tek kameralı biçimiyle nesne konumunu yalnızca tepe kamerasının derinlik görüntüsünden kestirmektedir.")
rep(r"Uzun girdilerde dil modelleri ortada kalan bilgiyi gözden kaçırabildiği için \cite{liu2024lost} bu öneriler hareket parametrelerini doğrudan değiştirmemekte ve konum hesaplarını bozabilmektedir.",
    "Bu öneriler hareket parametrelerini doğrudan değiştirmemekte, nasıl uygulanacakları dil modelinin yorumuna kalmaktadır. Bu nedenle bir öneri, göreve ait talimatla çeliştiğinde hatalı programlara yol açabilmektedir.")
rep("RoboTeach, mevcut bir LLM'i kural tabanlı görev ayrıştırma, çok kameralı algılama, kod denetimi ve geri bildirimli kalibrasyon ile bir araya getiren, eğitim gerektirmeyen bir sistemdir. Çalışmanın katkıları şunlardır:",
    "RoboTeach, mevcut bir LLM'i kural tabanlı görev ayrıştırma, çok kameralı algılama, kod denetimi, güvenli yükselme ve geri bildirimli kalibrasyon modülleriyle bir araya getiren, eğitim gerektirmeyen modüler bir çerçevedir. Modüller birbirinden bağımsız olarak açılıp kapatılabildiği için her birinin katkısı ayrı ayrı ölçülebilmektedir. Çalışmadaki tüm deneyler simülasyonda yürütülmüştür. Çalışmanın katkıları şunlardır:")
rep("""\\item
  üstü örtülü blokların konumunu yan kameralardan kestiren dört kameralı bir algılama yöntemi,
\\item
  hareket ayarlarını görev türüne göre güncelleyen ve simülatörden okunan gerçek konumlarla ayrıca denetlenen bir kalibrasyon döngüsü,
\\item
  her bileşenin katkısını ve kalibrasyonun hangi koşullarda gerekli olduğunu ayrı ayrı ölçen deneyler.""",
"""\\item
  üstü örtülü blokların konumunu yan kameralardan kestiren dört kameralı bir algılama yöntemi ile robotun engellerin ve kurulmuş kulelerin üzerinden geçmesini sağlayan otomatik güvenli yükselme,
\\item
  her modülün katkısını, dil modelinin ve görsel-dil hakemine dayalı kalibrasyonun hangi koşullarda katkı sağladığını, LLM içermeyen deterministik bir planlayıcı ve tekrarlı denemelerle ölçen bir değerlendirme,
\\item
  simülasyon ortamı, deney betikleri, istemler ve tüm sonuç dosyalarıyla birlikte açık erişimli bir uygulama.""")

# ---------- related work (R2: LLM+P, AutoTAMP, KnowNo, DoReMi, Socratic; R1: structured output) ----------
rep("Sistem, Code-as-Policies \\cite{liang2023cap} ve ProgPrompt \\cite{singh2023progprompt} yaklaşımlarını temel almakta ve bunları kod denetimi, sürtünmeli temas fiziği ve görev türüne göre tutulan kalibrasyon kayıtlarıyla genişletmektedir.",
    "Sistem, Code-as-Policies \\cite{liang2023cap} ve ProgPrompt \\cite{singh2023progprompt} yaklaşımlarını temel almakta ve bunları kod denetimi, sürtünmeli temas fiziği ve görev türüne göre tutulan kalibrasyon kayıtlarıyla genişletmektedir.\n\n"
    "Dil modelleri ile sembolik planlama arasında köprü kuran çalışmalar da bu çalışmayla yakından ilişkilidir. LLM+P \\cite{liu2023llmp} doğal dildeki problem tanımını PDDL'e çevirerek çözümü klasik bir planlayıcıya bırakmakta, AutoTAMP \\cite{chen2024autotamp} ise komutları sinyal zamansal mantık gibi biçimsel bir görev tanımına çevirip bir TAMP çözücüsüyle birlikte kullanmaktadır. KnowNo \\cite{ren2023knowno} uyumlu öngörü (conformal prediction) ile dil modeli planlayıcısının belirsiz kaldığı durumları belirleyerek kullanıcıdan yardım istemekte, DoReMi \\cite{guo2023doremi} ise plan ile yürütme arasındaki uyumsuzlukları bir görsel-dil modeliyle izleyerek yeniden planlama yapmaktadır. Socratic Models \\cite{zeng2023socratic} önceden eğitilmiş birden fazla modeli, dili ara temsil olarak kullanarak eğitim gerektirmeden birleştirmektedir. RoboTeach'in görev ayrıştırıcısı bu yaklaşımlardan daha dar bir ara temsil kullanmaktadır. Komut, genel bir planlama dili yerine altı görev türünden birine ve bu türdeki nesne rollerine eşlenmektedir. Bu tercih, yalnızca önceden tanımlanmış görev türlerinin kapsanması pahasına, aynı görev farklı sözcüklerle istendiğinde her zaman aynı temsile ulaşılmasını sağlamaktadır. Aynı temsilin bir dil modeline yapılandırılmış çıktı (örneğin bir JSON şeması) olarak ürettirilmesi de mümkündür. Bu çalışmada, görev temsilinin dil modelinin örnekleme değişkenliğinden etkilenmemesi için kural tabanlı ayrıştırma tercih edilmiştir.")

# ---------- 3.2 simulation (R1 3.2; R2 M5, M8; italic task names) ----------
rep("Yedi eklemli Franka Emika Panda robot kolu, 1,10 m $\\times$ 1,10 m boyutlarındaki bir masanın kenarına yerleştirilmiştir.",
    "Yedi eklemli Franka Emika Panda robot kolu, 1,10 m $\\times$ 1,10 m boyutlarındaki bir masanın kenarına yerleştirilmiştir. Masanın üst yüzeyi dünya koordinat sisteminde z = 0,42 m yüksekliktedir ve robot tabanı da bu yüksekliğe yerleştirilmiştir. Metinde verilen tüm konum ve yükseklikler bu koordinat sisteminde ve metre cinsindendir. Masaya oturan bir küpün merkezi z = 0,445 m yüksekliktedir.")
rep("Küplerin başlangıç konumları her denemede rastgele belirlenmektedir.",
    "Küplerin başlangıç konumları her denemede rastgele belirlenmektedir. Varsayılan ortamda küplerin sürtünme katsayısı 1,6, masanın sürtünme katsayısı 1,2'dir.")
rep("Sistem altı masaüstü görevinde sınanmıştır. Görevler, komutları ve başarı koşulları Tablo 1'de verilmektedir.",
    "Sistem altı masaüstü görevinde sınanmıştır: Tower (sıralı kule), Row (tek sıra), Diagonal (çapraz yerleştirme), Box (kutuya yerleştirme), Swap (istif sırasını değiştirme) ve Obstacle (engel üzerinden taşıma). Görev adları, depodaki kod ve sonuç dosyalarıyla tutarlı olması için İngilizce bırakılmış ve metinde italik yazılmıştır. Görevler, örnek komutlar ve başarı koşulları Tablo 1'de verilmektedir.")
rep("Dört küp tek sırada, aralarında 46--95 mm boşlukla durmaktadır.",
    "Dört küp masada tek bir doğru üzerinde durmaktadır. Ardışık küplerin merkezleri arasındaki uzaklık 46--95 mm, küplerin doğruya dik sapması en fazla 32 mm'dir.")
rep("Taşınan küp, referans küpe göre iki eksende de 35--115 mm kaymıştır.",
    "Komuttaki her küp çiftinde taşınan küp, referans küpe göre iki eksende de 35--115 mm kaymıştır ve iki küp de masada durmaktadır.")
rep("eğimi en fazla 0,35 radyan olmalıdır. Obstacle görevinde robotun duvara çarpıp çarpmadığı ayrıca denetlenmemekte, yalnızca son durum değerlendirilmektedir.\\end{minipage}",
    "eğimi en fazla 0,35 radyan olmalıdır. Bu eşikler yerleştirmedeki küçük kaymaları tolere etmek için seçilmiştir. 50 mm'lik bir küp için 32 mm gevşek bir eşik olduğundan, sonuçların eşiğe duyarlılığı 20 mm/0,20 rad ve 10 mm/0,10 rad eşikleriyle ayrıca incelenmiştir. Obstacle görevinde son durumun yanı sıra robotun ve taşınan küpün duvara temas edip etmediği de iki simülasyon adımında bir kaydedilmektedir.\\end{minipage}")

# ---------- 3.3 parsing (R2: kutu, Swap initial state) ----------
rep("Ayrıştırıcı yalnızca Türkçe ve İngilizce sözcükleri tanıdığı için başka dillerdeki komutlar doğru görev türüne atanamamaktadır.",
    "Başlangıçta üst üste duran küpler komuttaki ``zaten'', ``başlangıçta'' ya da ``already'' gibi ifadelerden çıkarılmaktadır. Komut başlangıç durumunu belirtmediğinde görev iki küplük bir Tower görevi olarak ele alınmakta ve iki adımlı ayrıştırma uygulanmamaktadır. Başlangıç durumunun algılamadan çıkarılması bu çalışmanın kapsamı dışında bırakılmıştır.\n\n"
    "Türkçede ``kutu'' sözcüğü hem küpler hem de hedef kap için kullanılabilmektedir (örneğin ``mavi kutuyu'' ve ``kahverengi kutunun içine''). Ayrıştırıcı bu çok anlamlılığı sözcüğün kendisine göre değil, çevresindeki yapıya göre çözmektedir. Bir renk sıfatıyla birlikte geçen ``kutu'' o renkteki küp olarak eşlenmekte, Box görev türü ise yalnızca ``içine'', ``kutuya'', ``kutunun içine'' ya da ``kaba'' gibi bir kap bildiren ifade bulunduğunda seçilmektedir. Bu kural, iki anlamın aynı cümlede yönelme ekiyle birlikte kullanıldığı (örneğin ``mavi kutuyu kırmızı kutuya koy'') komutlarda yanlış sonuç verebilir. Ayrıştırıcı yalnızca Türkçe ve İngilizce sözcükleri tanıdığı için başka dillerdeki komutlar doğru görev türüne atanamamaktadır.")

# ---------- 3.4 perception (R1 3.4, R2 M6, minor) ----------
rep("Kameralardan biri masanın tam üstünde, diğer üçü ise masanın ön, yan ve karşı köşelerinde eğik açıyla konumlandırılmıştır (Şekil 3a). Her kamerada nesneye ait pikseller renk eşikleriyle ayrılmakta ve her piksel, Denklem (1) ile üç boyutlu dünya koordinatına çevrilmektedir:",
    "Kameralardan biri çalışma alanının tam üstünde, diğer üçü ise çalışma alanına ön, yan ve karşı çapraz yönlerden eğik açıyla bakacak biçimde konumlandırılmıştır (Şekil 3a). Kameraların konumları, bakış noktaları, görüş açısı ve derinlik aralığı Ek A'da sayısal olarak verilmektedir. PyBullet'in doğrusal olmayan derinlik tamponu, kameranın yakın (0,1 m) ve uzak (3,0 m) kesme düzlemleri kullanılarak metrik derinliğe çevrilmektedir. Her kamerada nesneye ait pikseller renk eşikleriyle (Ek A) ayrılmakta ve her piksel, Denklem (1) ile üç boyutlu dünya koordinatına çevrilmektedir:")
rep("yüksekliği ise üst yüzeyin yüksekliğinden hesaplanmaktadır. Başka bir küpün altında kalan bir küpte tepe kamerası yeterli nokta görememektedir.",
    "yüksekliği ise üst yüzeyin yüksekliğinden hesaplanmaktadır. Tam görünen bir küp yüzü tepe kamerasında yaklaşık 870 nokta oluşturduğundan, 24 nokta eşiği bu sayının yaklaşık \\%3'üne karşılık gelmekte ve üzeri büyük ölçüde örtülmüş bir küpün kenarda kalan birkaç pikselinden konum hesaplanmasını önlemektedir. Başka bir küpün altında kalan bir küpte tepe kamerası yeterli nokta görememektedir.")
rep("Her yan kamera, gördüğü yüzeyin ortanca noktasını küpün yarı genişliği kadar kameradan uzaklaştırarak küpün merkezini Denklem (2) ile kestirmektedir:",
    "Her yan kamera, gördüğü yüzeyin ortanca noktasını yatay bakış doğrultusunda kameradan uzaklaştırarak küpün merkezini Denklem (2) ile kestirmektedir:")
rep("Burada \\(\\operatorname{med}(\\mathbf{P}_{xy})\\) görülen yüzey noktalarının yatay ortancasını, \\(\\mathbf{u}_{xy}\\) kameradan bu noktaya doğru birim vektörü ve \\(r = 25\\) mm küpün yarı genişliğini göstermektedir. Birden fazla yan kamera küpü gördüğünde, kestirimlerin ortancası alınmaktadır.",
    "Burada \\(\\operatorname{med}(\\mathbf{P}_{xy})\\) görülen yüzey noktalarının yatay ortancasını, \\(\\mathbf{u}_{xy}\\) kameradan bu noktaya doğru yatay düzlemde normalize edilmiş birim vektörü ve \\(r = 25\\) mm küpün yarı genişliğini göstermektedir. Birden fazla yan kamera küpü gördüğünde, kestirimlerin ortancası alınmaktadır. 0,82 katsayısı geliştirme sırasında ön denemelerle el ile seçilmiştir. Eğik bakan bir kamera küpün iki yüzünü birlikte gördüğü için görünen noktaların ortancası merkeze yarım genişlikten daha uzak kalmakta, bu nedenle katsayının en uygun değeri 1'den büyük olmaktadır. Sonradan yapılan bir ölçümde (60 sahne, üstü örtülü 120 küp, 360 yan görünüm) tahmini tam merkeze taşıyan katsayının ortancası 1,16 bulunmuş, yatay konum hatası 0,82 ile 8,5 mm, 1,2 ile 2,9 mm olarak ölçülmüştür (Ek A). Tüm deneyler 0,82 ile yürütüldüğü için raporlanan sonuçlar bu değere aittir.")
rep("(b) Üstü örtülü bir küpün merkezinin yan kameradan kestirilmesi.}",
    "(b) Üstü örtülü bir küpün merkezinin yan kameradan kestirilmesi (Denklem 2).}")

# ---------- 3.5 code generation, safe lift, controller (advisor e; R1 W3; R2 M8) ----------
rep("\\hypertarget{kod-uxfcretimi-ve-guxfcvenli-yuxfcruxfctme}{%\n\\subsection{Kod Üretimi ve Güvenli Yürütme}",
    "\\hypertarget{kod-uxfcretimi-ve-guxfcvenli-yuxfcruxfctme}{%\n\\subsection{Kod Üretimi, Kod Denetimi ve Güvenli Yükselme}")
rep("Kod üretiminde gpt-6-luna modeli kullanılmıştır. Modele nesnelerin",
    "Kod üretiminde OpenAI API üzerinden \\texttt{gpt-6-luna} modeli kullanılmıştır (erişim: Kasım--Aralık 2026). Model sıcaklık (temperature) parametresini kabul etmediği için akıl yürütme düzeyi ``low'', yanıt sınırı 1.200 token olarak ayarlanmıştır. Model ayarlarının tamamı Ek A'da, istem şablonları Ek B'de verilmektedir. Modele nesnelerin")
rep("Döngü, koşul, modül içe aktarma ve bu beş komut dışındaki fonksiyon çağrılarını içeren programlar reddedilmektedir.",
    "Döngü, koşul, modül içe aktarma ve bu beş komut dışındaki fonksiyon çağrılarını içeren programlar reddedilmektedir. Reddedilen bir program çalıştırılmamakta ve deneme başarısız sayılmaktadır. Yalnızca boş dönen yanıtlar için istek, her seferinde yanıt sınırı 250 token artırılarak en fazla beş kez yinelenmektedir. Komutların tam imzaları Ek A'da verilmektedir.")
rep("Otomatik güvenli yükselme açık olduğunda, robot 35 mm'den uzun her yatay hareketten önce,",
    "Güvenli yükselme, robotun yatay hareketlerden önce sahnede algılanan en yüksek nesnenin üzerine çıkmasını sağlayan ve dil modelinin ürettiği koddan bağımsız olarak hareket komutlarının içinde uygulanan bir kuraldır. Bu kural açık olduğunda robot, 35 mm'den uzun her yatay hareketten önce,")
rep("Burada \\(z_{\\text{geçiş}}\\) hareket ayarlarındaki geçiş yüksekliğini, \\(z_{\\text{en yüksek}}\\) algılanan en yüksek nesnenin üst yüzeyini, \\(z_{\\text{hedef}}\\) ise hareketin hedef yüksekliğini metre cinsinden göstermektedir.",
    "Burada \\(z_{\\text{geçiş}}\\) hareket ayarlarındaki geçiş yüksekliğini, \\(z_{\\text{en yüksek}}\\) algılanan en yüksek nesnenin üst yüzeyini, \\(z_{\\text{hedef}}\\) ise hareketin hedef yüksekliğini metre cinsinden göstermektedir. Denklemdeki 0,47 m masaya oturan bir küpün üst yüzeyine, 0,82 m üst sınırı ise masanın 40 cm üzerine karşılık gelmektedir. 0,11 m ve 0,085 m payları ile 0,82 m üst sınırı tasarım sırasında el ile seçilmiştir.")
rep("""Hedef eklem açıları ters kinematikle çözülmekte ve robot bu açılara beşinci dereceden minimum sarsıntılı bir zaman profiliyle götürülmektedir \\cite{flash1985coordination}. Her eklem, Denklem (4)'teki oransal-türevsel (proportional-derivative, PD) denetleyici ile 240 Hz'de kontrol edilmektedir:

\\begin{equation}
s(\\tau) = 10\\tau^3 - 15\\tau^4 + 6\\tau^5, \\qquad \\mathbf{u}(t) = K_p\\big(\\mathbf{q}_{\\text{ref}}(t) - \\mathbf{q}(t)\\big) - K_d\\,\\dot{\\mathbf{q}}(t)
\\label{eq:4}
\\end{equation}

Burada \\(\\tau \\in [0, 1]\\) normalize edilmiş zamanı, \\(\\mathbf{q}\\) eklem açılarını, \\(\\mathbf{q}_{\\text{ref}}\\) hedef yörüngeyi, \\(K_p\\) ve \\(K_d\\) ise denetleyici kazançlarını göstermektedir.""",
"""Hedef eklem açıları ters kinematikle çözülmekte ve robot bu açılara beşinci dereceden minimum sarsıntılı bir zaman profiliyle götürülmektedir \\cite{flash1985coordination}. Profil, her simülasyon adımında Denklem (4) ile bir ara hedef eklem açısı üretmektedir:

\\begin{equation}
s(\\tau) = 10\\tau^3 - 15\\tau^4 + 6\\tau^5, \\qquad \\mathbf{q}_{\\text{ref}}(t) = \\mathbf{q}_0 + s(t/T)\\,\\big(\\mathbf{q}_{\\text{hedef}} - \\mathbf{q}_0\\big)
\\label{eq:4}
\\end{equation}

Burada \\(\\tau = t/T \\in [0, 1]\\) normalize edilmiş zamanı, \\(T\\) hareket süresini, \\(\\mathbf{q}_0\\) ve \\(\\mathbf{q}_{\\text{hedef}}\\) ise başlangıç ve hedef eklem açılarını göstermektedir. Ara hedefler PyBullet'in konum denetimi kipine (POSITION\\_CONTROL) verilmektedir. Bu kipte eklem motorları bir kısıt olarak çözülmekte, konum hatası 0,28 ve hız hatası 1,05 kazançlarıyla ağırlıklandırılmakta, motor torku ilk dört eklemde 240 N$\\cdot$m, son üç eklemde 140 N$\\cdot$m ile sınırlandırılmaktadır. Yerçekimi yükü bu motor kısıtı tarafından tork sınırları içinde karşılandığı için ayrı bir yerçekimi telafisi terimi kullanılmamaktadır. Bir hareket parçasının süresi \\(T\\), hareketin türüne göre 85--160 simülasyon adımı (0,35--0,67 s) arasındadır ve her parçanın sonunda robot 35 adım boyunca hedef duruşta tutulmaktadır.""")

# ---------- 3.6 judge and calibration (R1 3.6, R2 M3, M7) ----------
rep("Hakem olarak gpt-4.1 modeli kullanılmıştır. Hakeme sahnenin ön, üst ve yan kameralardan alınan görüntüleri ile algılanan nesne konumları verilmekte ve hakemden görevin başarılı olup olmadığına ilişkin bir karar ile hata türü istenmektedir.",
    "Kalibrasyonda simülatör yerine bir VLM hakeminin kullanılmasının nedeni, sistem gerçek bir robota aktarıldığında nesnelerin gerçek konumlarının bilinmeyecek olmasıdır. Simülatörden okunan gerçek konumlar yalnızca değerlendirme denemelerinde ve hakem kararlarının denetiminde kullanılmaktadır. Hakem olarak sıcaklık 0 ile \\texttt{gpt-4.1} modeli kullanılmıştır. Bu model, 4.6. Bölüm'de gpt-6-luna'ya göre daha fazla hatalı onay vermekle birlikte kararlarını yaklaşık yarı sürede vermektedir. Hakem seçiminin kalibrasyona etkisi, gpt-6-luna hakemiyle yeniden yapılan kalibrasyonla ayrıca incelenmiştir. Hakeme ön, üst ve yan kameraların görüntüleri tek bir görüntüde yan yana birleştirilerek verilmektedir. Karşı kamera, yan kamerayla büyük ölçüde aynı bölgeyi gördüğü için hakem görüntüsüne eklenmemiştir. Hakeme ayrıca algılanan nesne konumları verilmektedir. Bu nedenle algılama hataları hakem kararına da taşınabilmektedir; konum bilgisi verilmeyen hakemin doğruluğu 4.6. Bölüm'de ayrıca ölçülmüştür. Hakemden görevin başarılı olup olmadığına ilişkin bir karar ile hata türü istenmektedir.")
rep("Kayıtlar görev türüne göre tutulduğu için, aynı görev farklı sözcüklerle istendiğinde de aynı kayıt kullanılmaktadır.",
    "Kayıtlar görev türüne göre tutulduğu için, aynı görev farklı sözcüklerle istendiğinde de aynı kayıt kullanılmaktadır. Tablo 2'deki değerler ön denemelerde el ile belirlenmiştir. Hizalama hatası ve kutu kenarı düzeltmeleri, başlangıç ayarlarında zaten bulunan değerleri (62 mm aralık ve kutu içindeki üç yerleşim noktası) yazdığı için hareket ayarlarını değiştirmemekte, yalnızca ilgili düzeltme kuralını eklemektedir. Kalibrasyon bu yönüyle bir eniyileme yöntemi değil, hata türüne göre önceden tanımlanmış düzeltmeleri uygulayan bir başvuru tablosudur. Görünmeyen küp düzeltmesindeki yeniden ölçüm, kolun her bırakmadan sonra kameraları kapatmayan başlangıç duruşuna dönmesini gerektirdiği ve deneme süresini uzattığı için varsayılan olarak kapalıdır.")

# ---------- 4.1 evaluation (advisor f; R2 minor) ----------
rep("Her görev için 30 farklı rastgele başlangıç sahnesi kullanılmış ve tüm yöntemler aynı 180 sahnede sınanmıştır.",
    "Her görev için 30 farklı rastgele başlangıç sahnesi kullanılmıştır. Altı görevle birlikte toplam 180 sahne oluşmakta ve tüm yöntemler bu 180 sahnenin her birinde aynı başlangıç konumlarıyla sınanmaktadır.")
rep("derinlik ölçümlerine 3 mm gürültü eklenmiş",
    "derinlik ölçümlerine sıfır ortalamalı ve 3 mm standart sapmalı Gauss gürültüsü eklenmiş")
rep("p değeri 0,05'in altında olan farklar istatistiksel olarak anlamlı kabul edilmiştir.",
    "p değeri 0,05'in altında olan farklar istatistiksel olarak anlamlı kabul edilmiştir. Görev düzeyinde yapılan çoklu karşılaştırmalarda p değerleri Holm--Bonferroni yöntemiyle düzeltilmiştir. Anlamlı bulunmayan farklar, iki yöntemin eşdeğer olduğu biçiminde değil, farkın güven aralığıyla birlikte yorumlanmıştır. Dil modelinin örnekleme değişkenliğini ölçmek için ana yöntemler aynı 180 sahnede üç kez bağımsız olarak çalıştırılmış ve sonuçlar ortalama $\\pm$ standart sapma olarak da verilmiştir.")

# ---------- 4.2 heading (advisor g) + equivalence wording (R2) ----------
rep("\\subsection{Ana Sonuçlar}", "\\subsection{Yöntemlerin Karşılaştırılması}")
rep("Diagonal görevinde ise iki yöntem arasında belirgin bir fark gözlenmemiştir (26'ya karşı 25).",
    "Diagonal görevinde iki yöntemin başarısı birbirine yakın kalmıştır (26'ya karşı 25).")
rep("Bu sonuç, güvenli yükselmenin düşük geçiş yüksekliğinin etkisini zaten ortadan kaldırdığını göstermektedir.",
    "Farkın güven aralığı sıfırı içerdiği için bu deney kalibrasyonun bir katkısını göstermemektedir. Güvenli yükselmenin, düşük geçiş yüksekliğinin yol açtığı hataların büyük bölümünü zaten önlemesi olası bir açıklamadır.")

# ---------- 4.5 other shapes r (R2 minor), Table 5 unit (R2 M6) ----------
rep("48 mm çapında bir silindirde 4,6 mm, 96 mm uzunluğunda bir prizmada 4,7 mm hata ölçülmüş",
    "Bu deneyde algılama yöntemine nesnenin şekli verilmemiş ve Denklem (2)'de küp için kullanılan r = 25 mm değeri kullanılmıştır. 48 mm çapında bir silindirde 4,6 mm, 96 mm uzunluğunda bir prizmada 4,7 mm hata ölçülmüş")
rep("Derinlik gürültüsü koşulunda derinlik ölçümlerine 3 mm standart sapmalı gürültü eklenmiştir.",
    "Oranlar nesne başına ölçümler üzerinden hesaplanmıştır: görünür koşulda 30 sahnede altı nesne (180 ölçüm), örtülü koşulda 30 sahnede iki örtülü küp (60 ölçüm). Derinlik gürültüsü koşulunda derinlik ölçümlerine sıfır ortalamalı ve 3 mm standart sapmalı Gauss gürültüsü eklenmiştir.")

# ---------- 5 discussion / limitations (advisor h, i; R2 M7, M8, M9) ----------
rep("Kalibrasyonun katkısı ise sınırlı kalmıştır.",
    "Bu iki bileşenin aksine, görsel-dil hakemine dayalı kalibrasyonun katkısı sınırlı kalmıştır.")
rep("Birincisi, tüm deneyler PyBullet simülasyonunda yürütülmüş, sistem gerçek bir robot üzerinde sınanmamıştır. Gerçek ortamda simülasyonda bulunmayan sensör gürültüsü, aydınlatma değişimleri, kamera kalibrasyon hataları ve parmak esnemesi gibi etkiler bulunmaktadır. Gerçek Franka Emika Panda robotuna geçişte renk eşiklerine dayalı nesne ayırma yerine görsel-dil özelliklerine dayalı bir yöntem \\cite{radford2021clip} kullanılması, kameraların robota göre kalibre edilmesi ve her görev için en az 30 denemelik bir doğrulama yapılması gerekmektedir. İkincisi, Obstacle görevinde robotun duvara çarpıp çarpmadığı denetlenmemekte, yalnızca son durum değerlendirilmektedir.",
    "Birincisi, tüm deneyler PyBullet simülasyonunda yürütülmüştür ve bulgular sınanan simülasyon koşullarıyla sınırlıdır. Sistemin gerçek bir robot üzerinde doğrulanması sonraki çalışmaların konusudur. İkincisi, görev türüne özgü yerleşim talimatları her görev türü için el ile yazılmıştır ve ayrıştırıcının doğruluğu yazarların hazırladığı komut ifadeleriyle ölçülmüştür. Bağımsız kişilerce yazılmış ifadelerle bir sınama yapılmamıştır.")
rep("Dördüncüsü, gpt-4.1 ve gpt-6-luna hem model ailesi hem de akıl yürütme yeteneği bakımından farklı olduğu için, Tablo 6'daki farkın bu iki etkenden hangisinden kaynaklandığı ayırt edilememektedir.",
    "Dördüncüsü, gpt-4.1 ve gpt-6-luna aynı sağlayıcının GPT ailesindendir ve gpt-6-luna kod üretiminde de kullanıldığı için kendi ürettiği programların sonuçlarını değerlendirmektedir. Bu nedenle aynı aileden kaynaklanan bir yanlılık \\cite{zheng2023judging} dışlanamamaktadır. Farklı bir sağlayıcıya ait ya da açık ağırlıklı bir modelle karşılaştırma yapılmamıştır. Kod üretiminde ve hakemde kapalı ve sürekli güncellenen modeller kullanıldığı için model sürümleri değiştiğinde sonuçlar farklılaşabilir. Bu nedenle model tanımlayıcıları, erişim tarihleri ve tüm istemler Ek A ve Ek B'de verilmiştir.")

# ---------- 6 conclusion (advisor j) ----------
rep("Bu çalışmada, doğal dil komutlarını robot hareketine dönüştüren ve eğitim gerektirmeyen RoboTeach sistemi sunulmuştur.",
    "Bu çalışmada, doğal dil komutlarını robot hareketine dönüştüren ve eğitim gerektirmeyen modüler RoboTeach çerçevesi sunulmuştur. Çerçeve; görev ayrıştırma, çok kameralı algılama, kod üretimi ve denetimi, güvenli yükselme ve kalibrasyon modüllerinden oluşmaktadır. Modüller birbirinden bağımsız olarak açılıp kapatılabildiği için her birinin katkısı ayrı ayrı ölçülebilmektedir.")
rep("Bulgular altı görev türü ve sınanan simülasyon koşullarıyla sınırlıdır.",
    "Bulgular altı görev türü ve sınanan simülasyon koşullarıyla sınırlıdır. Çerçevenin kodu, deney betikleri ve sonuç dosyaları açık erişimle paylaşılmıştır. Bu sayede yeni görev türleri, farklı dil modelleri ve gerçek robot üzerinde doğrulama aynı yapı üzerinde sınanabilecektir.")

# ---------- declarations ----------
rep("\\textbf{Üretken yapay zek\\^{a} kullanımı:} {[}Yazarlar tarafından doldurulacaktır.{]}",
    "\\textbf{Üretken yapay zek\\^{a} kullanımı:} Bu çalışmanın hazırlanmasında yazarlar, metnin dil düzenlemesinde ve deney betiklerinin geliştirilmesinde Claude (Anthropic) aracından yararlanmıştır. Araç kullanıldıktan sonra yazarlar içeriği gözden geçirip düzenlemiş ve yayının içeriğinden tam sorumluluk üstlenmiştir. Yöntemin parçası olan dil modelleri (gpt-6-luna ve gpt-4.1) 3. Bölüm'de ve Ek A'da tanımlanmaktadır.")

# ---------- appendices before bibliography ----------
rep("\\bibliographystyle{elsarticle-num}", "\\input{ekler_tr}\n\n\\bibliographystyle{elsarticle-num}")

# ---------- italic task names in body ----------
head, body = s.split("\\end{frontmatter}", 1)
names = r"(?<![\\\w{/_-])(Tower|Row|Diagonal|Box|Swap|Obstacle)(?![\w}_-])"
out = []
for line in body.split("\n"):
    if any(k in line for k in ("\\includegraphics", "\\label", "\\hypertarget", "\\input")):
        out.append(line); continue
    out.append(re.sub(names, r"\\textit{\1}", line))
s = head + "\\end{frontmatter}" + "\n".join(out)

open(path, "w", encoding="utf-8").write(s)
print("ok")
