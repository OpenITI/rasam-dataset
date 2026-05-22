"""Fix the page ID numbers of BULAC_MS_ARA_609 """

import re

tsv_fp="list-images.tsv"
with open(tsv_fp, mode="r", encoding="utf-8") as file:
    data = file.read()
    data = re.sub("BULAC_MS_ARA_609_", "BULAC_MS_ARA_609_00", data)
with open(tsv_fp, mode="w", encoding="utf-8") as file:
    file.write(data)
