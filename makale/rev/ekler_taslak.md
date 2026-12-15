# Ek A. Model, Parametre ve Ortam Ayrıntıları

**Dil modelleri.** Kod üretiminde OpenAI'nin `gpt-6-luna` modeli, OpenAI Chat Completions API üzerinden kullanılmıştır (erişim: Kasım–Aralık 2026). Model akıl yürütme adımı üreten bir model olduğu için sıcaklık (temperature) ve top-p parametrelerini kabul etmemektedir. Akıl yürütme düzeyi "low", yanıt üst sınırı 1.200 token olarak ayarlanmıştır. Yanıt boş dönerse istek en fazla beş kez, her denemede üst sınır 250 token artırılarak yinelenmiştir. API rastgele tohum (seed) parametresi desteklemediği için tekrarlanabilirlik, aynı sahnelerde yapılan bağımsız tekrarlarla ölçülmüştür (Bölüm 4). Görsel-dil hakemi olarak `gpt-4.1` modeli sıcaklık 0 ve 300 token yanıt sınırıyla kullanılmıştır. Hakem karşılaştırmasında ve yeniden tasarlanan kalibrasyonda (Bölüm 4.x) `gpt-6-luna` hakem olarak da kullanılmıştır.

**Koordinat sistemi ve yükseklikler.** Tüm konumlar dünya koordinatlarında ve metre cinsinden verilmiştir. Masanın üst yüzeyi z = 0,42 m yüksekliktedir ve robot tabanı da bu yüksekliğe yerleştirilmiştir. Masaya oturan bir küpün merkezi z = 0,445 m'dedir. Buna göre Denklem 3'teki 0,47 m küpün üst yüzeyine, varsayılan geçiş yüksekliği 0,56 m masanın 14 cm üzerine, 0,82 m sınırı ise masanın 40 cm üzerine karşılık gelmektedir. Engel duvarı masadan 11 cm yükselmektedir (üst kenarı z = 0,53 m).

**Kameralar.** Dört kameranın tamamı 640 × 480 çözünürlükte, 60° dikey görüş açısıyla ve 0,1–3,0 m derinlik aralığında görüntü almaktadır. Kamera konumları (göz → hedef, m): tepe [0,16; 0; 1,15] → [0,16; 0; 0,44]; ön [0,68; −0,48; 0,86] → [0,16; 0; 0,45]; yan [0,16; 0,78; 0,86] → [0,16; 0; 0,45]; karşı [0,68; 0,48; 0,84] → [0,16; 0; 0,45].

**Renk eşikleri.** Nesne pikselleri RGB kanallarına uygulanan eşiklerle ayrılmıştır: kırmızı R > 120, R > 2,1G, R > 2,1B; mavi B > 115, B > 1,9R, B > 1,7G; yeşil G > 105, G > 1,8R, G > 1,8B; sarı R > 130, G > 120, B < 70, |R − G| < 55. Kutu ve engel duvarı için de benzer eşikler kullanılmıştır (kaynak kodda `perception/vision_locator.py`).

**Tepe kamerası eşiği.** Tepe kamerasının odak uzaklığı yaklaşık 416 pikseldir. Bu kameranın 0,7 m uzaklıktan gördüğü 50 mm'lik bir küp yüzü yaklaşık 30 × 30 piksel, yani 870 civarında nokta oluşturmaktadır. Konumu yalnızca tepe kamerasından hesaplamak için en az 24 nokta (tam yüzün yaklaşık %3'ü) aranmaktadır. Bu eşik, üzeri büyük ölçüde örtülmüş bir küpün kenarda kalan birkaç pikselinden konum hesaplanmasını önlemek için seçilmiştir. Daha az nokta görüldüğünde yan kameralar kullanılmaktadır.

**Denklem 2'deki katsayı.** Yan kamera tahminindeki 0,82 katsayısı ön denemelerle seçilmiştir. Katsayının dayanağını ölçmek için 60 sahnede, üstü örtülü 120 küp ve 360 yan görünüm üzerinde, tahmini tam merkeze taşıyacak katsayı ayrıca hesaplanmıştır. Bu değerin ortancası 1,16 (çeyrekler arası aralık 0,98–1,31) bulunmuştur. Eğik açıdan bakan kameralar küpün iki yüzünü birlikte gördüğü için, görünen noktaların ortancası merkeze yarım genişlikten (r) daha uzakta kalmaktadır. Yatay konum hatası 0,82 ile 8,5 mm, 1,0 ile 4,5 mm, 1,2 ile 2,9 mm olmuştur. Deneylerin tamamı 0,82 ile yapıldığı için makaledeki sonuçlar bu değere aittir. Katsayının 1,2'ye çıkarılması örtülü küplerde konum hatasını azaltabilecek bir iyileştirmedir.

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

