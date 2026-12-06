import hashlib
import json

from django.db import transaction

from radiographs.models import RadiographAnalysisAudit

GENESIS_HASH = "0" * 64


def _canonical_payload(payload):
    return json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )


def _record_digest(previous_hash, payload):
    return hashlib.sha256(
        f"{previous_hash}\n{_canonical_payload(payload)}".encode("utf-8")
    ).hexdigest()


@transaction.atomic
def record_analysis(radiograph):
    previous = (
        RadiographAnalysisAudit.objects.select_for_update().order_by("-pk").first()
    )
    previous_hash = previous.record_hash if previous else GENESIS_HASH
    payload = {
        "radiograph_id": radiograph.pk,
        "patient_id": radiograph.patient_id,
        "predictions": radiograph.analysis_predictions,
        "analyzed_at": radiograph.analyzed_at.isoformat(),
    }
    return RadiographAnalysisAudit.objects.create(
        radiograph_id=radiograph.pk,
        patient_id=radiograph.patient_id,
        analyzed_at=radiograph.analyzed_at,
        payload=payload,
        previous_hash=previous_hash,
        record_hash=_record_digest(previous_hash, payload),
    )


def verify_chain():
    previous_hash = GENESIS_HASH
    for record in RadiographAnalysisAudit.objects.order_by("pk").iterator():
        expected_hash = _record_digest(previous_hash, record.payload)
        if record.previous_hash != previous_hash or record.record_hash != expected_hash:
            return False
        previous_hash = record.record_hash
    return True


def latest_record_for(radiograph):
    record = RadiographAnalysisAudit.objects.filter(
        radiograph_id=radiograph.pk,
        analyzed_at=radiograph.analyzed_at,
    ).order_by("-pk").first()
    return record
