"""Writes README.md, how-to-apply.md and data/employers.csv from the live list at nursingjobs.now/icims-outage-hospital-job-sites.

That page opens every job site once an hour, so this file never judges a site itself: it copies the page's own list, and
stops (exit 1, nothing written) when it cannot read all of it. Run by the workflow of this repository every three hours.
"""
import csv, datetime, io, json, os, re, sys, urllib.request

PAGE = "https://nursingjobs.now/icims-outage-hospital-job-sites"
TAG = "?utm_source=github&utm_medium=list&utm_campaign=icims-outage"
STATES = dict(l.split(":") for l in """Alabama:AL|Alaska:AK|Arizona:AZ|Arkansas:AR|California:CA|Colorado:CO|Connecticut:CT|Delaware:DE|District of Columbia:DC|Florida:FL|Georgia:GA|Hawaii:HI|Idaho:ID|Illinois:IL|Indiana:IN|Iowa:IA|Kansas:KS|Kentucky:KY|Louisiana:LA|Maine:ME|Maryland:MD|Massachusetts:MA|Michigan:MI|Minnesota:MN|Mississippi:MS|Missouri:MO|Montana:MT|Nebraska:NE|Nevada:NV|New Hampshire:NH|New Jersey:NJ|New Mexico:NM|New York:NY|North Carolina:NC|North Dakota:ND|Ohio:OH|Oklahoma:OK|Oregon:OR|Pennsylvania:PA|Rhode Island:RI|South Carolina:SC|South Dakota:SD|Tennessee:TN|Texas:TX|Utah:UT|Vermont:VT|Virginia:VA|Washington:WA|West Virginia:WV|Wisconsin:WI|Wyoming:WY""".split("|"))


def read():
    asked = urllib.request.Request(PAGE, headers={"User-Agent": "NursingJobsNow-list/1.0 (+https://nursingjobs.now)"})
    with urllib.request.urlopen(asked, timeout=60) as answer:
        return answer.read().decode("utf-8")


def rows(html):
    """The list the page hands its own search box, whole."""
    told = "".join(json.loads(f'"{part}"') for part in re.findall(r'self\.__next_f\.push\(\[1,"((?:[^"\\]|\\.)*)"\]\)', html))
    decoder, found = json.JSONDecoder(), {}
    for at in re.finditer(r'\{"slug":"', told):
        try:
            row, _ = decoder.raw_decode(told, at.start())
        except ValueError:
            continue
        if {"slug", "name", "state", "status", "find"} <= set(row):
            found.setdefault(row["slug"], row)
    return list(found.values())


def text(html, pattern):
    hit = re.search(pattern, html, re.S)
    return re.sub(r"\s+", " ", re.sub(r"<!-- -->|<[^>]+>", "", hit.group(1))).replace("&#x27;", "'").replace("&amp;", "&").strip() if hit else ""


def states(row):
    # The search words end with "<State> <CODE>" for each state the employer hires in.
    return [code for name, code in STATES.items() if f" {name} {code}" in f' {row["find"]}']


def cell(words):
    return re.sub(r"\s+", " ", words or "").replace("|", "\\|")


def where(row):
    held = states(row)
    return ", ".join(held) if len(held) <= 8 else f"{len(held)} states"


def link(row):
    return f'[{cell(row["name"])}](https://nursingjobs.now/employers/{row["slug"]}{TAG})'


html = read()
listed = rows(html)
checked = text(html, r"tracking-\[0\.18em\] text-primary\">Checked (.*?)</p>")
lead = text(html, r"</h1><p[^>]*>(.*?)</p>")
down = [r for r in listed if r["state"] == "down" and not r.get("applyOnly")]
back = [r for r in listed if r["state"] == "back"]
cannot_apply = [r for r in listed if r["state"] == "down" and r.get("applyOnly")]
if len(listed) < 200 or not checked or not lead:
    sys.exit(f"the page gave {len(listed)} employers, checked '{checked}': nothing written")
