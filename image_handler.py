import json
import os
import requests
from tqdm import tqdm
from PIL import Image
from pdf2image import convert_from_path
import pyvips

unsupported_video_extensions = (".mp4",)
default_image_size = (300, 1000)


def download_and_convert_images(make, model, year):
    base_dir = f"{make}-{model}-{year}"
    filename = f"{make}-{model}-{year}-found_images.json"

    with open(filename, "r") as f:
        manual_images = json.load(f)

    print(f"Found {len(manual_images)} images inside the manual pages.")

    for image_name, image_url in tqdm(manual_images.items()):
        if is_supported_format(image_name):
            continue

        download_image(base_dir, image_name, image_url)

        if ".jpg" in image_name:
            continue

        if image_already_converted(base_dir, image_name):
            convert_images_from_pdf(base_dir, image_name)
        else:
            convert_image_directly(base_dir, image_name)


def is_supported_format(image_name):
    return any(ext in image_name for ext in unsupported_video_extensions)


def download_image(base_dir, image_name, image_url):
    svg = requests.get(image_url, stream=True)
    with open(f"{base_dir}/{image_name}", mode="wb") as f:
        f.write(svg.content)


def image_already_converted(base_dir, image_name):
    converted_image_path = get_converted_image_path(base_dir, image_name)
    return os.path.exists(converted_image_path)


def get_converted_image_path(base_dir, image_name):
    return f"{base_dir}/{image_name.replace('.gif', '.pdf').replace('.svg', '.pdf').replace('.png', '.pdf').replace('.jpg', '.pdf')}"


def convert_images_from_pdf(base_dir, image_name):
    try:
        converted_image_path = get_converted_image_path(base_dir, image_name)
        new_image = get_new_image_name(image_name)
        images = convert_from_path(converted_image_path, size=default_image_size)
        convert_array_of_images(images, f"{base_dir}/{new_image}")
    except Exception as exc:
        print(f"Had to skip {image_name}, failed to convert it to PDF->PNG, {exc}")


def convert_array_of_images(images, file_name, target_size=(300, 1000)):
    total_height = 0
    resized_images = []

    # Dynamically scale down each image while maintaining the aspect ratio
    for img in images:
        resized_img = resize_image(img, target_size)
        resized_images.append(resized_img)
        total_height += resized_img.height

    # Create a new image to paste all resized images into
    new_image = Image.new("RGB", (target_size[0], total_height))

    current_height = 0
    for img in resized_images:
        new_image.paste(img, (0, current_height))
        current_height += img.height

    print(f"Merged {len(images)} PDF pages to {file_name}")

    new_image = new_image.convert("RGB")  # Convert image to JPG
    new_image.save(file_name, "JPEG")


def resize_image(img, target_size):
    img.thumbnail(target_size, Image.LANCZOS)
    new_img = Image.new("RGB", (img.width, img.height), (255, 255, 255))
    new_img.paste(img, (0, 0))
    return new_img


def convert_image_directly(base_dir, image_name):
    try:
        new_image = get_new_image_name(image_name)
        image = pyvips.Image.new_from_file(
            f"{base_dir}/{image_name}", access="sequential"
        )

        if ".png" in image_name or ".svg" in image_name:
            image = flatten_image(image)

        if image_exceeds_size(image, 300, 400):
            image = resize_image(image, default_image_size)

        image.write_to_file(f"{base_dir}/{new_image}")
    except:
        print(f"Had to skip {image_name}, failed to convert it to SVG/GIF->PNG")


def get_new_image_name(image_name):
    return (
        image_name.replace(".gif", ".jpg")
        .replace(".svg", ".jpg")
        .replace(".png", ".jpg")
    )


def flatten_image(image):
    if image.bands == 4:
        return image.flatten(background=[255, 255, 255])
    elif image.bands == 2:
        return image.flatten(background=255)
    return image


def image_exceeds_size(image, max_width, max_height):
    return image.width > max_width and image.height > max_height


# def resize_image(image, max_width, max_height):
#     scale_width = max_width / image.width
#     scale_height = max_height / image.height
#     return image.resize(min(scale_width, scale_height))
