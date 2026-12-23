#!/usr/bin/env python3
"""Link every course to its hazwoper-osha.com LMS course and copy the LMS price into catalog.json.

    python3 -I scripts/import/scrape_lms_prices.py            # read the LMS, then link
    python3 -I scripts/import/scrape_lms_prices.py --cached   # link again from lms_courses.json
    python3 -I scripts/import/scrape_lms_prices.py --cached --library   # also read library handles not tried yet
    python3 -I scripts/import/scrape_lms_prices.py --cached --library --retry   # and read failed pages again

The site sells only courses that exist in the LMS, at the LMS price (card checkout's add_order
charges that price, so the page total must equal it). This script:

1. reads every course page the LMS lists in its sitemap (/online-courses/<slug>), plus each
   product's own LMS link and every course-library handle (most are not in the sitemap), and takes the course record (id, name, sku, list price) and the
   "Bulk Buying" box (per-seat price by seat count) from each page;
2. links products and course-library entries to an LMS course, strictly: an entry in LINKS
   below, the same page slug, the product's LMS link, or the same course name;
3. writes, per linked course,
       "lms_id", "lms_name", "lms_sku", "lms_url",
       "lms_price": {"base": 179.99, "bulk": [[1, 1, 179.99], [2, 10, 178.19], ...], "checked": "..."}
   A course page with a list price but no "Bulk Buying" box gets "bulk": [[1, 1000, base]] and
   "flat": true (list price per seat at any count, which is what add_order charges).
   and removes them from anything no longer linked. The site shows lms_name as the course title.

build.py sells only courses with lms_price; the rest are shown as "Coming soon", unpriced, until
the LMS has them. Near-miss names are printed for review, never linked automatically.
"""
import datetime
import difflib
import html
import json
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
CATALOG = os.path.join(os.path.dirname(HERE), "catalog.json")
LMS = "https://hazwoper-osha.com"
# Every LMS course read, by page slug: what the links below can point at.
INDEX = os.path.join(HERE, "lms_courses.json")

