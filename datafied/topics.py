"""The catalog of vetted topics. The editor agent only ever chooses from this list.

Every topic declares the checks its data must pass:
  value_range  values outside it mean the source is broken or units changed
  max_jump     largest believable year-over-year relative change for one country (None = no check)
  owid         Our World in Data chart used as an independent second source (None = none available)
  tolerance    allowed relative difference against that second source
"""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Topic:
    id: str
    theme: str
    indicator: str
    title_html: str          # cover headline; wrap the key word in <span class='hl'>
    subtitle: str            # what is measured, plainly
    top_heading: str
    bottom_heading: str
    unit: str                # one of the units handled by fmt() below
    value_range: tuple
    max_jump: float | None
    owid: str | None = None
    tolerance: float = 0.05
    owid_scale: float = 1.0  # multiplies OWID values into this topic's unit
    min_population: int = 1_000_000
    tags: tuple = field(default_factory=tuple)
    unit_label: str | None = None  # overrides UNIT_LABEL when the generic label would be wrong
    # Where the numbers come from. "worldbank": World Bank indicator code. "owid": Our World in Data chart slug
    # (countries). "census": US Census Bureau ACS 1-year variable (US states). "who": WHO GHO code (countries).
    # "imf": IMF World Economic Outlook code (countries). "cdc": CDC BRFSS "question|response" (US states).
    source: str = "worldbank"
    source_name: str | None = None  # credit line for non-World Bank sources, e.g. "Our World in Data (FAO)"
    # IMF topics: which year to show, relative to the current one (0 = this year's estimate, 1 = next year's
    # projection), and a World Bank indicator for the same measure, compared on the latest year both publish.
    year_offset: int = 0
    cross_wb: str | None = None
    world_name: str | None = None  # overrides world_label, e.g. "Median state" for CDC data

    @property
    def unit_text(self):
        return self.unit_label or UNIT_LABEL[self.unit]

    @property
    def scope(self):
        """'us' for US state topics, 'world' for country topics."""
        return "us" if self.source in ("census", "cdc") else "world"

    @property
    def formats(self):
        """Post formats this topic supports (see formats.py). Region and income-group comparisons use World Bank
        group averages, so they need a World Bank rate (not a total like GDP); 'change' needs a long-run trend;
        'us_peers' puts the US next to other large rich democracies."""
        out = ["ranking", "map", "distribution", "giants"]
        if self.source == "census":
            return tuple(out)
        if self.source == "cdc":  # no state populations without the Census key, so no "most populous" format
            return ("ranking", "map", "distribution")
        if self.source == "worldbank" and self.indicator not in WORLD_TOTALS:
            out += ["regions", "income"]
        if self.id in CHANGE_NOUNS:
            out.append("change")
        if self.indicator not in WORLD_TOTALS:
            out.append("us_peers")
        return tuple(out)

    @property
    def world_label(self):
        """The World Bank's world value is a sum for totals and an average for rates. For US states, the
        reference figure is the national one."""
        if self.world_name:
            return self.world_name
        if self.scope == "us":
            return "United States"
        return "World total" if self.indicator in WORLD_TOTALS else "World average"


# Topics that support the "change since 2000" format, with the noun used in its headline:
# "Where has <noun> risen the most since 2000?"
CHANGE_NOUNS = {
    "life-expectancy": "life expectancy", "infant-mortality": "infant mortality",
    "under5-mortality": "child mortality", "fertility": "the birth rate per woman",
    "urban-share": "city living", "internet-users": "internet use",
    "mobile-subscriptions": "mobile phone use", "renewable-energy": "renewable energy",
    "forest-area": "forest cover", "women-in-parliament": "women's share of parliament seats",
    "electricity-access": "access to electricity", "population-65": "the share of over-65s",
    "tertiary-enrollment": "university enrollment", "broadband": "home broadband",
    "basic-water": "access to drinking water", "basic-sanitation": "access to sanitation",
    "women-labor-force": "women's labor force participation", "measles-vaccination": "measles vaccination",
    "agriculture-gdp": "farming's share of the economy", "farm-jobs": "farm employment",
    "population-under-15": "the share of children", "co2-per-person": "CO2 emissions per person",
    "obesity": "obesity", "calories": "the food supply", "meat": "meat consumption",
    "human-development": "human development", "dpt-vaccination": "childhood vaccination",
    "hiv": "HIV prevalence", "tuberculosis": "tuberculosis", "doctors": "the number of doctors",
    "government-debt": "government debt",
    "health-coverage": "health service coverage", "road-deaths": "the road death rate",
}

# Indicators whose world value is the sum over countries, not an average.
WORLD_TOTALS = {"NY.GDP.MKTP.CD", "SP.POP.TOTL", "AG.LND.TOTL.K2", "IP.PAT.RESD", "IP.JRN.ARTC.SC"}


