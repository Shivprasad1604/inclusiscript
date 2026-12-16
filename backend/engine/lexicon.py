"""Knowledge base for the rules engine.

Sources the guidance is modelled on:
  * NCDJ Disability Language Style Guide (National Center on Disability and Journalism)
  * APA Style - Disability & bias-free language guidelines
  * Autistic Self Advocacy Network (ASAN) identity-first language guidance
  * Common disability tropes documented by media-representation research
    (e.g. "inspiration porn", "magical cure", "the savant", "the dangerous madman").

Each rule = (regex pattern, severity, explanation, suggestion).
Severity: "high" (slur / dehumanising), "medium" (outdated / stigmatising),
          "low" (casual ableism, idioms, worth a second look).
"""
from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Rule:
    id: str
    pattern: re.Pattern
    severity: str
    title: str
    why: str
    suggestion: str


def _r(rid, pattern, severity, title, why, suggestion) -> Rule:
    return Rule(rid, re.compile(pattern, re.IGNORECASE), severity, title, why, suggestion)


# --------------------------------------------------------------------------
# 1. INSENSITIVE LANGUAGE
# --------------------------------------------------------------------------
LANGUAGE_RULES: list[Rule] = [
    _r("lang.r-slur", r"\b(re)?tard(ed|s)?\b|\bretards?\b", "high", "Slur: 'retard'",
       "A slur against people with intellectual disabilities; deeply dehumanising.",
       "Remove it. If a character is a bully, show the harm and let the story challenge it."),
    _r("lang.mongoloid", r"\bmongol(oid)?s?\b", "high", "Slur: 'mongoloid'",
       "Racist and ableist historical slur for people with Down syndrome.",
       "'person with Down syndrome'"),
    _r("lang.cripple", r"\bcripple[sd]?\b|\bcrippling\b", "high", "Slur: 'cripple'",
       "Dehumanising term for people with physical disabilities.",
       "'disabled person', 'wheelchair user', or describe the specific disability"),
    _r("lang.spaz", r"\bspaz\b|\bspastic\b|\bspazz(ing|ed)?\b", "high", "Slur: 'spaz/spastic'",
       "A slur derived from cerebral palsy; offensive worldwide.",
       "Describe the action itself (e.g. 'flailing', 'clumsy')."),
    _r("lang.midget", r"\bmidgets?\b", "high", "Slur: 'midget'",
       "Considered a slur by the dwarfism community (Little People of America).",
       "'person of short stature', 'little person', or 'person with dwarfism'"),
    _r("lang.deaf-dumb", r"\bdeaf[\s-]+(and[\s-]+)?(dumb|mute)\b", "high", "Outdated: 'deaf and dumb / deaf-mute'",
       "Implies Deaf people lack intelligence; rejected by the Deaf community.",
       "'Deaf', 'Deaf person', 'sign language user'"),
    _r("lang.wheelchair-bound", r"\b(wheelchair[\s-]*bound|confined to (a|her|his|their) wheelchair|in a wheelchair for life)\b",
       "medium", "Outdated: 'wheelchair-bound'",
       "Wheelchairs give freedom; 'bound/confined' frames them as a prison.",
       "'wheelchair user', 'uses a wheelchair'"),
    _r("lang.suffers", r"\b(suffer(s|ing|ed)?\s+(from|with)|afflicted (by|with)|stricken (by|with)|victim of|battling)\s+(autism|adhd|down'?s|cerebral palsy|dyslexia|blindness|deafness|epilepsy|tourette'?s|ms|multiple sclerosis|a disability|disability|bipolar|schizophrenia|depression|ocd|paralysis|spina bifida)",
       "medium", "Pity framing: 'suffers from'",
       "Assumes the person's life is defined by suffering.",
       "'has autism' / 'is autistic' / 'lives with epilepsy'"),
    _r("lang.handicapped", r"\bhandicap(ped|s)?\b", "medium", "Outdated: 'handicapped'",
       "Widely considered outdated and stigmatising.",
       "'disabled' (people) or 'accessible' (parking, toilets)"),
    _r("lang.normal", r"\b(normal|regular)\s+(people|person|kids?|children|ones|folks|humans)\b",
       "medium", "Othering: 'normal people'",
       "Implies disabled or neurodivergent people are abnormal.",
       "'non-disabled people', 'neurotypical people', 'other kids'"),
    _r("lang.casual-dx", r"\b(so|such an?|a bit|a little|kinda|kind of|totally|super|being all|being so)\s+(ocd|bipolar|schizo|autistic|adhd|psycho|retarded|spastic)\b",
       "medium", "Diagnosis used as an insult/adjective",
       "Trivialises real conditions (e.g. 'I'm so OCD' about tidiness).",
       "Use the actual meaning: 'particular', 'moody', 'distracted', 'excited'."),
    _r("lang.mental-slur", r"\b(psycho(path)?s?|nut[\s-]?(case|job)s?|lunatics?|maniacs?|loony|looney|schizo|basket[\s-]?case|mental case|madm[ae]n|psych ward escapee)\b",
       "medium", "Mental-illness slur",
       "Links mental illness to danger or ridicule; fuels real-world stigma.",
       "Describe the behaviour, or name the condition accurately and respectfully."),
    _r("lang.asylum", r"\b(insane asylum|lunatic asylum|loony bin|nut ?house|funny farm|psych(o)? ward)\b",
       "medium", "Stigmatising: institution slang",
       "Mocks mental-health care and people who use it.",
       "'psychiatric hospital', 'mental-health facility'"),
    _r("lang.special-needs", r"\b(special[\s-]+needs|differently[\s-]+abled|handi[\s-]?capable|diffabled)\b",
       "low", "Euphemism: 'special needs / differently abled'",
       "Many disabled people find euphemisms patronising; 'disabled' is not a bad word.",
       "'disabled', or name the specific support need"),
    _r("lang.functioning", r"\b(high|low)[\s-]+functioning\b", "low", "Functioning labels",
       "Functioning labels are rejected by many autistic people as reductive.",
       "Describe specific strengths and support needs instead."),
    _r("lang.the-disabled", r"\bthe\s+(disabled|handicapped|blind|deaf|crippled|mentally ill|autistic|retarded)\b(?!\s+(person|people|man|woman|kid|child|community|student|character|athlete|parking|toilet))",
       "low", "Collective label: 'the disabled'",
       "Turns people into an undifferentiated group.",
       "'disabled people', 'blind people', 'autistic people'"),
    _r("lang.dumb-idiot", r"\b(dumb|idiots?|morons?|imbeciles?|cretins?|lame|crazy|insane)\b",
       "low", "Casual ableist word",
       "Historically clinical or disability-based words used as insults.",
       "Consider a more precise word ('ridiculous', 'wild', 'reckless', 'boring')."),
    _r("lang.idioms", r"\b(blind as a bat|turn(ed|s|ing)? a blind eye|fall(s|en)? on deaf ears|fell on deaf ears|the blind leading the blind|tone[\s-]deaf|crippled by|paralysed with fear|paralyzed with fear|on the spectrum lol)\b",
       "low", "Ableist idiom",
       "Uses disability as a metaphor for ignorance or failure.",
       "Say what you mean: 'ignored it', 'clueless', 'frozen with fear'."),
    _r("lang.aspergers", r"\basperger'?s\b|\baspie\b", "low", "Outdated diagnosis: 'Asperger's'",
       "No longer a separate diagnosis (DSM-5); historically linked to Hans Asperger.",
       "'autistic' (unless a character self-identifies this way, intentionally)"),
]

