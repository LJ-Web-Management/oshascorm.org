#!/usr/bin/env python3
"""Write IMAGE_PROMPTS.md: one photorealistic image prompt for every image the site needs.

    python3 scripts/image_prompts.py

Covers every published course (library courses and products, the ones build.py publishes),
collection banners, the home page, regulation hubs, resource guides and the simple pages.
Each course prompt is built from its title (topic rules below, first match wins) and falls back
to its category, then to a generic workplace-safety scene. Re-run after catalog changes.
"""
import collections
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CAT = json.load(open(os.path.join(HERE, "catalog.json"), encoding="utf-8"))
IMAGES = json.load(open(os.path.join(HERE, "images.json"), encoding="utf-8"))
OUT = os.path.join(ROOT, "IMAGE_PROMPTS.md")

STYLE = ("Photorealistic editorial photograph, natural light, shot on a full-frame camera with a 35mm lens, "
         "shallow depth of field, true-to-life colors. Adults of varied ages, genders and backgrounds wearing PPE "
         "that is correct for the task and fits properly. No text, captions, logos, brand names or readable signage; "
         "no watermarks; hands and faces anatomically correct.")

# (title regex, scene). Order matters: specific topics before broad ones.
TOPICS = [
    (r"spanish|espa", "a bilingual safety trainer leading a hands-on session for a construction crew beside a site trailer, workers in hard hats and hi-vis vests"),
    (r"food safety manager|food handler|servsafe", "a kitchen manager in a chef coat checking food temperatures with a probe thermometer in a commercial kitchen"),
    (r"warehouse automation|amr\b|autonomous mobile", "a warehouse associate in a hi-vis vest stepping aside at a marked crossing as an autonomous mobile robot carries totes"),
    (r"underground construction|tunnel|caisson|cofferdam", "tunnel workers in hard hats with cap lamps and hi-vis gear inside a lit underground construction tunnel"),
    (r"slow[- ]moving vehicle|farm equipment road", "a tractor with a slow-moving-vehicle emblem and flashing lights driving on the shoulder of a rural road"),
    (r"logging|forestry|chainsaw|felling", "a logger in a hard hat with face screen, chaps and hearing protection operating a chainsaw in a forest"),
    (r"directional boring|trenchless|horizontal directional", "a horizontal directional drilling rig crew in hard hats and hi-vis vests at a roadside utility job"),
    (r"mobile platform|motorized platform", "a worker in a harness on a motorized mobile work platform in a large warehouse"),
    (r"barricade|signs, signals", "a construction worker placing barricades and warning signs around a work area on a city street"),
    (r"train[- ]the[- ]trainer|instructor", "a safety instructor presenting at the front of a modern training room to attentive workers, a hard hat and PPE laid out on the table as teaching props"),
    (r"incident command|ics[- ]?\d|nims|emergency operations center|\beoc\b", "an incident command post at an emergency scene, responders in colored command vests reviewing a map board and radios beside a command vehicle"),
    (r"40[- ]hour hazwoper|24[- ]hour hazwoper|hazwoper", "a hazardous waste site cleanup crew in chemical-resistant suits, respirators and gloves working near labeled drums, a decontamination line in the background"),
    (r"first responder|awareness level", "an emergency responder in turnout gear at a perimeter line, observing a leaking drum from a safe distance with binoculars"),
    (r"tsd|rcra|hazardous waste|waste generator|manifest|dtsc", "an environmental technician in safety glasses and nitrile gloves checking labels on sealed hazardous waste drums in a secondary-containment storage area"),
    (r"lithium", "a shipping clerk in safety glasses packing lithium batteries into UN-specification packaging at a clean shipping bench"),
    (r"iata|air cargo|air transport|by air|icao", "a cargo handler inspecting a packaged dangerous-goods shipment on an air cargo dolly beside an aircraft loading area"),
    (r"imdg|vessel|\bimo\b", "a dock worker in a hard hat and hi-vis vest checking placards on a shipping container at a port terminal, cranes in the background"),
    (r"\brail", "a rail yard worker in hi-vis gear inspecting a placarded tank car, railroad tracks stretching into the distance"),
    (r"placard|marking|label", "a hazmat employee applying hazard labels to packages at a shipping dock, packages stacked on a pallet"),
    (r"shipping paper|hazmat table|packaging|shipper", "a hazmat shipper at a warehouse desk preparing shipping papers next to packaged goods on a pallet"),
    (r"security awareness|security plan", "a facility security officer checking a driver's credentials at a gated hazmat loading area"),
    (r"hazmat|\bdot\b|49 cfr|hazardous materials", "a hazmat-trained employee in hi-vis vest inspecting a placarded tanker truck at a loading dock"),
    (r"eldt|cdl|truck|tractor[- ]trailer|driver qualification|hours of service|fmcsa|over[- ]the[- ]road|motor carrier", "a commercial truck driver performing a pre-trip inspection of a tractor-trailer at a truck yard at golden hour"),
    (r"school bus", "a school bus driver doing a pre-trip walk-around of a yellow school bus in a depot lot"),
    (r"forklift|powered industrial truck|pallet jack|reach truck|order picker", "a forklift operator in a hi-vis vest and seatbelt moving a pallet in a bright warehouse aisle, a spotter nearby"),
    (r"aerial|scissor|boom lift|mewp", "a worker in a full-body harness on a scissor lift installing fixtures in a high-ceiling facility"),
    (r"crane|rigging|rigger|signal person|hoist|sling", "a rigger in a hard hat and gloves attaching a sling to a steel load while a crane operator watches, construction site background"),
    (r"excavat|trench|shoring", "workers in hard hats inside a shored trench with a trench box, a competent person inspecting from the edge"),
    (r"confined space|permit[- ]required", "an entrant in a harness descending into a manhole with a tripod and retrieval winch, an attendant monitoring a gas detector"),
    (r"scaffold", "workers in harnesses erecting a tube-and-coupler scaffold on a building facade under a clear sky"),
    (r"swing stage|suspended", "a worker in a harness on a suspended swing-stage platform against a glass high-rise facade"),
    (r"ladder|stair", "a worker climbing an extension ladder with three points of contact, the ladder secured at the top, on a residential job site"),
    (r"fall protection|harness|guardrail|roof", "a roofer in a full-body harness tied off to an anchor point on a pitched roof, guardrails along the edge"),
    (r"steel erection|ironwork", "ironworkers in harnesses connecting steel beams high on a building frame, crane hook in view"),
    (r"arc flash|nfpa 70e|electrical safety|electrically safe|qualified electrical", "an electrician in an arc-rated face shield, hood and gloves testing a switchgear panel with a voltage tester"),
    (r"lockout|tagout|loto|hazardous energy", "a maintenance technician applying a red lockout padlock and tag to a machine disconnect switch"),
    (r"gfci|ground[- ]fault|temporary power", "an electrician testing a GFCI-protected temporary power box at a construction site"),
    (r"electric|wiring|circuit|motor control|ac[- /]dc|\bnec\b|power distribution|transformer|switchgear", "an electrician in safety glasses working on a neatly wired industrial control panel with insulated tools"),
    (r"data center|\bups\b|dcim|pue|white space|raised floor|cooling tower|commissioning|capacity planning|network cabling|fiber", "a data center technician in a lanyard badge working between rows of server racks under cool LED light"),
    (r"generator|standby power", "a technician inspecting a large standby diesel generator in a clean mechanical room"),
    (r"battery|thermal runaway|\bbess\b", "a technician in safety glasses inspecting a battery energy storage rack in a climate-controlled room"),
    (r"hvac|refrigerant|epa 608|air handler|ductwork|heat pump", "an HVAC technician connecting gauges to a rooftop unit on a commercial building"),
    (r"chiller|central plant", "a facilities engineer checking gauges on a large chiller in a central plant mechanical room"),
    (r"boiler|steam", "a boiler operator in safety glasses checking pressure gauges on an industrial boiler"),
    (r"ammonia", "a refrigeration technician in a full-face respirator inspecting ammonia piping and valves in an industrial engine room"),
    (r"propane|lpg|liquefied petroleum", "a technician in gloves and safety glasses connecting a propane cylinder at a secure cylinder storage cage"),
    (r"plumb|backflow|piping", "a plumber in safety glasses fitting copper pipe in a commercial mechanical room"),
    (r"instrument|calibrat|plc|scada|control loop|automation", "an instrumentation technician calibrating a pressure transmitter beside an industrial control cabinet"),
    (r"blueprint|print reading|schematic|drawing", "a tradesperson in a hard hat reviewing a printed blueprint spread on a job site table"),
    (r"ground support|\bgse\b|airport", "a ramp agent in hi-vis gear and ear protection driving a baggage tug beside a parked airliner on an airport apron"),
    (r"autoclave|steriliz", "a sterile processing technician in gloves and a gown loading instrument trays into a hospital autoclave"),
    (r"tuberculosis|\btb\b|airborne infection", "a nurse fitting an N95 respirator outside a negative-pressure isolation room in a hospital"),
    (r"anesthetic gas", "an operating-room nurse checking an anesthesia machine's scavenging hose in a surgical suite"),
    (r"as/rs|storage (&|and) retrieval|conveyor|\bvrc\b|vertical reciprocating", "a distribution center technician in a hi-vis vest checking an emergency stop on an automated conveyor line"),
    (r"bearing|lubrica|belt|pulley|chain drive|gearbox|coupling|pump|valve|compressed air|mechanical", "a millwright in safety glasses and gloves servicing a pump and motor coupling on a plant floor, tools laid out on a mat"),
    (r"cyber|data privacy|phishing|information security", "an office employee at a laptop with a cybersecurity training module on screen (generic interface, no readable text), badge on lanyard"),
    (r"whistleblower|retaliation|worker rights", "a worker in a hi-vis vest talking privately with an HR representative in a small office"),
    (r"iipp|injury and illness prevention|incident reporting|general industry safety|supervisor safety", "a supervisor in a hi-vis vest leading a morning safety huddle with a team on a plant floor"),
    (r"robot|cobot", "an engineer in safety glasses programming an industrial robot arm inside a fenced robotic cell"),
    (r"machine guard|machine safety|press brake|lathe|milling", "an operator in safety glasses running a machine with fixed guards and an emergency stop in reach, factory floor"),
    (r"hand and power|power tool|hand tool|grinder|\bsaw\b", "a carpenter in safety glasses and hearing protection using a circular saw with its guard in place on sawhorses"),
    (r"weld|cutting|brazing|hot work", "a welder in a welding helmet and leather gloves welding steel, sparks contained by a fire-resistant curtain, a fire watch with an extinguisher nearby"),
    (r"respirat|fit test|scba|air[- ]purifying", "a worker being fit-tested for a half-face respirator by a safety technician in a clinic-style room"),
    (r"hearing|noise", "a factory worker inserting earplugs, earmuffs around the neck, beside loud stamping machinery"),
    (r"eye and face|eye protection|face shield", "a worker putting on safety goggles and a face shield before grinding at a workbench"),
    (r"ppe|personal protective", "a worker putting on PPE in a locker room: hard hat, safety glasses, hi-vis vest and gloves laid out on a bench"),
    (r"silica", "a construction worker cutting concrete with a wet-cutting saw and wearing a respirator, water suppressing the dust"),
    (r"asbestos", "an abatement worker in a disposable coverall and full-face respirator inside a plastic-sheeted containment area"),
    (r"\blead\b|lead awareness|lead safe", "a renovation worker in a respirator and coverall misting a painted surface inside a plastic-sheeted work area"),
    (r"mold", "a remediation technician in a respirator and coverall inspecting a water-damaged wall with a moisture meter"),
    (r"hydrogen sulfide|h2s", "an oilfield worker with a personal H2S monitor clipped to their collar, wind sock and well site behind him"),
    (r"benzene|cadmium|chromium|vinyl chloride|toluene|xylene|formaldehyde|ethylene oxide|methylene|acrylonitrile|arsenic|beryllium|mercury|hydrogen cyanide|chlorine|ozone|phosgene|carbon monoxide|naphthalene|sulfur dioxide|isocyanate|exposure awareness", "an industrial hygienist in safety glasses calibrating an air monitoring pump on a worker's collar in a chemical plant"),
    (r"air monitoring|gas detect|gas tester", "a worker holding a four-gas detector at the entrance of a process area, reading the display"),
    (r"hazcom|hazard communication|ghs|sds|safety data sheet|chemical handling|chemical inventory|chemical safety", "a worker in safety glasses and nitrile gloves reading a safety data sheet next to labeled chemical containers on a shelf"),
    (r"flammable|combustible", "a worker placing solvent cans into a yellow flammable-storage cabinet in a maintenance shop"),
    (r"combustible dust", "a plant worker inspecting a dust collector system in a woodworking facility"),
    (r"compressed gas|cylinder", "a worker securing compressed gas cylinders upright with chains in a ventilated storage area"),
    (r"spill|spcc|swppp|stormwater|qsp|qsd", "an environmental technician deploying a spill boom and absorbent pads around a storm drain at an industrial yard"),
    (r"\bepa\b|environmental|clean air|clean water|air permit|\btri\b", "an environmental compliance specialist taking a water sample at an industrial outfall with a clipboard"),
    (r"radiation|radiolog|x-ray|nuclear|laser|\brf\b|non-ionizing|\bnorm\b|radon|dosimet", "a radiation safety technician holding a survey meter and wearing a dosimeter badge in a controlled-area corridor"),
    (r"bloodborne|bbp|infection|biohazard|sharps|medical waste", "a healthcare worker in gloves placing a used syringe into a sharps container in a clinic room"),
    (r"hipaa|medicaid|medicare|healthcare compliance|patient privacy", "a medical office administrator reviewing patient records on a computer at a clinic front desk"),
    (r"nursing|senior living|long-term care|caregiver|resident|safe patient handling", "a caregiver using a mechanical patient lift to safely transfer a resident in a senior living room"),
    (r"physical therap|occupational therap|\baide\b", "a therapy aide helping a patient with a gait exercise in a bright rehabilitation gym"),
    (r"laborator|lab safety|fume hood|biosafety", "a lab technician in a lab coat, goggles and gloves working inside a chemical fume hood"),
    (r"first aid|cpr|aed", "a coworker kneeling to perform CPR on a training manikin while another opens an AED, office break room"),
    (r"fire extinguish|incipient|\bpass\b", "an employee using a fire extinguisher on a controlled training fire in an outdoor parking area, instructor beside them"),
    (r"fire|evacuation|emergency action|\beap\b|shelter[- ]in[- ]place|accounting for personnel", "employees calmly evacuating an office building to an assembly point, a floor warden with a clipboard counting heads"),
    (r"active shooter|workplace violence|run hide fight", "a corporate security trainer leading employees through an emergency response drill in an office corridor"),
    (r"heat illness|heat stress|indoor heat", "an outdoor worker (construction or agricultural, matching the course) drinking water in a shaded rest area on a hot sunny day, a water cooler nearby"),
    (r"cold stress|winter", "a construction worker in insulated layers and a hard hat working outdoors on a snowy job site"),
    (r"wildfire smoke", "an outdoor worker putting on an N95 respirator under a hazy orange sky"),
    (r"slip|trip|walking[- ]working|housekeeping", "a custodian placing a wet-floor sign beside a freshly mopped hallway"),
    (r"ergonom|back safety|lifting|musculoskeletal|office ergonomics", "a warehouse worker lifting a box with a straight back and bent knees, a coworker pushing a cart nearby"),
    (r"warehouse|distribution|loading dock|dock safety|material handling", "warehouse associates in hi-vis vests working at a loading dock with a trailer backed in and wheel chocks set"),
    (r"driving|fleet|distracted|defensive|vehicle", "a fleet driver adjusting mirrors in a company pickup truck before a shift, parking lot at dawn"),
    (r"traffic control|flagger|work ?zone", "a flagger in a hi-vis vest and hard hat holding a stop/slow paddle at a road work zone with cones"),
    (r"msha|miner|\bmine\b|mining|quarry|aggregate|part 46|part 48", "miners in hard hats with cap lamps and hi-vis gear beside heavy haul equipment in an open-pit quarry"),
    (r"shipyard|maritime|longshore|marine terminal|vessel|dock\b", "shipyard workers in hard hats and harnesses working on the hull of a ship in dry dock"),
    (r"diving|diver", "a commercial diver in a helmet and dry suit preparing to enter the water from a work barge"),
    (r"aviation|aerospace|aircraft|cleanroom|composite|anodiz", "aerospace technicians in clean garments and safety glasses assembling an aircraft fuselage section in a hangar"),
    (r"\bwind\b|turbine", "a wind technician in a harness climbing inside a wind turbine tower"),
    (r"solar|photovoltaic|\bpv\b", "solar installers in harnesses mounting panels on a commercial rooftop"),
    (r"utility|line[- ]clearance|tree trim|lineman|lineworker|overhead line|substation", "utility workers in a bucket truck trimming trees near overhead power lines, crew below in hard hats"),
    (r"tower|telecom", "a tower climber in a harness tied off high on a telecommunications tower under a blue sky"),
    (r"\boil\b|gas well|drilling|refinery|pipeline|petroleum|wellsite|offshore", "oil and gas workers in flame-resistant coveralls and hard hats on a drilling rig floor"),
    (r"process safety|\bpsm\b|management of change|hazop|\bpha\b", "process engineers in hard hats reviewing piping and instrumentation at a chemical plant"),
    (r"food|beverage|meat|poultry|dairy|bakery|haccp|gmp|sanitation|cosmetic", "food processing workers in hairnets, white coats and gloves on a stainless-steel production line"),
    (r"agricultur|farm|tractor|grain|pesticide|livestock|harvest", "a farmer operating a tractor with a rollover protective structure on a field at sunrise"),
    (r"correctional|jail|prison|detention", "correctional officers in uniform conducting a safety walk-through in a detention facility corridor"),
    (r"em 385|usace|military|government contractor|\bdod\b|army corps", "workers in hard hats and hi-vis vests at a federal construction project, a site safety officer reviewing a plan with them"),
    (r"artificial intelligence|\bai\b|machine learning|chatgpt|prompt|generative", "a diverse team in a modern office reviewing an AI analytics dashboard on a large monitor"),
    (r"harass|discrimination|diversity|inclusion|ethics|\bhr\b|employment|fmla|\bada\b|wage|interview|onboarding|manager|supervisor skills|leadership|communication|conflict", "colleagues in a bright conference room in a professional training discussion, facilitator at a whiteboard"),
    (r"mental health|wellbeing|well-being|stress|fatigue|sleep|substance|drug|alcohol|wellness|suicide", "a supportive one-on-one conversation between a supervisor and an employee in a quiet break room"),
    (r"human trafficking", "a truck driver at a truck stop at dusk talking on a phone, observant and alert, truck in background"),
    (r"pandemic|covid|respiratory illness|influenza", "employees in a workplace sanitizing shared surfaces and keeping distance in a break area"),
    (r"inspection|osha 300|recordkeeping|incident investigation|root cause|job hazard|\bjha\b|\bjsa\b|audit|stop work|safety committee|safety program|safety management|behavior-based", "a safety manager with a tablet walking a factory floor with a supervisor, pointing out a hazard"),
    (r"osha 10|osha 30|outreach|dol card", "a mixed group of construction and industrial workers in a training room, hard hats on the tables, an instructor presenting"),
    (r"construction|focus four|struck[- ]by|caught[- ]in|demolition|concrete|masonry|roofing|paving", "a construction crew in hard hats and hi-vis vests working on a building site with a crane in the background"),
    (r"facility|building maintenance|maintenance|janitorial|custodial", "a facility maintenance technician in safety glasses replacing a filter in a mechanical room"),
    (r"manufactur|industrial|plant|production", "manufacturing workers in safety glasses and hearing protection running a production line in a bright factory"),
]