# Links checked by hand: site handle -> LMS page slug. Shopify linked the first two products
# to the wrong LMS course (Fire Safety, Forklift), and the Cal/OSHA pages use "calosha-".
LINKS = {
    "p:osha-respiratory-protection-safety-training": "osha-respiratory-protection-safety-training",
    "p:osha-driving-safety-training": "osha-driving-safety-training",
    "p:dot-hazmat-carrier-requirements-vessel": "dot-hazmat-carrier-requirements-vessel",
    "p:osha-ladder-safety-training": "osha-ladder-and-stairway-safety-training",
    # Course library entries whose name differs from the LMS course name; same course.
    "l:osha-ladder-safety-training": "osha-ladder-and-stairway-safety-training",
    "l:osha-24-hour-hazwoper-training": "osha-24-hour-hazwoper-online",
    "l:osha-40-hour-hazwoper-training": "osha-40-hour-hazwoper-online",
    "l:osha-8-hour-hazwoper-refresher-training": "osha-8-hour-hazwoper-refresher-online",
    "l:osha-8-hour-hazwoper-incident-commander-training-1910-120-q": "8-hour-hazwoper-incident-command-training",
    "l:osha-8-hour-hazwoper-refresher-for-tsdf-operations": "8-hour-hazwoper-tsd-operations-p",
    "l:osha-hazard-communication-hazcom-ghs-training": "osha-hazard-communication-with-ghs",
    "l:cal-osha-hazard-communication-hazcom-ghs-training": "calosha-hazard-communication-hazcom-with-ghs-training",
    "l:cal-osha-workplace-violence-prevention-plan-training-sb-553": "cal-osha-workplace-violence-prevention-plan-training",
    "l:dot-hazmat-transportation-10-hour-advanced-general-awareness-training": "dot-hazmat-transportation-advanced-general-awareness-training",
    "l:epa-hazardous-waste-manifest-training": "hazardous-waste-manifest-training",
    "l:epa-rcra-hazardous-waste-generator-refresher-training": "rcra-hazardous-waste-generator-refresher-training",
    "l:epa-rcra-hazardous-waste-generator-training": "rcra-hazwoper-waste-generator",
    "l:first-aid-cpr-and-aed-safety-training": "first-aid-cpr-and-aed-safety-awareness-training",
    "l:h2s-hydrogen-sulfide-awareness-training": "hydrogen-sulfide-awareness-training",
    "l:osha-10-hour-general-industry-outreach-training-with-dol-card": "osha-10-hour-general-industry-outreach-training",
    "l:osha-asbestos-awareness-training-class-iv": "asbestos-awareness-training",
    "l:osha-bloodborne-pathogens-certification-training": "bloodborne-pathogens-training",
    "l:osha-emergency-action-plan-eap-training": "osha-emergency-action-plan-training",
    "l:osha-excavation-trenching-safety-training": "osha-excavation-trenching-and-shoring-safety-training",
    "l:osha-fall-protection-training": "osha-fall-protection-safety-training",
    "l:osha-hand-power-tool-safety-training": "osha-hand-and-power-tools-safety-training-new",
    "l:osha-machine-guarding-training": "osha-machine-guarding-safety-training-new",
    "l:osha-ppe-personal-protective-equipment-training": "osha-personal-protective-equipment-training",
    "l:osha-respiratory-protection-training": "osha-respiratory-protection-safety-training",
    "l:osha-scaffold-safety-training": "scaffolding-safety-training",
    "l:shipping-lithium-batteries-fully-regulated-and-excepted-cells-and-batteries-training": "shipping-lithium-batteries-fully-regulated-and-excepted-cells-and-batteries",
    # From the LMS admin course export (12 Dec 2026): the same course name under another page slug.
    "l:ac-dc-fundamentals": "acdc-fundamentals",
    "l:access-control-physical-security": "access-control--physical-security",
    "l:active-shooter-workplace-violence-response-training-run-hide-fight": "active-shooter--workplace-violence-response-training-run-hide-fight",
    "l:aerospace-chemical-processing-safety-training-chromate-anodizing": "aerospace-chemical-processing-safety-training-chromateanodizing",
    "l:ai-bias-fairness-ethics-awareness-training": "ai-bias-fairness--ethics-awareness-training",
    "l:ai-governance-risk-management-for-compliance-teams": "ai-governance--risk-management-for-compliance-teams",
    "l:ai-in-communication-coordination-workplace-task-training": "ai-in-communication--coordination---workplace-task-training",
    "l:ai-in-customer-client-interaction-workplace-task-training": "ai-in-customer--client-interaction---workplace-task-training",
    "l:ai-in-documentation-reporting-workplace-task-training": "ai-in-documentation--reporting---workplace-task-training",
    "l:ai-in-management-leadership-productivity-workplace-task-training": "ai-in-management--leadership-productivity---workplace-task-training",
    "l:ai-in-operations-workflow-support-workplace-task-training": "ai-in-operations--workflow-support---workplace-task-training",
    "l:ai-in-sales-business-development-workplace-task-training": "ai-in-sales--business-development---workplace-task-training",
    "l:ai-skills-for-tomorrow-s-workforce": "ai-skills-for-tomorrows-workforce",
    "l:automated-storage-retrieval-system-as-rs-safety-training": "automated-storage--retrieval-system-asrs-safety-training",
    "l:autonomous-mobile-robot-amr-agv-safety-training": "autonomous-mobile-robot-amr--agv-safety-training",
    "l:basic-electrical-theory-ohm-s-law-circuit-fundamentals": "basic-electrical-theory-ohms-law--circuit-fundamentals",
    "l:basic-orientation-plus-bop-safelandusa-style-site-safety-orientation": "basic-orientation-plus-bop--safelandusa-style-site-safety-orientation",
    "l:cal-osha-data-privacy-cybersecurity-training": "calosha-data-privacy--cybersecurity-training",
    "l:cal-osha-lockout-tagout-loto-training": "calosha-lockouttagout-loto-safety-training",
    "l:capacity-planning-forecasting": "capacity-planning--forecasting",
    "l:cooling-systems-design-optimization": "cooling-systems-design--optimization",
    "l:disaster-recovery-business-continuity": "disaster-recovery--business-continuity",
    "l:dot-drug-alcohol-program-manager-der-training": "dot-drug--alcohol-program-manager--der-training",
    "l:dot-hazmat-function-specific-training-class-4-flammable-solids-spontaneously-combustible-dangerous-when-wet": "dot-hazmat-function-specific-training-class-4-flammable-solidsspontaneously-combustibledangerous-when-wet",
    "l:dot-hazmat-function-specific-training-class-5-oxidizers-organic-peroxides": "dot-hazmat-function-specific-training-class-5-oxidizers--organic-peroxides",
    "l:dot-hazmat-function-specific-training-class-6-toxic-infectious-substances": "dot-hazmat-function-specific-training-class-6-toxic--infectious-substances",
    "l:electrical-safety-best-practices": "electrical-safety--best-practices",
    "l:emergency-standby-power-systems-fundamentals": "emergencystandby-power-systems-fundamentals",
    "l:energy-efficiency-pue-optimization": "energy-efficiency--pue-optimization",
    "l:epa-clean-air-act-general-duty-chemical-accident-prevention-training": "epa-clean-air-act-general-duty--chemical-accident-prevention-training",
    "l:epa-rcra-dot-combined-hazardous-materials-compliance-training": "epa-rcradot-combined-hazardous-materials-compliance-training",
    "l:epa-underground-storage-tank-ust-operator-training-class-a-b": "epa-underground-storage-tank-ust-operator-training-class-ab",
    "l:fiber-optics-network-cabling": "fiber-optics--network-cabling",
    "l:generator-fundamentals": "generator-fundamentals-training",
    "l:geometric-dimensioning-and-tolerancing-gd-t-fundamentals": "geometric-dimensioning-and-tolerancing-gdt-fundamentals",
    "l:hvac-controls-electronic-ddc-systems": "hvac-controls---electronicddc-systems",
    "l:hvac-controls-pneumatic-systems": "hvac-controls---pneumatic-systems",
    "l:incident-response-troubleshooting": "incident-response--troubleshooting",
    "l:industrial-robot-lockout-tagout-and-cell-entry-training": "industrial-robot-lockouttagout-and-cell-entry-training",
    "l:infectious-substances-shipping-category-a-and-category-b-training": "infectious-substances-shipping---category-a-and-category-b-training",
    "l:infrastructure-commissioning-startup": "infrastructure-commissioning--startup",
    "l:mechanical-systems-equipment-maintenance": "mechanical-systems--equipment-maintenance",
    "l:medical-biohazardous-waste-management-training": "medical--biohazardous-waste-management-training",
    "l:medical-dental-radiography-safety-training-ionizing-radiation-for-healthcare": "medical--dental-radiography-safety-training-ionizing-radiation-for-healthcare",
    "l:monitoring-automation-bms-systems": "monitoring-automation--bms-systems",
    "l:motor-fundamentals-ac-dc-motors": "motor-fundamentals-acdc-motors",
    "l:msha-part-48-subpart-a-underground-new-miner-training-coal-metal-nonmetal": "msha-part-48-subpart-a---underground-new-miner-training-coal--metalnonmetal",
    "l:msha-part-48-subpart-b-surface-miner-training-coal-surface-m-nm": "msha-part-48-subpart-b---surface-miner-training-coal--surface-mnm",
    "l:new-hire-safety-compliance-onboarding-training": "new-hire-safety--compliance-onboarding-training",
    "l:non-ionizing-radiation-laser-safety-training": "non-ionizing-radiation--laser-safety-training",
    "l:oil-gas-confined-space-entry-training-tanks-vessels": "oil--gas-confined-space-entry-training-tanks--vessels",
    "l:oil-gas-lease-operator-safety-training": "oil--gas-lease-operator-safety-training",
    "l:orientation-video-bloodborne-pathogens": "orientation-video--bloodborne-pathogens",
    "l:orientation-video-emergency-action-plan": "orientation-video--emergency-action-plan",
    "l:orientation-video-ergonomics": "orientation-video--ergonomics",
    "l:orientation-video-fire-extinguishers-and-pass": "orientation-video--fire-extinguishers-and-pass",
    "l:orientation-video-forklift-safety": "orientation-video--forklift-safety",
    "l:orientation-video-hazard-communication": "orientation-video--hazard-communication",
    "l:orientation-video-hearing-protection": "orientation-video--hearing-protection",
    "l:orientation-video-personal-protective-equipment-ppe": "orientation-video--personal-protective-equipment-ppe",
    "l:orientation-video-safety-in-confined-spaces": "orientation-video--safety-in-confined-spaces",
    "l:orientation-video-slips-trips-and-falls": "orientation-video--slips-trips-and-falls",
    "l:osha-1910-269-qualified-utility-worker-training": "osha-1910269-qualified-utility-worker-training",
    "l:osha-amputation-prevention-in-poultry-meat-processing-training": "osha-amputation-prevention-in-poultry--meat-processing-training",
    "l:osha-ansi-1-2-dibromo-3-chloropropane-dbcp-exposure-awareness-training": "oshaansi-12-dibromo-3-chloropropane-dbcp-exposure-awareness-training",
    "l:osha-ansi-1-3-butadiene-exposure-awareness-training": "oshaansi-13-butadiene-exposure-awareness-training",
    "l:osha-ansi-4-4-methylenebis-2-chloroaniline-mboca-exposure-awareness-training": "oshaansi-44-methylenebis2-chloroaniline-mboca-exposure-awareness-training",
    "l:osha-ansi-4-4-methylenedianiline-mda-exposure-awareness-training": "oshaansi-44-methylenedianiline-mda-exposure-awareness-training",
    "l:osha-ansi-acrylonitrile-exposure-awareness-training": "oshaansi-acrylonitrile-exposure-awareness-training",
    "l:osha-ansi-arsenic-inorganic-exposure-awareness-training": "oshaansi-arsenic-inorganic-exposure-awareness-training",
    "l:osha-ansi-beryllium-exposure-awareness-training": "oshaansi-beryllium-exposure-awareness-training",
    "l:osha-ansi-coke-oven-emissions-exposure-awareness-training": "oshaansi-coke-oven-emissions-exposure-awareness-training",
    "l:osha-ansi-cotton-dust-exposure-awareness-training": "oshaansi-cotton-dust-exposure-awareness-training",
    "l:osha-ansi-diacetyl-flavorings-related-lung-disease-exposure-awareness-training": "oshaansi-diacetyl-flavorings-related-lung-disease-exposure-awareness-training",
    "l:osha-ansi-ethylene-glycol-exposure-awareness-training": "oshaansi-ethylene-glycol-exposure-awareness-training",
    "l:osha-ansi-ethylene-oxide-exposure-awareness-training": "oshaansi-ethylene-oxide-exposure-awareness-training",
    "l:osha-ansi-formaldehyde-exposure-awareness-training": "oshaansi-formaldehyde-exposure-awareness-training",
    "l:osha-ansi-hydrogen-cyanide-exposure-awareness-training": "oshaansi-hydrogen-cyanide-exposure-awareness-training",
    "l:osha-ansi-isocyanates-mdi-tdi-exposure-awareness-training": "oshaansi-isocyanates-mditdi-exposure-awareness-training",
    "l:osha-ansi-manganese-and-manganese-compounds-exposure-awareness-training": "oshaansi-manganese-and-manganese-compounds-exposure-awareness-training",
    "l:osha-ansi-methylene-chloride-exposure-awareness-training": "oshaansi-methylene-chloride-exposure-awareness-training",
    "l:osha-ansi-nitrogen-dioxide-nitrous-fumes-exposure-awareness-training": "oshaansi-nitrogen-dioxide--nitrous-fumes-exposure-awareness-training",
    "l:osha-ansi-perchloroethylene-perc-exposure-awareness-training": "oshaansi-perchloroethylene-perc-exposure-awareness-training",
    "l:osha-ansi-styrene-exposure-awareness-training": "oshaansi-styrene-exposure-awareness-training",
    "l:osha-ansi-toluene-exposure-awareness-training": "oshaansi-toluene-exposure-awareness-training",
    "l:osha-ansi-trichloroethylene-tce-exposure-awareness-training": "oshaansi-trichloroethylene-tce-exposure-awareness-training",
    "l:osha-ansi-vinyl-chloride-exposure-awareness-training": "oshaansi-vinyl-chloride-exposure-awareness-training",
    "l:osha-whistleblower-and-anti-retaliation-rights-training-section-11-c": "osha-whistleblower-and-anti-retaliation-rights-training-section-11c",
    "l:piping-and-instrumentation-diagram-p-id-reading": "piping-and-instrumentation-diagram-pid-reading",
    "l:plant-wide-lockout-tagout-program-management-training": "plant-wide-lockouttagout-program-management-training",
    "l:plc-programming-intermediate-advanced": "plc-programming---intermediateadvanced",
    "l:process-hazard-analysis-pha-training-for-oil-gas-facilities": "process-hazard-analysis-pha-training-for-oil--gas-facilities",
    "l:radioactive-materials-handling-emergency-response-training": "radioactive-materials-handling--emergency-response-training",
    "l:responsible-ai-use-for-managers-leadership": "responsible-ai-use-for-managers--leadership",
    "l:rf-exposure-awareness-for-tower-antenna-work": "rf-exposure-awareness-for-tower--antenna-work",
    "l:security-compliance-for-data-centers": "security--compliance-for-data-centers",
    "l:severe-weather-preparedness-tornado-hurricane-and-earthquake-training": "severe-weather-preparedness---tornado-hurricane-and-earthquake-training",
    "l:ship-s-machinery-and-piping-systems-safety-training": "ships-machinery-and-piping-systems-safety-training",
    "l:shipyard-fall-protection-training-scaffolds-ladders-working-surfaces": "shipyard-fall-protection-training-scaffolds-ladders--working-surfaces",
    "l:shipyard-surface-preparation-and-preservation-coatings-blasting-safety-training": "shipyard-surface-preparation-and-preservation-coatingsblasting-safety-training",
    "l:surface-metal-nonmetal-mine-safety-training": "surface-metalnonmetal-mine-safety-training",
    "l:underground-coal-mine-safety-training-roof-control-ventilation": "underground-coal-mine-safety-training-roof-control--ventilation",
    "l:underground-metal-nonmetal-mine-safety-training": "underground-metalnonmetal-mine-safety-training",
    "l:warehouse-automation-robotics-pedestrian-safety-training": "warehouse-automation--robotics-pedestrian-safety-training",
    "l:wind-turbine-confined-space-nacelle-tower-entry-training": "wind-turbine-confined-space-nacelletower-entry-training",
    # Renamed in the course catalogue: its "Original Title" column (Master Course List, Dec 2026) names
    # the LMS course exactly, at the same list price.
    "l:defensive-driving-safety-training": "osha-driving-safety-training",
    "l:dot-hazmat-general-awareness-training-49-cfr-172-704": "dot-hazmat-transportation-general-awareness-training",
    "l:eldt-class-a-cdl-theory-training-fmcsa": "cdl-entry-level-driver-training-eldt-class-a",
    "l:eldt-class-b-cdl-theory-training-fmcsa": "cdl-entry-level-driver-training-eldt-class-b-new",
    "l:eldt-class-b-to-class-a-upgrade-training-fmcsa": "cdl-eldt-class-b-to-class-a-upgrade-new",
    "l:eldt-hazmat-h-endorsement-training": "cdl-entry-level-driver-training-eldt-hazmat-h-endorsement",
    "l:eldt-hazmat-tanker-x-endorsement-training": "cdl-entry-level-driver-training-eldt-hazmat-and-tank-vehicle-x-endorsement",
    "l:eldt-passenger-p-endorsement-training": "cdl-entry-level-driver-training-eldt-passenger-p-endorsement",
    "l:eldt-school-bus-s-endorsement-training": "cdl-entry-level-driver-training-eldt-school-bus-s-endorsement",
    "l:eldt-tanker-n-endorsement-training": "cdl-entry-level-driver-training-eldt-tanker-n-endorsement",
    "l:fema-ics-100-introduction-to-incident-command-system": "introduction-to-the-incident-command-system-ics-100-training",
    "l:fema-ics-200-basic-incident-command-system": "basic-incident-command-system-for-initial-response-ics-200-training",
    "l:osha-24-hour-hazwoper-training-for-tsdf-operations": "24-hour-hazwoper-tsd-operations-p",
    "l:osha-30-hour-construction-industry-outreach-training-with-dol-card": "osha-30-hour-construction-industry-outreach-training",
    "l:osha-8-hour-hazwoper-refresher-with-ammonia-safety": "osha-8-hour-hazwoper-and-safe-ammonia-handling-refresher-training",
    "l:osha-aerial-lift-scissor-lift-certification-training": "aerialscissor-lift-training",
    "l:osha-back-safety-safe-lifting-training": "back-safety-and-injury-prevention-training",
    "l:osha-confined-space-competent-person-training": "osha-competent-person-for-confined-spaces-training",
    "l:osha-confined-space-training": "confined-space-awareness-training-for-construction-industry",
    "l:osha-excavation-competent-person-training": "competent-person-for-excavation-trenching-and-shoring",
    "l:osha-fall-protection-competent-person-training": "osha-competent-person-for-fall-protection-training-new",
    "l:osha-fire-safety-fire-extinguisher-training": "fire-safety-training",
    "l:osha-forklift-certification-training": "forklift-safety-training",
    "l:osha-gfci-ground-fault-protection-training": "osha-ground-fault-protection-gfci-safety-training-nfpa-70e-2024",
    "l:osha-pallet-jack-safety-training-manual-electric": "osha-pallet-jack-safety-training",
    "l:osha-respirable-crystalline-silica-awareness-training": "osha-silica-awareness-online-training",
    "l:osha-rigging-competent-person-training": "osha-competent-person-for-basic-rigging-and-inspection-training",
    "l:osha-scaffold-competent-person-training": "osha-scaffolding-erection-and-inspection-training-for-competent-person",
    "l:osha-scaffold-qualified-person-training": "osha-qualified-person-for-scaffolding-safety-training",
    "l:osha-silica-competent-person-training": "osha-competent-person-for-silica-training-new",
    "l:osha-suspended-scaffold-competent-person-training": "osha-competent-person-for-swing-stage-suspended-scaffold-training",
    "l:osha-workplace-ergonomics-training": "ergonomics-safety-training",
    # The 2027 editions replace the catalogue's 2024 ones (owner's decision, 23 Dec 2026).
    "l:nfpa-70e-arc-flash-safety-training-2024-edition": "arc-flash-safety-training-nfpa-70e",
    "l:osha-electrical-safety-training-nfpa-70e-2024": "electrical-safety-training-nfpa-70e",
    # LMS pages renamed in Dec 2026 (same course ids).
    "l:generator-operations-maintenance": "generator-operations-and-maintenance",
    "l:power-systems-electrical-fundamentals": "power-systems-electrical-fundamentals",
}
# An LMS list price below this is a placeholder (several courses show $1.00): not linked, not sold.
MIN_PRICE = 5.0
LMS_KEYS = ("lms_id", "lms_name", "lms_sku", "lms_url", "lms_price")