# --------------------------------------------------------------------------
# 2. STEREOTYPICAL PORTRAYALS (tropes)
# --------------------------------------------------------------------------
TROPE_RULES: list[Rule] = [
    _r("trope.inspiration", r"\b(so (brave|inspiring|courageous)|such an inspiration|inspir(es|ed|ing) us all|overc(a|o)me (his|her|their|the) (disability|condition|handicap|wheelchair|blindness)|despite (his|her|their) (disability|condition|wheelchair|blindness|autism))\b",
       "medium", "Trope: Inspiration porn",
       "Disabled characters exist to make non-disabled people feel good or motivated.",
       "Give the character their own goals, flaws and arc that are not about 'overcoming' disability."),
    _r("trope.pity", r"\b(poor (thing|boy|girl|child|kid|soul|dear)|such a (tragedy|shame|burden)|(life|it) (is|isn'?t|wasn'?t) worth living|better off dead|what a waste|pity (him|her|them)|a burden (to|on))\b",
       "medium", "Trope: Pitiable / tragic victim",
       "Frames disability as tragedy and the person as a burden.",
       "Show a full life: relationships, humour, ambition, ordinary frustrations."),
    _r("trope.cure", r"\b(miracle cure|cured (of|her|him|them)|(walk|walks|walking|see|hear) again|healed (her|his|their)|no longer (autistic|blind|deaf|disabled)|finally normal)\b",
       "medium", "Trope: Magical cure",
       "Suggests disability must be fixed for a happy ending.",
       "Let the resolution come from the character's choices, not removal of disability."),
    _r("trope.savant", r"\b(savant|human calculator|photographic memory|rain man|counts? (them|it|the \w+) (instantly|in a second)|genius (but|yet) (can'?t|cannot))\b",
       "medium", "Trope: The autistic savant",
       "Only ~10% of autistic people have savant skills; the trope implies worth = superpower.",
       "Give interests and skills that are specific and human, not magical."),
    _r("trope.dangerous", r"\b(escaped (from|the) (the )?(asylum|psych ward|mental hospital)|crazed|deranged|unhinged|violent(ly)? (mentally ill|schizophrenic|psychotic)|off (his|her|their) meds)\b",
       "high", "Trope: Dangerous / villainous madman",
       "Links mental illness or disability to violence; people with mental illness are far more often victims than perpetrators.",
       "Avoid using a diagnosis as the villain's motive or shorthand for menace."),
    _r("trope.robot", r"\b(like a robot|robotic(ally)?|no (emotions?|feelings)|emotionless|incapable of (love|feeling|empathy)|doesn'?t (have|feel) (emotions?|feelings|empathy))\b",
       "medium", "Trope: Emotionless robot",
       "Autistic people feel emotions fully; they may express them differently.",
       "Show the character's inner life through their own way of expressing emotion."),
    _r("trope.mockery", r"\b((everyone|they|the class|the room|kids|students|the crowd|people) (laugh|laughs|laughed|giggle|giggles|snicker|snickers|jeer|jeers)(?!\s+(with|along with|together))|mimic(s|ked|king)? (his|her|their) (stutter|stammer|voice|walk|tics?|limp|speech)|imitat(es|ed|ing) (his|her|their) (stutter|stammer|voice|walk|tics?|limp|speech)|mocking(ly)?)\b",
       "medium", "Trope: Disability as a punchline",
       "Laughter aimed at a disabled character's body or speech invites the audience to join in.",
       "If mockery is shown, frame it as harm the story takes seriously - not as the joke."),
    _r("trope.infantilise", r"\b(like a (child|baby|toddler|little kid)|talks? (to (him|her|them) )?(slowly and loudly|loudly and slowly|like (he|she|they)'?s? (a child|stupid|five))|pats? (him|her|them) on the head|sweetie|good boy|good girl)\b",
       "low", "Trope: Infantilisation",
       "Treats disabled adults as children without agency.",
       "Have other characters speak to them as peers."),
    _r("trope.defined", r"\bthe (wheelchair|blind|deaf|autistic|crippled|disabled|retarded|crazy|special|slow|weird) (kid|guy|girl|boy|man|woman|one|lady|dude)\b",
       "medium", "Trope: Defined only by disability",
       "Character is identified by their disability instead of their name or personality.",
       "Use their name. Disability is one trait, not their identity."),
]

