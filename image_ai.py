from PIL import Image

def verify_image(image_path):

    try:

        image = Image.open(image_path)

        width, height = image.size

        if width < 500 or height < 500:

            return {
                "status": "Rejected",
                "reason": "Image resolution is too low."
            }

        return {
            "status": "Approved",
            "reason": "Image looks valid."
        }

    except Exception:

        return {
            "status": "Rejected",
            "reason": "Invalid image file."
        }