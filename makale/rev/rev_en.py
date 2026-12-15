import re, sys
path = sys.argv[1]
s = open(path, encoding="utf-8").read()

def rep(old, new, count=1):
    global s
    n = s.count(old)
    if n != count:
        raise SystemExit(f"[{n}x] not found/ambiguous: {old[:90]!r}")
    s = s.replace(old, new)

rep(r"\usepackage[T1]{fontenc}", "\\usepackage[T1]{fontenc}\n\\usepackage{lmodern}")
rep(r"\usepackage[hidelinks]{hyperref}",
    "\\usepackage[hidelinks]{hyperref}\n\\usepackage{fvextra}\n\\fvset{breaklines=true,breakanywhere=true,fontsize=\\footnotesize}")

# title / authors
rep(r"\title{RoboTeach: Structured Task Grounding, Multi-Camera Perception, and Feedback-Driven Calibration for Language-Guided Robotic Manipulation}",
    r"\title{RoboTeach: Structured Task Parsing and Multi-Camera Perception for Language-Guided Robot Manipulation in Simulation}")
rep(r"\ead{muhammedemin.celik@omu.edu.tr}", r"\ead{emin.celik@bil.omu.edu.tr}")
rep(r"\ead{baris.kaya@omu.edu.tr}", r"\ead{baris.kaya@bil.omu.edu.tr}")
rep(r"\ead{mahmut.ozturk@omu.edu.tr}", r"\ead{mahmut.ozturk@bil.omu.edu.tr}")

# abstract wording
rep("Ablation experiments show that most of the gain comes from task parsing and multi-camera perception.",
    "The experiments show that most of the gain comes from two sources: the task-specific placement instructions that the parser gives the language model, and the measurement of covered cubes from the side cameras.")
rep("(154/180 vs.\\ 159/180; the difference is not statistically significant, $p = 0.332$)",
    "(154/180 vs.\\ 159/180; exact McNemar test, $p = 0.332$)")
rep("but the difference was not statistically significant ($p = 0.442$).\n\\end{abstract}",
    "but the difference was not statistically significant (exact McNemar test, $p = 0.442$).\n\\end{abstract}")

# introduction
rep("Converting natural language commands into reliable physical motions in tabletop manipulation is not yet a solved problem~\\cite{billard2019trends,kroemer2021review}.",
    "Converting natural language commands into reliable physical motions in robot manipulation is not yet a solved problem~\\cite{billard2019trends,kroemer2021review}. Recent reviews of vision-language-action models and multimodal perception also stress that generalization and reliable perception remain open problems on the way to real-world applications~\\cite{kawaharazuka2025vla,uddin2026fusion}.")
rep("First, open-loop code policies, that is, methods that generate code once and execute it without observing the outcome, estimate object positions only from the depth image of an overhead camera.",
    "First, the open-loop code policy used as a baseline in this study, that is, a method that generates code once and executes it without observing the outcome, estimates object positions only from the depth image of an overhead camera in its single-camera form.")
rep("Because language models can overlook information in the middle of long inputs~\\cite{liu2024lost}, these suggestions do not change motion parameters directly and can degrade position calculations.",
    "These suggestions do not change motion parameters directly; how they are applied is left to the interpretation of the language model. A suggestion that conflicts with the task instruction can therefore lead to faulty programs.")
rep("It is a training-free system that combines an existing LLM with rule-based task parsing, multi-camera perception, code checking, and feedback-driven calibration. The contributions of this work are as follows:",
    "It is a training-free, modular framework that combines an existing LLM with rule-based task parsing, multi-camera perception, code checking, safe lifting, and feedback-driven calibration modules. Because each module can be switched on and off independently, the contribution of each can be measured separately. All experiments in this study were run in simulation. The contributions of this work are as follows:")
rep("""\\item a four-camera perception method that estimates the position of covered blocks from side cameras;
\\item a calibration loop that updates motion settings per task type and is checked separately against ground-truth positions read from the simulator;
\\item experiments that measure the contribution of each component and the conditions under which calibration is needed.""",
"""\\item a four-camera perception method that estimates the position of covered blocks from side cameras, together with automatic safe lifting that keeps the robot above obstacles and built towers;
\\item an evaluation that measures the contribution of each module and the conditions under which the language model and critic-driven calibration help, including an LLM-free deterministic planner and repeated runs;
\\item an open implementation released with the simulation environment, experiment scripts, prompts, and all result files.""")

