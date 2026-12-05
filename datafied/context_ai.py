"""Context for the AI capability stories (stories_ai.py). Same rules as context.py: plain language, general
well-established reasons only, no figures, written by hand."""

ECI = ("The Epoch Capabilities Index (ECI) is a single score per model that Epoch AI fits from its results on "
       "dozens of benchmarks, so models tested on different benchmarks can be compared on one scale. Higher is "
       "more capable; the scale has no fixed maximum.")

AI_MORE = {
    "ai-smartest": (
        ECI,
        "Scores rise with the computing power used in training, the quality of training data, and how much a "
        "model is trained to reason step by step. The top models are often close, within the index's margin of "
        "error."),
    "ai-math-contest": (
        "The share of problems from mock AIME exams (the American Invitational Mathematics Examination, a "
        "qualifier for the US math olympiad) that a model solves, in Epoch AI's runs.",
        "Competition math rewards careful multi-step reasoning. Models that are trained to reason at length "
        "before answering, and allowed more time to think, score far higher."),
    "ai-frontiermath-t4": (
        "The share of FrontierMath Tier 4 problems a model solves: the hardest tier of unpublished problems "
        "written by research mathematicians, in Epoch AI's runs.",
        "These problems can take human experts days. Scores depend on deep reasoning, long chains of calculation "
        "and checking, and how long the model is allowed to work."),
    "ai-arc-agi": (
        "The share of ARC-AGI-2 puzzles solved: small grid puzzles where the model must find a visual rule from a "
        "few examples and apply it. Most people solve them; they were designed to be hard for AI.",
        "The puzzles test adapting to new problems rather than recalling knowledge, so scores reflect general "
        "reasoning. Allowing more thinking time, at a higher cost per task, raises scores."),
    "ai-simplebench": (
        "The share of SimpleBench questions answered correctly: multiple-choice questions about everyday "
        "situations, written to trick models with irrelevant detail. Most adults get them right.",
        "Models can be misled by details that look important but are not. Stronger reasoning and common sense "
        "about the physical and social world raise scores."),
    "ai-agents-work": (
        "The score on APEX-Agents: long, multi-step tasks drawn from professional jobs, which a model carries "
        "out as an agent using tools and files.",
        "Agent tasks need planning, using tools correctly and checking work over many steps. A single mistake "
        "can fail a whole task, so reliability matters as much as knowledge."),
    "ai-freelance": (
        "The share of real freelance projects, of the kind posted on online work marketplaces, that a model "
        "completed to a standard a paying client would accept (the Remote Labor Index).",
        "Real projects combine many skills and file types and are judged as a whole, so even strong models "
        "complete only part of them. It is one of the closest measures of AI doing whole jobs."),
    "ai-geoguess": (
        "The share of photos for which a model names the right country, from street-level and landscape images "
        "(GeoBench).",
        "Models spot clues such as plants, road markings, signs, architecture and light. Strong image "
        "understanding and broad world knowledge raise scores."),
    "ai-frontier-records": (
        ECI + " Each step in the line is a new record: a model that beat every model released before it.",
        "Records come in quick succession because several well-funded labs release new models every few months, "
        "each trained with more compute and better methods."),
    "ai-us-china": (
        ECI + " Each line is the best score released so far by developers based in that country.",
        "US labs have had more advanced chips and larger training runs. Chinese labs have narrowed gaps by "
        "training efficiently and releasing many open models, under limits on chip exports."),
    "ai-open-closed": (
        ECI + " Open-weight models can be downloaded and run by anyone; closed models are only available "
        "through the developer's app or API.",
        "Closed models usually come from the labs with the most compute. Open models tend to follow a few months "
        "behind as other labs learn and share methods."),
    "ai-lab-race": (
        ECI + " Each line is the best score a lab has released so far.",
        "Labs leapfrog each other as they release new models every few months. Leads tend to be small and "
        "short-lived at the top."),
    "ai-metr-records": (
        "METR's time horizon: the length of software tasks, measured by how long they take skilled humans, that "
        "a model completes successfully half the time. Each step is a new record. The scale is logarithmic.",
        "Longer horizons need a model that can plan, use tools and fix its own mistakes over many steps. METR "
        "has found this length growing exponentially in recent years."),
    "ai-capability-scatter": (
        ECI + " Each dot is one model, placed by its release date and its score, and coloured by where its "
        "developer is based.",
        "Many models are released each month at very different sizes and prices, so scores spread widely. The "
        "upper edge of the cloud is the frontier."),
    "ai-lab-share": (
        "Which labs built the 50 models with the highest Epoch Capabilities Index scores.",
        "Building top models takes huge amounts of computing power, money and research staff, which few labs "
        "have. Labs that release many versions take more places."),
    "ai-skills-map": (
        "The share of each test passed by the most capable model of each leading lab: science questions (GPQA "
        "Diamond), hard math (FrontierMath tiers 1-3), visual puzzles (ARC-AGI-2), trick questions (SimpleBench), "
        "short facts (SimpleQA Verified) and chess puzzles. Scores are rounded to whole percent.",
        "Labs train their models with different priorities and data, so each has strengths. Some tests, like "
        "science questions, are nearly solved by all top models, while facts and chess still separate them."),
    "ai-frontiermath": (
        "The share of FrontierMath tier 1-3 problems a model solves: unpublished problems written by "
        "mathematicians, from hard competition level to research level, in Epoch AI's runs.",
        "Scores depend on a model's reasoning ability and how long it is allowed to think. The problems were "
        "designed so answers cannot be guessed or found online."),
}
