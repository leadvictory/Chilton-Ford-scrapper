import os
import io
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from PIL import Image
import time
# ---------------------------------------------------------
# Read raw SVG content
# ---------------------------------------------------------
def extract_svg_content(svg_path):
    with open(svg_path, "r", encoding="utf-8", errors="ignore") as f:
        return f.read()


# ---------------------------------------------------------
# Compute real SVG dimensions using JavaScript
# ---------------------------------------------------------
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


# ---------------------------------------------------------
# Convert full SVG → JPG using headless Chrome
# ---------------------------------------------------------
def svg_to_jpg_full(svg_path, jpg_path):
    svg_data = extract_svg_content(svg_path)

    # Create temporary HTML wrapper
    html_path = svg_path + ".html"
    html = f"""
    <html>
    <body style="margin:0;padding:0;background:white;">
        {svg_data}
    </body>
    </html>
    """
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(html)

    # Configure Chrome
    options = Options()
    # options.add_argument("--headless=new")
    options.add_argument("--disable-gpu")

    driver = webdriver.Chrome(options=options)
    driver.get("file://" + os.path.abspath(svg_path))

    # Try maximizing window
    try:
        driver.maximize_window()
    except:
        pass  # headless fallback

    # Compute exact SVG size
    width, height = svg_get_dimensions(driver)

    # Adjust viewport size
    driver.set_window_size(int(width * 1.1), int(height * 1.15))

    # Take screenshot
    png_bytes = driver.get_screenshot_as_png()
    # time.sleep(100)
    driver.quit()

    # Convert PNG → JPG
    img = Image.open(io.BytesIO(png_bytes))
    img = img.crop(img.getbbox())  # auto-crop empty borders
    img.convert("RGB").save(jpg_path, "JPEG", quality=95)

    os.remove(html_path)
    print(f"[DONE] Saved → {jpg_path}")


# ---------------------------------------------------------
# TEST CODE
# Convert: Ford/EQ2151082_EQ2.SVG → Ford/EQ2151082_EQ2.jpg
# ---------------------------------------------------------
if __name__ == "__main__":
    base_dir = "Ford-F-150-2023"
    svg_name = "EQ2151082_EQ2.SVG"

    svg_path = os.path.join(base_dir, svg_name)
    jpg_path = os.path.join(svg_name.replace(".SVG", ".jpg"))

    print(f"[TEST] Converting {svg_path} → {jpg_path}")

    try:
        svg_to_jpg_full(svg_path, jpg_path)
        print("[SUCCESS] Conversion complete.")
    except Exception as e:
        print("[ERROR]", e)
