"""The research story for Best Speech Analysis: every word, number and picture on the website, the slides and the
video. Numbers are read from research/*.json at build time. The lesson text comes from the fieldbook's editorial
modules (scripts/fieldbook_*.py); plain.py holds the shorter rewrites of their long sentences, and the page layout
here breaks each lesson into short, headed steps."""
from __future__ import annotations

import ast, html, json, os, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SITE = ROOT / "site"
RS = ROOT / "research"
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fieldbook_editorial_lessons import LESSONS, READING_ROUTES  # noqa: E402
from fieldbook_core_chapters import JOB_CHAPTERS  # noqa: E402
from plain import PLAIN  # noqa: E402

REPO, BRANCH = "best-speech-analysis", "master"
SITE_URL = f"https://mehtama1234.github.io/{REPO}/"
GH = f"https://github.com/mehtama1234/{REPO}/blob/{BRANCH}/"
NAME = "What great speeches do"
KIND = "study"
MAP_LABEL = "Study map"
MARK = "“”"
DECK = "great-speeches-slides"
VIDEO = "great-speeches-story"
MANIFEST = False
SLIDE_RANGE = (10, 14)
VIDEO_RANGE = (150, 300)
STORY_PAGES: list[str] = []
SKIP_RESTYLE: list[str] = []
PUBLISH_EXCLUDE: list[str] = []
LEGACY_DROP: list[str] = []
SECTIONS: list[dict] = []


def esc(s):
    return html.escape(str(s), quote=True)


def load(n):
    return json.loads((RS / n).read_text(encoding="utf-8"))


OV = load("corpus-overview.json")
CAT = load("corpus-findings-catalog.json")
STATUS = load("end-to-end-status.json")
P55 = {p["pattern_id"]: p for p in load("all-55-pattern-evidence.json")["patterns"]}
N_VID, N_TX, N_REV = OV["video_count"], OV["nonempty_transcript_count"], CAT["coverage"]["review_count"]
N_SEG, N_WORDS = OV["segment_count"], OV["word_count"]
N_FUNC, N_REL = CAT["coverage"]["function_observation_count"], CAT["coverage"]["relation_observation_count"]
JOBS = CAT["job_findings"]
N_JOBS = len(JOBS)
JOB = {j["job"]: j for j in JOBS}
JOB_LABEL = {"opening": "Opening", "closing": "Closing", "question": "Asking a question", "answer_or_response": "Answering", "story_or_personal_experience": "Story or personal experience",
             "example_or_case": "Example or case", "contrast_or_disagreement": "Contrast or disagreement", "correction_or_reframe": "Correction or reframe",
             "repair_or_self_correction": "Self-correction", "qualification_or_boundary": "Stating limits", "definition_or_explanation": "Definition or explanation",
             "transition_or_structure": "Transition", "callback_or_repetition": "Callback or repetition", "humor_or_rapport": "Humor or rapport",
             "credit_or_acknowledgment": "Giving credit", "call_to_action_or_audience_role": "Call to action", "persuasion_or_advocacy": "Persuasion",
             "reflection_or_value_frame": "Reflection on values"}
BYV = sorted(JOBS, key=lambda j: -j["recurrence"]["video_count"])
STORY = JOB["story_or_personal_experience"]["recurrence"]["video_count"]
CLOSING = JOB["closing"]["recurrence"]["video_count"]
PAIRS = CAT["interesting_recurrence_findings"]["top_job_pairs"]
SC_PAIR = next(p for p in PAIRS if {p["job_a"], p["job_b"]} == {"closing", "story_or_personal_experience"})["shared_video_count"]
GATES = STATUS["next_required_gates"]
ROUTE_OF = {pid: r[0] for r in READING_ROUTES for pid in r[2]}
ORDER = [pid for r in READING_ROUTES for pid in r[2]]
CHAPTERS = JOB_CHAPTERS

BANNER = f"A study of {N_VID} speech videos, {N_REV} read in full · Patterns to practise, not proven rules · Independent analysis"
BADGES = [f"{N_REV} speeches read", f"{N_JOBS} jobs", "55 patterns"]
QUESTION = "What do great speeches actually do, move by move, and how can you practise those moves yourself?"
OG_ALT = f"{NAME}: {N_REV} speech transcripts read line by line, {N_JOBS} communication jobs, 55 patterns to practise."
SOURCE_LINE = (f"Built from {N_VID} public speech videos on YouTube. {N_REV} have transcripts, each read once in full by this project ({N_SEG:,} captions). "
               "The speeches belong to their speakers; the analysis and teaching text are ours.")
SHARE_CREDIT = f"Say it is an independent study of {N_REV} speech transcripts. Its patterns are ideas to practise, not proven rules."
VIDEO_DESC = "The great-speeches study as a short narrated video with captions."
VIDEO_H = "The whole study, read aloud in a few minutes"
NAV = [
    ("The big picture", "index.html", ["index.html"]),
    ("Findings", "findings/jobs.html", ["findings/"]),
    ("Seven problems", "start.html", ["start.html", "start/"]),
    ("55 patterns", "patterns.html", ["patterns.html", "patterns/"]),
    ("Tools", "tools.html", ["tools.html"]),
    ("Slides", "presentation/index.html", ["presentation/"]),
    ("Video", "video/index.html", ["video/"]),
    ("Share", "share/index.html", ["share/"]),
]
START_HREF = "start.html"
ROOT_LABEL = "Great speeches study"
FINDINGS = ["findings/jobs.html", "findings/stories.html", "findings/practice.html", "findings/how-sure.html"]
MAP_GROUPS = [
    ("Start with the findings: three answers and how sure they are", "Read these in order. Each states one finding and the numbers behind it.", FINDINGS),
    ("Fix a speaking problem: seven short lessons", "Pick the problem you have. Each lesson gives the move, steps, an example and a check.", ["start.html"] + [f"start/{c['id']}.html" for c in CHAPTERS]),
    ("Find a pattern: 55 moves from real speeches", "Each pattern shows the move, a before-and-after rewrite, an exercise and a check.", ["patterns.html"]),
    ("Use the research tools", "Browsers, workbooks and review packets in the repository.", ["tools.html"]),
]
MAP_BLURBS = {
    "findings/jobs.html": ("1 · A small set of jobs", f"{N_JOBS} jobs found across {N_REV} speeches."),
    "findings/stories.html": ("2 · Stories appear most", f"Stories in {STORY} of {N_REV} speeches."),
    "findings/practice.html": ("3 · A form to practise", "Each job has a short form and a listener check."),
    "findings/how-sure.html": ("How sure are we?", "Read once by this project; not yet independently checked."),
    "start.html": ("All seven problems", "Pick the problem you have."),
    "patterns.html": ("All 55 patterns", "Grouped by what you want to do."),
    "tools.html": ("Research tools", "Browsers and review workbooks."),
}
for c in CHAPTERS:
    MAP_BLURBS[f"start/{c['id']}.html"] = (c["title"], c["question"])
