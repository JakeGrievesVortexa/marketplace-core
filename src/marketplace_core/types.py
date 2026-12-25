"""Canonical, marketplace-agnostic data models and the ``Marketplace`` protocol.

The same :class:`Item` / :class:`ItemDetail` / :class:`UserProfile` objects are
produced by every marketplace client (Vinted today, Depop next), so the rest of
the pipeline never needs to know where a listing came from. Marketplace-specific
parsing lives in the per-source ``from_*`` constructors.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from typing import Any, Protocol, runtime_checkable

from .constants import MARKETPLACE_BASE_URLS


def _to_float(v: Any) -> float | None:
    if v is None or v == "":
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _depop_photo_url(d: dict) -> str | None:
    """Best (largest) image URL from a Depop picture/preview object."""
    formats = d.get("formats") or {}
    if not formats:
        return d.get("url") or None
    # Keys look like P0, P1, ... with increasing widths; fall back to first.
    def _key(k: str) -> int:
        m = re.search(r"(\d+)", str(k))
        return int(m.group(1)) if m else 0

    best = max(formats, key=_key)
    value = formats[best] or {}
    return value.get("url") or None


def _depop_photo_urls(d: dict) -> list[str]:
    out: list[str] = []
    for pic in d.get("pictures") or []:
        if not isinstance(pic, dict):
            continue
        url = _depop_photo_url(pic)
        if url and url not in out:
            out.append(url)
    return out


def _depop_preview_url(d: dict) -> str | None:
    preview = d.get("preview")
    if isinstance(preview, dict):
        return _depop_photo_url(preview)
    return d.get("thumbnail") or None


@dataclass
class User:
    id: int
    is_business: bool = False
    photo: str | None = None

    @classmethod
    def from_raw(cls, d: dict) -> User:
        return cls(
            id=int(d.get("id", 0)),
            is_business=bool(d.get("isBusiness")),
            photo=d.get("photo") or d.get("thumbnailUrl"),
        )


@dataclass
class Item:
    id: int
    title: str
    path: str
    price: float | None
    currency: str
    service_fee: float | None
    total_price: float | None
    favourite_count: int = 0
    is_promoted: bool = False
    brand: str | None = None
    condition: str | None = None
    size: str | None = None
    category: str | None = None
    thumbnail_url: str | None = None
    photos: list[str] = field(default_factory=list)
    user: User | None = None
    raw: dict = field(default_factory=dict, repr=False)
    # --- marketplace-agnostic extras -------------------------------------
    marketplace: str = "vinted"
    """Source marketplace key (``"vinted"``, ``"depop"``, ...)."""
    seller_username: str | None = None
    """Seller handle when the marketplace exposes it on the listing."""
    gender: str | None = None
    """Listing's own gender tag (``"male"`` / ``"female"`` / ``"unisex"``)."""
    is_kids: bool | None = None
    """Whether the listing is kidswear (when the marketplace exposes it)."""

    @classmethod
    def from_raw(cls, d: dict) -> Item:
        p = d.get("productItem") or d.get("data") or d
        price = p.get("price") or {}
        fee = p.get("serviceFee") or {}
        total = p.get("totalItemPrice") or {}
        box = p.get("itemBox") or {}
        user = p.get("user") or {}
        photos = [
            ph.get("url")
            for ph in (p.get("photos") or [])
            if isinstance(ph, dict) and ph.get("url")
        ]
        return cls(
            id=int(p.get("id") or d.get("id") or 0),
            title=p.get("title") or box.get("firstLine") or "",
            path=p.get("url") or "",
            price=_to_float(price.get("amount")),
            currency=price.get("currencyCode") or "",
            service_fee=_to_float(fee.get("amount")),
            total_price=_to_float(total.get("amount")),
            favourite_count=int(p.get("favouriteCount") or 0),
            is_promoted=bool(p.get("isPromoted")),
            brand=box.get("firstLine"),
            condition=box.get("secondLine"),
            size=p.get("sizeTitle") or p.get("size"),
            category=p.get("category"),
            thumbnail_url=p.get("thumbnailUrl"),
            photos=[u for u in photos if u],
            user=User.from_raw(user) if user.get("id") else None,
            raw=d,
        )

    @classmethod
    def from_depop(cls, d: dict) -> Item:
        """Build an :class:`Item` from a Depop search object.

        Depop listings have no separate title: the storefront shows a generated
        label, so we fall back to the first line of the seller's description
        (which is what the classifier/scorer consume).
        """
        pricing = d.get("pricing") or {}
        current = pricing.get("current_price") or {}
        breakdown = current.get("price_breakdown") or {}
        fee = breakdown.get("buyer_fee") or {}
        attrs = d.get("attributes") or {}
        variants = d.get("sizes") or d.get("variants_all") or []
        size = None
        if variants and isinstance(variants[0], dict):
            size = variants[0].get("name") or variants[0].get("variant")
        slug = d.get("slug")
        description = (d.get("description") or "").strip()
        title = description.splitlines()[0].strip() if description else (d.get("brand_name") or "")
        return cls(
            id=int(d.get("id") or 0),
            title=title,
            path=f"/products/{slug}/" if slug else f"/products/{d.get('id')}/",
            price=_to_float((breakdown.get("price") or {}).get("amount"))
            or _to_float(current.get("total_price")),
            currency=pricing.get("currency") or "",
            service_fee=_to_float(fee.get("amount")),
            total_price=_to_float(current.get("total_price")),
            favourite_count=int(d.get("like_count") or 0),
            is_promoted=bool(d.get("is_boosted")),
            brand=d.get("brand_name") or attrs.get("brand"),
            condition=attrs.get("condition"),
            size=size,
            category=d.get("category_name"),
            thumbnail_url=_depop_preview_url(d),
            photos=_depop_photo_urls(d),
            raw=d,
            marketplace="depop",
            gender=attrs.get("gender"),
            is_kids=attrs.get("is_kids") if "is_kids" in attrs else None,
        )

    def url(self, base_url: str | None = None) -> str:
        if self.path.startswith("http"):
            return self.path
        base = base_url or MARKETPLACE_BASE_URLS.get(
            self.marketplace, MARKETPLACE_BASE_URLS["vinted"]
        )
        return base.rstrip("/") + self.path


