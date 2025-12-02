# pylint: disable=locally-disabled, multiple-statements, missing-function-docstring

import json
import logging
import os
import sys
import time
from pathlib import Path

import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv

load_dotenv()  # take environment variables

from pdf2image import convert_from_path
from PIL import Image
from selenium import webdriver
from selenium.common.exceptions import NoSuchElementException, TimeoutException
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait
from tqdm import tqdm
from webdriver_manager.chrome import ChromeDriverManager

import functools
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from constants import HEADER
from json_to_html import JsonToHtmlConverter

if sys.platform == "linux":
    import chromedriver_autoinstaller
    chromedriver_autoinstaller.install()
if sys.platform == "win32":
    # This is required on VPS, locally can be commented out
    os.environ["path"] += r";C:\Users\Administrator\Desktop\vips-dev-8.12\bin"

import pyvips

import base64
import os
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from PIL import Image
import re
import io


def extract_svg_content(svg_path):
    with open(svg_path, "r", encoding="utf-8", errors="ignore") as f:
        return f.read()


def svg_get_dimensions(driver):
    width, height = driver.execute_script("""
        const svg = document.querySelector('svg');
        const bbox = svg.getBBox();

        if (bbox.width > 0 && bbox.height > 0) {
            return [bbox.width, bbox.height];
        }

        // fallback for SVGs using width/height="100%"
        const vb = svg.viewBox.baseVal;
        return [vb.width, vb.height];
    """)

    print(f"[INFO] SVG size: width={width}, height={height}")
    return int(width), int(height)



def svg_to_jpg_full(svg_path, jpg_path):
    svg_data = extract_svg_content(svg_path)


    # Configure Chrome
    options = Options()
    options.add_argument("--headless=new")
    options.add_argument("--disable-gpu")

    driver = webdriver.Chrome(options=options)
    driver.get("file://" + os.path.abspath(svg_path))

    # -------------------------------------
    # FIRST: Maximize window (safe)
    # -------------------------------------
    try:
        driver.maximize_window()
    except:
        # Some headless Chrome versions ignore maximize — safe fallback
        pass

    # -------------------------------------
    # Compute exact SVG size
    # -------------------------------------
    width, height = svg_get_dimensions(driver)

    # -------------------------------------
    # Resize viewport to EXACT SVG size
    # Avoid scrollbars → add 50px bottom margin
    # -------------------------------------
    driver.set_window_size(width*1.1, height*1.15)

    # Screenshot the entire SVG
    png_bytes = driver.get_screenshot_as_png()
    driver.quit()

    # Convert PNG → JPG
    img = Image.open(io.BytesIO(png_bytes))

    # Auto-crop to remove left/top blank margins
    img = img.crop(img.getbbox())

    img.convert("RGB").save(jpg_path, "JPEG", quality=95)
    print(f"[DONE] Saved → {jpg_path}")

from multiprocessing import Pool, cpu_count
import os, sys, json
import pyvips
from pdf2image import convert_from_path
from pathlib import Path

