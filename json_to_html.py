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
            inner_text = node.get("text", "")
            for child in node.get("elements", []) or []:
                inner_text += self.convert_to_html(child)
            return f'<a href="{href}">{inner_text}</a>'

        # --- generic elements ---
        tag = NAME_TO_ELEMENT_MAPPING.get(node["name"], node["name"].lower())
        parts: List[str] = [f"<{tag}"]

        if tag == "td":
            parts.append(' style="border:1px solid black;"')

        # attributes
        for attr_dict in node.get("attributes") or []:
            for key, val in attr_dict.items():
                html_key = "src" if key == "data" else key
                parts.append(f' {html_key}="{val}"')

        parts.append(">")

        # --- IMAGE URL EXTRACTION ---
        for url_map in node.get("urls") or []:
            for filename, url in url_map.items():

                # find sourceDir for uniqueness
                sourcedir = ""
                for attr_dict in node.get("attributes") or []:
                    if "sourcedir" in attr_dict:
                        sourcedir = attr_dict["sourcedir"]
                        break
                    if "sourceDir" in attr_dict:
                        sourcedir = attr_dict["sourceDir"]
                        break

                # extract last folder to differentiate duplicates
                folder = sourcedir.replace("\\", "/").rstrip("/").split("/")[-1]

                # build unique filename
                base, ext = filename.rsplit(".", 1)
                unique_name = f"{base}_{folder}.{ext}"

                # save mapping
                self.found_images[unique_name] = url
                print(url)

        # text
        if node.get("text"):
            parts.append(node["text"])

        # children
        for child in node.get("elements") or []:
            parts.append(self.convert_to_html(child))

        parts.append(f"</{tag}>")
        return "".join(parts)

    def convert(self) -> None:
        body_html = []
        root = self.json_content[0]

        for elem in root.get("elements", []):
            name = elem["name"]

            if name == "Title":
                body_html.append(self.convert_to_html(elem))
                self.title = elem["elements"][0]["text"]
                continue

            if name == "Target":
                continue

            if name == "Note":
                for child in elem.get("elements") or []:
                    if child["name"] == "Para":
                        body_html.append(self.convert_to_html(child))
                continue

            body_html.append(self.convert_to_html(elem))

        soup = BeautifulSoup("".join(body_html), "html.parser")

        # --- FIX image replacement using id + folder ---
        for img_tag in soup.find_all(["object", "img"]):
            img_id = img_tag.get("id")
            sourcedir = img_tag.get("sourcedir") or img_tag.get("sourceDir")

            if not img_id or not sourcedir:
                continue

            folder = sourcedir.replace("\\", "/").rstrip("/").split("/")[-1]

            for unique_name in self.found_images.keys():
                lower = unique_name.lower()

                if (lower.startswith(img_id.lower() + "_") and 
                (lower.endswith(f"_{folder.lower()}.svg") or 
                    lower.endswith(f"_{folder.lower()}.pdf"))):

                    jpg = unique_name.rsplit(".", 1)[0] + ".jpg"
                    img_tag["src"] = jpg
                    img_tag.attrs.pop("data", None)
                    break

        # --- fix Toclink anchors ---
        for a in soup.find_all("a"):
            toc = a.get("tocid") or a.get("tocId")
            if toc:
                mapped = self.article_map.get(toc)
                if mapped and len(mapped) == 1:
                    toc = next(iter(mapped))
                a["href"] = f"{toc}.html"
                a.attrs.pop("tocid", None)
                a.attrs.pop("tocId", None)
            else:
                with open(f"{self.filename}-missing-article-ids.txt", "a", encoding="utf-8") as f:
                    f.write(f"{a}\n")

        self.html_content = str(soup)
