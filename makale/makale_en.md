# RoboTeach: Feedback-Guided, Task-Specific Calibration for Robotic Manipulation in Simulation

**Muhammed Emin Çelik, Barış Kaya, Mahmut Öztürk, and İsmail İşeri\***

Department of Computer Engineering, Ondokuz Mayıs University, Samsun, Türkiye  
E-mail: `muhammedemin.celik@omu.edu.tr`, `baris.kaya@omu.edu.tr`, `mahmut.ozturk@omu.edu.tr`, `ismail.iseri@omu.edu.tr` (*Corresponding Author)

## Abstract

RoboTeach uses trial-end feedback to adjust motion settings and execution rules for each task family. We tested six tabletop tasks with a simulated Franka Emika Panda arm in PyBullet at 240 Hz. RoboTeach completed 157 of 180 trials (87.22%), compared with 106 of 180 (58.89%) for an open-loop baseline using the same four-view perception. Under joint physics and sensor perturbations, the rates were 81.67% and 54.44%. The task parser correctly mapped 180 of 180 English and Turkish commands, compared with 76 of 180 for a keyword baseline. In a separate test of saved settings, RoboTeach completed 154 of 180 trials with saved settings and 159 of 180 with defaults (paired p = 0.332). The results support the complete system in simulation. The separate test did not establish a benefit from saved calibration settings.

**Keywords:** Robotic manipulation, Feedback-guided calibration, Task ontology, Multi-view 3D perception, Vision-language critics

## 1. Introduction

Translating natural language instructions into dependable physical trajectories under partial visual observability and frictional contact remains a central problem in tabletop manipulation [1], [2]. Classical integrated task and motion planning (TAMP) guarantees geometric feasibility when accurate object models and engineered domain predicates exist [3], but struggles when unstructured user commands must be mapped on the fly onto noisy scene observations. Pretrained language and multimodal models have lowered manual specification barriers via affordance scoring [4], Code-as-Policies synthesis [5], [6], three-dimensional value maps [7], and end-to-end vision-language-action (VLA) policies such as OpenVLA [8], Octo [9], and flow-matching $\pi_0$ [10].

Despite strong semantic flexibility, training-free language-driven manipulators face three recurring physical failure mechanisms when artificial grasp welds and object teleportation are removed. First, open-loop code policies rely on single overhead depth deprojection that measures top surfaces rather than volumetric centers and fails under stacked occlusion, while low default transit heights strike barriers or assembled blocks. Second, closed-loop linguistic refinement schemes—including inner monologue [11], failure summarization [12], verbal reinforcement [13], and iterative self-refinement [14]—append free-form prose warnings to the prompt window, where long-context attention dilution [15] degrades spatial arithmetic without recalibrating continuous motion parameters. Third, storing calibration notes under free-form model-invented function names causes immediate cache misses whenever equivalent instructions are rephrased across users or languages.

Neuro-symbolic and agentic robotic architectures address these gaps by combining neural language flexibility with structured symbolic state representations [16]–[18]. In this work, we frame RoboTeach as a training-free, simulation-based engineering synthesis for contact-rich tabletop manipulation rather than a new foundation model. Evaluated exclusively in a 240 Hz PyBullet rigid-body simulator of a 7-DOF Franka Emika Panda arm, RoboTeach pairs a deterministic bilingual spatial ontology with calibrated four-view 3D perception, an abstract-syntax-tree (AST) safety shield, minimum-jerk joint proportional-derivative (PD) control with automatic safe-Z transit bridging, and a dual-channel calibration memory guided by a cross-family vision-language critic (`gpt-4.1`). Across matched benchmarks, the full system achieves 87.22% success (157/180) versus 58.89% for a fair open-loop Code-as-Policies baseline sharing the exact same four-view perception (+28.33 pp, p = 2.24e-10) and outperforms an equal-budget key-matched verbal feedback control (39.44%, p = 2.73e-20), while sustaining 81.67% success under combined physics and sensor domain randomization (p = 1.38e-9). Crucially, we also report an equal-budget 360-rollout control demonstrating that once canonical ontology routing, sub-goal checkpoints, four-view geometry, and automatic safe-Z lifting are active, persisted trial-end calibration deltas yielded no additional gain over default priors (154/180 vs. 159/180, -2.78 pp, p = 0.332), pinpointing structured perception, checkpoint decomposition, and guarded motion execution as the dominant performance drivers alongside a measurable critic speed-versus-specificity trade-off (p = 0.002 on failed episodes).

## 2. Related Work

### 2.1. Task and Motion Planning, Code-Policy Synthesis, and Generalist Policies

Hierarchical TAMP solvers couple discrete symbolic operators with continuous geometric samplers [19], [20], though classical pipelines require domain-specific PDDL definitions. Text2Motion [21] and TidyBot [22] demonstrated that large language models can generate feasible plans and spatial preferences from natural language, while ReKep [23] optimizes relational keypoint constraints produced by vision-language models over continuous $\mathrm{SE}(3)$ trajectories. Parallel generalist multimodal policies—from PaLM-E [24] and RT-2 [25] to data-efficient TinyVLA [26], flow-based $\pi_0$ [10], and fast fine-tuned OpenVLA-OFT [27]—learn closed-loop visuomotor mappings from large real-world datasets. Unlike fine-tuned VLA policies that require demonstration trajectories, RoboTeach operates training-free atop calibrated RGB-D geometry and deterministic task families, extending Code-as-Policies [5] and ProgPrompt [6] with AST execution guards, frictional contact physics, and task-keyed calibration memory.

### 2.2. Multi-View 3D Perception, Frictional Grasping, and Trajectory Control