def convert_single_image(params):
    image_name, base_dir = params
    original_path = f"{base_dir}/{image_name}"

    if not os.path.exists(original_path):
        return f"SKIP (missing): {image_name}"


    # -------------------------- SVG → JPG via Selenium --------------------------
    if image_name.lower().endswith(".svg"):
        try:
            new_jpg = image_name[:-4] + ".jpg"   # works for .svg and .SVG
            svg_to_jpg_full(original_path, f"{base_dir}/{new_jpg}")
            return f"SVG OK: {image_name}"
        except Exception as exc:
            return f"SVG FAIL: {image_name} → {exc}"
        
    # -------------------------- JPG → already OK --------------------------
    if image_name.lower().endswith(".jpg"):
        return f"JPG skip: {image_name}"

        
    # -------------------------- PREP PDF PATH --------------------------
    pdf_path = os.path.join(
        base_dir,
        image_name.replace(".gif", ".pdf")
                  .replace(".svg", ".pdf")
                  .replace(".png", ".pdf")
                  .replace(".jpg", ".pdf")
    )

    # -------------------------- CASE A: PDF exists → convert to JPG --------------------------
    if os.path.exists(pdf_path):
        try:
            new_image = (
                image_name.replace(".gif", ".jpg")
                          .replace(".svg", ".jpg")
                          .replace(".pdf", ".jpg")
            )

            if sys.platform == "win32":
                images = convert_from_path(
                    pdf_path,
                    dpi=400,
                    fmt="jpeg",
                    jpegopt={"quality": 95}
                )
            else:
                images = convert_from_path(pdf_path, dpi=300, last_page=10)

            # Combine PDF pages → final file
            out_file = f"{base_dir}/{new_image}"
            images[0].save(out_file, "JPEG")
            return f"PDF OK: {image_name}"

        except Exception as exc:
            return f"PDF FAIL: {image_name} → {exc}"

    # -------------------------- CASE B: PNG/GIF direct processing via PyVips --------------------------
    try:
        new_image = image_name.replace(".gif", ".jpg") \
                              .replace(".png", ".jpg")

        image = pyvips.Image.new_from_file(original_path)

        # Fix transparency
        if image.bands == 4:
            image = image.flatten(background=[255, 255, 255])
        elif image.bands == 2:
            image = image.flatten(background=255)

        # Resize
        max_w, max_h = 800, 1000
        scale = min(
            1.0,
            max_w / image.width if image.width > max_w else 1.0,
            max_h / image.height if image.height > max_h else 1.0,
        )

        if scale < 1.0:
            image = image.resize(scale, kernel="lanczos3")

        # Center onto white canvas
        out_w, out_h = max_w, max_h
        left = int((out_w - image.width) / 2)
        top = int((out_h - image.height) / 2)
        image = image.embed(left, top, out_w, out_h, background=[255, 255, 255])

        # Save as JPG
        image.write_to_file(f"{base_dir}/{new_image}", Q=95, strip=True)
        return f"PNG/GIF OK: {image_name}"

    except Exception as exc:
        return f"PNG/GIF FAIL: {image_name} → {exc}"