# related work
rep("The system builds on Code-as-Policies~\\cite{liang2023cap} and ProgPrompt~\\cite{singh2023progprompt} and extends them with code checking, frictional contact physics, and calibration records kept per task type.",
    "The system builds on Code-as-Policies~\\cite{liang2023cap} and ProgPrompt~\\cite{singh2023progprompt} and extends them with code checking, frictional contact physics, and calibration records kept per task type.\n\n"
    "Work that bridges language models and symbolic planning is also closely related. LLM+P~\\cite{liu2023llmp} translates a natural-language problem description into PDDL and leaves the solution to a classical planner, and AutoTAMP~\\cite{chen2024autotamp} translates commands into a formal task specification such as signal temporal logic and solves it with a TAMP solver. KnowNo~\\cite{ren2023knowno} uses conformal prediction to detect when an LLM planner is uncertain and asks the user for help, and DoReMi~\\cite{guo2023doremi} monitors plan-execution misalignment with a vision-language model and replans. Socratic Models~\\cite{zeng2023socratic} compose several pretrained models zero-shot, using language as the intermediate representation. The task parser of RoboTeach uses a narrower intermediate representation than these approaches: a command is mapped to one of six task types and to the object roles of that type rather than to a general planning language. At the cost of covering only predefined task types, this choice guarantees that the same task reaches the same representation whatever words are used. The same representation could also be produced by a language model as structured output (for example, a JSON schema). In this study, rule-based parsing was chosen so that the task representation is not affected by the sampling variability of the language model.")

# 3.2 simulation
rep("A seven-joint Franka Emika Panda arm is mounted at the edge of a 1.10~m $\\times$ 1.10~m table.",
    "A seven-joint Franka Emika Panda arm is mounted at the edge of a 1.10~m $\\times$ 1.10~m table. The table top is at $z = 0.42$~m in the world frame, and the robot base is mounted at the same height. All positions and heights in the text are given in this frame and in meters; the center of a cube resting on the table is at $z = 0.445$~m.")
rep("whose initial positions are randomized in every trial.",
    "whose initial positions are randomized in every trial. In the default environment, the friction coefficient is 1.6 for the cubes and 1.2 for the table.")
rep("The system was tested on six tabletop tasks. The tasks, example commands, and success conditions are given in Table~\\ref{tab:tasks}.",
    "The system was tested on six tabletop tasks: Tower (ordered tower), Row (single row), Diagonal (diagonal placement), Box (placing into the box), Swap (reversing a stack), and Obstacle (carrying over an obstacle). Task names are set in italics. The tasks, example commands, and success conditions are given in Table~\\ref{tab:tasks}.")
rep("The four cubes stand in a single row with gaps of 46--95~mm.",
    "The four cubes stand on the table along a single line. The center-to-center distance of consecutive cubes is 46--95~mm, and their deviation perpendicular to the line is at most 32~mm.")
rep("The moved cube is offset by 35--115~mm from the reference cube along both axes.",
    "For every cube pair in the command, the moved cube is offset by 35--115~mm from the reference cube along both axes, and both cubes rest on the table.")
rep("tilted by at most 0.35~rad relative to the cube below it. In the Obstacle task, collisions between the robot and the wall are not checked; only the final state is evaluated.",
    "tilted by at most 0.35~rad relative to the cube below it. These thresholds tolerate small placement offsets. Because 32~mm is a loose threshold for a 50~mm cube, the sensitivity of the results to the threshold was also examined with 20~mm/0.20~rad and 10~mm/0.10~rad. In the Obstacle task, contact of the robot and the carried cube with the wall is recorded every two simulation steps in addition to the final state.")

# 3.3 parsing
rep("Because the parser recognizes only Turkish and English words, commands in other languages cannot be assigned to the correct task type.\n",
    "Initially stacked cubes are extracted from expressions such as ``zaten'', ``ba\\c{s}lang\\i\\c{c}ta'', or ``already'' in the command. When the command does not state the initial state, the task is treated as a two-cube Tower task and the two-step decomposition is not applied. Inferring the initial state from perception is outside the scope of this study.\n\n"
    "In Turkish, the word ``kutu'' (box) is used both for the cubes and for the target container (for example, ``mavi kutuyu'', the blue block, and ``kahverengi kutunun i\\c{c}ine'', into the brown box). The parser resolves this ambiguity from the surrounding structure rather than from the word itself: ``kutu'' with a color adjective is mapped to the cube of that color, and the Box task type is selected only when an expression denoting a container, such as ``i\\c{c}ine'', ``kutuya'', ``kutunun i\\c{c}ine'', or ``kaba'', is present. This rule can fail when both senses appear in one sentence with the dative suffix (for example, ``mavi kutuyu k\\i rm\\i z\\i{} kutuya koy''). Because the parser recognizes only Turkish and English words, commands in other languages cannot be assigned to the correct task type.\n")