for pid in ORDER:
    MAP_BLURBS[f"patterns/{pid}.html"] = (LESSONS[pid]["title"], ROUTE_OF[pid])
MAP_ICONS = {"findings/jobs.html": "puzzle", "findings/stories.html": "books", "findings/practice.html": "pencil-check", "findings/how-sure.html": "shield-check",
             "start.html": "route", "patterns.html": "grid-dots", "tools.html": "settings"}
MAP_DESC = "Every page of the great-speeches study, grouped by what you want to do."
MAP_H1 = "Every page in the study, grouped by what you want to do"
MAP_SUB = "Start with the findings if you are new. Come back here to fix a speaking problem or find a pattern."
MAP_NEW = "the three findings take ten minutes. Then pick one of the seven speaking problems."
SHORT_TITLES: dict[str, str] = {}
SHARE_EXTRA = [("Finding 1: a small set of jobs", "findings/jobs.html"), ("Finding 2: stories appear most", "findings/stories.html"),
               ("Finding 3: a form to practise", "findings/practice.html"), ("Seven speaking problems", "start.html"), ("55 patterns", "patterns.html")]

# hand-written drawings for the seven lessons (4 short steps each, from each lesson's method)
CH_FLOW = {
    "route": [["help-circle", "The question", "the audience's main question"], ["target", "The result", "what the talk can give"],
              ["route", "The route", "preview only what you will cover"], ["circle-check", "The answer", "close the question you opened"]],
    "explain": [["message-circle", "Plain words", "name the idea simply"], ["eye", "One example", "something they can inspect"],
                ["link", "The link", "which part shows the idea"], ["alert-triangle", "The limit", "what the example cannot show"]],
    "change": [["map-pin", "The scene", "and what was expected"], ["arrows-shuffle", "The turn", "the choice or event"],
               ["refresh", "The change", "and what stayed true"], ["ruler", "The limit", "keep the lesson to this case"]],
    "answer": [["ear", "Restate", "the concern, fairly"], ["message-2", "Answer first", "the clearest supported answer"],
               ["filter", "Conditions", "what would change the answer"], ["pencil-check", "Correct", "fix an overstatement and go on"]],
    "responsibility": [["users", "Name the work", "specific contributions"], ["checklist", "Done vs asked", "separate the two"],
                       ["user-check", "Who decides", "and what help they need"], ["shield-check", "Reported vs verified", "keep them apart"]],
    "relationship": [["message-circle", "Say the point", "in words, not only a joke"], ["user", "Your own story", "with a reason and a boundary"],
                     ["hand-stop", "Optional", "a way to pass or reply privately"], ["alert-triangle", "Who bears the risk", "if it is misunderstood"]],
    "next-step": [["target", "One action", "not a cloud of intentions"], ["users", "Who and what", "the actor and the resources"],
                  ["clock", "Limits", "time, condition, a way out"], ["chart-bar", "Check it", "not by applause"]],
}
PATH = [["help-circle", "The question", "what do great speeches do?"], ["puzzle", "18 jobs", "found in the transcripts"],
        ["books", "Stories lead", f"in {STORY} of {N_REV} speeches"], ["pencil-check", "Practise", "7 problems, 55 patterns"], ["shield-check", "How sure", "ideas to test, not rules"]]
FLOWS = {
    "method": ("How a speech becomes a lesson: from video to a move you can practise.", [
        ["player-play", "Video", f"{N_VID} public speeches"], ["file-text", "Transcript", f"{N_TX} with words"],
        ["eye", "Read in full", "every caption, in context"], ["puzzle", "Name the job", "what each part does"], ["pencil-check", "Lesson", "a form, an exercise, a check"]]),
    "practice": ("The practice loop: draft, say it, ask a listener, revise.", [
        ["pencil-check", "Draft", "use the job's short form"], ["speakerphone", "Say it", "out loud, once"],
        ["ear", "Ask a listener", "can they restate the point?"], ["refresh", "Revise", "fix what they missed"]]),
    "funnel": ("What was read, and what was checked.", [
        ["player-play", f"{N_VID} videos", "in the fixed list"], ["file-text", f"{N_TX} transcripts", "with usable words"],
        ["eye", f"{N_REV} read in full", "once, by this project"], ["alert-triangle", "0 checked", "by an independent reviewer yet"]]),
}