class GaleAutomation:
    old_ids = []
    new_ids = []
    
    def __init__(self, login_url, password, year, make, model, toc_url, session_factory=None):
        self.logger = logging.getLogger(__name__)
        self.logger.info("Initializing constructors")
        self.year = year
        self.make = make
        self.model = model
        self.login_url = login_url
        self.password = password
        self.access_token = ""
        self.base_vehicle_id = ""
        self.toc_url = toc_url
        self.children_toc_id = []
        self.articles_data = []
        self.directory = f"{make}-{model}-{year}"
        self.found_images = []
        self.articles = {}
        self.timeout = 10

        self.filename = f"{self.make}-{self.model}-{self.year}"
        self.main_directory = f"{self.make}-{self.model}-{self.year}"

        self.selections = {
            "Select Year": year,
            "Select Make": make,
            "Select Model": model,
        }
        
        if os.path.exists("initial_toc_json_data.json"):
            with open("initial_toc_json_data.json", "r", encoding="utf-8") as f:
                self.manual_toc = json.load(f)
        else:
            self.manual_toc = {}
        
        self.poppler_path = None
        self.session = (session_factory or requests.Session)()
        
        if sys.platform == "win32":
            self.poppler_path = r'C:\Users\Administrator\Desktop\poppler-24.08.0-0\poppler-24.08.0\Library\bin'
            chrome_install = ChromeDriverManager().install()
            folder = os.path.dirname(chrome_install)
            print(f"CHROME DIRECTORY{folder}")
            chromedriver_path = os.path.join(folder, "chromedriver")
            service = Service(ChromeDriverManager().install())
            self.driver = webdriver.Chrome(service=service)
        else:
            chrome_install = ChromeDriverManager().install()
            folder = os.path.dirname(chrome_install)
            chromedriver_path = os.path.join(folder, "chromedriver")
            service = Service(chromedriver_path)
            self.driver = webdriver.Chrome()

        self.image_file = f"{self.filename}-found_images.json"

        if not os.path.exists(self.image_file ):
            with open(self.image_file , "w", encoding="utf-8") as f:
                json.dump({}, f)
                
    def close(self):
        try:
            if hasattr(self, "browser"):
                self.browser.close()
        except Exception:
            pass
        try:
            if self.session:
                self.session.close()
        except Exception:
            pass

    def navigate_to_website(self, url):
        self.logger.info(f"Navigating to {url}")
        self.driver.get(url)

    def wait_for_element_and_click(self, locator, wait_time=10):
        element = WebDriverWait(self.driver, wait_time).until(
            EC.element_to_be_clickable(locator)
        )
        self.logger.info(f"Clicking on element: {locator}")
        element.click()

    def find_element_and_send_keys(self, locator, text, wait_time=10):
        element = WebDriverWait(self.driver, wait_time).until(
            EC.presence_of_element_located(locator)
        )
        self.logger.info(f"Sending keys '{text}' to element: {locator}")
        element.send_keys(text)

    def login(self):
        self.navigate_to_website(self.login_url)

        form = WebDriverWait(self.driver, 20).until(
            EC.visibility_of_element_located((By.ID, "auth"))
        )
        self.logger.info("Login form found")

        _ = form.find_element(By.ID, "password")
        self.find_element_and_send_keys((By.ID, "password"), self.password)

        _ = form.find_element(By.TAG_NAME, "button")
        self.wait_for_element_and_click((By.TAG_NAME, "button"))

        time.sleep(3)
    
        self.access_token = self.driver.execute_script(
            "return window.sessionStorage.getItem('accesstoken')"
        )

        self.logger.info("Login attempt completed")

    def set_selectors(self) -> None:
        """
        selections: mapping of field placeholders to the value you want to select.
                    e.g. {"Select Year": "2024", "Select Make": "Toyota", ...}
        """
        self.logger.info("Setting selectors start")

        for placeholder_text, desired_value in self.selections.items():
            self._select_autocomplete(placeholder=placeholder_text, value=desired_value)

        WebDriverWait(self.driver, self.timeout).until(
            EC.element_to_be_clickable((By.XPATH, "//button[@label='Select']"))
        ).click()

        time.sleep(5)
        self.logger.info("Setting selectors completed")

    def _select_autocomplete(self, placeholder: str, value: str) -> None:
        """
        Opens the autocomplete dropdown for the input with given placeholder,
        types the value, waits for suggestions, and clicks the exact match.
        Raises if no match is found.
        """
        combobox_locator = (By.CSS_SELECTOR, f"input[placeholder='{placeholder}']")
        suggestions_locator = (By.CSS_SELECTOR, "ul.p-autocomplete-items li")

        try:
            combo = WebDriverWait(self.driver, self.timeout).until(
                EC.element_to_be_clickable(combobox_locator)
            )

            combo.click()
            combo.clear()
            combo.send_keys(value)

            suggestions = WebDriverWait(self.driver, self.timeout).until(
                EC.visibility_of_all_elements_located(suggestions_locator)
            )

            match = next(
                (item for item in suggestions if item.text.strip() == value), None
            )
            if not match:
                raise NoSuchElementException(
                    f"No suggestion '{value}' for '{placeholder}'"
                )

            match.click()
        except TimeoutException:
            self.logger.error(
                "Timeout while selecting a value from dropdown.",
                value=value,
                placeholder=placeholder,
            )
            raise
        except NoSuchElementException as e:
            self.logger.error(str(e))
            raise

    def download_toc_json(self):
        self.base_vehicle_id = json.loads(
            self.driver.execute_script("return window.sessionStorage.getItem('bvid')")
        )["baseVehicleId"]

        self.driver.quit()
        self.logger.info("Downloading TOC start")

        headers = HEADER.copy()
        headers["Authorization"] = f"Bearer {self.access_token}"

        response = self.session.get(
            f"{self.toc_url}{self.base_vehicle_id}", headers=headers, timeout=5
        )

        if response.status_code == 200:
            self.logger.info("Downloading TOC completed")
            self.manual_toc = response.json()["data"]
        else:
            print(f"Error: {response.status_code}")
            self.logger.error(str(response.text))
            return

        with open("initial_toc_json_data.json", "w", encoding="utf-8") as f:
            json.dump(self.manual_toc, f)

    def find_all_articles(self, data, json_toc=None) -> None:
        """A method for finding hanging articles, those are elements inside JSON which don't have any children

        {
            "tocId": 194835,
            "label": "DTC Troubleshooting: B0090-4A, B0090-92",
            "data": "DTC Troubleshooting: B0090-4A, B0090-92",
            "parentTocId": 194832,
            "children": []
        }

        This means this above element leads to articles, or it self is an article

        """
        if json_toc == None:
            json_toc = {}

        if not os.path.exists(self.directory):
            self.logger.info(f"{self.directory} directoy created")
            os.makedirs(self.directory)

        for _, element in enumerate(data):
            json_toc[element.get("label")] = {
                "parent_link": f"{element['tocId']}.html",
                "parent": "",
                "children": [],
            }

        for element in data:
            if len(element["children"]) > 0:
                json_toc[element.get("label")]["children"].append(element["children"])
                self.find_all_articles(
                    element["children"],
                    json_toc=json_toc[element.get("label")],
                )
            else:
                self.children_toc_id.append(element["tocId"])

    def generate_children_toc_html(self, last_finished_index: int = 0):
        headers = HEADER
        headers["Authorization"] = f"Bearer {self.access_token}"

        current_crawled_index = last_finished_index - 1
        for parentTocId in tqdm(
            self.children_toc_id[last_finished_index : len(self.children_toc_id)]
        ):
            time.sleep(0.8)

            children_toc_data = None
            response = self.session.get(
                f"{self.toc_url}/articlelist/{self.base_vehicle_id}/{parentTocId}",
                headers=headers,
            )
            if response.status_code == 200:
                current_crawled_index += 1
                children_toc_data = response.json()
            else:
                with open("current_crawled_index.txt", mode="w", encoding="utf-8") as f:
                    f.write(str(current_crawled_index))

                self.logger.error(f"Error: {response.status_code}")
                return

            """
            example of a response with duplicate values:
            [
                {'articleId': 821175, 'applicableVehicle': 'Honda, PILOT, With Auto Idle Stop System, TRS-Circuit Diagram'},
                {'articleId': 821175, 'applicableVehicle': 'Honda, PILOT, With Auto Idle Stop System, TRS-Circuit Diagram'},
                {'articleId': 818366, 'applicableVehicle': 'Honda, PILOT, Without Auto Idle Stop System, TRS-Circuit Diagram'},
                {'articleId': 818366, 'applicableVehicle': 'Honda, PILOT, Without Auto Idle Stop System, TRS-Circuit Diagram'}
            ]
            example of a respone which leads traight to article (None pages anomaly)
            [
                {'articleId': 817207, 'applicableVehicle': None}
            ]
            """

            if children_toc_data:
                # # template = ""
                # parentTocName = self.get_parent_toc_name(
                #     children_toc_data["repairTocElements"]["attributes"][0]
                # )
                # self.articles.append({})

                found_articles = {}

                for _, element in enumerate(
                    children_toc_data["repairApplicableVehicles"]
                ):
                    if element["articleId"] not in found_articles:
                        found_articles[element["articleId"]] = {
                            "subAritcle": element.get("applicableVehicle")
                        }

                self.articles[parentTocId] = found_articles

                # article_data = {
                #     "bvid": self.base_vehicle_id,
                #     "parentTocName": parentTocName,
                #     "parentTocId": parentTocId,
                #     "articleIds": [element["articleId"]],
                # }

                # self.articles_data.append(article_data)
                # if element["applicableVehicle"] is None:
                #     element["applicableVehicle"] = parentTocName
                # template += f"""<li class="dm" id="hitList{index}"><a href="{element['articleId']}.html" id="hitListLink{index}" name="level{index}" title="">{element['applicableVehicle']}</a></li>"""

                # html_file = f"{parentTocId}.html"
                # with open(f"{self.directory}/{html_file}", "w") as f:
                #     header = """<head><title>Applicable Vehicle:</title></head>"""
                #     f.write(header + template)
                #     # f.write(TEMPLATE_HEAD + template + TEMPLATE_FOOT)

                # with open("articles_data.json", "w", encoding="utf-8") as f:
                #     json.dump(self.articles_data, f)

                # self.logger.info(
                #     f"HTML children file generated in {self.directory}/{html_file}"
                # )
                # self.logger.info("...............Waiting...............")
            else:
                self.logger.info("...............Waiting...............")

        with open("articles_json_data.json", "w", encoding="utf-8") as f:
            json.dump(self.articles, f)

    def get_parent_toc_name(self, attribute):
        attribute_keys = list(attribute.keys())

        def extract_number(name):
            return int(name.replace("section", "").replace("Name", ""))

        return attribute[sorted(attribute_keys, key=extract_number)[-1]]

    def generate_article_content(self):
        self.logger.info("Generating Content HTML start")

        headers = HEADER
        headers["Authorization"] = f"Bearer {self.access_token}"
        headers["Content-Length"] = "148"
        headers["Content-Type"] = "application/json"

        articles_for_download = []

        for parent_article_id, articles in self.articles.items():
            # print(parent_article_id)
            for article_id in articles.keys():
                # print(article_id)
                articles_for_download.append(
                    {
                        "bvid": self.base_vehicle_id,
                        "articleIds": [article_id],
                        "parentTocName": "",
                        "parentTocId": parent_article_id,
                    }
                )
            # articles_for_download.extend(list(articles.keys()))

        for article in tqdm(articles_for_download):
            # TODO: this was commented out so we can re-download articles
            if os.path.exists(f"{self.directory}/{article['articleIds'][0]}.html"):
                continue
            content_data = None
            response = self.session.post(
                f"{self.toc_url}article", json=article, headers=headers
            )
            if response.status_code == 200:
                content_data = response.json()
            else:
                print(article)
                print(response.status_code)
                print(str(response.text))
                self.logger.error(
                    "Failed to get article content"
                    # article=article,
                    # error_code=response.status_code,
                    # response=str(response.text)
                )
                return

            if content_data:
                # print(content_data)
                time.sleep(0.8)

                conversion = JsonToHtmlConverter(
                    content_data,
                    article_map=self.articles,
                    filename=self.main_directory,
                )
                html_file = f"{self.directory}/{article['articleIds'][0]}.html"

                file_data = {}
                try:
                    with open(
                        f"{self.filename}-found_images.json", "r", encoding="utf-8"
                    ) as f:
                        file_data = json.load(f)
                        file_data.update(conversion.found_images)
                except Exception:
                    with open(
                        f"{self.main_directory}-found_images.json", "w", encoding="utf-8"
                    ) as f:
                        json.dump({}, f)

                with open(
                    f"{self.main_directory}-found_images.json", "w", encoding="utf-8"
                ) as f:
                    json.dump(file_data, f)

                with open(html_file, mode="w", encoding="utf-8") as f:
                    header = f"""<head><title>{conversion.title}</title></head>"""
                    f.write(header + conversion.html_content)

                # self.logger.info(
                #     f"HTML contet file generated in {self.directory}/{html_file}"
                # )
                # self.logger.info("...............Waiting...............")
            else:
                self.logger.error(f"Missing content data for: {article}")
                # self.logger.info("...............Waiting...............")
        return True


    def convert_array_of_images(self, images, file_name):
        total_height = sum(img.height for img in images)
        max_width = max(img.width for img in images)

        new_image = Image.new("RGB", (max_width, total_height))

        # Paste images into the new image
        current_height = 0
        for img in images:
            new_image.paste(img, (0, current_height))
            current_height += img.height

        self.logger.info(f"Merged {len(images)} PDF pages to {file_name}")

        image = new_image.convert("RGB")  # convert image to JPG
        # new_image.save(file_name, "JPEG")

        # max_w=800
        # max_h=1000
        # dpi = 300

        # orig_w, orig_h = image.size
        # scale = min(1.0, max_w / orig_w, max_h / orig_h)

        # # 2) PIL.Image.resize wants a (width, height) tuple + resample filter
        # if scale < 1.0:
        #     new_size = (int(orig_w * scale), int(orig_h * scale))
        #     image = image.resize(new_size, Image.LANCZOS)

        # # 3) “embed” on a white background of size (max_w, max_h)
        # canvas = Image.new("RGB", (max_w, max_h), (255, 255, 255))
        # left = (max_w  - image.width)  // 2
        # top  = (max_h  - image.height) // 2
        # canvas.paste(image, (left, top))

        # 4) save as JPEG
        image.save(
            file_name,
            "JPEG",
            quality=95,        # higher quality
            subsampling=0,     # prevents chroma blur
            optimize=True
        )

    def download_and_convert_images(self, redownload=True):
        # ----------------------------------------------------
        # LOAD IMAGE LIST
        # ----------------------------------------------------
        with open(f"{self.main_directory}-found_images.json", "r", encoding="utf-8") as f:
            manual_images = json.load(f)

        base_dir = f"{self.make}-{self.model}-{self.year}"
        os.makedirs(base_dir, exist_ok=True)

        self.logger.info("Found %s images", len(manual_images))

        # ====================================================
        #  PHASE 1 — DOWNLOAD ALL IMAGES
        # # ====================================================
        # for image_name, image_url in tqdm(manual_images.items(), desc="Downloading"):
        #     target_path = f"{base_dir}/{image_name}"

        #     # Skip if already exists
        #     if not redownload and os.path.exists(target_path):
        #         continue

        #     if image_name.endswith(".mp4"):
        #         continue

        #     try:
        #         r = self.session.get(image_url, stream=True)
        #         with open(target_path, "wb") as f:
        #             f.write(r.content)
        #     except Exception as exc:
        #         self.logger.info("Failed download %s → %s", image_name, exc)

        # ====================================================
        #  PHASE 2 — MULTIPROCESSING CONVERSION
        # ====================================================
        to_convert = [(image_name, base_dir) for image_name in manual_images.keys()]

        workers = max(cpu_count() - 1, 1)
        self.logger.info("Starting multiprocessing conversion with %s workers", workers)

        with Pool(processes=workers) as pool:
            for result in tqdm(pool.imap_unordered(convert_single_image, to_convert),
                            total=len(to_convert),
                            desc="Converting"):
                self.logger.info(result)

    def find_empty_children(self, json_data):
        empty_children = []

        # Base case: if json_data is a dictionary
        if isinstance(json_data, dict):
            if (
                "children" in json_data
                and isinstance(json_data["children"], list)
                and not json_data["children"]
            ):
                empty_children.append(json_data)

            for _, value in json_data.items():
                empty_children.extend(self.find_empty_children(value))

        # Recursive case: if json_data is a list
        elif isinstance(json_data, list):
            for item in json_data:
                empty_children.extend(self.find_empty_children(item))

        return empty_children

    def get_new_ids(self, end_children):
        for end_child in end_children:
            if os.path.exists(f"{self.directory}/{end_child.get('tocId')}.html"):
                with open(f"{self.directory}/{end_child['tocId']}.html", "r", encoding="utf-8") as f:
                    soup = BeautifulSoup(f.read(), features="html.parser")
                    link = soup.find("a")
                    if link and end_child.get("label") == link.text:
                        self.old_ids.append(int(end_child["tocId"]))
                        self.new_ids.append(int(link["href"].replace(".html", "")))

        with open(f"{self.directory}/old_ids.txt", "w", encoding="utf-8") as f:
            for old_id in self.old_ids:
                f.write(str(old_id))
                f.write("\n")

        with open(f"{self.directory}/new_ids.txt", "w", encoding="utf-8") as f:
            for new_id in self.new_ids:
                f.write(str(new_id))
                f.write("\n")

    def fix_broken_links(self) -> None:
        for parent_article_id, aritcle_items in self.articles.items():
            if len(aritcle_items) == 1:
                continue
            else:
                template = ""
                print(f"{parent_article_id} fixed missing file.")
                for article_id, aritcle_item in aritcle_items.items():
                    template += f"""<li class="dm" id="hitList"><a href="{article_id}.html" id="hitListLink" name="level" title="">{aritcle_item['subAritcle']}</a></li>"""
                html_file = f"{self.filename}/{parent_article_id}.html"
                with open(f"{html_file}", "w", encoding="utf-8") as f:
                    header = """<head><title>Applicable Vehicle:</title></head>"""
                    f.write(header + template)

    def handle_broken_hyperlinks(self) -> None:
        html_files = [f for f in os.listdir(self.main_directory) if f.endswith('.html')]

        for filename in tqdm(html_files, desc="Processing broken hyperlinks inside HTML files"):
            filepath = os.path.join(self.main_directory, filename)
            with open(filepath, 'r', encoding='utf-8') as f:
                soup = BeautifulSoup(f, 'html.parser')

            changed = False
            for a in soup.find_all('a', href=True):
                old_href = a['href']
                if not os.path.exists(os.path.join(self.main_directory, old_href)):
                    key = os.path.splitext(old_href)[0]
                    if key in self.articles:
                        if len(list(self.articles[key].keys())) == 1:
                            new_href = list(self.articles[key].keys())[0] + '.html'
                            a['href'] = new_href
                            changed = True

            if changed:
                with open(filepath, 'w', encoding='utf-8') as f:
                    f.write(str(soup))

    def generate_index_page(self, toc) -> None:
        html = ""

        for toc_file in toc:
            html += self._generate_toc_section(toc_file)

        with open(f"{self.filename}/index.html", mode="w", encoding="utf-8",) as f:
            f.write(html)

    def _generate_toc_section(self, data) -> str:
        if isinstance(data, dict):
            label = data.get("label", "")
            children = data.get("children", [])
            toc_id = data.get("tocId", "")

            if len(children) == 0:
                articles = self.articles.get(str(toc_id))

                if articles is None:
                    return ""

                if len(list(articles.keys())) == 1:
                    # this means it should lead directly to an article
                    article_id = list(articles.keys())[0]
                    html = f"<li><a href='{article_id}.html'>{label}</a>"
                else:
                    html = f"<li>{label}<ul>"
                    for article_id, article_info in articles.items():
                        sub_article = article_info.get("subAritcle", "")
                        html += (
                            f"<li><a href='{article_id}.html'>{sub_article}</a></li>"
                        )
                    html += "</ul></li>"
            else:
                html = f"<li>{label}"
            if children:
                html += "<ul>"
                for child in children:
                    html += self._generate_toc_section(child)
                html += "</ul>"
            html += "</li>"

        elif isinstance(data, list):
            html = ""
            for item in data:
                html += self._generate_toc_section(item)

        else:
            html = ""

        return html


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)

    login_url = os.environ.get("LOGIN_URL")
    toc_url = os.environ.get("TOC_URL")
    password = os.environ.get("PASSWORD")
    year = os.environ.get("YEAR")
    make = os.environ.get("MAKE")
    model = os.environ.get("MODEL")

    gale_automation = GaleAutomation(login_url, password, year, make, model, toc_url)

    # # browser operations
    gale_automation.login()
    gale_automation.set_selectors()

    # #download initial JSON ToC
    gale_automation.download_toc_json()
    
    if not os.path.exists("articles_json_data.json"):
        gale_automation.find_all_articles(gale_automation.manual_toc)

        if os.path.exists("current_crawled_index.txt"):
            if os.path.exists("articles_json_data_temp.json"):
                with open("articles_json_data_temp.json", "r", encoding="utf-8") as f:
                    gale_automation.articles = json.load(f)

            with open("current_crawled_index.txt", mode="r", encoding="utf-8") as f:
                last_finished_index = f.read().strip()
                laconvert_array_of_imagesst_finished_index = (
                    int(last_finished_index)
                    if last_finished_index and isinstance(last_finished_index, str)
                    else 0
                )
        else:
            last_finished_index = 0

        gale_automation.generate_children_toc_html(
            last_finished_index=last_finished_index
        )

        with open("articles_json_data_temp.json", "w", encoding="utf-8") as f:
            json.dump(gale_automation.articles, f)
    
    if os.path.exists("articles_json_data.json"):
        with open("articles_json_data.json", "r", encoding="utf-8") as f:
            gale_automation.articles = json.load(f)
        # try:
        #     finished_aritcle_download=gale_automation.generate_article_content()
        # except Exception as e:
        #     print(e)
        # if finished_aritcle_download:
            # gale_automation.generate_index_page(gale_automation.manual_toc)
            # gale_automation.fix_broken_links()
            # gale_automation.handle_broken_hyperlinks()
        gale_automation.download_and_convert_images()

            # os.remove("initial_toc_json_data.json")
            # os.remove("articles_json_data.json")
            # os.remove(f"{make}-{model}-{year}-found_images.json")

        print("All process completed successfully!")