3D voxel transformers such as PerAct [28] and visuomotor Diffusion Policy [29] highlight the value of spatial structure and smooth action distributions in contact tasks. In open-vocabulary settings, semantic visual-language features [30] and classical point-cloud geometry [31] enable pose estimation without task-specific training, yet single-view top-down depth maps systematically misestimate tall structures and occluded lower blocks. Reliable parallel-jaw manipulation further depends on satisfying friction-cone force-closure conditions [32], [33], smoothing accelerations via minimum-jerk quintic profiles [34] suited to torque- and position-controlled 7-DOF Panda hardware [35], and testing robustness under domain randomization [36]. RoboTeach embeds four-view ray-compensated localization directly ahead of quintic PD tracking and bilateral finger-contact verification inside PyBullet cone friction.

### 2.3. Vision-Language Critics, Experience Calibration, and Evaluator Auditing

Agentic experience loops such as Voyager [37], Eureka [38], and zero-shot VLM reward critics [39] iteratively adjust robot code or rewards using environmental outcomes. More recently, AHA [40] specialized vision-language critics to localize manipulation failure modes, ReflectVLM [41] introduced visual imagination for multi-stage reflective planning, and Zhao et al. [18] unified LLM task proposals with VLM verification for incremental robotic skill discovery. At the same time, LLM-as-a-judge evaluations [42] caution that self-critiquing within a single model family or relying on uncalibrated textual critiques can mask systematic errors. Rather than relying solely on unverified judge scores, we audit cross-family (`gpt-4.1`) and intra-family (`gpt-6-luna`) critics against an isolated ground-truth simulator oracle using Cohen's $\kappa$ [43] and Landis–Koch agreement bands [44], exposing both false-approval disparities and inference latency trade-offs.

## 3. System Overview

Figure 1 separates motion control, task execution, and calibration. The joint controller runs at 240 Hz. For unstacking and swapping, the system takes new RGB-D measurements after moving the obstructing block. After a completed trial, a vision-language model (VLM) can label a failure and update motion settings and rules for the next trial. Simulator labels are reserved for evaluation.

![Fig. 1. Motion control, task execution, and calibration in RoboTeach.](figures/system_timescales_en.svg)

Preliminary contact-rich diagnostic rollouts without weld constraints revealed six recurring causal failure classes (F1–F6), summarized in Table 1 together with their simulator oracle diagnostic rules and structured calibration updates. Unlike unstructured verbal logs, indexing updates by canonical task family and failure code bounds the active rule buffer to at most seven keys (six physical failure classes plus execution syntax) while directly translating diagnosed errors into continuous motion parameters.

**Table 1.** Six-Class Causal Failure Taxonomy Under Frictional Contact, Oracle Criteria, and Task-Family Calibration Mappings

| Code | Failure Mode | Physical or Perceptual Cause | Ground-Truth Oracle Criterion | Calibration Memory Update |
| :--: | :-- | :-- | :-- | :-- |
| **F1** | Topological Order Error | Unnecessary base grasp or inverted bottom-to-top sequence | Realized vertical order permutes target tower | Ordered target tuple & leave-base-ungrasped axiom |
| **F2** | Planar XY Drift | Single-axis shift on diagonals or irregular row spacing | \|Δx\| < 30 mm or \|Δy\| < 30 mm, or drift > 38 mm | Row spacing 62 mm & dual-axis prior (±62 mm) |
| **F3** | Vertical Impact Topple | Excess release height (75 mm) inducing bounce | Upper cube overturns onto table post-release | Release margin 0.075 → 0.052 m & soft descent rule |
| **F4** | Swept-Volume Collision | Low horizontal transit (0.56 m) striking wall or stack | Payload or wrist knocks standing block or wall | Elevate safe transit prior 0.56 → 0.68 m |
| **F5** | Container Rim & Piling | Dropping multiple cubes onto box center centroid | Cube bounces off 70 mm rim or outside 13.8 cm cavity | Disjoint interior sub-slots (±32 mm, z = 0.525 m) |
| **F6** | Occlusion & Stale Pose | Top camera blindness or stale pre-unstack coordinates | Missed lower cube or empty jaw close during swap | Four-view ray-compensated localization & T5 re-perception |

## 4. Methodology and Implementation Details

### 4.1. Simulation Physics and Canonical Task Suite

All experiments execute inside PyBullet at a fixed step $\Delta t = 1/240$ s under standard gravity ($g = -9.81$ m/s²), 180 constraint solver iterations, cone friction enabled (`enableConeFriction = 1`), and `contactBreakingThreshold` = 0.001 m, strictly without weld constraints or pose teleportation. The 7-DOF Franka Emika Panda base is fixed at [-0.40, 0.0, 0.42] m above a 1.10 × 1.10 m tabletop ($z_{\text{top}} = 0.42$ m, lateral friction $\mu = 1.2$, restitution 0.0). Four 50 mm cubic blocks (0.12 kg each, colored red, blue, green, yellow; $\mu = 1.6$, spinning friction 0.15, rolling friction 0.01, linear damping 0.15, angular damping 0.20) spawn at collision-free poses within $x \in [0.06, 0.22]$ m and $y \in [-0.24, 0.08]$ m (partitioned across $y \in [-0.23, -0.068]$ m and $[0.066, 0.110]$ m when the barrier is active). Task T4 adds a five-part hollow container (`brown_box` centered at [0.25, 0.23, 0.425] m, 17 × 17 cm outer footprint, 13.8 × 13.8 cm inner cavity with ±6.8 cm usable half-width, 70 mm walls rising to $z = 0.490$ m, $\mu = 1.2$). Task T6 places a rigid barrier (`obstacle_wall` at [0.16, 0.0, 0.475] m, 22 × 2.8 × 11 cm, top elevation $z = 0.53$ m) between initial and target zones. Fig. 2 shows live PyBullet RGB renders of the workspace fixtures, stacked-occlusion camera views, contact-rich manipulation tasks, non-cuboid test objects, and the three-view VLM critic mosaic. Figure 2 shows the simulated workspace and representative trials.

