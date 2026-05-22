"""Download images from the Bulaaq website
and zip them with the relevant xml files and a METS file
for import into eScriptorium"""

import os
import re
import csv
import requests
import time
import zipfile
import xml.etree.ElementTree as ET

def download_file(url, outfp):
    with requests.get(url, stream=True) as r:
        r.raise_for_status()
        with open(outfp, 'wb') as f:
            for chunk in r.iter_content(chunk_size=8192): 
                f.write(chunk)
    return outfp


def build_mets(elements, include_images=True):
    METS_NS = "http://www.loc.gov/METS/"
    XLINK_NS = "http://www.w3.org/1999/xlink"

    ET.register_namespace("", METS_NS)
    ET.register_namespace("xlink", XLINK_NS)

    mets = ET.Element(f"{{{METS_NS}}}mets")
    fileSec = ET.SubElement(mets, f"{{{METS_NS}}}fileSec")

    if include_images:
        fileGrp_img = ET.SubElement(fileSec, f"{{{METS_NS}}}fileGrp", USE="image")
        for el in elements:
            if el.get("image"):
                f = ET.SubElement(fileGrp_img, f"{{{METS_NS}}}file", ID=f"image{el['id']}")
                ET.SubElement(
                    f,
                    f"{{{METS_NS}}}FLocat",
                    {f"{{{XLINK_NS}}}href": el["image"]},
                )

    fileGrp_exp = ET.SubElement(fileSec, f"{{{METS_NS}}}fileGrp", USE="export")
    for el in elements:
        if el.get("page"):
            f = ET.SubElement(fileGrp_exp, f"{{{METS_NS}}}file", ID=f"export{el['id']}")
            ET.SubElement(
                f,
                f"{{{METS_NS}}}FLocat",
                {f"{{{XLINK_NS}}}href": el["page"]},
            )

    structMap = ET.SubElement(mets, f"{{{METS_NS}}}structMap", TYPE="physical")
    doc = ET.SubElement(structMap, f"{{{METS_NS}}}div", TYPE="document")

    for el in elements:
        page = ET.SubElement(doc, f"{{{METS_NS}}}div", TYPE="page")
        if el.get("image"):
            ET.SubElement(page, f"{{{METS_NS}}}fptr", FILEID=f"image{el['id']}")
        if el.get("page"):
            ET.SubElement(page, f"{{{METS_NS}}}fptr", FILEID=f"export{el['id']}")

    return ET.tostring(mets, encoding="utf-8", xml_declaration=True)

def is_valid_xml(filepath):
    if os.path.getsize(filepath) == 0:
        print(f"[XML ERROR] {filepath}: Empty xml file")
        return False
    try:
        tree = ET.parse(filepath)
        root = tree.getroot()
        if root is None:
            print(f"[XML ERROR] {filepath}: Empty xml?")
            return False
        return is_valid_for_escriptorium(root, filepath)
    except ET.ParseError as e:
        print(f"[XML ERROR] {filepath}: {e}")
        return False

def is_valid_for_escriptorium(root, filepath):
    #unicode_contains_char(root, filepath, "#", "HASH")
    return check_text_equiv_integrity(root, filepath) #and not unicode_contains_newline(root, filepath)


def unicode_contains_char(root, filepath, char, char_name):
    for uni in root.iter():
        if uni.tag.endswith("Unicode"):
            if uni.text and char in uni.text:
                print(f"[{char_name.upper()} FOUND] {filepath}")
                print(repr(uni.text))
                return True

    return False

##def find_orphan_textequiv(root, filepath):
##    def build_parent_map(root):
##        return {c: p for p in root.iter() for c in p}
##    
##    parent_map = build_parent_map(root)
##
##    bad = False
##
##    for te in root.iter():
##        if te.tag.endswith("TextEquiv"):
##            parent = parent_map.get(te)
##            # climb up until root
##            inside_textline = False
##            while parent is not None:
##                if parent.tag.endswith("TextLine"):
##                    inside_textline = True
##                    break
##                parent = parent_map.get(parent)
##
##            if not inside_textline:
##                print(f"[ORPHAN TextEquiv] {filepath}")
##                print(f"  -> value: {ET.tostring(te, encoding='unicode')[:120]}")
##                bad = True
##
##    return not bad

def check_text_equiv_integrity(root, filepath):
    """Check whether each TextLine has exactly 0 or 1 TextEquiv elements"""
    ns = {"p": root.tag.split("}")[0].strip("{")}

    bad = False

    for line in root.findall(".//p:TextLine", ns):
        textequivs = line.findall("p:TextEquiv", ns)

        if len(textequivs) > 1:
            line_id = line.get("id", "UNKNOWN")
            print(f"[INVALID] {filepath} -> TextLine {line_id} has {len(textequivs)} TextEquiv elements")
            bad = True

    return not bad