def get(url):
    for attempt in range(4):
        r = subprocess.run(["curl", "-sL", "-m", "40", "-A", "curl/8.4", url], capture_output=True)
        body = r.stdout.decode("utf-8", "replace")
        time.sleep(1.0)
        if r.returncode == 0 and ('"wp_course_id"' in body or "<urlset" in body):
            return body
        if r.returncode == 0 and len(body) > 5000:
            return None  # a real page without a course record
        time.sleep(5 * (attempt + 1))
    return None


def course_record(page):
    i = page.find('"wp_course_id"')
    st = page.rfind('{"id"', 0, i)
    end = page.find("};", i)
    return json.loads(page[st:end + 1])


def bulk_table(page):
    """[[min, max, per_seat], ...] from the page's "Bulk Buying" box."""
    m = page.find("Bulk Buying")
    if m < 0:
        return []
    text = html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", page[m:m + 4000])))
    out, seen = [], set()
    for lo, hi, price in re.findall(r"(\d+)\s*-\s*(\d+)\s*\$([\d,]+\.\d\d)", text):
        if (lo, hi) in seen:  # the box repeats for mobile
            break
        seen.add((lo, hi))
        out.append([int(lo), int(hi), float(price.replace(",", ""))])
    return out


def name_key(s):
    return re.sub(r"[^a-z0-9]", "", html.unescape(s).lower().replace("&", "and"))