TOPICS = [
    # Money
    Topic("gdp-per-capita-ppp", "Money", "NY.GDP.PCAP.PP.CD",
          "Where is the average income <span class='hl'>highest</span>?",
          "GDP per person, adjusted for local prices (international $)",
          "Highest 10", "Lowest 5", "usd", (300, 250_000), 0.35,
          tags=("economy", "income", "gdp"), unit_label="international $"),
    Topic("unemployment", "Money", "SL.UEM.TOTL.ZS",
          "Where is it <span class='hl'>hardest</span> to find a job?",
          "Unemployment rate, % of labor force (ILO estimate)",
          "Highest 10", "Lowest 5", "pct", (0, 60), None, "unemployment-rate", 0.15,
          tags=("jobs", "economy", "unemployment")),
    Topic("inflation", "Money", "FP.CPI.TOTL.ZG",
          "Where are prices rising <span class='hl'>fastest</span>?",
          "Consumer price inflation, annual %",
          "Highest 10", "Lowest 5", "pct", (-30, 1000), None,
          tags=("inflation", "economy", "prices")),

    # People
    Topic("fertility", "People", "SP.DYN.TFRT.IN",
          "Where are families <span class='hl'>largest</span>?",
          "Average number of children per woman",
          "Highest 10", "Lowest 5", "children", (0.5, 9), 0.15, "children-per-woman-un", 0.08,
          tags=("population", "fertility", "demographics")),
    Topic("urban-share", "People", "SP.URB.TOTL.IN.ZS",
          "Which countries are the most <span class='hl'>urban</span>?",
          "Share of the population living in cities, %",
          "Highest 10", "Lowest 5", "pct", (5, 100), 0.05, "share-of-population-urban", 0.05,
          tags=("cities", "urbanization", "population")),

    # Education
    Topic("tertiary-enrollment", "Education", "SE.TER.ENRR",
          "Where do the most people go to <span class='hl'>university</span>?",
          "Gross enrollment ratio in tertiary education, %",
          "Highest 10", "Lowest 5", "pct", (0, 200), 0.30,
          tags=("education", "university", "students")),
    Topic("education-spending", "Education", "SE.XPD.TOTL.GD.ZS",
          "Which governments <span class='hl'>invest</span> most in education?",
          "Public spending on education, % of GDP",
          "Highest 10", "Lowest 5", "pct", (0, 20), 0.40,
          tags=("education", "government", "spending")),

    # Health
    Topic("life-expectancy", "Health", "SP.DYN.LE00.IN",
          "Where do people live the <span class='hl'>longest</span>?",
          "Life expectancy at birth, in years",
          "Highest 10", "Lowest 5", "years", (35, 90), 0.05, "life-expectancy", 0.025,
          tags=("health", "lifeexpectancy", "longevity")),
    Topic("infant-mortality", "Health", "SP.DYN.IMRT.IN",
          "Where is a baby's first year <span class='hl'>safest</span>?",
          "Infant deaths per 1,000 live births",
          "Highest 10", "Lowest 5", "per1000", (0.5, 150), 0.25, "infant-mortality", 0.15,
          owid_scale=10.0,  # OWID publishes this per 100 births
          tags=("health", "childhealth", "mortality")),
    Topic("health-spending", "Health", "SH.XPD.CHEX.PC.CD",
          "Which countries <span class='hl'>spend</span> most on health?",
          "Health spending per person, US$",
          "Highest 10", "Lowest 5", "usd", (5, 20_000), 0.40,
          tags=("health", "healthcare", "spending")),

    # Technology
    Topic("internet-users", "Technology", "IT.NET.USER.ZS",
          "Where is everyone <span class='hl'>online</span>?",
          "Share of the population using the internet, %",
          "Highest 10", "Lowest 5", "pct", (0, 100), 0.50, "share-of-individuals-using-the-internet", 0.08,
          tags=("internet", "technology", "digital")),
    Topic("mobile-subscriptions", "Technology", "IT.CEL.SETS.P2",
          "Where are there more <span class='hl'>phones</span> than people?",
          "Mobile phone subscriptions per 100 people",
          "Highest 10", "Lowest 5", "per100", (0, 500), 0.40,
          tags=("mobile", "technology", "telecom")),

    # Planet
    Topic("forest-area", "Planet", "AG.LND.FRST.ZS",
          "Which countries are the most <span class='hl'>green</span>?",
          "Forest area, % of land area",
          "Highest 10", "Lowest 5", "pct", (0, 100), 0.10, "forest-area-as-share-of-land-area", 0.08,
          tags=("environment", "forests", "nature")),
    Topic("renewable-energy", "Planet", "EG.FEC.RNEW.ZS",
          "Who runs on <span class='hl'>renewable</span> energy?",
          "Renewable energy, % of total final energy consumption",
          "Highest 10", "Lowest 5", "pct", (0, 100), 0.40,
          tags=("energy", "renewables", "climate")),

    # Society
    Topic("military-spending", "Society", "MS.MIL.XPND.GD.ZS",
          "Who spends the most on the <span class='hl'>military</span>?",
          "Military expenditure, % of GDP (SIPRI)",
          "Highest 10", "Lowest 5", "pct", (0, 50), None, "military-expenditure-share-gdp", 0.10,
          tags=("military", "defense", "geopolitics")),
    Topic("women-in-parliament", "Society", "SG.GEN.PARL.ZS",
          "Where do women hold the most <span class='hl'>seats</span>?",
          "Share of seats in national parliament held by women, %",
          "Highest 10", "Lowest 5", "pct", (0, 100), None,
          tags=("women", "politics", "equality")),

    # Money (more)
    Topic("gdp-total", "Money", "NY.GDP.MKTP.CD",
          "Which are the world's <span class='hl'>biggest</span> economies?",
          "Gross domestic product, current US$",
          "Highest 10", "Lowest 5", "usd_big", (1e8, 4e13), 0.40,
          tags=("economy", "gdp", "worldeconomy")),
    Topic("youth-unemployment", "Money", "SL.UEM.1524.ZS",
          "Where is it hardest for <span class='hl'>young people</span> to find work?",
          "Unemployment, % of labor force aged 15-24 (ILO estimate)",
          "Highest 10", "Lowest 5", "pct", (0, 90), None,
          tags=("jobs", "youth", "unemployment")),
    Topic("remittances", "Money", "BX.TRF.PWKR.DT.GD.ZS",
          "Which economies rely most on money sent <span class='hl'>home</span>?",
          "Personal remittances received, % of GDP",
          "Highest 10", "Lowest 5", "pct", (0, 70), None,
          tags=("remittances", "migration", "economy")),
    Topic("exports-share", "Money", "NE.EXP.GNFS.ZS",
          "Which economies live on <span class='hl'>exports</span>?",
          "Exports of goods and services, % of GDP",
          "Highest 10", "Lowest 5", "pct", (0, 250), 0.40,
          tags=("trade", "exports", "economy")),
    Topic("tax-revenue", "Money", "GC.TAX.TOTL.GD.ZS",
          "Where do governments collect the most <span class='hl'>tax</span>?",
          "Tax revenue, % of GDP",
          "Highest 10", "Lowest 5", "pct", (0, 60), 0.40,
          tags=("tax", "government", "economy")),
    Topic("women-labor-force", "Money", "SL.TLF.CACT.FE.ZS",
          "Where do the most <span class='hl'>women</span> work?",
          "Labor force participation rate, female, % of women aged 15+ (ILO estimate)",
          "Highest 10", "Lowest 5", "pct", (0, 100), 0.15,
          tags=("women", "jobs", "equality")),
    Topic("agriculture-gdp", "Money", "NV.AGR.TOTL.ZS",
          "Where does <span class='hl'>farming</span> drive the economy?",
          "Agriculture, forestry and fishing, % of GDP",
          "Highest 10", "Lowest 5", "pct", (0, 80), 0.40,
          tags=("agriculture", "farming", "economy")),
    Topic("manufacturing-gdp", "Money", "NV.IND.MANF.ZS",
          "Which countries <span class='hl'>make</span> the most?",
          "Manufacturing, % of GDP",
          "Highest 10", "Lowest 5", "pct", (0, 60), 0.40,
          tags=("manufacturing", "industry", "economy")),
    Topic("savings-rate", "Money", "NY.GNS.ICTR.ZS",
          "Which countries <span class='hl'>save</span> the most?",
          "Gross savings, % of GDP",
          "Highest 10", "Lowest 5", "pct", (-50, 90), None,
          tags=("savings", "economy", "finance")),

    # People (more)
    Topic("population", "People", "SP.POP.TOTL",
          "Where do the most <span class='hl'>people</span> live?",
          "Total population",
          "Highest 10", "Lowest 5", "count", (1e5, 2e9), 0.08, "population", 0.05,
          tags=("population", "demographics", "worldpopulation")),
    Topic("population-density", "People", "EN.POP.DNST",
          "Which countries are the most <span class='hl'>crowded</span>?",
          "People per square kilometer of land",
          "Highest 10", "Lowest 5", "density", (0.1, 25_000), 0.15,
          tags=("population", "density", "demographics")),
    Topic("population-65", "People", "SP.POP.65UP.TO.ZS",
          "Which countries are the <span class='hl'>oldest</span>?",
          "Population aged 65 and over, % of total",
          "Highest 10", "Lowest 5", "pct", (0, 45), 0.10,
          tags=("aging", "population", "demographics")),
    Topic("population-under-15", "People", "SP.POP.0014.TO.ZS",
          "Which countries are the <span class='hl'>youngest</span>?",
          "Population aged 0-14, % of total",
          "Highest 10", "Lowest 5", "pct", (5, 60), 0.10,
          tags=("youth", "population", "demographics")),
    Topic("birth-rate", "People", "SP.DYN.CBRT.IN",
          "Where are the most <span class='hl'>babies</span> born?",
          "Births per 1,000 people per year",
          "Highest 10", "Lowest 5", "per1000", (3, 60), 0.15,
          tags=("births", "population", "demographics")),
    Topic("population-growth", "People", "SP.POP.GROW",
          "Which populations are <span class='hl'>growing</span> fastest?",
          "Annual population growth, %",
          "Highest 10", "Lowest 5", "pct", (-10, 15), None,
          tags=("population", "growth", "demographics")),

    # Education (more)
    Topic("secondary-enrollment", "Education", "SE.SEC.ENRR",
          "Where do the most teenagers stay in <span class='hl'>school</span>?",
          "Gross enrollment ratio in secondary education, %",
          "Highest 10", "Lowest 5", "pct", (0, 200), 0.30,
          tags=("education", "school", "students")),
    Topic("pupils-per-teacher", "Education", "SE.PRM.ENRL.TC.ZS",
          "Where are primary <span class='hl'>classes</span> the biggest?",
          "Pupils per teacher in primary school",
          "Highest 10", "Lowest 5", "ratio", (3, 120), 0.30,
          tags=("education", "teachers", "school")),
    Topic("education-share-budget", "Education", "SE.XPD.TOTL.GB.ZS",
          "Which governments put the biggest share of their budget into <span class='hl'>education</span>?",
          "Public education spending, % of total government spending",
          "Highest 10", "Lowest 5", "pct", (0, 50), 0.40,
          tags=("education", "government", "spending")),

    # Health (more)
    Topic("under5-mortality", "Health", "SH.DYN.MORT",
          "Where do the most children die before age <span class='hl'>five</span>?",
          "Deaths of children under 5 per 1,000 live births",
          "Highest 10", "Lowest 5", "per1000", (1, 250), 0.25, "child-mortality", 0.15, owid_scale=10.0,
          tags=("health", "childhealth", "mortality")),
    Topic("maternal-mortality", "Health", "SH.STA.MMRT",
          "Where is giving birth the most <span class='hl'>dangerous</span>?",
          "Maternal deaths per 100,000 live births (modeled estimate)",
          "Highest 10", "Lowest 5", "per100k", (0.5, 2000), 0.40,
          tags=("health", "maternalhealth", "mothers")),
    Topic("health-spending-gdp", "Health", "SH.XPD.CHEX.GD.ZS",
          "Which countries put the most of their economy into <span class='hl'>health</span>?",
          "Current health expenditure, % of GDP",
          "Highest 10", "Lowest 5", "pct", (0.5, 25), 0.40,
          tags=("health", "healthcare", "spending")),
    Topic("out-of-pocket", "Health", "SH.XPD.OOPC.CH.ZS",
          "Where do patients pay the most <span class='hl'>out of pocket</span>?",
          "Out-of-pocket spending, % of current health expenditure",
          "Highest 10", "Lowest 5", "pct", (0, 100), 0.40,
          tags=("health", "healthcare", "costs")),
    Topic("smoking", "Health", "SH.PRV.SMOK",
          "Where do the most adults <span class='hl'>smoke</span>?",
          "Tobacco use, % of adults aged 15+",
          "Highest 10", "Lowest 5", "pct", (0, 80), 0.20,
          tags=("health", "smoking", "tobacco")),
    Topic("alcohol", "Health", "SH.ALC.PCAP.LI",
          "Where do people drink the most <span class='hl'>alcohol</span>?",
          "Liters of pure alcohol per person aged 15+ per year",
          "Highest 10", "Lowest 5", "liters", (0, 25), 0.30,
          tags=("health", "alcohol", "lifestyle")),
    Topic("measles-vaccination", "Health", "SH.IMM.MEAS",
          "Where are the most children <span class='hl'>vaccinated</span>?",
          "Measles immunization, % of children aged 12-23 months",
          "Highest 10", "Lowest 5", "pct", (0, 100), None,
          tags=("health", "vaccines", "childhealth")),
    Topic("diabetes", "Health", "SH.STA.DIAB.ZS",
          "Where is <span class='hl'>diabetes</span> most common?",
          "Diabetes prevalence, % of population aged 20-79",
          "Highest 10", "Lowest 5", "pct", (0, 40), 0.30,
          tags=("health", "diabetes", "disease")),

    # Technology (more)
    Topic("broadband", "Technology", "IT.NET.BBND.P2",
          "Where is home <span class='hl'>broadband</span> most widespread?",
          "Fixed broadband subscriptions per 100 people",
          "Highest 10", "Lowest 5", "per100", (0, 80), 0.40,
          tags=("internet", "broadband", "technology")),
    Topic("research-spending", "Technology", "GB.XPD.RSDV.GD.ZS",
          "Who invests the most in <span class='hl'>research</span>?",
          "Research and development spending, % of GDP",
          "Highest 10", "Lowest 5", "pct", (0, 8), 0.40,
          tags=("research", "science", "innovation")),
    Topic("high-tech-exports", "Technology", "TX.VAL.TECH.MF.ZS",
          "Whose factories export the most <span class='hl'>high tech</span>?",
          "High-technology exports, % of manufactured exports",
          "Highest 10", "Lowest 5", "pct", (0, 100), None,
          tags=("technology", "exports", "innovation")),
    Topic("patents", "Technology", "IP.PAT.RESD",
          "Where are the most <span class='hl'>inventions</span> patented?",
          "Patent applications filed by residents",
          "Highest 10", "Lowest 5", "count", (1, 3e6), 0.50,
          tags=("patents", "innovation", "technology")),
    Topic("science-articles", "Technology", "IP.JRN.ARTC.SC",
          "Which countries publish the most <span class='hl'>science</span>?",
          "Scientific and technical journal articles",
          "Highest 10", "Lowest 5", "count", (1, 1.5e6), 0.40,
          tags=("science", "research", "academia")),

    # Planet (more)
    Topic("electricity-access", "Planet", "EG.ELC.ACCS.ZS",
          "Where do people still live without <span class='hl'>electricity</span>?",
          "Access to electricity, % of population",
          "Highest 10", "Lowest 5", "pct", (0, 100), 0.30,
          tags=("energy", "electricity", "development")),
    Topic("co2-per-person", "Planet", "EN.GHG.CO2.PC.CE.AR5",
          "Who emits the most <span class='hl'>CO2</span> per person?",
          "Carbon dioxide emissions per person, tonnes",
          "Highest 10", "Lowest 5", "tonnes", (0, 60), 0.25,
          tags=("climate", "co2", "emissions")),
    Topic("agricultural-land", "Planet", "AG.LND.AGRI.ZS",
          "Which countries are mostly <span class='hl'>farmland</span>?",
          "Agricultural land, % of land area",
          "Highest 10", "Lowest 5", "pct", (0, 100), 0.10,
          tags=("agriculture", "land", "environment")),
    Topic("protected-areas", "Planet", "ER.PTD.TOTL.ZS",
          "Which countries <span class='hl'>protect</span> the most nature?",
          "Terrestrial and marine protected areas, % of territory",
          "Highest 10", "Lowest 5", "pct", (0, 100), 0.50,
          tags=("nature", "conservation", "environment")),
    Topic("land-area", "Planet", "AG.LND.TOTL.K2",
          "Which are the world's <span class='hl'>largest</span> countries?",
          "Land area, square kilometers",
          "Highest 10", "Lowest 5", "area", (1, 2e7), 0.05,
          tags=("geography", "countries", "maps")),
    Topic("cereal-yield", "Planet", "AG.YLD.CREL.KG",
          "Where do farms grow the most grain per <span class='hl'>hectare</span>?",
          "Cereal yield, kg per hectare",
          "Highest 10", "Lowest 5", "kg_ha", (50, 15_000), 0.50,
          tags=("agriculture", "food", "farming")),

    # Society (more)
    Topic("armed-forces", "Society", "MS.MIL.TOTL.TF.ZS",
          "Which countries have the largest share of people in <span class='hl'>uniform</span>?",
          "Armed forces personnel, % of total labor force",
          "Highest 10", "Lowest 5", "pct", (0, 30), 0.50,
          tags=("military", "defense", "society")),
    Topic("services-jobs", "Society", "SL.SRV.EMPL.ZS",
          "Where do most people work in <span class='hl'>services</span>?",
          "Employment in services, % of total employment (ILO estimate)",
          "Highest 10", "Lowest 5", "pct", (0, 100), 0.15,
          tags=("jobs", "services", "economy")),
    Topic("farm-jobs", "Society", "SL.AGR.EMPL.ZS",
          "Where do the most people still work in <span class='hl'>farming</span>?",
          "Employment in agriculture, % of total employment (ILO estimate)",
          "Highest 10", "Lowest 5", "pct", (0, 100), 0.20,
          tags=("jobs", "agriculture", "economy")),
    Topic("self-employed", "Society", "SL.EMP.SELF.ZS",
          "Where are the most people their own <span class='hl'>boss</span>?",
          "Self-employed, % of total employment (ILO estimate)",
          "Highest 10", "Lowest 5", "pct", (0, 100), 0.15,
          tags=("jobs", "entrepreneurship", "work")),
    Topic("basic-water", "Society", "SH.H2O.BASW.ZS",
          "Where is clean <span class='hl'>drinking water</span> hardest to get?",
          "People using at least basic drinking water services, % of population",
          "Highest 10", "Lowest 5", "pct", (0, 100), 0.20,
          tags=("water", "development", "health")),
    Topic("basic-sanitation", "Society", "SH.STA.BASS.ZS",
          "Where does everyone have a <span class='hl'>toilet</span>?",
          "People using at least basic sanitation services, % of population",
          "Highest 10", "Lowest 5", "pct", (0, 100), 0.20,
          tags=("sanitation", "development", "health")),

    # Medicine
    Topic("doctors", "Medicine", "SH.MED.PHYS.ZS",
          "Where are <span class='hl'>doctors</span> easiest to find?",
          "Physicians per 1,000 people",
          "Highest 10", "Lowest 5", "per1000", (0.01, 10), 0.40, unit_label="doctors per 1,000 people",
          tags=("medicine", "doctors", "healthcare")),
    Topic("nurses", "Medicine", "SH.MED.NUMW.P3",
          "Where are there the most <span class='hl'>nurses</span>?",
          "Nurses and midwives per 1,000 people",
          "Highest 10", "Lowest 5", "per1000", (0.02, 25), 0.40, unit_label="per 1,000 people",
          tags=("medicine", "nurses", "healthcare")),
    Topic("hospital-beds", "Medicine", "SH.MED.BEDS.ZS",
          "Where are there the most <span class='hl'>hospital beds</span>?",
          "Hospital beds per 1,000 people",
          "Highest 10", "Lowest 5", "per1000", (0.05, 15), 0.40, unit_label="beds per 1,000 people",
          tags=("medicine", "hospitals", "healthcare")),
    Topic("hiv", "Medicine", "SH.DYN.AIDS.ZS",
          "Where is <span class='hl'>HIV</span> most common?",
          "HIV prevalence, % of people aged 15-49",
          "Highest 10", "Lowest 5", "pct", (0, 35), 0.30,
          tags=("medicine", "hiv", "publichealth")),
    Topic("tuberculosis", "Medicine", "SH.TBS.INCD",
          "Where is <span class='hl'>tuberculosis</span> most common?",
          "New tuberculosis cases per 100,000 people per year",
          "Highest 10", "Lowest 5", "per100k", (0, 1500), 0.40,
          tags=("medicine", "tuberculosis", "publichealth")),
    Topic("malaria", "Medicine", "SH.MLR.INCD.P3",
          "Where does <span class='hl'>malaria</span> strike most often?",
          "New malaria cases per 1,000 people at risk per year",
          "Highest 10", "Lowest 5", "per1000", (0, 800), None, unit_label="per 1,000 at risk",
          tags=("medicine", "malaria", "publichealth")),
    Topic("dpt-vaccination", "Medicine", "SH.IMM.IDPT",
          "Where do the most babies get their <span class='hl'>first vaccines</span>?",
          "DTP3 (diphtheria, tetanus, whooping cough) immunization, % of children aged 12-23 months",
          "Highest 10", "Lowest 5", "pct", (0, 100), None,
          tags=("medicine", "vaccines", "childhealth")),
    Topic("road-deaths", "Medicine", "RS_198",
          "Where are the <span class='hl'>roads</span> the most deadly?",
          "Estimated road traffic deaths per 100,000 people",
          "Highest 10", "Lowest 5", "per100k1", (0, 80), 0.30, source="who", source_name="WHO",
          tags=("roadsafety", "health", "transport")),
    Topic("obesity", "Medicine", "share-of-adults-defined-as-obese",
          "Where is <span class='hl'>obesity</span> most common?",
          "Adults with obesity (BMI of 30 or more), %",
          "Highest 10", "Lowest 5", "pct", (0, 85), 0.15,
          source="owid", source_name="WHO via Our World in Data",
          tags=("obesity", "health", "nutrition")),

    # Food
    Topic("calories", "Food", "daily-per-capita-caloric-supply",
          "Where is the most <span class='hl'>food</span> on the table?",
          "Calories available per person per day",
          "Highest 10", "Lowest 5", "kcal", (1200, 4300), 0.10,
          source="owid", source_name="FAO via Our World in Data",
          tags=("food", "nutrition", "calories")),
    Topic("meat", "Food", "meat-supply-per-person",
          "Where do people eat the most <span class='hl'>meat</span>?",
          "Meat available per person per year, kg",
          "Highest 10", "Lowest 5", "kg", (0, 170), 0.25,
          source="owid", source_name="FAO via Our World in Data",
          tags=("food", "meat", "diet")),
    Topic("undernourishment", "Food", "SN.ITK.DEFC.ZS",
          "Where is <span class='hl'>hunger</span> most widespread?",
          "Prevalence of undernourishment, % of population",
          "Highest 10", "Lowest 5", "pct", (0, 75), 0.40,
          tags=("hunger", "food", "development")),

    # Life
    Topic("happiness", "Life", "happiness-cantril-ladder",
          "Where are people the <span class='hl'>happiest</span>?",
          "Life satisfaction, average score from 0 to 10",
          "Highest 10", "Lowest 5", "score", (0.5, 8.5), 0.15,
          source="owid", source_name="World Happiness Report via Our World in Data",
          tags=("happiness", "wellbeing", "life")),
    Topic("human-development", "Life", "human-development-index",
          "Where is <span class='hl'>human development</span> highest?",
          "Human Development Index: health, education and income combined, 0 to 1",
          "Highest 10", "Lowest 5", "index", (0.25, 1.0), 0.05,
          source="owid", source_name="UNDP via Our World in Data",
          tags=("development", "hdi", "wellbeing")),
    Topic("homicide", "Society", "VC.IHR.PSRC.P5",
          "Where is <span class='hl'>homicide</span> most common?",
          "Intentional homicides per 100,000 people",
          "Highest 10", "Lowest 5", "per100k", (0, 150), None,  # real surges happen (Ecuador, Haiti in 2023)
          tags=("safety", "crime", "society")),

    # Travel
    Topic("tourist-arrivals", "Travel", "international-tourist-trips",
          "Which countries welcome the most <span class='hl'>tourists</span>?",
          "International overnight tourist arrivals per year",
          "Highest 10", "Lowest 5", "count", (1e3, 2.5e8), None,
          source="owid", source_name="UN Tourism via Our World in Data",
          tags=("travel", "tourism", "vacation")),
    Topic("air-passengers", "Travel", "IS.AIR.PSGR",
          "Which countries' airlines fly the most <span class='hl'>passengers</span>?",
          "Air passengers carried by airlines registered in the country, per year",
          "Highest 10", "Lowest 5", "count", (1e3, 1.5e9), None,
          tags=("travel", "aviation", "flights")),

    # United States (Census Bureau ACS 1-year, 50 states and DC)
    Topic("us-household-income", "Money", "B19013_001E",
          "Which states earn the <span class='hl'>most</span>?",
          "Median household income, US$",
          "Highest 10", "Lowest 5", "usd", (20_000, 200_000), 0.15, source="census",
          tags=("usa", "income", "states")),
    Topic("us-home-value", "Housing", "B25077_001E",
          "Where are <span class='hl'>homes</span> the most expensive?",
          "Median value of owner-occupied homes, US$",
          "Highest 10", "Lowest 5", "usd", (50_000, 1_500_000), 0.20, source="census",
          tags=("usa", "housing", "realestate")),
    Topic("us-rent", "Housing", "B25064_001E",
          "Where is <span class='hl'>rent</span> the highest?",
          "Median gross rent, US$ per month",
          "Highest 10", "Lowest 5", "usd", (300, 4_000), 0.20, source="census", unit_label="US$ per month",
          tags=("usa", "rent", "housing")),
    Topic("us-homeownership", "Housing", "B25003_002E/B25003_001E",
          "Where do the most people <span class='hl'>own</span> their home?",
          "Owner-occupied homes, % of occupied homes",
          "Highest 10", "Lowest 5", "pct", (30, 90), 0.10, source="census",
          tags=("usa", "housing", "homeownership")),
    Topic("us-median-age", "People", "B01002_001E",
          "Which states are the <span class='hl'>oldest</span>?",
          "Median age, years",
          "Highest 10", "Lowest 5", "years", (25, 55), 0.05, source="census",
          tags=("usa", "age", "demographics")),
    Topic("us-population", "People", "B01003_001E",
          "Where do the most <span class='hl'>Americans</span> live?",
          "Population",
          "Highest 10", "Lowest 5", "count", (400_000, 45_000_000), 0.05, source="census",
          tags=("usa", "population", "states")),
    Topic("us-foreign-born", "People", "B05002_013E/B05002_001E",
          "Where do the most <span class='hl'>immigrants</span> live?",
          "Foreign-born residents, % of population",
          "Highest 10", "Lowest 5", "pct", (0, 40), 0.15, source="census",
          tags=("usa", "immigration", "demographics")),
    Topic("us-household-size", "People", "B25010_001E",
          "Where are <span class='hl'>households</span> the biggest?",
          "Average number of people per household",
          "Highest 10", "Lowest 5", "persons", (1.8, 3.6), 0.05, source="census",
          tags=("usa", "households", "family")),
    Topic("us-veterans", "Society", "B21001_002E/B21001_001E",
          "Where do the most <span class='hl'>veterans</span> live?",
          "Veterans, % of civilians aged 18 and over",
          "Highest 10", "Lowest 5", "pct", (1, 20), 0.15, source="census",
          tags=("usa", "veterans", "military")),
    Topic("us-work-from-home", "Work", "B08301_021E/B08301_001E",
          "Where do the most people <span class='hl'>work from home</span>?",
          "Workers who work from home, % of workers aged 16 and over",
          "Highest 10", "Lowest 5", "pct", (1, 40), 0.50, source="census",
          tags=("usa", "remotework", "jobs")),
    Topic("us-commute", "Work", "S0801_C01_046E",
          "Where is the <span class='hl'>commute</span> the longest?",
          "Average travel time to work, minutes",
          "Highest 10", "Lowest 5", "minutes", (10, 45), 0.10, source="census",
          tags=("usa", "commute", "work")),
    Topic("us-degrees", "Education", "S1501_C02_015E",
          "Which states have the most <span class='hl'>college graduates</span>?",
          "Adults 25 and over with a bachelor's degree or higher, %",
          "Highest 10", "Lowest 5", "pct", (15, 70), 0.10, source="census",
          tags=("usa", "education", "college")),
    Topic("us-poverty", "Money", "S1701_C03_001E",
          "Where is <span class='hl'>poverty</span> highest?",
          "People below the poverty line, %",
          "Highest 10", "Lowest 5", "pct", (4, 30), 0.25, source="census",
          tags=("usa", "poverty", "economy")),
    Topic("us-uninsured", "Medicine", "S2701_C05_001E",
          "Where do the most people lack <span class='hl'>health insurance</span>?",
          "People without health insurance, %",
          "Highest 10", "Lowest 5", "pct", (1, 25), 0.30, source="census",
          tags=("usa", "healthinsurance", "healthcare")),

    # WHO Global Health Observatory
    Topic("life-expectancy-60", "Health", "WHOSIS_000015",
          "Where do 60-year-olds have the most <span class='hl'>years ahead</span>?",
          "Life expectancy at age 60, in further years",
          "Highest 10", "Lowest 5", "years", (8, 32), 0.08, source="who", source_name="WHO",
          tags=("health", "aging", "longevity")),
    Topic("air-pollution", "Environment", "SDGPM25|RESIDENCEAREATYPE_TOTL",
          "Where is the air the most <span class='hl'>polluted</span>?",
          "Average fine particulate matter (PM2.5), micrograms per cubic meter",
          "Highest 10", "Lowest 5", "ug", (1, 150), 0.30, source="who", source_name="WHO",
          tags=("airpollution", "environment", "health")),
    Topic("health-coverage", "Medicine", "UHC_INDEX_REPORTED",
          "Where can people get the <span class='hl'>health care</span> they need?",
          "Universal health coverage service index, 0 to 100",
          "Highest 10", "Lowest 5", "index100", (10, 100), 0.20, source="who", source_name="WHO",
          tags=("healthcare", "health", "uhc")),
    Topic("inactivity", "Health", "NCD_PAC|AGEGROUP_YEARS18-PLUS",
          "Where do adults move the <span class='hl'>least</span>?",
          "Adults not getting enough physical activity, %",
          "Highest 10", "Lowest 5", "pct", (1, 80), 0.30, source="who", source_name="WHO",
          tags=("fitness", "health", "exercise")),
    Topic("underweight", "Food", "NCD_BMI_18A|AGEGROUP_YEARS18-PLUS",
          "Where are the most adults <span class='hl'>underweight</span>?",
          "Adults with a BMI under 18.5, % (age-standardized)",
          "Highest 10", "Lowest 5", "pct", (0, 40), 0.30, source="who", source_name="WHO",
          tags=("nutrition", "health", "food")),

    # IMF World Economic Outlook (this year's estimates and next year's projections)
    Topic("gdp-growth", "Money", "NGDP_RPCH",
          "Which economies are <span class='hl'>growing</span> fastest this year?",
          "Real GDP growth this year, % (IMF estimate)",
          "Fastest 10", "Slowest 5", "pct", (-40, 80), None, source="imf", cross_wb="NY.GDP.MKTP.KD.ZG",
          tolerance=0.35, tags=("economy", "gdp", "growth")),
    Topic("gdp-growth-next", "Money", "NGDP_RPCH",
          "Which economies will grow <span class='hl'>fastest</span> next year?",
          "Real GDP growth next year, % (IMF projection)",
          "Fastest 10", "Slowest 5", "pct", (-40, 80), None, source="imf", year_offset=1,
          cross_wb="NY.GDP.MKTP.KD.ZG", tolerance=0.35, tags=("economy", "forecast", "growth")),
    Topic("inflation-next", "Money", "PCPIPCH",
          "Where will prices rise <span class='hl'>fastest</span> next year?",
          "Consumer price inflation next year, % (IMF projection)",
          "Highest 10", "Lowest 5", "pct", (-30, 1000), None, source="imf", year_offset=1,
          cross_wb="FP.CPI.TOTL.ZG", tolerance=0.35, tags=("inflation", "forecast", "prices")),
    Topic("government-debt", "Money", "GGXWDG_NGDP",
          "Which governments owe the <span class='hl'>most</span>?",
          "General government gross debt, % of GDP (IMF estimate)",
          "Highest 10", "Lowest 5", "pct", (0, 400), 0.70, source="imf",
          tags=("debt", "economy", "government")),
    Topic("gdp-per-capita-usd", "Money", "NGDPDPC",
          "Where is output per person <span class='hl'>highest</span> in dollars?",
          "GDP per person at market exchange rates, US$ (IMF estimate)",
          "Highest 10", "Lowest 5", "usd", (100, 300_000), 0.45, source="imf", cross_wb="NY.GDP.PCAP.CD",
          tolerance=0.15, tags=("economy", "income", "gdp")),

    # CDC Behavioral Risk Factor Surveillance System (US states, % of adults)
    Topic('us-smoking', 'Health', '_RFSMOK3|Yes',
          "Where do the most adults <span class='hl'>smoke</span>?",
          'Adults who currently smoke cigarettes, %',
          "Highest 10", "Lowest 5", "pct", (3, 35), 0.35, source="cdc", world_name="Median state",
          tags=('usa', 'smoking', 'health')),
    Topic('us-obesity', 'Health', '_BMI5CAT|Obese (BMI 30.0 - 99.8)',
          "Where is <span class='hl'>obesity</span> most common?",
          'Adults with obesity (BMI 30 or more), %',
          "Highest 10", "Lowest 5", "pct", (15, 50), 0.2, source="cdc", world_name="Median state",
          tags=('usa', 'obesity', 'health')),
    Topic('us-depression', 'Health', 'ADDEPEV3|Yes',
          "Where have the most adults been diagnosed with <span class='hl'>depression</span>?",
          'Adults ever told by a health professional they have a depressive disorder, %',
          "Highest 10", "Lowest 5", "pct", (8, 40), 0.25, source="cdc", world_name="Median state",
          tags=('usa', 'mentalhealth', 'health')),
    Topic('us-diabetes', 'Medicine', 'DIABETE4|Yes',
          "Where is <span class='hl'>diabetes</span> most common?",
          'Adults ever told by a doctor they have diabetes, %',
          "Highest 10", "Lowest 5", "pct", (4, 25), 0.25, source="cdc", world_name="Median state",
          tags=('usa', 'diabetes', 'health')),
    Topic('us-binge-drinking', 'Health', '_RFBING6|Yes',
          "Where do the most adults <span class='hl'>binge drink</span>?",
          'Adults who binge drank at least once in the past 30 days, %',
          "Highest 10", "Lowest 5", "pct", (5, 30), 0.3, source="cdc", world_name="Median state",
          tags=('usa', 'alcohol', 'health')),
    Topic('us-vaping', 'Health', '_CURECI3|Current E-cigarette user',
          "Where do the most adults <span class='hl'>vape</span>?",
          'Adults who currently use e-cigarettes, %',
          "Highest 10", "Lowest 5", "pct", (1, 20), 0.45, source="cdc", world_name="Median state",
          tags=('usa', 'vaping', 'health')),
    Topic('us-no-exercise', 'Health', '_TOTINDA|No',
          "Where do the most adults get <span class='hl'>no exercise</span>?",
          'Adults with no leisure-time physical activity in the past month, %',
          "Highest 10", "Lowest 5", "pct", (10, 45), 0.25, source="cdc", world_name="Median state",
          tags=('usa', 'fitness', 'health')),
    Topic('us-cost-barrier', 'Medicine', 'MEDCOST1|Yes',
          "Where do people skip the doctor because of <span class='hl'>cost</span>?",
          'Adults who needed a doctor in the past year but could not afford one, %',
          "Highest 10", "Lowest 5", "pct", (4, 30), 0.35, source="cdc", world_name="Median state",
          tags=('usa', 'healthcare', 'cost')),
    Topic('us-poor-health', 'Health', '_RFHLTH|Fair or Poor Health',
          "Where do the most adults rate their health as <span class='hl'>poor</span>?",
          'Adults who describe their health as fair or poor, %',
          "Highest 10", "Lowest 5", "pct", (8, 35), 0.25, source="cdc", world_name="Median state",
          tags=('usa', 'health', 'wellbeing')),
    Topic('us-mental-distress', 'Health', '_MENT14D|14+ days when mental health not good',
          "Where do the most adults struggle with <span class='hl'>mental health</span>?",
          'Adults whose mental health was not good on 14 or more of the past 30 days, %',
          "Highest 10", "Lowest 5", "pct", (6, 30), 0.3, source="cdc", world_name="Median state",
          tags=('usa', 'mentalhealth', 'wellbeing')),
    Topic('us-no-doctor', 'Medicine', 'PERSDOC3|No',
          "Where do the most adults have <span class='hl'>no regular doctor</span>?",
          'Adults with no personal doctor or health care provider, %',
          "Highest 10", "Lowest 5", "pct", (5, 45), 0.3, source="cdc", world_name="Median state",
          tags=('usa', 'healthcare', 'doctors')),
    Topic('us-checkup', 'Medicine', 'CHECKUP1|Within the past year',
          "Where do the most adults get a <span class='hl'>yearly checkup</span>?",
          'Adults who had a routine checkup in the past year, %',
          "Highest 10", "Lowest 5", "pct", (50, 95), 0.15, source="cdc", world_name="Median state",
          tags=('usa', 'healthcare', 'prevention')),

    # AI (country topics; the other AI posts are in stories.py)
    Topic("ai-research", "AI", "annual-scholarly-publications-on-artificial-intelligence",
          "Which countries publish the most <span class='hl'>AI research</span>?",
          "Scholarly articles on artificial intelligence published in a year",
          "Top 10", "Fewest 5", "count", (0, 2_000_000), 0.80, source="owid",
          source_name="Our World in Data (CSET)", tags=("ai", "research", "science")),
]

