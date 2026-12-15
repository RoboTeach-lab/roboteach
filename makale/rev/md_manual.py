"""Second pass for makale_tr_v2.md: edits that rev_md.py cannot translate automatically,
the new reference list, appendices, figure paths and italic task names.

Usage: python md_manual.py makale_tr_v2.md citemap.json ekler_taslak.md
"""
import json
import re
import sys

md_path, map_path, ek_path = sys.argv[1:4]
md = open(md_path, encoding="utf-8").read()
cm = json.load(open(map_path))
old_num, new_num = cm["old"], cm["new"]
N = lambda k: new_num[k]


def rep(old, new):
    global md
    c = md.count(old)
    if c != 1:
        raise SystemExit(f"[{c}x] {old[:100]!r}")
    md = md.replace(old, new)


rep('title: "RoboTeach: Dil Güdümlü Robotik Manipülasyonda Yapılandırılmış Görev Temellendirmesi, Çok Kameralı Algılama ve Geri Bildirimli Kalibrasyon"',
    'title: "RoboTeach: Simülasyonda Dil Güdümlü Robot Manipülasyonu için Yapılandırılmış Görev Ayrıştırma ve Çok Kameralı Algılama"')
rep("E-posta: muhammedemin.celik@omu.edu.tr, baris.kaya@omu.edu.tr, mahmut.ozturk@omu.edu.tr, ismail.iseri@omu.edu.tr",
    "E-posta: emin.celik@bil.omu.edu.tr, baris.kaya@bil.omu.edu.tr, mahmut.ozturk@bil.omu.edu.tr, ismail.iseri@omu.edu.tr")
rep("ancak bu fark istatistiksel olarak anlamlı bulunmamıştır (p = 0,442).\n",
    "ancak bu fark istatistiksel olarak anlamlı bulunmamıştır (kesin McNemar testi, p = 0,442).\n")
rep("""- üstü örtülü blokların konumunu yan kameralardan kestiren dört kameralı bir algılama yöntemi,
- hareket ayarlarını görev türüne göre güncelleyen ve simülatörden okunan gerçek konumlarla ayrıca denetlenen bir kalibrasyon döngüsü,
- her bileşenin katkısını ve kalibrasyonun hangi koşullarda gerekli olduğunu ayrı ayrı ölçen deneyler.""",
"""- üstü örtülü blokların konumunu yan kameralardan kestiren dört kameralı bir algılama yöntemi ile robotun engellerin ve kurulmuş kulelerin üzerinden geçmesini sağlayan otomatik güvenli yükselme,
- her modülün katkısını, dil modelinin ve görsel-dil hakemine dayalı kalibrasyonun hangi koşullarda katkı sağladığını, LLM içermeyen deterministik bir planlayıcı ve tekrarlı denemelerle ölçen bir değerlendirme,
- simülasyon ortamı, deney betikleri, istemler ve tüm sonuç dosyalarıyla birlikte açık erişimli bir uygulama.""")
rep("eğimi en fazla 0,35 radyan olmalıdır. Obstacle görevinde robotun duvara çarpıp çarpmadığı ayrıca denetlenmemekte, yalnızca son durum değerlendirilmektedir.",
    "eğimi en fazla 0,35 radyan olmalıdır. Bu eşikler yerleştirmedeki küçük kaymaları tolere etmek için seçilmiştir. 50 mm'lik bir küp için 32 mm gevşek bir eşik olduğundan, sonuçların eşiğe duyarlılığı 20 mm/0,20 rad ve 10 mm/0,10 rad eşikleriyle ayrıca incelenmiştir. Obstacle görevinde son durumun yanı sıra robotun ve taşınan küpün duvara temas edip etmediği de iki simülasyon adımında bir kaydedilmektedir.")