CATEGORY_HINTS = [(re.compile(p, re.I), s) for p, s in TOPICS]
TOPIC_RES = [(re.compile(p, re.I), s) for p, s in TOPICS]
GENERIC = "workers in hard hats, safety glasses and hi-vis vests reviewing a safety checklist together at an industrial facility"
CAL = re.compile(r"cal/?osha|california", re.I)


def scene_for(title, category=""):
    for rx, s in TOPIC_RES:
        if rx.search(title):
            return s
    for rx, s in CATEGORY_HINTS:
        if rx.search(category or ""):
            return s
    return GENERIC


ANGLES = ["eye-level medium shot", "low-angle shot looking slightly up", "over-the-shoulder view", "wide establishing shot",
          "close-up of hands and equipment with the worker's face in soft focus", "three-quarter view from the side"]
LIGHT = ["soft morning light", "bright midday daylight", "warm late-afternoon light", "even overcast light",
         "clean overhead industrial lighting", "mixed window and interior light"]


def topic_focus(title):
    t = re.sub(r"\((?:[^)]*)\)", "", title)
    t = re.sub(r"\b(OSHA|Cal/OSHA|CAL/OSHA|OSHA/ANSI|OSHA-ANSI|ANSI|EPA|DOT|MSHA|NFPA 70E|Online|Certification|Certificate|"
               r"Training|Course|Awareness|Refresher|Basic|Fundamentals|Program|Safety)\b", " ", t)
    return re.sub(r"\s+", " ", t).strip(" -:,&/") or title


