from bs4 import BeautifulSoup
from constants import NAME_TO_ELEMENT_MAPPING
from typing import List, Dict, Any


class JsonToHtmlConverter:
    def __init__(
        self,
        json_article: List[Dict[str, Any]],
        article_map: Dict[str, List[str]],
        filename: str,
    ) -> None:
        self.json_content = json_article
        self.article_map = article_map
        self.filename = filename
        self.html_content: str = ""
        self.found_images: Dict[str, str] = {}
        self.title: str = ""
        self.convert()

    def convert_to_html(self, node: Dict[str, Any]) -> str:
        # --- special case for Toclink ---
        if node["name"] == "Toclink":
            attrs = node.get("attributes", [])
            toc_id = attrs[0].get("tocId") if attrs else None
            href = f"{toc_id}.html" if toc_id else "#"
            # inner text may be in node["text"] or in child elements
            inner_text = node.get("text", "")
            for child in node.get("elements", []) or []:
                inner_text += self.convert_to_html(child)
            return f'<a href="{href}">{inner_text}</a>'

        # --- generic elements ---
        tag = NAME_TO_ELEMENT_MAPPING.get(node["name"], node["name"].lower())
        parts: List[str] = [f"<{tag}"]
        # add inline border style for <td>
        if tag == "td":
            parts.append(' style="border:1px solid black;"')

        # attributes (e.g. src, id, tocid, etc.)
        for attr_dict in node.get("attributes") or []:
            for key, val in attr_dict.items():
                html_key = "src" if key == "data" else key
                parts.append(f' {html_key}="{val}"')
        parts.append(">")

        # collect any image URLs we’ll need later
        for url_map in node.get("urls") or []:
            self.found_images.update(url_map)

        # text content
        if node.get("text"):
            parts.append(node["text"])

        # children
        for child in node.get("elements") or []:
            parts.append(self.convert_to_html(child))

        parts.append(f"</{tag}>")
        return "".join(parts)

    def convert(self) -> None:
        # build the HTML body
        body_html = []
        root = self.json_content[0]
        for elem in root.get("elements", []):
            name = elem["name"]
            if name == "Title":
                # actually render your title into the HTML
                body_html.append(self.convert_to_html(elem))
                # still capture it if you need it later
                self.title = elem["elements"][0]["text"]
                continue

            if name == "Target":
                # metadata only – no visible output
                continue

            if name == "Note":
                # unwrap only the <Para> children of the Note
                for child in elem.get("elements") or []:
                    if child["name"] == "Para":
                        body_html.append(self.convert_to_html(child))
                continue
            body_html.append(self.convert_to_html(elem))

        # parse it for post-processing
        soup = BeautifulSoup("".join(body_html), "html.parser")

        # single pass: fix both <object> and <img> tags
        for img_tag in soup.find_all(["object", "img"]):
            img_id = img_tag.get("id")
            if not img_id:
                continue
            for key, src in self.found_images.items():
                if img_id in key:
                    # always point to a .jpg version
                    jpg = key.rsplit(".", 1)[0] + ".jpg"
                    img_tag["src"] = jpg
                    # remove old data attribute if present
                    img_tag.attrs.pop("data", None)
                    break

        # fix all anchors that came from Toclink in one go
        for a in soup.find_all("a"):
            toc = a.get("tocid") or a.get("tocId")
            if toc:
                mapped = self.article_map.get(toc)
                if mapped and len(mapped) == 1:
                    # if your map points to a new key, use it
                    toc = next(iter(mapped))
                a["href"] = f"{toc}.html"
                # clean up the old attribute so it doesn’t litter the tag
                a.attrs.pop("tocid", None)
                a.attrs.pop("tocId", None)
            else:
                # log missing ones
                with open(
                    f"{self.filename}-missing-article-ids.txt", "a", encoding="utf-8"
                ) as f:
                    f.write(f"{a}\n")

        self.html_content = str(soup)