rep("Burada med(**P**~*xy*~) görülen yüzey noktalarının yatay ortancasını, **u**~*xy*~ kameradan bu noktaya doğru birim vektörü ve *r* = 25 mm küpün yarı genişliğini göstermektedir. Birden fazla yan kamera küpü gördüğünde, kestirimlerin ortancası alınmaktadır.",
    "Burada med(**P**~*xy*~) görülen yüzey noktalarının yatay ortancasını, **u**~*xy*~ kameradan bu noktaya doğru yatay düzlemde normalize edilmiş birim vektörü ve *r* = 25 mm küpün yarı genişliğini göstermektedir. Birden fazla yan kamera küpü gördüğünde, kestirimlerin ortancası alınmaktadır. 0,82 katsayısı geliştirme sırasında el ile verilmiş bir tahmindir. Sistem bu değerle çalıştığı için katsayı sistematik olarak ayarlanmamış, değerlendirme sahneleri de seçiminde kullanılmamıştır. Eğik bakan bir kamera küpün iki yüzünü birlikte gördüğü için görünen noktaların ortancası merkeze yarım genişlikten daha uzak kalmakta, bu nedenle katsayının en uygun değeri 1'den büyük olmaktadır. Sonradan yapılan bir ölçümde (60 sahne, üstü örtülü 120 küp, 360 yan görünüm) tahmini tam merkeze taşıyan katsayının ortancası 1,16 bulunmuş, yatay konum hatası 0,82 ile 8,5 mm, 1,2 ile 2,9 mm olarak ölçülmüştür (Ek A). Tüm deneyler 0,82 ile yürütüldüğü için raporlanan sonuçlar bu değere aittir.")
rep("![Şekil 3. (a) Kameraların çalışma alanındaki yerleşimi. (b) Üstü örtülü bir küpün merkezinin yan kameradan kestirilmesi.](figures_v2/fig3_cameras.png)",
    "![Şekil 3. (a) Kameraların çalışma alanındaki yerleşimi. (b) Üstü örtülü bir küpün merkezinin yan kameradan kestirilmesi (Denklem 2).](figures_v2_tr/fig3_cameras.png)")
rep("![Şekil 1. Sistem çalışma mimarisi.](figures_v2/fig1_architecture.png)",
    "![Şekil 1. Sistem mimarisi. AST denetiminden geçemeyen program çalıştırılmamakta, güvenli yükselme ise yürütme sırasında hareket komutlarının içinde uygulanmaktadır. Kalibrasyon kayıtları yalnızca kalibrasyon iterasyonlarında güncellenmektedir.](figures_v2_tr/fig1_architecture.png)")
rep("## 3.5. Kod Üretimi ve Güvenli Yürütme", "## 3.5. Kod Üretimi, Kod Denetimi ve Güvenli Yükselme")
rep("Burada *z*~geçiş~ hareket ayarlarındaki geçiş yüksekliğini, *z*~en\\ yüksek~ algılanan en yüksek nesnenin üst yüzeyini, *z*~hedef~ ise hareketin hedef yüksekliğini metre cinsinden göstermektedir.",
    "Burada *z*~geçiş~ hareket ayarlarındaki geçiş yüksekliğini, *z*~en\\ yüksek~ algılanan en yüksek nesnenin üst yüzeyini, *z*~hedef~ ise hareketin hedef yüksekliğini metre cinsinden göstermektedir. Denklemdeki 0,47 m masaya oturan bir küpün üst yüzeyine, 0,82 m üst sınırı ise masanın 40 cm üzerine karşılık gelmektedir. 0,11 m ve 0,085 m payları ile 0,82 m üst sınırı tasarım sırasında el ile seçilmiştir.")
rep(f"götürülmektedir [{N('flash1985coordination')}]. Her eklem, Denklem (4)'teki oransal-türevsel (proportional-derivative, PD) denetleyici ile 240 Hz'de kontrol edilmektedir:",
    f"götürülmektedir [{N('flash1985coordination')}]. Profil, her simülasyon adımında Denklem (4) ile bir ara hedef eklem açısı üretmektedir:")