def course_prompt(title, category="", key=""):
    s = scene_for(title, category)
    h = sum(map(ord, key or title))
    where = " Setting is in California (palm trees or dry hills subtly visible where outdoors)." if CAL.search(title) else ""
    return ("Image for the online course \"%s\": %s. Make the specific topic (%s) unmistakable through the equipment, materials "
            "and setting shown.%s %s, %s. Horizontal 3:2 composition (1400x940), subject slightly off-center with clean space on one side. %s"
            % (title, s, topic_focus(title), where, ANGLES[h % len(ANGLES)].capitalize(), LIGHT[(h // 7) % len(LIGHT)], STYLE))


def local(url):
    return IMAGES.get(url, url or "(none)")


def esc(s):
    return s.replace("|", "\\|").replace("\n", " ")


def main():
    lib = [x for x in CAT["library"] if x.get("lms_price")]
    prods = [p for p in CAT["products"] if p.get("lms_price")]
    lib_use = collections.Counter(x["image"] for x in lib)
    prod_use = collections.Counter(p["images"][0] if p["images"] else None for p in prods)
    out = []
    w = out.append
    w("# Image prompts for oshascorm.org")
    w("")
    w("Generated by `scripts/image_prompts.py` from `scripts/catalog.json`; re-run it after the catalog changes.")
    w("Every prompt is self-contained, so you can paste it into any image generator one at a time or in a batch.")
    w("")
    w("## How to use")
    w("")
    w("- **Shared style** (already in every prompt): " + STYLE)
    w("- **Sizes**: course and product images at 1400x940 (shown at 700x470, 3:2); collection and series banners at 1400x934; "
      "home hero backgrounds at 2400x1000; guide and hub headers at 1600x900 (16:9); social share image at 1200x630.")
    w("- **File names**: save course images as `courses/<handle>.webp` and product images as `products/<handle>.webp`. "
      "The current file is listed so it can be replaced in `scripts/images.json` (the URL to local-file map).")
    w("- **Priority**: entries marked **shared** use the same picture as another course today; replace those first.")
    w("- **Check before publishing**: correct PPE for the task, no invented logos or readable text, realistic hands, "
      "and nothing that shows an unsafe practice as normal.")
    w("")
    n_shared = sum(1 for x in lib if lib_use[x["image"]] > 1) + sum(1 for p in prods if p["images"] and prod_use[p["images"][0]] > 1)
    w("| Section | Images |")
    w("|---|---|")
    rows = [("Course library pages (`/pages/courses/...`)", len(lib)), ("Product pages (`/products/...`)", len(prods)),
            ("Collection banners and home series cards", len([c for c in CAT["collections"] if c.get("image") or True])),
            ("Home page", len(HOME)), ("Regulation hubs", 3), ("Resource guides and articles", None), ("Pages and social", len(PAGES))]
    arts = load_articles()
    for name, n in rows:
        w("| %s | %d |" % (name, n if n is not None else len(arts)))
    w("")
    w("%d course and product pages share their image with another course today." % n_shared)
    w("")

    w("## Home page")
    w("")
    for key, where, size, prompt in HOME:
        w("### %s" % key)
        w("- Used on: %s (%s)" % (where, size))
        w("- Prompt: " + prompt + " " + STYLE)
        w("")

    w("## Pages and social sharing")
    w("")
    for key, where, size, prompt in PAGES:
        w("### %s" % key)
        w("- Used on: %s (%s)" % (where, size))
        w("- Prompt: " + prompt + " " + STYLE)
        w("")

    w("## Collection banners (%d)" % len(CAT["collections"]))
    w("")
    for c in CAT["collections"]:
        title = c.get("title") or c["handle"]
        w("### %s" % title)
        w("- Used on: `/collections/%s` banner and home series card; current: `%s`" % (c["handle"], local(c.get("image"))))
        w("- Prompt: Banner image for the training collection \"%s\": %s. Wide 3:2 composition (1400x934) with calm space "
          "in the lower third for an overlaid title. %s" % (title, scene_for(title, title), STYLE))
        w("")

    w("## Regulation hubs (3)")
    w("")
    for handle, title, scene in HUBS:
        w("### %s" % title)
        w("- Used on: `/pages/%s` header (1600x900)" % handle)
        w("- Prompt: Header image for the guide \"%s\": %s. Wide 16:9 composition (1600x900). %s" % (title, scene, STYLE))
        w("")

    w("## Resource guides and articles (%d)" % len(arts))
    w("")
    w("These pages have no image today, except the six imported articles.")
    w("")
    for a in arts:
        w("### %s" % a["title"])
        w("- Used on: `/blogs/resources/%s` header and social card (1600x900)" % a["handle"])
        w("- Prompt: Header image for the article \"%s\": %s. Wide 16:9 composition (1600x900). %s" % (a["title"], article_scene(a), STYLE))
        w("")

    w("## Product pages (%d)" % len(prods))
    w("")
    for p in sorted(prods, key=lambda p: (p.get("lms_name") or p["title"]).lower()):
        title = p.get("lms_name") or p["title"]
        cur = p["images"][0] if p["images"] else None
        flag = " **shared**" if cur and prod_use[cur] > 1 else ""
        w("### %s%s" % (title, flag))
        w("- File: `products/%s.webp`; page `/products/%s`; current: `%s`" % (p["handle"], p["handle"], local(cur)))
        w("- Prompt: " + course_prompt(title, p.get("product_type") or "", p["handle"]))
        w("")

    w("## Course library pages (%d)" % len(lib))
    w("")
    by_cat = collections.defaultdict(list)
    for x in lib:
        by_cat[x["category"]].append(x)
    for cat in sorted(by_cat):
        w("### %s (%d)" % (cat, len(by_cat[cat])))
        w("")
        for x in sorted(by_cat[cat], key=lambda x: (x.get("lms_name") or x["title"]).lower()):
            title = x.get("lms_name") or x["title"]
            flag = " **shared**" if lib_use[x["image"]] > 1 else ""
            w("#### %s%s" % (title, flag))
            w("- File: `courses/%s.webp`; page `/pages/courses/%s`; current: `%s`" % (x["handle"], x["handle"], local(x["image"])))
            w("- Prompt: " + course_prompt(title, cat, x["handle"]))
            w("")
    with open(OUT, "w", encoding="utf-8") as f:
        f.write("\n".join(out))
    print("wrote %s: %d library, %d products, %d collections, %d articles" % (OUT, len(lib), len(prods), len(CAT["collections"]), len(arts)))


def load_articles():
    arts = [{"handle": a["handle"], "title": a["title"]} for a in CAT["articles"]]
    d = os.path.join(HERE, "content", "articles")
    for f in sorted(os.listdir(d)):
        if f.endswith(".json"):
            a = json.load(open(os.path.join(d, f), encoding="utf-8"))
            arts.append({"handle": a["handle"], "title": a["title"], "category": a.get("category", "")})
    return arts


def article_scene(a):
    t = a["title"].lower()
    if re.search(r"scorm|lms|upload|moodle|canvas|blackboard|docebo|absorb|talentlms|brightspace|learnupon|xapi|cmi5|authoring|articulate|captivate|zip|tracking|completion|report|troubleshoot|white[- ]label", t):
        return ("a training administrator at a desk in a bright office uploading an e-learning course on a laptop, the screen showing "
                "a generic course dashboard with progress bars (no readable text), a hard hat and safety glasses on the desk")
    if re.search(r"matrix|record|document|audit|compliance calendar|budget|cost|roi", t):
        return "an EHS manager at a desk reviewing a training records spreadsheet on a monitor, a hard hat and a binder beside the keyboard"
    return scene_for(a["title"], a.get("category", ""))


HOME = [
    ("Hero background", "home page hero, behind the headline (replaces `%s`)" % local("https://oshascorm.org/cdn/shop/files/AdobeStock_867181340_copy.webp?v=1779201340"), "2400x1000",
     "Wide panoramic scene of a modern industrial facility at golden hour: workers in hard hats and hi-vis vests in the foreground, "
     "one reviewing a tablet. Darker left two-thirds with soft falloff so white headline text stays readable."),
    ("Hero feature image", "home page hero, right-hand image (replaces `%s`)" % local("https://oshascorm.org/cdn/shop/files/safety_scorm_d24e94bd-7610-4bf9-8c33-40e88916285f_1.webp?v=1749627612"), "1400x1050",
     "A safety training coordinator at a laptop in a bright office overlooking a factory floor through a glass wall, an e-learning "
     "course on screen (generic interface, no readable text), a hard hat on the desk."),
    ("Band background", "home page stats band (replaces `%s`)" % local("https://oshascorm.org/cdn/shop/files/AdobeStock_924889218_copy.jpg?v=1737952306"), "2400x800",
     "Out-of-focus wide view of a warehouse and production floor with workers in hi-vis vests, deep blue tones, very low contrast "
     "so overlaid text is readable."),
    ("How it works", "home page \"How it works\" section", "1400x940",
     "An HR and safety team in a conference room choosing courses on a large screen showing a generic course catalog grid, laptops open."),
    ("LMS compatibility", "home page LMS section", "1400x940",
     "Close-up of a laptop and a tablet side by side showing the same generic e-learning lesson with a progress bar, on a desk with "
     "safety glasses and a coffee cup."),
    ("Customization / white-label", "home page customize section and contact page", "1400x940",
     "An instructional designer at a dual-monitor workstation editing a safety training slide with a placeholder company logo block, "
     "color swatches on the screen, no readable text."),
]

PAGES = [
    ("About page", "`/pages/about` header", "1600x900",
     "A safety training team of instructional designers and certified safety professionals reviewing course storyboards on a wall in a modern office."),
    ("Contact page", "`/pages/contact` header", "1600x900",
     "A friendly customer support specialist with a headset at a desk in a bright office, smiling, a hard hat on the shelf behind."),
    ("FAQ page", "`/pages/faq` header", "1600x900",
     "A safety manager answering a worker's question at a training room table, printed course outline between them."),
    ("Course directory", "`/pages/courses-directory` and `/collections/all` header", "1600x900",
     "A wide collage-like single scene of an industrial campus showing a construction area, a warehouse dock and a lab window, workers in appropriate PPE in each."),
    ("Cart and checkout", "`/cart` and `/checkout` side image", "1200x900",
     "A purchasing manager at a desk completing an online order on a laptop, a company credit card beside it, hard hat on the desk, no readable screen text."),
    ("Default social share image", "Open Graph and Twitter card for pages without their own image", "1200x630",
     "Group of workers from different trades (construction, warehouse, lab, utility) standing together in their PPE in front of an industrial facility, confident and friendly."),
    ("Image placeholder", "fallback when a course image is missing (replaces `/images/placeholder.svg`)", "1400x940",
     "A neat flat-lay of safety gear on a light concrete surface: white hard hat, safety glasses, hi-vis vest, work gloves and earmuffs, top-down view."),
]

HUBS = [
    ("hazwoper-training-requirements", "HAZWOPER Training Requirements: 40-Hour vs. 24-Hour vs. 8-Hour",
     "a hazardous waste site with a cleanup team in Level C chemical suits and respirators, a supervisor in a hard hat holding a clipboard at the decontamination line"),
    ("nfpa-70e-training-requirements", "NFPA 70E and Arc Flash Training Requirements",
     "an electrician in a full arc-flash suit and hood standing in front of open switchgear, a second worker outside the boundary"),
    ("dot-hazmat-training-requirements", "DOT Hazmat Employee Training Requirements",
     "a hazmat employee checking placards on a tanker truck at a loading rack, shipping papers in hand"),
]


if __name__ == "__main__":
    main()