def course_data(kit):
    flows = {k: {"label": v[0], "steps": v[1]} for k, v in FLOWS.items()}
    for c in CHAPTERS:
        flows["ch-" + c["id"]] = {"label": c["title"] + ": the four steps.", "steps": CH_FLOW[c["id"]]}
    jobs = [{"label": JOB_LABEL[j["job"]], "value": j["recurrence"]["video_count"], "tone": "s1" if i < 2 else "s0"} for i, j in enumerate(BYV)]
    pairs = [{"label": f"{JOB_LABEL[p['job_a']].split(' or ')[0]} + {JOB_LABEL[p['job_b']].split(' or ')[0]}", "value": p["shared_video_count"], "tone": "s1" if "story_or_personal_experience" in (p["job_a"], p["job_b"]) else "s0"} for p in PAIRS[:8]]
    funnel = [{"label": "Videos in the list", "value": N_VID, "tone": "s0"}, {"label": "With a usable transcript", "value": N_TX, "tone": "s0"},
              {"label": "Read in full by the project", "value": N_REV, "tone": "s1"}, {"label": "Checked by an independent reviewer", "value": 0, "tone": "s1"}]
    routes = [{"label": r[0], "value": len(r[2]), "tone": "s0"} for r in READING_ROUTES]
    return {"path": PATH, "pathLabel": "The study path: the question, the jobs, the stories, practice, and how sure we are.", "flows": flows,
            "charts": {
                "jobs": {"type": "hBars", "caption": f"Number of the {N_REV} read speeches in which each job was found.", "labelW": 230, "items": jobs},
                "pairs": {"type": "hBars", "caption": "Pairs of jobs found in the same speech: number of speeches.", "labelW": 250, "items": pairs},
                "funnel": {"type": "hBars", "caption": "From videos to independently checked transcripts.", "labelW": 260, "items": funnel},
                "routes": {"type": "hBars", "caption": "The 55 patterns, grouped by what you want to do.", "labelW": 330, "items": routes},
                "jobs10": {"type": "hBars", "caption": f"The ten jobs found in the most of the {N_REV} read speeches.", "labelW": 230, "items": jobs[:10]},
            }}


SENTENCES = [
    ("1 · A small set of jobs", "Great speeches reuse a small set of communication jobs.",
     f"Reading {N_REV} transcripts line by line found {N_FUNC:,} moves. They group into {N_JOBS} jobs, such as opening, telling a story and closing.", "findings/jobs.html", "See the 18 jobs"),
    ("2 · Stories lead", "Stories appear in more speeches than any other job.",
     f"A story or personal experience was found in {STORY} of the {N_REV} speeches. Closings come next, in {CLOSING}.", "findings/stories.html", "See the stories finding"),
    ("3 · Practise it", "Each job has a short form you can practise on a listener.",
     f"For example, an opening: {JOB['opening']['copyable_form']} Then ask a listener to say back the point.", "findings/practice.html", "See how to practise"),
]
DOORS = [
    ("puzzle", "Finding 1", "What do speeches actually do?", f'{N_JOBS} jobs, counted across {N_REV} speeches. <a href="findings/jobs.html">See the jobs →</a>'),
    ("books", "Finding 2", "Why do stories matter so much?", f'Stories appear in {STORY} speeches. <a href="findings/stories.html">See the finding →</a>'),
    ("pencil-check", "Finding 3", "How do I practise a move?", 'A short form, then a listener check. <a href="findings/practice.html">See the loop →</a>'),
    ("shield-check", "How sure", "Are these proven rules?", 'No. They are ideas to test. <a href="findings/how-sure.html">See the limits →</a>'),
    ("route", "Seven problems", "I have a talk next week. Where do I start?", 'Pick your speaking problem. <a href="start.html">Open the seven lessons →</a>'),
    ("grid-dots", "55 patterns", "I want a specific move.", 'Each with a before-and-after rewrite. <a href="patterns.html">Browse the patterns →</a>'),
    ("presentation", "Slides", "Can I present this?", 'Slides with notes, PDF and PowerPoint. <a href="presentation/index.html">See the slides →</a>'),
    ("player-play", "Video", "Can I just watch it?", 'The slides read aloud, with captions. <a href="video/index.html">Watch the video →</a>'),
    ("share", "Share", "How do I send this?", 'One link, QR codes and every download. <a href="share/index.html">Share it →</a>'),
]
DEMO = [
    ("0:00 · The question", "Open with the question.", "Read the question at the top of the big picture.", f"<b>Say:</b> “{QUESTION}”"),
    ("0:30 · Three findings", "Read the three sentences.", "Scroll to the three sentences.", "<b>Say:</b> “A small set of jobs; stories lead; a form you can practise.”"),
    ("1:30 · The jobs", "Show the jobs chart.", "Open finding 1.", f"<b>Say:</b> “Stories in {STORY} speeches, closings in {CLOSING}.”"),
    ("2:30 · One lesson", "Open a speaking problem.", "Open Seven problems, then pick one.", "<b>Say:</b> “Four steps, an example, an exercise and a check.”"),
    ("3:30 · How sure", "Close on the limits.", "Open How sure.", "<b>Say:</b> “Read once by us; not yet checked by anyone else.”"),
]
LANDING_ART = [("1 · JOBS", f"{N_JOBS} jobs", f"{N_FUNC:,} moves in", f"{N_REV} speeches"), ("2 · STORIES", f"In {STORY} speeches", "more than any", "other job"),
               ("3 · PRACTISE", "A short form", "say it, then ask", "a listener"), ("HOW SURE", "Ideas to test", "read once by us;", "not yet checked")]


def sents(t):
    return [s for s in re.split(r"(?<=[.?!])\s+(?=[A-Z“‘\"'(0-9])", str(t).strip()) if s]


def plain(t):
    """The text with each long sentence replaced by its hand-written shorter version from plain.py."""
    out = []
    for s in sents(t):
        out.append(PLAIN.get(s, s))
    return " ".join(out)


def as_list(v):
    if isinstance(v, list):
        return v
    if isinstance(v, str) and v.startswith("["):
        try:
            return ast.literal_eval(v)
        except Exception:
            pass
    return [v]


def para(t):
    return "".join(f"<p>{esc(s)}</p>" for s in [plain(t)])


def bullets(t, cls="tick-list"):
    return f'<ul class="{cls}">' + "".join(f"<li>{esc(s)}</li>" for s in sents(plain(t))) + "</ul>"


def numbered(t):
    return '<ol class="lesson-steps">' + "".join(f"<li><p>{esc(s)}</p></li>" for s in sents(plain(t))) + "</ol>"


def warn(t):
    """A failure case shown as a short 'What can go wrong' line, without repeating that label inside the text."""
    s = re.sub(r"^(Example of what can go wrong|What can go wrong|Invented failure|An invented teaching counterexample|An invented teaching example):\s*", "", plain(t))
    return f'<p class="be-careful"><b>What can go wrong:</b> {esc(s[:1].upper() + s[1:])}</p>'


