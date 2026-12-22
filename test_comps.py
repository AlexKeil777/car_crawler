"""python test_comps.py"""

from comps import norm, pick_model

BMW = [{"label": "420", "value": 1}, {"label": "428", "value": 2}, {"label": "M4", "value": 3}, {"label": "4", "value": 4}]
assert pick_model(BMW, "428I")["value"] == 2  # the longest name that starts it, not "4"
assert pick_model([{"label": "C 200", "value": 1}, {"label": "C 220", "value": 2}], "C 220 D")["value"] == 2
assert pick_model(BMW, "X5") is None
assert norm("Gran Coupé") in norm("Coupé" + "BMW 428 4 Gran Coupe 428 i xDrive*M-SPORTPAKET")
assert norm("Gran Coupé") not in norm("Coupé" + "BMW 428 428i Coupe - M Sport")
assert norm("") in norm("anything")  # a Schein without a variant keeps every offer
print("ok")
