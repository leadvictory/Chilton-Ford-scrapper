import os

from bs4 import BeautifulSoup


def delete_unwanted_files(working_directory: str) -> None:
    old_ids = []
    with open(f"{working_directory}/old_ids.txt", "r") as f:
        for line in f:
            old_ids.append(line.strip())

    for old_id in old_ids:
        if os.path.exists(f"{working_directory}/{old_id}.html"):
            os.remove(f"{working_directory}/{old_id}.html")


def write_html_output(working_directory: str, html_output: str) -> None:
    with open(f"{working_directory}/index.html", "w", encoding="utf-8") as f:
        f.write(html_output)


def json_to_html_list(data) -> str:
    if isinstance(data, dict):
        label = data.get("label", "")
        children = data.get("children", [])
        tocId = data.get("tocId", "")
        if len(children) == 0:
            html = f"<li><a href='{tocId}.html'>{label}</a>"
        else:
            html = f"<li>{label}"
        if children:
            html += "<ul>"
            for child in children:
                html += json_to_html_list(child)
            html += "</ul>"
        html += "</li>"

    elif isinstance(data, list):
        html = ""
        for item in data:
            html += json_to_html_list(item)

    else:
        html = ""

    return html


def fix_in_page_links(working_directory: str) -> None:
    list_of_files = []
    old_ids = []
    new_ids = []

    with open(f"{working_directory}/old_ids.txt", "r") as f:
        for line in f:
            old_ids.append(line.strip())
    with open(f"{working_directory}/new_ids.txt", "r") as f:
        for line in f:
            new_ids.append(line.strip())

    for file in os.listdir(working_directory):
        if "index" not in file and file.endswith(".html"):
            list_of_files.append(f"{working_directory}/{file}")

    for file in list_of_files:
        s = ""
        with open(file, "r", encoding="utf-8") as f:
            soup = BeautifulSoup(f.read(), features="html.parser")
            links_on_page = soup.find_all("a")
            for link in links_on_page:
                fixed_href = link["href"].replace(".html", "")
                if fixed_href in old_ids:
                    index = old_ids.index(fixed_href)
                    link["href"] = str(new_ids[index]) + ".html"
            s = soup
        with open(file, "wb") as f:
            f.write(s.prettify("utf-8"))
