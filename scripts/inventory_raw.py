"""Hash every supplied file, including files outside the study acquisition scope."""
import csv
from acquire_miso import ROOT, checksum


def main():
    with (ROOT / "DATA_MANIFEST.csv").open(newline="", encoding="utf-8") as stream:
        manifest = {row["local_path"]: row for row in csv.DictReader(stream) if row["local_path"]}
    with (ROOT / "research/raw-inventory.csv").open("w", newline="", encoding="utf-8") as stream:
        fields = ["path", "bytes", "sha256", "study_key", "scope"]
        inventory = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
        inventory.writeheader()
        for path in sorted((ROOT / "data").rglob("*")):
            if not path.is_file() or path.name == ".DS_Store":
                continue
            name = path.relative_to(ROOT).as_posix()
            row = manifest.get(name, {})
            digest = checksum(path)
            if row and row["sha256"] != digest:
                raise ValueError(f"Raw file changed since manifest audit: {name}")
            inventory.writerow({"path": name, "bytes": path.stat().st_size, "sha256": digest,
                                "study_key": row.get("key", ""), "scope": row.get("role", "supplemental")})


if __name__ == "__main__":
    main()