def lowfirst(s):
    return s[:1].lower() + s[1:] if s[:2] != "I " else s


def head(rel, eyebrow, title, sub, art, crumb=None):
    b = "../" * rel.count("/")
    cr = f'<nav class="crumbs" aria-label="You are here"><a href="{b}course-map.html">{MAP_LABEL}</a>' + (f'<span aria-hidden="true">›</span><a href="{b}{crumb[0]}">{esc(crumb[1])}</a>' if crumb else "") + "</nav>"
    back = crumb or ("index.html", "The big picture")
    return f'<div class="lm-head"><div class="hj-heading">{cr}<a class="back-button" href="{b}{back[0]}">← <span>{esc(back[1])}</span></a><p class="eyebrow">{esc(eyebrow)}</p><h1 id="page-title">{esc(title)}</h1><p class="hj-sub">{esc(sub)}</p></div><div class="hj-art" data-art="{art}"></div></div>'


def pager(rel, prev, nxt, back=("course-map.html", MAP_LABEL)):
    def pg(t, kind, cls):
        if not t:
            return f'<span class="{cls} empty"></span>'
        return f'<a class="{cls}" href="{os.path.relpath(t, os.path.dirname(rel) or ".")}"><span class="pg-k">{kind}</span><span class="pg-t">{esc(MAP_BLURBS.get(t, (t,))[0])}</span></a>'
    b = "../" * rel.count("/")
    return f'<nav class="pager" aria-label="Previous and next">{pg(prev, "← Previous", "prev")}<a class="map" href="{b}{back[0]}"><span class="pg-k">Back to</span><span class="pg-t">{esc(back[1])}</span></a>{pg(nxt, "Next →", "next")}</nav>'


def page(kit, rel, title, desc, inner):
    kit.write(rel, f"{title} · {NAME}", desc, f'    <section class="screen active landing" aria-labelledby="page-title">\n{inner}\n    </section>')


def landing(kit):
    k = kit
    found = "".join(f'<li><p class="lp-k">{a}</p><h3>{h}</h3><p class="lp-pain evidence-line">{e}</p><p class="lp-fix"><a href="{href}">{link} →</a></p></li>' for a, h, e, href, link in SENTENCES)
    k.write("index.html", f"{NAME} · a study of {N_REV} speeches", f"{QUESTION} {N_REV} speech transcripts read line by line: {N_JOBS} jobs, seven lessons, 55 patterns, slides and a short video.", f"""    <section id="home" class="screen active landing" aria-labelledby="home-title">
      <div class="landing-hero">
        <div class="landing-hero-text">
          <p class="landing-kicker">A research study · {N_VID} speech videos · {N_REV} read in full</p>
          <h1 id="home-title">{QUESTION}</h1>
          <p class="landing-lede">We read {N_REV} speech transcripts from start to end, {N_SEG:,} captions in all. Speakers range from Tom Cruise to Kangana Ranaut. We marked what each part of each speech was doing. <b>Here is what we found, in three sentences.</b></p>
          <div class="landing-actions"><a class="button primary" href="#found">The three findings <span aria-hidden="true">→</span></a><a class="button secondary" href="{START_HREF}">Fix a speaking problem</a></div>
          <p class="landing-try-note">Also as <a href="presentation/index.html">slides</a> and a <a href="video/index.html">short video</a>, all on <a href="share/index.html">one page to share</a>.</p>
        </div>
        {k.landing_art(LANDING_ART)}
      </div>
      <section class="landing-problems no-swipe" aria-labelledby="who-title">
        <h2 class="landing-subhead" id="who-title">Who this is for, and what you can do with it</h2>
        <div class="who-for">
          <div><b>Who it is for</b><p>Anyone preparing a talk, a toast, a meeting update or an answer to a hard question.</p></div>
          <div><b>What you need first</b><p>Nothing. Bring one talk you have to give.</p></div>
          <div><b>What you can do with it</b><p>Pick a problem, learn one move, practise it, and check it with a listener.</p></div>
        </div>
      </section>
      <section class="landing-problems" id="found" aria-labelledby="found-title">
        <h2 class="landing-subhead" id="found-title">The whole study in three sentences</h2>
        <p class="lp-lead">Each sentence stands on its own. The line under it gives the evidence.</p>
        <ol aria-label="Three findings" tabindex="0">{found}</ol>
      </section>
      <section class="landing-problems no-swipe" aria-labelledby="path-title">
        <h2 class="landing-subhead" id="path-title">The study in five steps: the question, the jobs, the stories, practice, the limits</h2>
        <p class="lp-lead">Follow it left to right the first time.</p>
        <div class="method-figure"><div class="loop-wide" data-art="path"></div><div class="loop-tall" data-art="pathTall"></div></div>
      </section>
      <h2 class="landing-subhead">Stories and closings are the jobs found in the most speeches</h2>
      {k.chart('jobs', 'Speeches containing each job', f"Stories in {STORY}, closings in {CLOSING}, of {N_REV}.", "A job is what a part of a speech does for the listener, such as opening, explaining or asking.", "Found by one reading of each transcript; not yet checked by others.")}
      {k.chart('pairs', 'Jobs found together', f"Story and closing appear together in {SC_PAIR} speeches.", "Darker bars are pairs that include a story.", "Being in the same speech does not show one move causes the other.")}
      <section class="landing-problems no-swipe" aria-labelledby="method-title">
        <h2 class="landing-subhead" id="method-title">How a speech becomes a lesson: video, transcript, a full reading, a job, a lesson</h2>
        <figure class="course-fig"><div class="loop-wide" data-art="flow:method"></div><div class="loop-tall" data-art="flowTall:method"></div><figcaption>{FLOWS['method'][0]}</figcaption></figure>
      </section>
      <section class="landing-more" id="doors" aria-labelledby="doors-title">
        {k.section_head('doors-title', 'Where do you want to go next?', 'Pick the question you have.', 'trio:speakerphone,pencil-check,ear')}
        {k.grid(DOORS)}
      </section>
      <div class="landing-facts">
        <div class="landing-fact"><h2>Every example links to the exact moment in the speech</h2><p>Each quote keeps its video and time stamp, so you can check it yourself.</p></div>
        <div class="landing-fact landing-fact-not"><h2>Ideas to practise, not proven rules</h2><p>No pattern here has been shown to work on audiences yet. <a href="findings/how-sure.html">How sure we are</a>.</p></div>
      </div>
    </section>""")
    finding_pages(kit)
    chapter_pages(kit)
    pattern_pages(kit)
    tools_page(kit)


