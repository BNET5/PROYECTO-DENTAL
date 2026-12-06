import io

import numpy as np
import pydicom
from PIL import Image

MAX_DICOM_PIXELS = 20_000_000


def decode_dicom_dataset(file_object):
    file_object.seek(0)
    dataset = pydicom.dcmread(file_object, force=False)
    rows = int(getattr(dataset, "Rows", 0))
    columns = int(getattr(dataset, "Columns", 0))
    frames = int(getattr(dataset, "NumberOfFrames", 1))
    if (
        rows <= 0
        or columns <= 0
        or frames <= 0
        or rows * columns * frames > MAX_DICOM_PIXELS
    ):
        raise ValueError("Invalid DICOM image dimensions.")
    if "PixelData" not in dataset:
        raise ValueError("DICOM file contains no pixel data.")
    pixels = dataset.pixel_array
    return dataset, pixels


def render_dicom_preview(file_object):
    dataset, pixels = decode_dicom_dataset(file_object)
    frames = int(getattr(dataset, "NumberOfFrames", 1))
    if frames > 1:
        pixels = pixels[0]

    if pixels.ndim == 2:
        pixels = _render_grayscale(dataset, pixels)
        preview = Image.fromarray(pixels)
    elif pixels.ndim == 3 and pixels.shape[-1] in (3, 4):
        pixels = _to_uint8(pixels)
        preview = Image.fromarray(pixels)
    else:
        raise ValueError("Unsupported DICOM pixel layout.")

    output = io.BytesIO()
    preview.save(output, format="PNG")
    return output.getvalue()


def _render_grayscale(dataset, pixels):
    values = pixels.astype(np.float32)
    values = values * float(getattr(dataset, "RescaleSlope", 1))
    values += float(getattr(dataset, "RescaleIntercept", 0))

    if "WindowCenter" in dataset and "WindowWidth" in dataset:
        center_value = dataset.WindowCenter
        width_value = dataset.WindowWidth
        center = float(center_value if np.isscalar(center_value) else center_value[0])
        width = float(width_value if np.isscalar(width_value) else width_value[0])
    else:
        low, high = np.percentile(values, (1, 99))
        if high <= low:
            low, high = float(values.min()), float(values.max())
        if high <= low:
            return np.zeros(values.shape, dtype=np.uint8)
        center = (float(high) + float(low)) / 2
        width = float(high) - float(low)

    if width <= 1:
        rendered = (values > center - 0.5).astype(np.uint8) * 255
    else:
        low = center - 0.5 - (width - 1) / 2
        high = center - 0.5 + (width - 1) / 2
        rendered = np.clip((values - low) / (high - low), 0, 1)
        rendered = np.rint(rendered * 255).astype(np.uint8)
    if getattr(dataset, "PhotometricInterpretation", "") == "MONOCHROME1":
        rendered = 255 - rendered
    return rendered


def _to_uint8(pixels):
    if pixels.dtype == np.uint8:
        return pixels
    low, high = np.percentile(pixels, (1, 99))
    if high <= low:
        return np.zeros(pixels.shape, dtype=np.uint8)
    scaled = np.clip((pixels.astype(np.float32) - low) / (high - low), 0, 1)
    return np.rint(scaled * 255).astype(np.uint8)