# 3.4 perception
rep("One camera is directly above the table, and the other three are placed at oblique angles at the front, side, and opposite corners of the table (Fig.~\\ref{fig:cams}a). In each camera, pixels belonging to an object are separated by color thresholds,",
    "One camera is directly above the workspace, and the other three view it obliquely from the front, side, and opposite diagonal directions (Fig.~\\ref{fig:cams}a). The camera positions, look-at points, field of view, and depth range are given numerically in \\ref{app:a}. PyBullet's nonlinear depth buffer is converted to metric depth using the near (0.1~m) and far (3.0~m) clipping planes of the camera. In each camera, pixels belonging to an object are separated by color thresholds (\\ref{app:a}),")
rep("and its height from the height of the top surface. For a cube that lies under another cube,",
    "and its height from the height of the top surface. A fully visible cube face produces about 870 points in the overhead camera, so the threshold of 24 points corresponds to about 3\\% of a face and prevents a position from being computed from a few edge pixels of a mostly covered cube. For a cube that lies under another cube,")
rep("by moving the median point of the visible surface away from the camera by half the cube width:",
    "by moving the median point of the visible surface away from the camera along the horizontal viewing direction:")
rep("$\\mathbf{u}_{xy}$ is the unit vector from the camera toward this point, and $r = 25$~mm is the half-width of the cube. When more than one side camera sees the cube, the median of the estimates is taken.",
    "$\\mathbf{u}_{xy}$ is the unit vector from the camera toward this point, normalized in the horizontal plane, and $r = 25$~mm is the half-width of the cube. When more than one side camera sees the cube, the median of the estimates is taken. The coefficient 0.82 was chosen by hand in preliminary trials during development. Because an oblique camera sees two faces of a cube together, the median of the visible points lies farther than the half-width from the center, so the optimal coefficient is larger than 1. A later measurement (60 scenes, 120 covered cubes, 360 side views) found a median optimal coefficient of 1.16, with a horizontal position error of 8.5~mm for 0.82 and 2.9~mm for 1.2 (\\ref{app:a}). All experiments used 0.82, so the reported results correspond to this value.")
rep("(b) Estimating the center of a covered cube from a side camera.}",
    "(b) Estimating the center of a covered cube from a side camera (Eq.~\\eqref{eq:ray}).}")

# 3.5 code generation
rep("\\subsection{Code Generation and Safe Execution}", "\\subsection{Code Generation, Code Checking, and Safe Lifting}")
rep("The \\texttt{gpt-6-luna} model was used for code generation. The model is given",
    "The \\texttt{gpt-6-luna} model was used for code generation through the OpenAI API (accessed November--December 2026). Because the model does not accept a temperature parameter, the reasoning effort was set to ``low'' and the response limit to 1,200 tokens. All model settings are given in \\ref{app:a} and the prompt templates in \\ref{app:b}. The model is given")
rep("Programs containing loops, conditionals, module imports, or calls to functions other than these five commands are rejected.",
    "Programs containing loops, conditionals, module imports, or calls to functions other than these five commands are rejected. A rejected program is not executed and the trial counts as a failure. Only empty responses are retried, up to five times, increasing the response limit by 250 tokens each time. The full signatures of the commands are given in \\ref{app:a}.")
rep("When automatic safe lifting is enabled, the robot rises before every horizontal move longer than 35~mm",
    "Safe lifting is a rule, applied inside the motion commands and independently of the code generated by the language model, that raises the robot above the tallest detected object before horizontal moves. When it is enabled, the robot rises before every horizontal move longer than 35~mm")
rep("and $z_{\\text{goal}}$ is the goal height of the move, all in meters.",
    "and $z_{\\text{goal}}$ is the goal height of the move, all in meters. In the equation, 0.47~m corresponds to the top face of a cube resting on the table and the 0.82~m upper limit to 40~cm above the table; the margins of 0.11~m and 0.085~m and the 0.82~m limit were chosen by hand during design.")
rep("""Each joint is controlled at 240~Hz by the proportional-derivative (PD) controller in Eq.~\\eqref{eq:pd}:""",
    """At every simulation step, the profile produces an intermediate joint target with Eq.~\\eqref{eq:pd}:""")