def example_html(j, n=1):
    out = []
    for ex in j["examples"][:n]:
        q = ex["caption_text"]
        q = q if len(q) < 320 else q[:317].rsplit(" ", 1)[0] + "…"
        out.append(f'<blockquote class="say-back verbatim"><p>“{esc(q)}”</p><p class="landing-note"><a href="{esc(ex["source_url"])}">{esc(ex["title"])}</a></p></blockquote>')
    return "".join(out)


def finding_pages(kit):
    k = kit
    cards = "".join(f'<li><p class="lm-k">{JOB_LABEL[j["job"]]} · {j["recurrence"]["video_count"]} speeches</p><p>{esc(j["problem"])}</p></li>' for j in BYV)
    forms = "".join(f'<li><p class="lm-k">{JOB_LABEL[j["job"]]}</p><p>{esc(j["copyable_form"])}</p></li>' for j in BYV)
    gates = "".join(f"<li>{esc(g[:1].upper() + g[1:])}.</li>" for g in GATES[:6])
    P = {}
    P["findings/jobs.html"] = ("Finding 1 · A small set of jobs", "Great speeches reuse a small set of communication jobs",
        f"Reading {N_REV} transcripts found {N_FUNC:,} moves. They group into {N_JOBS} jobs.", "trio:puzzle,speakerphone,file-text", f"""
      <section class="landing-problems answer"><p class="lp-energy"><b>In one line:</b> every part of a speech does a job for the listener. The same {N_JOBS} jobs come up again and again.</p></section>
      {k.chart('jobs', 'Speeches containing each job', f"Stories ({STORY}) and closings ({CLOSING}) lead.", "A job is what a part of a speech does: open, explain, ask, give credit, close.", "Each speech can contain many jobs.")}
      <h2 class="landing-subhead">Each job solves one listener problem</h2>
      <p class="lp-lead">Each card names a job and the problem it solves, ordered by how many speeches contain it.</p>
      <ul class="idea-cards">{cards}</ul>""")
    P["findings/stories.html"] = ("Finding 2 · Stories lead", "Stories appear in more speeches than any other job",
        f"A story or personal experience was found in {STORY} of the {N_REV} speeches.", "trio:books,map-pin,refresh", f"""
      <section class="landing-problems answer"><p class="lp-energy"><b>In one line:</b> speakers make ideas concrete with a scene from a life. They often pair it with a closing: both appear in {SC_PAIR} speeches.</p></section>
      <h2 class="landing-subhead">A story makes an idea concrete without proving it</h2>
      <ul class="tick-list"><li>The job: {esc(lowfirst(JOB['story_or_personal_experience']['problem']))}</li><li>The form: {esc(lowfirst(JOB['story_or_personal_experience']['copyable_form']))}</li></ul>
      {example_html(JOB['story_or_personal_experience'])}
      {k.chart('pairs', 'Jobs found together', f"Story and closing share {SC_PAIR} speeches.", "Darker bars are pairs that include a story.", "Being in the same speech does not show one move causes the other.")}
      {k.bridge('Practise it:', 'the lesson on using a story to show what changed.', '../start/change.html', 'Open the lesson')}""")
    P["findings/practice.html"] = ("Finding 3 · Practise it", "Each job has a short form you can practise on a listener",
        "Draft with the form, say it aloud, ask a listener to say back your point, then revise.", "trio:pencil-check,speakerphone,ear", f"""
      <section class="landing-problems answer"><p class="lp-energy"><b>In one line:</b> do not copy a speaker's words. Copy the job's shape, then test it on a real listener.</p></section>
      <figure class="course-fig"><div class="loop-wide" data-art="flow:practice"></div><div class="loop-tall" data-art="flowTall:practice"></div><figcaption>{FLOWS['practice'][0]}</figcaption></figure>
      <div class="worked-box"><p class="lm-k">Worked example</p><h3>An opening, step by step</h3><ol><li>The form: {esc(JOB['opening']['copyable_form'])}</li><li>Practise: {esc(plain(JOB['opening']['practice']).replace('; ask', '. Ask'))}</li><li>Check: {esc(JOB['opening']['self_check'])}</li></ol><p class="be-careful"><b>Be careful:</b> {esc(JOB['opening']['non_fit'])}</p></div>
      <h2 class="landing-subhead">The short form for each of the {N_JOBS} jobs</h2>
      <ul class="idea-cards">{forms}</ul>""")
    P["findings/how-sure.html"] = ("How sure are we?", "These are ideas to practise, not proven rules",
        f"{N_REV} transcripts were read once, in full, by this project. No reading has yet been checked by an independent reviewer.", "trio:shield-check,alert-triangle,eye", f"""
      <section class="landing-problems answer"><p class="lp-energy"><b>In one line:</b> trust the examples, which link to the exact moment. Treat the jobs and forms as ideas to test.</p></section>
      <figure class="course-fig"><div class="loop-wide" data-art="flow:funnel"></div><div class="loop-tall" data-art="flowTall:funnel"></div><figcaption>{FLOWS['funnel'][0]}</figcaption></figure>
      {k.chart('funnel', 'From videos to checked readings', f"{N_REV} read; 0 checked by others yet.", f"Some videos had no usable words. {N_VID - N_TX} of {N_VID} have no usable transcript.", "From research/corpus-overview.json and end-to-end-status.json.")}
      <h2 class="landing-subhead">Four limits to keep in mind</h2>
      <ul class="idea-cards"><li><p class="lm-k">One reader</p><p>Each transcript was read once by this project. Nobody else has checked the labels yet.</p></li>
      <li><p class="lm-k">Counts are not effects</p><p>A job appearing often does not mean it works on audiences.</p></li>
      <li><p class="lm-k">Captions, not voices</p><p>The words come from captions. Tone, timing and gesture are only partly checked.</p></li>
      <li><p class="lm-k">Not imitation</p><p>Copy the shape of a move, never a speaker's identity or words.</p></li></ul>
      <h2 class="landing-subhead">The checks still to do before anything counts as proven</h2>
      <ul class="tick-list">{gates}</ul>""")
    for i, rel in enumerate(FINDINGS):
        e, h, s, art, body = P[rel]
        page(kit, rel, h, s, f"{head(rel, e, h, s, art)}{body}\n      {pager(rel, FINDINGS[i - 1] if i else None, FINDINGS[i + 1] if i + 1 < len(FINDINGS) else 'start.html')}")