def zip_files(files, outfp, incl_mets=True, max_size_MB=None):
    if max_size_MB:
        max_size = max_size_MB * 1024 * 1024
    else:
        max_size = float('inf')
    zip_index = 1
    current_size = 0
    current_elements = []
    zipf = zipfile.ZipFile(outfp, 'w')
    for fp in sorted(files):
        if not fp.endswith(".jpg"):
            continue
        file_size = os.path.getsize(fp)
        # close the current zip file if it would become too large:
        if current_size + file_size > max_size:
            if incl_mets:
                zipf.writestr("mets.xml", build_mets(current_elements))
            zipf.close()

            zip_index += 1
            current_size = 0
            current_elements = []
            zipfp = re.sub(r"\.zip", f"_{zip_index:02}.zip", outfp)
            print(zipfp)
            zipf = zipfile.ZipFile(zipfp, "w")
            mets = ET.Element("mets")

        # check if the xml file is valid:
        xml_fp = fp.replace(".jpg", ".xml")
        if not is_valid_xml(xml_fp):
            print("SKIPPING")
            continue

        # add both the image and xml file to the zip file:
        fn = os.path.basename(fp)
        zipf.write(fp, arcname=fn, compress_type=zipfile.ZIP_DEFLATED)
        xml_fn = os.path.basename(xml_fp)
        zipf.write(xml_fp, arcname=xml_fn, compress_type=zipfile.ZIP_DEFLATED)

        # update the file size:
        current_size += file_size
        current_size += os.path.getsize(xml_fp)

        # add elements to the mets data:
        if incl_mets:
            el_id = fn.replace(".jpg", "")
            current_elements.append({"id": el_id,  "image": fn, "page": xml_fn})
            
    if incl_mets:
        zipf.writestr("mets.xml", build_mets(current_elements))
    zipf.close()

def map_xml_with_images(tsv_fp):
    fn_d = dict()
    with open(tsv_fp, mode="r", encoding="utf-8") as file:
        for row in csv.DictReader(file, delimiter="\t"):
            image_ID = row['IIIF image ID']
            width = row["Width (px)"]
            height = row["Height (px)"]
            url = f"https://bina.bulac.fr/iiif/2/{image_ID}/full/{width},{height}/0/default.jpg"
            fn = row["FileName"]
            fn_d[fn] = url
    return fn_d

def download_ms_images(base_folder, fn_d, sleep_time=1):
    manuscripts = dict()
    for folder in os.listdir(base_folder):
        print("------------------------------")
        print("Downloading images for", folder)
        print("------------------------------")
        folder_pth = os.path.join(base_folder, folder)
        manuscripts[folder] = set()
        if not os.path.isdir(folder_pth):
            continue
        for fn in os.listdir(folder_pth):
            fp = os.path.join(folder_pth, fn)
            if not fn.endswith(".xml"):
                continue
            fn_wo_ext = fn[:-4]
            ms = "_".join(fn_wo_ext.split("_")[:4])
            manuscripts[folder].add(ms)
            try:
                url = fn_d[fn_wo_ext]
            except:
                print("MISTAKEN IN FILENAME?")
                # drop a zero from the manuscript number
                corrected_fn = ms+"_"+fn_wo_ext[len(ms)+2:] 
                url = fn_d[corrected_fn]
            img_fp = os.path.join(folder_pth, fn_wo_ext+".jpg")
            if not os.path.exists(img_fp):
                print(img_fp)
                download_file(url, img_fp)
                time.sleep(sleep_time)
    return manuscripts

def zip_img_and_xml(base_folder, manuscripts, incl_mets=True, max_size_MB=30):
    for folder in os.listdir(base_folder):
        print("---------------------------------------------")
        print("Zipping images and transcriptions for", folder)
        print("---------------------------------------------")
        folder_pth = os.path.join(base_folder, folder)
        for ms in manuscripts[folder]:
            files = [os.path.join(folder_pth, fn) for fn in os.listdir(folder_pth) if fn.startswith(ms+"_")]
            zip_fp = os.path.join(folder_pth, ms+".zip")
            print(zip_fp)
            zip_files(files, zip_fp, incl_mets=incl_mets, max_size_MB=max_size_MB)

def main(tsv_fp="list-images.tsv", base_folder="page", incl_mets=True, max_size_MB=30):
    # step 1: generate mapping between xml files and image URLs
    fn_d = map_xml_with_images(tsv_fp)
    # step 2: download the relevant images
    manuscripts = download_ms_images(base_folder, fn_d, sleep_time=1)
    # step 3: zip the image and xml files
    zip_img_and_xml(base_folder, manuscripts, max_size_MB=max_size_MB, incl_mets=incl_mets)
    
if __name__ == "__main__":
    main(tsv_fp="list-images.tsv", base_folder="page", incl_mets=True, max_size_MB=100)
    
    
    
        
        