rep("""s(\\tau) = 10\\tau^3 - 15\\tau^4 + 6\\tau^5, \\qquad \\mathbf{u}(t) = K_p\\left(\\mathbf{q}_{\\text{ref}}(t) - \\mathbf{q}(t)\\right) - K_d\\,\\dot{\\mathbf{q}}(t)""",
    """s(\\tau) = 10\\tau^3 - 15\\tau^4 + 6\\tau^5, \\qquad \\mathbf{q}_{\\text{ref}}(t) = \\mathbf{q}_0 + s(t/T)\\,\\big(\\mathbf{q}_{\\text{goal}} - \\mathbf{q}_0\\big)""")
rep("where $\\tau \\in [0, 1]$ is normalized time, $\\mathbf{q}$ are the joint angles, $\\mathbf{q}_{\\text{ref}}$ is the reference trajectory, and $K_p$ and $K_d$ are the controller gains.",
    "where $\\tau = t/T \\in [0, 1]$ is normalized time, $T$ is the motion duration, and $\\mathbf{q}_0$ and $\\mathbf{q}_{\\text{goal}}$ are the start and goal joint angles. The intermediate targets are sent to PyBullet's position control mode (POSITION\\_CONTROL). In this mode, the joint motors are solved as constraints, the position and velocity errors are weighted with gains of 0.28 and 1.05, and the motor torque is limited to 240~N$\\cdot$m for the first four joints and 140~N$\\cdot$m for the last three. Because the gravity load is handled by this motor constraint within the torque limits, no separate gravity compensation term is used. The duration $T$ of a motion segment is 85--160 simulation steps (0.35--0.67~s) depending on the type of motion, and at the end of each segment the robot is held at the target pose for 35 steps.")

# 3.6 critic
rep("The \\texttt{gpt-4.1} model was used as the critic. The critic is given images of the scene from the front, top, and side cameras together with the detected object positions, and is asked for a success decision and a failure type.",
    "A VLM critic rather than the simulator is used in calibration because the true object positions are not known once the system is transferred to a real robot. Ground-truth positions read from the simulator are used only in the evaluation trials and in auditing the critic. The \\texttt{gpt-4.1} model was used as the critic with temperature 0. In Section~4.6 this model gives more false approvals than \\texttt{gpt-6-luna} but decides in about half the time. The effect of the critic choice on calibration was examined separately by repeating calibration with a \\texttt{gpt-6-luna} critic. The critic receives the front, top, and side camera images combined side by side into a single image. The opposite camera is not included because it sees largely the same region as the side camera. The critic also receives the detected object positions, so perception errors can propagate into its decision; the accuracy of a critic without positions was measured separately in Section~4.6. The critic is asked for a success decision and a failure type.")
rep("Because records are kept per task type, the same record is used when the same task is requested with different words.",
    "Because records are kept per task type, the same record is used when the same task is requested with different words. The values in Table~\\ref{tab:failures} were set by hand in preliminary trials. The alignment and box-rim corrections write values that already exist in the default settings (62~mm spacing and three placement points in the box), so they do not change the motion settings and only add the corresponding correction rule. In this respect, calibration is not an optimization method but a lookup table that applies predefined corrections per failure type. Re-measurement in the hidden-cube correction is disabled by default because it requires the arm to return to a rest pose that does not occlude the cameras after every release, which lengthens each trial.")

# 4.1 evaluation
rep("Thirty different random initial scenes were used for each task, and all methods were tested on the same 180 scenes.",
    "Thirty different random initial scenes were used for each task. With six tasks this gives 180 scenes in total, and every method was tested on each of these 180 scenes with the same initial positions.")
rep("3~mm noise was added to depth measurements,",
    "zero-mean Gaussian noise with a standard deviation of 3~mm was added to depth measurements,")
rep("Differences with $p$ below 0.05 are considered statistically significant.",
    "Differences with $p$ below 0.05 are considered statistically significant. For multiple task-level comparisons, $p$ values were adjusted with the Holm--Bonferroni method. Non-significant differences are not interpreted as equivalence but are reported together with their confidence intervals. To measure the sampling variability of the language model, the main methods were run three times independently on the same 180 scenes, and results are also reported as mean $\\pm$ standard deviation.")

# 4.2
rep("\\subsection{Main Results}", "\\subsection{Comparison of Methods}")
rep("In the Diagonal task, no clear difference was observed between the two methods (25 vs.\\ 26).",
    "In the Diagonal task, the success of the two methods was close (25 vs.\\ 26).")