notices = [r for r in down + cannot_apply if (r.get("says") or {}).get("how")]
jobs = lambda r: f'{r["jobs"]:,}' if r.get("jobs") else ""
# What becomes of an application already sent, said twice below (iCIMS's update of December 29, 4:30 PM ET).
APPLIED = ("- iCIMS said on December 29 that it expects to restore its data as it was on December 16, so an application sent on December 17, "
           "before the shutdown, may be missing. Neither you nor the hospital can open any application there until access returns.")

out = io.StringIO()
say = lambda *lines: out.write("\n".join(lines) + "\n")
say("# iCIMS outage: which hospital job sites are down, and how to apply now", "",
    f"**{lead}**", "",
    f"Checked {checked}. Live list, with a search by hospital or state and one email when your hospital's job site is back: "
    f"**[nursingjobs.now/icims-outage-hospital-job-sites]({PAGE}{TAG})**", "",
    "iCIMS is the hiring system behind many hospitals' careers pages. It took its products offline on December 17, 2026 while it "
    "looks into a possible security incident. The hospitals are still hiring: only the page where you read jobs and apply is offline.", "",
    f"The same as an article, by state: [{len(notices)} employers that say how to apply now](how-to-apply.md).", "")
if back:
    say(f"## Back ({len(back)})", "", "| Employer | States | Status |", "|---|---|---|",
        *[f'| {link(r)} | {where(r)} | {cell(r["status"])} |' for r in back], "")
if notices:
    say(f"## Hospitals that say how to apply now ({len(notices)})", "",
        "Each employer's own words, read on its own website.", "",
        "| Employer | States | What its website says | How to apply now | Read on |", "|---|---|---|---|---|",
        *[f'| {link(r)} | {where(r)} | {cell(r["says"].get("quote"))} | {cell(r["says"]["how"])} | {cell(r["says"].get("site"))} |' for r in notices], "")
if cannot_apply:
    say(f"## Jobs can be read, but not applied to ({len(cannot_apply)})", "",
        "These careers pages open and list jobs, but the application itself runs on iCIMS.", "",
        "| Employer | States |", "|---|---|", *[f"| {link(r)} | {where(r)} |" for r in cannot_apply], "")
if down:
    say(f"## All healthcare job sites still down ({len(down)})", "", "| Employer | States | Open jobs before the outage |", "|---|---|---|",
        *[f"| {link(r)} | {where(r)} | {jobs(r)} |" for r in down], "")
say("Looking for a job that is open now? Our daily lists show open nursing jobs in every state, with the pay each posting states: "
    "[registered nurse](https://github.com/founden-bot/Registered-Nurse-Jobs-2027), "
    "[nurse practitioner](https://github.com/founden-bot/Nurse-Practitioner-Jobs-2027), "
    "[LPN and LVN](https://github.com/founden-bot/LPN-LVN-Jobs-2027), "
    "[CNA and patient care technician](https://github.com/founden-bot/CNA-and-Patient-Care-Tech-Jobs-2027) and "
    "[travel nurse](https://github.com/founden-bot/Travel-Nurse-Jobs-2027). Students and new graduates have two of their own: "
    "[nurse externships and student nurse jobs for summer 2027](https://github.com/founden-bot/Summer-2027-Nurse-Externships) and "
    "[new grad nurse jobs and residencies for 2027](https://github.com/founden-bot/2027-New-Grad-Nurse-Jobs).", "")
say("## If you already applied", "",
    APPLIED,
    "- If an interview or a start date is close, call the hospital's human resources office, on the number on its own website.",
    "- Job boards may hide jobs that lead to an iCIMS address, so a job that vanished from them may still be open.", "",
    "## How this is counted", "",
    "- The employers are the ones in the NursingJobs.Now directory whose careers site runs on iCIMS. It is not a list of every iCIMS customer.",
    "- Each job site is opened once an hour. It counts as back when it lists jobs again, not when its address answers.",
    "- Open jobs before the outage are what we last read there on the morning of December 17. Where the cell is empty we had no count.",
    "- This list is rewritten from the live page every three hours. The table is in [data/employers.csv](data/employers.csv).", "",
    f"Free to use with a link to [the live list]({PAGE}{TAG}) (CC BY 4.0). NursingJobs.Now is an independent job board run by O-mega Enterprise, Inc. "
    "It is not affiliated with iCIMS or with the hospitals listed. Corrections: hello@nursingjobs.now")

