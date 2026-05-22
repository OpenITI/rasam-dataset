"""Fix file names: BULAC_ARA_MS > BULAC_MS_ARA """

import re
import os

tsv_fp="list-images.tsv"
with open(tsv_fp, mode="r", encoding="utf-8") as file:
    data = file.read()
    data = re.sub("BULAC_ARA_MS", "BULAC_MS_ARA", data)
with open(tsv_fp, mode="w", encoding="utf-8") as file:
    file.write(data)

rasam2_folder = "page/rasam2"
for fn in os.listdir(rasam2_folder):
    if "BULAC_ARA_MS" in fn and fn.endswith((".jpg", ".xml")):
        fp = os.path.join(rasam2_folder, fn)
        new_fn = fn.replace("BULAC_ARA_MS", "BULAC_MS_ARA")
        new_fp = os.path.join(rasam2_folder, new_fn)
        print(fn, ">", new_fn)
        os.rename(fp, new_fp)
