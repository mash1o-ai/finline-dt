"""Compare reviewed issuer terms without sending statement data to a provider."""
from datetime import date
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, Field, HttpUrl, model_validator

from .inventory import Label, Money, PositiveMoney, owned_instrument


class Offer(BaseModel, extra="forbid"):
    instrument_id: str
    name: Label
    category: Label
    source: HttpUrl
    starts: date
    ends: date
    minimum: Money
    cap: PositiveMoney
    fee: Money
    emi: bool
    kind: Literal["cashback", "points"]
    per_100: int = Field(ge=1, le=10000)
    point_paise: int = Field(ge=1, le=10000)

    @model_validator(mode="after")
    def check(self):
        if (self.ends < self.starts or self.source.scheme != "https" or self.source.username
                or self.source.password or self.per_100 * self.point_paise > 10000
                or (self.kind == "cashback" and self.point_paise != 1)):
            raise ValueError("Check the issuer terms")
        return self


class Purchase(BaseModel):
    category: Label
    amount: PositiveMoney
    day: date
    emi: bool


class Result(BaseModel):
    offer: Offer
    label: str
    saving: int
    cost: int


def save(db, actor, offer):
    item = owned_instrument(db, actor, offer.instrument_id)
    if item["kind"] != "Credit card" or item["category"] != "liability" or item["archived"]:
        raise HTTPException(422)
    db.exec_driver_sql(
        "INSERT INTO card_offer VALUES (?,?,?) ON CONFLICT(instrument_id,name) DO UPDATE SET details=excluded.details",
        (offer.instrument_id, offer.name, offer.model_dump_json()))
    return offer


def active_cards(db, actor):
    rows = db.exec_driver_sql(
        "SELECT o.details,i.label FROM card_offer o JOIN instrument i ON i.id=o.instrument_id "
        "WHERE i.owner_id=? AND i.archived=false AND i.category='liability' AND i.kind='Credit card'", (actor,))
    for raw, label in rows:
        yield Offer.model_validate_json(raw), label


def compare(db, actor, purchase):
    results = []
    for o, label in active_cards(db, actor):
        if not (o.starts <= purchase.day <= o.ends and purchase.amount >= o.minimum
                and o.category.casefold() in ("all", purchase.category.casefold()) and (not purchase.emi or o.emi)):
            continue
        reward = (purchase.amount * o.per_100 // 10000 if o.kind == "cashback"
                  else purchase.amount // 10000 * o.per_100 * o.point_paise)
        saving = min(o.cap, reward) - o.fee
        if saving > 0:
            results.append(Result(offer=o, label=label, saving=saving, cost=purchase.amount-saving))
    return sorted(results, key=lambda r: (-r.saving, r.label))


class Search(BaseModel, extra="forbid"):
    instrument_id: str
    public_name: Label
    allow_once: bool


class Link(BaseModel):
    title: str
    url: HttpUrl


def search(public_name):
    """One opt-in query to a fixed host. Never follow redirects or fetch results."""
    import json
    import os
    import re
    from http.client import HTTPSConnection, HTTPException as ProviderError
    from urllib.parse import urlencode

    if not re.fullmatch(r"[a-zA-Z .&+()-]+", public_name):
        raise HTTPException(422)
    key = os.environ.get("FINLIFE_BRAVE_SEARCH_KEY")
    if not key:
        raise HTTPException(503)
    connection = HTTPSConnection("api.search.brave.com", timeout=5)
    try:
        query = urlencode({"q": public_name+" official rewards cashback offers", "count": 5, "country": "IN"})
        connection.request("GET", "/res/v1/web/search?"+query,
                           headers={"Accept":"application/json", "X-Subscription-Token":key})
        response = connection.getresponse()
        if response.status != 200:
            raise HTTPException(503)
        links = []
        for result in json.loads(response.read(512000))["web"]["results"][:5]:
            link = Link(title=result["title"][:160], url=result["url"])
            if link.url.scheme == "https" and not (link.url.username or link.url.password):
                links.append(link)
        return links
    except (OSError, ProviderError, ValueError, TypeError, KeyError, RecursionError):
        raise HTTPException(503) from None
    finally:
        connection.close()