def course_hours(record):
    """Course length from the record's "hours", or None. The LMS keeps micro-modules in minutes and leaves
    some courses at 0, so a value counts only when it agrees with the course's CEUs (0.1 per hour)."""
    if "micro-module" in (record.get("name") or "").lower().replace(" ", "-"):
        return None
    try:
        hours, ceu = float(record.get("hours") or 0), float(record.get("course_ceu") or 0)
    except ValueError:
        return None
    return hours if hours > 0 and abs(ceu * 10 - hours) < 0.06 else None


NUMBER_WORDS = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight", 10: "ten"}


def retime(x, hours):
    """Set a course's length, and correct the old length where its own text states it."""
    old = x.get("duration_hours")
    hours = int(hours) if hours == int(hours) else hours
    if old == hours:
        return False
    x["duration_hours"] = hours
    if not old:
        return True

    def swap(m):
        unit = m.group(4)
        if m.group(3).strip():  # "a 4-hour course" stays singular
            unit = re.sub("s$", "", unit)
        else:
            unit = re.sub("s$", "", unit) + ("" if hours == 1 else "s")
        article = m.group(1) or ""
        if article and not m.group(2):
            article = ("An " if article[0] == "A" else "an ") if hours in (8, 11, 18) else ("A " if article[0] == "A" else "a ")
        return article + (m.group(2) or "") + "%g" % hours + m.group(3) + unit
    # Not the yearly refresher a rule asks for ("annual 8-hour refresher").
    pattern = re.compile(r"\b([Aa]n? )?(core, |suggested )?(?<![\d.])(?<!annual )(?:%s)([\s\-\u2010-\u2015\u00a0]*)(hours?|hrs?)\b(?! (?:annual )?refresher)" % "|".join(filter(None, (re.escape("%g" % old), NUMBER_WORDS.get(old)))))
    for t in x.get("tabs") or []:
        t["html"] = pattern.sub(swap, t["html"])
    for k in ("description_html", "seo_description"):
        if x.get(k):
            x[k] = pattern.sub(swap, x[k])
    return True