rep("This indicates that safe lifting already removes the effect of a low transit height.",
    "Because the confidence interval of the difference includes zero, this experiment does not show a contribution of calibration. A plausible explanation is that safe lifting already prevents most of the failures caused by a low transit height.")

# 4.5
rep("4.6~mm for a cylinder with a diameter of 48~mm",
    "in this experiment the shape of the object was not given to the perception method, and the cube value $r = 25$~mm was used in Eq.~\\eqref{eq:ray}; the error was 4.6~mm for a cylinder with a diameter of 48~mm")
rep("\\textit{Note:} In the depth noise condition, noise with a standard deviation of 3~mm was added to depth measurements.",
    "\\textit{Note:} Shares are computed over per-object measurements: six objects in 30 scenes (180 measurements) in the visible condition, and two covered cubes in 30 scenes (60 measurements) in the covered condition. In the depth noise condition, zero-mean Gaussian noise with a standard deviation of 3~mm was added to depth measurements.")

# 5 discussion
rep("The contribution of calibration remained limited.",
    "Unlike these two components, the contribution of critic-driven calibration remained limited.")
rep("First, all experiments were run in PyBullet simulation, and the system was not tested on a real robot. A real setting includes effects absent from simulation, such as sensor noise, lighting changes, camera calibration errors, and finger compliance. Transfer to a real Franka Emika Panda would require replacing color-threshold segmentation with a method based on vision-language features~\\cite{radford2021clip}, calibrating the cameras to the robot, and validating each task with at least 30 trials. Second, in the Obstacle task, collisions between the robot and the wall are not checked; only the final state is evaluated.",
    "First, all experiments were run in PyBullet simulation, and the findings are limited to the simulation conditions tested. Validation on a real robot is left to future work. Second, the task-specific placement instructions were written by hand for each task type, and parser accuracy was measured with command phrasings prepared by the authors; no test with phrasings written by independent people was carried out.")
rep("Fourth, \\texttt{gpt-4.1} and \\texttt{gpt-6-luna} differ both in model family and in reasoning capability, so it cannot be determined which of these two factors causes the difference in Table~\\ref{tab:critic}.",
    "Fourth, \\texttt{gpt-4.1} and \\texttt{gpt-6-luna} both belong to the GPT family of the same provider, and \\texttt{gpt-6-luna} also generates the code, so it judges the outcome of its own programs. Same-family bias~\\cite{zheng2023judging} therefore cannot be ruled out; no comparison with a critic from another provider or an open-weight model was made. Because closed and continuously updated models were used for code generation and as the critic, results may change when model versions change. Model identifiers, access dates, and all prompts are therefore given in \\ref{app:a} and \\ref{app:b}.")

# 6 conclusion
rep("This paper presented RoboTeach, a training-free system that converts natural language commands into robot motion.",
    "This paper presented RoboTeach, a training-free, modular framework that converts natural language commands into robot motion. The framework consists of task parsing, multi-camera perception, code generation and checking, safe lifting, and calibration modules. Because the modules can be switched on and off independently, the contribution of each can be measured separately.")
rep("The findings are limited to the six task types and the simulation conditions tested.",
    "The findings are limited to the six task types and the simulation conditions tested. The code, experiment scripts, and result files of the framework are openly available, so new task types, other language models, and validation on a real robot can be tested on the same structure.")

# declarations
rep("\\textbf{Declaration of generative AI use:} [To be completed by the authors.]",
    "\\textbf{Declaration of generative AI and AI-assisted technologies in the writing process:} During the preparation of this work the authors used Claude (Anthropic) for language editing of the manuscript and for developing the experiment scripts. After using this tool, the authors reviewed and edited the content as needed and take full responsibility for the content of the publication. The language models that are part of the method (\\texttt{gpt-6-luna} and \\texttt{gpt-4.1}) are described in Section~3 and \\ref{app:a}.")

rep("\\bibliographystyle{elsarticle-num}", "\\input{ekler_en}\n\n\\bibliographystyle{elsarticle-num}")

# italic task names in body
head, body = s.split("\\end{frontmatter}", 1)
names = r"(?<![\\\w{/_-])(Tower|Row|Diagonal|Box|Swap|Obstacle)(?![\w}_-])"
out = []
for line in body.split("\n"):
    if any(k in line for k in ("\\includegraphics", "\\label", "\\hypertarget", "\\input")):
        out.append(line); continue
    out.append(re.sub(names, r"\\textit{\1}", line))
s = head + "\\end{frontmatter}" + "\n".join(out)
open(path, "w", encoding="utf-8").write(s)
print("en ok")