![Fig. 2. PyBullet scenes showing the workspace (a), camera views of occlusion (b), stacking (c), container placement (d), barrier transit (e), and additional object shapes and VLM inputs (f).](figures/simulation_environment_en.png)

An isolated simulator oracle inspects exact rigid-body poses at trial end and marks any table fall ($z < 0.36$ m or $|x|, |y| > 0.58$ m) as immediate failure. Notably, `T1_STACK_ORDERED`, `T5_UNSTACK_SWAP`, and `T6_OBSTACLE_CLEARANCE` share identical terminal stack geometry checks (base $z \le 0.475$ m, vertical step $dz \ge 0.036$ m, planar alignment ≤ 32 mm, tilt ≤ 0.35 rad), meaning T6 verifies terminal stack stability rather than explicitly auditing intermediate collision-free wall transit, while `T2_ALIGN_ROW` enforces collinear gaps in [46, 95] mm with cross-axis spread ≤ 32 mm, `T3_DIAGONAL_PAIR` requires dual-axis offsets $dx, dy \in [35, 115]$ mm, and `T4_PLACE_INSIDE` checks $|dx|, |dy| \le 68$ mm within $z \in [0.425, 0.515]$ m.

### 4.2. Canonical Spatial Task Ontology and Checkpoint Grounding

To eliminate cache fragmentation when commands arrive in varied Turkish or English phrasings, a deterministic bilingual parser maps each instruction string onto one of six canonical families (`STACK_ORDERED`, `ALIGN_ROW`, `DIAGONAL_PAIR`, `PLACE_INSIDE`, `UNSTACK_SWAP`, `OBSTACLE_CLEARANCE`) along with ordered entity lists, relational pairs, container identifiers, initial stack preconditions, and obstacle flags. During synthesis, the planner (`planner/progprompt.py`) injects this parsed `task_spec` directly into the prompt as a structured symbolic grounding block alongside default or calibrated priors. When `UNSTACK_SWAP` contains an active precondition stack (`blue_cube` resting atop `red_cube` while the goal requests blue onto red), the ontology decomposes execution into two ordered sub-goal checkpoints ($g_1$ to unstack blue onto clear workspace, followed by $g_2$ to restack blue onto red after re-perceiving updated block coordinates).

### 4.3. Multi-View 3D Point-Cloud Perception and Lateral Viewing-Ray Geometry

The workspace is observed by four calibrated 640 × 480 RGB-D cameras (FOV = 60°, near = 0.1 m, far = 3.0 m, rendered via PyBullet TinyRenderer): one overhead sensor at [0.16, 0.0, 1.15] m and three lateral isometric sensors (`front_isometric` at [0.68, -0.48, 0.86] m, `side_isometric` at [0.16, 0.78, 0.86] m, and `opposite_isometric` at [0.68, 0.48, 0.84] m). Fig. 3 illustrates this multi-view workspace layout, exact fixture dimensions, and lateral viewing-ray geometry under stacked occlusion.

![Fig. 3. Camera and workspace layout (a) and side-view localization of an occluded block (b).](figures/workspace_multiview_geometry_en.svg)

For every segmented object pixel $(u, v)$ with depth $d$ in camera $c$, 3D world points are reconstructed via calibrated pinhole deprojection in Eq. (1):

$$\mathbf{p}_w(u, v) = T_{w \leftarrow c} \begin{bmatrix} d\, K^{-1} [u,\, v,\, 1]^\top \\ 1 \end{bmatrix} \tag{1}$$

Color segmentation applies object-specific RGB thresholds and channel-dominance ratios, followed by workspace bounds filtering and 88th-percentile radial trimming around the point median. Whenever at least 24 overhead points survive trimming, the locator estimates planar $(x, y)$ coordinates from the overhead median and recovers top-surface elevation from the 85th percentile ($z_{\text{cube}} = \max(0.445, z_{\text{top}} - 0.025)$ m). When fewer than 24 overhead points are visible—such as an occluded lower cube in a stack—each visible lateral isometric camera observes exterior side faces biased toward the sensor. Let $\mathbf{u}_{xy}^{(v)}$ denote the horizontal unit vector from camera $v$ toward the surface point median $\operatorname{med}(\mathbf{P}_{xy}^{(v)})$ and let $r = 25\text{ mm}$ denote the object half-extent; each lateral view estimates the volumetric center via Eq. (2), and surviving lateral views are fused by coordinate-wise median:

$$\hat{\mathbf{p}}_{xy}^{(v)} = \operatorname{med}(\mathbf{P}_{xy}^{(v)}) + 0.82\, r\, \mathbf{u}_{xy}^{(v)}, \quad \hat{p}_z^{(v)} = \operatorname{clip}(\operatorname{med}(\mathbf{P}_z^{(v)}),\, 0.445,\, 0.78) \tag{2}$$

### 4.4. AST Safety Shield, Safe-Z Transit, and 240 Hz PD Control

Conditioned on perceived coordinates, canonical task grounding, active motion priors, and calibration rules, `gpt-6-luna` (`reasoning_effort = "low"`, `max_completion_tokens` = 1200 + 250 × attempt) generates a Python policy program. A static AST validator restricts execution to five atomic manipulation primitives (`pick_cube`, `move_to`, `release`, `move_relative`, `go_home`), `round`/`max`/`min`, and arithmetic operations, rejecting loops, imports, attribute access, or arbitrary built-ins (`planner/cap.py`).

