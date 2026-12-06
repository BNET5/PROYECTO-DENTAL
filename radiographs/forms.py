import json
import math
import warnings

from django import forms
from PIL import Image, UnidentifiedImageError
from pydicom.errors import InvalidDicomError

from radiographs.dicom import MAX_DICOM_PIXELS, decode_dicom_dataset
from radiographs.models import Radiograph

MAX_RADIOGRAPH_SIZE = 20 * 1024 * 1024
ALLOWED_IMAGE_FORMATS = {"JPEG", "PNG", "TIFF"}
MAX_IMAGE_DIMENSION = 12000


class RadiographUploadForm(forms.ModelForm):
    image = forms.FileField(label="Archivo de radiografía")

    class Meta:
        model = Radiograph
        fields = ("radiograph_type", "image", "notes")

    def clean_image(self):
        image_file = self.cleaned_data["image"]
        if image_file.size > MAX_RADIOGRAPH_SIZE:
            raise forms.ValidationError("La radiografía no puede superar 20 MB.")
        image_file.seek(0)
        if _has_dicom_preamble(image_file):
            try:
                dataset, pixels = decode_dicom_dataset(image_file)
            except (
                InvalidDicomError,
                ImportError,
                NotImplementedError,
                OSError,
                RuntimeError,
                TypeError,
                ValueError,
            ) as error:
                raise forms.ValidationError(
                    "El DICOM no se puede leer. Verifica el archivo y que su compresión sea compatible."
                ) from error
            rows = int(getattr(dataset, "Rows", 0))
            columns = int(getattr(dataset, "Columns", 0))
            if rows <= 0 or columns <= 0 or rows * columns > MAX_DICOM_PIXELS:
                raise forms.ValidationError("El DICOM no tiene dimensiones válidas o supera el límite de píxeles.")
            is_color = pixels.ndim == 3 and pixels.shape[-1] in (3, 4)
            is_multiframe_grayscale = (
                pixels.ndim == 3
                and int(getattr(dataset, "NumberOfFrames", 1)) > 1
            )
            if pixels.ndim not in (2, 3) or (
                pixels.ndim == 3
                and not is_color
                and not is_multiframe_grayscale
            ):
                raise forms.ValidationError("El DICOM contiene una imagen en un formato no compatible.")
            self.cleaned_data["file_format"] = Radiograph.FileFormat.DICOM
            image_file.seek(0)
            return image_file
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error", Image.DecompressionBombWarning)
                image_file.seek(0)
                image = Image.open(image_file)
                if image.format not in ALLOWED_IMAGE_FORMATS:
                    raise forms.ValidationError("Formato no admitido. Usa JPEG, PNG o TIFF.")
                if (
                    image.width > MAX_IMAGE_DIMENSION
                    or image.height > MAX_IMAGE_DIMENSION
                    or image.width * image.height > MAX_DICOM_PIXELS
                ):
                    raise forms.ValidationError("La imagen excede las dimensiones máximas admitidas.")
                image.verify()
                self.cleaned_data["file_format"] = {
                    "JPEG": Radiograph.FileFormat.JPEG,
                    "PNG": Radiograph.FileFormat.PNG,
                    "TIFF": Radiograph.FileFormat.TIFF,
                }[image.format]
        except forms.ValidationError:
            raise
        except (UnidentifiedImageError, OSError, Image.DecompressionBombError, Image.DecompressionBombWarning) as error:
            raise forms.ValidationError("Formato no admitido. Usa DICOM, JPEG, PNG o TIFF válidos.") from error
        finally:
            image_file.seek(0)
        return image_file


class RadiographReviewForm(forms.Form):
    caries_polygons = forms.CharField(widget=forms.HiddenInput, max_length=100_000)
    no_caries_observed = forms.BooleanField(required=False)
    training_consent_confirmed = forms.BooleanField(required=False)
    training_image_clear = forms.BooleanField(required=False)

    def clean_caries_polygons(self):
        raw_polygons = self.cleaned_data["caries_polygons"]
        try:
            polygons = json.loads(raw_polygons)
        except json.JSONDecodeError as error:
            raise forms.ValidationError("Las zonas marcadas no tienen un formato válido.") from error
        if not isinstance(polygons, list) or len(polygons) > 50:
            raise forms.ValidationError("Marca como máximo 50 zonas de caries.")

        validated_polygons = []
        total_points = 0
        for polygon in polygons:
            if not isinstance(polygon, list) or not 3 <= len(polygon) <= 100:
                raise forms.ValidationError(
                    "Cada zona debe contener entre 3 y 100 puntos."
                )
            total_points += len(polygon)
            if total_points > 2_000:
                raise forms.ValidationError("El marcado contiene demasiados puntos.")
            validated_polygon = []
            for point in polygon:
                if not isinstance(point, list) or len(point) != 2:
                    raise forms.ValidationError("Un punto del marcado no es válido.")
                coordinates = []
                for coordinate in point:
                    if (
                        isinstance(coordinate, bool)
                        or not isinstance(coordinate, (int, float))
                        or not math.isfinite(coordinate)
                        or not 0 <= coordinate <= 1
                    ):
                        raise forms.ValidationError(
                            "Las coordenadas deben estar dentro de la imagen."
                        )
                    coordinates.append(float(coordinate))
                validated_polygon.append(coordinates)
            area = abs(
                sum(
                    x1 * y2 - x2 * y1
                    for (x1, y1), (x2, y2) in zip(
                        validated_polygon,
                        validated_polygon[1:] + validated_polygon[:1],
                    )
                )
            )
            if area == 0:
                raise forms.ValidationError(
                    "Cada zona debe formar un contorno cerrado con área."
                )
            validated_polygons.append(validated_polygon)
        return validated_polygons

    def clean(self):
        cleaned_data = super().clean()
        polygons = cleaned_data.get("caries_polygons", [])
        no_caries_observed = cleaned_data.get("no_caries_observed", False)
        if no_caries_observed and polygons:
            raise forms.ValidationError(
                "Quita las zonas marcadas o desmarca la opción de no observar caries."
            )
        if not no_caries_observed and not polygons:
            raise forms.ValidationError(
                "Marca las zonas observadas o confirma que no observas caries."
            )
        if (
            cleaned_data.get("training_consent_confirmed", False)
            and not cleaned_data.get("training_image_clear", False)
        ):
            raise forms.ValidationError(
                "Para autorizar el entrenamiento, confirma que la imagen no muestra "
                "nombres, documentos ni otros identificadores."
            )
        return cleaned_data


def _has_dicom_preamble(image_file):
    image_file.seek(128)
    signature = image_file.read(4)
    image_file.seek(0)
    return signature == b"DICM"