def read_course(slug, today):
    page = get(LMS + "/online-courses/" + slug)
    if not page:
        return None
    c = course_record(page)
    base = float(c.get("price") or 0)
    bulk = bulk_table(page)
    if not base:
        return None
    price = {"base": base, "bulk": [[1, 1, base]] + bulk, "checked": today}
    if not bulk:  # no "Bulk Buying" box: the LMS sells it at list price for any seat count
        price["bulk"] = [[1, 1000, base]]
        price["flat"] = True
    return {"slug": slug, "id": int(c["id"]), "name": html.unescape(c.get("name") or "").strip(), "sku": c.get("sku") or "",
            "price": price, "hours": course_hours(c)}


def library_slugs(cat):
    out = set()
    for x in cat["library"]:
        out.add(x["handle"])
        if x["handle"].startswith("cal-osha-"):
            out.add(x["handle"].replace("cal-osha-", "calosha-", 1))
    return out


def main():
    with open(CATALOG, encoding="utf-8") as f:
        cat = json.load(f)
    today = datetime.date.today().isoformat()

    if "--cached" in sys.argv:
        with open(INDEX, encoding="utf-8") as f:
            saved = json.load(f)
        courses, unreadable = saved["courses"], saved["unreadable"]
        if "--retry" in sys.argv:  # read the pages that failed last time again (the LMS sometimes throttles)
            unreadable = []
        todo = sorted((set(LINKS.values()) | (library_slugs(cat) if "--library" in sys.argv else set()))
                      - set(courses) - set(unreadable))
        for n, slug in enumerate(todo, 1):
            c = read_course(slug, today)
            if c:
                courses[slug] = c
            else:
                unreadable.append(slug)
            if n % 25 == 0:
                print("read %d/%d LMS pages, %d courses" % (n, len(todo), len(courses)), flush=True)
    else:
        sitemap = get(LMS + "/sitemap.xml") or ""
        slugs = set(re.findall(r"<loc>https://hazwoper-osha\.com/online-courses/([^<]+)</loc>", sitemap))
        slugs |= {p["hazwoper_url"].rstrip("/").rsplit("/", 1)[-1] for p in cat["products"] if p.get("hazwoper_url")}
        slugs |= set(LINKS.values())
        # Most course-library courses are in the LMS under their own handle but not in its
        # sitemap, so try each one (and the Cal/OSHA "calosha-" spelling); a missing page is a 404.
        slugs |= library_slugs(cat)
        courses, unreadable = {}, []
        for n, slug in enumerate(sorted(slugs), 1):
            c = read_course(slug, today)
            if c:
                courses[slug] = c
            else:
                unreadable.append(slug)
            if n % 25 == 0:
                print("read %d/%d LMS pages" % (n, len(slugs)), flush=True)
    with open(INDEX, "w", encoding="utf-8") as f:
        json.dump({"courses": courses, "unreadable": sorted(unreadable)}, f, ensure_ascii=False, indent=1)
    by_id = {}
    for c in courses.values():
        by_id.setdefault(c["id"], c)
    by_name = {}
    for c in courses.values():
        by_name.setdefault(name_key(c["name"]), c)

    def link(item, c):
        for k in LMS_KEYS:
            item.pop(k, None)
        if c:
            item.update({"lms_id": c["id"], "lms_name": c["name"], "lms_sku": c["sku"],
                         "lms_url": LMS + "/online-courses/" + c["slug"], "lms_price": c["price"]})
            if c.get("hours"):
                retime(item, c["hours"])

    report = {"products": [0, []], "library": [0, []]}
    near, placeholder = [], []
    for kind, items in (("p", cat["products"]), ("l", cat["library"])):
        for x in items:
            key = kind + ":" + x["handle"]
            c = None
            if key in LINKS:
                c = courses.get(LINKS[key])
            if not c:  # the same page slug beats Shopify's link, which sent Cal/OSHA Spill to the OSHA course
                c = courses.get(x["handle"]) or courses.get(x["handle"].replace("cal-osha-", "calosha-", 1))
            if not c and kind == "p" and x.get("lms_id") and x.get("hazwoper_url"):
                found = courses.get(x["hazwoper_url"].rstrip("/").rsplit("/", 1)[-1])
                c = found if found and found["id"] == int(x["lms_id"]) else None
            if not c:
                c = by_name.get(name_key(x["title"]))
            if c and c["price"]["base"] < MIN_PRICE:
                placeholder.append((key, c["name"], c["id"], c["price"]["base"]))
                c = None
            link(x, c)
            bucket = report["products" if kind == "p" else "library"]
            if c:
                bucket[0] += 1
            else:
                bucket[1].append(x["handle"])
                m = difflib.get_close_matches(name_key(x["title"]), list(by_name), n=1, cutoff=0.8)
                if m:
                    near.append((key, x["title"], by_name[m[0]]["name"], by_name[m[0]]["slug"]))

    with open(CATALOG, "w", encoding="utf-8") as f:
        json.dump(cat, f, ensure_ascii=False, indent=1)
    print("\nLMS course pages read: %d (unreadable: %s)" % (len(courses), unreadable))
    print("products linked %d, not in the LMS (hidden): %s" % (report["products"][0], report["products"][1]))
    print("library linked %d, not in the LMS (hidden): %d" % (report["library"][0], len(report["library"][1])))
    print("\nplaceholder LMS prices (under $%.2f), NOT linked:" % MIN_PRICE)
    for key, name, cid, base in placeholder:
        print("  %s | LMS %d %s | $%.2f" % (key, cid, name, base))
    print("\nnear-miss names, NOT linked (add to LINKS only if they are the same course):")
    for key, mine, theirs, slug in near:
        print("  %s | %s | LMS: %s (%s)" % (key, mine, theirs, slug))


if __name__ == "__main__":
    main()
