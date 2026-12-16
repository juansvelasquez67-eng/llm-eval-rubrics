"""Reports built from a real promptfoo results file (keyless smoke run with the echo provider)."""
import csv
import subprocess
import sys

from evalkit.promptfoo_report import label_rows, load_results, summary
from evalkit.run import ROOT

FIXTURE = ROOT / "tests" / "fixtures" / "promptfoo_smoke.json"


def test_summary_has_one_row_per_model_and_task_columns():
    md = summary(load_results(FIXTURE), FIXTURE.name)
    assert "| echo | 33% |" in md
    assert "01_sales_email | 02_exec_summary | 03_data_qa" in md


def test_label_rows_cover_only_judge_criteria():
    rows = label_rows(load_results(FIXTURE))
    crits = {r["criterion"] for r in rows}
    assert "sales_email.personalized" in crits and "sales_email.length" not in crits
    assert all(r["human_pass"] == "" and r["judge_pass"] in (0, 1) for r in rows)


def test_labels_to_agreement_round_trip(tmp_path):
    labels, report = tmp_path / "labels.csv", tmp_path / "agreement.md"
    run = lambda *a: subprocess.run([sys.executable, "-m", *a], cwd=ROOT, check=True, capture_output=True, text=True)
    run("evalkit.promptfoo_report", "labels", str(FIXTURE), "--out", str(labels))
    rows = list(csv.DictReader(labels.open()))
    for r in rows:  # a "human" who agrees with the judge everywhere
        r["human_pass"] = r["judge_pass"]
    with labels.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)
    run("evalkit.agreement", str(labels), "--out", str(report))
    assert "**all criteria**" in report.read_text() and "100%" in report.read_text()
