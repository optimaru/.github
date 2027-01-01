import os
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO

import lcov_summary as cov

PY = """SF:pkg/m.py
DA:1,1
DA:2,1
DA:4,0
LF:3
LH:2
FN:2,2,a
FNDA:1,a
FN:4,4,b
FNDA:0,b
FNF:2
FNH:1
end_of_record
"""

LCOV2 = """SF:src/x.ts
FNL:0,1,3
FNA:0,0,f
FNL:1,5,7
FNA:1,4,g
DA:2,0
DA:6,4
end_of_record
"""

DART_NO_FN = """SF:lib/a.dart
DA:1,1
DA:2,0
end_of_record
"""


def write(directory, name, text):
    path = os.path.join(directory, name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as fh:
        fh.write(text)
    return path


def run(args):
    out = StringIO()
    env = {k: os.environ.pop(k) for k in ("GITHUB_STEP_SUMMARY", "GITHUB_OUTPUT") if k in os.environ}
    try:
        with redirect_stdout(out):
            code = cov.main(args)
    finally:
        os.environ.update(env)
    return code, out.getvalue()


class ParseTest(unittest.TestCase):
    def test_fn_fnda(self):
        files = {}
        cov.parse_lcov(PY, files)
        t = cov.totals_of(files)
        self.assertEqual((t.lines_hit, t.lines_found), (2, 3))
        self.assertEqual((t.functions_hit, t.functions_found), (1, 2))

    def test_cpp_names_with_commas(self):
        # gcovr writes FN:<start>,<name>, and a demangled C++ name has commas of its own.
        text = """SF:src/a.hpp
FN:3,ns::f(int, int)
FN:9,ns::g(std::pair<int, int>)
FNDA:2,ns::f(int, int)
FNDA:0,ns::g(std::pair<int, int>)
DA:3,2
DA:9,0
end_of_record
"""
        files = {}
        cov.parse_lcov(text, files)
        t = cov.totals_of(files)
        self.assertEqual((t.functions_hit, t.functions_found), (1, 2))
        self.assertEqual(
            sorted(files["src/a.hpp"].functions.items()),
            [(("ns::f(int, int)", 3, 0), 2), (("ns::g(std::pair<int, int>)", 9, 0), 0)],
        )

    def test_lcov2_fnl_fna(self):
        files = {}
        cov.parse_lcov(LCOV2, files)
        t = cov.totals_of(files)
        self.assertEqual((t.functions_hit, t.functions_found), (1, 2))
        self.assertEqual((t.lines_hit, t.lines_found), (1, 2))

    def test_shards_merge(self):
        files = {}
        cov.parse_lcov(PY, files)
        cov.parse_lcov(PY.replace("DA:4,0", "DA:4,3").replace("FNDA:0,b", "FNDA:2,b"), files)
        t = cov.totals_of(files)
        self.assertEqual((t.lines_hit, t.lines_found), (3, 3))
        self.assertEqual((t.functions_hit, t.functions_found), (2, 2))

    def test_no_function_records(self):
        files = {}
        cov.parse_lcov(DART_NO_FN, files)
        t = cov.totals_of(files)
        self.assertIsNone(t.functions_pct)
        self.assertEqual(t.lines_pct, 50.0)

    def test_same_name_twice_in_one_file(self):
        # Node names every inline handler after its property: FNDA records pair with FN in order.
        node = """SF:src/web/app.ts
FN:10,onclick
FN:20,onclick
FN:30,onclick
FNDA:1,onclick
FNDA:0,onclick
FNDA:2,onclick
DA:10,1
end_of_record
"""
        files = {}
        cov.parse_lcov(node, files)
        cov.parse_lcov(node.replace("FNDA:0,onclick", "FNDA:5,onclick"), files)  # a second shard
        t = cov.totals_of(files)
        self.assertEqual((t.functions_hit, t.functions_found), (3, 3))
        files = {}
        cov.parse_lcov(node, files)
        self.assertEqual(cov.totals_of(files).functions_hit, 2)

    def test_same_name_in_two_files_counts_twice(self):
        files = {}
        cov.parse_lcov(PY + PY.replace("pkg/m.py", "pkg/n.py"), files)
        self.assertEqual(cov.totals_of(files).functions_found, 4)


class MainTest(unittest.TestCase):
    def test_labels_keep_same_relative_paths_apart(self):
        with tempfile.TemporaryDirectory() as d:
            a = write(d, "a/lcov.info", DART_NO_FN)
            b = write(d, "b/lcov.info", DART_NO_FN.replace("DA:2,0", "DA:2,1"))
            code, out = run([f"a={a}", f"b={b}"])
        self.assertEqual(code, 0)
        self.assertIn("| a | 50.0% (1 / 2)", out)
        self.assertIn("| b | 100.0% (2 / 2)", out)
        self.assertIn("**75.0%** (3 / 4)", out)
        self.assertIn("**n/a** (n/a)", out)

    def test_multiline_spec_and_minimums(self):
        with tempfile.TemporaryDirectory() as d:
            write(d, "s1/lcov.info", PY)
            write(d, "s2/lcov.info", PY)
            spec = f"py={d}/s1/lcov.info\npy={d}/s2/*.info\n"
            code, out = run(["--min-lines", "60", "--min-functions", "60", spec])
        self.assertEqual(code, 1)
        self.assertIn("function coverage 50.00% is below 60%", out)
        self.assertNotIn("line coverage", out.split("::error")[1] if "::error" in out else "")
        with tempfile.TemporaryDirectory() as d:
            code, out = run(["--min-functions", "60", write(d, "lcov.info", DART_NO_FN)])
        self.assertEqual(code, 1)
        self.assertIn("no function records, so the minimum of 60% cannot be checked", out)

    def test_without_a_minimum_missing_function_records_pass(self):
        with tempfile.TemporaryDirectory() as d:
            code, out = run([write(d, "lcov.info", DART_NO_FN)])
        self.assertEqual(code, 0)
        self.assertIn("n/a", out)
        self.assertNotIn("::error", out)

    def test_missing_file(self):
        code, _ = run(["/nonexistent/*.info"])
        self.assertEqual(code, 2)

    def test_outputs_and_summary(self):
        with tempfile.TemporaryDirectory() as d:
            path = write(d, "lcov.info", PY)
            summary, output = os.path.join(d, "summary"), os.path.join(d, "output")
            os.environ["GITHUB_STEP_SUMMARY"], os.environ["GITHUB_OUTPUT"] = summary, output
            try:
                with redirect_stdout(StringIO()):
                    cov.main(["--title", "T", path])
            finally:
                del os.environ["GITHUB_STEP_SUMMARY"], os.environ["GITHUB_OUTPUT"]
            with open(summary) as fh:
                self.assertIn("### T", fh.read())
            with open(output) as fh:
                self.assertEqual(fh.read(), "lines=66.67\nfunctions=50.00\n")


if __name__ == "__main__":
    unittest.main()