Inside `RobotSkills` (`skills/primitives.py`), Cartesian waypoints are clamped to $[-0.35, 0.40] \times [-0.32, 0.35] \times [0.43, 0.84]$ m. When automatic safe lifting is enabled (Full RoboTeach, −Rules, −MultiView) and horizontal travel exceeds 35 mm, `move_to` executes a three-segment bridge lifting to safe transit elevation $z_{\text{safe}}$ defined in Eq. (3), initialized with $z_{\max} \ge 0.47$ m across perceived obstacles:

$$z_{\text{safe}} = \max\!\left(z_{\text{trans}},\, \min\!\left(0.82,\, \max\!\left(0.47,\, z_{\max}\right) + 0.11\right),\, \min\!\left(0.82,\, z_{\text{goal}} + 0.085\right)\right) \tag{3}$$

Target joint vectors $\mathbf{q}_{\text{ref}}$ are solved via damped PyBullet inverse kinematics (600 iterations, `residualThreshold` = 1e-5) and tracked at 240 Hz along a quintic minimum-jerk schedule $s(\tau)$ using joint position-velocity control ($K_p = 0.28$, $K_d = 1.05$) in Eq. (4), subject to joint force ceilings [240, 240, 240, 240, 140, 140, 140] N·m:

$$s(\tau) = 10\tau^3 - 15\tau^4 + 6\tau^5, \quad \mathbf{u}(t) = K_p (\mathbf{q}_{\text{ref}}(t) - \mathbf{q}(t)) - K_d \dot{\mathbf{q}}(t) \tag{4}$$

Parallel-jaw grasping closes high-friction elastomeric fingers (links 9, 10, lateral friction $\mu = 3.0$, spin 0.4, roll 0.02, friction anchor enabled) using a commanded motor force limit of 75 N (80 N open) rather than a directly measured force-sensor target, and requires bilateral normal contacts on both fingers against the same body before transit.

### 4.5. Trial-End Evaluation and Saved Task Settings

At episode end, `gpt-4.1` (`temperature` = 0.0, `max_tokens` = 300) inspects a 768 × 192 three-view RGB mosaic (`front_isometric`, `top`, `side_isometric`, JPEG quality 85) paired with perceived object coordinates and scene bounds. Preliminary rate-limit probing on a Groq-hosted `qwen/qwen3.8-27b` endpoint saturated its 200k tokens-per-day quota, so all live rollouts used the `gpt-6-luna` / `gpt-4.1` pair. We hardened the response parser (`evaluation/vlm_scorer.py`) so negated phrases (`"not true"`, `"false"`, `"no"`) map deterministically to failure and missing `VISUAL_SUCCESS` tokens raise `parse_error = True` (`evaluation_error = True`), preventing silent default passes.

During closed-loop calibration (up to 5 iterations on seeds $5000 + 100j + k$, requiring two consecutive VLM approvals at $\text{score} \ge 0.8$), any diagnosed failure (F1–F6) updates task-family priors (`transit_z`, `release_margin_z`, `row_spacing`, `diagonal_delta`, `grasp_force`, `require_home_relocate`) and overwrites at most one concise rule keyed by taxonomy code (up to 7 total slots). To audit critic reliability without touching calibration, agreement with the isolated simulator oracle over $N$ paired trials is measured via Cohen's $\kappa$ in Eq. (5):

$$\kappa = \frac{p_o - p_e}{1 - p_e}, \quad p_o = \frac{\text{TP} + \text{TN}}{N}, \quad p_e = \frac{(\text{TP}+\text{FP})(\text{TP}+\text{FN}) + (\text{FN}+\text{TN})(\text{FP}+\text{TN})}{N^2} \tag{5}$$

## 5. Experimental Protocol and Results

### 5.1. Evaluation Seeds and Model Calls

All evaluation baselines (K1–K4, key-matched verbal control, component leave-one-out, and domain randomization) were paired on identical unseen random seeds $3000 + 100j + i$ ($j \in \{0,\dots,5\}$, $i \in \{0,\dots,29\}$; 180 trials per configuration). Verbal and structured calibration runs used separate disjoint seeds ($4000 + 100j + k$ and $5000 + 100j + k$, $k = 1,\dots,5$), excluded from the 1,800 main evaluation rollouts. Paired VLM critic audits used $7000 + 100j + \text{ep}$ ($N = 120$), and the equal-budget persisted-memory comparison used fresh unseen seeds $90000 + 100j + i$ (360 rollouts). Under K1, K2, and K3, each trial executed 1 planner call (180 total calls each). Under K4, two-checkpoint sub-goal synthesis on T5 (59 calls) plus 1 syntax retry on T4 (31 calls) yielded 210 total synthesis calls (T1, T2, T3, T6: 30 calls each). Newly executed benchmark API spend on `gpt-6-luna` totaled USD 0.068517 (USD 0.001084 for the 60-pair key fragmentation test + USD 0.067433 across 218 calls for key-matched verbal calibration and evaluation), complementing the earlier follow-up spend (USD 0.0977 across 433 persisted-memory calls and USD 0.4955 across 341 strict judge-audit calls).

Statistical uncertainty uses Wilson 95% confidence intervals for proportions, exact two-sided matched McNemar tests (`evaluation/stats.py`), task-stratified paired bootstrap intervals ($n_{\text{boot}} = 5,000$, seed = 42), and scene-clustered bootstrap intervals ($n_{\text{boot}} = 2,000$, seed = 42) for multi-object perception queries sharing a scene.

### 5.2. Main Manipulation Benchmarks, Key-Matched Verbal Control, and Convergence

Figure 4 summarizes the results. Tables 2–5 report the underlying comparisons.

