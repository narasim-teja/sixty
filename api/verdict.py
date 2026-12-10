"""Whether a search's scores say when the clip was recorded. Every threshold is in verdict-policy.json."""
import json
from pathlib import Path

POLICY_PATH = Path(__file__).with_name("verdict-policy.json")


def load_policy(path=POLICY_PATH):
    return json.loads(Path(path).read_text())


def decide(scores, policy):
    """"found", or the first rule that failed:

      level_out_of_tolerance   no start agrees with the log in absolute level
      too_few_readings         too few independent readings
      too_little_valid         too many gaps at the best start
      too_few_locations        too little log to measure the chance of a coincidence
      ambiguous                the hum fits several separate times equally well
      poor_fit                 the best fit's residual is too large
      not_distinct             a coincidence is too likely

    Anything but "found" means "can't tell", never "was not recorded then"."""
    evidence, found = policy["evidence"], policy["found"]
    if not scores["level_in_tolerance"]:
        return "level_out_of_tolerance"
    if scores["n_eff"] < evidence["min_n_eff"]:
        return "too_few_readings"
    if scores["valid_fraction"] < evidence["min_valid_fraction"]:
        return "too_little_valid"
    if scores["p_false"] is None or scores["null"]["locations"] < evidence["min_null_locations"]:
        return "too_few_locations"
    if scores["places"] > 1:
        return "ambiguous"
    if scores["best"]["rms_mhz"] > found["max_rms_mhz"]:
        return "poor_fit"
    if scores["p_false"] > found["max_p_false"]:
        return "not_distinct"
    return "found"
