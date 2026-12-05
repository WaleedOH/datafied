"""Plain-language context for every topic, shown on the "Behind the numbers" slide and given to the writer.

measures: what the number is, in one sentence a general reader understands.
why:      the main, well-established reasons values differ between places, as described by the agencies
          that publish the data (World Bank, WHO, UN, Census Bureau). General drivers only: no claims about
          any single country, no figures, and no causes that are disputed.
Written by hand and reviewed, never generated, so the agents cannot invent explanations.
"""

CONTEXT = {
    # Money
    "gdp-per-capita-ppp": (
        "The value of everything a country produces in a year, divided by its population and adjusted so a dollar buys the same amount everywhere.",
        "It mainly reflects productivity: how much capital, technology and skill each worker has. Small financial hubs and oil exporters rank very high because a large output is shared by few people."),
    "unemployment": (
        "People who want a job and are actively looking but cannot find one, as a share of everyone working or looking.",
        "It rises with economic downturns and rigid labor markets. Low rates can also mean many people work informally or have stopped looking, so they are not counted."),
    "inflation": (
        "How much the average price of everyday goods and services rose over the year.",
        "Very high inflation usually follows governments printing money to cover deficits, a collapsing currency, or supply shocks. Most central banks aim for about 2%."),
    "gdp-total": (
        "The total value of all goods and services a country produces in a year, in US dollars at market exchange rates.",
        "Size depends on both population and productivity, so large rich countries lead. Exchange rates matter too: a stronger currency raises a country's dollar total."),
    "youth-unemployment": (
        "Young people aged 15 to 24 who want a job and are looking but cannot find one, as a share of all young people working or looking.",
        "Youth rates are usually two to three times the overall rate. They are highest where economies create few formal jobs and where schooling does not match what employers need."),
    "remittances": (
        "Money that people working abroad send home to their families, as a share of the home country's economy.",
        "It is largest in smaller, lower-income countries with many citizens working in richer economies nearby, such as the Gulf, Russia or the United States."),
    "exports-share": (
        "The value of goods and services a country sells abroad, as a share of its economy.",
        "Small, open economies and trading hubs export a lot relative to their size, sometimes above 100% because they re-export imports. Large economies sell mostly to themselves."),
    "tax-revenue": (
        "Taxes collected by the central government, as a share of the economy.",
        "Richer countries with large welfare states collect more. Lower-income countries often collect less because many people work informally and tax collection is harder."),
    "women-labor-force": (
        "Women aged 15 and over who have a job or are looking for one, as a share of all women that age.",
        "It is shaped by childcare, social norms, schooling and the kind of jobs available. In very poor farming economies most women work, often on family farms."),
    "agriculture-gdp": (
        "Farming, forestry and fishing, as a share of the economy.",
        "Agriculture's share shrinks as countries grow richer and move into industry and services, so it is highest in the lowest-income economies."),
    "manufacturing-gdp": (
        "Factories and industrial production, as a share of the economy.",
        "Manufacturing peaks in middle-income economies building export industries. Richer economies shift toward services, even when their factories keep growing."),
    "savings-rate": (
        "The share of national income that is saved rather than consumed.",
        "Savings run highest in oil exporters and in economies where households save heavily for retirement, health and education because public safety nets are thin."),

    # People
    "fertility": (
        "The average number of children a woman would have over her lifetime at current birth rates.",
        "Fertility falls as child survival improves, women get more education and paid work, and contraception becomes available. About 2.1 keeps a population stable over time."),
    "urban-share": (
        "The share of people living in areas each country defines as urban.",
        "Cities grow as economies shift from farming to industry and services. City-states and Gulf countries are almost fully urban. Definitions of 'urban' differ between countries."),
    "population": (
        "The number of people living in the country.",
        "Today's ranking mostly reflects long history, land and past birth rates. Countries with high fertility, especially in Africa, are growing fastest."),
    "population-density": (
        "The number of people per square kilometer of land.",
        "City-states and small, fertile countries are the most crowded. Countries with large deserts, ice or forest are the emptiest, even when their cities are packed."),
    "population-65": (
        "People aged 65 and over, as a share of the population.",
        "Populations age when people live longer and have fewer children. Rich countries in East Asia and Europe are the oldest; young, fast-growing countries the youngest."),
    "population-under-15": (
        "Children under 15, as a share of the population.",
        "The share is highest where families are large and lowest where birth rates have been low for decades, which also means more older people for each worker."),
    "birth-rate": (
        "Babies born each year per 1,000 people.",
        "It depends on how many children families have and on the age of the population: young populations have many people of childbearing age."),
    "population-growth": (
        "How much the population grew over the year, from births, deaths and migration.",
        "High fertility drives growth across much of Africa. Gulf countries grow through migrant workers. Low birth rates and emigration make some populations shrink."),

    # Education
    "tertiary-enrollment": (
        "People enrolled in universities and colleges, compared with the number of people of typical university age.",
        "It can pass 100% because older and foreign students are counted too. It rises with national income and with the number of affordable places."),
    "secondary-enrollment": (
        "Students in secondary school, compared with the number of children of secondary school age.",
        "It can pass 100% when students repeat years or start late. Low figures usually mean costs, distance or work keep teenagers out of school."),
    "education-spending": (
        "Government spending on education, as a share of the economy.",
        "Spending reflects both priorities and the number of children: young countries need more schools. More spending does not always mean better results."),
    "education-share-budget": (
        "Education spending as a share of all government spending.",
        "Countries with many children and fewer other public programs often devote a larger share of their budget to schools."),
    "pupils-per-teacher": (
        "The average number of primary school pupils per teacher.",
        "Large classes are most common where child populations grow fast and budgets for hiring teachers are tight."),

    # Health and medicine
    "life-expectancy": (
        "How long a newborn would live on average if today's death rates stayed the same throughout their life.",
        "It is driven mostly by survival in childhood, access to health care, clean water, nutrition and income. Gaps between countries have narrowed but remain large."),
    "infant-mortality": (
        "Babies who die before their first birthday, per 1,000 born alive.",
        "Most of these deaths are from preventable causes: complications around birth, infections and malnutrition. Skilled care at birth, vaccines and clean water make the biggest difference."),
    "under5-mortality": (
        "Children who die before their fifth birthday, per 1,000 born alive.",
        "The main causes are complications around birth, pneumonia, diarrhea and malaria, most of which are preventable or treatable. Vaccines, clean water and basic care have cut it sharply since 2000."),
    "maternal-mortality": (
        "Women who die from complications of pregnancy or childbirth, per 100,000 babies born alive.",
        "Most of these deaths are preventable. The gap comes mainly from access to skilled birth attendants, emergency care and treatment for bleeding, infection and high blood pressure."),
    "health-spending": (
        "Total spending on health care per person in a year, public and private, in US dollars.",
        "It rises with national income, and also with prices: health care costs more in rich countries. Higher spending does not always buy longer lives."),
    "health-spending-gdp": (
        "Total health spending as a share of the economy.",
        "Rich countries tend to spend a larger share, and ageing populations need more care. The United States spends far more than any other country."),
    "out-of-pocket": (
        "The share of health spending that patients pay themselves, rather than through insurance or the government.",
        "It is high where public health systems and insurance cover little. High out-of-pocket costs push families into poverty and lead people to skip care."),
    "smoking": (
        "Adults aged 15 and over who use tobacco.",
        "Rates fall with tobacco taxes, advertising bans and smoke-free laws. They remain high in parts of Asia and Europe, especially among men."),
    "alcohol": (
        "Liters of pure alcohol consumed per person aged 15 and over in a year.",
        "Drinking is highest in Europe and lowest in countries where religion or law discourages alcohol. Price, taxes and culture all matter."),
    "measles-vaccination": (
        "Children aged 12 to 23 months who received a measles vaccine.",
        "About 95% coverage is needed to stop outbreaks. Gaps come from weak health systems, conflict and, in some richer countries, vaccine hesitancy."),
    "dpt-vaccination": (
        "Children aged 12 to 23 months who received all three doses of the vaccine against diphtheria, tetanus and whooping cough.",
        "It is a standard measure of how well routine health services reach children. Low coverage usually points to weak health systems or conflict."),
    "diabetes": (
        "Adults aged 20 to 79 living with diabetes.",
        "Type 2 diabetes, the most common kind, rises with obesity, physical inactivity, diet and age. Rates are high in the Gulf, South Asia and Pacific islands."),
    "doctors": (
        "Physicians per 1,000 people.",
        "Richer countries train and pay more doctors. Many poorer countries also lose doctors who move abroad for better pay."),
    "nurses": (
        "Nurses and midwives per 1,000 people.",
        "Nurses deliver most frontline care. Shortages are worst in low-income countries, and many trained nurses emigrate to richer ones."),
    "hospital-beds": (
        "Hospital beds per 1,000 people.",
        "Some health systems rely on long hospital stays and others on outpatient care, so more beds does not always mean better care."),
    "hiv": (
        "People aged 15 to 49 living with HIV.",
        "HIV is most widespread in southern and eastern Africa. Treatment now lets people live long lives, which keeps prevalence high even as new infections fall."),
    "tuberculosis": (
        "New tuberculosis cases per 100,000 people in a year.",
        "TB spreads in crowded conditions and is closely linked to poverty, malnutrition and HIV. It is curable, but many cases are never diagnosed."),
    "malaria": (
        "New malaria cases per 1,000 people at risk in a year.",
        "Malaria is spread by mosquitoes, so it depends on climate. Bed nets, spraying and treatment reduce it; most cases and deaths are in sub-Saharan Africa."),
    "road-deaths": (
        "People killed in road crashes per 100,000 people, as estimated by WHO (many countries undercount road "
        "deaths in their own records).",
        "Deaths are highest where roads are unsafe, speed and seatbelt laws are weakly enforced, and many people travel on motorbikes or on foot."),
    "obesity": (
        "Adults with a body mass index of 30 or more.",
        "Obesity rises with diets high in processed food and sugar and with less physical activity. It is highest in Pacific islands, the Gulf and the Americas."),

    # Technology
    "internet-users": (
        "People who used the internet in the last three months, as a share of the population.",
        "Use depends on network coverage, the cost of data and devices, and digital skills. Gulf states and rich countries are near universal; the poorest countries lag far behind."),
    "mobile-subscriptions": (
        "Mobile phone subscriptions per 100 people.",
        "It can pass 100 because many people have more than one SIM card, for work, travel or cheaper rates. It counts subscriptions, not people."),
    "broadband": (
        "Fixed (wired) internet subscriptions per 100 people.",
        "Fixed broadband needs cables to every home, so it is common in rich countries. Elsewhere most people go online through mobile networks instead."),
    "research-spending": (
        "Spending on research and development by businesses, governments and universities, as a share of the economy.",
        "It is highest in innovation-driven economies with large technology industries. It is one of the strongest predictors of future patents and new products."),
    "high-tech-exports": (
        "High-technology products such as electronics, aircraft and medicines, as a share of manufactured exports.",
        "It is high where countries assemble electronics for global supply chains, which does not always mean they design the technology themselves."),
    "patents": (
        "Patent applications filed by residents of the country.",
        "Patents track industrial research. China's total has grown fastest, partly because of large research spending and policies that encourage filing."),
    "science-articles": (
        "Scientific and technical journal articles published by researchers in the country.",
        "Output follows research funding and the size of the scientific workforce, so large economies with big university systems lead."),

    # Planet
    "forest-area": (
        "Land covered by forest, as a share of total land area.",
        "It reflects climate and history: tropical and northern countries are naturally forested, while farming and settlement have cleared others."),
    "renewable-energy": (
        "Renewable energy, including hydropower, wood, solar and wind, as a share of all energy used.",
        "Shares are highest in poor countries that cook with wood and in countries with large hydropower. Rich industrial economies still rely mostly on fossil fuels."),
    "electricity-access": (
        "People with electricity at home, as a share of the population.",
        "Most people still without power live in rural sub-Saharan Africa, where grids are far away and connections are costly."),
    "co2-per-person": (
        "Carbon dioxide from burning fossil fuels and industry, per person, in tonnes.",
        "Emissions per person are highest in oil and gas producers and in rich, energy-hungry economies, and lowest where people use little energy."),
    "agricultural-land": (
        "Land used for crops and grazing, as a share of total land area.",
        "It is highest where grassland is used for livestock and lowest in countries covered by desert, forest or ice."),
    "protected-areas": (
        "Land and sea areas set aside to protect nature, as a share of the territory.",
        "Countries have expanded protected areas toward the global goal of protecting 30% of land and sea by 2030. Protection on paper is not always enforced."),
    "land-area": (
        "Land area in square kilometers, not counting lakes and rivers.",
        "Size is a matter of geography and history. The largest countries include vast areas of desert, tundra or forest with few people."),
    "cereal-yield": (
        "Kilograms of grain harvested per hectare of farmland.",
        "Yields depend on irrigation, fertilizer, improved seeds and machinery. They are highest on intensive, well-watered farms."),

    # Society
    "military-spending": (
        "Spending on armed forces, as a share of the economy.",
        "It is highest in countries at war or facing security threats. Large economies can spend more in total while spending a smaller share."),
    "women-in-parliament": (
        "Seats in the national parliament held by women.",
        "Many of the highest-ranked countries use quotas that reserve seats or candidate places for women, often introduced after political reforms."),
    "armed-forces": (
        "Military personnel, as a share of the labor force.",
        "It is highest in countries with conscription or ongoing security threats."),
    "services-jobs": (
        "Workers employed in services such as retail, finance, health, education and tourism.",
        "Services dominate as economies grow richer. Very high shares also appear in city-states and economies built on trade, tourism or government jobs."),
    "farm-jobs": (
        "Workers employed in farming, forestry and fishing.",
        "Farm employment falls as farms mechanize and economies develop, so it is highest in the poorest, most rural countries."),
    "self-employed": (
        "Workers who work for themselves or in a family business, as a share of all workers.",
        "High rates usually reflect informal work and small farms where wage jobs are scarce, rather than a boom in start-ups."),
    "basic-water": (
        "People who can get safe drinking water within a 30-minute round trip.",
        "Access is lowest in rural areas of the poorest countries and in places hit by conflict or drought."),
    "basic-sanitation": (
        "People who use a toilet or latrine that is not shared with other households and keeps waste away from people.",
        "Poor sanitation spreads disease. It is most common in rural areas of low-income countries."),
    "homicide": (
        "Intentional killings per 100,000 people, as recorded by police and health authorities.",
        "Rates are highest where organized crime, drug trafficking and gun availability combine with weak policing and courts, especially in parts of Latin America and southern Africa."),

    # Food and life
    "calories": (
        "Calories of food available per person per day, from national food supply data.",
        "It measures food available, not eaten: some is wasted. Shortfalls point to poverty, conflict or poor harvests; the highest levels are linked to overeating."),
    "meat": (
        "Kilograms of meat available per person per year.",
        "Meat eating rises with income, and is shaped by culture and religion. It is highest in the Americas, Australia and parts of Europe."),
    "undernourishment": (
        "People whose usual diet does not give them enough energy to live a healthy, active life.",
        "Hunger today is driven mostly by conflict, climate shocks, poverty and high food prices, not by a global shortage of food."),
    "happiness": (
        "How people rate their own lives on a ladder from 0 (worst possible) to 10 (best possible), averaged over three years of surveys.",
        "The World Happiness Report finds that income, healthy life expectancy, social support, freedom, generosity and low corruption explain most differences between countries."),
    "human-development": (
        "A UN index combining life expectancy, years of schooling and income into one number from 0 to 1.",
        "It rises as countries grow richer, keep children in school longer and improve health. It does not capture inequality within a country."),

    # Travel
    "tourist-arrivals": (
        "International visitors who stay at least one night, per year.",
        "Arrivals depend on attractions, location, visa rules and flight connections. Countries next to large, rich neighbours receive many short trips."),
    "air-passengers": (
        "Passengers carried by airlines registered in each country, per year.",
        "It counts a country's airlines, not its airports, so countries with big global carriers rank high. Large countries also have busy domestic flights."),

    # United States
    "us-household-income": (
        "The income of the household in the middle: half of households earn more, half less.",
        "Incomes are highest where high-paying industries such as finance, technology and government cluster, which are often also the places with the highest costs of living."),
    "us-home-value": (
        "The value of the home in the middle of all owner-occupied homes, as estimated by owners.",
        "Prices are highest where jobs and incomes are high and building new homes is limited by land, geography or zoning."),
    "us-rent": (
        "The rent in the middle of all rented homes, including utilities.",
        "Rents follow local wages and the supply of housing: they are highest in coastal metros where demand is strong and new building is slow."),
    "us-homeownership": (
        "Occupied homes lived in by their owners, as a share of all occupied homes.",
        "Ownership is higher where homes are affordable relative to incomes and populations are older, and lower in states with large, expensive cities."),
    "us-median-age": (
        "The age of the person in the middle: half the population is older, half younger.",
        "States age when young people move away and retirees stay or arrive. States with higher birth rates or many young families are younger."),
    "us-population": (
        "The number of people living in each state.",
        "Population has been shifting toward the South and West for decades, driven by jobs, lower costs and warmer climates."),
    "us-foreign-born": (
        "Residents born outside the United States, as a share of the population.",
        "Immigrants have long settled where large immigrant communities, port cities and job markets already exist."),
    "us-household-size": (
        "The average number of people living in each household.",
        "Households are larger where families have more children or several generations live together, and smaller where many people live alone."),
    "us-veterans": (
        "Veterans as a share of civilians aged 18 and over.",
        "Veterans are concentrated near military bases and in states with lower costs of living that are popular with retirees."),
    "us-work-from-home": (
        "Workers who usually work from home, as a share of all workers aged 16 and over.",
        "Remote work is most common where many jobs are in offices, technology and professional services, and least common where jobs are in factories, farms and stores."),
    "us-commute": (
        "The average one-way travel time to work, in minutes, for people who do not work from home.",
        "Commutes are longest around large, congested metro areas and where housing near jobs is expensive."),
    "us-degrees": (
        "Adults aged 25 and over with at least a bachelor's degree.",
        "College graduates cluster in states with large knowledge industries, universities and big metro areas."),
    "us-poverty": (
        "People living in households with incomes below the federal poverty line.",
        "Poverty is highest where wages are low and jobs are scarce, especially in parts of the South and in rural areas."),
    "us-uninsured": (
        "People without any health insurance, public or private.",
        "Uninsured rates are higher in states that did not expand Medicaid and in states with many low-wage jobs that do not offer coverage."),
}

from .context_more import MORE  # noqa: E402  (WHO, IMF, CDC, AI and history additions)

CONTEXT.update(MORE)

from .context_ai import AI_MORE  # noqa: E402  (AI capability stories)

CONTEXT.update(AI_MORE)