# --------------------------------------------------------------------------
# 3. NEURODIVERSE COMMUNICATION STYLES
# --------------------------------------------------------------------------
# How OTHER characters react to a neurodivergent character's communication.
COMMUNICATION_POLICING: list[Rule] = [
    _r("comm.eye-contact", r"\b(look (at )?(me|him|her|them|us) in the eyes?|look at me when i'?m talking|why won'?t (you|he|she|they) look at (me|him|her|them)|make eye contact)\b",
       "medium", "Policing eye contact",
       "Many autistic people find eye contact painful; demanding it frames a difference as defiance.",
       "Let the character listen their own way - and let the scene accept it."),
    _r("comm.stop-stimming", r"\b(stop(ped)? (doing that|flapping|rocking|stimming|fidgeting|that thing with (your|his|her|their) hands|tapping|humming|twitching)|quit (flapping|rocking|fidgeting|stimming)|hands down|quiet hands|sit still)\b",
       "medium", "Suppressing stimming",
       "Stimming is self-regulation; 'quiet hands' is a recognised harm in autistic history.",
       "Show stimming neutrally or positively; if suppressed, show its cost."),
    _r("comm.weird", r"\b(why are you (talking|acting|being) (like that|so weird|weird)|talk normal(ly)?|speak normal(ly)?|act normal|you'?re so (weird|strange|odd)|what'?s wrong with (you|him|her|them)|freak(s|y)?|weirdo|spit it out|get to the point)\b",
       "medium", "Communication treated as defective",
       "Direct, literal, repetitive or slow speech is a different style - not a broken one.",
       "Have at least one character meet the communication style halfway."),
    _r("comm.speak-for", r"\b(he|she|they) (doesn'?t|don'?t|can'?t) (understand|talk|speak)[^.]*\b|\b(answers|speaks|talks) for (him|her|them)\b|\btalks? about (him|her|them) (like|as if) (he|she|they)'?r?e? not (there|here|in the room)\b",
       "medium", "Talked about, not with",
       "Others speak for the neurodivergent/disabled character while they are present.",
       "Let the character answer for themselves - via speech, AAC, sign, text or gesture."),
]

