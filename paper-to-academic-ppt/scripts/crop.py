"""Export source-anchored figure panels from the actual paper PDF."""

import argparse
from hashlib import sha256
from io import BytesIO
import json
import math
from pathlib import Path
import subprocess

from PIL import Image


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    plan = json.loads(args.plan.read_text(encoding="utf-8-sig"))
    args.out.mkdir(parents=True, exist_ok=True)
    pages, sources = {}, []
    dpi = plan.get("dpi", 220)
    for item in plan["figures"]:
        page = item["page"]
        if page not in pages:
            proc = subprocess.run(["pdftoppm", "-f", str(page), "-l", str(page), "-singlefile",
                                   "-r", str(dpi), "-png", str(args.pdf)], capture_output=True, check=True)
            pages[page] = Image.open(BytesIO(proc.stdout)).copy()
        image = pages[page]
        bbox = [v*dpi/72 for v in item["bbox_pt"]]
        x0,y0,x1,y1 = math.floor(bbox[0]),math.floor(bbox[1]),math.ceil(bbox[2]),math.ceil(bbox[3])
        if not (0 <= x0 < x1 <= image.width and 0 <= y0 < y1 <= image.height):
            raise ValueError(f"Crop outside rendered page for {item['id']}")
        name = item["id"]+".png"
        if Path(name).name != name:
            raise ValueError("Use a simple output ID")
        image.crop((x0,y0,x1,y1)).save(args.out/name, dpi=(dpi,dpi))
        sources.append({"id":item["id"],"file":name,"source_file":args.pdf.name,
                        "page":page,"bbox_pt":item["bbox_pt"],"bbox_pixels":[x0,y0,x1,y1],
                        "source_label":item["label"],"dpi":dpi,
                        "sha256":sha256((args.out/name).read_bytes()).hexdigest()})
    (args.out/"crop-evidence.json").write_text(json.dumps(sources,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")


if __name__ == "__main__":
    main()
