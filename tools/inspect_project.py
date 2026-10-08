"""Read-only local inventory and document extraction; never uploads source data."""
from pathlib import Path
import collections
import hashlib
import json
import zipfile
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "artifacts" / "audit" / "2026-10-09"
OUT.mkdir(parents=True, exist_ok=True)

def main():
    files = [p for p in ROOT.rglob("*") if p.is_file()
             and p.relative_to(ROOT).parts[0] not in {".venv", ".git", "artifacts"}
             and "__pycache__" not in p.parts]
    inventory = []
    for p in files:
        row = {"path": p.relative_to(ROOT).as_posix(), "bytes": p.stat().st_size}
        if p.suffix in {".py", ".yaml", ".json", ".pth", ".pt", ".pdf", ".docx", ".pptx"}:
            h = hashlib.sha256()
            with p.open("rb") as f:
                for chunk in iter(lambda: f.read(1024 * 1024), b""):
                    h.update(chunk)
            row["sha256"] = h.hexdigest()
        inventory.append(row)
    (OUT / "file_inventory.json").write_text(json.dumps(inventory, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Files by top-level:", dict(collections.Counter(p.relative_to(ROOT).parts[0] for p in files)))
    for p in files:
        if p.suffix.lower() == ".pdf":
            from pypdf import PdfReader
            reader = PdfReader(p)
            text = "\n\n".join(f"## PAGE {i+1}\n{page.extract_text() or ''}" for i, page in enumerate(reader.pages))
        elif p.suffix.lower() in {".docx", ".pptx"}:
            with zipfile.ZipFile(p) as z:
                if p.suffix.lower() == ".docx":
                    parts = ["word/document.xml"]
                else:
                    parts = sorted([n for n in z.namelist() if n.startswith("ppt/slides/slide") and n.endswith(".xml")],
                                   key=lambda n: int(n.rsplit("slide", 1)[-1][:-4]))
                text = "\n\n".join("## " + name + "\n" + "\n".join(t.text or "" for t in ET.fromstring(z.read(name)).iter() if t.tag.endswith("}t")) for name in parts)
        else:
            continue
        dest = OUT / (p.stem + ".txt")
        dest.write_text("SOURCE: " + p.relative_to(ROOT).as_posix() + "\n" + text, encoding="utf-8")
        print("Extracted", p.name, len(text), "characters")
    bundles = sorted((ROOT / "Fudan82_usable").glob("*.mrb"))
    members = []
    for p in bundles:
        with zipfile.ZipFile(p) as z:
            names = [{"path": x.filename, "bytes": x.file_size} for x in z.infolist() if not x.is_dir()]
            members.append({"bundle": p.name, "members": names})
    (OUT / "mrb_inventory.json").write_text(json.dumps(members, ensure_ascii=False, indent=2), encoding="utf-8")
    if members:
        print("MRB count:", len(members), "First bundle selected members:", json.dumps(
            [x for x in members[0]["members"] if x["path"].endswith((".nrrd", ".vtk", ".vtp", ".json"))], ensure_ascii=False))
    for folder in (ROOT / "Data0713_116").iterdir():
        if folder.is_dir():
            children = [p.relative_to(ROOT).as_posix() for p in folder.rglob("*") if p.is_file()]
            print(folder.name, "count:", len(children), "examples:", children[:8])

if __name__ == "__main__":
    main()