def chapter_pages(kit):
    k = kit
    cards = "".join(f'<li><div class="lm-top"><span class="lm-icon" data-icon="{CH_FLOW[c["id"]][0][0]}"></span><p class="lm-k">Problem {i + 1}</p></div><h3><a href="start/{c["id"]}.html">{esc(c["title"])}</a></h3><p>{esc(c["question"])}</p></li>' for i, c in enumerate(CHAPTERS))
    page(kit, "start.html", "Seven speaking problems", "Pick the speaking problem you have; each lesson gives the move, four steps, an example and a check.",
         f"""{head('start.html', 'Seven speaking problems', 'Pick the speaking problem you have, and fix it in four steps', 'Each lesson gives the move, four steps, a worked example, an exercise and a check.', 'trio:route,speakerphone,checklist')}
      <ul class="lm-grid">{cards}</ul>
      {pager('start.html', 'findings/how-sure.html', 'start/' + CHAPTERS[0]['id'] + '.html')}""")
    for i, c in enumerate(CHAPTERS):
        rel = f"start/{c['id']}.html"
        ex = LESSONS[as_list(c["example_keys"])[0]]
        pats = "".join(f'<li><p class="lm-k">{esc(ROUTE_OF[p])}</p><p><a href="../patterns/{p}.html">{esc(LESSONS[p]["title"])}</a></p></li>' for p in as_list(c["pattern_ids"]))
        method = '<ol class="lesson-steps">' + "".join(f"<li><p>{esc(plain(m))}</p></li>" for m in as_list(c["method"])) + "</ol>"
        first = sents(plain(c["principle"]))
        body = f"""{head(rel, f'Speaking problem {i + 1} of {len(CHAPTERS)}', c['title'], c['question'], 'trio:' + ','.join(s[0] for s in CH_FLOW[c['id']][:3]), ('start.html', 'Seven problems'))}
      <article class="prose">
      <h2>{esc(first[0].rstrip('.'))}</h2>
      {''.join(f'<p>{esc(s)}</p>' for s in first[1:])}
      <figure class="course-fig"><div class="loop-wide" data-art="flow:ch-{c['id']}"></div><div class="loop-tall" data-art="flowTall:ch-{c['id']}"></div><figcaption>{esc(c['title'])}, in four steps.</figcaption></figure>
      <h2>Do it in four steps</h2>{method}
      <div class="worked-box"><p class="lm-k">Worked example · {esc(ex['worked_title'])}</p><h3>{esc(ex['title'])}</h3>
      <p><b>Before:</b> {esc(plain(ex['before']))}</p><p><b>After:</b> {esc(plain(ex['after']))}</p><p><b>Why it works:</b> {esc(plain(ex['worked_explanation']))}</p></div>
      <h2>Try it yourself</h2>{numbered(c['exercise'])}
      <h2>Check your draft</h2>{bullets(c['check'])}
      {warn(c['failure_case'])}
      <details class="drills"><summary><p class="lm-k">The evidence</p><strong>What the source speeches can and cannot show</strong><span class="drill-more">Open for the limits of the evidence behind this lesson.</span></summary><div class="drill-body">{para(c['boundary'])}</div></details>
      <h2>Patterns for this problem</h2><ul class="idea-cards">{pats}</ul>
      </article>
      {pager(rel, f"start/{CHAPTERS[i - 1]['id']}.html" if i else 'start.html', f"start/{CHAPTERS[i + 1]['id']}.html" if i + 1 < len(CHAPTERS) else 'patterns.html', ('start.html', 'Seven problems'))}"""
        page(kit, rel, c["title"], c["question"], body)