![Fig. 4. Simulation results for task success (a), component removal and saved settings (b), localization and command parsing (c), and model verdicts (d).](figures/empirical_summary_en.svg)

Table 2 details per-task and overall success rates across all primary manipulation configurations. Zero-shot open-loop (K1) achieved 37.78% (68/180), failing frequently on planar row alignment (10.00%) and ordered stacking (23.33%). Providing identical four-view localization to an open-loop Fair Code-as-Policies baseline (K2) lifted overall success to 58.89% (106/180), driven by T3 (86.67%) and T5 (80.00%), yet toppling and container-rim bounce left T1 at 23.33% and T4 at 36.67%. Standard unkeyed verbal reflexion (K3, evaluated on paraphrased instructions `command_en` where 0/6 free-form keys matched) dropped -5.00 pp below K2 to 53.89% (97/180; CI [-12.78, +2.78] pp, p = 0.272) while generating the largest token load (89,366 completion tokens).

**Table 2.** Simulated Manipulation Success Rates Across Canonical Task Families ($n = 30$ Unseen Seeds/Task; Exact Paired McNemar Tests)

| Task Family (n = 30/task) | K1: Zero-Shot | K2: Fair CaP+4V | K3: Verbal (Unkeyed) | K3-KM: Verbal (Key-Matched) | K4: Full RoboTeach | DR-K2: DR Fair CaP | DR-K4: DR RoboTeach |
| :-- | :--: | :--: | :--: | :--: | :--: | :--: | :--: |
| **T1** — Ordered 4-Stack | 23.33% (7) | 23.33% (7) | 23.33% (7) | 10.00% (3) | **70.00% (21)** | 13.33% (4) | **50.00% (15)** |
| **T2** — Collinear Row | 10.00% (3) | 30.00% (9) | 23.33% (7) | 13.33% (4) | **93.33% (28)** | 30.00% (9) | **93.33% (28)** |
| **T3** — Diagonal Pair | 43.33% (13) | **86.67% (26)** | 76.67% (23) | 76.67% (23) | 83.33% (25) | **93.33% (28)** | 83.33% (25) |
| **T4** — Container Packing | 33.33% (10) | 36.67% (11) | 33.33% (10) | 23.33% (7) | **80.00% (24)** | 33.33% (10) | **76.67% (23)** |
| **T5** — Unstack & Swap | 30.00% (9) | 80.00% (24) | 73.33% (22) | 23.33% (7) | **96.67% (29)** | 70.00% (21) | **96.67% (29)** |
| **T6** — Barrier Stack | 86.67% (26) | 96.67% (29) | 93.33% (28) | 90.00% (27) | **100.00% (30)** | 86.67% (26) | **90.00% (27)** |
| **T4–T6 Subset (n = 90)** | 50.00% (45) | 71.11% (64) | 66.67% (60) | 45.56% (41) | **92.22% (83)** | 63.33% (57) | **87.78% (79)** |
| **Overall (n = 180)** | **37.78%** | **58.89%** | **53.89%** | **39.44%** | **87.22%** | **54.44%** | **81.67%** |
| **95% Wilson CI [%]** | [31.02, 45.05] | [51.59, 65.82] | [46.60, 61.01] | [32.60, 46.73] | **[81.56, 91.33]** | [47.15, 61.55] | **[75.37, 86.64]** |
| **Calls / Tokens [in/out]** | 180 / 132.3K/86.8K | 180 / 132.6K/87.5K | 180 / 132.5K/89.4K | 180 / 141.8K/84.8K | 210 / 175.5K/62.0K | 180 / 132.5K/89.2K | 210 / 175.8K/58.0K |

*Note:* Task-stratified paired bootstrap ($n_{\text{boot}} = 5,000$) and exact McNemar tests ($n = 180$) confirm highly significant gains for K4 (157/180) over K1 (+49.44 pp, CI [+41.67, +56.67], p = 2.38e-22), K2 (+28.33 pp, CI [+21.11, +35.56], p = 2.24e-10), K3 (+33.33 pp, CI [+26.11, +40.56], p = 5.63e-13), and K3-KM (+47.78 pp, CI [+40.56, +55.00], p = 2.73e-20). On DR, DR-K4 outperforms DR-K2 by +27.22 pp (CI [+20.00, +34.44], p = 1.38e-9).

K3 retrieved none of the six written calibration notes. We added a separate condition, K3-KM, that inserted the collected notes into prompts using the same Turkish commands as K2. K3-KM used four-view perception and default settings, with no checkpoints or automatic lift. It completed 71 of 180 trials, compared with 106 of 180 for K2 and 157 of 180 for K4. The paired K3-KM versus K2 difference was −19.44 percentage points (95% interval −27.22 to −12.22, p = 5.13 × 10⁻⁶). This comparison describes the notes and protocol tested here. K4 also uses task parsing, checkpoints, and automatic lift.

Audit of calibration convergence logs (`recomputed_statistics.json`) clarifies exactly what RoboTeach learned during its 5000+ calibration phase: T1, T2, T4, and T6 satisfied the two-pass criterion in 2 iterations and retained untouched default priors (0 learned rules). Only `T3_DIAGONAL_PAIR` (3 iterations → `transit_z` = 0.68 m, `release_margin_z` = 0.052 m, 1 rule) and `T5_UNSTACK_SWAP` (5 iterations, `calibrated = False`, hitting the 5-trial cap despite [1.0, 1.0, 1.0, 1.0, 1.0] ground-truth oracle scores due to conservative VLM rejections → `transit_z` = 0.68 m, `release_margin_z` = 0.052 m, 1 rule) modified saved calibration state. Across all $n = 33$ calibration VLM checks, agreement with the simulator oracle totaled 12 TP, 12 TN, 2 FP, and 7 FN (accuracy 72.73%, precision 85.71%, specificity 85.71%, $\kappa = 0.4668$).

