from pathlib import Path
from datetime import datetime
import xml.etree.ElementTree as ET

def export_to_xml(out_dir: Path, site_base_url: str, pages_and_links: list[dict]) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"{ts}.xml"
    out_path = out_dir / filename

    root = ET.Element("link_collection", attrib={
        "site": site_base_url,
        "generated_at": ts,
    })

    for item in pages_and_links:
        page = item["page"]
        links = item["links"]

        page_el = ET.SubElement(root, "page", attrib={
            "url": page["url"],
            "page_id": str(page["id"]),
            "status": str(page["status"]),
        })

        for l in links:
            link_el = ET.SubElement(page_el, "link", attrib={
                "external": str(l["is_external"]),
                "first_seen_at": l["first_seen_at"],
            })
            text_el = ET.SubElement(link_el, "text")
            text_el.text = l["link_text"]

            url_el = ET.SubElement(link_el, "url")
            url_el.text = l["resolved_url"]

    tree = ET.ElementTree(root)
    tree.write(out_path, encoding="utf-8", xml_declaration=True)
    return out_path
