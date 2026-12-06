import io
import json
import zipfile

from PIL import Image

from ai_integration.roboflow import prepare_radiograph_image_bytes

MAX_TRAINING_IMAGES = 100
MAX_TRAINING_ARCHIVE_BYTES = 100 * 1024 * 1024


def build_caries_training_archive(reviews):
    images = []
    annotations = []
    archive_buffer = io.BytesIO()
    with zipfile.ZipFile(archive_buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for image_id, review in enumerate(reviews, start=1):
            if image_id > MAX_TRAINING_IMAGES:
                raise ValueError(
                    f"La exportación admite hasta {MAX_TRAINING_IMAGES} radiografías por archivo."
                )
            radiograph = review.radiograph
            image_bytes = prepare_radiograph_image_bytes(radiograph)
            with Image.open(io.BytesIO(image_bytes)) as image:
                width, height = image.size
            image_path = f"images/case_{image_id:05d}.png"
            archive.writestr(image_path, image_bytes)
            if archive_buffer.tell() > MAX_TRAINING_ARCHIVE_BYTES:
                raise ValueError(
                    "El archivo supera el límite de 100 MB. Exporta menos casos por vez."
                )
            images.append(
                {
                    "id": image_id,
                    "file_name": image_path,
                    "width": width,
                    "height": height,
                }
            )
            for polygon in review.caries_polygons:
                pixel_points = [
                    (float(x) * width, float(y) * height) for x, y in polygon
                ]
                area = _polygon_area(pixel_points)
                if area <= 0:
                    raise ValueError(
                        f"Radiograph review {review.pk} contains an empty caries polygon."
                    )
                x_coordinates = [point[0] for point in pixel_points]
                y_coordinates = [point[1] for point in pixel_points]
                x_min, x_max = min(x_coordinates), max(x_coordinates)
                y_min, y_max = min(y_coordinates), max(y_coordinates)
                annotations.append(
                    {
                        "id": len(annotations) + 1,
                        "image_id": image_id,
                        "category_id": 1,
                        "segmentation": [
                            [
                                coordinate
                                for point in pixel_points
                                for coordinate in point
                            ]
                        ],
                        "area": area,
                        "bbox": [x_min, y_min, x_max - x_min, y_max - y_min],
                        "iscrowd": 0,
                    }
                )

        dataset = {
            "info": {
                "description": "SADiR clinician-reviewed dental caries segmentation cases",
                "version": "1.0",
            },
            "licenses": [],
            "images": images,
            "annotations": annotations,
            "categories": [
                {"id": 1, "name": "caries", "supercategory": "dental_lesion"}
            ],
        }
        archive.writestr(
            "_annotations.coco.json",
            json.dumps(dataset, ensure_ascii=True, separators=(",", ":")),
        )
    return archive_buffer.getvalue()


def _polygon_area(points):
    return abs(
        sum(
            x1 * y2 - x2 * y1
            for (x1, y1), (x2, y2) in zip(points, points[1:] + points[:1])
        )
    ) / 2