def pattern_pages(kit):
    groups = []
    for name, lead, ids in READING_ROUTES:
        items = "".join(f'<li><p class="lm-k">{esc(P55[p]["category"].replace("_", " ")) if p in P55 else ""}</p><h3><a href="patterns/{p}.html">{esc(LESSONS[p]["title"])}</a></h3><p>{esc(sents(plain(LESSONS[p]["principle"]))[0])}</p></li>' for p in ids)
        gid = re.sub(r"[^a-z]+", "-", name.lower()).strip("-")
        groups.append(f'<section class="map-group" aria-labelledby="{gid}"><h2 class="landing-subhead" id="{gid}">{esc(name)}</h2><p class="lp-lead">{esc(plain(lead))}</p><ul class="lm-grid">{items}</ul></section>')
    page(kit, "patterns.html", "55 patterns", "55 moves found in real speeches, grouped by what you want to do.", f"""{head('patterns.html', '55 patterns', '55 moves from real speeches, grouped by what you want to do', 'Each pattern gives the move, a before-and-after rewrite, an exercise, a check and a warning.', 'trio:grid-dots,pencil-check,checklist')}
      {kit.chart('routes', 'Patterns per group', 'Six groups, from explaining to asking for a next step.', 'Pick the group that matches what you want your talk to do.', 'Each pattern sits in one group.')}
      {''.join(groups)}
      {pager('patterns.html', 'start/' + CHAPTERS[-1]['id'] + '.html', 'patterns/' + ORDER[0] + '.html')}""")
    for i, pid in enumerate(ORDER):
        L = LESSONS[pid]
        rel = f"patterns/{pid}.html"
        pr = sents(plain(L["principle"]))
        ex1 = sents(plain(L["exercise"]))
        ev = P55.get(pid, {})
        src = f'<p><b>Source:</b> {esc(L["source_title"])} (<a href="{GH}{esc(L["source_writeup"])}">the full reading</a>).</p>' + "".join(f"<p>{esc(plain(x))}</p>" for x in as_list(L["source_reading"])) + f'<p class="landing-note">{esc(plain(L["source_passages"]))}</p>'
        more = f"<h3>Use it in your own talk</h3>{para(L['transfer'])}<h3>Variations for different audiences</h3><ul>" + "".join(f"<li>{esc(plain(v))}</li>" for v in as_list(L["variations"])) + "</ul>"
        count = f'<p class="landing-note">Word matches for this pattern: {ev["canonical_video_count"]} of the {N_REV} read speeches. This counts words, not quality.</p>' if ev else ""
        body = f"""{head(rel, 'Pattern · ' + ROUTE_OF[pid], L['title'], sents(plain(L['problem']))[0], 'trio:speakerphone,pencil-check,checklist', ('patterns.html', '55 patterns'))}
      <article class="prose">
      <h2>When you need it</h2>{para(L['problem'])}
      <h2>{esc(pr[0].rstrip('.'))}</h2>{''.join(f'<p>{esc(s)}</p>' for s in pr[1:])}
      <div class="worked-box"><p class="lm-k">Worked example</p><h3>{esc(L['worked_title'])}</h3>
      <p><b>Before:</b> {esc(plain(L['before']))}</p><p><b>After:</b> {esc(plain(L['after']))}</p><p><b>Why it works:</b> {esc(plain(L['worked_explanation']))}</p></div>
      <h2>Try it yourself, step by step</h2><ol class="lesson-steps">{''.join(f'<li><p>{esc(s)}</p></li>' for s in ex1)}</ol>
      <h2>Check your draft</h2>{bullets(L['self_check'])}
      {warn(L['failure_case'])}
      {count}
      <details class="drills"><summary><p class="lm-k">The source and more</p><strong>The speech this comes from, and ways to adapt it</strong><span class="drill-more">Open for the source reading, its passages, and variations for other audiences.</span></summary><div class="drill-body">{src}{more}</div></details>
      </article>
      {pager(rel, f"patterns/{ORDER[i - 1]}.html" if i else 'patterns.html', f"patterns/{ORDER[i + 1]}.html" if i + 1 < len(ORDER) else 'tools.html', ('patterns.html', '55 patterns'))}"""
        page(kit, rel, L["title"], sents(plain(L["problem"]))[0], body)


TOOLS = [
    ("speaking-patterns-fieldbook.html", "The Speaking Patterns Fieldbook", "The full book: seven problems and 55 entries on one long page, with a PDF."),
    ("amazing-presentation-patterns.html", "Pattern browser", "Filter the 55 patterns by theme and draft a talk."),
    ("presentation-builder.html", "Presentation builder", "Pick a talk shape and up to three moves; export an outline."),
    ("unified-pattern-library.html", "Unified pattern library", "All 55 patterns plus 19 candidates from other sources."),
    ("communication-job-practice.html", "Job practice", "Practise the 18 jobs with prompts and checks."),
    ("evidence-browser.html", "Evidence browser", "Search the exact caption evidence."),
    ("stakeholder-tutorial.html", "Stakeholder tutorial", "How the speech-learning system works, for decision makers."),
    ("blinded-review-packet.html", "Blinded review packet", "For independent reviewers: label passages without seeing ours."),
    ("recovered-pattern-independent-review.html", "Recovered-pattern review", "For reviewers: check machine-found pattern matches."),
    ("external-review-gate-index.html", "Review gates", "Which independent checks are open and how to run them."),
]


def tools_page(kit):
    items = "".join(f'<li><p class="lm-k">{esc(f)}</p><h3><a href="{GH}writeups/{f}">{esc(t)}</a></h3><p>{esc(d)}</p></li>' for f, t, d in TOOLS)
    page(kit, "tools.html", "Research tools", "The interactive browsers, builders and review workbooks in the repository.", f"""{head('tools.html', 'Research tools', 'The browsers, builders and review workbooks behind the study', 'These pages live in the writeups folder of the repository. Download the repository and open them in a browser.', 'trio:settings,file-text,checklist')}
      <ul class="lm-grid">{items}</ul>
      <p class="be-careful"><b>Be careful:</b> these are working research tools. They keep their own look, and some are very large files.</p>
      {pager('tools.html', 'patterns/' + ORDER[-1] + '.html', None)}""")


def page_hook(kit, rel, soup, main, info):
    pass


