"""Context for the topics and stories added with the WHO, IMF, CDC, Epoch AI and long-run history sources.
Same rules as context.py: plain language, general well-established drivers only, no figures, written by hand."""

MORE = {
    # WHO
    "life-expectancy-60": (
        "How many more years a 60-year-old can expect to live, at today's death rates for older people.",
        "It depends mostly on chronic disease in later life: heart disease, stroke, cancer and diabetes, and how "
        "well health systems detect and treat them. Smoking, diet and access to care over a lifetime also matter."),
    "air-pollution": (
        "The average yearly concentration of fine particles (PM2.5) in the air people breathe, modelled by WHO from "
        "satellites and ground monitors. WHO's guideline is 5 micrograms per cubic meter.",
        "Levels are highest where desert dust is common and where coal, traffic, industry and the burning of wood, "
        "dung or crop waste for cooking and farming add smoke. Weather and geography can trap it."),
    "health-coverage": (
        "WHO's index of how well essential health services reach people, from 0 to 100. It combines coverage of "
        "services such as vaccination, maternal care, treatment for infectious disease and care for chronic disease.",
        "Coverage follows health spending, the number of trained health workers and whether care is free or "
        "affordable at the point of use. Rural distance and conflict lower it."),
    "inactivity": (
        "Adults who do less than WHO's recommended 150 minutes of moderate activity a week, counting work, travel "
        "and leisure.",
        "It is higher where most jobs are seated, people drive rather than walk, and heat or a lack of safe public "
        "space keeps people indoors. Farming and manual work keep activity higher in poorer countries."),
    "underweight": (
        "Adults with a body mass index under 18.5, adjusted for differences in age structure between countries.",
        "Underweight is most common where food is scarce or poor in nutrients, and where infections and poverty "
        "are widespread. It falls as incomes and food supply rise."),
    # IMF
    "gdp-growth": (
        "How much a country's economy grows this year after taking out inflation, as estimated by the IMF in its "
        "World Economic Outlook. The year is not over, so these are estimates.",
        "Growth swings with oil and commodity output, recovery after crises or conflict, and investment. Poorer "
        "economies can grow faster because they are catching up, while rich ones usually grow slowly."),
    "gdp-growth-next": (
        "How much the IMF projects each economy will grow next year after inflation. These are forecasts, not "
        "measurements, and the IMF revises them twice a year.",
        "Forecasts follow expected oil and commodity output, recoveries after crises, investment and population "
        "growth. Countries returning from a slump can show high rates from a low base."),
    "inflation-next": (
        "How fast the IMF projects consumer prices will rise next year. These are forecasts and are revised often.",
        "Very high inflation usually follows a falling currency, governments financing deficits by printing money, "
        "or supply shocks. Countries with independent central banks and stable currencies tend to stay low."),
    "government-debt": (
        "Everything a country's governments owe, as a share of one year of its economic output (GDP), as estimated "
        "by the IMF.",
        "Debt builds up through years of deficits, recessions, wars and bank rescues. Rich countries can usually "
        "borrow more cheaply and for longer, so they can carry higher debt than poorer ones."),
    "gdp-per-capita-usd": (
        "The value of everything an economy produces in a year, divided by its population, converted to US dollars "
        "at market exchange rates (IMF estimate for this year). It is not adjusted for local prices.",
        "It reflects productivity, education, capital and natural resources. Exchange rates move it a lot: a "
        "weaker currency lowers the dollar figure even if nothing changes at home."),
    # CDC BRFSS (US states)
    "us-smoking": (
        "Adults who have smoked at least 100 cigarettes in their life and smoke now, from the CDC's yearly phone "
        "survey of more than 400,000 adults.",
        "Smoking is more common where incomes and education levels are lower, tobacco taxes are low and smoke-free "
        "laws are weaker. It has fallen in every state over the past two decades."),
    "us-obesity": (
        "Adults whose body mass index is 30 or higher, based on the height and weight they report in the CDC survey.",
        "Rates are higher where incomes are lower, healthy food costs more or is harder to reach, and daily life "
        "involves more driving and less walking. Self-reported weight tends to understate the true rate."),
    "us-depression": (
        "Adults who have ever been told by a doctor or other health professional that they have depression.",
        "Diagnosed rates depend both on how common depression is and on how often people see providers who "
        "diagnose it. Poverty, chronic illness and isolation raise the risk."),
    "us-diabetes": (
        "Adults who have ever been told by a doctor that they have diabetes, not counting diabetes during pregnancy.",
        "Diabetes is linked to obesity, age, inactivity and income. States with older, lower-income populations "
        "and higher obesity rates have more of it."),
    "us-binge-drinking": (
        "Adults who had 5 or more drinks (men) or 4 or more (women) on one occasion at least once in the past month.",
        "Binge drinking is more common among younger adults and in places with a strong drinking culture, many "
        "bars and lower alcohol taxes. Cities with many young residents rank high."),
    "us-vaping": (
        "Adults who currently use e-cigarettes or other vaping products, every day or on some days.",
        "Vaping is most common among young adults and in states where smoking is also common. State taxes and "
        "flavor rules affect how easy and cheap it is."),
    "us-no-exercise": (
        "Adults who did no physical activity or exercise outside of their job in the past month.",
        "Inactivity is higher where incomes are lower, people work long or physical hours, neighborhoods lack "
        "safe places to walk, and chronic illness is common."),
    "us-cost-barrier": (
        "Adults who needed to see a doctor in the past year but did not because of the cost.",
        "It is higher where more people are uninsured or underinsured, which depends on Medicaid rules, "
        "job-based coverage and incomes."),
    "us-poor-health": (
        "Adults who describe their own general health as fair or poor rather than good, very good or excellent.",
        "Self-rated health tracks chronic disease, disability, income and age. It is a strong predictor of future "
        "illness and death."),
    "us-mental-distress": (
        "Adults who say their mental health, including stress, depression and problems with emotions, was not "
        "good on 14 or more of the past 30 days.",
        "Frequent distress is more common among people with low incomes, chronic illness, disability or "
        "unemployment, and among younger adults."),
    "us-no-doctor": (
        "Adults who say they do not have one person they think of as their personal doctor or health care provider.",
        "It is higher among younger adults, people without insurance and places with fewer primary care providers, "
        "often in fast-growing or rural states."),
    "us-checkup": (
        "Adults who visited a doctor for a routine checkup within the past year.",
        "Checkups are more common among older adults, people with insurance and places with more primary care "
        "providers. Cost and distance keep rates lower."),
    # AI research (OWID / CSET)
    "ai-research": (
        "The number of scholarly articles on artificial intelligence published in a year by authors in each "
        "country, compiled by Georgetown University's CSET.",
        "Output follows the size of a country's research system: the number of universities, researchers and "
        "research funding. Large countries publish the most in total, even if smaller ones publish more per person."),
    # Epoch AI: models
    "ai-labs": (
        "How many notable AI models each developer released in the past 12 months. Epoch AI counts a model as "
        "notable if it was state of the art, highly cited, historically important or widely used.",
        "Releasing many notable models takes large amounts of computing power, money and research staff, which "
        "only a few companies have. Labs also differ in how often they publish versions rather than one big model."),
    "ai-countries": (
        "How many notable AI models were released in the past 12 months by developers based in each country. A "
        "model built by labs in two countries counts for both.",
        "Model development is concentrated where the largest AI companies, investors and computing clusters are. "
        "Access to advanced chips and to research talent shapes which countries can build frontier models."),
    "ai-compute-trend": (
        "The computing power used to train the most compute-intensive notable AI model of each year, in FLOP "
        "(floating-point operations, single arithmetic steps). The scale is logarithmic: each gridline is ten times "
        "the one below. Only estimates Epoch AI rates confident or likely are used.",
        "Developers found that larger models trained on more data with more compute perform better, so they have "
        "spent more on chips and electricity every year. Better chips also make each operation cheaper."),
    "ai-biggest-models": (
        "The total number of arithmetic operations (FLOP) used to train each model, estimated by Epoch AI from "
        "published details. Only estimates Epoch rates confident or likely are shown; many recent models do not "
        "disclose enough to be estimated.",
        "Training compute depends on model size, the amount of training data and how long the developer trains. "
        "Companies with the largest chip clusters can train the biggest models."),
    "ai-training-cost": (
        "Epoch AI's estimate of what the computing for a model's final training run cost, in 2023 US dollars. "
        "It leaves out staff, research experiments and data, so the full cost of a model is higher.",
        "Cost rises with the amount of compute used and falls as chips become cheaper per operation. The largest "
        "runs use tens of thousands of chips for months."),
    "ai-open-share": (
        "The share of each year's notable AI models whose trained weights anyone can download, under any license.",
        "Some developers release weights to attract researchers and users or to build a platform. Others keep "
        "them closed to protect their investment or to limit misuse."),
    "ai-models-per-year": (
        "How many AI models released each year Epoch AI counts as notable: state of the art, highly cited, "
        "historically important or widely used.",
        "The count rose as deep learning took off after 2012 and as more companies entered the field. It reflects "
        "Epoch's notability criteria, not every model ever built."),
    # Epoch AI: benchmarks
    "ai-gpqa": (
        "The share of questions in GPQA Diamond a model answers correctly. The test has 198 multiple-choice "
        "questions in biology, chemistry and physics written by PhD experts to be hard to look up. Scores are from "
        "Epoch AI's own runs, best setting per model.",
        "Scores rise with model scale, training data and how long a model is allowed to reason before answering. "
        "Results near the top are close, and small differences can be within the margin of error."),
    "ai-swe-bench": (
        "The share of 500 real GitHub issues from open-source Python projects that a model fixes so that the "
        "project's tests pass (SWE-bench Verified), run by Epoch AI.",
        "Results depend on the model's coding ability and on the agent setup around it, such as the tools it can "
        "use and how many steps it may take."),
    "ai-frontiermath": (
        "The share of FrontierMath problems a model solves. The problems are new, unpublished and written by "
        "mathematicians, ranging from hard competition level to research level. Run by Epoch AI.",
        "Scores depend on a model's reasoning ability and how long it is allowed to think. The problems were "
        "designed so answers cannot be guessed or found online."),
    "ai-simpleqa": (
        "The share of short factual questions a model answers correctly without searching the web (SimpleQA "
        "Verified), run by Epoch AI.",
        "It mostly reflects how much factual knowledge a model has absorbed in training and how well it avoids "
        "guessing. Larger models tend to know more."),
    "ai-chess-puzzles": (
        "The share of chess puzzles a model solves by finding the right moves, in Epoch AI's test of language models "
        "(not dedicated chess engines, which are far stronger).",
        "General-purpose models were not built for chess, so scores reflect how well their reasoning carries over "
        "to a game that rewards calculating several moves ahead."),
    "ai-metr": (
        "METR's time horizon: the length of software tasks, measured by how long they take skilled humans, that a "
        "model completes successfully half the time.",
        "Longer horizons need a model that can plan, use tools and correct its own mistakes over many steps."),
    # Epoch AI: compute
    "ai-supercomputers": (
        "The computing power of the largest operating AI supercomputers, expressed as the number of Nvidia H100 "
        "chips that would give the same performance. Only systems Epoch AI rates confirmed or likely are shown.",
        "Building them takes billions of dollars, huge amounts of electricity and access to advanced chips, so a "
        "few large companies own the biggest ones. Many systems are not public, so the list is incomplete."),
    "ai-compute-countries": (
        "Each country's share of the combined computing power of the AI supercomputers Epoch AI tracks.",
        "Computing power is concentrated where the largest AI and cloud companies build, where electricity is "
        "available and where export rules allow the most advanced chips. Undisclosed systems are not counted."),
    "ai-data-centers": (
        "The share of all electricity used in each region that goes to data centers, which run AI, cloud services "
        "and the internet, as estimated by the International Energy Agency.",
        "It is highest where many large data centers cluster, as in the US, and lower where total electricity "
        "demand is large from industry and homes. AI is the fastest-growing part of data center demand."),
    # AI: money and jobs
    "ai-job-postings": (
        "The share of all online job postings that ask for AI skills such as machine learning, from the job "
        "listings data company Lightcast, published in Stanford's AI Index.",
        "It is higher in economies with large technology, finance and research sectors. Countries with fewer "
        "technology jobs show lower shares even when AI use is growing."),
    "ai-genai-investment": (
        "Private investment in companies whose main business is generative AI, such as chatbots, image and code "
        "generators, worldwide each year (Quid data, Stanford AI Index).",
        "Investment jumped after ChatGPT showed the commercial potential of large language models. Very large "
        "rounds for a few model developers make up much of the total."),
    "ai-companies": (
        "The share of companies in McKinsey's global survey that use AI in at least one business function.",
        "Adoption is higher among large companies and in sectors such as technology, finance and media. Survey "
        "answers depend on how each company defines using AI."),
    # History
    "history-life-expectancy": (
        "How long a newborn would live on average at that year's death rates, for the world as a whole. Figures "
        "before 1950 are historical estimates.",
        "Most of the gain came from fewer deaths in childhood, thanks to clean water, sanitation, vaccines, "
        "antibiotics and better nutrition. Wars and pandemics cause the dips."),
    "history-child-mortality": (
        "The share of children worldwide who die before their fifth birthday. Figures before 1950 are historical "
        "estimates.",
        "The fall came from vaccines, clean water, sanitation, better nutrition, oral rehydration for diarrhea and "
        "treatment for infections such as malaria and pneumonia."),
    "history-population": (
        "The total number of people alive in the world. Figures before 1950 are historical estimates.",
        "Population grew fast once death rates fell, especially among children, while birth rates stayed high for "
        "decades. Growth is now slowing as families get smaller."),
    "history-co2": (
        "Carbon dioxide released each year by burning coal, oil and gas and by cement making, for the whole world.",
        "Emissions grew with industry, electricity and transport powered by fossil fuels. They dip in recessions "
        "and rise with economic growth, more slowly as clean energy expands."),
    "history-literacy": (
        "The share of adults in the world who can read and write. Figures before 1950 are historical estimates.",
        "Literacy spread with free public schooling and laws requiring children to attend school. The remaining "
        "gaps are largest where schooling is short or of low quality."),
    "history-internet": (
        "The share of the world's population that used the internet in the past three months, estimated by the "
        "International Telecommunication Union.",
        "Use grew with cheap smartphones and mobile data. Those still offline are mostly in poorer and rural areas "
        "where coverage and devices cost too much."),
    "history-extreme-poverty": (
        "The share of the world's population living on less than $3 a day, adjusted for price differences "
        "between countries (2021 prices), the World Bank's international poverty line.",
        "The fall came mainly from fast economic growth in East and South Asia. Extreme poverty is now "
        "concentrated in Sub-Saharan Africa and in countries affected by conflict."),
}
