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

    @property
    def unit_text(self):
        return self.unit_label or UNIT_LABEL[self.unit]

    @property
    def formats(self):
        """Post formats this topic supports (see formats.py). Region and income-group comparisons need averages,
        so totals like GDP are left out; only indicators with a meaningful long-run trend get 'change'."""
        out = ["ranking", "map", "distribution", "giants"]
        if self.indicator not in WORLD_TOTALS:  # group figures are averages; sums would need different wording
            out += ["regions", "income"]
        if self.id in CHANGE_NOUNS:
            out.append("change")
        return tuple(out)

    @property
    def world_label(self):
        """The World Bank's world value is a sum for totals and an average for rates."""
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
]

BY_ID = {t.id: t for t in TOPICS}
assert len(BY_ID) == len(TOPICS), "Duplicate topic id"


def fmt_change(unit, d):
    """A signed change. Percentages change by percentage points, not percent."""
    sign = "+" if d > 0 else "−" if d < 0 else ""  # a true minus sign keeps its width next to the digits
    if unit == "pct":
        return f"{sign}{abs(d):.1f} pts"
    return sign + fmt(unit, abs(d))


def fmt(unit, v):
    """How a value is printed on slides and in captions. Checks use the same function."""
    if unit == "years":
        return f"{v:.1f}"
    if unit == "pct":
        return f"{v:.1f}%"
    if unit == "usd":
        return f"${v:,.0f}"
    if unit in ("years", "per1000", "per100", "ratio", "liters", "tonnes"):
        return f"{v:.1f}"
    if unit == "children":
        return f"{v:.2f}"
    if unit in ("per100k", "density", "kg_ha"):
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
}
