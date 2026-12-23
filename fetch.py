"""python fetch.py NCT01206062           downloads a trial from ClinicalTrials.gov
python fetch.py --check NCT01206062   compares the saved copy with the live record"""
import json
import sys
from pathlib import Path
from urllib.request import urlopen

FIELDS = ["NCTId", "Acronym", "OutcomeMeasureType", "OutcomeMeasureTitle", "OutcomeMeasurePopulationDescription",
          "OutcomeMeasureParamType", "OutcomeMeasureUnitOfMeasure", "OutcomeGroupId", "OutcomeGroupTitle",
          "OutcomeDenomCountGroupId", "OutcomeDenomCountValue", "OutcomeMeasurementGroupId",
          "OutcomeMeasurementValue", "OutcomeAnalysisNonInferiorityType", "OutcomeAnalysisPValue", "OutcomeAnalysisParamType",
          "OutcomeAnalysisParamValue", "OutcomeAnalysisCIPctValue", "OutcomeAnalysisCILowerLimit",
          "OutcomeAnalysisCIUpperLimit"]


def download(trial_id):
    url = f"https://clinicaltrials.gov/api/v2/studies/{trial_id}?format=json&fields={'%7C'.join(FIELDS)}"
    with urlopen(url, timeout=30) as reply:
        return json.load(reply)


if __name__ == "__main__":
    trial_id = sys.argv[-1].upper()
    file, live = Path("data") / f"{trial_id}.json", download(trial_id)
    if "--check" in sys.argv:
        same = json.loads(file.read_text()) == live
        print("Saved copy matches the live record." if same else "DIFFERENT. The saved copy and the live record disagree.")
        sys.exit(0 if same else 1)
    file.write_text(json.dumps(live, indent=1, ensure_ascii=False))
    print("Saved", file)
