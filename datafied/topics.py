"""The catalog of vetted topics. The editor agent only ever chooses from this list.

Every topic declares the checks its data must pass:
  value_range  values outside it mean the source is broken or units changed
  max_jump     largest believable year-over-year relative change for one country (None = no check)
  owid         Our World in Data chart used as an independent second source (None = none available)
  tolerance    allowed relative difference against that second source
"""

from dataclasses import dataclass, field

# Python weekday() -> theme
THEMES = {0: "Money", 1: "People", 2: "Education", 3: "Health", 4: "Technology", 5: "Planet", 6: "Society"}


@dataclass(frozen=True)
class Topic:
    id: str
    theme: str
    indicator: str
    title_html: str          # cover headline; wrap the key word in <span class='hl'>
    subtitle: str            # what is measured, plainly
    top_heading: str
    bottom_heading: str
    unit: str                # years | pct | usd | per1000 | children
    value_range: tuple
    max_jump: float | None
    owid: str | None = None
    tolerance: float = 0.05
    owid_scale: float = 1.0  # multiplies OWID values into this topic's unit
    min_population: int = 1_000_000
    tags: tuple = field(default_factory=tuple)


TOPICS = [
    # Money
    Topic("gdp-per-capita-ppp", "Money", "NY.GDP.PCAP.PP.CD",
          "Where is the average income <span class='hl'>highest</span>?",
          "GDP per person, adjusted for local prices (international $)",
          "Highest 10", "Lowest 5", "usd", (300, 250_000), 0.35,
          tags=("economy", "income", "gdp")),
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
]

BY_ID = {t.id: t for t in TOPICS}
assert len(BY_ID) == len(TOPICS), "Duplicate topic id"


def fmt(unit, v):
    """How a value is printed on slides and in captions. Checks use the same function."""
    if unit == "years":
        return f"{v:.1f}"
    if unit == "pct":
        return f"{v:.1f}%"
    if unit == "usd":
        return f"${v:,.0f}"
    if unit in ("years", "per1000", "per100"):
        return f"{v:.1f}"
    if unit == "children":
        return f"{v:.2f}"
    raise ValueError(f"Unknown unit {unit}")
