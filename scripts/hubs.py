"""Regulation hub pages: in-depth guides to the rules the catalog is organized by.

build.py renders each entry at /pages/<handle> with Article, FAQPage and BreadcrumbList
JSON-LD, the courses from `collections`, and a "Last updated" date. Edit the text here,
then run python3 scripts/build.py. Change `updated` whenever the guide is reviewed.
Citations are to the regulation text on ecfr.gov; keep every claim traceable to one.
"""

HUBS = [
    {
        "handle": "hazwoper-training-requirements",
        "short": "HAZWOPER",
        "cite": "29 CFR 1910.120",
        "title": "HAZWOPER Training Requirements: 40-Hour vs. 24-Hour vs. 8-Hour",
        "seo_title": "HAZWOPER Training Requirements: 40 vs 24 vs 8 Hours (29 CFR 1910.120)",
        "description": "Who needs 40-hour, 24-hour and 8-hour HAZWOPER training under 29 CFR 1910.120, the supervised field days, annual refreshers, supervisor and emergency-response levels, and which SCORM courses meet each.",
        "card": "Which workers need 40-hour, 24-hour and annual refresher training.",
        "updated": "2026-12-12",
        "collections": ["hazwoper-training-29-cfr-1910-120"],
        "lead": "OSHA's Hazardous Waste Operations and Emergency Response standard, 29 CFR 1910.120, sets the training a worker needs before entering a hazardous waste site or responding to a hazardous substance release. How many hours depends on what the worker does and how likely they are to be exposed.",
        "summary": [
            ("40 hours", "General site workers, plus 3 days of supervised field experience"),
            ("24 hours", "Occasional or low-exposure site workers, plus 1 day in the field"),
            ("8 hours", "Annual refresher for every trained site worker"),
        ],
        "sections": [
            ("Who the standard covers", """
<p>Paragraph (a)(1) of 1910.120 applies the standard to five kinds of work:</p>
<ul>
<li>Cleanup operations required by a government body at uncontrolled hazardous waste sites</li>
<li>Corrective actions at RCRA sites</li>
<li>Voluntary cleanups at sites a government body recognizes as uncontrolled hazardous waste sites</li>
<li>Operations at RCRA treatment, storage and disposal (TSD) facilities</li>
<li>Emergency response to releases, or substantial threats of releases, of hazardous substances</li>
</ul>
<p>Construction work of the same kind is covered by the identical standard at 29 CFR 1926.65.</p>"""),
            ("Initial training by role", """
<div class="table-scroll"><table>
<thead><tr><th>Worker</th><th>Initial training</th><th>Field experience</th><th>Citation</th></tr></thead>
<tbody>
<tr><td>General site workers (laborers, equipment operators, supervisors) exposed or potentially exposed to hazardous substances</td><td>40 hours off-site</td><td>3 days under a trained, experienced supervisor</td><td>1910.120(e)(3)(i)</td></tr>
<tr><td>Workers on site only occasionally for a specific, limited task (for example groundwater monitoring, land surveying or geophysical surveying) and unlikely to be exposed over permissible exposure limits</td><td>24 hours off-site</td><td>1 day</td><td>1910.120(e)(3)(ii)</td></tr>
<tr><td>Workers regularly on site in areas that are monitored and fully characterized, with exposures under permissible limits and no respirator needed</td><td>24 hours off-site</td><td>1 day</td><td>1910.120(e)(3)(iii)</td></tr>
<tr><td>24-hour workers who become general site workers or must wear respirators</td><td>16 more hours</td><td>2 more days</td><td>1910.120(e)(3)(iv)</td></tr>
<tr><td>On-site managers and supervisors</td><td>The same initial training as their workers, plus at least 8 hours of supervisor training</td><td>As for their workers</td><td>1910.120(e)(4)</td></tr>
<tr><td>Employees at RCRA TSD facilities</td><td>24 hours</td><td>Not specified</td><td>1910.120(p)(7)(i)</td></tr>
</tbody></table></div>
<p>Workers must complete the training before they take part in site operations that could expose them to hazardous substances. On successful completion, employees and supervisors receive a written certificate (1910.120(e)(6)).</p>"""),
            ("The annual 8-hour refresher", """
<p>Every worker trained under paragraph (e), and every manager and supervisor, needs at least 8 hours of refresher training each year (1910.120(e)(8)). TSD employees have the same 8-hour annual requirement under (p)(7)(i).</p>
<p>The refresher can cover a critique of incidents that happened on site in the past year, as a basis for discussion and review of procedures, alongside the core topics of the initial course.</p>"""),
            ("Emergency response levels", """
<p>Workers who respond to hazardous substance releases are trained by the role they play, under paragraph (q)(6):</p>
<div class="table-scroll"><table>
<thead><tr><th>Level</th><th>Training</th></tr></thead>
<tbody>
<tr><td>First responder awareness</td><td>Enough training, or proven experience, to recognize a release and notify the right people. No minimum hours.</td></tr>
<tr><td>First responder operations</td><td>At least 8 hours, or sufficient experience to demonstrate the listed competencies, in addition to awareness level.</td></tr>
<tr><td>Hazardous materials technician</td><td>At least 24 hours equal to the operations level, plus the listed competencies.</td></tr>
<tr><td>Hazardous materials specialist</td><td>At least 24 hours equal to the technician level, plus the listed competencies.</td></tr>
<tr><td>On-scene incident commander</td><td>At least 24 hours equal to the operations level, plus the listed competencies.</td></tr>
</tbody></table></div>
<p>Responders receive annual refresher training, or demonstrate their competency each year, under paragraph (q)(8).</p>"""),
            ("Where online SCORM training fits", """
<p>An online course delivers the off-site classroom hours. It does not replace the supervised field days in (e)(3), which your organization provides at the site. OSHA also expects workers to be able to get answers to their questions from a qualified trainer, so plan how learners will reach one while they take the course.</p>
<p>Because SCORM packages report completions and scores to your LMS, the LMS record and the course certificate can be kept together as proof of training.</p>"""),
        ],
        "faqs": [
            ("Do I need 40-hour or 24-hour HAZWOPER training?",
             "Workers who are, or may be, exposed to hazardous substances on site need 40 hours plus 3 days of supervised field experience. Workers on site only occasionally for a limited task, or who work in monitored areas below permissible exposure limits without a respirator, need 24 hours plus 1 day. See 29 CFR 1910.120(e)(3)."),
            ("How often is HAZWOPER refresher training required?",
             "At least 8 hours every year for every trained site worker, manager and supervisor, under 29 CFR 1910.120(e)(8)."),
            ("Can HAZWOPER training be completed online?",
             "The off-site classroom hours can be delivered online. The 1 or 3 days of supervised field experience must be completed at the site, under a trained and experienced supervisor."),
            ("What extra training do HAZWOPER supervisors need?",
             "On-site managers and supervisors who directly oversee site workers need the same initial training as those workers, plus at least 8 more hours of specialized training on managing hazardous waste operations (1910.120(e)(4))."),
        ],
        "sources": [
            ("29 CFR 1910.120, Hazardous waste operations and emergency response (eCFR)", "https://www.ecfr.gov/current/title-29/subtitle-B/chapter-XVII/part-1910/subpart-H/section-1910.120"),
            ("29 CFR 1926.65, the construction standard (eCFR)", "https://www.ecfr.gov/current/title-29/subtitle-B/chapter-XVII/part-1926/subpart-D/section-1926.65"),
            ("OSHA Hazardous Waste Operations and Emergency Response topic page", "https://www.osha.gov/hazardous-waste"),
        ],
    },
    {
        "handle": "nfpa-70e-training-requirements",
        "short": "NFPA 70E",
        "cite": "NFPA 70E · 29 CFR 1910.332",
        "title": "NFPA 70E and Arc Flash Training Requirements",
        "seo_title": "NFPA 70E Arc Flash Training Requirements: Qualified vs Unqualified Workers",
        "description": "Electrical safety training requirements under OSHA 29 CFR 1910.332 and NFPA 70E (2027 edition): qualified vs. unqualified workers, the 3-year retraining interval, annual checks and emergency response training.",
        "card": "Qualified vs. unqualified workers and retraining intervals.",
        "updated": "2026-12-12",
        "collections": ["nfpa-70e-electrical-arc-flash-safety"],
        "lead": "OSHA's electrical safety-related work practice rules, 29 CFR 1910.331 to 1910.335, require training for any employee whose work exposes them to a risk of electric shock that other safeguards do not reduce to a safe level. NFPA 70E, the Standard for Electrical Safety in the Workplace, sets out how to meet that duty in detail, and OSHA refers to it as a recognized industry practice.",
        "summary": [
            ("2027", "Current edition of NFPA 70E, published by NFPA in 2026"),
            ("3 years", "Maximum interval between retraining for qualified persons"),
            ("Annually", "Checks that workers follow safe work practices, and emergency response refreshers"),
        ],
        "sections": [
            ("Who needs electrical safety training", """
<p>Under 1910.332(a), training is required for employees who face a risk of electric shock that is not reduced to a safe level by the installation requirements of Subpart S. OSHA's Table S-4 lists occupations that typically face that risk, including electricians, electrical and electronic engineers and technicians, industrial machine operators, material handling equipment operators, mechanics and repairers, painters, riggers and roustabouts, stationary engineers and welders, and their supervisors.</p>
<p>Workers in other jobs who could still be exposed to a shock risk also need training.</p>"""),
            ("Qualified and unqualified persons", """
<div class="table-scroll"><table>
<thead><tr><th></th><th>Unqualified person</th><th>Qualified person</th></tr></thead>
<tbody>
<tr><td>Who</td><td>Works near, but not on, exposed energized parts</td><td>Trained and knowledgeable in the construction and operation of the equipment and the hazards involved, and allowed to work on or near exposed energized parts</td></tr>
<tr><td>Training</td><td>The safety-related work practices that apply to their job, and the electrical hazards they could face</td><td>Everything an unqualified person learns, plus how to tell exposed live parts from other parts, determine nominal voltage, and keep the required approach distances (1910.332(b)(3))</td></tr>
</tbody></table></div>
<p>A worker can be qualified for some equipment and tasks and unqualified for others. Training is classroom, on-the-job, or both, matched to the risk.</p>"""),
            ("How often to retrain", """
<p>NFPA 70E requires qualified persons to be retrained at intervals of no more than three years. It also requires more training sooner when:</p>
<ul>
<li>Regular supervision or the annual inspection shows a worker is not following safety-related work practices</li>
<li>New technology, new types of equipment, or changed procedures call for different practices</li>
<li>The worker takes on tasks they do not normally perform</li>
</ul>
<p>The employer must check, through regular supervision or inspections at least once a year, that each employee is following the safety-related work practices. Employees trained in emergency response (contact release, first aid, CPR and AED use) are refreshed every year.</p>"""),
            ("What changed with the 2027 edition", """
<p>NFPA published the 14th edition, NFPA 70E 2027, in 2026. Programs built on the 2024 edition should review their electrical safety program, risk assessments and training content against it. Our arc flash and electrical safety courses are titled with the edition they follow, so learners and auditors can see which one applies.</p>"""),
            ("Where online SCORM training fits", """
<p>An online course covers the knowledge portion: hazards, the hierarchy of risk controls, approach boundaries, PPE categories, energized work permits and lockout/tagout. Qualified persons also need hands-on training on the equipment they work on, and the employer must document that each worker is qualified for their tasks.</p>"""),
        ],
        "faqs": [
            ("How often is NFPA 70E training required?",
             "Qualified persons must be retrained at intervals not exceeding three years, and sooner if supervision shows they are not following safe work practices or if equipment or procedures change. Emergency response training is refreshed annually."),
            ("Is NFPA 70E training required by OSHA?",
             "OSHA does not adopt NFPA 70E by reference, but 29 CFR 1910.332 requires electrical safety training, and OSHA treats NFPA 70E as a recognized industry practice for meeting its electrical safety rules."),
            ("What is the difference between a qualified and an unqualified worker?",
             "A qualified person is trained and knowledgeable about the equipment and its hazards and may work on or near exposed energized parts. An unqualified person works near such parts and is trained in the safe work practices for their job."),
            ("Which edition of NFPA 70E is current?",
             "The 2027 edition, published by NFPA in 2026, replaced the 2024 edition."),
        ],
        "sources": [
            ("29 CFR 1910.332, Training (eCFR)", "https://www.ecfr.gov/current/title-29/subtitle-B/chapter-XVII/part-1910/subpart-S/subject-group-ECFR1d1cbd1b3fdb3ac/section-1910.332"),
            ("NFPA 70E standard development page (NFPA)", "https://www.nfpa.org/codes-and-standards/nfpa-70e-standard-development/70e"),
            ("OSHA Electrical safety topic page", "https://www.osha.gov/electrical"),
        ],
    },
    {
        "handle": "dot-hazmat-training-requirements",
        "short": "DOT Hazmat",
        "cite": "49 CFR 172.704",
        "title": "DOT Hazmat Employee Training Requirements",
        "seo_title": "DOT Hazmat Training Requirements: 49 CFR 172.704 Explained",
        "description": "Who is a hazmat employee, the five training components in 49 CFR 172.704, the 90-day and 3-year rules, required training records, and how air (IATA) and vessel (IMDG) training differ.",
        "card": "The five training components and the 3-year recurrent rule.",
        "updated": "2026-12-12",
        "collections": ["hazmat-training-dot-iata-imdg-transportation", "lithium-battery-shipping-training"],
        "lead": "The Department of Transportation's Hazardous Materials Regulations require every employer of hazmat employees to train, test and certify them. The training rules are in 49 CFR 172.700 to 172.704, enforced by PHMSA and the other DOT agencies.",
        "summary": [
            ("5", "Training components, from general awareness to in-depth security"),
            ("90 days", "To train a new or reassigned hazmat employee"),
            ("3 years", "Maximum interval between recurrent training"),
        ],
        "sections": [
            ("Who is a hazmat employee", """
<p>Under 49 CFR 171.8, a hazmat employee is anyone, including self-employed people, whose work directly affects hazardous materials transportation safety. That includes people who:</p>
<ul>
<li>Load, unload or handle hazardous materials</li>
<li>Design, manufacture, inspect, mark, maintain, repair or test packagings sold for hazardous materials</li>
<li>Prepare hazardous materials for transportation, including classifying, packaging, marking, labeling and completing shipping papers</li>
<li>Are responsible for the safety of transporting hazardous materials</li>
<li>Operate a vehicle used to transport hazardous materials</li>
</ul>"""),
            ("The five training components", """
<div class="table-scroll"><table>
<thead><tr><th>Component</th><th>What it covers</th><th>Citation</th></tr></thead>
<tbody>
<tr><td>General awareness / familiarization</td><td>The requirements of the Hazardous Materials Regulations, and how to recognize and identify hazardous materials</td><td>172.704(a)(1)</td></tr>
<tr><td>Function-specific</td><td>The requirements that apply to the functions the employee actually performs</td><td>172.704(a)(2)</td></tr>
<tr><td>Safety</td><td>Emergency response information, protective measures, and how to avoid accidents</td><td>172.704(a)(3)</td></tr>
<tr><td>Security awareness</td><td>Security risks in hazmat transportation, and how to recognize and respond to possible threats</td><td>172.704(a)(4)</td></tr>
<tr><td>In-depth security</td><td>The company's security plan and the employee's part in it, where a plan is required under 172.800</td><td>172.704(a)(5)</td></tr>
</tbody></table></div>"""),
            ("When training is due", """
<ul>
<li><strong>New employees and changes of job:</strong> training must be completed within 90 days of employment or a change in job function. Until then, the employee may perform hazmat functions only under the direct supervision of a properly trained and knowledgeable hazmat employee (172.704(c)(1)).</li>
<li><strong>Recurrent training:</strong> at least once every three years (172.704(c)(2)).</li>
<li><strong>Changes in the rules:</strong> when regulations or the employee's duties change, the training needs to reflect them before the employee performs the new work.</li>
</ul>"""),
            ("Training records you must keep", """
<p>Under 172.704(d), the employer keeps a record of current training, covering the preceding three years, for each hazmat employee for as long as they are employed in that role and for 90 days after. The record must include:</p>
<ul>
<li>The employee's name</li>
<li>The completion date of their most recent training</li>
<li>A description, copy or location of the training materials</li>
<li>The name and address of the person providing the training</li>
<li>Certification that the employee has been trained and tested</li>
</ul>
<p>A SCORM course run in your LMS records the completion date and score for each learner, which covers part of this record. Keep the course outline and the certification with it.</p>"""),
            ("Air and vessel shipments", """
<p>Shipping by air under the IATA Dangerous Goods Regulations requires recurrent training within 24 months of the previous training, which is more frequent than the DOT's three years. Vessel shipments follow the IMDG Code. Employees who ship by more than one mode need training for each mode they handle.</p>"""),
        ],
        "faqs": [
            ("How often is DOT hazmat training required?",
             "At least once every three years under 49 CFR 172.704(c)(2). New and reassigned employees must be trained within 90 days, working under direct supervision until then."),
            ("What are the five parts of DOT hazmat training?",
             "General awareness and familiarization, function-specific training, safety training, security awareness, and in-depth security training where the employer must have a security plan (49 CFR 172.704(a))."),
            ("Who needs DOT hazmat training?",
             "Every hazmat employee: anyone who loads, unloads or handles hazardous materials, prepares them for shipment, makes or tests packagings for them, is responsible for their transport safety, or drives a vehicle carrying them."),
            ("What records are required for DOT hazmat training?",
             "The employee's name, the completion date of their most recent training, a description or copy of the materials, the trainer's name and address, and certification that the employee was trained and tested, kept while they are employed and for 90 days after (49 CFR 172.704(d))."),
        ],
        "sources": [
            ("49 CFR 172.704, Training requirements (eCFR)", "https://www.ecfr.gov/current/title-49/subtitle-B/chapter-I/subchapter-C/part-172/subpart-H/section-172.704"),
            ("49 CFR 171.8, Definitions (eCFR)", "https://www.ecfr.gov/current/title-49/subtitle-B/chapter-I/subchapter-C/part-171/subpart-A/section-171.8"),
            ("PHMSA hazmat transportation training requirements", "https://www.phmsa.dot.gov/training/hazmat/hazmat-transportation-training-requirements"),
        ],
    },
]