# THE SAME FACTS TO READ RATHER THAN LOOK UP: what each employer says to do, by state, in sentences (no tables, so the
# story reads the same wherever it is copied to).
NAME = {code: name for name, code in STATES.items()}
story = io.StringIO()
tell = lambda *lines: story.write("\n".join(lines) + "\n")
day = checked.split(",")[0]
tell("---", "title: Hospital job site down? How to apply during the iCIMS outage", "---", "",
     f"# Hospital job site down? {len(notices)} employers that still take applications during the iCIMS outage", "",
     f"{lead[0].upper()}{lead[1:]}", "",
     "The hospitals have not stopped hiring. What is offline is the page where you read their jobs and apply. iCIMS took it down "
     "itself while it looks into a possible security incident. Some hospitals have put up a short form or an email address in the meantime. "
     f"We read each hospital's own website, and these {len(notices)} say how to apply now.", "",
     f"The [live list of all {len(down) + len(back)} job sites]({PAGE}{TAG}) is checked every hour and can email you when your hospital's site is back.", "")
by_state = {}
for r in notices:
    held = states(r)
    by_state.setdefault(NAME[held[0]] if len(held) == 1 else "Several states", []).append(r)
for name in sorted((k for k in by_state if k != "Several states")) + (["Several states"] if "Several states" in by_state else []):
    tell(f"## {name}", "")
    for r in sorted(by_state[name], key=lambda r: r["name"].lower()):
        held = states(r)
        places = "" if len(held) == 1 else f' ({", ".join(NAME[c] for c in held)})' if 1 < len(held) <= 5 else f" ({len(held)} states)" if held else ""
        site = (r["says"].get("site") or "").strip()
        tell(f'- **{r["name"]}**{places}: {r["says"]["how"].rstrip(".")}.' + (f" Its website: {site}" if site else ""))
    tell("")
tell("## If your hospital is not here", "",
     "- Call the hospital and ask for nurse recruitment. Use the number on its own website, not one from a message you were sent.",
     "- Have your resume ready as one file, with your license number and state, and the job title you want.", "",
     "## If you already applied", "",
     APPLIED,
     "- If an interview or a start date is close, call human resources now.", "",
     f"Read on each employer's own website and checked {day}, {2026 if day.startswith('December') else datetime.datetime.now(datetime.timezone.utc).year}. NursingJobs.Now is an independent nursing job board run by O-mega Enterprise, Inc. "
     f"It is not affiliated with iCIMS or with the hospitals named. [See whether your hospital's job site is back]({PAGE}{TAG}).")

here = os.path.dirname(os.path.abspath(__file__))
if notices:
    with open(os.path.join(here, "how-to-apply.md"), "w", encoding="utf-8") as f:
        f.write(story.getvalue())
os.makedirs(os.path.join(here, "data"), exist_ok=True)
with open(os.path.join(here, "README.md"), "w", encoding="utf-8") as f:
    f.write(out.getvalue())
with open(os.path.join(here, "data", "employers.csv"), "w", encoding="utf-8", newline="") as f:
    table = csv.writer(f, lineterminator="\n")
    table.writerow(["employer", "states", "state_of_job_site", "status", "open_jobs_before_outage", "its_own_words", "how_to_apply_now", "read_on", "page"])
    for r in sorted(listed, key=lambda r: r["name"].lower()):
        says = r.get("says") or {}
        state = "jobs open, applying down" if r.get("applyOnly") and r["state"] == "down" else r["state"]
        table.writerow([r["name"], " ".join(states(r)), state, r["status"], r.get("jobs") or "", says.get("quote") or "", says.get("how") or "", says.get("site") or "", f'https://nursingjobs.now/employers/{r["slug"]}'])
print(f"{checked}: {len(down)} down, {len(back)} back, {len(cannot_apply)} can be read only, {len(notices)} say how to apply")