def slides(kit):
    k = kit
    out = []

    def slide(key, alt, body, notes, cls=""):
        out.append({"key": key, "alt": alt, "body": body, "notes": notes, "cls": cls})

    def hd(eyebrow, title, sub=""):
        s = f'<p class="hj-sub">{sub}</p>' if sub else ""
        return f'<div class="lm-head"><div class="hj-heading"><p class="eyebrow">{eyebrow}</p><h1>{title}</h1>{s}</div></div>'

    def cards(items, cls=""):
        return f'<section class="landing-problems {cls}"><ol>' + "".join(f'<li><p class="lp-k">{a}</p><h3>{h}</h3><p class="lp-pain">{b}</p></li>' for a, h, b in items) + "</ol></section>"

    def flow(key, cap):
        return f'<figure class="course-fig"><div class="loop-wide" data-art="flow:{key}"></div><figcaption>{cap}</figcaption></figure>'

    st = JOB["story_or_personal_experience"]
    slide("cover", QUESTION, f"""<div class="landing-hero"><div class="landing-hero-text"><p class="landing-kicker">A research study · {N_REV} speeches read in full</p><h1>{QUESTION}</h1></div>{k.landing_art(LANDING_ART)}</div>""",
          f"This study read {N_REV} speech transcripts from start to end. It asks one question. What do great speeches actually do, move by move, and how can you practise those moves yourself?")
    slide("three", "The whole study in three sentences.", f"{hd('The whole study', 'In three sentences.')}{cards([(a, h, e) for a, h, e, _, _ in SENTENCES], 'found3')}",
          "Here is the whole study in three sentences. One: great speeches reuse a small set of communication jobs. Two: stories appear in more speeches than any other job. Three: each job has a short form you can practise on a listener.")
    slide("method", "How a speech becomes a lesson.", f"{hd('How we did it', 'Every part of every speech, read in context.', f'{N_VID} videos; {N_TX} with usable transcripts; {N_REV} read in full.')}{flow('method', FLOWS['method'][0])}",
          f"First, how it was done. We started from a fixed list of {N_VID} speech videos. {N_TX} had transcripts with usable words. We read each one in full, {N_SEG:,} captions in all, and marked what each part of the speech was doing for the listener.")
    slide("jobs", f"{N_JOBS} jobs; stories and closings lead.", f"{hd('1 · A small set of jobs', f'{N_JOBS} jobs do most of the work.')}{k.chart('jobs10', 'The ten most common jobs', f'Stories {STORY}, closings {CLOSING}.', 'A job is what a part of a speech does for the listener.', f'Of {N_REV} speeches; all {N_JOBS} on the website.')}",
          f"Finding one. The reading found {N_FUNC:,} separate moves. They group into {N_JOBS} jobs: opening, closing, asking a question, telling a story, giving credit, and so on. A job is simply what a part of a speech does for the listener.")
    slide("stories", f"Stories appear in {STORY} of {N_REV} speeches.", f"{hd('2 · Stories lead', 'Stories appear in more speeches than any other job.')}{k.chart('pairs', 'Jobs found together', f'Story and closing: {SC_PAIR} speeches.', 'Darker bars include a story.', 'Together does not mean one causes the other.')}",
          f"Finding two. Stories lead. A story or personal experience appears in {STORY} of the {N_REV} speeches, more than any other job. Speakers often pair it with a closing: both appear in {SC_PAIR} speeches. A story makes an idea concrete. It does not prove the idea.")
    slide("story-form", "The story form: a bounded scene, what it changed, what it cannot prove.", f"""{hd('2 · Stories lead', 'A story makes an idea concrete without proving it.')}{cards([('The job', 'Make it concrete', esc(st['problem'])), ('The form', 'Three parts', esc(st['copyable_form'])), ('The check', 'Ask a listener', esc(st['self_check']))])}""",
          "Here is the story form. Give a bounded scene. Say what it changed or what it illustrates. Then say what it cannot prove. The check: can a listener separate the event, the interpretation and the limit?")
    slide("practice", "The practice loop: draft, say it, ask a listener, revise.", f"{hd('3 · Practise it', 'Copy the shape, not the speaker.')}{flow('practice', FLOWS['practice'][0])}",
          "Finding three. Each job has a short form you can practise. Draft with the form. Say it aloud once. Ask a listener to say back your point. Then fix what they missed. Copy the shape of the move, never the speaker's words or identity.")
    op = JOB["opening"]
    slide("opening", "Worked example: an opening.", f"""{hd('3 · Worked example', 'An opening in three moves.')}<div class="worked-box"><h3>{esc(op['copyable_form'])}</h3><p><b>Check:</b> {esc(op['self_check'])}</p><p class="be-careful"><b>Be careful:</b> {esc(op['non_fit'])}</p></div>""",
          f"For example, an opening. Name the room or question. State why it matters. Preview the route. Then check: can a listener state the situation and the purpose without guessing? And be careful. Do not force a formal opening into a fast response or a conversation that is already under way.")
    slide("problems", "Seven speaking problems, each with a four-step lesson.", f"{hd('Use it', 'Seven speaking problems, four steps each.')}<div class=\"grid4\">{k.grid([(CH_FLOW[c['id']][0][0], f'Problem {i + 1}', esc(c['title']), '') for i, c in enumerate(CHAPTERS[:4])])}</div><div class=\"grid4\">{k.grid([(CH_FLOW[c['id']][0][0], f'Problem {i + 5}', esc(c['title']), '') for i, c in enumerate(CHAPTERS[4:])])}</div>",
          "To use this, start from your problem. There are seven: help the audience know where you are going, make an idea easier to picture, use a story to show what changed, answer hard questions, show who did the work, build connection without putting people on the spot, and ask for a next step people can take.", "dense")
    slide("patterns", "55 patterns in six groups.", f"{hd('Go deeper', '55 patterns, each with a before-and-after rewrite.')}{k.chart('routes', 'Patterns per group', 'Six groups.', 'Each has the move, an example, an exercise, a check.', 'All drawn from the speeches.')}",
          "For a specific move, there are 55 patterns in six groups. Each pattern gives the move, a before-and-after rewrite, an exercise, a check, and a warning about how it can go wrong.")
    slide("sure", "How sure: ideas to practise, not proven rules.", f"{hd('How sure are we?', 'Ideas to test, not proven rules.')}{flow('funnel', FLOWS['funnel'][0])}",
          f"How sure are we? Each of the {N_REV} transcripts was read once, by this project. No independent reviewer has checked the labels yet, and no pattern has been tested on audiences. So treat every job and form as an idea to test. The examples link to the exact moment, so you can check them.")
    slide("start", "Where to start: pick one problem, practise one move, ask one listener.", f"""{hd('Your turn', 'Pick one problem. Practise one move. Ask one listener.')}<div class="method-figure"><div class="loop-wide" data-art="path"></div></div>""",
          "Your turn. Pick one problem from your next talk. Practise one move from its lesson. Say it to one listener and ask them to say back your point. Everything is linked from the big picture page.")
    return out


def spoken(text):
    return text.replace("4,016", "four thousand and sixteen").replace("102,816", "one hundred and two thousand, eight hundred and sixteen")