### 5.3. Component Leave-One-Out Ablations and Controlled Persisted-Memory Audit

Table 3 isolates architectural components ($n = 180$ each on seeds 3000+) alongside the equal-budget 360-rollout persisted-memory control on seeds 90000+. In the leave-one-out suite, disabling canonical ontology (−Ontology, which in code also disabled sub-goal checkpoints and symbolic `task_spec` grounding) produced the steepest collapse (39.44%, -47.78 pp, p = 3.22e-22), devastating T5 (6.67%), T1 (16.67%), T2 (16.67%), and T4 (20.00%). Removing four-view ray compensation (−MultiView) reduced success to 66.11% (-21.11 pp, p = 2.57e-7; T2: 33.33%, T3: 50.00%). Disabling calibrated priors (−Priors, which also turned off `auto_safe_lift`) yielded 81.11% (-6.11 pp, CI [-11.67, -0.56], non-significant overall p = 0.071, driven by T6 dropping from 30/30 to 19/30, p = 9.77e-4), while omitting symbolic rules (−Rules) gave 85.00% (-2.22 pp, CI [-7.22, +2.22], p = 0.503).

**Table 3.** Component Leave-One-Out Ablation ($n = 180$/Arm) and Controlled Persisted-Memory Test ($n = 360$ Rollouts on 90k Seeds)

| Variant / Paired Condition | Coupled Code Scope | Overall Success (n = 180) | 95% Wilson CI | Paired Diff vs. Ref [95% Boot CI] | Exact McNemar p | Key Task Pattern |
| :-- | :-- | :--: | :--: | :--: | :--: | :-- |
| **K4: Full RoboTeach** (Ref.) | All modules active | **87.22% (157/180)** | [81.56, 91.33] | Reference | — | T5: 29/30; T6: 30/30 |
| − Symbolic Rules | Drops `rules` only | 85.00% (153/180) | [79.06, 89.48] | -2.22 pp [-7.22, +2.22] | 0.503 | T4: 22/30 vs. 24/30 (p = 0.791) |
| − Quant. Priors | Also disables `auto_safe_lift` | 81.11% (146/180) | [74.77, 86.16] | -6.11 pp [-11.67, -0.56] | 0.071 | T6: 19/30 (-36.67 pp, p = 9.8e-4) |
| − Multi-View 3D | Single overhead view | 66.11% (119/180) | [58.92, 72.62] | -21.11 pp [-28.33, -14.44] | 2.57e-7 | T2: 10/30; T3: 15/30; T5: 22/30 |
| − Ontology | Also disables checkpoints & `task_spec` | 39.44% (71/180) | [32.60, 46.73] | -47.78 pp [-53.89, -41.67] | 3.22e-22 | T5: 2/30; T1: 5/30; T2: 5/30 |
| **Mem OFF (90k Control)** | Ontology + CP + 4V + Lift + Default | **88.33% (159/180)** | [82.81, 92.24] | Paired Ref. | — | T2: 30/30; T4: 24/30; T5: 30/30 |
| **Mem ON (90k Saved Mem.)** | Adds saved priors & rules (T3, T5) | 85.56% (154/180) | [79.68, 89.95] | -2.78 pp [-7.22, +1.67] | 0.332 | T3+T5: 54/60 vs. 55/60 (p = 1.00) |

To decouple persisted calibration files cleanly from ontology, checkpoints, and safe-Z lifting, we evaluated the 360-trial equal-budget comparison holding paraphrased commands, 4-view perception, canonical ontology, sub-goal checkpoints, and safe-Z auto-lift active in both arms while contrasting saved calibration memory against default priors (seeds $90000 + 100j + i$). Overall success was 154/180 (85.56%) with saved memory versus 159/180 (88.33%) with defaults (-2.78 pp, 95% CI [-7.22, +1.67], p = 0.332), and 54/60 vs. 55/60 on the two memory-updated families (T3 24/30 vs. 25/30; T5 30/30 vs. 30/30, p = 1.000; T1 21/30 vs. 21/30, T2 29/30 vs. 30/30, T4 22/30 vs. 24/30, T6 28/30 vs. 29/30). This null difference directly narrows our mechanistic claim: deterministic task-family grounding, checkpoint splitting, four-view 3D estimation, and guarded safe-Z PD control account for the bulk of RoboTeach's gain over K2, whereas persisted calibration memory alone was statistically neutral once T1/T2/T4/T6 converged on default priors.

### 5.4. Scene-Clustered 3D Perception, Extrinsic Miscalibration, Non-Cuboid Shapes, and 180 Paraphrases

Table 4 evaluates perception accuracy across 60 scenes (30 nominal/unoccluded + 30 stacked-occluded per regime) using 2,000-resample scene-clustered 95% confidence intervals (`benchmark/results/perception_clustered_benchmark.json`). Separating the four small cubes ($n = 120$) from all six scene objects ($n = 180$, including `brown_box` and `obstacle_wall`) explains why single-view overhead RMSE appears moderate on thin cubes (4.25 mm nominal, [4.03, 4.46]) yet jumps to 23.85 mm ([23.82, 23.88]) across all six entities (83.33% < 40 mm), because single-view deprojection returns top rim/wall elevations rather than volumetric centroids. Four-view fusion maintains 2.74 mm ([2.58, 2.91]) on cubes and 2.63 mm ([2.52, 2.75]) across all six entities (100.0% < 20 mm). Under stacked occlusion ($n = 60$ lower-cube queries), naive top-view detection still returned estimates for 60/60 occluded cubes (via residual edge pixels or top-cube bleed), yielding 43.91 mm RMSE ([37.20, 50.62]) with 44/60 (73.33%, [58.33, 86.67]) falling under 40 mm nominally and 40/60 (66.67%, [51.67, 80.00]) under matched noise (16/60 and 20/60 exceeded 40 mm). Lateral ray compensation reduced occluded RMSE to 27.91 mm ([27.00, 28.97]) nominally and 27.68 mm ([26.91, 28.62]) perturbed, lifting < 40 mm accuracy to **100.0% (60/60)** with tight IQR = 2.18 mm (nominal) and 1.77 mm (perturbed).