@dataclass
class Pagination:
    current_page: int
    per_page: int
    total_entries: int
    total_pages: int
    next_cursor: str | None = None
    """Opaque cursor for the next page (Depop-style); ``None`` if exhausted."""

    @classmethod
    def from_raw(cls, d: dict) -> Pagination:
        return cls(
            current_page=int(d.get("current_page", 1)),
            per_page=int(d.get("per_page", 0)),
            total_entries=int(d.get("total_entries", 0)),
            total_pages=int(d.get("total_pages", 0)),
        )


@dataclass
class SearchResult:
    query: str
    page: int
    items: list[Item]
    pagination: Pagination | None = None

    def __iter__(self):
        return iter(self.items)

    def __len__(self) -> int:
        return len(self.items)


@dataclass
class ItemDetail:
    """Full item detail, primarily sourced from the page's JSON-LD ``Product``."""

    id: int
    title: str
    url: str
    price: float | None
    currency: str
    description: str | None = None
    brand: str | None = None
    brand_wikidata: str | None = None
    condition: str | None = None
    category: str | None = None
    color: str | None = None
    availability: str | None = None
    images: list[str] = field(default_factory=list)
    seller_id: int | None = None
    is_reserved: bool | None = None
    can_buy: bool | None = None
    raw: dict = field(default_factory=dict, repr=False)
    marketplace: str = "vinted"
    seller_username: str | None = None

    @classmethod
    def from_depop(cls, d: dict) -> ItemDetail:
        """Build an :class:`ItemDetail` from a Depop product object."""
        attrs = d.get("attributes") or {}
        slug = d.get("slug") or d.get("id")
        description = (d.get("description") or "").strip()
        title = description.splitlines()[0].strip() if description else (d.get("brand_name") or "")
        return cls(
            id=int(d.get("id") or 0),
            title=title,
            url=f"https://www.depop.com/products/{slug}/",
            price=_to_float(
                (
                    ((d.get("pricing") or {}).get("current_price") or {}).get("price_breakdown")
                    or {}
                )
                .get("price", {})
                .get("amount")
            ),
            currency=((d.get("pricing") or {}).get("currency")) or "",
            description=description or None,
            brand=d.get("brand_name") or attrs.get("brand"),
            brand_wikidata=None,
            condition=attrs.get("condition"),
            category=d.get("category_name"),
            color=None,
            availability=d.get("status"),
            images=_depop_photo_urls(d),
            seller_id=int(d["user_id"]) if d.get("user_id") else None,
            is_reserved=d.get("status") not in (None, "STATUS_ONSALE"),
            can_buy=d.get("status") == "STATUS_ONSALE",
            raw=d,
            marketplace="depop",
        )

    @classmethod
    def from_json_ld(cls, ld: dict) -> ItemDetail:
        offers = ld.get("offers") or {}
        brand = ld.get("brand") or {}
        url = offers.get("url") or ""
        m = re.search(r"/items/(\d+)", url)
        images = ld.get("image")
        if isinstance(images, str):
            images = [images]
        return cls(
            id=int(m.group(1)) if m else 0,
            title=ld.get("name") or "",
            url=url,
            price=_to_float(offers.get("price")),
            currency=offers.get("priceCurrency") or "",
            description=ld.get("description"),
            brand=brand.get("name") if isinstance(brand, dict) else brand,
            brand_wikidata=brand.get("sameAs") if isinstance(brand, dict) else None,
            condition=offers.get("itemCondition"),
            category=ld.get("category"),
            color=ld.get("color"),
            availability=offers.get("availability"),
            images=[u for u in (images or []) if u],
            raw=ld,
        )