# Signals of authentic, respectful representation (these earn bonus points).
POSITIVE_MARKERS: list[Rule] = [
    _r("pos.aac", r"\b(aac|communication device|text[\s-]to[\s-]speech|typing on (his|her|their) (tablet|device)|letterboard)\b",
       "positive", "Uses AAC / alternative communication",
       "Shows non-speaking communication as real communication.", ""),
    _r("pos.sign", r"\b(signs?|signing|signed)\b(?=[^.]{0,40}\b(asl|bsl|isl|sign language|subtitle|interpret))|\b(asl|bsl|isl|sign language)\b",
       "positive", "Sign language present",
       "Deaf characters communicating in their own language.", ""),
    _r("pos.accommodation", r"\b(noise[\s-]cancell?ing headphones|ear ?defenders|quiet room|sensory break|ramp|captions|subtitles|accessible entrance|stim toy|fidget toy|weighted blanket|extra time)\b",
       "positive", "Accommodation shown as normal",
       "Normalises access needs as part of everyday life.", ""),
    _r("pos.stim-neutral", r"\b(stims?|stimming|flaps? (his|her|their) hands|rocks gently)\b(?![^.]{0,30}\b(stop|weird|freak|embarrass))",
       "positive", "Stimming depicted neutrally",
       "Self-regulation shown without judgement.", ""),
    _r("pos.identity-first", r"\b(i'?m autistic|i am autistic|i'?m disabled|i am disabled|i'?m deaf|i am deaf|i'?m blind|i am blind|i have adhd|i'?m dyslexic)\b",
       "positive", "Self-identification in own words",
       "Character names their own identity - agency and pride.", ""),
    _r("pos.meet-halfway", r"\b(take your time|no rush|i'?ll wait|tell me (more|about it)|that'?s (so )?(cool|interesting)|i like how you|what do you need|how can i help|do you want me to)\b",
       "positive", "Others meet the communication style halfway",
       "Shows patience and genuine interest in how the character communicates.", ""),
]

# Words used to work out which characters are disabled / neurodivergent.
CONDITION_TERMS: dict[str, str] = {
    r"\bautis(m|tic)\b|\bon the spectrum\b|\basperger'?s?\b|\baspie\b": "Autistic",
    r"\badhd\b|\badd\b|\battention deficit\b": "ADHD",
    r"\bdyslexi(a|c)\b": "Dyslexic",
    r"\btourette'?s?\b|\btics?\b": "Tourette's / tics",
    r"\bstutter(s|ing|ed)?\b|\bstammer(s|ing|ed)?\b": "Stutter",
    r"\bnon[\s-]?(verbal|speaking)\b|\baac\b|\bcommunication device\b": "Non-speaking",
    r"\bdeaf\b|\bhard of hearing\b|\bhearing aids?\b|\bsign language\b|\basl\b": "Deaf / HoH",
    r"\bblind\b|\bvisually impaired\b|\bwhite cane\b|\bguide dog\b|\blow vision\b": "Blind / low vision",
    r"\bwheelchair\b|\bparaplegic\b|\bquadriplegic\b|\bparalys(ed|is)\b|\bcrutches\b|\bprosthetic\b|\bamputee\b": "Physical disability",
    r"\bcerebral palsy\b|\bspina bifida\b|\bmuscular dystrophy\b|\bmultiple sclerosis\b": "Physical disability",
    r"\bdown'?s? syndrome\b|\bintellectual disabilit(y|ies)\b|\blearning disabilit(y|ies)\b": "Intellectual / learning disability",
    r"\bschizophreni(a|c)\b|\bbipolar\b|\bocd\b|\bptsd\b|\bdepress(ion|ed)\b|\banxiety disorder\b": "Mental health condition",
    r"\bepilep(sy|tic)\b|\bseizures?\b": "Epilepsy",
}
CONDITION_PATTERNS = [(re.compile(p, re.IGNORECASE), label) for p, label in CONDITION_TERMS.items()]

SEVERITY_WEIGHT = {"high": 12, "medium": 6, "low": 2}
