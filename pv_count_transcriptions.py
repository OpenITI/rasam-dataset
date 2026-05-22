import os
import re
import xml.etree.ElementTree as ET



def find_transcribed_lines(fp):
    def build_parent_map(root):
        return {c: p for p in root.iter() for c in p}
    
    tree = ET.parse(fp)
    root = tree.getroot()

    parent_map = build_parent_map(root)

    n_transcribed_lines = 0
    for te in root.iter():
        # find TextEquiv elements that are inside TextLines (not Regions):
        if te.tag.endswith("TextEquiv"):
            parent = parent_map.get(te)
            # climb up until root
            inside_textline = False
            while parent is not None:
                if parent.tag.endswith("TextLine"):
                    inside_textline = True
                    break
                parent = parent_map.get(parent)

            
            if inside_textline:
                for child in te:
                    if child.tag.endswith("Unicode"):
                        if child.text:
                            n_transcribed_lines += 1

    return n_transcribed_lines

def count_transcriptions(base_folder="page"):
    manuscripts = dict()
    for folder in os.listdir(base_folder):
        folder_pth = os.path.join(base_folder, folder)
        if not os.path.isdir(folder_pth):
            continue
        manuscripts[folder] = dict()
        for fn in os.listdir(folder_pth):
            fp = os.path.join(folder_pth, fn)
            if not fn.endswith(".xml"):
                continue
            fn_wo_ext = fn[:-4]
            ms = "_".join(fn_wo_ext.split("_")[:4])
            if not ms in manuscripts[folder]:
                manuscripts[folder][ms] = dict()
            n_transcribed_lines = find_transcribed_lines(fp)
            manuscripts[folder][ms][fn] = n_transcribed_lines
    return manuscripts

csv_rows = ["dataset,manuscript,n_pages,n_pages_transcribed,n_lines_transcribed"]
manuscripts = count_transcriptions()
for folder in manuscripts:
    print("-"*len(folder))
    print(folder)
    print("-"*len(folder))
    for ms in manuscripts[folder]:
        ms_d = manuscripts[folder][ms]
        n_transcribed_lines = sum(ms_d.values())
        n_transcribed_pages = len([ms for ms, n_lines in ms_d.items() if n_lines > 0])
        n_pages = len(ms_d)
        print(f"{ms}: {n_transcribed_pages}/{n_pages} pages ({n_transcribed_lines} lines)")
        csv_rows.append(f"{folder},{ms},{n_pages},{n_transcribed_pages},{n_transcribed_lines}")
with open("transcribed_lines.csv", mode="w", encoding="utf-8") as file:
    file.write("\n".join(csv_rows))

print("\n".join(csv_rows))

##tsv_fp="list-images.tsv"
##with open(tsv_fp, mode="r", encoding="utf-8") as file:
##    data = file.read()
##    data = re.sub("BULAC_ARA_MS", "BULAC_MS_ARA", data)
##    
##with open(tsv_fp, mode="w", encoding="utf-8") as file:
##    file.write(data)