@dataclass
class Verification:
    """Account verification flags from a public seller profile."""

    email_valid: bool = False
    google: bool = False
    facebook: bool = False

    @classmethod
    def from_raw(cls, d: dict) -> Verification:
        email = d.get("email") or {}
        google = d.get("google") or {}
        facebook = d.get("facebook") or {}
        return cls(
            email_valid=bool(email.get("valid")),
            google=bool(google.get("valid")),
            facebook=bool(facebook.get("valid")),
        )

    @property
    def any_verified(self) -> bool:
        return self.email_valid or self.google or self.facebook


@dataclass
class UserProfile:
    """A public Vinted seller profile (``core.<tld>/api/v2/users/<id>``).

    This is where the trust signals live: review/feedback counts, reputation,
    verification flags and ban status. Fetching it is one extra request per
    unique seller, so results are cached by :class:`~vinted_client.client.VintedClient`.
    """

    id: int
    login: str | None = None
    username: str | None = None
    profile_url: str | None = None
    feedback_count: int = 0
    feedback_reputation: float | None = None
    positive_feedback_count: int = 0
    neutral_feedback_count: int = 0
    negative_feedback_count: int = 0
    item_count: int = 0
    given_item_count: int = 0
    taken_item_count: int = 0
    followers_count: int = 0
    is_business: bool = False
    is_account_banned: bool = False
    account_status: int | None = None
    is_online: bool = False
    last_loged_on_ts: str | None = None
    country_code: str | None = None
    city: str | None = None
    photo_url: str | None = None
    verification: Verification = field(default_factory=Verification)
    raw: dict = field(default_factory=dict, repr=False)

    @classmethod
    def from_raw(cls, d: dict) -> UserProfile:
        photo = d.get("photo") or {}
        return cls(
            id=int(d.get("id", 0)),
            login=d.get("login"),
            profile_url=d.get("profile_url") or d.get("share_profile_url"),
            feedback_count=int(d.get("feedback_count") or 0),
            feedback_reputation=_to_float(d.get("feedback_reputation")),
            positive_feedback_count=int(d.get("positive_feedback_count") or 0),
            neutral_feedback_count=int(d.get("neutral_feedback_count") or 0),
            negative_feedback_count=int(d.get("negative_feedback_count") or 0),
            item_count=int(d.get("item_count") or 0),
            given_item_count=int(d.get("given_item_count") or 0),
            taken_item_count=int(d.get("taken_item_count") or 0),
            followers_count=int(d.get("followers_count") or 0),
            is_business=bool(d.get("business") or d.get("is_business")),
            is_account_banned=bool(d.get("is_account_banned")),
            account_status=d.get("account_status"),
            is_online=bool(d.get("is_online")),
            last_loged_on_ts=d.get("last_loged_on_ts"),
            country_code=d.get("country_iso_code") or d.get("country_code"),
            city=d.get("city"),
            photo_url=(photo.get("url") if isinstance(photo, dict) else None),
            verification=Verification.from_raw(d.get("verification") or {}),
            raw=d,
        )

    @classmethod
    def from_depop(cls, d: dict) -> UserProfile:
        """Build a :class:`UserProfile` from a Depop shop object.

        Depop exposes ``reviews_total`` and a 0-5 ``reviews_rating`` (already on
        the star scale), so we normalise the rating back to the 0-1
        ``feedback_reputation`` used elsewhere in the pipeline.
        """
        username = d.get("username")
        rating = d.get("reviews_rating")
        reputation = (float(rating) / 5.0) if rating is not None else None
        picture = d.get("picture") or {}
        if isinstance(picture, dict):
            photo = picture.get("url") or next(
                (v.get("url") for k, v in picture.items() if isinstance(v, dict) and v.get("url")),
                None,
            )
        else:
            photo = None
        return cls(
            id=int(d.get("id", 0)),
            login=username,
            username=username,
            profile_url=f"https://www.depop.com/{username}/" if username else None,
            feedback_count=int(d.get("reviews_total") or 0),
            feedback_reputation=reputation,
            positive_feedback_count=int(d.get("seller_ratings") or 0),
            negative_feedback_count=0,
            followers_count=int(d.get("followers") or 0),
            is_business=False,
            is_account_banned=False,
            photo_url=photo,
            verification=Verification(email_valid=bool(d.get("verified"))),
            raw=d,
        )

    @property
    def has_reviews(self) -> bool:
        return self.feedback_count > 0

    @property
    def reputation_stars(self) -> float | None:
        """``feedback_reputation`` on a 0-5 star scale (``None`` if unknown).

        Vinted's API reports reputation as a 0-1 positive-feedback fraction
        (e.g. ``0.92``); the UI presents the equivalent star rating, so
        ``0.92 * 5 = 4.6`` stars.
        """
        if self.feedback_reputation is None:
            return None
        return self.feedback_reputation * 5

    @property
    def negative_ratio(self) -> float:
        if self.feedback_count <= 0:
            return 0.0
        return self.negative_feedback_count / self.feedback_count

    @property
    def positive_ratio(self) -> float:
        if self.feedback_count <= 0:
            return 0.0
        return self.positive_feedback_count / self.feedback_count


