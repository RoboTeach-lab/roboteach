# RoboTeach Elsevier *Robotics and Autonomous Systems* Manuscript Package (EN & TR)

**Title (EN):** RoboTeach: Feedback-Guided, Task-Specific Calibration for Robotic Manipulation in Simulation  
**Başlık (TR):** RoboTeach: Simülasyonda Robotik Manipülasyon için Göreve Özgü Geri Bildirimli Kalibrasyon  
**Authors / Yazarlar:** Muhammed Emin Çelik, Barış Kaya, Mahmut Öztürk, İsmail İşeri* (*Corresponding Author / Sorumlu Yazar)  
**Affiliation / Kurum:** Department of Computer Engineering, Ondokuz Mayıs University, Samsun, Türkiye

## Package Contents / Paket İçeriği

| File / Dosya | Description / Açıklama |
| :-- | :-- |
| `RoboTeach_EN.docx` | Single-column Elsevier review Word manuscript in English (native OMML equations, 2400 px figures) |
| `RoboTeach_TR.docx` | Tek sütunlu Elsevier inceleme formatında Türkçe Word makalesi (yerel OMML denklemleri, 2400 px şekiller) |
| `makale_en.md` | Full English manuscript source (Equations 1–5, Tables 1–5, Figures 1–4, 44 peer-reviewed references) |
| `makale_tr.md` | Tam Türkçe makale kaynağı (Denklem 1–5, Tablo 1–5, Şekil 1–4, 44 hakemli kaynak) |
| `latex/main_en.tex` | `elsarticle` (`preprint,12pt`) English LaTeX source targeting *Robotics and Autonomous Systems* |
| `latex/main.tex` | `elsarticle` (`preprint,12pt`) Türkçe LaTeX kaynağı (*Robotics and Autonomous Systems* uyumlu) |
| `latex/references.bib` | 44 verified peer-reviewed BibTeX entries in sequential first-citation order |
| `figures/system_timescales_{en,tr}.{svg,png}` | Fig. 1 / Şekil 1: Three operational timescales & externalized ground-truth oracle audit boundary |
| `figures/simulation_environment_{en,tr}.png` | Fig. 2 / Şekil 2: Live 240 Hz PyBullet simulation renders across tasks, occlusion, shapes & VLM strip |
| `figures/workspace_multiview_geometry_{en,tr}.{svg,png}` | Fig. 3 / Şekil 3: Multi-view 3D workspace geometry & lateral viewing-ray compensation |
| `figures/empirical_summary_{en,tr}.{svg,png}` | Fig. 4 / Şekil 4: Live rollouts, equal-budget controls, 3D perception CIs & paired VLM critic audits |

## Reproducing Benchmarks & Tests / Kıyaslamaları Yeniden Üretme

```bash
# 1) Unit & integration tests (25 tests)
PYTHONPATH=.:venv/lib/python3.14/site-packages pytest tests/ test_dryrun.py -q

# 2) Scene-clustered 60-scene RGB-D perception + true extrinsic miscalibration + non-cuboid geometry check
venv/bin/python benchmark/perception_extended.py

# 3) 180-paraphrase bilingual ontology benchmark + 60-pair LLM key fragmentation test
venv/bin/python benchmark/paraphrase_benchmark.py

# 4) Main 4-tier live benchmark (n=30/task, 720 rollouts), component LOO + DR (1,080 rollouts), and N=120 critic audit
venv/bin/python -m benchmark.runner --mode all --trials 30

# 5) Equal-budget key-matched verbal notes control (180 rollouts) + 90k persisted-memory comparison
venv/bin/python benchmark/equal_budget_ablation.py
```

## LaTeX Compilation / LaTeX Derleme

```bash
cd makale/latex
pdflatex main_en.tex && bibtex main_en && pdflatex main_en.tex && pdflatex main_en.tex
pdflatex main.tex && bibtex main && pdflatex main.tex && pdflatex main.tex
```