Under **true uncompensated extrinsic miscalibration**—rendering depth/RGB with ±3.0 mm / ±1.5° camera jitter and $\sigma_d = 3.0$ mm depth noise while deprojecting with nominal camera matrices—unoccluded error rose cleanly from 2.63 mm to 15.27 mm ([13.62, 16.78], 87.22% < 20 mm, 100.0% < 40 mm) versus 28.50 mm naive (62.22% < 20 mm, 83.33% < 40 mm), while occluded < 40 mm accuracy declined realistically from 100.0% to 80.00% ([66.67, 93.33], RMSE 32.86 mm, [28.93, 36.55]) vs. 50.00% (47.18 mm) for single-view. Across 30 randomized yaw poses of non-cuboid geometries, four-view localization achieved 2.35 mm RMSE ([1.99, 2.69]) on a 50 mm cube, 4.56 mm ([4.41, 4.70]) on a 48 × 56 mm upright cylinder, and 4.67 mm ([4.49, 4.86]) on a 96 × 42 × 42 mm elongated block, with 30/30 (100.0%, CI [88.65, 100.0]) physical grasp success on every geometry.

Across the expanded **180-paraphrase bilingual benchmark** (90 TR, 90 EN; 15 TR + 15 EN per family T1–T6, `benchmark/results/paraphrase_benchmark_180.json`), the canonical ontology achieved 180/180 (100.0%, CI [97.91, 100.0]) exact match across canonical family, object ordering, pairs, container, initial stack, and checkpoint count, versus 76/180 (42.22%, CI [35.24, 49.53]; TR 40.00%, EN 44.44%; T5 = 0.0%, T6 = 0.0%) for naive keyword parsing (McNemar p = 9.86e-32). On 60 live cross-lingual and intra-lingual pairs using `gpt-6-luna`, free-form LLM key naming produced identical strings on only 2/60 (3.33%, CI [0.92, 11.36]) pairs versus 60/60 (100.0%) for canonical ontology routing (p = 6.94e-18).

**Table 4.** Scene-Clustered 3D Perception Accuracy (60 Scenes/Regime, 2,000-Resample 95% CIs) & Geometry Generalization

| Regime & Query Subset | Naive Top RMSE [95% CI] | Naive < 40 mm | 4-View RMSE [95% CI] | 4-View MAE | 4-View Med (IQR) | 4-View < 40 mm |
| :-- | :--: | :--: | :--: | :--: | :--: | :--: |
| **Nominal** — 4 Cubes (n = 120) | 4.25 [4.03, 4.46] mm | 100.0% | **2.74 [2.58, 2.91] mm** | 2.36 mm | 2.11 (2.34) mm | **100.0%** |
| **Nominal** — All 6 Objects (n = 180) | 23.85 [23.82, 23.88] mm | 83.33% | **2.63 [2.52, 2.75] mm** | 2.29 mm | 2.11 (2.17) mm | **100.0%** |
| **Nominal** — Occluded (n = 60) | 43.91 [37.20, 50.62] mm | 73.33% | **27.91 [27.00, 28.97] mm** | 27.76 mm | 26.89 (2.18) mm | **100.0%** |
| **Perturbed Render** — All 6 (n = 180) | 24.12 [23.74, 24.49] mm | 83.33% | **3.99 [3.91, 4.06] mm** | 3.90 mm | 3.57 (0.84) mm | **100.0%** |
| **Perturbed Render** — Occ. (n = 60) | 44.09 [37.69, 50.92] mm | 66.67% | **27.68 [26.91, 28.62] mm** | 27.57 mm | 26.84 (1.77) mm | **100.0%** |
| **True Ext. Miscal.** — All 6 (n = 180) | 28.50 [27.53, 29.49] mm | 83.33% | **15.27 [13.62, 16.78] mm** | 14.37 mm | 15.43 (8.22) mm | **100.0%** |
| **True Ext. Miscal.** — Occ. (n = 60) | 47.18 [40.08, 54.39] mm | 50.00% | **32.86 [28.93, 36.55] mm** | 31.21 mm | 32.25 (16.52) mm | **80.00%** |
| **Non-Cuboid** — Cyl (48×56 mm, 30) | — | — | **4.56 [4.41, 4.70] mm** | 4.54 mm | 4.62 (0.66) mm | **30/30 Grasp** |
| **Non-Cuboid** — Elong (96×42×42, 30) | — | — | **4.67 [4.49, 4.86] mm** | 4.64 mm | 4.38 (0.82) mm | **30/30 Grasp** |

### 5.5. Paired VLM Critic Audits Against Ground Truth

