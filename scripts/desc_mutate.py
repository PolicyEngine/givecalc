"""Change one claim in both copies at a time; the tests must fail each time."""
import re, subprocess, sys
from pathlib import Path
import textwrap, json
C, T = Path("config.yaml"), Path("frontend/src/lib/taxPrograms.ts")
c0, t0 = C.read_text(), T.read_text()
M = [
 ("ME", "reaches zero at $177,250", "reaches zero at $187,250"), ("ME", "$37,100 in 2026", "$36,300 in 2026"), ("ME", "$265,900", "$256,900"),
 ("UT", "six cents", "five cents"), ("UT", "if you itemize on the federal return", "whether or not you itemize on the federal return"),
 ("VA", "can generally deduct", "can deduct"), ("VA", ", which does not require itemizing", ""), ("MD", "$1,000 of diapers", "$2,000 of diapers"),
 ("KS", "understates their savings on small gifts and overstates", "overstates their savings on small gifts and understates"), ("NC", "$2,000 for joint", "$3,000 for joint"),
 ("OR", "cannot claim that amount as well", "can claim that amount as well"), ("SC", "From 2026, South Carolina", "From 2027, South Carolina"), ("SC", "does not include South Carolina's credits", "includes South Carolina's credits"),
 ("MS", ", which the state has not confirmed", ""), ("MS", "does not include Mississippi's", "includes Mississippi's"),
 ("DE", "including the 0.5% floor", "except the 0.5% floor"), ("KY", "follows the federal limits", "does not follow the federal limits"), ("ID", "lowers Idaho tax too", "does not lower Idaho tax"),
 ("IA", "generally lowers Iowa", "does not lower Iowa"), ("MT", "deductions exceed the federal standard", "deductions fall below the federal standard"), ("DC", "does not apply that rule", "applies that rule"),
 ("CA", "It reduces itemized", "It never reduces itemized"), ("UT", "can bring some of the credit back", "cannot bring any of the credit back"),
 ("MD", "or cash designated", "but not cash designated"), ("ME", "other than medical and dental expenses", "including medical and dental expenses"),
 ("ND", "gifts save no North Dakota tax", "gifts still save North Dakota tax"), ("ND", "$83,000", "$38,000"), ("SC", "exceed $15,000", "exceed $25,000"), ("OR", "or even raise", "but never raise"),
 ("ID", "GiveCalc also counts it", "GiveCalc does not count it"), ("VA", "Virginia reduces itemized", "Virginia raises itemized"), ("ME", "also shrinks as", "also grows as"),
 ("MD", "counts gifts at the federal amount", "counts gifts at half the federal amount"), ("OK", "do not count toward", "count toward"), ("UT", "about $100,000", "about $200,000"),
 ("KS", "Kansas itemizers who take", "filers who take"), ("CA", "does not apply the 2026", "applies the 2026"), ("NM", "leaves out state", "counts state"), ("ND", "generally lowers North", "never lowers North"),
]
shard = int(sys.argv[1]); M = M[shard::4]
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