rep("![](figures_v2/eq4.png){width=6.0in}", "![](figures_v2_tr/eq4.png){width=6.0in}")
rep("Burada *τ* ∈ [0, 1] normalize edilmiş zamanı, **q** eklem açılarını, **q**~ref~ hedef yörüngeyi, *K*~p~ ve *K*~d~ ise denetleyici kazançlarını göstermektedir.",
    "Burada *τ* = *t*/*T* ∈ [0, 1] normalize edilmiş zamanı, *T* hareket süresini, **q**~0~ ve **q**~hedef~ ise başlangıç ve hedef eklem açılarını göstermektedir. Ara hedefler PyBullet'in konum denetimi kipine (POSITION_CONTROL) verilmektedir. Bu kipte eklem motorları bir kısıt olarak çözülmekte, konum hatası 0,28 ve hız hatası 1,05 kazançlarıyla ağırlıklandırılmakta, motor torku ilk dört eklemde 240 N·m, son üç eklemde 140 N·m ile sınırlandırılmaktadır. Yerçekimi yükü bu motor kısıtı tarafından tork sınırları içinde karşılandığı için ayrı bir yerçekimi telafisi terimi kullanılmamaktadır. Bir hareket parçasının süresi *T*, hareketin türüne göre 85–160 simülasyon adımı (0,35–0,67 s) arasındadır ve her parçanın sonunda robot 35 adım boyunca hedef duruşta tutulmaktadır.")
rep("## 4.2. Ana Sonuçlar", "## 4.2. Yöntemlerin Karşılaştırılması")
rep("**Üretken yapay zekâ kullanımı:** [Yazarlar tarafından doldurulacaktır.]",
    "**Üretken yapay zekâ kullanımı:** Bu çalışmanın hazırlanmasında yazarlar, metnin dil düzenlemesinde ve deney betiklerinin geliştirilmesinde Claude (Anthropic) aracından yararlanmıştır. Araç kullanıldıktan sonra yazarlar içeriği gözden geçirip düzenlemiş ve yayının içeriğinden tam sorumluluk üstlenmiştir. Yöntemin parçası olan dil modelleri (gpt-6-luna ve gpt-4.1) 3. Bölüm'de ve Ek A'da tanımlanmaktadır.")
rep("(Tower, Swap, Obstacle)", "(Tower, Swap, Obstacle)")  # keeps check that the note exists once

# --- appendices from the draft, before the references ---
ek = open(ek_path, encoding="utf-8").read().strip()
ek = ek.replace("Yan kamera tahminindeki 0,82 katsayısı ön denemelerle seçilmiştir.",
                "Yan kamera tahminindeki 0,82 katsayısı geliştirme sırasında el ile verilmiş bir tahmindir ve sistem bu değerle çalıştığı için sistematik olarak ayarlanmamıştır.")
ek = ek.replace("(Bölüm 4.x)", "(4. Bölüm)").replace("(Bölüm 4)", "(4. Bölüm)")
body, refs = md.split("\n# Kaynaklar", 1)

# --- italic task names in body (not headings, image paths or code) ---
names = r"(?<![\w*/_\[-])(Tower|Row|Diagonal|Box|Swap|Obstacle)(?![\w*_\]-])"
head_end = body.index("# 1. Giriş")
lines = body[head_end:].split("\n")
for i, ln in enumerate(lines):
    if ln.startswith("#") or "](figures" in ln and not ln.startswith("![Şekil"):
        continue
    if ln.startswith("!["):
        cap, rest = ln.split("](", 1)
        lines[i] = re.sub(names, r"*\1*", cap) + "](" + rest
        continue
    lines[i] = re.sub(names, r"*\1*", ln)
body = body[:head_end] + "\n".join(lines)

