import sys
path = sys.argv[1]
s = open(path, encoding="utf-8").read()

def rep(old, new):
    global s
    if s.count(old) != 1:
        raise SystemExit(f"[{s.count(old)}x] {old[:80]!r}")
    s = s.replace(old, new)

# arXiv DOIs -> proceedings identifiers
rep("  year      = {2024},\n  doi       = {10.48550/arXiv.2406.09246}",
    "  year      = {2024},\n  url       = {https://proceedings.mlr.press/v270/kim25c.html}")
rep("  booktitle = {Proceedings of Robotics: Science and Systems (RSS)},\n  year      = {2024},\n  doi       = {10.15607/RSS.2024.XX.090}",
    "  booktitle = {Robotics: Science and Systems XX},\n  year      = {2024},\n  doi       = {10.15607/RSS.2024.XX.090}")
rep("  booktitle = {Proceedings of Robotics: Science and Systems (RSS)},\n  year      = {2025},\n  doi       = {10.15607/RSS.2025.XXI.010}",
    "  booktitle = {Robotics: Science and Systems XXI},\n  year      = {2025},\n  doi       = {10.15607/RSS.2025.XXI.010}")
rep("  year      = {2024},\n  doi       = {10.48550/arXiv.2409.01652}",
    "  year      = {2024},\n  url       = {https://proceedings.mlr.press/v270/huang25g.html}")
rep("  booktitle = {Proceedings of Robotics: Science and Systems (RSS)},\n  year      = {2025},\n  doi       = {10.48550/arXiv.2502.19645}",
    "  booktitle = {Robotics: Science and Systems XXI},\n  year      = {2025},\n  doi       = {10.15607/RSS.2025.XXI.017}")
rep("  year    = {2024},\n  doi     = {10.1177/02783649241273668}",
    "  year    = {2025},\n  doi     = {10.1177/02783649241273668}")
rep("  year      = {2025},\n  doi       = {10.48550/arXiv.2410.00371}",
    "  year      = {2025},\n  url       = {https://proceedings.iclr.cc/paper_files/paper/2025/hash/70a06501001e1820fd1eb9ee821302d2-Abstract-Conference.html}")
rep("  year      = {2025},\n  doi       = {10.48550/arXiv.2502.16707}",
    "  year      = {2025},\n  url       = {https://proceedings.mlr.press/v305/feng25b.html}")
rep("  title     = {Vision-language models are zero-shot reward models for reinforcement learning},\n  booktitle = {Proceedings of the International Conference on Learning Representations (ICLR)},\n  year      = {2024}",
    "  title     = {Vision-language models are zero-shot reward models for reinforcement learning},\n  booktitle = {Proceedings of the International Conference on Learning Representations (ICLR)},\n  year      = {2024},\n  url       = {https://openreview.net/forum?id=N0I2RtD8je}")

s = s.rstrip() + r"""

@article{kawaharazuka2025vla,
  author  = {Kawaharazuka, Kento and Oh, Jihoon and Yamada, Jun and Posner, Ingmar and Zhu, Yuke},
  title   = {Vision-Language-Action Models for Robotics: A Review Towards Real-World Applications},
  journal = {IEEE Access},
  volume  = {13},
  pages   = {162467--162504},
  year    = {2025},
  doi     = {10.1109/ACCESS.2025.3609980}
}

@article{uddin2026fusion,
  author  = {Ud Din, Muhayy and Akram, Waseem and Saad Saoud, Lyes and Rosell, Jan and Hussain, Irfan},
  title   = {Multimodal fusion with vision-language-action models for robotic manipulation: A systematic review},
  journal = {Information Fusion},
  volume  = {129},
  pages   = {104062},
  year    = {2026},
  doi     = {10.1016/j.inffus.2025.104062}
}

@misc{liu2023llmp,
  author       = {Liu, Bo and Jiang, Yuqian and Zhang, Xiaohan and Liu, Qiang and Zhang, Shiqi and Biswas, Joydeep and Stone, Peter},
  title        = {{LLM+P}: Empowering Large Language Models with Optimal Planning Proficiency},
  howpublished = {arXiv preprint arXiv:2304.11477},
  year         = {2023},
  doi          = {10.48550/arXiv.2304.11477}
}

@inproceedings{chen2024autotamp,
  author    = {Chen, Yongchao and Arkin, Jacob and Dawson, Charles and Zhang, Yang and Roy, Nicholas and Fan, Chuchu},
  title     = {{AutoTAMP}: Autoregressive Task and Motion Planning with {LLMs} as Translators and Checkers},
  booktitle = {Proceedings of the IEEE International Conference on Robotics and Automation (ICRA)},
  pages     = {6695--6702},
  year      = {2024}
}

@inproceedings{ren2023knowno,
  author    = {Ren, Allen Z. and Dixit, Anushri and Bodrova, Alexandra and Singh, Sumeet and Tu, Stephen and Brown, Noah and Xu, Peng and Takayama, Leila and Xia, Fei and Varley, Jake and Xu, Zhenjia and Sadigh, Dorsa and Zeng, Andy and Majumdar, Anirudha},
  title     = {Robots That Ask For Help: Uncertainty Alignment for Large Language Model Planners},
  booktitle = {Proceedings of the 7th Conference on Robot Learning (CoRL)},
  series    = {Proceedings of Machine Learning Research},
  volume    = {229},
  pages     = {661--682},
  year      = {2023},
  url       = {https://proceedings.mlr.press/v229/ren23a.html}
}

@misc{guo2023doremi,
  author       = {Guo, Yanjiang and Wang, Yen-Jen and Zha, Lihan and Chen, Jianyu},
  title        = {{DoReMi}: Grounding Language Model by Detecting and Recovering from Plan-Execution Misalignment},
  howpublished = {arXiv preprint arXiv:2307.00329},
  year         = {2023},
  doi          = {10.48550/arXiv.2307.00329}
}

@inproceedings{zeng2023socratic,
  author    = {Zeng, Andy and Attarian, Maria and Ichter, Brian and Choromanski, Krzysztof and Wong, Adrian and Welker, Stefan and Tombari, Federico and Purohit, Aveek and Ryoo, Michael S. and Sindhwani, Vikas and Lee, Johnny and Vanhoucke, Vincent and Florence, Pete},
  title     = {Socratic Models: Composing Zero-Shot Multimodal Reasoning with Language},
  booktitle = {Proceedings of the International Conference on Learning Representations (ICLR)},
  year      = {2023}
}
"""
open(path, "w", encoding="utf-8").write(s)
print("bib ok")
