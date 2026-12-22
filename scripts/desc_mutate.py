"""Change one claim in both copies at a time; the tests must fail each time."""
import re, subprocess, sys
from pathlib import Path
import textwrap, json
C, T = Path("config.yaml"), Path("frontend/src/lib/taxPrograms.ts")
c0, t0 = C.read_text(), T.read_text()
M = [
 ("ME", "reaches zero at $177,250", "reaches zero at $187,250"), ("ME", "$37,100 in 2026", "$36,300 in 2026"), ("ME", "$265,900", "$256,900"),
 ("UT", "six cents", "five cents"), ("UT", "if you itemize on the federal return", "whether or not you itemize on the federal return"),
 ("VA", "can generally deduct", "can deduct"), ("VA", "None of these requires itemizing.", "Each of these requires itemizing."), ("DC", "itemizing can raise your DC tax", "itemizing cannot raise your DC tax"), ("OK", "can raise your Oklahoma tax", "can lower your Oklahoma tax"), ("UT", "can lower it and raise your Utah tax", "can raise it and lower your Utah tax"), ("ME", "exceed Maine's standard deduction", "fall below Maine's standard deduction"), ("GA", "does not include Georgia credits", "includes Georgia credits"), ("NM", "after the 0.5% floor", "before the 0.5% floor"), ("NJ", "so they do not lower", "but they can lower"), ("MD", "$1,000 of disposable", "$2,000 of disposable"), ("MD", "disposable diapers", "diapers"),
 ("KS", "can understate their savings on gifts of up to", "can overstate their savings on gifts of up to"), ("NC", "plus 0.5% of their income", "less 0.5% of their income"), ("NC", "$2,000 for joint", "$3,000 for joint"),
 ("OR", "cannot claim that amount as well", "can claim that amount as well"), ("SC", "From 2026, South Carolina", "From 2027, South Carolina"), ("SC", "does not include South Carolina's credits", "includes South Carolina's credits"),
 ("MS", ", which the state has not confirmed", ""), ("MS", "does not add these", "adds these"), ("AZ", "does not add these", "adds these"),
 ("DE", "including the 0.5% floor", "except the 0.5% floor"), ("KY", "follows the federal limits", "does not follow the federal limits"), ("ID", "lowers Idaho tax too", "does not lower Idaho tax"),
 ("IA", "generally lowers Iowa", "does not lower Iowa"), ("MT", "gifts included, exceed the federal standard", "gifts included, fall below the federal standard"), ("DC", "does not apply that rule", "applies that rule"),
 ("CA", "It reduces itemized", "It never reduces itemized"), ("UT", "can bring some of the credit back", "cannot bring any of the credit back"),
 ("MD", "or cash designated", "but not cash designated"), ("ME", "other than medical and dental expenses", "including medical and dental expenses"),
 ("NE", "exceed Nebraska's standard deduction", "fall below Nebraska's standard deduction"), ("MO", "adds Social Security", "leaves out Social Security"), ("GA", "does not lower Georgia tax", "lowers Georgia tax"),
 ("CO", "save less Colorado tax", "save more Colorado tax"), ("CO", "$12,000", "$21,000"), ("NY", "and overstate them on larger", "and understate them on larger"), ("NY", "becomes 25%", "becomes 75%"), ("NY", "so it leaves that deduction out", "but it includes that deduction"), ("DC", "$384,350", "$348,350"), ("NY", "plus any college", "less any college"), ("MN", "above 1% of", "above 2% of"),
 ("WI", "equals 5% of", "equals 7% of"), ("WA", "gains above $290,000", "gains above $920,000"), ("TX", "has no individual income tax", "has an individual income tax"), ("PA", "they do not lower", "they can lower"),
 ("AL", "or even raise", "but never raise"), ("AR", "floor does not apply", "floor applies"), ("AZ", "floor applies to those", "floor does not apply to those"), ("SC", "any property tax above $10,000", "all property tax"),
 ("WI", "cannot claim the credit", "can also claim the credit"), ("SC", "or more from age 65", "or less from age 65"),
 ("ND", "gifts save no North Dakota tax", "gifts still save North Dakota tax"), ("ND", "$82,800", "$28,800"), ("ND", "$49,575", "$50,000"), ("SC", "exceed $15,000", "exceed $25,000"), ("OR", "or even raise", "but never raise"),
 ("ID", "GiveCalc also counts it", "GiveCalc does not count it"), ("VA", "Virginia reduces itemized", "Virginia raises itemized"), ("ME", "also shrinks as", "also grows as"),
 ("MD", "counts gifts at the federal amount", "counts gifts at half the federal amount"), ("OK", "do not count toward", "count toward"), ("UT", "about $100,000", "about $200,000"),
 ("KS", "Kansas itemizers who take", "filers who take"), ("CA", "does not apply the 2026", "applies the 2026"), ("NM", "leaves out state", "counts state"), ("ND", "generally lowers North", "never lowers North"),
 ("CO", "do not directly lower", "directly lower"), ("CO", "a gift directly lowers", "a gift lowers"), ("CO", "can also change the federal", "cannot change the federal"), ("CO", "By statute, filers", "Filers"),
 ("UT", "after all federal limits", "before all federal limits"), ("WI", "$48,000", "$84,000"), ("DC", "$100,000 for married", "$200,000 for married"), ("MD", "$100,000 for married", "$200,000 for married"), ("MN", "$122,200", "$221,200"),
 ("NE", "cover only amounts not deducted", "cover only amounts deducted"), ("IA", "It also leaves out", "It also includes"), ("WV", "does not include West Virginia's credits for gifts", "includes West Virginia's credits for gifts"),
 # Whole sentences added beside true ones.
 ("CA", "It reduces itemized", "California never reduces itemized deductions. It reduces itemized"), ("VT", "GiveCalc applies neither.", "GiveCalc applies neither. GiveCalc applies both."), ("SC", "An itemized gift then lowers", "From 2026, South Carolina starts from federal adjusted gross income and allows no deduction for gifts. An itemized gift then lowers"), ("AR", "GiveCalc does not include Arkansas credits", "GiveCalc does not include Arkansas credits for gifts to certain organizations or funds. GiveCalc does not include Arkansas credits"),
 ("DC", "From 2026, DC law also", "GiveCalc does not apply that rule to DC tax. From 2026, DC law also"),
 ("TX", "so a gift can lower only your federal tax.", "so a gift can lower only your federal tax. Texas taxes gifts."),
]
shard = int(sys.argv[1]); M = M[shard::6]
bad = []
RUN = [sys.executable, "-m", "pytest", "tests/test_tax_programs.py", "-q", "-x", "--no-header", "-p", "no:cacheprovider"]
assert subprocess.run(RUN).returncode == 0, "the tests must pass before any wording is changed"
for s, a, b in M:
    m = re.search(rf'\n  {s}: \{{\n    title: [^\n]+\n    description:\n      ("(?:[^"\\]|\\.)*"),\n', t0); old = json.loads(m[1]); assert old.count(a) == 1, (s, a)
    new = old.replace(a, b)
    T.write_text(t0.replace(m[1], json.dumps(new)))
    c, n = re.subn(rf"(\n  {s}:\n    title: [^\n]+\n    description: >-\n)(?:      [^\n]*\n)+", lambda k: k[1] + textwrap.indent(textwrap.fill(new, 92, break_on_hyphens=False), "      ") + "\n", c0); assert n == 1
    C.write_text(c)
    r = subprocess.run([sys.executable, "-m", "pytest", "tests/test_tax_programs.py", "-q", "-x", "--no-header", "-p", "no:cacheprovider"], capture_output=True, text=True)
    f = re.findall(r"FAILED [^ ]*::(\S+)", r.stdout); print(s, "|", a, "->", b, "|", "caught by " + f[0] if r.returncode == 1 and f else "MISSED " + r.stdout[-300:], flush=True)
    if not (r.returncode == 1 and f): bad.append((s, a))
C.write_text(c0); T.write_text(t0); print("missed:", bad); sys.exit(bool(bad))