# --- reference list in the new order ---
old_entries = dict((int(n), t) for n, t in re.findall(r"^\[(\d+)\] (.*)$", refs, re.M))
by_key = {k: old_entries[n] for k, n in old_num.items()}
fix = {
    "kim2024openvla": ("doi: 10.48550/arXiv.2406.09246.", "[Online]. Available: https://proceedings.mlr.press/v270/kim25c.html"),
    "ghosh2024octo": ("in *Proc. Robot.: Sci. Syst. (RSS)*, 2024,", "in *Robotics: Science and Systems XX*, 2024,"),
    "black2025pi0": ("in *Proc. Robot.: Sci. Syst. (RSS)*, 2025,", "in *Robotics: Science and Systems XXI*, 2025,"),
    "huang2024rekep": ("doi: 10.48550/arXiv.2409.01652.", "[Online]. Available: https://proceedings.mlr.press/v270/huang25g.html"),
    "kim2025openvlaoft": ("in *Proc. Robot.: Sci. Syst. (RSS)*, 2025, doi: 10.48550/arXiv.2502.19645.", "in *Robotics: Science and Systems XXI*, 2025, doi: 10.15607/RSS.2025.XXI.017."),
    "chi2024diffusion": ("pp. 1684–1704, 2024,", "pp. 1684–1704, 2025,"),
    "duan2025aha": ("doi: 10.48550/arXiv.2410.00371.", "[Online]. Available: https://proceedings.iclr.cc/paper_files/paper/2025/hash/70a06501001e1820fd1eb9ee821302d2-Abstract-Conference.html"),
    "feng2025reflectvlm": ("doi: 10.48550/arXiv.2502.16707.", "[Online]. Available: https://proceedings.mlr.press/v305/feng25b.html"),
    "rocamonde2024vlmrm": ("(ICLR)*, 2024.", "(ICLR)*, 2024. [Online]. Available: https://openreview.net/forum?id=N0I2RtD8je"),
}
for k, (a, b) in fix.items():
    assert by_key[k].count(a) == 1, (k, a)
    by_key[k] = by_key[k].replace(a, b)
by_key.update({
    "kawaharazuka2025vla": 'K. Kawaharazuka, J. Oh, J. Yamada, I. Posner, and Y. Zhu, "Vision-language-action models for robotics: A review towards real-world applications," *IEEE Access*, vol. 13, pp. 162467–162504, 2025, doi: 10.1109/ACCESS.2025.3609980.',
    "uddin2026fusion": 'M. Ud Din, W. Akram, L. Saad Saoud, J. Rosell, and I. Hussain, "Multimodal fusion with vision-language-action models for robotic manipulation: A systematic review," *Inf. Fusion*, vol. 129, Art. no. 104062, 2026, doi: 10.1016/j.inffus.2025.104062.',
    "liu2023llmp": 'B. Liu et al., "LLM+P: Empowering large language models with optimal planning proficiency," arXiv preprint arXiv:2304.11477, 2023.',
    "chen2024autotamp": 'Y. Chen, J. Arkin, C. Dawson, Y. Zhang, N. Roy, and C. Fan, "AutoTAMP: Autoregressive task and motion planning with LLMs as translators and checkers," in *Proc. IEEE Int. Conf. Robot. Autom. (ICRA)*, 2024, pp. 6695–6702.',
    "ren2023knowno": 'A. Z. Ren et al., "Robots that ask for help: Uncertainty alignment for large language model planners," in *Proc. 7th Conf. Robot Learn. (CoRL)*, vol. 229, 2023, pp. 661–682.',
    "guo2023doremi": 'Y. Guo, Y.-J. Wang, L. Zha, and J. Chen, "DoReMi: Grounding language model by detecting and recovering from plan-execution misalignment," arXiv preprint arXiv:2307.00329, 2023.',
    "zeng2023socratic": 'A. Zeng et al., "Socratic models: Composing zero-shot multimodal reasoning with language," in *Proc. Int. Conf. Learn. Represent. (ICLR)*, 2023.',
})
inv = sorted(new_num.items(), key=lambda kv: kv[1])
new_refs = "\n\n".join(f"[{n}] {by_key[k]}" for k, n in inv)
md = body.rstrip() + "\n\n" + ek + "\n\n# Kaynaklar\n\n" + new_refs + "\n"
open(md_path, "w", encoding="utf-8").write(md)
print("md ok", len(inv), "refs")
