"""
Mock company dataset for the Investment Screener.

This file contains 44 fictional European companies to demonstrate
the system's screening capabilities.

DATASET STRUCTURE:
- 8 countries: Germany, France, Spain, UK, Netherlands, Italy, Sweden, Poland
- 8 sectors: Saas, Fintech, Healthtech, Logistics Software,
              Cybersecurity, HR Tech, CleanTech, E-commerce Software
- Companies in different stages: early stage, growth, mature
- Variety of financial profiles: from stars to distressed

SPECIAL CASES INCLUDED:
- Companies with multiple red flags (for testing)
- Borderline companies (at threshold limits)
- Unicorns and early-stage startups
- Mature companies with slow growth but profitable
"""

from state import Company


# =============================================================================
# GERMAN COMPANIES (10 companies)
# =============================================================================

GERMAN_COMPANIES: list[Company] = [
    Company(
        id="de-001",
        name="MediStack GmbH",
        country="Germany",
        sector="Saas",
        revenue_eur=28.5,
        revenue_growth_yoy=42.0,
        ebitda_margin=18.5,
        debt_equity_ratio=0.3,
        employee_count=145,
        founded_year=2018,
        description="Management software for dental clinics in the DACH region. Market leader with strong customer retention."
    ),
    Company(
        id="de-002",
        name="LogiFlow Solutions",
        country="Germany",
        sector="Logistics Software",
        revenue_eur=45.2,
        revenue_growth_yoy=28.0,
        ebitda_margin=22.0,
        debt_equity_ratio=0.5,
        employee_count=210,
        founded_year=2015,
        description="Supply chain visibility platform for mid-market manufacturing. SAP integration."
    ),
    Company(
        id="de-003",
        name="ConstructHub AG",
        country="Germany",
        sector="Saas",
        revenue_eur=35.0,
        revenue_growth_yoy=55.0,
        ebitda_margin=8.5,
        debt_equity_ratio=0.8,
        employee_count=180,
        founded_year=2019,
        description="Project management and compliance software for construction. High growth, investing in expansion."
    ),
    Company(
        id="de-004",
        name="FinanceCore GmbH",
        country="Germany",
        sector="Fintech",
        revenue_eur=62.0,
        revenue_growth_yoy=15.0,
        ebitda_margin=25.0,
        debt_equity_ratio=0.4,
        employee_count=290,
        founded_year=2014,
        description="Treasury management and cash flow forecasting for enterprises. Mature and profitable company."
    ),
    Company(
        id="de-005",
        name="AgriDigital DE",
        country="Germany",
        sector="Saas",
        revenue_eur=18.0,
        revenue_growth_yoy=65.0,
        ebitda_margin=-5.0,  # RED FLAG: negative margin
        debt_equity_ratio=1.2,
        employee_count=95,
        founded_year=2020,
        description="AgTech platform with IoT management. Startup in aggressive growth phase."
    ),
    Company(
        id="de-006",
        name="CyberShield Berlin",
        country="Germany",
        sector="Cybersecurity",
        revenue_eur=52.0,
        revenue_growth_yoy=48.0,
        ebitda_margin=15.0,
        debt_equity_ratio=0.6,
        employee_count=230,
        founded_year=2017,
        description="Endpoint security and threat detection solutions for European enterprises."
    ),
    Company(
        id="de-007",
        name="DataSec Berlin",
        country="Germany",
        sector="Cybersecurity",
        revenue_eur=52.0,
        revenue_growth_yoy=18.0,
        ebitda_margin=24.0,
        debt_equity_ratio=1.9,  # BORDERLINE: close to red flag threshold
        employee_count=230,
        founded_year=2014,
        description="Compliance and data security management for financial institutions."
    ),
    Company(
        id="de-008",
        name="TalentFlow GmbH",
        country="Germany",
        sector="HR Tech",
        revenue_eur=31.0,
        revenue_growth_yoy=38.0,
        ebitda_margin=12.0,
        debt_equity_ratio=0.45,
        employee_count=140,
        founded_year=2018,
        description="Recruiting and talent management platform with AI for mid-market."
    ),
    Company(
        id="de-009",
        name="GreenEnergy Software",
        country="Germany",
        sector="CleanTech",
        revenue_eur=24.0,
        revenue_growth_yoy=72.0,
        ebitda_margin=2.0,
        debt_equity_ratio=0.9,
        employee_count=110,
        founded_year=2020,
        description="Renewable energy management software and green certificate trading."
    ),
    Company(
        id="de-010",
        name="RetailEdge Systems",
        country="Germany",
        sector="Saas",
        revenue_eur=42.0,
        revenue_growth_yoy=22.0,
        ebitda_margin=19.0,
        debt_equity_ratio=0.6,
        employee_count=175,
        founded_year=2016,
        description="POS and inventory for specialized retail chains."
    ),
]


