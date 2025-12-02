NAME_TO_ELEMENT_MAPPING = {
    "Title": "h6",
    "Para": "p",
    "Img": "img",
    "Table": "table",
    "Data": "tbody",
    "Row": "tr",
    "Cell": "td",
    "Note": "div",
    "span": "span",
    "Itemizedlist": "ul",
    "Listitem": "li",
    "Emphasis": "em",
    "Toclink": "a",
    "Superscript": "sup",
    "Header": "thead",
    "row": "tr",
    "Column": "td",
    "Icon": "img",
    "Target": "span",
    "Caption": "figcaption",
    "ToclinkHolder": "toclinkholder",
    "Subscript": "sub",
    "NoteRef": "noteref",
    "NoteItem": "p",
    "Media": "video",
    "Selflink": "selflink",
}


HEADER = {
    # "Authorization": "Bearer",
    "Accept": "application/json, text/plain, */*",
    "Accept-Encoding": "gzip, deflate, br, zstd",
    "Accept-Language": "en-US,en;q=0.9",
    "Origin": "https://app.chiltonlibrary.com",
    "Referer": "https://app.chiltonlibrary.com/",
    "Sec-Ch-Ua": '"Google Chrome";v="123", "Not:A-Brand";v="8", "Chromium";v="123"',
    "Sec-Ch-Ua-Mobile": "?0",
    "Sec-Ch-Ua-Platform": '"macOS"',
    "Sec-Fetch-Dest": "empty",
    "Sec-Fetch-Mode": "cors",
    "Sec-Fetch-Site": "same-site",
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/135.0.0.0 Safari/537.36",
}

TEMPLATE_HEAD = """<div id="tBody">Select a Document:</div><!DOCTYPE html><head><meta content='text/html; charset=UTF-8' http-equiv='Content-Type'><title>None</title><link rel='stylesheet' type='text/css' href='si.css'></head><body><div id="dBody"><div id="sBody" style="text-align: right;"></div><div id="hitlist"><ul>"""

TEMPLATE_FOOT = """</ul></div><div id="tlc_copyright" style="visibility:hidden"><span>© 2023 General Motors.  All rights reserved.</span></div></div></body></html>"""
