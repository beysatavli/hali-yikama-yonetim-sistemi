from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.evidence_access import (
    evidence_context, observation_context, require_customer_report, require_inspection_evidence,
)
from app.models.carpet_inspection import CarpetInspection
from app.models.carpet_stain import CarpetStain
from app.models.evidence import CarpetDamage, CarpetObservationPhoto, CarpetPhoto, MediaFile
from app.models.quote import Quote
from app.models.quote_item import QuoteItem
from app.models.stain_type import StainType
from app.services.photo_storage import PhotoStorage, validate_photo
from app.services.order_policy_service import photo_storage_consent
from app.services.stain_service import StainService


AFTER_PHOTO_STATUSES = {
    "washed", "drying", "quality_control", "rework", "packaged",
    "ready_for_delivery", "out_for_delivery", "delivered",
}


class EvidenceService:
    @staticmethod
    def upload_photo(session: Session, user_id: int, item_id: int, data: dict,
                     content: bytes, content_type: str, original_name: str, storage: PhotoStorage):
        item, order, actor = evidence_context(session, user_id, item_id, lock=True)
        metadata, extension = validate_photo(content, content_type, original_name)
        # The order lock also serializes identical retries and quote publication.
        existing = session.execute(
            select(CarpetPhoto, MediaFile)
            .join(MediaFile, MediaFile.id == CarpetPhoto.media_file_id)
            .where(
                CarpetPhoto.order_item_id == item.id,
                CarpetPhoto.phase == data["phase"],
                CarpetPhoto.inspection_id == data.get("inspection_id"),
                CarpetPhoto.caption == data.get("caption"),
                CarpetPhoto.captured_at == data.get("captured_at"),
                MediaFile.sha256 == metadata["sha256"],
                MediaFile.uploaded_by == user_id,
                MediaFile.original_name == metadata["original_name"],
            )
            .order_by(CarpetPhoto.id).limit(1)
        ).first()
        if existing is not None:
            storage.read(existing[1])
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

        key = storage.write(content, extension)
        try:
            media = MediaFile(uploaded_by=user_id, storage_bucket=storage.bucket, storage_key=key, **metadata)
            session.add(media)
            session.flush()
            photo = CarpetPhoto(order_item_id=item.id, media_file_id=media.id, **data)
            session.add(photo)
            session.flush()
        except Exception:
            session.rollback()
            storage.remove(key)
            raise
        # Keep the file if commit acknowledgement is lost. A retry can find the
        # committed row by its context and SHA-256 instead of losing its evidence.
        session.commit()
        return photo, media

    @staticmethod
    def get_photo(session: Session, user_id: int, photo_id: int):
        photo, media, _ = EvidenceService.get_photo_context(session, user_id, photo_id)
        return photo, media

    @staticmethod
    def get_photo_context(session: Session, user_id: int, photo_id: int, *, lock: bool = False):
        result = session.execute(
            select(CarpetPhoto, MediaFile)
            .join(MediaFile, MediaFile.id == CarpetPhoto.media_file_id)
            .where(CarpetPhoto.id == photo_id)
        ).first()
        if result is None:
            raise LookupError("Fotoğraf bulunamadı.")
        photo, media = result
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
        if photo is None:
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