# =============================================================================
# FRENCH COMPANIES (8 companies)
# =============================================================================

FRENCH_COMPANIES: list[Company] = [
    Company(
        id="fr-001",
        name="SanteTech Solutions",
        country="France",
        sector="Healthtech",
        revenue_eur=38.5,
        revenue_growth_yoy=48.0,
        ebitda_margin=12.0,
        debt_equity_ratio=0.7,
        employee_count=165,
        founded_year=2017,
        description="Telemedicine and patient engagement platform for French hospitals."
    ),
    Company(
        id="fr-002",
        name="PayFlow France",
        country="France",
        sector="Fintech",
        revenue_eur=55.0,
        revenue_growth_yoy=35.0,
        ebitda_margin=20.0,
        debt_equity_ratio=0.45,
        employee_count=240,
        founded_year=2016,
        description="B2B payment processing and invoice financing for SMEs."
    ),
    Company(
        id="fr-003",
        name="HotelSuite Pro",
        country="France",
        sector="Saas",
        revenue_eur=25.0,
        revenue_growth_yoy=-8.0,  # RED FLAG: negative growth
        ebitda_margin=15.0,
        debt_equity_ratio=1.8,
        employee_count=110,
        founded_year=2013,
        description="Hotel management system. Affected by post-pandemic market changes."
    ),
    Company(
        id="fr-004",
        name="LegalDocs SAS",
        country="France",
        sector="Saas",
        revenue_eur=22.0,
        revenue_growth_yoy=38.0,
        ebitda_margin=16.0,
        debt_equity_ratio=0.35,
        employee_count=88,
        founded_year=2019,
        description="Document automation and e-signature for law firms."
    ),
    Company(
        id="fr-005",
        name="TransportLink",
        country="France",
        sector="Logistics Software",
        revenue_eur=78.0,
        revenue_growth_yoy=12.0,
        ebitda_margin=28.0,
        debt_equity_ratio=2.5,  # RED FLAG: high debt
        employee_count=320,
        founded_year=2011,
        description="Fleet management and route optimization. Mature company with high leverage."
    ),
    Company(
        id="fr-006",
        name="FactoryOS",
        country="France",
        sector="Saas",
        revenue_eur=41.0,
        revenue_growth_yoy=32.0,
        ebitda_margin=0.5,  # BORDERLINE: barely profitable
        debt_equity_ratio=1.1,
        employee_count=185,
        founded_year=2017,
        description="MES system for discrete manufacturing plants."
    ),
    Company(
        id="fr-007",
        name="MarketingCloud FR",
        country="France",
        sector="E-commerce Software",
        revenue_eur=33.0,
        revenue_growth_yoy=28.0,
        ebitda_margin=14.0,
        debt_equity_ratio=0.55,
        employee_count=150,
        founded_year=2018,
        description="Marketing automation and CRM for French e-commerce."
    ),
    Company(
        id="fr-008",
        name="SecureID Paris",
        country="France",
        sector="Cybersecurity",
        revenue_eur=29.0,
        revenue_growth_yoy=52.0,
        ebitda_margin=8.0,
        debt_equity_ratio=0.7,
        employee_count=125,
        founded_year=2019,
        description="Identity management and multi-factor authentication for enterprises."
    ),
]