BY_ID = {t.id: t for t in TOPICS}
assert len(BY_ID) == len(TOPICS), "Duplicate topic id"


def fmt_change(unit, d):
    """A signed change. Percentages change by percentage points, not percent."""
    sign = "+" if d > 0 else "−" if d < 0 else ""  # a true minus sign keeps its width next to the digits
    if unit == "pct":
        return f"{sign}{abs(d):.1f} pts"
    return sign + fmt(unit, abs(d))


SUPERSCRIPT = str.maketrans("0123456789-", "⁰¹²³⁴⁵⁶⁷⁸⁹⁻")


def fmt(unit, v):
    """How a value is printed on slides and in captions. Checks use the same function."""
    if unit == "years":
        return f"{v:.1f}"
    if unit == "pct":
        return f"{v:.1f}%"
    if unit == "usd":
        return f"${v:,.0f}"
    if unit in ("years", "per1000", "per100", "ratio", "liters", "tonnes", "kg", "minutes"):
        return f"{v:.1f}"
    if unit in ("children", "score", "persons"):
        return f"{v:.2f}"
    if unit == "index":
        return f"{v:.3f}"
    if unit in ("ug", "per100k1"):
        return f"{v:.1f}"
    if unit == "index100":
        return f"{v:.0f}"
    if unit == "flop":  # 9.4 × 10²⁶
        exp = len(f"{v:.0f}") - 1
        mant = v / 10 ** exp
        if round(mant, 1) >= 10:
            mant, exp = mant / 10, exp + 1
        return f"{mant:.1f} × 10" + str(exp).translate(SUPERSCRIPT)
    if unit == "eci":
        return f"{v:.1f}"
    if unit == "hours":
        return f"{v:.1f}" if v >= 1 else f"{v:.2f}"
    if unit == "tonnes_big":
        return f"{v / 1e9:.1f}B" if v >= 1e9 else f"{v / 1e6:.0f}M"
    if unit in ("per100k", "density", "kg_ha", "kcal"):
        return f"{v:,.0f}"
    if unit == "usd_big":
        for div, suffix in ((1e12, "T"), (1e9, "B"), (1e6, "M")):
            if abs(v) >= div:
                return f"${v / div:.1f}{suffix}"
        return f"${v:,.0f}"
    if unit in ("count", "area"):
        for div, suffix in ((1e9, "B"), (1e6, "M")):
            if abs(v) >= div:
                return f"{v / div:.1f}{suffix}" + (" km²" if unit == "area" else "")
        return f"{v:,.0f}" + (" km²" if unit == "area" else "")
    raise ValueError(f"Unknown unit {unit}")


# What each unit means, shown under the value column and given to the writer.
UNIT_LABEL = {
    "years": "years", "pct": "%", "usd": "US$", "usd_big": "US$", "per1000": "per 1,000", "per100": "per 100",
    "children": "children per woman", "ratio": "pupils per teacher", "liters": "liters", "tonnes": "tonnes",
    "per100k": "per 100,000", "density": "people per km²", "kg_ha": "kg per hectare", "count": "", "area": "",
    "score": "out of 10", "kcal": "kcal per person per day", "kg": "kg per person per year",
    "index": "index, 0 to 1", "ug": "µg/m³", "per100k1": "per 100,000", "index100": "index, 0 to 100",
    "flop": "FLOP", "hours": "hours", "tonnes_big": "tonnes", "eci": "ECI points", "minutes": "minutes", "persons": "people per household",
}
