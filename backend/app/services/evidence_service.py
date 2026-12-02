from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.auth.evidence_access import (
    evidence_context, observation_context, require_customer_report, require_inspection_evidence,
)
from app.models.carpet import Carpet
from app.models.carpet_inspection import CarpetInspection
from app.models.carpet_stain import CarpetStain
from app.models.evidence import CarpetDamage, CarpetMediaConsent, CarpetObservationPhoto, CarpetPhoto, MediaFile
from app.models.quote import Quote
from app.models.quote_item import QuoteItem
from app.models.stain_type import StainType
from app.schemas.evidence import CarpetPhotoConsentResponse, CarpetPhotoConsentUpdate
from app.services.carpet_service import CarpetService
from app.services.order_policy_service import photo_storage_consent
from app.services.photo_storage import PhotoStorage, validate_photo
from app.services.stain_service import StainService


AFTER_PHOTO_STATUSES = {
    "washed", "drying", "quality_control", "rework", "packaged",
    "ready_for_delivery", "out_for_delivery", "delivered",
}
CARPET_CONSENTS = {
    "photo_storage": ("1", "Yüklediğim fotoğrafların Halılarım bölümünde saklanmasına izin veriyorum."),
    "ai_analysis": (
        "1",
        "Halı kartımdaki fotoğrafın tür, doku, leke ve hasar tahmini için analiz edilmesine ve "
        "bu amaçla yapılandırılan analiz hizmetine iletilmesine izin veriyorum. "
        "İznimi geri çektiğimde bu halı için yeni analiz başlatılmaz.",
    ),
}