# =============================================================================
# SPANISH COMPANIES (8 companies)
# =============================================================================

SPANISH_COMPANIES: list[Company] = [
    Company(
        id="es-001",
        name="InsureTech Iberia",
        country="Spain",
        sector="Fintech",
        revenue_eur=32.0,
        revenue_growth_yoy=45.0,
        ebitda_margin=14.0,
        debt_equity_ratio=0.55,
        employee_count=140,
        founded_year=2018,
        description="Insurance comparison and digital distribution. Expanding to Portugal."
    ),
    Company(
        id="es-002",
        name="EduPlatform Spain",
        country="Spain",
        sector="Saas",
        revenue_eur=15.0,
        revenue_growth_yoy=72.0,
        ebitda_margin=5.0,
        debt_equity_ratio=0.9,
        employee_count=65,
        founded_year=2020,
        description="LMS and virtual classroom for primary schools. High growth in Spanish market."
    ),
    Company(
        id="es-003",
        name="SolarPlan Madrid",
        country="Spain",
        sector="CleanTech",
        revenue_eur=21.0,
        revenue_growth_yoy=55.0,
        ebitda_margin=18.0,
        debt_equity_ratio=0.65,
        employee_count=110,
        founded_year=2019,
        description="Software for design and monitoring of residential solar installations."
    ),
    Company(
        id="es-004",
        name="InmoTech Solutions",
        country="Spain",
        sector="Saas",
        revenue_eur=12.0,
        revenue_growth_yoy=15.0,
        ebitda_margin=22.0,
        debt_equity_ratio=0.3,
        employee_count=55,
        founded_year=2015,
        description="CRM and property portal management for real estate agencies."
    ),
    Company(
        id="es-005",
        name="FoodDelivery Systems",
        country="Spain",
        sector="E-commerce Software",
        revenue_eur=48.0,
        revenue_growth_yoy=22.0,
        ebitda_margin=-12.0,  # RED FLAG: negative margin
        debt_equity_ratio=1.4,
        employee_count=190,
        founded_year=2017,
        description="Ordering and delivery platform for restaurant chains. High burn rate."
    ),
    Company(
        id="es-006",
        name="BioHealth Barcelona",
        country="Spain",
        sector="Healthtech",
        revenue_eur=26.0,
        revenue_growth_yoy=38.0,
        ebitda_margin=15.0,
        debt_equity_ratio=0.45,
        employee_count=95,
        founded_year=2016,
        description="Diagnostic management software for clinical laboratories."
    ),
    Company(
        id="es-007",
        name="LogiSpain Express",
        country="Spain",
        sector="Logistics Software",
        revenue_eur=35.0,
        revenue_growth_yoy=25.0,
        ebitda_margin=18.0,
        debt_equity_ratio=0.7,
        employee_count=130,
        founded_year=2015,
        description="Last-mile delivery and route optimization software."
    ),
    Company(
        id="es-008",
        name="FashionSaaS",
        country="Spain",
        sector="Saas",
        revenue_eur=19.0,
        revenue_growth_yoy=42.0,
        ebitda_margin=12.0,
        debt_equity_ratio=0.5,
        employee_count=85,
        founded_year=2018,
        description="Inventory and PLM software for the textile industry."
    ),
]


# =============================================================================
# BRITISH COMPANIES (5 companies)
# =============================================================================