@dataclass
class Brand:
    """A Vinted brand taxonomy entry (used for the ``brand_ids`` filter)."""

    id: int
    title: str
    slug: str | None = None
    item_count: int | None = None
    favourite_count: int | None = None

    @classmethod
    def from_raw(cls, d: dict) -> Brand:
        return cls(
            id=int(d["id"]),
            title=d.get("title") or "",
            slug=d.get("slug"),
            item_count=d.get("item_count"),
            favourite_count=d.get("favourite_count"),
        )

    @classmethod
    def from_depop(cls, d: dict) -> Brand:
        """Build a :class:`Brand` from a Depop brand object (``{id,name,slug}``)."""
        return cls(
            id=int(d["id"]),
            title=d.get("name") or "",
            slug=d.get("slug"),
        )


@dataclass
class SizeOption:
    """A Vinted size taxonomy entry (used for the ``size_ids`` filter)."""

    id: int | str
    title: str
    group: str | None = None  # e.g. MEN-DE (letter sizes), MEN-PANTS (waist)
    catalog_id: int | str | None = None  # top-level catalog, e.g. 5 = Men
    catalog_title: str | None = None
    items_count: int | None = None

    @classmethod
    def from_raw(
        cls,
        d: dict,
        group: str | None = None,
        catalog_id: int | str | None = None,
        catalog_title: str | None = None,
    ) -> SizeOption:
        return cls(
            id=d.get("id"),
            title=d.get("title") or "",
            group=group,
            catalog_id=catalog_id,
            catalog_title=catalog_title,
            items_count=d.get("items_count"),
        )


@runtime_checkable
class Marketplace(Protocol):
    """The interface every marketplace client implements.

    All methods return canonical models, so callers never see raw API shapes.
    """

    name: str
    """Source key, e.g. ``"vinted"`` / ``"depop"``."""

    base_url: str
    """Public web base URL (used to build listing links)."""

    cache: object | None
    """Shared :class:`~marketplace_core.cache.Cache` (or ``None``)."""

    default_size_catalog: str
    """Catalog sizes resolve against by default (``"men"``)."""

    supports_seller_profiles: bool
    """Whether listings expose a seller id we can look up.

    When ``False`` the pipeline skips seller-trust filtering instead of
    rejecting every listing for a "missing" profile.
    """

    supports_gender: bool
    """Whether ``search`` honours the ``gender`` / ``is_kids`` filters."""

    def search(
        self,
        query: str | None = None,
        *,
        page: int = 1,
        order: str | None = None,
        price_from: float | None = None,
        price_to: float | None = None,
        brand: str | None = None,
        brands: Iterable[str] | None = None,
        sizes: Iterable[str | int] | None = None,
        brand_ids: Iterable[int] | None = None,
        size_ids: Iterable[int] | None = None,
        status_ids: Iterable[int] | None = None,
        color_ids: Iterable[int] | None = None,
        catalog_ids: Iterable[int] | None = None,
        limit: int | None = None,
        extra: dict | None = None,
    ) -> SearchResult:  # pragma: no cover - protocol
        ...

    def search_all(
        self, query: str | None = None, *, max_pages: int = 10, **kw
    ) -> list[Item]:  # pragma: no cover - protocol
        ...

    def get_item(self, item: str | int) -> ItemDetail:  # pragma: no cover - protocol
        ...

    def get_user(self, user_id: int | str, *, refresh: bool = False) -> UserProfile:
        ...

    def parse_item_id(self, item: str | int) -> int:  # pragma: no cover - protocol
        ...

    def resolve_brand_ids(self, names: Iterable[str | int]) -> list[int]:
        ...

    def resolve_size_ids(
        self, labels: Iterable[str | int], *, catalog: str | None = None
    ) -> list[int]:
        ...


#: Factory callable used to build a marketplace client (see
#: :func:`~marketplace_core.marketplace.register_marketplace`).
MarketplaceFactory = Callable[..., Marketplace]