class EvidenceService:
    @staticmethod
    def _find_photo_retry(session: Session, user_id: int, photo: CarpetPhoto, metadata: dict, storage: PhotoStorage):
        existing = session.execute(
            select(CarpetPhoto, MediaFile)
            .join(MediaFile, MediaFile.id == CarpetPhoto.media_file_id)
            .where(
                CarpetPhoto.carpet_id == photo.carpet_id,
                CarpetPhoto.order_item_id == photo.order_item_id,
                CarpetPhoto.phase == photo.phase,
                CarpetPhoto.inspection_id == photo.inspection_id,
                CarpetPhoto.caption == photo.caption,
                CarpetPhoto.captured_at == photo.captured_at,
                MediaFile.sha256 == metadata["sha256"],
                MediaFile.uploaded_by == user_id,
                MediaFile.original_name == metadata["original_name"],
            )
            .order_by(CarpetPhoto.id).limit(1)
        ).first()
        if existing is not None:
            storage.read(existing[1])
        return existing

    @staticmethod
    def _save_photo(session: Session, user_id: int, photo: CarpetPhoto,
                    content: bytes, metadata: dict, extension: str, storage: PhotoStorage):
        key = storage.write(content, extension)
        try:
            media = MediaFile(uploaded_by=user_id, storage_bucket=storage.bucket, storage_key=key, **metadata)
            session.add(media)
            session.flush()
            photo.media_file_id = media.id
            session.add(photo)
            session.flush()
        except Exception:
            session.rollback()
            storage.remove(key)
            raise
        # A retry can find the committed row if the commit response is lost.
        session.commit()
        return photo, media

    @staticmethod
    def _owned_carpet(session: Session, user_id: int, carpet_id: int, *, lock: bool = False):
        carpet = CarpetService.get_carpet_by_id(session, carpet_id, user_id, lock=lock)
        if carpet is None:
            raise LookupError("Halı bulunamadı.")
        return carpet

    @staticmethod
    def latest_carpet_consent(session: Session, user_id: int, carpet_id: int, consent_type: str):
        return session.scalar(
            select(CarpetMediaConsent)
            .where(CarpetMediaConsent.carpet_id == carpet_id, CarpetMediaConsent.customer_id == user_id,
                   CarpetMediaConsent.consent_type == consent_type)
            .order_by(CarpetMediaConsent.recorded_at.desc(), CarpetMediaConsent.id.desc())
            .limit(1)
        )

    @staticmethod
    def _carpet_consent_response(carpet_id: int, consent_type: str, consent: CarpetMediaConsent | None):
        version, text = CARPET_CONSENTS[consent_type]
        return CarpetPhotoConsentResponse(
            carpet_id=carpet_id,
            consent_version=version,
            consent_text=text,
            decision=consent.decision if consent else None,
            recorded_at=consent.recorded_at if consent else None,
        )

    @staticmethod
    def get_carpet_consent(session: Session, user_id: int, carpet_id: int, consent_type: str):
        EvidenceService._owned_carpet(session, user_id, carpet_id)
        consent = EvidenceService.latest_carpet_consent(session, user_id, carpet_id, consent_type)
        return EvidenceService._carpet_consent_response(carpet_id, consent_type, consent)

    @staticmethod
    def set_carpet_consent(session: Session, user_id: int, carpet_id: int, consent_type: str,
                           data: CarpetPhotoConsentUpdate):
        EvidenceService._owned_carpet(session, user_id, carpet_id, lock=True)
        version, text = CARPET_CONSENTS[consent_type]
        if data.consent_version != version:
            raise ValueError("İznin güncel metnini alın.")
        consent = EvidenceService.latest_carpet_consent(session, user_id, carpet_id, consent_type)
        if consent is None or (consent.decision, consent.consent_version) != (data.decision, data.consent_version):
            consent = CarpetMediaConsent(
                carpet_id=carpet_id, customer_id=user_id, consent_type=consent_type, decision=data.decision,
                consent_version=version, consent_text=text,
            )
            session.add(consent)
            session.flush()
            response = EvidenceService._carpet_consent_response(carpet_id, consent_type, consent)
            session.commit()
            return response
        return EvidenceService._carpet_consent_response(carpet_id, consent_type, consent)

    @staticmethod
    def list_carpet_photos(session: Session, user_id: int, carpet_id: int):
        EvidenceService._owned_carpet(session, user_id, carpet_id)
        return session.execute(
            select(CarpetPhoto, MediaFile)
            .join(MediaFile, MediaFile.id == CarpetPhoto.media_file_id)
            .where(CarpetPhoto.carpet_id == carpet_id, CarpetPhoto.order_item_id.is_(None))
            .order_by(CarpetPhoto.id)
        ).all()

    @staticmethod
    def upload_carpet_photo(session: Session, user_id: int, carpet_id: int, data: dict,
                            content: bytes, content_type: str, original_name: str, storage: PhotoStorage):
        # Serialize consent changes and duplicate uploads on the carpet row.
        EvidenceService._owned_carpet(session, user_id, carpet_id, lock=True)
        consent = EvidenceService.latest_carpet_consent(session, user_id, carpet_id, "photo_storage")
        if consent is None or consent.decision != "granted":
            raise PermissionError("Fotoğraf saklamak için halı sahibinin izni gerekir.")
        metadata, extension = validate_photo(content, content_type, original_name)
        photo = CarpetPhoto(carpet_id=carpet_id, phase="customer", **data)
        existing = EvidenceService._find_photo_retry(session, user_id, photo, metadata, storage)
        if existing is not None:
            return existing
        return EvidenceService._save_photo(session, user_id, photo, content, metadata, extension, storage)

    @staticmethod
    def upload_photo(session: Session, user_id: int, item_id: int, data: dict,
                     content: bytes, content_type: str, original_name: str, storage: PhotoStorage):
        item, order, actor = evidence_context(session, user_id, item_id, lock=True)
        metadata, extension = validate_photo(content, content_type, original_name)
        photo = CarpetPhoto(order_item_id=item.id, carpet_id=item.carpet_id, **data)
        # The order lock also serializes identical retries and quote publication.
        existing = EvidenceService._find_photo_retry(session, user_id, photo, metadata, storage)
        if existing is not None:
            return existing

        if data["phase"] == "customer":
            require_customer_report(order, actor)
        else:
            if actor != "facility":
                raise PermissionError("Tesis ve işlem fotoğraflarını yetkili firma personeli yüklemelidir.")
            if data["phase"] == "inspection":
                require_inspection_evidence(session, order, item.id, data["inspection_id"])
            elif data["phase"] == "before" and order.status != "paid":
                raise ValueError("İşlem öncesi fotoğrafı doğrulanmış ödeme sonrasında kaydedilir.")
            elif data["phase"] == "after" and order.status not in AFTER_PHOTO_STATUSES:
                raise ValueError("İşlem sonrası fotoğrafı yıkama tamamlandıktan sonra kaydedilir.")
            if data.get("inspection_id") is not None:
                inspection = session.get(CarpetInspection, data["inspection_id"])
                if inspection is None or inspection.order_item_id != item.id:
                    raise ValueError("Fotoğrafın kontrolü bu sipariş halısına ait değil.")

        if photo_storage_consent(session, order) != "granted":
            raise ValueError("Yeni fotoğraf için müşterinin fotoğraf saklama izni gereklidir.")

        return EvidenceService._save_photo(session, user_id, photo, content, metadata, extension, storage)

    @staticmethod
    def _get_photo_record(session: Session, user_id: int, photo_id: int):
        result = session.execute(
            select(CarpetPhoto, MediaFile)
            .join(MediaFile, MediaFile.id == CarpetPhoto.media_file_id)
            .join(Carpet, Carpet.id == CarpetPhoto.carpet_id)
            .where(
                CarpetPhoto.id == photo_id,
                or_(CarpetPhoto.order_item_id.is_not(None), Carpet.customer_id == user_id),
            )
        ).first()
        if result is None:
            raise LookupError("Fotoğraf bulunamadı.")
        return result

    @staticmethod
    def get_photo(session: Session, user_id: int, photo_id: int):
        photo, media, _ = EvidenceService.get_photo_context(session, user_id, photo_id)
        return photo, media

    @staticmethod
    def get_photo_context(session: Session, user_id: int, photo_id: int, *, lock: bool = False):
        photo, media = EvidenceService._get_photo_record(session, user_id, photo_id)
        if photo.order_item_id is None:
            carpet = EvidenceService._owned_carpet(session, user_id, photo.carpet_id, lock=lock)
            return photo, media, carpet
        _, order, _ = evidence_context(session, user_id, photo.order_item_id, lock=lock)
        return photo, media, order

    @staticmethod
    def list_evidence(session: Session, user_id: int, item_id: int):
        evidence_context(session, user_id, item_id)
        photos = session.execute(
            select(CarpetPhoto, MediaFile)
            .join(MediaFile, MediaFile.id == CarpetPhoto.media_file_id)
            .where(CarpetPhoto.order_item_id == item_id)
            .order_by(CarpetPhoto.id)
        ).all()
        stains = StainService.get_stains_by_order_item(session, item_id)
        damages = session.scalars(select(CarpetDamage).where(
            CarpetDamage.order_item_id == item_id,
        ).order_by(CarpetDamage.id)).all()
        links = session.scalars(select(CarpetObservationPhoto).where(
            CarpetObservationPhoto.order_item_id == item_id,
        ).order_by(CarpetObservationPhoto.id)).all()
        return photos, stains, damages, links

    @staticmethod
    def create_stain(session: Session, user_id: int, item_id: int, data: dict):
        inspection_id = data.get("inspection_id")
        if inspection_id is None:
            customer_data = {key: value for key, value in data.items() if key != "inspection_id"}
            return StainService.create_customer_stain(session, item_id, user_id, customer_data)
        source = observation_context(session, user_id, item_id, inspection_id)
        stain_type = session.get(StainType, data["stain_type_id"])
        if stain_type is None or not stain_type.is_active:
            raise ValueError("Aktif leke türü bulunamadı.")
        stain = CarpetStain(order_item_id=item_id, reported_by=user_id, source=source, **data)
        session.add(stain)
        session.flush()
        session.commit()
        return stain

    @staticmethod
    def quote_evidence(session: Session, user_id: int, quote_id: int):
        quote = session.get(Quote, quote_id)
        if quote is None or quote.quote_type != "final" or quote.sent_at is None:
            raise LookupError("Gönderilmiş kesin teklif bulunamadı.")
        contexts = session.execute(
            select(QuoteItem.order_item_id, QuoteItem.inspection_id)
            .where(QuoteItem.quote_id == quote.id, QuoteItem.order_item_id.is_not(None))
            .distinct().order_by(QuoteItem.order_item_id, QuoteItem.inspection_id)
        ).all()
        if not contexts:
            raise LookupError("Teklifin kontrol kanıtı bulunamadı.")
        item_ids = [item_id for item_id, _ in contexts]
        if len(set(item_ids)) != len(item_ids) or any(inspection is None for _, inspection in contexts):
            raise ValueError("Teklifteki her halı tek fiziksel kontrol sürümüne bağlı olmalıdır.")
        result = []
        for item_id, inspection_id in contexts:
            photos, stains, damages, links = EvidenceService.list_evidence(session, user_id, item_id)
            photos = [(photo, media) for photo, media in photos if photo.phase == "customer" or (
                photo.phase == "inspection" and photo.inspection_id == inspection_id
            )]
            stains = [row for row in stains if row.source == "customer" or row.inspection_id == inspection_id]
            damages = [row for row in damages if row.source == "customer" or row.inspection_id == inspection_id]
            photo_ids = {photo.id for photo, _ in photos}
            stain_ids = {row.id for row in stains}
            damage_ids = {row.id for row in damages}
            links = [row for row in links if row.photo_id in photo_ids and (
                row.stain_id in stain_ids or row.damage_id in damage_ids
            )]
            result.append((item_id, inspection_id, photos, stains, damages, links))
        return result

    @staticmethod
    def create_damage(session: Session, user_id: int, item_id: int, data: dict):
        source = observation_context(session, user_id, item_id, data.get("inspection_id"))
        damage = CarpetDamage(order_item_id=item_id, reported_by=user_id, source=source, **data)
        session.add(damage)
        session.flush()
        session.commit()
        return damage

    @staticmethod
    def link_photo(session: Session, user_id: int, photo_id: int, data: dict):
        photo = session.get(CarpetPhoto, photo_id)
        if photo is None or photo.order_item_id is None:
            raise LookupError("Fotoğraf bulunamadı.")
        _, order, actor = evidence_context(session, user_id, photo.order_item_id, lock=True)
        model = CarpetStain if data.get("stain_id") is not None else CarpetDamage
        observation_id = data.get("stain_id") or data["damage_id"]
        observation = session.get(model, observation_id)
        if observation is None or observation.order_item_id != photo.order_item_id:
            raise LookupError("Leke veya hasar bu sipariş halısında bulunamadı.")
        if (photo.phase, photo.inspection_id) != (
            "customer" if observation.source == "customer" else "inspection", observation.inspection_id,
        ):
            raise ValueError("Fotoğraf ile gözlemin kaynağı ve kontrol sürümü eşleşmelidir.")
        existing = session.scalar(select(CarpetObservationPhoto).where(
            CarpetObservationPhoto.photo_id == photo.id,
            CarpetObservationPhoto.stain_id == data.get("stain_id"),
            CarpetObservationPhoto.damage_id == data.get("damage_id"),
        ))
        if existing is not None:
            return existing
        if observation.source == "customer":
            require_customer_report(order, actor)
        else:
            if actor != "facility":
                raise PermissionError("Tesis kanıtlarını yetkili firma personeli bağlamalıdır.")
            require_inspection_evidence(session, order, photo.order_item_id, observation.inspection_id)
        link = CarpetObservationPhoto(
            order_item_id=photo.order_item_id, photo_id=photo.id, linked_by=user_id, **data,
        )
        session.add(link)
        session.flush()
        session.commit()
        return link