UK_COMPANIES: list[Company] = [
    Company(
        id="uk-001",
        name="CyberSafe London",
        country="UK",
        sector="Cybersecurity",
        revenue_eur=42.0,
        revenue_growth_yoy=55.0,
        ebitda_margin=18.0,
        debt_equity_ratio=0.4,
        employee_count=180,
        founded_year=2017,
        description="Next-gen firewall and threat intelligence for mid-market."
    ),
    Company(
        id="uk-002",
        name="NeoBank Core",
        country="UK",
        sector="Fintech",
        revenue_eur=95.0,
        revenue_growth_yoy=12.0,
        ebitda_margin=32.0,
        debt_equity_ratio=0.3,
        employee_count=450,
        founded_year=2012,
        description="Core banking infrastructure for digital banks and EMIs."
    ),
    Company(
        id="uk-003",
        name="RetailFlow UK",
        country="UK",
        sector="E-commerce Software",
        revenue_eur=28.0,
        revenue_growth_yoy=48.0,
        ebitda_margin=8.5,
        debt_equity_ratio=0.6,
        employee_count=120,
        founded_year=2018,
        description="Omnichannel inventory management and warehouse software."
    ),
    Company(
        id="uk-004",
        name="HealthAI London",
        country="UK",
        sector="Healthtech",
        revenue_eur=15.0,
        revenue_growth_yoy=85.0,
        ebitda_margin=-15.0,  # RED FLAG: negative margin
        debt_equity_ratio=0.8,
        employee_count=75,
        founded_year=2021,
        description="AI-driven diagnostic support for radiology departments."
    ),
    Company(
        id="uk-005",
        name="LogiSmart UK",
        country="UK",
        sector="Logistics Software",
        revenue_eur=38.0,
        revenue_growth_yoy=22.0,
        ebitda_margin=16.0,
        debt_equity_ratio=2.2,  # RED FLAG: high debt
        employee_count=155,
        founded_year=2014,
        description="Supply chain forecasting and demand planning."
    ),
]


# =============================================================================
# DUTCH COMPANIES (4 companies)
# =============================================================================

DUTCH_COMPANIES: list[Company] = [
    Company(
        id="nl-001",
        name="PortTech Rotterdam",
        country="Netherlands",
        sector="Logistics Software",
        revenue_eur=55.0,
        revenue_growth_yoy=18.0,
        ebitda_margin=22.0,
        debt_equity_ratio=0.5,
        employee_count=210,
        founded_year=2015,
        description="Digital twin and management software for port terminals."
    ),
    Company(
        id="nl-002",
        name="AgroSmart NL",
        country="Netherlands",
        sector="Saas",
        revenue_eur=24.0,
        revenue_growth_yoy=38.0,
        ebitda_margin=15.0,
        debt_equity_ratio=0.4,
        employee_count=115,
        founded_year=2017,
        description="Greenhouse management and precision farming software."
    ),
    Company(
        id="nl-003",
        name="CleanGrid Solutions",
        country="Netherlands",
        sector="CleanTech",
        revenue_eur=18.0,
        revenue_growth_yoy=65.0,
        ebitda_margin=-5.0,
        debt_equity_ratio=0.9,
        employee_count=85,
        founded_year=2019,
        description="Smart grid management and renewable integration."
    ),
    Company(
        id="nl-004",
        name="FinFlow Amsterdam",
        country="Netherlands",
        sector="Fintech",
        revenue_eur=32.0,
        revenue_growth_yoy=42.0,
        ebitda_margin=18.0,
        debt_equity_ratio=0.35,
        employee_count=140,
        founded_year=2018,
        description="Corporate spend management and virtual cards for SMEs."
    ),
]


# =============================================================================
# ITALIAN COMPANIES (3 companies)
# =============================================================================