Table 5 reports both the initial $N = 120$ paired audit (73 passes, 47 failures) and an independent strict-parse replication ($N = 120$, 72 passes, 48 failures, zero API/parse errors). Binary accuracies did not differ significantly (78.33% vs. 80.83% in the strict replication, exact McNemar p = 0.736, with 16 vs. 19 discordant pairs). Instead, the results reveal a pronounced operational trade-off: non-reasoning `gpt-4.1` delivered **2.17× to 2.67× faster** median evaluation (1,587.0 ms and 1,480.9 ms vs. 3,444.6 ms and 3,952.1 ms) and higher recall (79.45% and 81.94%), whereas reasoning `gpt-6-luna` was significantly more conservative on failed rollouts—reducing false approvals on true failures from 8/47 (17.02%) to 2/47 (4.26%) initially and from 13/48 (27.08%) to 3/48 (6.25%) in the strict replication (10 vs. 0 discordant failures, exact McNemar p = 0.002).

**Table 5.** Paired N = 120 VLM Critic Audits Against the Isolated Simulator Oracle (Initial and Strict-Parse Replications)

| Audit Run & Metric | Cross-Family Model `gpt-4.1` | Intra-Family Model `gpt-6-luna` | Statistical Comparison / Trade-Off |
| :-- | :--: | :--: | :-- |
| **Initial (73 pass, 47 fail)** TP/TN/FP/FN | 58 / 39 / 8 / 15 | 55 / 45 / 2 / 18 | Zero API/parse errors (N = 120) |
| **Initial** Accuracy / κ / Precision | 80.83% / 0.6082 / 87.88% | **83.33% / 0.6702 / 96.49%** | Both within substantial agreement [44] |
| **Initial** Recall / Specificity / Fail-FP | **79.45%** / 82.98% / 17.02% | 75.34% / **95.74% / 4.26%** | `gpt-6-luna` reduces false approvals 4.0× |
| **Initial** Latency p50 (p95) [ms] | **1,587.0 (2,581.6)** | 3,444.6 (5,708.0) | `gpt-4.1` is **53.9% faster (2.17×)** |
| **Strict Re-run (72 pass, 48 fail)** TP/TN/FP/FN | 59 / 35 / 13 / 13 | 52 / 45 / 3 / 20 | 120/120 valid strict field parses |
| **Strict Re-run** Accuracy / κ / Precision | 78.33% / 0.5486 / 81.94% | **80.83% / 0.6230 / 94.55%** | Paired accuracy McNemar p = 0.736 (n.s.) |
| **Strict Re-run** Recall / Specificity / Fail-FP | **81.94%** / 72.92% / 27.08% | 72.22% / **93.75% / 6.25%** | Fail-FP McNemar p = 0.002 (10 vs. 0) |
| **Strict Re-run** Latency p50 (p95) [ms] | **1,480.9 (2,607.9)** | 3,952.1 (6,524.4) | `gpt-4.1` is **62.5% faster (2.67×)** |

## 6. Discussion, Limitations, and Sim-to-Real Roadmap

### 6.1. Isolating Architectural Drivers and Feedback Mechanics

The complete RoboTeach configuration exceeded the four-view open-loop baseline by 28.33 percentage points. The component tests show how performance changed when groups of features were removed. They do not isolate each feature’s contribution. Only two task families acquired changed saved settings, and testing those settings separately did not establish an improvement. In the repeat verdict evaluation, gpt-4.1 was faster and gpt-6-luna approved fewer simulator failures.

### 6.2. Methodological Limitations and Simulation-Only Boundaries

Four limitations bound our findings. First, in the LOO suite, −Ontology concurrently disabled sub-goal checkpoints and symbolic `task_spec` injection (-47.78 pp), while −Priors disabled `auto_safe_lift` (-6.11 pp), preventing strict single-variable causal attribution inside those two rows outside the separate 90k persisted-memory control. Second, `T6_OBSTACLE_CLEARANCE`'s oracle evaluates terminal stack stability rather than verifying collision-free obstacle transit paths, and T5 reached the five-iteration calibration cap because VLM sensitivity (63.16% recall in calibration n = 33) rejected valid rollouts. Third, because `gpt-4.1` (non-reasoning) and `gpt-6-luna` (low-reasoning) differ across both architecture and reasoning depth, Table 5 cannot separate cross-family independence from reasoning budget. Fourth, chromatic ratio masking and fixed 25 mm lateral ray compensation in Eq. (2) are engineered for uniform primitive shapes; while 96 × 42 × 42 mm blocks and 48 × 56 mm cylinders achieved 30/30 grasps, irregular concave objects will require learned shape completion.

Most importantly, **all experiments were conducted exclusively in PyBullet rigid-body simulation with zero physical robot validation.** Sustaining 81.67% under combined physics/sensor domain randomization and 100.0% unoccluded < 40 mm accuracy under true uncompensated ±3.0 mm / ±1.5° extrinsic drift provides encouraging pre-hardware evidence, yet physical deployment faces sensor speckle, lighting shadows, real table calibration drift, and compliant finger deformation absent in PyBullet. To transition onto physical 7-DOF Franka Emika Panda / Research 3 hardware, future work should execute a structured physical pilot replacing chromatic segmentation with open-vocabulary 2D instance masks [30], adding eye-to-base hand-eye calibration, deploying joint torque-impedance compliant controllers [35], and benchmarking physical 30-trial suites across cubes, cylinders, and containers alongside a real-world failure audit.

## 7. Conclusion

RoboTeach uses trial-end feedback to adjust motion settings and execution rules by task family. The complete system completed more simulated trials than the four-view open-loop baseline. In the separate comparison with the rest of the system held fixed, saved settings did not show an additional benefit. These results apply to the six tasks and the simulation conditions tested.

## Data and Code Availability and Declarations

All PyBullet simulation environments, calibrated four-view RGB-D perception modules, canonical task ontology parsers, AST-guarded PD skills, benchmark runners, and JSON result artifacts are openly available in the project repository (`https://github.com/RoboTeach-lab/roboteach`). This research received no external grant or financial support from any funding agency. The authors declare no competing financial or personal interests.

## References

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