ITALIAN_COMPANIES: list[Company] = [
    Company(
        id="it-001",
        name="MedLink Milan",
        country="Italy",
        sector="Healthtech",
        revenue_eur=28.0,
        revenue_growth_yoy=35.0,
        ebitda_margin=14.0,
        debt_equity_ratio=0.6,
        employee_count=120,
        founded_year=2016,
        description="Digital health records and clinic management for specialty clinics."
    ),
    Company(
        id="it-002",
        name="FashionChain",
        country="Italy",
        sector="Logistics Software",
        revenue_eur=42.0,
        revenue_growth_yoy=15.0,
        ebitda_margin=25.0,
        debt_equity_ratio=0.45,
        employee_count=160,
        founded_year=2014,
        description="Supply chain visibility for luxury fashion brands."
    ),
    Company(
        id="it-003",
        name="FinNova Rome",
        country="Italy",
        sector="Fintech",
        revenue_eur=18.0,
        revenue_growth_yoy=55.0,
        ebitda_margin=2.0,
        debt_equity_ratio=0.8,
        employee_count=85,
        founded_year=2019,
        description="Investment platform and digital wealth management."
    ),
]


# =============================================================================
# SWEDISH COMPANIES (3 companies)
# =============================================================================

SWEDISH_COMPANIES: list[Company] = [
    Company(
        id="se-001",
        name="SaaSMetrics Stockholm",
        country="Sweden",
        sector="Saas",
        revenue_eur=22.0,
        revenue_growth_yoy=48.0,
        ebitda_margin=18.0,
        debt_equity_ratio=0.35,
        employee_count=95,
        founded_year=2018,
        description="Subscription management and revenue operations platform."
    ),
    Company(
        id="se-002",
        name="NordicGreen Tech",
        country="Sweden",
        sector="CleanTech",
        revenue_eur=35.0,
        revenue_growth_yoy=28.0,
        ebitda_margin=22.0,
        debt_equity_ratio=0.5,
        employee_count=140,
        founded_year=2015,
        description="Carbon accounting and sustainability reporting software."
    ),
    Company(
        id="se-003",
        name="SecureCloud SE",
        country="Sweden",
        sector="Cybersecurity",
        revenue_eur=15.0,
        revenue_growth_yoy=72.0,
        ebitda_margin=-10.0,
        debt_equity_ratio=1.1,
        employee_count=70,
        founded_year=2020,
        description="Cloud security posture management (CSPM) for AWS/Azure."
    ),
]


# =============================================================================
# POLISH COMPANIES (3 companies)
# =============================================================================

POLISH_COMPANIES: list[Company] = [
    Company(
        id="pl-001",
        name="LogiWarsaw",
        country="Poland",
        sector="Logistics Software",
        revenue_eur=28.0,
        revenue_growth_yoy=42.0,
        ebitda_margin=15.0,
        debt_equity_ratio=0.6,
        employee_count=130,
        founded_year=2017,
        description="TMS and warehouse management for European carriers."
    ),
    Company(
        id="pl-002",
        name="FinTech Poland",
        country="Poland",
        sector="Fintech",
        revenue_eur=15.0,
        revenue_growth_yoy=85.0,
        ebitda_margin=-15.0,
        debt_equity_ratio=0.9,
        employee_count=80,
        founded_year=2021,
        description="Open banking API and payment orchestration platform."
    ),
    Company(
        id="pl-003",
        name="EcomMaster PL",
        country="Poland",
        sector="E-commerce Software",
        revenue_eur=38.0,
        revenue_growth_yoy=22.0,
        ebitda_margin=18.0,
        debt_equity_ratio=0.45,
        employee_count=150,
        founded_year=2015,
        description="Multi-channel marketplace integration and inventory."
    ),
]


# =============================================================================
# MASTER DATASET
# =============================================================================

COMPANIES: list[Company] = (
    GERMAN_COMPANIES +
    FRENCH_COMPANIES +
    SPANISH_COMPANIES +
    UK_COMPANIES +
    DUTCH_COMPANIES +
    ITALIAN_COMPANIES +
    SWEDISH_COMPANIES +
    POLISH_COMPANIES
)


def get_all_companies() -> list[Company]:
    """Returns the full list of companies."""
    return COMPANIES
